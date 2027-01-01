"""题目-知识点批量 AI 关联脚本

背景：题库 194 道题的 question_knowledge_points 关联为空，导致下游的
知识点掌握度（kp_mastery）、知识画像、知识图谱着色、"假会优先"推荐全部拿不到数据。
本脚本用 AI 为题目批量匹配知识点，补齐这层关联。

与页面上的单题 ai-match 接口相比，这里做了三点改进：
1. 按学科过滤候选知识点（避免英语题匹配到数学知识点）
2. 数学/语文按题目年级收窄到对应级别（如 3 年级 -> 三年上/三年下）
3. 多道题合并成一次调用（默认 8 道），显著减少 API 次数

用法:
    cd backend && source venv/bin/activate
    python -m scripts.link_question_knowledge_points --dry-run          # 试跑一批，不写库
    python -m scripts.link_question_knowledge_points                    # 关联全部未关联的题
    python -m scripts.link_question_knowledge_points --subject 英语      # 只处理某学科
    python -m scripts.link_question_knowledge_points --limit 20         # 只处理前20题

特性：幂等（跳过已关联的题）、单批失败不中断、可重复执行。
"""
import argparse
import asyncio
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
from sqlalchemy import select, func

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.knowledge_point import KnowledgePoint
from app.models.question import Question, QuestionKnowledgePoint

QUESTIONS_PER_CALL = 5
MAX_KP_CANDIDATES = 320
MAX_KP_PER_QUESTION = 3
MIN_CONFIDENCE = 70  # 置信度低于此值的匹配不入库，宁缺毋滥

# 题目 subject 字段存在中英混用（EN/英语/数学），统一映射到知识点的学科编码
SUBJECT_MAP = {
    "EN": "EN", "英语": "EN",
    "MA": "MA", "数学": "MA",
    "ZH": "ZH", "语文": "ZH",
}

# 数学/语文知识点按"X年上/下"分级，英语按 PU0-PU4（与年级无对应关系）
GRADE_LEVELS = {
    1: ["一年上", "一年下"],
    2: ["二年上", "二年下"],
    3: ["三年上", "三年下"],
    4: ["四年上", "四年下"],
    5: ["五年上", "五年下"],
    6: ["六年上", "六年下"],
}

SYSTEM_PROMPT = (
    "你是一位教育领域的知识点分析专家，擅长判断题目考查的知识点。"
    "请严格按照要求的 JSON 格式输出，不要输出任何多余说明。"
)


def question_text(question: Question) -> str:
    """题干 + 选项的可读文本（content 为 JSON 结构）"""
    try:
        content = json.loads(question.content) if isinstance(question.content, str) else question.content
    except (ValueError, TypeError):
        return str(question.content)[:200]

    if not isinstance(content, dict):
        return str(content)[:200]

    parts = [str(content.get("text") or content.get("stem") or "")]
    options = content.get("options")
    if isinstance(options, list) and options:
        parts.append("选项: " + " / ".join(str(o) for o in options[:6]))
    return " ".join(p for p in parts if p)[:300]


def parse_ai_json(content: str):
    """从 AI 返回中提取 JSON（兼容 markdown 代码块包裹）"""
    match = re.search(r'```json\s*([\s\S]*?)\s*```', content)
    text = match.group(1) if match else content.strip()

    if text.startswith('```'):
        text = re.sub(r'^```\w*\n?', '', text)
        text = re.sub(r'\n?```$', '', text)

    data = json.loads(text)
    if isinstance(data, dict):
        for value in data.values():
            if isinstance(value, list):
                return value
        raise ValueError("返回的 JSON 对象中未找到数组")
    if not isinstance(data, list):
        raise ValueError("返回格式不是 JSON 数组")
    return data


async def call_ai(prompt: str) -> str:
    async with httpx.AsyncClient(timeout=180.0) as client:
        response = await client.post(
            f"{settings.AI_API_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_MODEL,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.2,
                "max_tokens": 3000,
            },
        )

    if response.status_code != 200:
        raise ValueError(f"AI API 调用失败: {response.status_code} - {response.text[:200]}")

    return response.json()["choices"][0]["message"]["content"]


def build_prompt(questions, candidates) -> str:
    kp_lines = "\n".join(
        f"- {kp.code} | {kp.name} | {kp.dimension or '-'} | {kp.level or '-'}"
        for kp in candidates
    )
    # 给每道题一个稳定短编号，并要求 AI 回传题干前缀，用于校验对应关系（防止串位）
    question_lines = "\n".join(
        f"### Q{index + 1}\n题型:{q.question_type} 难度:{q.difficulty}\n题干:{question_text(q)}"
        f"{chr(10) + '答案:' + str(q.answer)[:60] if q.answer else ''}"
        for index, q in enumerate(questions)
    )

    return f"""请为下面每道题分别匹配它考查的知识点。

## 知识点库（格式：编码 | 名称 | 维度 | 级别）
{kp_lines}

## 待匹配题目（共 {len(questions)} 道）
{question_lines}

## 要求
1. 每道题从上面的知识点库中选出最相关的知识点，最多 {MAX_KP_PER_QUESTION} 个
2. 只能使用知识点库中真实存在的编码，不要臆造
3. 必须逐题对应，不得串位；qid 填题目编号（如 Q1），stem_prefix 填该题题干的前 10 个字符（原文照抄）
4. 必须返回全部 {len(questions)} 道题的结果
5. weight 为考查权重 1-10，confidence 为置信度 0-100
6. 若确实没有合适的知识点，该题返回空的 matched 数组，不要强行匹配

## 输出格式（只输出 JSON 数组）
[
  {{"qid": "Q1", "stem_prefix": "题干前10字", "matched": [{{"code": "XX-0001", "is_primary": true, "weight": 8, "confidence": 90}}]}}
]"""


async def load_candidates(db, subject_code, grade):
    """按学科（+年级对应级别）取候选知识点

    返回 (candidates, total, skip_reason)：skip_reason 非空时该组不应处理。
    数学/语文知识点按“X年上/下”分级，若题目年级无法映射（如未标年级、7年级），
    强行拿全学科知识点去匹配会产生垃圾关联（实测中 7 年级题被匹配到一年级知识点），
    因此直接跳过并提示人工处理。
    """
    if subject_code in ("MA", "ZH") and grade not in GRADE_LEVELS:
        return [], 0, f"年级 {grade or '未标注'} 无对应的知识点级别（字库仅覆盖1-6年级）"

    query = select(KnowledgePoint).where(KnowledgePoint.subject == subject_code)

    # 英语知识点按 PU 级别划分，与年级无映射关系，因此不做级别收窄
    if subject_code in ("MA", "ZH"):
        query = query.where(KnowledgePoint.level.in_(GRADE_LEVELS[grade]))

    result = await db.execute(query.order_by(KnowledgePoint.code))
    candidates = list(result.scalars().all())
    return candidates[:MAX_KP_CANDIDATES], len(candidates), None


async def run(dry_run=False, limit=0, subject_filter=None):
    if not settings.AI_API_KEY:
        print("❌ AI_API_KEY 未配置，请先在 backend/.env 中设置")
        return 1

    async with AsyncSessionLocal() as db:
        # 只取尚未关联知识点的题目（幂等）
        linked_subquery = select(QuestionKnowledgePoint.question_id).distinct()
        query = select(Question).where(Question.id.notin_(linked_subquery))
        if subject_filter:
            query = query.where(Question.subject == subject_filter)

        result = await db.execute(query.order_by(Question.subject, Question.grade))
        pending = list(result.scalars().all())

        if limit > 0:
            pending = pending[:limit]

        if not pending:
            print("✅ 所有题目都已关联知识点，无需处理")
            return 0

        # 按 (学科, 年级) 分组，同组共用候选知识点
        groups = defaultdict(list)
        unmapped = []
        for question in pending:
            subject_code = SUBJECT_MAP.get((question.subject or "").strip())
            if not subject_code:
                unmapped.append(question)
                continue
            groups[(subject_code, question.grade)].append(question)

        print(f"待关联 {len(pending)} 道题，分为 {len(groups)} 组")
        if unmapped:
            print(f"⚠️ {len(unmapped)} 道题的学科无法识别，已跳过："
                  f"{sorted({q.subject for q in unmapped})}")

        total_linked = 0
        total_no_match = 0
        total_misaligned = 0
        failed_batches = []
        skipped_groups = []

        for (subject_code, grade), questions in sorted(groups.items(), key=lambda x: str(x[0])):
            candidates, candidate_total, skip_reason = await load_candidates(db, subject_code, grade)
            if skip_reason:
                print(f"\n=== {subject_code} / {grade or '未标年级'}：{len(questions)} 题 -> ⏭ 跳过：{skip_reason} ===")
                skipped_groups.append(f"{subject_code}/{grade or '未标年级'}({len(questions)}题)")
                continue

            print(f"\n=== {subject_code} / {grade or '未标年级'}：{len(questions)} 题，"
                  f"候选知识点 {len(candidates)}"
                  f"{f'（共{candidate_total}，已截断）' if candidate_total > len(candidates) else ''} ===")

            if not candidates:
                print("   ⚠️ 该学科/年级下没有知识点，跳过")
                continue

            code_to_kp = {kp.code: kp for kp in candidates}
            batches = [
                questions[i:i + QUESTIONS_PER_CALL]
                for i in range(0, len(questions), QUESTIONS_PER_CALL)
            ]
            if dry_run:
                batches = batches[:1]

            for batch_index, batch in enumerate(batches, start=1):
                print(f"   [{batch_index}/{len(batches)}] {len(batch)} 题...", end=" ", flush=True)
                try:
                    content = await call_ai(build_prompt(batch, candidates))
                    items = parse_ai_json(content)
                except Exception as exc:
                    print(f"⚠️ 失败: {exc}")
                    failed_batches.append(f"{subject_code}/{grade}#{batch_index}")
                    continue

                # 按 qid 建索引（Q1 -> 题目下标 0）
                by_position = {}
                for item in items:
                    if not isinstance(item, dict):
                        continue
                    qid = str(item.get("qid", "")).strip().upper().lstrip("Q")
                    if qid.isdigit():
                        by_position[int(qid) - 1] = item

                batch_linked = 0
                for offset, question in enumerate(batch):
                    item = by_position.get(offset)
                    if not item:
                        total_no_match += 1
                        continue

                    # 校验题干前缀，防止 AI 串位（试跑中确实发生过）
                    # AI 可能把「题干:」标签也报进来，先剥掉再比对，避免误杀
                    raw_prefix = re.sub(r"^(题干|题目|stem)[:：]?", "", str(item.get("stem_prefix") or "").strip())
                    prefix = re.sub(r"\s+", "", raw_prefix)[:8]
                    stem = re.sub(r"\s+", "", question_text(question))
                    if prefix and prefix not in stem:
                        total_misaligned += 1
                        print(f"\n      ⚠️ 串位已丢弃: AI回传「{prefix}」与题干「{stem[:12]}」不符", end="")
                        continue

                    valid = []
                    for rank, entry in enumerate((item.get("matched") or [])[:MAX_KP_PER_QUESTION]):
                        if not isinstance(entry, dict):
                            continue
                        kp = code_to_kp.get(str(entry.get("code", "")).strip())
                        if not kp:
                            continue  # AI 臆造的编码，丢弃
                        confidence = entry.get("confidence")
                        if isinstance(confidence, (int, float)) and confidence < MIN_CONFIDENCE:
                            continue  # 置信度不足，不入库
                        valid.append((kp, entry, len(valid)))

                    if not valid:
                        total_no_match += 1
                        continue

                    if dry_run:
                        preview = "、".join(f"{kp.name}({e.get('confidence', '-')})" for kp, e, _ in valid)
                        print(f"\n      {stem[:32]} -> {preview}", end="")
                    else:
                        for kp, entry, rank in valid:
                            weight = entry.get("weight")
                            db.add(QuestionKnowledgePoint(
                                question_id=question.id,
                                knowledge_point_id=kp.id,
                                is_primary=(rank == 0),
                                weight=int(weight) if isinstance(weight, int) else 5,
                            ))
                    batch_linked += 1

                if not dry_run:
                    await db.commit()
                total_linked += batch_linked
                print(f"✅ {batch_linked} 题已匹配" if not dry_run else "（试跑）")

        print("\n" + "=" * 48)
        print(f"完成：{total_linked} 道题成功匹配" + ("（试跑未写库）" if dry_run else ""))
        if total_no_match:
            print(f"未匹配到知识点：{total_no_match} 道（置信度不足或库中无合适项）")
        if total_misaligned:
            print(f"因串位丢弃：{total_misaligned} 道（重跑可重试）")
        if skipped_groups:
            print(f"跳过的组（需人工处理）：{skipped_groups}")
        if failed_batches:
            print(f"失败批次：{failed_batches}（重新执行本脚本会自动跳过已完成的）")

        # 结果核对
        if not dry_run:
            linked_count = (await db.execute(
                select(func.count(func.distinct(QuestionKnowledgePoint.question_id)))
            )).scalar() or 0
            total_questions = (await db.execute(select(func.count(Question.id)))).scalar() or 0
            print(f"当前关联覆盖率：{linked_count}/{total_questions}")
        print("=" * 48)

    return 0


def main():
    parser = argparse.ArgumentParser(description="题目-知识点批量 AI 关联")
    parser.add_argument("--dry-run", action="store_true", help="每组仅试跑第1批，不写库")
    parser.add_argument("--limit", type=int, default=0, help="最多处理多少道题（0=不限）")
    parser.add_argument("--subject", type=str, default=None, help="只处理指定学科（如 英语 / 数学 / EN）")
    args = parser.parse_args()

    sys.exit(asyncio.run(run(dry_run=args.dry_run, limit=args.limit, subject_filter=args.subject)))


if __name__ == "__main__":
    main()
