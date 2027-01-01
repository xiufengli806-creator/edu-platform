#!/usr/bin/env python3
"""
从 rawdata/PowerUP/听力文稿/ 读取真实听力文本，解析对话，
替换/创建 knowledge_points 中 dimension='text' 的角色对话数据。

用法：在 backend 目录下运行
    python scripts/import_listening_transcripts.py [--levels PU0,PU1,PU2,PU3] [--dry-run]
    python scripts/import_listening_transcripts.py --unit PU0/U01  (只处理指定单元)
"""
import os
import re
import sys
import json
import uuid
import sqlite3
import argparse
import httpx
from datetime import datetime
from pathlib import Path
from collections import OrderedDict

# ============ 配置 ============
DB_PATH = os.environ.get("DB_PATH") or str(Path(__file__).resolve().parent.parent / "ai_learning.db")
RAW_DIR = Path(__file__).resolve().parent.parent.parent / "rawdata" / "PowerUP" / "听力文稿"

# 导入项目的 AI 配置
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.core.config import settings as app_settings

AI_API_URL = app_settings.AI_API_URL
AI_API_KEY = app_settings.AI_API_KEY
AI_MODEL = app_settings.AI_MODEL

# PU 级别 -> 听力文稿文件夹名
PU_FOLDERS = {
    "PU0": "PU 0 听力文稿",
    "PU1": "PU 1听力文稿",
    "PU2": "PU 2 听力文稿",
    "PU3": "PU 3 听力文稿",
}

# 单元编号映射
UNIT_MAP = {
    "Hello Unit": "U00",
    "Unit 1": "U01", "Unit 2": "U02", "Unit 3": "U03",
    "Unit 4": "U04", "Unit 5": "U05", "Unit 6": "U06",
    "Unit 7": "U07", "Unit 8": "U08", "Unit 9": "U09",
    "Unit.7": "U07",
    "复习单元": "U10",
}

# 已知的真实角色名（PowerUP 教材中出现的角色 + 通用角色）
KNOWN_ROLES = {
    # PU0 核心角色
    "Jim", "Jenny", "Mr Friendly", "Mrs Friendly", "Mr and Mrs Friendly",
    "Cameron", "Matt", "Anna", "Ben", "May", "Eva", "Tom",
    "Bus driver", "Mum", "Dad", "Grandpa", "Grandma",
    "Teacher", "Miss Kelly", "Mr Brown", "Mrs Jones",
    "Sue", "Nick", "Harry", "Grace", "Hugo", "Frida",
    "Alex", "Annie", "Anya", "Yuri", "Ashkat", "Manuik",
    "Tony", "Teddy",
    # 复合角色
    "Jenny and Jim", "Jim and Jenny", "Matt and Jim", "Matt and Anna",
    "Jenny and Matt", "Girl and Boy", "Yuri and Anya",
    "Children", "Boy", "Girl", "Narrator",
    "Mr and Mrs Friendly",
    # 动物/故事角色
    "Cat", "Dog", "Bird", "Frog", "Duck", "Rabbit", "Horse", "Goat",
    "Sheep", "Elephant", "Toad", "Magic fish", "Teddy",
    # 其他可能出现的
    "Sam", "Mia", "Leo", "Lily", "Jack", "Emma", "Zoe", "Peter",
    "Kate", "Max", "Coach", "Shelly",
}

# 角色匹配正则：大写字母开头，后面跟名字字符（包括 and/& 连接的复合名）
ROLE_PATTERN = r'([A-Z][a-zA-Z]+(?:\s+(?:and|&)\s+[A-Z][a-zA-Z]+)?)'

# 非对话内容过滤
SKIP_SECTION_PATTERNS = [
    r"^Vocabulary\s*\d*",
    r"^Language Practice",
    r"^Phonics and Literacy",
    r"^Review\s*$",
    r"^Power Up\s*\d",
    r"^Track\s+\d",
    r"^\d+$",
]


def is_section_header(line: str) -> bool:
    """判断是否是板块标题（非对话内容）"""
    stripped = line.strip()
    for pat in SKIP_SECTION_PATTERNS:
        if re.match(pat, stripped, re.IGNORECASE):
            return True
    return False


def is_teaching_instruction(text: str) -> bool:
    """判断是否是教学指令"""
    lower = text.lower().strip()
    instruction_starts = [
        "point to", "say ", "listen ", "repeat ", "look at ",
        "read and", "write ", "draw ", "colour ", "circle ",
        "number ", "listen and", "read ", "practise",
        "what are they",  # 当它出现在非对话上下文中
    ]
    for kw in instruction_starts:
        if lower.startswith(kw):
            return True
    return False


def is_valid_role(role: str) -> bool:
    """判断是否是有效角色名"""
    role = role.strip()
    if not role:
        return False
    # 在已知角色列表中
    if role in KNOWN_ROLES:
        return True
    # 或者是合理的名字模式（首字母大写的短名字）
    if len(role.split()) <= 3 and re.match(r'^[A-Z][a-z]+$', role):
        return True
    # 复合角色名如 "May's mum"
    if re.match(r"^[A-Z][a-z]+'s\s+(?:[Mm]um|[Dd]ad|[Gg]randma|[Gg]randpa)$", role):
        return True
    return False


def extract_all_dialogues(text: str) -> list:
    """
    从文本中提取所有对话行。
    关键：PDF 文本提取可能把多句对话放在同一行，需要先用正则拆分。

    返回: [(role, en_text), ...]
    """
    dialogues = []

    # 策略：用正则找到所有 "角色: 台词" 的模式
    # 角色名模式：大写字母开头的名字，后跟冒号
    # 注意：要处理 "Mr and Mrs Friendly:" 这样的复合名
    dialogue_pattern = re.compile(
        r'(?:^|\n)\s*'
        r'(?:\(\d+\)\s*)?'  # 可选编号 (1)
        r'([A-Z][A-Za-z]+(?:\s+(?:and|&)\s+[A-Z][A-Za-z]+)?'  # 角色名
        r"(?:'s\s+(?:Mum|Dad|Grandma|Grandpa))?"  # 可选的所有格
        r')\s*:\s*'  # 冒号
        r'(.+?)(?=\n\s*(?:\(\d+\)\s*)?[A-Z][A-Za-z]+(?:\s+(?:and|&)\s+[A-Z][A-Za-z]+)?(?:\'s\s+(?:Mum|Dad|Grandma|Grandpa))?\s*:|\Z)',
        re.DOTALL
    )

    # 先按行处理，处理行内多角色
    lines = text.split('\n')
    current_section = None

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue

        # 检查是否进入非对话板块
        if is_section_header(stripped):
            current_section = stripped
            continue

        # 跳过页码、标题等
        if re.match(r'^\d+$', stripped):
            continue
        if '听力文稿' in stripped and len(stripped) < 30:
            continue

        # 尝试提取对话
        # 匹配 "角色: 台词" 格式，支持 "May's mum" 等所有格角色名
        # 使用交替模式：先尝试匹配所有格形式（大小写不敏感），再匹配普通形式
        role_re = (
            r"([A-Z][a-z]+'s\s+(?:[Mm]um|[Dd]ad|[Gg]randma|[Gg]randpa)"
            r"(?:\s+(?:and|&)\s+[A-Z][a-z]+'s\s+(?:[Mm]um|[Dd]ad|[Gg]randma|[Gg]randpa))?"
            r"|"
            r"[A-Z][a-z]+(?:\s+(?:and|&)\s+[A-Z][a-z]+)?)"
            r"\s*:\s*"
        )
        matches = list(re.finditer(role_re, stripped))

        if not matches:
            continue

        for i, m in enumerate(matches):
            role = m.group(1).strip()
            if not is_valid_role(role):
                continue

            # 提取该角色的台词（从冒号后到下一个角色前或行尾）
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(stripped)
            text_content = stripped[start:end].strip()

            if not text_content or len(text_content) < 2:
                continue

            # 过滤教学指令
            if is_teaching_instruction(text_content):
                continue

            # 过滤纯词汇列表
            if re.match(r'^[a-z]+(\s*,\s*[a-z]+){2,}$', text_content, re.IGNORECASE):
                continue

            # 过滤拟声词/重复（如 "bus...boat...b?..."）
            if text_content.count('...') > 2 and len(text_content.split()) < 5:
                continue

            dialogues.append((role, text_content))

    return dialogues


def build_dialogue_json(unit_name: str, unit_num: str, dialogues: list) -> dict:
    """将对话行列表构建为 roleplay JSON 格式"""
    roles_ordered = OrderedDict()
    lines = []

    for role, text in dialogues:
        role_id = role.lower().replace(" ", "_").replace("&", "and").replace("'", "")
        if role_id not in roles_ordered:
            roles_ordered[role_id] = role

        # 清理文本
        text = text.strip()
        text = re.sub(r'\s+', ' ', text)
        text = text.replace('…', '...').replace('..', '...')

        lines.append({
            "role": role_id,
            "en": text,
            "zh": "",
        })

    roles = []
    for role_id, role_name in roles_ordered.items():
        roles.append({"id": role_id, "name": role_name})

    # 标题
    unit_display = unit_num.replace("U0", "").replace("U", "")
    if unit_num == "U00":
        title = f"Hello Unit"
    else:
        title = f"Unit {unit_display}"

    return {
        "title": title,
        "roles": roles,
        "lines": lines,
    }


# ============ PDF 解析 ============

def extract_text_from_pdf(pdf_path: str) -> str:
    try:
        import fitz
        doc = fitz.open(pdf_path)
        text = ""
        for page in doc:
            text += page.get_text() + "\n"
        doc.close()
        return text
    except Exception as e:
        print(f"  [错误] 读取 PDF 失败: {e}")
        return ""


def get_pu0_units() -> dict:
    """PU0: 从合并 PDF 中按页提取各单元"""
    merged_pdf = RAW_DIR / "PU 0 听力文稿" / "PU0级听力文档0-9单元合并文档.pdf"
    if not merged_pdf.exists():
        merged_pdf = RAW_DIR / "PU 0 听力文稿" / "PU0级 听力文档0-9单元合并文档.pdf"
    if not merged_pdf.exists():
        print(f"  [警告] 合并文档不存在")
        return {}

    try:
        import fitz
        doc = fitz.open(str(merged_pdf))
    except Exception as e:
        print(f"  [错误] 打开合并文档失败: {e}")
        return {}

    units = {}
    current_unit = None
    current_text = ""

    for page_idx in range(len(doc)):
        page = doc[page_idx]
        text = page.get_text()
        lines = text.strip().split("\n")

        # 检测单元标题
        unit_title = None
        for line in lines[:3]:
            line_stripped = line.strip()
            m = re.match(r'^(Hello\s+Unit|Unit\s*\d+)\s*听力文稿', line_stripped)
            if m:
                unit_title = m.group(1).strip()
                break

        if unit_title:
            if current_unit and current_text:
                units[current_unit] = units.get(current_unit, "") + current_text
            current_unit = unit_title
            current_text = text + "\n"
        elif current_unit:
            current_text += text + "\n"

    if current_unit and current_text:
        units[current_unit] = units.get(current_unit, "") + current_text

    doc.close()
    return units


def get_pu_folder_units(level: str) -> dict:
    """PU1-PU3: 从各单元文件夹读取"""
    folder_name = PU_FOLDERS.get(level)
    if not folder_name:
        return {}

    folder = RAW_DIR / folder_name
    if not folder.exists():
        return {}

    units = {}
    for sub in sorted(folder.iterdir()):
        if not sub.is_dir():
            continue
        unit_name = sub.name
        unit_num = UNIT_MAP.get(unit_name)
        if not unit_num:
            for key, val in UNIT_MAP.items():
                if key.lower().replace(".", "").replace(" ", "") == unit_name.lower().replace(".", "").replace(" ", ""):
                    unit_num = val
                    break
        if not unit_num:
            continue

        all_text = ""
        for pdf_file in sorted(sub.glob("*.pdf")):
            text = extract_text_from_pdf(str(pdf_file))
            if text:
                all_text += text + "\n"

        if all_text:
            units[unit_name] = all_text

    return units


# ============ AI 翻译 ============

async def ai_translate_lines(lines: list, pu_level: str, unit_num: str) -> list:
    """调用 AI 批量翻译对话行并提取 target_words"""
    if not AI_API_KEY:
        print("  [警告] AI_API_KEY 未配置，使用 fallback")
        for line in lines:
            line["zh"] = ""
            line["target_words"] = _fallback_target_words(line["en"])
        return lines

    batch_size = 25
    for i in range(0, len(lines), batch_size):
        batch = lines[i:i + batch_size]
        en_texts = "\n".join(f"{j+1}. {line['en']}" for j, line in enumerate(batch))

        prompt = f"""请将以下PowerUP {pu_level}级别英语听力对话翻译成中文，并为每句提取3-5个核心目标词汇。

要求：
1. 翻译要自然口语化，适合小学生
2. target_words 选每句中最重要的英语学习词汇（小写原形）
3. 严格按JSON数组格式返回，不要有其他文字

返回格式：[{{"zh":"中文","target_words":["w1","w2"]}}, ...]

对话：
{en_texts}"""

        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    f"{AI_API_URL}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {AI_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": AI_MODEL,
                        "messages": [
                            {"role": "system", "content": "你是专业英语教育翻译。只返回JSON数组，不要markdown。"},
                            {"role": "user", "content": prompt},
                        ],
                        "temperature": 0.3,
                        "max_tokens": 4000,
                    },
                )

            if resp.status_code != 200:
                print(f"  [错误] AI 翻译失败: HTTP {resp.status_code} - {resp.text[:200]}")
                for line in batch:
                    line["zh"] = ""
                    line["target_words"] = _fallback_target_words(line["en"])
                continue

            content = resp.json()["choices"][0]["message"]["content"].strip()
            content = re.sub(r'^```json\s*', '', content)
            content = re.sub(r'\s*```$', '', content)

            results = json.loads(content)
            for j, line in enumerate(batch):
                if j < len(results):
                    line["zh"] = results[j].get("zh", "")
                    tw = results[j].get("target_words", [])
                    line["target_words"] = [w.lower().strip() for w in tw if w.strip()]
                else:
                    line["zh"] = ""
                    line["target_words"] = _fallback_target_words(line["en"])

            print(f"    翻译: {min(i + batch_size, len(lines))}/{len(lines)}")

        except json.JSONDecodeError:
            print(f"  [错误] JSON 解析失败，使用 fallback")
            for line in batch:
                line["zh"] = ""
                line["target_words"] = _fallback_target_words(line["en"])
        except Exception as e:
            print(f"  [错误] 翻译异常: {e}")
            for line in batch:
                line["zh"] = ""
                line["target_words"] = _fallback_target_words(line["en"])

    return lines


def _fallback_target_words(text: str) -> list:
    """简单的 target_words 提取（AI 不可用时的 fallback）"""
    words = re.findall(r"[a-zA-Z']+", text.lower())
    stop_words = {"a", "an", "the", "i", "is", "am", "are", "it", "my", "me",
                  "he", "she", "we", "you", "they", "us", "oh", "yes", "no",
                  "hi", "hello", "look", "here", "there", "this", "that"}
    meaningful = [w for w in words if w not in stop_words and len(w) > 1]
    return meaningful[:4]


# ============ 数据库操作 ============

def upsert_text_knowledge_point(cursor, pu_level, unit_num, name, content):
    code = f"EN-{pu_level}-T-{unit_num}"
    now = datetime.utcnow().isoformat()
    content_json = json.dumps(content, ensure_ascii=False)

    cursor.execute("SELECT id FROM knowledge_points WHERE code = ?", (code,))
    existing = cursor.fetchone()

    if existing:
        cursor.execute(
            "UPDATE knowledge_points SET name = ?, content_items = ?, updated_at = ? WHERE code = ?",
            (name, content_json, now, code),
        )
        return existing[0], "updated"
    else:
        kp_id = str(uuid.uuid4())
        cursor.execute(
            """INSERT INTO knowledge_points
               (id, subject, name, code, dimension, curriculum, level, unit, stage, content_items, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (kp_id, "EN", name, code, "text", "Power Up", pu_level, unit_num, 1,
             content_json, now, now),
        )
        return kp_id, "created"


# ============ 主流程 ============

async def process_unit(pu_level, unit_num, unit_name, raw_text, cursor, dry_run=False):
    print(f"\n  [{pu_level}/{unit_num}] {unit_name}")

    # 1. 提取对话
    dialogues = extract_all_dialogues(raw_text)
    if not dialogues:
        print(f"    [跳过] 未提取到对话")
        return False

    # 2. 去重（连续重复）
    deduped = []
    for role, text in dialogues:
        if deduped and deduped[-1] == (role, text):
            continue
        deduped.append((role, text))
    dialogues = deduped

    print(f"    提取 {len(dialogues)} 行对话")

    if len(dialogues) < 3:
        print(f"    [跳过] 不足 3 行")
        return False

    # 3. 构建 JSON
    dialogue_json = build_dialogue_json(unit_name, unit_num, dialogues)

    # 4. AI 翻译
    print(f"    翻译中...")
    dialogue_json["lines"] = await ai_translate_lines(dialogue_json["lines"], pu_level, unit_num)

    # 5. 知识点名称
    unit_display = unit_num.replace("U0", "").replace("U", "")
    if unit_num == "U00":
        kp_name = f"Hello Unit - 听力对话"
    else:
        kp_name = f"U{unit_display} 听力对话"

    # 6. 输出/写入
    if dry_run:
        print(f"    [DRY RUN] 角色: {[r['name'] for r in dialogue_json['roles']]}")
        for line in dialogue_json["lines"][:3]:
            zh = line.get('zh', '') or '(待翻译)'
            print(f"      {line['role']}: {line['en'][:50]}")
            print(f"        -> {zh[:50]}")
    else:
        kp_id, action = upsert_text_knowledge_point(cursor, pu_level, unit_num, kp_name, dialogue_json)
        print(f"    [{action.upper()}] {kp_name} -> {kp_id}")

    return True


async def main():
    parser = argparse.ArgumentParser(description="导入 PowerUP 真实听力文稿到角色对话")
    parser.add_argument("--levels", default="PU0,PU1,PU2,PU3", help="要处理的级别")
    parser.add_argument("--unit", default=None, help="只处理指定单元，如 PU0/U01")
    parser.add_argument("--dry-run", action="store_true", help="只解析不写入")
    args = parser.parse_args()

    levels = [l.strip() for l in args.levels.split(",")]
    target_unit = args.unit

    print(f"=== PowerUP 真实听力文稿导入 ===")
    print(f"数据库: {DB_PATH}")
    print(f"AI模型: {AI_MODEL}")
    print(f"级别: {levels}")
    if target_unit:
        print(f"指定单元: {target_unit}")
    if args.dry_run:
        print(f"[DRY RUN]")
    print()

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    total = 0
    success = 0

    for level in levels:
        if level not in PU_FOLDERS:
            print(f"[跳过] {level}")
            continue

        print(f"\n{'='*50}")
        print(f"处理 {level}")
        print(f"{'='*50}")

        if level == "PU0":
            units_text = get_pu0_units()
        else:
            units_text = get_pu_folder_units(level)

        if not units_text:
            print(f"  未找到数据")
            continue

        for unit_name, raw_text in units_text.items():
            unit_num = UNIT_MAP.get(unit_name)
            if not unit_num:
                for key, val in UNIT_MAP.items():
                    if key.lower().replace(".", "").replace(" ", "") == unit_name.lower().replace(".", "").replace(" ", ""):
                        unit_num = val
                        break
            if not unit_num:
                print(f"  [跳过] 无法映射: {unit_name}")
                continue

            if target_unit and f"{level}/{unit_num}" != target_unit:
                continue

            total += 1
            ok = await process_unit(level, unit_num, unit_name, raw_text, cursor, args.dry_run)
            if ok:
                success += 1

    if not args.dry_run:
        conn.commit()
        print(f"\n=== 数据库已提交 ===")

    conn.close()
    print(f"\n=== 完成: {success}/{total} ===")


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
