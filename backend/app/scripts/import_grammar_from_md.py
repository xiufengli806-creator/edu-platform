"""
英语语法知识点导入：docs/grammar/*.md → grammar_topics 表（B7 DB 结构扩展）

以 18 个语法 md 文件为唯一事实源，一次性重建语法板块的树结构 + 讲解内容：
- Level 1: 板块（词性篇/句子篇/时态篇）
- Level 2: 分类线（名词/代词/.../句子成分/.../一般现在时/...）
- Level 3: 知识点叶子（md 中每个 "# 标题" 块，## 小节 → sections JSON）

md 解析约定（见 docs/grammar/语法内容生产规范.md）：
- 文件首个 "# 语法讲解..." 为文档标题，跳过
- 其余 "# X" = 知识点块；块内首个 ## 之前的文字 = 简介（description + 首个 section）
- "## 小节" → sections 条目，type 按标题关键词映射：
  常见错误/易错 → mistake，例句 → example，口诀/记忆 → tip，其余 → rule
- 内容保留原始 markdown（前端用 marked 渲染）

运行:
  cd backend
  python -m app.scripts.import_grammar_from_md --dry-run   # 预览，不写库
  python -m app.scripts.import_grammar_from_md --apply     # 写库（先备份 DB！）

只重建 part_of_speech / sentence / tense 三个语法板块；同表中的情景对话等
其他板块不会被删除。
"""
import argparse
import asyncio
import re
import sys
import os
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sqlalchemy import select, delete
from app.core.database import AsyncSessionLocal, engine
from app.models.base import Base
from app.models.grammar import GrammarTopic

# md 目录：<repo>/docs/grammar
GRAMMAR_MD_DIR = Path(__file__).resolve().parents[3] / "docs" / "grammar"

# ============ 板块（L1） ============
BOARDS = [
    # (board_code, name, name_en, sort_order, description)
    ("part_of_speech", "词性篇", "Parts of Speech", 1, "认识十大词性，理解单词在句子中的位置、作用与协作关系"),
    ("sentence", "句子篇", "Sentences", 2, "句子成分、句子类型、五大基本句型与从句入门"),
    ("tense", "时态篇", "Tenses", 3, "小学六大时态：时间 × 状态，动词形式是核心"),
]

# ============ 文件 → L2 分类线配置 ============
# l2_items: (l2_code, l2_name, name_en, description)
# l2_switch: {块标题: l2_code}，块标题命中即开启新 L2（该块自身作为 L2 下第一个叶子）；
#            为空表示整个文件归属唯一 L2。
FILE_CONFIGS = [
    # ---------- 词性篇 ----------
    {"file": "名词线-样板.md", "board": "part_of_speech",
     "l2_items": [
         ("pos_intro", "词性入门", "Intro to Parts of Speech", "十大词性、五支词语队伍、整句协作与判断三步法"),
         ("noun", "名词", "Noun", "表示人、事物、地点或抽象概念的名称"),
     ],
     "l2_switch": {"词性篇": "pos_intro", "名词": "noun"}},
    {"file": "代词线.md", "board": "part_of_speech",
     "l2_items": [("pronoun", "代词", "Pronoun", "代替名词的词：人称、物主、指示、不定、反身、疑问、关系与相互代词")],
     "l2_switch": {}},
    {"file": "动词线.md", "board": "part_of_speech",
     "l2_items": [("verb", "动词", "Verb", "be 动词/实义动词/系动词/助动词/情态动词")],
     "l2_switch": {}},
    {"file": "形容词线.md", "board": "part_of_speech",
     "l2_items": [("adjective", "形容词", "Adjective", "修饰名词，含比较级与最高级")],
     "l2_switch": {}},
    {"file": "副词线.md", "board": "part_of_speech",
     "l2_items": [("adverb", "副词", "Adverb", "修饰动词/形容词，含程度副词与频率副词")],
     "l2_switch": {}},
    {"file": "冠词线.md", "board": "part_of_speech",
     "l2_items": [("article", "冠词", "Article", "不定冠词 a/an、定冠词 the 与零冠词")],
     "l2_switch": {}},
    {"file": "介词线.md", "board": "part_of_speech",
     "l2_items": [("preposition", "介词", "Preposition", "时间介词、方位介词与其他常用介词")],
     "l2_switch": {}},
    {"file": "连词线.md", "board": "part_of_speech",
     "l2_items": [("conjunction", "连词", "Conjunction", "并列连词与从属连词")],
     "l2_switch": {}},
    {"file": "数词与感叹词线.md", "board": "part_of_speech",
     "l2_items": [
         ("numeral", "数词", "Numeral", "基数词与序数词"),
         ("interjection", "感叹词", "Interjection", "表达情感的词：Oh/Wow/Well 等"),
     ],
     "l2_switch": {"数词": "numeral", "感叹词": "interjection"}},
    # ---------- 句子篇 ----------
    {"file": "句子成分线.md", "board": "sentence",
     "l2_items": [("sent_component", "句子成分", "Sentence Components", "主语/谓语/宾语/表语/定语/状语/补语")],
     "l2_switch": {}},
    {"file": "句子类型线.md", "board": "sentence",
     "l2_items": [("sent_type", "句子类型", "Sentence Types", "陈述句/疑问句/祈使句/感叹句及 There be、倒装")],
     "l2_switch": {}},
    {"file": "基本句型线.md", "board": "sentence",
     "l2_items": [("basic_pattern", "基本句型", "Basic Sentence Patterns", "五大基本句型：SV/SVO/SVP/SVOO/SVOC")],
     "l2_switch": {}},
    {"file": "复杂句型线.md", "board": "sentence",
     "l2_items": [("complex_pattern", "复杂句型", "Complex Sentences", "并列句与从句入门：宾语从句/状语从句")],
     "l2_switch": {}},
    # ---------- 时态篇 ----------
    {"file": "时态概览与动词形式.md", "board": "tense",
     "l2_items": [("tense_overview", "时态概览", "Tense Overview", "时态=时间×状态，六大时态总览与动词形式")],
     "l2_switch": {"时态概览": "tense_overview"}},
    {"file": "现在时系统.md", "board": "tense",
     "l2_items": [
         ("present_simple", "一般现在时", "Simple Present", "表习惯与事实，三单变化是核心"),
         ("present_continuous", "现在进行时", "Present Continuous", "be + V-ing，表正在发生"),
     ],
     "l2_switch": {"一般现在时": "present_simple", "现在进行时": "present_continuous"}},
    {"file": "过去时与将来时.md", "board": "tense",
     "l2_items": [
         ("past_simple", "一般过去时", "Simple Past", "表过去发生，规则 -ed 与不规则动词"),
         ("future_simple", "一般将来时", "Simple Future", "will 与 be going to 表将来"),
         ("past_continuous", "过去进行时", "Past Continuous", "was/were + V-ing，常与 when/while 连用"),
     ],
     "l2_switch": {"一般过去时": "past_simple", "一般将来时": "future_simple", "过去进行时": "past_continuous"}},
    {"file": "现在完成时与综合.md", "board": "tense",
     "l2_items": [
         ("present_perfect", "现在完成时", "Present Perfect", "have/has + 过去分词，表过去对现在的影响"),
         ("tense_contrast", "时态对比综合", "Tense Comparison", "易混时态辨析与六大时态综合对比"),
     ],
     "l2_switch": {"现在完成时": "present_perfect", "时态对比综合": "tense_contrast"}},
    {"file": "被动语态与语气.md", "board": "tense",
     "l2_items": [("passive_mood", "语态与语气", "Passive Voice & Mood", "选学：被动语态基础与 would/could 委婉表达")],
     "l2_switch": {"语态与语气": "passive_mood"}},
]


# ============ md 解析 ============

def _section_type(title: str) -> str:
    """按 ## 小节标题关键词映射 sections.type"""
    if re.search(r"常见错误|易错|易混", title):
        return "mistake"
    if "例句" in title:
        return "example"
    if re.search(r"口诀|记忆技巧|记忆", title):
        return "tip"
    return "rule"


def _finish_section(cur_sec: dict, cur_block: dict):
    """收尾当前 section：_buf → content"""
    if cur_sec is not None:
        cur_sec["content"] = cur_sec["_buf"].getvalue().strip()
        del cur_sec["_buf"]
        cur_block["sections"].append(cur_sec)


def parse_md_blocks(path: Path) -> list:
    """解析 md 文件为块列表: [{"name": 标题, "preamble": 首个##前文字, "sections": [...]}]

    - 跳过首个文档标题（"# 语法讲解..."）
    - "# X" 开启新块；块内 "## Y" 开启新 section；### 及以下保留在 content 原文中
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    blocks = []
    cur_block = None
    cur_sec = None
    preamble_buf = []
    title_skipped = False

    for line in lines:
        h1 = re.match(r"^# (.+?)\s*$", line)
        h2 = re.match(r"^## (.+?)\s*$", line)
        if h1:
            if not title_skipped:
                title_skipped = True  # 文档标题行，跳过
                continue
            # 收尾上一块
            if cur_block is not None:
                _finish_section(cur_sec, cur_block)
                cur_block["preamble"] = "\n".join(preamble_buf).strip()
                blocks.append(cur_block)
            cur_block = {"name": h1.group(1).strip(), "sections": []}
            cur_sec = None
            preamble_buf = []
        elif cur_block is None:
            continue  # 文档标题后、首个块之前的说明文字，忽略
        elif h2:
            _finish_section(cur_sec, cur_block)
            import io
            cur_sec = {"type": _section_type(h2.group(1)), "title": h2.group(1).strip(),
                       "content": "", "_buf": io.StringIO()}
        else:
            if cur_sec is not None:
                cur_sec["_buf"].write(line + "\n")
            else:
                preamble_buf.append(line)

    if cur_block is not None:
        _finish_section(cur_sec, cur_block)
        cur_block["preamble"] = "\n".join(preamble_buf).strip()
        blocks.append(cur_block)

    return blocks


def block_to_sections(block: dict) -> tuple:
    """块 → (description, sections JSON, explanation_generated)

    preamble（首个 ## 前的文字）作为首个 rule section（标题"简介"），
    其第一行非空文本作为 description。
    """
    sections = []
    description = None
    preamble = block.get("preamble", "")
    if preamble:
        sections.append({"type": "rule", "title": "简介", "content": preamble})
        first_line = next((l.strip() for l in preamble.splitlines() if l.strip()), "")
        description = first_line[:100] or None
    sections.extend(block.get("sections", []))
    return description, sections, bool(sections)


def build_topics() -> list:
    """构建全量 GrammarTopic 参数列表（L1 → L2 → L3）"""
    rows = []
    stats = {}  # board -> {"l2": n, "l3": n}

    for board_code, board_name, board_en, board_sort, board_desc in BOARDS:
        rows.append(dict(code=board_code, parent_code=None, board=board_code,
                         name=board_name, name_en=board_en, level=1,
                         sort_order=board_sort, description=board_desc))
        stats[board_code] = {"l2": 0, "l3": 0}

    for fc in FILE_CONFIGS:
        path = GRAMMAR_MD_DIR / fc["file"]
        if not path.exists():
            raise FileNotFoundError(f"md 文件不存在: {path}")
        blocks = parse_md_blocks(path)
        l2_meta = {code: (name, en, desc) for code, name, en, desc in fc["l2_items"]}

        # 块 → L2 归属
        current_l2 = fc["l2_items"][0][0] if not fc["l2_switch"] else None
        l2_order = []  # 保持 L2 出现顺序
        grouped = {}   # l2_code -> [block]
        for block in blocks:
            if fc["l2_switch"] and block["name"] in fc["l2_switch"]:
                current_l2 = fc["l2_switch"][block["name"]]
                if current_l2 not in grouped:
                    l2_order.append(current_l2)
                    grouped[current_l2] = []
            if current_l2 is None:
                raise ValueError(f"{fc['file']}: 块 '{block['name']}' 无法归属 L2（l2_switch 缺失首块映射）")
            if current_l2 not in grouped:
                l2_order.append(current_l2)
                grouped[current_l2] = []
            grouped[current_l2].append(block)

        board = fc["board"]
        for l2_code in l2_order:
            name, en, desc = l2_meta[l2_code]
            l2_sort = sum(1 for r in rows if r["board"] == board and r["level"] == 2) + 1
            rows.append(dict(code=l2_code, parent_code=board, board=board,
                             name=name, name_en=en, level=2,
                             sort_order=l2_sort, description=desc))
            stats[board]["l2"] += 1
            for i, block in enumerate(grouped[l2_code], start=1):
                description, sections, generated = block_to_sections(block)
                rows.append(dict(
                    code=f"{l2_code}_{i:02d}", parent_code=l2_code, board=board,
                    name=block["name"], name_en=None, level=3,
                    sort_order=i, description=description,
                    sections=sections, explanation_generated=generated))
                stats[board]["l3"] += 1

    return rows, stats


# ============ 入库 ============

async def run(apply: bool):
    rows, stats = build_topics()
    total_l3 = sum(s["l3"] for s in stats.values())
    print(f"解析结果：{len(rows)} 行（L1=3, L2={sum(s['l2'] for s in stats.values())}, L3={total_l3}）")
    for board_code, board_name, _, _, _ in BOARDS:
        s = stats[board_code]
        print(f"  {board_name}: {s['l2']} 个分类线, {s['l3']} 个知识点")

    # 校验：code 唯一
    codes = [r["code"] for r in rows]
    dup = {c for c in codes if codes.count(c) > 1}
    if dup:
        raise ValueError(f"code 重复: {dup}")

    # sections 覆盖检查
    no_sec = [r["code"] for r in rows if r["level"] == 3 and not r.get("sections")]
    if no_sec:
        print(f"  ⚠️ {len(no_sec)} 个叶子无讲解内容: {no_sec}")

    if not apply:
        print("\n[dry-run] 未写库。加 --apply 正式导入。")
        # 抽样打印
        for r in rows:
            if r["level"] == 3 and r.get("sections"):
                print(f"\n抽样 [{r['code']}] {r['name']}: {len(r['sections'])} 个 section")
                for s in r["sections"][:3]:
                    print(f"  - ({s['type']}) {s['title']}: {s['content'][:60]}...")
                break
        return

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    async with AsyncSessionLocal() as session:
        grammar_board_codes = [board_code for board_code, *_ in BOARDS]
        existing = (await session.execute(
            select(GrammarTopic).where(GrammarTopic.board.in_(grammar_board_codes))
        )).scalars().all()
        if existing:
            print(f"\n清除旧语法知识点 {len(existing)} 条（仅重建三大语法板块）...")
            await session.execute(
                delete(GrammarTopic).where(GrammarTopic.board.in_(grammar_board_codes))
            )
        for r in rows:
            session.add(GrammarTopic(**r))
        await session.commit()
    print(f"✅ 已导入 {len(rows)} 条（L3 知识点 {total_l3} 个，讲解内容随 md 同步）")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="正式写库")
    mode.add_argument("--dry-run", action="store_true", help="仅解析和校验，不写数据库（默认行为）")
    args = parser.parse_args()
    asyncio.run(run(apply=args.apply))
