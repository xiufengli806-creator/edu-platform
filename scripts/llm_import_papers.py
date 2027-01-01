#!/usr/bin/env python3
"""
LLM 辅助试题解析入库脚本 v2

改进：
1. LLM 二次校验 — 解析后再验证答案-题目一致性
2. 规则校验 — 选择题答案范围、填空题空数匹配、空答案标记
3. 图片提取 — 从 .docx 中提取嵌入图片，上传到平台并关联到题目

用法：
    python3 scripts/llm_import_papers.py --dry-run          # 试跑，不写库
    python3 scripts/llm_import_papers.py                     # 正式入库
    python3 scripts/llm_import_papers.py --limit 2           # 只处理前2套试卷
    python3 scripts/llm_import_papers.py --list              # 列出可用试卷
    python3 scripts/llm_import_papers.py --verify-only       # 只校验已入库的题目
"""
import os
import sys
import json
import sqlite3
import uuid
import re
import time
import shutil
import hashlib
import asyncio
import argparse
import zipfile
import httpx
from datetime import datetime
from collections import defaultdict

# ── 路径 ──
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SCRIPT_DIR)
BACKEND_DIR = os.path.join(PROJECT_DIR, "backend")
PAPERS_DIR = os.path.join(SCRIPT_DIR, "output", "papers")
DB_PATH = os.path.join(BACKEND_DIR, "ai_learning.db")
UPLOADS_DIR = os.path.join(BACKEND_DIR, "uploads")
QUESTION_IMG_DIR = os.path.join(UPLOADS_DIR, "question-images")

sys.path.insert(0, BACKEND_DIR)

# ── 常量 ──
TEACHER_ID = "13ad9f2c-bad8-4aad-acf4-70c9a06e9592"

SUBJECT_MAP = {"语文": "ZH", "数学": "MA", "英语": "EN"}

GRADE_LEVELS = {
    1: ["一年上", "一年下"],
    2: ["二年上", "二年下"],
    3: ["三年上", "三年下"],
    4: ["四年上", "四年下"],
    5: ["五年上", "五年下"],
    6: ["六年上", "六年下"],
}

# ── 从 .env 读取 AI 配置 ──
def load_env():
    env_path = os.path.join(BACKEND_DIR, ".env")
    env = {}
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if "=" in line and not line.startswith("#"):
                    k, v = line.split("=", 1)
                    env[k.strip()] = v.strip().strip('"').strip("'")
    return env

ENV = load_env()
AI_API_KEY = ENV.get("AI_API_KEY", "")
AI_API_URL = ENV.get("AI_API_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
AI_MODEL = ENV.get("AI_MODEL", "qwen-plus")
AI_VISION_MODEL = ENV.get("AI_VISION_MODEL", "qwen3.5-plus")  # 原生多模态模型

# 解析缓存目录（按试卷内容 hash 缓存 LLM 解析结果，重跑秒开）
CACHE_DIR = os.path.join(SCRIPT_DIR, "output", ".cache")

# 共享 HTTP client（避免每次调用重建连接）
_shared_client: httpx.AsyncClient = None


def get_client() -> httpx.AsyncClient:
    """获取共享 AsyncClient（模块级复用，减少 TLS 握手开销）"""
    global _shared_client
    if _shared_client is None:
        _shared_client = httpx.AsyncClient(timeout=60.0)
    return _shared_client


async def close_client():
    """关闭共享 client（run 结束时调用）"""
    global _shared_client
    if _shared_client is not None:
        await _shared_client.aclose()
        _shared_client = None


# ═══════════════════════════════════════════
#  LLM 调用
# ═══════════════════════════════════════════

PARSE_PROMPT = """你是一位资深的小学教育专家，擅长解析试题。请仔细分析以下试题文本，逐题提取结构化信息。

## 试题信息
学科: {subject}  年级: {grade}年级
试卷名: {paper_name}

## 试题文本
{text}

## 要求
请逐题解析，严格按以下 JSON 数组格式输出，不要输出任何多余文字：
```json
[
  {{
    "question_type": "choice 或 fill_blank 或 short_answer 或 essay",
    "stem": "完整题干文本（含题目要求）",
    "options": ["A. xxx", "B. xxx", "C. xxx", "D. xxx"],
    "answer": "正确答案（选择题填字母如A，填空题填答案，简答/作文填要点）",
    "analysis": "解析说明（简要解释为什么这个答案正确）",
    "difficulty": 3,
    "knowledge_points": ["知识点1", "知识点2"],
    "needs_image": false
  }}
]
```

注意事项：
1. question_type 判断规则：有选项的是 choice，有明确填空横线的是 fill_blank，需要简短回答的是 short_answer，需要写作文/长篇回答的是 essay
2. stem 必须完整保留原题内容，不要截断
3. options 只在选择题中填写，其他题型填 null
4. answer 必须与原题给出的答案一致，如果原文有"答案"/"参考答案"等标注请以此为准
5. difficulty 从1到5评估：1=非常简单(基础识记)，2=较简单(简单应用)，3=中等(综合理解)，4=较难(综合分析)，5=很难(创新拓展)
6. knowledge_points 填写该题考察的知识点名称（中文短语），2-3个即可
7. 必须解析每一道题，不能遗漏
8. needs_image 判定标准（重要）：仅当题目必须引用试卷中的插图/图形/图表才能作答时设为 true，例如“看图列式”“观察下图”“右图表示”“统计图表”“数图形（题干未给出图形数据）”、选项内容来自图片等。若题干已包含完整数据或情境描述（如“已知上衣56元，T恤42元”、人数、价格、表格数据已列出），即使生活中常见配图也设为 false——这类题脱离插图可完整作答。判断标准：脱离试卷插图后，用户仅凭题干文字能否完整作答？能 → false；不能 → true
9. 如果学科是英语且题目属于听力部分（如"听音，选出...""听录音...""听力部分"），跳过不解析，这些题目不需要入库
10. 如果题干文字不完整（如只有题号和分数【七、  ，             。（8分）】，引导语缺失），必须根据题目内容（如选项、填空内容、例子）推断并补全题干引导语，使题干完整可读，例如补全为【七、给加点字选择正确的读音，打√。（8分）】"""

VERIFY_PROMPT = """你是一位严谨的试题审核专家。请逐题检查以下试题的答案是否正确、与题目是否匹配。

## 待审核题目
{questions_text}

## 要求
对每道题进行审核，严格按以下 JSON 数组格式输出：
```json
[
  {{
    "index": 1,
    "verdict": "ok 或 wrong 或 uncertain",
    "corrected_answer": "如果verdict是wrong，给出修正后的答案；否则填null",
    "reason": "简要说明审核判断理由"
  }}
]
```

审核规则：
1. 选择题：答案字母必须在选项范围内（如只有ABCD四个选项，答案不能是E）
2. 填空题：多个空的答案数量要与空数匹配
3. 计算题：验算答案是否正确（代入原题验证）
4. 应用题：答案的单位和数量级是否合理
5. 如果题目明显需要图片但缺失（如"看图列式"），标记为 uncertain 并说明
6. 如果答案正确，verdict 填 ok
7. 如果答案明显错误，verdict 填 wrong 并给出 corrected_answer
8. 阅读理解/短文题：答案必须基于题干中的短文原文核对，能在短文中直接找到依据（如数字、颜色、方位词）即为正确，判 ok；只有确实无法判断才判 uncertain
9. 如果无法确定（如缺图），verdict 填 uncertain"""


async def call_llm(prompt: str, max_tokens: int = 4000, system_msg: str = None) -> str:
    """调用通义千问 API"""
    if not system_msg:
        system_msg = "你是一位资深的小学教育专家，擅长精准解析试题结构。请严格按照JSON格式输出，不要输出任何多余说明文字。"
    client = get_client()
    try:
        # 文本模型解析/校验可能输出 4000-6000 tokens，需比 VLM 更长的超时
        response = await client.post(
            f"{AI_API_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": AI_MODEL,
                "messages": [
                    {"role": "system", "content": system_msg},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.0,
                "max_tokens": max_tokens,
            },
            timeout=httpx.Timeout(150.0),
        )
    except httpx.HTTPError:
        raise
    if response.status_code != 200:
        raise ValueError(f"AI API 调用失败: {response.status_code} - {response.text[:300]}")
    return response.json()["choices"][0]["message"]["content"]


async def call_vision_llm(messages: list, max_tokens: int = 3000) -> str:
    """调用多模态大模型（支持图片输入）
    
    messages: OpenAI 格式的消息列表，content 可以是字符串或包含 text/image_url 的数组
    """
    client = get_client()
    try:
        response = await client.post(
            f"{AI_API_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": AI_VISION_MODEL,
                "messages": messages,
                "temperature": 0.0,
                "max_tokens": max_tokens,
            },
        )
    except httpx.HTTPError:
        raise
    if response.status_code != 200:
        raise ValueError(f"Vision API 调用失败: {response.status_code} - {response.text[:300]}")
    return response.json()["choices"][0]["message"]["content"]


def extract_json(text: str) -> list:
    """从 LLM 返回中提取 JSON 数组"""
    m = re.search(r'```json\s*([\s\S]*?)\s*```', text)
    if m:
        text = m.group(1)
    else:
        m = re.search(r'\[[\s\S]*\]', text)
        if m:
            text = m.group(0)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        # 容错：清除控制字符后重试
        cleaned = re.sub(r'[\x00-\x1f\x7f]', '', text)
        try:
            data = json.loads(cleaned)
        except json.JSONDecodeError:
            raise ValueError("无法解析 LLM 返回的 JSON") from None
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for v in data.values():
            if isinstance(v, list):
                return v
    raise ValueError("无法从 LLM 返回中提取题目列表")


# ═══════════════════════════════════════════
#  规则校验（不调 LLM，纯本地检查）
# ═══════════════════════════════════════════

def rule_validate(parsed_questions: list) -> list:
    """对解析结果做规则校验，返回带校验标记的题目列表
    
    检查项：
    - 选择题答案必须在选项范围内
    - 填空题答案数量必须与空数匹配
    - 空答案标记为 incomplete
    - 答案超长（口算大题合并）标记为 merged
    """
    issues = []
    
    for i, q in enumerate(parsed_questions):
        q["_issues"] = []
        qtype = q.get("question_type", "")
        answer = str(q.get("answer", "")).strip()
        stem = q.get("stem", "")
        options = q.get("options") or []
        
        # 1. 空答案检查
        if not answer or answer in ("None", "null", "|", "||", "；"):
            q["_issues"].append("empty_answer")
        
        # 2. 选择题答案范围
        if qtype == "choice" and options:
            valid_letters = set()
            for opt in options:
                opt_str = str(opt).strip()
                if opt_str and opt_str[0].isalpha():
                    valid_letters.add(opt_str[0].upper())
            
            answer_letters = set()
            for ch in answer.upper():
                if ch.isalpha() and ch in valid_letters:
                    answer_letters.add(ch)
            
            # 答案中包含不在选项范围内的字母
            invalid = set(answer.upper()) - valid_letters - {" ", ",", "，", "、", ";", "；"}
            invalid = {c for c in invalid if c.isalpha()}
            if invalid and answer_letters:
                q["_issues"].append(f"choice_answer_out_of_range:{invalid}")
        
        # 3. 填空题空数匹配
        if qtype == "fill_blank":
            # 数题干中的空（横线、括号等）
            blank_count = len(re.findall(r'[ _]{4,}|（\s*）|\(\s*\)', stem))
            if blank_count == 0:
                blank_count = stem.count("____") + stem.count("（  ）") + stem.count("(  )")
            
            if blank_count > 0:
                # 数答案中的分隔符
                answer_parts = re.split(r'[;；|,，、]', answer)
                answer_parts = [p.strip() for p in answer_parts if p.strip()]
                if len(answer_parts) > 1 and abs(len(answer_parts) - blank_count) > 1:
                    q["_issues"].append(f"blank_count_mismatch:blanks={blank_count},answers={len(answer_parts)}")
        
        # 4. 答案超长（可能是口算大题合并）
        if len(answer) > 150:
            q["_issues"].append("answer_too_long")
        
        # 5. 题目提到图片/图但无图
        image_keywords = ["看图", "如图", "下图", "观察下面", "各幅图", "示意图", "右图"]
        if any(kw in stem for kw in image_keywords):
            q["_needs_image"] = True
            if not answer or answer in ("None", "null", "|"):
                q["_issues"].append("needs_image_no_answer")
        
        if q["_issues"]:
            issues.append({"index": i, "stem": stem[:40], "issues": q["_issues"]})
    
    return issues


# ═══════════════════════════════════════════
#  LLM 二次校验
# ═══════════════════════════════════════════

async def verify_answers_with_llm(parsed_questions: list, batch_size: int = 10, concurrency: int = 6) -> list:
    """用 LLM 对解析结果做二次校验（批次并发执行，大幅提速）
    
    返回校验结果列表：[{index, verdict, corrected_answer, reason}, ...]
    """
    results = []
    sem = asyncio.Semaphore(concurrency)

    async def verify_batch(batch_start: int):
        async with sem:
            batch = parsed_questions[batch_start:batch_start + batch_size]

            questions_text_parts = []
            for j, q in enumerate(batch):
                idx = batch_start + j + 1
                qtype = q.get("question_type", "?")
                stem = q.get("stem", "")[:200]
                options = q.get("options") or []
                answer = str(q.get("answer", ""))[:100]

                part = f"### 第{idx}题\n题型: {qtype}\n题干: {stem}"
                if options:
                    part += "\n选项: " + " / ".join(str(o) for o in options[:6])
                part += f"\n原答案: {answer}"
                questions_text_parts.append(part)

            prompt = VERIFY_PROMPT.format(questions_text="\n\n".join(questions_text_parts))

            try:
                response = await call_llm(
                    prompt, max_tokens=3000,
                    system_msg="你是一位严谨的试题审核专家。请严格按照JSON数组格式输出，不要输出多余文字。"
                )
                batch_results = extract_json(response)
            except Exception as e:
                # 网络波动/JSON 解析失败时重试一次
                print(f"      ⚠️ LLM 校验批次失败: {e}，重试一次...")
                await asyncio.sleep(2)
                try:
                    response = await call_llm(
                        prompt, max_tokens=3000,
                        system_msg="你是一位严谨的试题审核专家。请严格按照JSON数组格式输出，不要输出多余文字。"
                    )
                    batch_results = extract_json(response)
                except Exception as e2:
                    print(f"      ⚠️ LLM 校验批次重试仍失败: {e2}")
                    return

            for item in batch_results:
                if not isinstance(item, dict):
                    continue
                # 调整 index 为全局索引
                local_idx = item.get("index", 0)
                if isinstance(local_idx, str) and local_idx.startswith("第"):
                    local_idx = int(re.search(r'\d+', local_idx).group()) - batch_start
                elif isinstance(local_idx, int):
                    local_idx = local_idx - 1  # 1-based -> 0-based
                else:
                    continue

                global_idx = batch_start + local_idx
                if 0 <= global_idx < len(parsed_questions):
                    results.append({
                        "index": global_idx,
                        "verdict": item.get("verdict", "uncertain"),
                        "corrected_answer": item.get("corrected_answer"),
                        "reason": item.get("reason", ""),
                    })

    await asyncio.gather(*(verify_batch(bs) for bs in range(0, len(parsed_questions), batch_size)))

    return results


# ═══════════════════════════════════════════
#  图片提取（基于文档结构精确定位）
# ═══════════════════════════════════════════

def extract_images_from_docx(docx_path: str, output_dir: str) -> list:
    """从 .docx 文件中提取嵌入的图片
    
    .docx 本质是 zip 文件，图片在 word/media/ 目录下
    
    返回: [(原始文件名, 保存路径), ...]
    """
    images = []
    
    if not os.path.exists(docx_path):
        return images
    
    ext = os.path.splitext(docx_path)[1].lower()
    if ext not in ('.docx', '.doc'):
        return images
    
    # .doc 格式不支持直接提取
    if ext == '.doc':
        return images
    
    os.makedirs(output_dir, exist_ok=True)
    
    try:
        with zipfile.ZipFile(docx_path, 'r') as z:
            for name in z.namelist():
                if name.startswith('word/media/'):
                    img_data = z.read(name)
                    img_name = os.path.basename(name)
                    if not img_name:
                        continue
                    
                    # 跳过 .wmf 格式（浏览器不支持）
                    if img_name.lower().endswith(('.wmf', '.emf')):
                        continue
                    
                    # 生成唯一文件名
                    save_name = f"{uuid.uuid4().hex[:12]}_{img_name}"
                    save_path = os.path.join(output_dir, save_name)
                    
                    with open(save_path, 'wb') as f:
                        f.write(img_data)
                    
                    images.append((img_name, save_path))
    except (zipfile.BadZipFile, Exception) as e:
        pass  # 非标准 docx 或损坏，忽略
    
    return images


def extract_images_with_context(docx_path: str, output_dir: str) -> list:
    """从 .docx 提取图片，并根据文档结构中的题号精确匹配到题目
    
    核心逻辑：遍历文档 body 元素，维护 current_question_num 状态，
    遇到图片时将其归属到当前题目。
    
    返回: [{'save_path', 'question_num', 'img_name'}, ...]
    """
    from docx import Document
    from docx.oxml.ns import qn
    
    results = []
    
    if not os.path.exists(docx_path):
        return results
    
    ext = os.path.splitext(docx_path)[1].lower()
    if ext != '.docx':
        return results
    
    os.makedirs(output_dir, exist_ok=True)
    
    try:
        doc = Document(docx_path)
        
        # 第一步：提取所有图片文件，建立路径映射
        img_file_map = {}  # 多种路径格式 -> save_path
        with zipfile.ZipFile(docx_path, 'r') as z:
            for name in z.namelist():
                if name.startswith('word/media/'):
                    img_name = os.path.basename(name)
                    if not img_name or img_name.lower().endswith(('.wmf', '.emf')):
                        continue
                    img_data = z.read(name)
                    if len(img_data) < 500:  # 跳过过小的装饰图标
                        continue
                    save_name = f"{uuid.uuid4().hex[:12]}_{img_name}"
                    save_path = os.path.join(output_dir, save_name)
                    with open(save_path, 'wb') as f:
                        f.write(img_data)
                    img_file_map[name] = save_path
                    img_file_map[img_name] = save_path
                    img_file_map[name.replace('word/', '')] = save_path
        
        # 第二步：遍历文档结构，维护当前题号，精确匹配图片
        current_question_num = None  # 当前题号
        in_answer_section = False    # 是否已进入答案区域
        
        # 支持中文数字大题号（一、二、三...）映射到数字
        CN_NUMS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
                    "十一": 11, "十二": 12, "十三": 13, "十四": 14, "十五": 15, "十六": 16, "十七": 17, "十八": 18,
                    "十九": 19, "二十": 20, "二十一": 21, "二十二": 22, "二十三": 23, "二十四": 24, "二十五": 25}
        
        for element in doc.element.body:
            tag = element.tag.split('}')[-1] if '}' in element.tag else element.tag
            
            if tag != 'p':
                continue
            
            # 获取段落完整文本
            full_text = ''.join(node.text or '' for node in element.iter() if node.text).strip()
            
            # 检测是否进入答案区域（答案段落通常以 "题号．【答案】" 开头）
            if re.match(r'^\d+[．.]\s*【答案】', full_text):
                in_answer_section = True
                continue
            
            if in_answer_section:
                continue  # 答案区域的图片不处理
            
            # 检查段落是否包含主题号（如 "1．" "12．" "1、" 等，排除子项 "(1)" "（2）"）
            q_match = re.match(r'^[\s]*(\d+)\s*[．.、]', full_text)
            if q_match:
                num = int(q_match.group(1))
                if 1 <= num <= 100:
                    current_question_num = num
            else:
                # 支持中文大题号（一、二、三、...）：如 "一、我会连"
                cn_match = re.match(r'^[\s]*([一二三四五六七八九十]+)\s*[、．.，,]', full_text)
                if cn_match:
                    cn_num = CN_NUMS.get(cn_match.group(1))
                    if cn_num:
                        current_question_num = cn_num * 1000  # 用 1000 基数避免与数字题号冲突
            
            # 检查段落中是否有图片
            drawings = element.findall('.//' + qn('wp:inline')) + element.findall('.//' + qn('wp:anchor'))
            
            if drawings and current_question_num is not None:
                for drawing in drawings:
                    blip = drawing.find('.//' + qn('a:blip'))
                    if blip is None:
                        continue
                    embed = blip.get(qn('r:embed'))
                    if not embed:
                        continue
                    try:
                        rel = doc.part.rels[embed]
                        img_part_name = rel.target_ref
                        if img_part_name in img_file_map:
                            results.append({
                                'save_path': img_file_map[img_part_name],
                                'question_num': current_question_num,
                                'img_name': os.path.basename(img_part_name),
                            })
                    except (KeyError, Exception):
                        pass
    
    except Exception as e:
        print(f"      ⚠️ 解析 docx 结构失败: {e}")
    
    return results


def match_images_to_questions(img_contexts: list, parsed_questions: list) -> dict:
    """根据图片的 question_num 匹配到对应题目
    
    img_contexts: [{'save_path', 'question_num', 'img_name'}, ...]
    parsed_questions: LLM 解析后的题目列表
    
    返回: {question_index: [save_path, ...]}
    """
    import re
    
    image_urls = {}
    
    if not img_contexts or not parsed_questions:
        return image_urls
    
    # 中文数字大题号映射
    CN_NUMS = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10,
                "十一": 11, "十二": 12, "十三": 13, "十四": 14, "十五": 15, "十六": 16, "十七": 17, "十八": 18,
                "十九": 19, "二十": 20, "二十一": 21, "二十二": 22, "二十三": 23, "二十四": 24, "二十五": 25}
    
    # 建立题号 -> 题目索引的映射（支持数字题号和中文大题号）
    num_to_idx = {}
    for i, q in enumerate(parsed_questions):
        stem = q.get("stem", "")
        # 数字题号
        m = re.match(r'^[\s]*(\d+)\s*[．.、]', stem)
        if m:
            num = int(m.group(1))
            num_to_idx[num] = i
            continue
        # 中文大题号（一、二、...）
        cn_m = re.match(r'^[\s]*([一二三四五六七八九十]+)\s*[、．.，,]', stem)
        if cn_m:
            cn_num = CN_NUMS.get(cn_m.group(1))
            if cn_num:
                num_to_idx[cn_num * 1000] = i
    
    # 直接按 question_num 匹配
    for img_ctx in img_contexts:
        q_num = img_ctx.get('question_num')
        save_path = img_ctx['save_path']
        
        if q_num is not None and q_num in num_to_idx:
            idx = num_to_idx[q_num]
            image_urls.setdefault(idx, []).append(save_path)
    
    return image_urls


# ═══════════════════════════════════════════
#  多模态校验（用视觉模型验证图片题）
# ═══════════════════════════════════════════

import base64


def parse_vlm_response(text: str) -> dict:
    """解析 VLM 返回的 JSON 对象（单个对象，不是数组）"""
    # 尝试从 markdown 代码块中提取
    m = re.search(r'```json\s*([\s\S]*?)\s*```', text)
    if m:
        text_to_parse = m.group(1)
    else:
        # 尝试直接找 JSON 对象
        m = re.search(r'\{[\s\S]*\}', text)
        if m:
            text_to_parse = m.group(0)
        else:
            return None
    
    try:
        data = json.loads(text_to_parse)
        if isinstance(data, dict):
            return data
        if isinstance(data, list) and len(data) > 0:
            return data[0]
    except json.JSONDecodeError:
        pass
    return None


VISION_VERIFY_PROMPT = """你是一位专业的小学试题审核专家。现在给你一张试卷中的配图，以及配图前后的几道题目。

请仔细观察图片内容，然后判断：
1. 这张图片最应该属于哪道题？（根据图片内容和题目要求判断）
2. 当前归属是否正确？
3. 图片中的内容是否与题目描述一致？

## 配图前后的题目
{context_text}

## 当前归属
第{target_num}题（带图）

## 要求
请按以下 JSON 格式输出：
```json
{{
  "image_belongs_to": "图片应该属于第几题，填数字",
  "current_match_correct": true或false,
  "image_content_match": true或false,
  "reason": "简要说明判断理由",
  "suggested_fix": "如果不匹配，给出修正建议；否则填null"
}}
```"""


async def verify_image_questions_with_vlm(
    parsed_questions: list,
    image_urls: dict,
    batch_context: int = 3,
) -> list:
    """用多模态模型校验图片题的匹配性
    
    对每道带图片的题，取上下各 batch_context 道题作为上下文，
    把图片发给视觉模型，让它判断图片归属是否正确。
    
    返回: [{question_index, image_belongs_to, current_match_correct, 
            image_content_match, reason, suggested_fix}, ...]
    """
    results = []
    sem = asyncio.Semaphore(6)
    
    if not image_urls or not parsed_questions:
        return results
    
    # 收集所有带图片的题目索引
    image_indices = sorted(image_urls.keys())
    
    async def verify_one(idx: int):
        """校验单道带图题（并发执行）"""
        async with sem:
            if idx >= len(parsed_questions):
                return
    
            paths = image_urls[idx]
            if not paths:
                return
    
            target_q = parsed_questions[idx]
            target_stem = target_q.get("stem", "")
            target_num_match = re.match(r'^[\s]*(\d+)', target_stem)
            target_num = int(target_num_match.group(1)) if target_num_match else (idx + 1)
    
            # 构建上下文题目文本（上下各取 batch_context 道）
            context_parts = []
            start = max(0, idx - batch_context)
            end = min(len(parsed_questions), idx + batch_context + 1)
    
            for ci in range(start, end):
                cq = parsed_questions[ci]
                c_stem = cq.get("stem", "")[:150]
                c_options = cq.get("options") or []
                c_answer = str(cq.get("answer", ""))[:50]
                marker = " ◀◀◀ 【配图题】" if ci == idx else ""
    
                part = f"第{ci+1}题: {c_stem}"
                if c_options:
                    part += "\n  选项: " + " / ".join(str(o) for o in c_options[:4])
                part += f"\n  参考答案: {c_answer}{marker}"
                context_parts.append(part)
    
            context_text = "\n\n".join(context_parts)
    
            # 构建多模态消息（只校验主图：每题第 1 张为 VLM 命中的图，其余为共享候选图不参与归属校验）
            content_parts = []
            
            # 先加图片（仅主图）
            for p in paths[:1]:
                img_path = p
                # 如果是 URL 格式，转为本地文件读取
                if p.startswith("/uploads/"):
                    img_path = os.path.join(UPLOADS_DIR, p.replace("/uploads/", ""))
    
                if os.path.exists(img_path):
                    with open(img_path, "rb") as f:
                        img_data = f.read()
                    b64 = base64.b64encode(img_data).decode()
                    # 推断 MIME 类型
                    ext = os.path.splitext(img_path)[1].lower()
                    mime = {"png": "image/png", "jpg": "image/jpeg",
                            "jpeg": "image/jpeg", "gif": "image/gif"}.get(ext.lstrip("."), "image/png")
                    content_parts.append({
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}"}
                    })
    
            # 再加文本
            prompt = VISION_VERIFY_PROMPT.format(
                context_text=context_text,
                target_num=target_num,
            )
            content_parts.append({"type": "text", "text": prompt})
    
            messages = [
                {"role": "system", "content": "你是一位严谨的试题审核专家，擅长通过观察图片内容来判断图片与题目的匹配关系。请严格按JSON格式输出。"},
                {"role": "user", "content": content_parts},
            ]
    
            try:
                response = await call_vision_llm(messages)
                # VLM 返回的是单个 JSON 对象，不是数组
                result = parse_vlm_response(response)
    
                if result:
                    results.append({
                        "question_index": idx,
                        "image_belongs_to": result.get("image_belongs_to", target_num),
                        "current_match_correct": result.get("current_match_correct", True),
                        "image_content_match": result.get("image_content_match", True),
                        "reason": result.get("reason", ""),
                        "suggested_fix": result.get("suggested_fix"),
                    })
                else:
                    print(f"      ⚠️ 第{target_num}题 VLM 返回解析失败")
            except Exception as e:
                print(f"      ⚠️ 多模态校验第{target_num}题失败: {e}")
    
    await asyncio.gather(*(verify_one(idx) for idx in image_indices))
    
    # 按题目顺序排序，保证日志可读
    results.sort(key=lambda r: r["question_index"])
    return results


def find_docx_in_paper(paper_dir: str) -> str:
    """在试卷目录中查找 .docx 或 .doc 文件（优先 .docx）"""
    doc_source_dir = os.path.join(paper_dir, "doc", "source")
    if not os.path.isdir(doc_source_dir):
        return ""
    
    files = os.listdir(doc_source_dir)
    for f in files:
        if f.lower().endswith('.docx'):
            return os.path.join(doc_source_dir, f)
    for f in files:
        if f.lower().endswith('.doc'):
            return os.path.join(doc_source_dir, f)
    return ""


def _scan_valid_images(doc_path: str, verbose: bool = False) -> list:
    """扫描 .doc 中验证可解码的图片，返回 [(img_data, fext), ...]。
    与 extract_images_from_doc 共用同一套严格判定（魔数 + PIL 解码验证），
    避免 .doc 二进制中的假图片（OLE 包装/损坏字节）造成误报。"""
    images = []
    if not os.path.exists(doc_path):
        return images
    if os.path.splitext(doc_path)[1].lower() != '.doc':
        return images
    with open(doc_path, 'rb') as f:
        data = f.read()
    if not data:
        return images

    # 扫描 JPEG/PNG/GIF 魔数
    found = []  # (start, end, ext)
    for start_marker, end_marker, fext in [
        (b'\xff\xd8\xff', b'\xff\xd9', 'jpg'),
        (b'\x89PNG\r\n\x1a\n', b'IEND', 'png'),
        (b'GIF8', b'\x00\x3b', 'gif'),
    ]:
        pos = 0
        while True:
            s = data.find(start_marker, pos)
            if s < 0:
                break
            e = data.find(end_marker, s)
            if e < 0:
                break
            e += len(end_marker)
            found.append((s, e, fext))
            pos = e

    # 扫描 BMP（解析文件头校验，避免误报）
    import struct
    pos = 0
    while True:
        s = data.find(b'BM', pos)
        if s < 0:
            break
        try:
            size = struct.unpack('<I', data[s+2:s+6])[0]
            off = struct.unpack('<I', data[s+10:s+14])[0]
            if 0 < size <= len(data) and 0 < off < size:
                found.append((s, s + size, 'bmp'))
                pos = s + size
                continue
        except Exception:
            pass
        pos = s + 4

    # 按偏移排序，去掉被大区间完全包含的重叠区间
    found.sort(key=lambda x: x[0])
    filtered = []
    for s, e, fext in found:
        if filtered and s >= filtered[-1][0] and e <= filtered[-1][1]:
            continue
        filtered.append((s, e, fext))

    # PIL 解码验证，损坏的丢弃
    for i, (s, e, fext) in enumerate(filtered, 1):
        img_data = data[s:e]
        if len(img_data) < 100:
            continue
        try:
            from PIL import Image
            import io
            im = Image.open(io.BytesIO(img_data))
            im.load()
        except Exception:
            if verbose:
                print(f"      ⚠️ 跳过损坏图片 {i:03d}.{fext} ({len(img_data)} bytes)")
            continue
        images.append((img_data, fext))
    return images


def detect_doc_has_images(doc_path: str) -> bool:
    """检测 Word 文档是否内嵌有效图片（纯文本模式用于快速过滤带图试卷）。
    .docx: 检查 zip 内 word/media/；.doc: 复用 _scan_valid_images 严格判定。"""
    if not doc_path or not os.path.exists(doc_path):
        return False
    ext = os.path.splitext(doc_path)[1].lower()
    try:
        if ext == ".docx":
            import zipfile
            with zipfile.ZipFile(doc_path) as zf:
                return any(n.startswith("word/media/") and not n.endswith("/")
                           for n in zf.namelist())
        return len(_scan_valid_images(doc_path)) > 0
    except Exception:
        return False


def stem_needs_image(stem: str) -> bool:
    """判断题干是否依赖图片作答（纯文本模式下此类题无法完整作答，直接剔除）。
    含两层特征：通用图片引用词（如图/题图/拼图等）+ 数学图形/人民币/涂色类强特征
    （这类题题干常无"看图"字样但必须有图才能作答，如拼一拼、数图形、人民币配图）。"""
    if not stem:
        return False
    for kw in ("看图", "看图片", "观察图片", "根据图片", "据图片", "与图片", "图片相符",
               "选择相应的图片", "选出相应的图片", "选出与图片", "图片对应的", "看图画",
               "图片", "图画", "照片", "插图",
               # 图片引用词（数学/语文常见）
               "如图", "如右图", "如左图", "如下图所示", "如题图", "题图", "观察图形",
               "数图形", "拼出", "拼成", "拼组", "拼一拼", "拼图", "七巧板",
               "涂一涂", "涂色", "涂上颜色", "画一画",
               # 数学图片依赖强特征（图形计数/人民币/圈选/分类）
               "个三角形", "个长方形", "个正方形", "个圆形", "个圆", "个梯形",
               "认识人民币", "人民币", "元 角", "分一分", "圈一圈", "圈出",
               "数一数，填一填", "数一数,填一填", "想一想，填一填", "想一想,填一填",
               "摆一摆", "小棒图", "计数器图", "算珠图"):
        if kw in stem:
            return True
    low = stem.lower()
    for kw in ("look at the picture", "look at the pictures", "look and",
               "match the pictures", "in the picture", "pictures and"):
        if kw in low:
            return True
    return False


def extract_images_from_doc(doc_path: str, output_dir: str, paper_key: str = "") -> list:
    """从 .doc（Word 97-2003 二进制格式）中提取嵌入的图片（复用 _scan_valid_images）。
    paper_key: 试卷标识前缀，多套并行处理时避免 docimg_xxx.jpg 文件名冲突。
    返回: [(原文件名, 保存路径), ...]，按文档中出现顺序（文件偏移）排列。"""
    images = []
    if not os.path.exists(doc_path):
        return images
    if os.path.splitext(doc_path)[1].lower() != '.doc':
        return images

    os.makedirs(output_dir, exist_ok=True)
    valid = _scan_valid_images(doc_path, verbose=True)
    prefix = f"{paper_key}_" if paper_key else ""
    for i, (img_data, fext) in enumerate(valid, 1):
        img_name = f"{prefix}docimg_{i:03d}.{fext}"
        save_path = os.path.join(output_dir, img_name)
        with open(save_path, 'wb') as f:
            f.write(img_data)
        images.append((img_name, save_path))
    return images


DOC_IMAGE_MATCH_PROMPT = """以下是试卷中的候选题目列表：
__QUESTIONS__

以下是提取出的试卷图片（图片顺序与试卷原文一致，编号为 image_1 开始）：
__IMAGES__

请逐张观察图片，判断每张图片属于上面哪道题。有些图片可能属于听力部分、页眉页脚或与题目无关，这些填 0。
严格按 JSON 数组输出，格式：
[
  {"image_index": 1, "belongs_to_question": 2, "reason": "图片是粉色的小猪，对应题目2"},
  {"image_index": 2, "belongs_to_question": 0, "reason": "听力部分插图，与题目无关"}
]
belongs_to_question 填写题目序号（从1开始），与任何题目无关的图片填 0。"""


async def match_images_to_questions_with_vlm(parsed_questions: list, image_paths: list, batch_size: int = 3, concurrency: int = 8) -> dict:
    """用多模态模型把 .doc 提取的图片匹配到对应题目。
    .doc 图片无法按文档结构定位，将所有图片与候选题目一起发给视觉模型判断归属。
    返回 {question_index: [本地图片路径, ...]}"""
    # 候选图片题：LLM 标记需图 或 题干含图片特征
    cand_idx = []
    for i, q in enumerate(parsed_questions):
        stem = q.get("stem", "")
        if q.get("needs_image") or re.search(r'图片|图画|看图|相一致的图|picture|Picture', stem):
            cand_idx.append(i)
    if not cand_idx or not image_paths:
        return {}
    
    # 题目上下文文本
    question_lines = []
    for qi in cand_idx:
        q = parsed_questions[qi]
        opts = q.get("options") or []
        opt_txt = " / ".join(str(o) for o in opts[:6]) if opts else ""
        question_lines.append(
            f"题{len(question_lines)+1}: {q.get('stem','')[:150]}"
            + (f"\n  选项: {opt_txt}" if opt_txt else "")
            + f"\n  参考答案: {str(q.get('answer',''))[:50]}"
        )
    questions_text = "\n\n".join(question_lines)
    
    import base64
    matched = {}
    total = len(image_paths)
    sem = asyncio.Semaphore(concurrency)

    async def match_batch(bi: int):
        """处理单个批次：把批内图片发给 VLM 判断归属"""
        async with sem:
            batch = image_paths[bi:bi + batch_size]
            content_parts = []
            img_descs = []
            for j, p in enumerate(batch):
                with open(p, 'rb') as f:
                    img_data = f.read()
                b64 = base64.b64encode(img_data).decode()
                fext = os.path.splitext(p)[1].lower().lstrip('.')
                mime = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
                        "gif": "image/gif", "bmp": "image/bmp"}.get(fext, "image/jpeg")
                content_parts.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
                img_descs.append(f"image_{bi + j + 1}")

            prompt = DOC_IMAGE_MATCH_PROMPT.replace("__QUESTIONS__", questions_text).replace("__IMAGES__", ", ".join(img_descs))
            content_parts.append({"type": "text", "text": prompt})
            messages = [
                {"role": "system", "content": "你是小学试卷图片匹配专家，通过观察图片内容判断图片属于哪道题。"},
                {"role": "user", "content": content_parts},
            ]

            def parse_batch_response(response_text: str):
                """解析 VLM 批次返回，写入 matched（容错批内/全局编号）"""
                nonlocal matched
                results = extract_json(response_text)
                for item in results:
                    try:
                        img_idx = int(item.get("image_index", 0))
                        q_idx = int(item.get("belongs_to_question", 0))
                    except (TypeError, ValueError):
                        continue
                    if q_idx < 1 or q_idx > len(cand_idx):
                        continue
                    local_idx = img_idx - bi - 1
                    # 容错：VLM 可能使用批内编号（image_1 开始）而非全局编号
                    if not (0 <= local_idx < len(batch)):
                        local_idx = img_idx - 1
                    if 0 <= local_idx < len(batch):
                        qi = cand_idx[q_idx - 1]
                        if batch[local_idx] not in matched.get(qi, []):
                            matched.setdefault(qi, []).append(batch[local_idx])

            try:
                response = await call_vision_llm(messages)
                parse_batch_response(response)
                print(f"      批{bi//batch_size+1}: 匹配 {len(matched)} 张到题目")
            except Exception as e:
                # 超时/网络波动时重试一次
                import traceback
                traceback.print_exc()
                print(f"      ⚠️ VLM 图片匹配批次失败({e})，重试一次...")
                await asyncio.sleep(2)
                try:
                    response = await call_vision_llm(messages)
                    parse_batch_response(response)
                    print(f"      批{bi//batch_size+1}(重试): 匹配 {len(matched)} 张到题目")
                except Exception as e2:
                    print(f"      ⚠️ VLM 图片匹配批次重试仍失败: {e2}")

    await asyncio.gather(*(match_batch(bi) for bi in range(0, total, batch_size)))
    return matched


def share_group_images(image_urls: dict, parsed: list) -> dict:
    """同一大题（相同引导语）的小题共享全部候选图片。
    连线/图片匹配题：5 个小句共用 A-E 候选图，每题应展示完整候选图集合（如
    “把句子与相应的图片连起来”“选出与句子意思相一致的图片”）。
    按题面首行“引导语 + 数字编号”模式分组，组内图片去重合并后分发给每题。"""
    if not image_urls or not parsed:
        return image_urls
    groups = defaultdict(list)
    for idx, q in enumerate(parsed):
        stem = (q.get("stem") or "").strip()
        if not stem:
            continue
        first_line = stem.split("\n")[0]
        m = re.match(r'^(.*?)\s*\d+[.、．]', first_line)
        key = m.group(1).strip() if m else first_line[:30]
        groups[key].append(idx)

    new_urls = dict(image_urls)
    for key, idxs in groups.items():
        if len(idxs) < 2:
            continue
        # 组内图片合并：每题自己的主图排最前（保持原匹配顺序），再附加其他共享候选图
        shared_tail = []
        for idx in idxs:
            for u in image_urls.get(idx, []):
                if u not in shared_tail:
                    shared_tail.append(u)
        shared_tail.sort(key=lambda u: os.path.basename(u))
        if len(shared_tail) >= 2:
            for idx in idxs:
                # 标记为共享图组题（连线/图片匹配题）：配额策略直接放弃这类题
                parsed[idx]["_shared_group"] = True
                own = list(image_urls.get(idx, []))
                rest = [u for u in shared_tail if u not in own]
                new_urls[idx] = own + rest
    return new_urls


# ═══════════════════════════════════════════
#  知识点匹配
# ═══════════════════════════════════════════

def load_knowledge_points(subject_code: str, grade: int) -> list:
    """从数据库加载候选知识点"""
    conn = sqlite3.connect(DB_PATH)
    query = "SELECT id, name, code, dimension, level FROM knowledge_points WHERE subject = ?"
    params = [subject_code]

    if subject_code in ("MA", "ZH") and grade in GRADE_LEVELS:
        levels = GRADE_LEVELS[grade]
        placeholders = ",".join("?" * len(levels))
        query += f" AND level IN ({placeholders})"
        params.extend(levels)

    cur = conn.execute(query, params)
    kps = [{"id": r[0], "name": r[1], "code": r[2], "dimension": r[3], "level": r[4]} for r in cur.fetchall()]
    conn.close()
    return kps


def match_knowledge_points(llm_names: list, candidates: list) -> list:
    """将 LLM 输出的知识点名称匹配到数据库中的知识点"""
    if not llm_names or not candidates:
        return []

    # 候选知识点名称的别名列表（去掉"模块·"前缀和括号内容）
    kp_aliases = []
    for kp in candidates:
        raw = kp["name"]
        # 取 "·" 后部分作为核心名，如 "汉语拼音·单韵母（6个）" -> "单韵母"
        core = raw.split("·")[-1]
        # 去掉括号内容
        core = re.sub(r'[（(][^）)]*[）)]', '', core).strip()
        aliases = {raw, core, raw.replace("·", "")}
        kp_aliases.append((kp, aliases, core))

    matched = []
    for name in llm_names:
        name = str(name).strip()
        if not name:
            continue

        best_kp = None
        best_score = 0

        for kp, aliases, core in kp_aliases:
            # 1. 完全匹配
            if name in aliases or aliases == {name}:
                if 1.0 > best_score:
                    best_kp, best_score = kp, 1.0
                continue
            # 2. LLM 名称包含在候选名或核心名中
            if name in kp["name"] or name in core or core in name:
                score = 0.9 if len(name) >= 2 else 0.5
                if score > best_score:
                    best_kp, best_score = kp, score
                continue
            # 3. 字符重叠度（≥0.4 且名称较长时）
            if len(name) >= 3:
                name_chars = set(name)
                kp_chars = set(core or kp["name"])
                overlap = len(name_chars & kp_chars)
                score = overlap / max(len(name_chars | kp_chars), 1)
                if score > best_score and score > 0.4:
                    best_kp, best_score = kp, score

        if best_kp:
            matched.append(best_kp)

    seen = set()
    unique = []
    for kp in matched:
        if kp["id"] not in seen:
            seen.add(kp["id"])
            unique.append(kp)
    return unique[:3]


# ═══════════════════════════════════════════
#  质量门槛（严格过滤不可靠题目）
# ═══════════════════════════════════════════

def has_inline_options(stem: str) -> bool:
    """判断题干是否包含"内嵌选项"（LLM 归为 choice 但未提取 options 时用于降级保留）。
    特征：括号内有汉字/拼音/√（排除分数括号、纯数字/字母题号），
    或行内含空括号且该行有拼音/√（如 "感情qín（   ） qínɡ（   ）"）。"""
    if not stem:
        return False
    for line in stem.split("\n"):
        for m in re.finditer(r'[（(]([^（()）]{1,12})[）)]', line):
            content = m.group(1).strip()
            if not content or '分' in content:
                continue
            has_hanzi = bool(re.search(r'[\u4e00-\u9fff]', content))
            has_pinyin = bool(re.search(r'[a-zA-Zāáǎàōóǒòēéěèīíǐìūúǔùǖǘǚǜ]', content))
            has_tick = '√' in content
            if not (has_hanzi or has_pinyin or has_tick):
                continue
            # 纯数字/纯单字母（题号、序号）不算选项
            if re.fullmatch(r'[\dA-Za-z]{1,4}', content):
                continue
            return True
        # 空括号行 + 拼音/√ → 内嵌选音/选字（如 "感情qín（   ） qínɡ（   ）"）
        if re.search(r'[（(]\s*[）)]', line) and (re.search(r'[a-zA-Zāáǎàōóǒòēéěèīíǐìūúǔùǖǘǚǜ]', line) or '√' in line):
            return True
    return False


def quality_gate(parsed_questions: list, verify_results: list) -> tuple:
    """严格质量过滤，返回 (通过列表, 丢弃列表)
    
    丢弃规则（宁可丢弃也不入库错误数据）：
    1. 题干为空或过短（<10字符）
    2. 答案为空或无效
    3. LLM 校验 verdict=uncertain 且无图片支撑
    4. 选择题缺少选项
    5. 题干包含乱码特征
    6. 规则校验发现严重问题（空答案、需图无图）
    7. 多模态校验发现图片匹配错误
    """
    passed = []
    discarded = []
    
    for i, q in enumerate(parsed_questions):
        stem = q.get("stem", "").strip()
        answer = str(q.get("_corrected_answer") or q.get("answer", "")).strip()
        qtype = q.get("question_type", "")
        options = q.get("options") or []
        verdict = q.get("_verdict", "")
        issues = q.get("_issues", [])
        needs_img = q.get("needs_image", False) or q.get("_needs_image", False)
        
        reason = None
        
        # 1. 题干完整性
        if len(stem) < 10:
            reason = f"题干过短({len(stem)}字符)"
        elif stem.count("?") > 5 or stem.count("□") > 3:
            reason = "题干含大量乱码符号"
        else:
            # 题干残缺检测：首行只有题号+标点+分数（引导语缺失，如 "七、  ，             。（8分）"）
            first_line = stem.split("\n")[0]
            # 去掉题号、标点、空格、分数括号后剩余的“有效文字”
            effective = re.sub(r'^[\s\d一二三四五六七八九十]+[．.、]', '', first_line)
            effective = re.sub(r'[，。；：、（）()\s\d%分]+$', '', effective)
            effective = effective.strip('，。；：、（）() \t\n')
            # 若首行除题号、分数、标点外无其他文字（引导语缺失），且题干没有后续内容支撑 → 丢弃
            if not effective and len(stem.split("\n")) < 3:
                reason = f"题干引导语缺失: {first_line[:30]}"
        
        # 2. 答案完整性
        if not reason:
            if not answer or answer in ("None", "null", "|", "||", "；", "None"):
                reason = "答案为空"
        
        # 3. LLM 校验结果
        if not reason and verdict == "uncertain":
            # uncertain + 无图 = 不可靠
            if not needs_img:
                reason = "LLM校验存疑且无图片支撑"
        
        # 4. 选择题必须有选项
        if not reason and qtype == "choice" and len(options) < 2:
            # 语文常见"括号内嵌选项"题（如"当时（dānɡ  dànɡ）""（做 作）业""感情qín（   ）"），
            # LLM 可能归类 choice 但未提取 options。题干已含完整选项 → 降级为填空题保留。
            if has_inline_options(stem):
                q["question_type"] = "fill_blank"
                q["_downgraded_from_choice"] = True
                print(f"      ⚠️ choice缺选项→降级填空题: {stem[:40]}")
            else:
                reason = f"选择题缺少选项(仅{len(options)}个)"
        
        # 5. 严重规则问题
        if not reason:
            critical_issues = {"empty_answer", "needs_image_no_answer"}
            found_critical = [iss for iss in issues if iss in critical_issues or iss.startswith("needs_image")]
            if found_critical and not needs_img:
                reason = f"严重规则问题: {found_critical[0]}"
        
        # 6. 多模态校验结果（图片匹配错误则丢弃）
        if not reason:
            vlm_match = q.get("_vlm_match")
            if vlm_match is False:  # 明确标记为不匹配
                reason = f"多模态校验图片不匹配: {q.get('_vlm_reason', '')[:30]}"

        # 7. 连线/共享图组题直接放弃（题干+候选图结构复杂，识别准确率低，性价比低）
        if not reason and q.get("_shared_group"):
            reason = "连线/共享图组题直接放弃"

        # 8. 图片题必须 VLM 确认正确才入库（uncertain 图片题不再保留）
        if not reason and "_vlm_match" in q and q.get("_vlm_match") is not True:
            reason = f"图片题VLM未确认({q.get('_vlm_match')})"

        # 9. 题干含 3 个及以上独立问句，且答案段落数少于问句数 → 疑似多题粘连
        #    （LLM 把多道题合并成一道，部分问题没有对应答案；正常复合应用题
        #     答案段数与问句数匹配，不受影响）
        if not reason:
            qmark = stem.count("？") + stem.count("?")
            if qmark >= 3:
                _ans = str(q.get("_corrected_answer") or q.get("answer", ""))
                _segs = len(re.findall(r"[（(]\s*\d+\s*[）)]", _ans)) or _ans.count("答")
                if _segs < qmark:
                    reason = f"题干多问粘连({qmark}问/答案{_segs}段)"

        # 质量分（供批次配额排序用，分越低越优先保留）
        if not reason:
            score = 0
            if q.get("_verdict") != "ok":
                score += 1
            if q.get("_downgraded_from_choice"):
                score += 1
            ans = str(q.get("_corrected_answer") or q.get("answer", ""))
            if "需根据图片" in ans or "根据图片" in ans or ans.strip() in ("略", "略。"):
                score += 2
            q["_quality_score"] = score

        if reason:
            discarded.append({"index": i, "stem": stem[:40], "reason": reason})
        else:
            passed.append(q)
    
    return passed, discarded


def apply_quota(passed_all: list, choice_ratio: float = 0.90, fill_ratio: float = 0.05) -> tuple:
    """批次整体配额过滤（题库结构策略）。
    - choice 占比 ≥ choice_ratio（默认 90%）
    - fill_blank 占比 ≤ fill_ratio（默认 5%）
    - 其他题型（short_answer 等）占比 ≤ 剩余额度（默认 5%）
    超配额的题型按 _quality_score 排序，低分先丢（宁缺毋滥：试卷源充足，
    只保留高质量标准题型）。返回 (保留列表, 丢弃列表)。"""
    if not passed_all:
        return passed_all, []
    by_type = {}
    for q in passed_all:
        by_type.setdefault(q.get("question_type", "other"), []).append(q)

    choice = list(by_type.get("choice", []))
    # 允许的总保留数：保证 choice ≥ 90%（choice/total ≥ 0.9 → total ≤ floor(choice/0.9)）
    total_allowed = int(len(choice) / choice_ratio) if choice else 0
    total_allowed = min(total_allowed, len(passed_all))
    allowed_non_choice = max(total_allowed - len(choice), 0)
    allowed_fill = max(int(total_allowed * fill_ratio), 0)

    keep = list(choice)
    fill_items = list(by_type.get("fill_blank", []))
    other_items = [q for t, qs in by_type.items() if t not in ("choice", "fill_blank") for q in qs]

    # 排序：质量分低优先保留，同分时保留校验 verdict ok 的
    def sort_key(q):
        return (q.get("_quality_score", 0), 0 if q.get("_verdict") == "ok" else 1)
    fill_items.sort(key=sort_key)
    other_items.sort(key=sort_key)

    keep_fill = fill_items[:allowed_fill] if allowed_fill > 0 else []
    remain = max(allowed_non_choice - len(keep_fill), 0)
    keep_other = other_items[:remain] if remain > 0 else []

    keep += keep_fill + keep_other
    kept_ids = {id(q) for q in keep}
    discarded = [q for q in passed_all if id(q) not in kept_ids]
    return keep, discarded


# ═══════════════════════════════════════════
#  主流程
# ═══════════════════════════════════════════

def find_available_papers() -> dict:
    available = {}
    for subject_dir in sorted(os.listdir(PAPERS_DIR)):
        subject_path = os.path.join(PAPERS_DIR, subject_dir)
        if not os.path.isdir(subject_path):
            continue
        for paper_dir in sorted(os.listdir(subject_path)):
            content_file = os.path.join(subject_path, paper_dir, "content.txt")
            if os.path.exists(content_file):
                size = os.path.getsize(content_file)
                if size > 500:
                    available.setdefault(subject_dir, []).append((paper_dir, size))
    return available


def parse_paper_info(subject_dir: str):
    for subject_name, subject_code in SUBJECT_MAP.items():
        if subject_name in subject_dir:
            grade_str = subject_dir.replace(subject_name, "")
            try:
                grade = int(grade_str.replace("年级", ""))
                return subject_name, subject_code, grade
            except ValueError:
                pass
    return None, None, None


def detect_missing_guidance(stem: str) -> bool:
    """判断题干引导语是否缺失。
    两种情况：首行只有题号+标点+分数（如 "七、  ，             。（8分）"），
    或首行只有标点符号+分数（如 "，     “√”。（6分）"、" “____” 。（7分）"）"""
    if not stem or "\n" not in stem:
        return False
    first_line = stem.split("\n")[0]
    head = re.sub(r'^[\s\d一二三四五六七八九十]+[．.、]', '', first_line)
    effective = re.sub(r'[，。；：、（）()\s\d%分]+$', '', head).strip('，。；：、（）() \t\n')
    # 去除引号、下划线、√ 等符号类字符后仍为空 → 无有效文字 → 引导语缺失
    effective = re.sub('[“”"\'_√，。、；：\\s]+', '', effective)
    return not effective


def rebuild_first_line(stem: str, guidance: str) -> str:
    """用补全的引导语重写题干首行（保留题号和分数）"""
    first_line = stem.split("\n")[0]
    m = re.match(r'^(\s*[\d一二三四五六七八九十]+[．.、])', first_line)
    prefix = m.group(1) if m else ""
    score_m = re.search(r'（\d+分）', first_line)
    score = score_m.group(0) if score_m else ""
    new_first = f"{prefix}{guidance}。{score}" if score else f"{prefix}{guidance}。"
    return stem.replace(first_line, new_first)


def repair_missing_guidance(questions: list) -> list:
    """修复题干引导语缺失的题目（如 "七、  ，             。（8分）"）。
    程序化推断：根据内容和答案特征补全；无法推断的题目返回（交给 LLM 批量补全）。"""
    unrepaired = []
    for q in questions:
        stem = q.get("stem", "")
        if not detect_missing_guidance(stem):
            continue
        
        content_lines = [l for l in stem.split("\n")[1:] if l.strip()]
        if not content_lines:
            unrepaired.append(q)  # 无内容，无法推断
            continue
        content_sample = "\n".join(content_lines[:3])
        answer = str(q.get("answer", ""))
        has_hanzi = bool(re.search(r'[\u4e00-\u9fff]', answer))
        
        # 根据内容特征推断引导语
        has_pinyin = bool(re.search(r'[a-zA-ZāáǎàōóǒòēéěèīíǐìūúǔùǖǘǚǜüɡĀÁǍÀŌÓǑÒĒÉĚÈĪÍǏÌŪÚǓÙǕǗǙǛ]', content_sample))
        if "√" in answer:
            guidance = "给加点字选择正确的读音，在正确读音下面打“√”" if has_pinyin else "选出正确的答案，在正确选项后面打“√”"
        elif "____" in content_sample and has_pinyin:
            guidance = "补全下列音节，再读一读"
        elif len(re.findall(r'(?:^|\n)\s*\d+[.、]', content_sample)) >= 2:
            # 多行以数字编号开头（LLM 给小题加的编号），如查字典/排序题
            guidance = "按照题目要求完成下列各题"
        elif has_pinyin and not re.search(r'[\u4e00-\u9fff]', content_sample) and has_hanzi:
            # 内容全是拼音（无汉字）、答案是汉字 → 看拼音写词语/写话
            guidance = "看拼音，写词语"
        elif re.search(r'[（(]\s*[\u4e00-\u9fff]{1,3}\s*[）)]', content_sample):
            # 括号内是汉字选项（如"（做 作）业""（清 情 请）"）→ 选字填空
            guidance = "选择括号里正确的字，用“√”标出"
        elif "（" in content_sample and "）" in content_sample:
            guidance = "根据拼音写出相应的汉字或字母" if has_pinyin else "根据课文内容填空"
        else:
            unrepaired.append(q)  # 无法推断，交给 LLM 补全
            continue
        
        q["stem"] = rebuild_first_line(stem, guidance)
        q["_guidance_repaired"] = True
    return unrepaired


GUIDANCE_PROMPT = """你是一位小学语文命题专家。以下题目是从试卷中提取的，题干引导语在原始文档中缺失（首行只剩题号和分数）。
请根据每道题的【题目内容】和【答案】推断出合理的题干引导语（一句话，如：给加点字选择正确的读音、看拼音写词语、把下列词语按顺序排列、写出下列字母的大写形式等）。

## 待补全题目
{questions_text}

## 要求
严格按以下 JSON 数组格式输出，不要输出任何多余文字：
```json
[
  {{"index": 1, "guidance": "补全的引导语"}},
  {{"index": 2, "guidance": "补全的引导语"}}
]
```"""


async def repair_guidance_with_llm(unrepaired: list, subject_name: str) -> int:
    """LLM 批量补全引导语（程序化推断失败后的终极托底），返回修复数量"""
    if not unrepaired:
        return 0
    
    parts = []
    for i, q in enumerate(unrepaired):
        stem = q.get("stem", "")[:300]
        answer = str(q.get("answer", ""))[:100]
        parts.append(f"### 第{i+1}题\n题目内容: {stem}\n答案: {answer}")
    
    prompt = GUIDANCE_PROMPT.format(questions_text="\n\n".join(parts))
    try:
        response = await call_llm(prompt, max_tokens=2000)
        results = extract_json(response)
        repaired = 0
        for item in results:
            if not isinstance(item, dict):
                continue
            idx = int(item.get("index", 0)) - 1
            guidance = str(item.get("guidance", "")).strip().rstrip("。！？")
            if 0 <= idx < len(unrepaired) and guidance and len(guidance) > 3:
                q = unrepaired[idx]
                q["stem"] = rebuild_first_line(q.get("stem", ""), guidance)
                q["_guidance_repaired"] = True
                repaired += 1
        return repaired
    except Exception as e:
        print(f"      ⚠️ LLM 补全引导语失败: {e}")
        return 0


def clean_stem_numbers(questions: list) -> int:
    """去掉题干中的大题号（如"三、"）和小题号（如"4."、"(     ) 4."、"1、"），
    只保留纯题目内容。清洗时提取原题号存入 q["_original_num"] 供溯源使用。
    注意：填空题的空括号（如"（   ）不忘挖井人"）不会被误伤。"""
    cleaned = 0
    for q in questions:
        stem = q.get("stem", "")
        if not stem:
            continue
        lines = stem.split("\n")
        new_lines = []
        for li, line in enumerate(lines):
            line = line.rstrip()
            if not line.strip():
                new_lines.append(line)
                continue
            new_line = line
            
            if li == 0:
                # 提取原题号（溯源用）：行首 数字 或 （数字）
                if "_original_num" not in q:
                    m = re.match(r'^[\s]*[（(]?\s*(\d+)\s*[）).．、]', new_line)
                    if m:
                        q["_original_num"] = int(m.group(1))
                # 大题号：行首 中文数字+[、．.] 或 数字+[、．.]（如 "三、" "1."）
                m = re.match(r'^(\s*)([一二三四五六七八九十]+\s*[、．.]|\d+\s*[、．.])', new_line)
                if m:
                    new_line = m.group(1) + new_line[m.end():]
                # 行首残留 "第5题"（如 "第5题 给下列图片选择相应的句子"）
                m = re.match(r'^(\s*)第\s*\d+\s*题\s*[.、．:]?\s*', new_line)
                if m:
                    new_line = m.group(1) + new_line[m.end():]
            
            # 小题号（所有行）：行首 (     ) 4. 空括号+数字
            m = re.match(r'^(\s*)[（(]\s*[）)][.\s]*\d+\s*[.、．]?\s*', new_line)
            if m:
                new_line = m.group(1) + new_line[m.end():]
            # 小题号：行首 （4） 或 （4）、
            m = re.match(r'^(\s*)[（(]\s*\d+\s*[）)]\s*[.、．]?\s*', new_line)
            if m:
                new_line = m.group(1) + new_line[m.end():]
            # 小题号：行首 4. 或 4、
            m = re.match(r'^(\s*)\d+\s*[.、．]\s*', new_line)
            if m:
                new_line = m.group(1) + new_line[m.end():]
            
            new_lines.append(new_line)
        
        new_stem = "\n".join(new_lines)
        if new_stem != stem:
            q["stem"] = new_stem
            cleaned += 1
    return cleaned


def clean_section_titles(questions: list) -> int:
    """清理题干首行的题型标题（如"单项选择。（每题2分，共10分。）""阅读理解。"）。
    规则：
    1. 纯题型标题行（题型词+标点+分数，无其他内容）→ 整行删除
    2. 题型词作前缀（如"阅读理解。根据短文内容选择正确的答案"）→ 去掉前缀题型词
    3. 去掉行尾的分数括号（如"（每题2分，共10分。）""(10分)"）
    保留真正的题目要求（如"选出每组中不属于同一类别的单词。""看拼音，写词语。"）"""
    TITLE_WORDS = "单项选择|选择填空|选词填空|选字填空|补全对话|情景选择|句型选择|单项选择|选择|填空|判断|连线|连一连|阅读理解|阅读|写作|作文|听力|排序|情景|匹配|归类|句型转换"
    title_pat = re.compile(rf'^(?:{TITLE_WORDS})(?=[。，,．.]|\s*[（(]|$)')
    score_pat = re.compile(r'[（(](?:每题|每小题|每空|共)?[\s０-９0-9]+\s*分[^（(）)]*[）)]')
    cleaned = 0
    for q in questions:
        stem = q.get("stem", "")
        if not stem:
            continue
        lines = stem.split("\n")
        new_lines = []
        for li, line in enumerate(lines):
            line = line.rstrip()
            if not line.strip():
                new_lines.append(line)
                continue
            if li == 0:
                # 去掉题型标题前缀（仅当题型词后紧跟标点或分数括号）
                line = title_pat.sub('', line, count=1)
                line = re.sub(r'^[。，,．.\s]+', '', line)  # 去掉残留标点
                # 去掉行首残留 "第5题"
                line = re.sub(r'^第\s*\d+\s*题\s*[.、．:]?\s*', '', line)
                # 去掉行尾残留 "第5题"（前有标点/空格，如 "给下列图片选择相应的句子。 第5题"）
                line = re.sub(r'[。，,．.\s]+第\s*\d+\s*题\s*$', '', line)
                # 去掉行尾分数括号
                line = score_pat.sub('', line)
                # 去掉题型标题/分数后的残留题号（如 "选择填空。2. Can you..." "单项选择。（每题2分）( ) 4. --Are..."）
                line = re.sub(r'^\d+\s*[.、．]\s*', '', line)
                line = re.sub(r'^[（(]\s*[）)][.\s]*\d+\s*[.、．]?\s*', '', line)
                line = re.sub(r'^[（(]\s*\d+\s*[）)]\s*[.、．]?\s*', '', line)
                line = re.sub(r'[。，,．.]+$', '', line).strip()  # 去掉残留句号
                if not line:
                    continue  # 整行是纯题型标题，删除
            new_lines.append(line)
        # 清理连续空行
        cleaned_lines = []
        for line in new_lines:
            if not line.strip() and cleaned_lines and not cleaned_lines[-1].strip():
                continue
            cleaned_lines.append(line)
        new_stem = "\n".join(cleaned_lines).strip("\n")
        if new_stem != stem:
            q["stem"] = new_stem
            cleaned += 1
    return cleaned


def clean_dup_option_lines(questions: list) -> int:
    """删除题干中重复的选项行。
    选项已单独存储在 options 字段，若题干中还有选项行（如 "A .snake  B. giraffe  C. hot"
    或 "long  B. tall"），会造成内容重复。
    判定：整行由选项构成——首标记前、各标记后、尾标记后的内容均与 options 匹配，
    或前缀/后缀为空。避免误伤题干正文（如 "Read and choose A. or B. please."）。"""
    cleaned = 0
    for q in questions:
        stem = q.get("stem", "")
        options = q.get("options") or []
        if not stem or not options:
            continue
        # 解析 options：{字母: 内容}
        opt_map = {}
        for o in options:
            m = re.match(r'^\s*([A-Ha-h])\s*[.、．]\s*(.*)$', str(o))
            if m:
                opt_map[m.group(1).upper()] = m.group(2).strip()
        if len(opt_map) < 2:
            continue
        opt_contents = list(opt_map.values())
        
        def line_is_dup(line: str) -> bool:
            """判断一行是否为重复的选项行"""
            markers = list(re.finditer(r'(?<![A-Za-z])([A-Ha-h])\s*[.、．]', line))
            if not markers:
                return False
            # 前缀（首标记前）：必须为空或与某选项内容相同，或为 "选项：" 引导词
            prefix = line[:markers[0].start()].strip()
            if prefix and not re.fullmatch(r'选项[:：]?', prefix) and prefix not in opt_contents:
                return False
            # 各标记后的内容：必须与同字母选项内容匹配
            for i, m in enumerate(markers):
                letter = m.group(1).upper()
                end = markers[i + 1].start() if i + 1 < len(markers) else len(line)
                content = line[m.end():end].strip()
                opt_content = opt_map.get(letter, "")
                if not content or not opt_content:
                    return False
                if content != opt_content and opt_content not in content and content not in opt_content:
                    return False
            # 后缀（尾标记后）：必须为空或与某选项内容相同
            suffix = line[markers[-1].end():].strip()
            if suffix and suffix not in opt_contents:
                return False
            return True
        
        lines = stem.split("\n")
        new_lines = []
        removed = False
        for line in lines:
            line = line.rstrip()
            if line.strip() and line_is_dup(line):
                removed = True
                continue
            new_lines.append(line)
        if removed:
            q["stem"] = "\n".join(new_lines)
            cleaned += 1
    return cleaned


async def parse_paper_with_llm(subject_name: str, grade: int, paper_name: str, text: str) -> list:
    text = text[:6000]
    prompt = PARSE_PROMPT.format(subject=subject_name, grade=grade, paper_name=paper_name, text=text)
    response = await call_llm(prompt, max_tokens=6000)
    questions = extract_json(response)
    
    # 修复题干引导语缺失的题目（如 "七、  ，             。（8分）"）
    unrepaired = repair_missing_guidance(questions)
    repaired = sum(1 for q in questions if q.get("_guidance_repaired"))
    if repaired:
        print(f"      ✏️ 程序化补全 {repaired} 道题目的缺失引导语")
    if unrepaired:
        llm_repaired = await repair_guidance_with_llm(unrepaired, subject_name)
        if llm_repaired:
            print(f"      ✏️ LLM 补全 {llm_repaired} 道题目的缺失引导语")
        remaining = len(unrepaired) - llm_repaired
        if remaining:
            print(f"      ⚠️ {remaining} 道题引导语无法补全，将由质量门槛处理")
    
    # 清理题干中的大题号/小题号（如"三、""4.""(     ) 4."），保留纯题目内容
    cleaned = clean_stem_numbers(questions)
    if cleaned:
        print(f"      ✏️ 清理 {cleaned} 道题目的题号标号")
    
    # 清理题型标题（如"单项选择。（每题2分，共10分。）""阅读理解。"）和分数标记
    cleaned_titles = clean_section_titles(questions)
    if cleaned_titles:
        print(f"      ✏️ 清理 {cleaned_titles} 道题目的题型标题")
    
    # 删除题干中重复的选项行（选项已在 options 字段）
    cleaned_dup = clean_dup_option_lines(questions)
    if cleaned_dup:
        print(f"      ✏️ 移除 {cleaned_dup} 道题目的重复选项行")
    
    # 过滤听力题（英语学科）：题干包含听力关键词的直接跳过
    if subject_name == "英语":
        listening_keywords = [
            "听音", "听录音", "听一听", "听力部分", "听句子", "听对话", "听单词",
            "listen", "Listen", "LISTEN", "听读", "听写下列单词",
        ]
        questions = [q for q in questions if not any(
            kw in str(q.get("stem", "")) or kw in str(q.get("question_type", ""))
            for kw in listening_keywords
        )]
    
    return questions


def paper_already_imported(paper_name: str, subject_code: str) -> int:
    """查该试卷是否已入库过（返回已入库题数，>0 即整卷秒跳，避免重跑白耗 API）"""
    try:
        conn = sqlite3.connect(DB_PATH)
        n = conn.execute(
            "SELECT COUNT(*) FROM questions WHERE source='llm_import' AND subject=? "
            "AND json_extract(content, '$.source_info.paper_name')=?",
            (subject_code, paper_name),
        ).fetchone()[0]
        conn.close()
        return int(n)
    except Exception:
        return 0


def import_questions_to_db(parsed_questions: list, subject_code: str, grade: int,
                            kp_candidates: list, image_urls: dict = None,
                            source_info: dict = None,
                            dry_run: bool = False) -> dict:
    """将解析后的题目写入数据库
    
    image_urls: {question_index: [url1, url2, ...]} 图片URL映射
    source_info: {paper_name, docx_path, paper_dir} 溯源信息
    """
    stats = {
        "parsed": len(parsed_questions), "imported": 0, "kp_linked": 0,
        "errors": 0, "verified_ok": 0, "verified_wrong": 0,
        "verified_uncertain": 0, "rule_issues": 0, "images_extracted": 0,
    }
    
    if dry_run:
        return stats

    conn = sqlite3.connect(DB_PATH)

    for i, q in enumerate(parsed_questions):
        qid = str(uuid.uuid4())
        stem_full = str(q.get("stem", ""))

        # 去重：同来源+同试卷+同题干已存在 → 跳过（避免重跑重复入库）
        paper_name = (source_info or {}).get("paper_name", "")
        dup = conn.execute(
            "SELECT COUNT(*) FROM questions WHERE source='llm_import' AND subject=? "
            "AND json_extract(content, '$.text')=? "
            "AND json_extract(content, '$.source_info.paper_name')=?",
            (subject_code, stem_full, paper_name),
        ).fetchone()[0]
        if dup:
            stats["skipped_dup"] = stats.get("skipped_dup", 0) + 1
            continue
        
        # 构建 content JSON（含图片和溯源信息）
        content_obj = {
            "text": q.get("stem", ""),
            "options": q.get("options"),
            "images": image_urls.get(i, []) if image_urls else [],
        }
        
        # 添加溯源信息（用于问题追溯）
        if source_info:
            # 优先用清洗时保存的原题号，否则从题干开头提取
            original_num = q.get("_original_num")
            if not original_num:
                stem = q.get("stem", "")
                m = re.match(r'^[\s]*[（(]?\s*(\d+)\s*[）).．、]', stem)
                original_num = int(m.group(1)) if m else (i + 1)
            
            content_obj["source_info"] = {
                "paper_name": source_info.get("paper_name", ""),
                "paper_dir": source_info.get("paper_dir", ""),
                "docx_path": source_info.get("docx_path", ""),
                "original_question_num": original_num,
                "parsed_index": i,  # 在解析结果中的索引
                "import_time": datetime.utcnow().isoformat(),
                "guidance_repaired": bool(q.get("_guidance_repaired")),  # 题干引导语是否由系统补全
            }
        if content_obj["images"]:
            stats["images_extracted"] += len(content_obj["images"])
        
        # 构建 answer JSON
        answer_val = q.get("answer", "")
        # 如果 LLM 校验修正了答案，使用修正后的
        if q.get("_corrected_answer"):
            answer_val = q["_corrected_answer"]
        answer_obj = {"correct": answer_val}
        
        analysis = q.get("analysis", "")
        difficulty = q.get("difficulty", 3)
        if not isinstance(difficulty, int) or difficulty < 1 or difficulty > 5:
            difficulty = 3
        
        # 统计规则问题
        if q.get("_issues"):
            stats["rule_issues"] += 1
        
        content_json = json.dumps(content_obj, ensure_ascii=False)
        answer_json = json.dumps(answer_obj, ensure_ascii=False)
        
        try:
            conn.execute(
                """INSERT INTO questions 
                (id, subject, grade, question_type, difficulty, content, answer, analysis, source, created_by, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (qid, subject_code, grade, q.get("question_type", "short_answer"),
                 difficulty, content_json, answer_json, analysis,
                 "llm_import", TEACHER_ID,
                 datetime.utcnow().isoformat(), datetime.utcnow().isoformat()),
            )
            stats["imported"] += 1
        except Exception as e:
            stats["errors"] += 1
            print(f"      ❌ 入库失败: {e}")
            continue

        # 知识点匹配
        llm_kp_names = q.get("knowledge_points", [])
        matched_kps = match_knowledge_points(llm_kp_names, kp_candidates)
        
        for rank, kp in enumerate(matched_kps):
            try:
                conn.execute(
                    """INSERT INTO question_knowledge_points
                    (id, question_id, knowledge_point_id, is_primary, weight, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)""",
                    (str(uuid.uuid4()), qid, kp["id"],
                     1 if rank == 0 else 0,
                     8 if rank == 0 else 5,
                     datetime.utcnow().isoformat()),
                )
                stats["kp_linked"] += 1
            except Exception:
                pass

    conn.commit()
    conn.close()
    return stats


async def run(args):
    if not AI_API_KEY:
        print("❌ AI_API_KEY 未配置，请在 backend/.env 中设置")
        return 1

    print("🧠 LLM 辅助试题解析入库 v2（含校验+图片提取）")
    mode_note = "纯文本模式（跳过含图片试卷）" if args.text_only else "完整模式（含图片提取+多模态校验）"
    print(f"   [模式] {mode_note}")
    print(f"   模型: {AI_MODEL}")
    print(f"   数据库: {DB_PATH}")
    print()

    available = find_available_papers()
    
    if args.list:
        print("📋 可用试卷:")
        for sd, papers in sorted(available.items()):
            sn, sc, g = parse_paper_info(sd)
            for name, size in papers:
                print(f"  [{sn} {g}年级] {name} ({size} bytes)")
        return 0

    # 构建任务列表
    tasks = []
    for subject_dir, papers in sorted(available.items()):
        subject_name, subject_code, grade = parse_paper_info(subject_dir)
        if not subject_code:
            continue
        # 学科过滤（--subject 指定时只处理该学科）
        if args.subject and subject_name != args.subject:
            continue
        # 每个学科每个年级处理全部试卷（不再只取第一套）
        for paper_name, size in papers:
            # 尝试用 docx 文件名替换乱码文件夹名（作为溯源名称）
            display_name = paper_name
            try:
                docx_found = find_docx_in_paper(os.path.join(PAPERS_DIR, subject_dir, paper_name))
                if docx_found:
                    display_name = os.path.splitext(os.path.basename(docx_found))[0]
            except Exception:
                pass

            # 优化: 已入库卷整卷秒跳（重跑不白耗 API）
            existing = paper_already_imported(display_name, subject_code)
            if existing > 0:
                print(f"  ⏭️  [已入库 {existing} 题，秒跳] {display_name}")
                continue

            # 纯文本模式: .doc 内嵌有效图片无法本地定位，跳过整卷；.docx 本地可精确处理，不跳
            if args.text_only:
                doc_found = find_docx_in_paper(os.path.join(PAPERS_DIR, subject_dir, paper_name))
                if doc_found and doc_found.lower().endswith('.doc') and detect_doc_has_images(doc_found):
                    print(f"  ⏭️  [.doc 含图片，纯文本模式跳过] {display_name}")
                    continue

            tasks.append({
                "subject_dir": subject_dir,
                "paper_name": paper_name,
                "display_name": display_name,
                "subject_name": subject_name,
                "subject_code": subject_code,
                "grade": grade,
                "size": size,
            })

    if args.limit > 0:
        tasks = tasks[:args.limit]

    print(f"📝 待处理 {len(tasks)} 套试卷:")
    for t in tasks:
        print(f"  [{t['subject_name']} {t['grade']}年级] {t.get('display_name', t['paper_name'])} ({t['size']} bytes)")
    print()

    if args.dry_run:
        print("🔍 DRY RUN 模式\n")

    total_stats = {
        "parsed": 0, "imported": 0, "kp_linked": 0, "errors": 0,
        "verified_ok": 0, "verified_wrong": 0, "verified_uncertain": 0,
        "rule_issues": 0, "images_extracted": 0, "discarded": 0,
        "vlm_checked": 0, "vlm_match_ok": 0, "vlm_match_fail": 0,
    }

    # 多套试卷并行处理（最多同时 2 套，避免 API 并发过载；SQLite 写入用锁串行化）
    db_lock = asyncio.Lock()
    paper_sem = asyncio.Semaphore(2)

    async def process_one(i: int, task: dict, total: int):
        paper_dir = os.path.join(PAPERS_DIR, task["subject_dir"], task["paper_name"])
        content_file = os.path.join(paper_dir, "content.txt")
        
        with open(content_file, "r", encoding="utf-8") as f:
            text = f.read()

        # 试卷标识前缀（多套并行时图片文件名唯一，避免 docimg_xxx.jpg 互相覆盖）
        paper_key = hashlib.md5((task.get("display_name", task["paper_name"])).encode("utf-8")).hexdigest()[:8]

        print(f"[{i+1}/{total}] 📄 {task['subject_name']} {task['grade']}年级 - {task.get('display_name', task['paper_name'])}")

        # ── Step 1: LLM 解析（带缓存，重跑秒开） ──
        try:
            cache_key = hashlib.md5((text + AI_MODEL).encode("utf-8")).hexdigest()[:16]
            cache_file = os.path.join(CACHE_DIR, f"parse_{cache_key}.json")

            def parse_quality(qs: list) -> float:
                """解析质量评分（越小越好）：空答案/题干缺失/占位符/规则问题综合"""
                n = max(len(qs), 1)
                empty = sum(1 for q in qs if not str(q.get("answer", "") or "").strip())
                bad_stem = sum(1 for q in qs if len(str(q.get("stem", "") or "").strip()) < 5)
                ph = sum(1 for q in qs if "需根据图片" in str(q.get("answer", "")) or "根据图片判断" in str(q.get("answer", "")))
                issues = sum(1 for q in qs if rule_validate([q]))
                return (empty + bad_stem * 2 + ph * 2 + issues) / n

            async def fresh_parse() -> list:
                """重新 LLM 解析并写入缓存（最多解析 2 轮取质量最优，对抗 LLM 非确定性）"""
                candidates = []
                for round_i in range(2):
                    p = await parse_paper_with_llm(
                        task["subject_name"], task["grade"], task["paper_name"], text
                    )
                    q = parse_quality(p)
                    candidates.append((q, p))
                    print(f"        第{round_i+1}轮解析: {len(p)} 道题，质量评分 {q:.2f}", flush=True)
                    if q == 0 and len(p) >= 3:
                        break  # 质量完美，无需再解析
                candidates.sort(key=lambda x: x[0])
                parsed_new = candidates[0][1]
                os.makedirs(CACHE_DIR, exist_ok=True)
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(parsed_new, f, ensure_ascii=False, indent=1)
                # 解析结果已变，同步失效旧校验缓存
                vf = os.path.join(CACHE_DIR, f"verify_{cache_key}.json")
                if os.path.exists(vf):
                    os.remove(vf)
                return parsed_new

            if not args.no_cache and os.path.exists(cache_file):
                with open(cache_file, "r", encoding="utf-8") as f:
                    parsed = json.load(f)
                # 缓存质量快速检查（LLM 非确定性可能产出坏解析并固化缓存）：
                # 空答案率、题干缺失率、答案占位符率任一超标 → 重新解析
                empty_ratio = sum(1 for q in parsed if not str(q.get("answer", "") or "").strip()) / max(len(parsed), 1)
                bad_stem_ratio = sum(1 for q in parsed if len(str(q.get("stem", "") or "").strip()) < 5) / max(len(parsed), 1)
                ph_ratio = sum(1 for q in parsed if "需根据图片" in str(q.get("answer", "")) or "根据图片判断" in str(q.get("answer", ""))) / max(len(parsed), 1)
                if not parsed:
                    # 空解析缓存（历史失败残留）强制重新解析，避免永远命中空结果
                    print(f"   ⚠️ 缓存解析为空，重新解析...")
                    parsed = await fresh_parse()
                    print(f"   [1/4] LLM 解析: {len(parsed)} 道题（重解析）")
                elif parsed and (empty_ratio > 0.15 or bad_stem_ratio > 0.1 or ph_ratio > 0.15):
                    print(f"   ⚠️ 缓存解析质量差（空答案{empty_ratio:.0%} 题干缺失{bad_stem_ratio:.0%} 占位符{ph_ratio:.0%}），重新解析...")
                    parsed = await fresh_parse()
                    print(f"   [1/4] LLM 解析: {len(parsed)} 道题（重解析）")
                else:
                    print(f"   [1/4] LLM 解析: 命中缓存 {len(parsed)} 道题")
            else:
                parsed = await fresh_parse()
                print(f"   [1/4] LLM 解析: {len(parsed)} 道题")
        except Exception as e:
            print(f"   ❌ LLM 解析失败: {e}")
            total_stats["errors"] += 1
            return

        # ── Step 1.5: 纯文本模式剔除图片依赖题（无图无法作答，不进校验流程省 API） ──
        if args.text_only:
            before = len(parsed)
            # 1) .docx 本地上下文定位带图题（精确剔除，无 API 调用）
            txt_doc = find_docx_in_paper(paper_dir)
            if txt_doc and txt_doc.lower().endswith('.docx') and parsed:
                import tempfile, shutil
                _tmp_img = tempfile.mkdtemp(prefix="textonly_")
                try:
                    _ctxs = extract_images_with_context(txt_doc, _tmp_img)
                    _matched = match_images_to_questions(_ctxs, parsed)
                    if _matched:
                        _img_qidx = set(_matched.keys())
                        parsed = [q for j, q in enumerate(parsed) if j not in _img_qidx]
                        print(f"   [1.5/5] 纯文本模式: 剔除 {len(_img_qidx)} 道带图题（docx 本地定位）")
                except Exception as _e:
                    print(f"   ⚠️ docx 图片定位失败: {_e}")
                finally:
                    shutil.rmtree(_tmp_img, ignore_errors=True)
            # 2) LLM 语义判断（needs_image 字段）优先 + 关键词兜底（覆盖 .doc 卷与无法定位的图题）
            parsed = [q for q in parsed
                      if not (q.get("needs_image") or stem_needs_image(str(q.get("stem", ""))))]
            if len(parsed) != before:
                print(f"   [1.5/5] 纯文本模式: 共剔除 {before - len(parsed)} 道图片依赖题（LLM语义判断+关键词兜底）")

        # ── Step 2: 规则校验 ──
        rule_issues = rule_validate(parsed)
        issue_count = len(rule_issues)
        if issue_count > 0:
            print(f"   [2/4] 规则校验: {issue_count} 道题有问题")
            for iss in rule_issues[:5]:
                print(f"         第{iss['index']+1}题: {', '.join(iss['issues'])}")
            if len(rule_issues) > 5:
                print(f"         ... 还有 {len(rule_issues)-5} 道")
        else:
            print(f"   [2/4] 规则校验: 全部通过 ✅")

        # ── Step 3: LLM 二次校验（结果也缓存，重跑免 LLM 调用；存疑题单独复验） ──
        print(f"   [3/4] LLM 校验中...", end=" ", flush=True)
        try:
            verify_cache_file = os.path.join(CACHE_DIR, f"verify_{cache_key}.json")
            cache_hit = False
            if not parsed:
                # 纯文本模式剔光/无题可校验：直接跳过 LLM 校验
                verify_results = []
                print(f"无题可校验，跳过", end=" ", flush=True)
            elif not args.no_cache and os.path.exists(verify_cache_file):
                with open(verify_cache_file, "r", encoding="utf-8") as f:
                    verify_results = json.load(f)
                # 一致性检查：题数不符（解析变化）时放弃缓存重新校验
                if len(verify_results) != len(parsed):
                    print(f"缓存失效（题数不符），重新校验...", end=" ", flush=True)
                    verify_results = await verify_answers_with_llm(parsed)
                else:
                    cache_hit = True
                    print(f"命中缓存{len(verify_results)}条", end=" ", flush=True)
            else:
                verify_results = await verify_answers_with_llm(parsed)

            # 存疑题单独复验：混合批次中 LLM 对短文/阅读题易保守误判，单独核对通常可确认
            uncertain_items = [r for r in verify_results if r.get("verdict") == "uncertain"]
            if uncertain_items:
                re_parts = []
                for n, r in enumerate(uncertain_items, 1):
                    q = parsed[r["index"]]
                    opts = "\n".join(f"  {o}" for o in (q.get("options") or []))
                    part = f"### 第{n}题\n题型: {q.get('question_type', '')}\n题干: {q.get('stem', '')}"
                    if opts:
                        part += f"\n选项:\n{opts}"
                    part += f"\n原答案: {q.get('answer', '')}"
                    re_parts.append(part)
                try:
                    resp = await call_llm(
                        VERIFY_PROMPT.format(questions_text="\n\n".join(re_parts)),
                        max_tokens=3000,
                        system_msg="你是一位严谨的试题审核专家。请严格按照JSON数组格式输出，不要输出多余文字。"
                    )
                    re_results = extract_json(resp)
                    re_map = {}
                    for it in re_results:
                        if not isinstance(it, dict) or it.get("verdict") not in ("ok", "wrong"):
                            continue
                        li = it.get("index", 0)
                        if isinstance(li, str) and li.startswith("第"):
                            m = re.search(r'\d+', li)
                            li = int(m.group()) - 1 if m else -1
                        elif isinstance(li, int):
                            li = li - 1  # 1-based -> 0-based（复验 prompt 题号从 1 开始）
                        else:
                            continue
                        if 0 <= li < len(uncertain_items):
                            re_map[uncertain_items[li]["index"]] = it
                    for v in verify_results:
                        if v["index"] in re_map:
                            it = re_map[v["index"]]
                            v["verdict"] = it["verdict"]
                            v["reason"] = it.get("reason", "")
                            if it["verdict"] == "wrong" and it.get("corrected_answer"):
                                v["corrected_answer"] = it["corrected_answer"]
                    if re_map:
                        print(f"存疑复验修正{len(re_map)}条", end=" ", flush=True)
                except Exception as e:
                    print(f"⚠️ 存疑复验失败: {e}", end=" ", flush=True)

            # 写缓存（保存复验后的最终结果）
            if not cache_hit and not args.no_cache:
                os.makedirs(CACHE_DIR, exist_ok=True)
                with open(verify_cache_file, "w", encoding="utf-8") as f:
                    json.dump(verify_results, f, ensure_ascii=False, indent=1)

            ok_count = sum(1 for r in verify_results if r["verdict"] == "ok")
            wrong_count = sum(1 for r in verify_results if r["verdict"] == "wrong")
            uncertain_count = sum(1 for r in verify_results if r["verdict"] == "uncertain")
            
            # 应用校验结果
            for vr in verify_results:
                idx = vr["index"]
                if 0 <= idx < len(parsed):
                    parsed[idx]["_verdict"] = vr["verdict"]
                    parsed[idx]["_verify_reason"] = vr.get("reason", "")
                    if vr["verdict"] == "wrong" and vr.get("corrected_answer"):
                        parsed[idx]["_corrected_answer"] = vr["corrected_answer"]
            
            print(f"通过{ok_count} 修正{wrong_count} 存疑{uncertain_count}")
        except Exception as e:
            print(f"失败: {e}")
            verify_results = []

        # ── Step 4: 图片提取（基于文档结构精确定位） ──
        image_urls = {}
        doc_path = ""
        if args.text_only:
            # 纯文本模式：不提取/匹配图片（带图卷已在任务构建时过滤）
            print(f"   [4/5] 图片提取: 纯文本模式，跳过")
            print(f"   [4.5/5] 多模态校验: 纯文本模式，跳过")
        elif not parsed:
            # 无题可入（如纯听力卷），跳过图片提取/匹配/校验全流程，节省大量时间
            print(f"   [4/5] 图片提取: 解析 0 题，跳过图片流程")
            print(f"   [4.5/5] 多模态校验: 无图片题，跳过")
        else:
            doc_path = find_docx_in_paper(paper_dir)
        if doc_path:
            os.makedirs(QUESTION_IMG_DIR, exist_ok=True)
            doc_ext = os.path.splitext(doc_path)[1].lower()
            if doc_ext == '.docx':
                # 使用新的基于上下文的图片提取
                img_contexts = extract_images_with_context(doc_path, QUESTION_IMG_DIR)
                if img_contexts:
                    # 根据图片上下文匹配到对应题目
                    matched = match_images_to_questions(img_contexts, parsed)
                    # 转换为 URL 格式
                    for qi, paths in matched.items():
                        for p in paths:
                            rel_path = os.path.relpath(p, UPLOADS_DIR)
                            url = f"/uploads/{rel_path}"
                            image_urls.setdefault(qi, []).append(url)
                    print(f"   [4/5] 图片提取: {len(img_contexts)} 张，精确匹配 {sum(len(v) for v in image_urls.values())} 张到题目")
                else:
                    print(f"   [4/5] 图片提取: .docx 中无嵌入图片")
            else:
                # .doc：全文件扫描提取图片，用多模态模型匹配到题目
                doc_images = extract_images_from_doc(doc_path, QUESTION_IMG_DIR, paper_key)
                if doc_images:
                    img_paths = [p for _, p in doc_images]
                    matched = await match_images_to_questions_with_vlm(parsed, img_paths)
                    for qi, paths in matched.items():
                        for p in paths:
                            rel_path = os.path.relpath(p, UPLOADS_DIR)
                            url = f"/uploads/{rel_path}"
                            image_urls.setdefault(qi, []).append(url)
                    print(f"   [4/5] 图片提取(.doc): 提取 {len(doc_images)} 张，VLM 匹配 {sum(len(v) for v in image_urls.values())} 张到题目")
                else:
                    print(f"   [4/5] 图片提取: .doc 中无嵌入图片")
        else:
            print(f"   [4/5] 图片提取: 无 .docx/.doc 文件，跳过")

        # 同一大题的多个小题共享候选图（连线/图片匹配题：每题展示完整 A-E 图集）
        raw_image_urls = dict(image_urls)  # 备份原始匹配：只有这些题拥有“主图”
        if image_urls:
            image_urls = share_group_images(image_urls, parsed)

        # ── Step 4.5: 多模态校验（用视觉模型验证图片题） ──
        vlm_results = []
        if image_urls:
            print(f"   [4.5/5] 多模态校验中...", end=" ", flush=True)
            try:
                # 只校验拥有主图的题（共享候选图不参与归属校验，避免误判）
                verify_targets = {k: v for k, v in image_urls.items() if k in raw_image_urls}
                vlm_results = await verify_image_questions_with_vlm(parsed, verify_targets)
                match_ok = sum(1 for r in vlm_results if r["current_match_correct"])
                match_fail = sum(1 for r in vlm_results if not r["current_match_correct"])
                content_ok = sum(1 for r in vlm_results if r["image_content_match"])
                
                # 将 VLM 校验结果标记到题目上
                for vr in vlm_results:
                    vidx = vr["question_index"]
                    if 0 <= vidx < len(parsed):
                        parsed[vidx]["_vlm_match"] = vr["current_match_correct"]
                        parsed[vidx]["_vlm_content_match"] = vr["image_content_match"]
                        parsed[vidx]["_vlm_reason"] = vr.get("reason", "")
                        if not vr["current_match_correct"]:
                            parsed[vidx]["_vlm_suggested_fix"] = vr.get("suggested_fix")
                
                print(f"校验{len(vlm_results)}张图 匹配正确{match_ok} 匹配错误{match_fail} 内容一致{content_ok}")
                if match_fail > 0:
                    for vr in vlm_results:
                        if not vr["current_match_correct"]:
                            print(f"         ❌ 第{vr['question_index']+1}题: {vr['reason']}")
            except Exception as e:
                print(f"失败: {e}")
        elif not args.text_only:
            print(f"   [4.5/5] 多模态校验: 无图片题，跳过")

        # ── Step 5: 质量门槛（严格过滤） ──
        # 给每道题标记原始索引，用于过滤后重新映射图片
        for idx, q in enumerate(parsed):
            q['_original_index'] = idx
        
        passed, discarded = quality_gate(parsed, verify_results)
        
        # 重新映射图片URL：从原始索引 -> 过滤后的新索引
        remapped_image_urls = {}
        for new_idx, q in enumerate(passed):
            old_idx = q.get('_original_index', new_idx)
            if old_idx in image_urls:
                remapped_image_urls[new_idx] = image_urls[old_idx]
        image_urls = remapped_image_urls
        if discarded:
            print(f"   [5/5] 质量过滤: 通过 {len(passed)} 道，丢弃 {len(discarded)} 道")
            for d in discarded[:5]:
                print(f"         丢弃第{d['index']+1}题: {d['reason']} | {d['stem']}")
            if len(discarded) > 5:
                print(f"         ... 还有 {len(discarded)-5} 道被丢弃")
        else:
            print(f"   [5/5] 质量过滤: 全部通过 ✅")

        # ── 预览（只显示通过的） ──
        for j, q in enumerate(passed[:3]):
            qtype = q.get("question_type", "?")
            stem = q.get("stem", "")[:60]
            answer = str(q.get("_corrected_answer") or q.get("answer", ""))[:40]
            diff = q.get("difficulty", 3)
            verdict = q.get("_verdict", "-")
            imgs = image_urls.get(j, [])
            print(f"   [{j+1}] ({qtype}, 难度{diff}, 校验:{verdict}) {stem}")
            print(f"       答案: {answer}")
            if imgs:
                print(f"       图片: {len(imgs)} 张")
        
        if len(passed) > 3:
            print(f"   ... 还有 {len(passed) - 3} 道题")

        # ── 收集本套结果（批次配额过滤后统一入库） ──
        # 图片 URL 挂到题目上，配额过滤后图片跟着题走
        for j, q in enumerate(passed):
            q["_images"] = image_urls.get(j, [])

        # 统计校验结果（汇总到批次）
        for vr in verify_results:
            if vr["verdict"] == "ok":
                total_stats["verified_ok"] += 1
            elif vr["verdict"] == "wrong":
                total_stats["verified_wrong"] += 1
            else:
                total_stats["verified_uncertain"] += 1

        # 统计多模态校验结果
        total_stats["vlm_checked"] += len(vlm_results)
        for vr in vlm_results:
            if vr["current_match_correct"]:
                total_stats["vlm_match_ok"] += 1
            else:
                total_stats["vlm_match_fail"] += 1

        total_stats["parsed"] += len(parsed)
        total_stats["discarded"] += len(discarded)
        total_stats["images_extracted"] += len(image_urls)

        print(f"   （质量门槛通过 {len(passed)} 道，批次配额后统一入库）")
        print()

        return {
            "task": task,
            "paper_dir": paper_dir,
            "doc_path": doc_path,
            "passed": passed,
            "discarded": discarded,
            "verify_results": verify_results,
            "vlm_results": vlm_results,
        }

    # 并行执行全部试卷（同一时刻最多 2 套，I/O 等待期充分重叠）
    async def guarded(i: int, task: dict):
        async with paper_sem:
            return await process_one(i, task, len(tasks))

    results = await asyncio.gather(*(guarded(i, t) for i, t in enumerate(tasks)))
    results = [r for r in results if r]  # 解析失败的卷返回 None，跳过

    # ── 批次配额过滤（题库结构：choice≥90%、fill_blank≤5%、其他≤5%） ──
    # 注: 数学学科不设配额（数学卷以填空/应用为主，选择题占比天然低），只过质量门槛
    quota_enabled = args.subject != "数学"
    if quota_enabled:
        all_candidates = [(res, q) for res in results for q in res["passed"]]
        keep_pairs, quota_discarded = apply_quota([q for _, q in all_candidates])
        keep_ids = {id(q) for q in keep_pairs}
        if quota_discarded:
            from collections import Counter as _Counter
            dc = _Counter(q.get("question_type", "?") for q in quota_discarded)
            print(f"📐 配额过滤: 丢弃 {len(quota_discarded)} 道超配额题型 {dict(dc)}（目标: 选择≥90% 填空≤5% 其他≤5%）")
            for q in quota_discarded[:5]:
                print(f"         丢弃: ({q.get('question_type')}, 质量分{q.get('_quality_score', 0)}, 校验{q.get('_verdict', '-')}) {q.get('stem', '')[:40]}")
        else:
            print(f"📐 配额过滤: 结构达标（choice {sum(1 for _, q in keep_pairs if q.get('question_type')=='choice')}/{len(keep_pairs)}），无需丢弃")
    else:
        keep_ids = {id(q) for res in results for q in res["passed"]}
        print(f"📐 配额过滤: 数学学科不设题型配额（填空/应用为主），全部 {len(keep_ids)} 道过质量门槛即入库")

    # ── 按卷统一入库（配额保留的题目） ──
    for res in results:
        task = res["task"]
        passed = [q for q in res["passed"] if id(q) in keep_ids]
        if not passed:
            continue

        # 重建图片 URL 映射（新索引）
        image_urls = {j: q["_images"] for j, q in enumerate(passed)}
        for q in passed:
            q.pop("_images", None)

        kp_candidates = load_knowledge_points(task["subject_code"], task["grade"])
        source_info = {
            "paper_name": task.get("display_name", task["paper_name"]),
            "paper_dir": res["paper_dir"],
            "docx_path": res["doc_path"] if res["doc_path"] else "",
        }

        # 多套并行时 SQLite 写入必须串行化，避免 database is locked
        async with db_lock:
            stats = import_questions_to_db(
                passed, task["subject_code"], task["grade"],
                kp_candidates, image_urls=image_urls,
                source_info=source_info,
                dry_run=args.dry_run,
            )

        for k in total_stats:
            if k in ("verified_ok", "verified_wrong", "verified_uncertain", "vlm_checked", "vlm_match_ok", "vlm_match_fail", "parsed", "discarded", "images_extracted"):
                continue
            total_stats[k] += stats.get(k, 0)

        if not args.dry_run:
            print(f"   ✅ 入库 {stats['imported']} 题，知识点 {stats['kp_linked']} 条（本套）")
        else:
            print(f"   （试跑未写库，本套 {len(passed)} 道可入库）")

    # ── 汇总 ──
    print("=" * 60)
    print(f"📊 解析: {total_stats['parsed']} 道")
    print(f"   质量过滤丢弃: {total_stats['discarded']} 道")
    if not args.dry_run:
        print(f"   入库: {total_stats['imported']} 道")
        print(f"   知识点关联: {total_stats['kp_linked']} 条")
    print(f"   LLM 校验: 通过 {total_stats['verified_ok']} / 修正 {total_stats['verified_wrong']} / 存疑 {total_stats['verified_uncertain']}")
    if total_stats["vlm_checked"] > 0:
        print(f"   多模态校验: 检查 {total_stats['vlm_checked']} 张图，匹配正确 {total_stats['vlm_match_ok']}，匹配错误 {total_stats['vlm_match_fail']}")
    print(f"   规则问题: {total_stats['rule_issues']} 道")
    if total_stats["images_extracted"] > 0:
        print(f"   图片附加: {total_stats['images_extracted']} 张")
    
    if not args.dry_run:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.execute("SELECT COUNT(*) FROM questions WHERE source='llm_import'")
        print(f"   数据库 llm_import 总题数: {cur.fetchone()[0]}")
        conn.close()
    
    print("=" * 60)
    await close_client()
    return 0


def main():
    parser = argparse.ArgumentParser(description="LLM 辅助试题解析入库 v2")
    parser.add_argument("--dry-run", action="store_true", help="只解析不入库")
    parser.add_argument("--list", action="store_true", help="列出可用试卷")
    parser.add_argument("--limit", type=int, default=0, help="最多处理几套试卷")
    parser.add_argument("--no-cache", action="store_true", help="不使用 LLM 解析缓存，强制重新解析")
    parser.add_argument("--subject", type=str, default="", help="只处理指定学科（语文/数学/英语）")
    parser.add_argument("--verify-only", action="store_true", help="只校验已入库题目（不解析新题）")
    parser.add_argument("--text-only", action="store_true", help="纯文本模式：跳过含图片试卷和图片流程")
    args = parser.parse_args()
    
    sys.exit(asyncio.run(run(args)))






if __name__ == "__main__":
    main()
