"""语法题展示契约与组卷：先过滤坏题，再兼顾新题、覆盖、难度和题型。"""
import random
import re
import unicodedata
from collections import Counter

from app.services.number_grading import (
    expected_raw_text, judgment_value, loads_dict, option_list, resolve_choice_index,
)
from app.services.question_integrity import audit_question


def stem_key(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", str(text)).casefold())


def question_answer(question):
    answer = loads_dict(question.answer)
    if not expected_raw_text(answer):
        answer = {**answer, "correct": loads_dict(question.content).get("answer", "")}
    return answer


def challenge_content(question):
    """答案列为准，统一选项/判断答案，避免前端即时判分与提交判分不一致。"""
    if question.question_type not in {"choice", "judgment", "fill_blank"}:
        return None
    content = dict(loads_dict(question.content))
    answer = question_answer(question)
    explanation = (answer.get("explanation") or answer.get("analysis")
                   or question.analysis or content.get("explanation") or content.get("analysis"))
    # 闯关必须可独立作答、可判分、有解析；不把待补音频/图片的题交给学生。
    if content.get("audio_text") or content.get("images"):
        return None
    if audit_question(question.question_type, content, answer, explanation):
        return None
    expected = expected_raw_text(answer)
    if question.question_type == "choice":
        options = option_list(content)
        expected = chr(65 + resolve_choice_index(options, expected))
        options = [re.sub(rf"^{chr(65 + i)}[.、)]\s*", "", value.strip()) for i, value in enumerate(options)]
        if len({stem_key(value) for value in options}) != len(options):
            return None
        content["options"] = {chr(65 + i): value for i, value in enumerate(options)}
    elif question.question_type == "judgment":
        expected = "正确" if judgment_value(expected) == "T" else "错误"
        content.pop("options", None)
    content["answer"] = expected
    content["explanation"] = str(explanation)
    return content


def assemble_questions(candidates, count, recent_ids=()):
    """不足配额由其他知识点补齐；同卷按题干去重；新题用完才回退近期旧题。"""
    pool = list(candidates)
    random.shuffle(pool)  # 相同优先级随机，消除知识树顺序偏向
    recent_ids = set(recent_ids)
    selected, stems = [], set()
    topic_counts, type_counts, difficulty_counts = Counter(), Counter(), Counter()
    family_counts, task_counts = Counter(), Counter()
    weights = {1: .3, 2: .5, 3: .2}
    while pool and len(selected) < count:
        def priority(q):
            # 多标签题分配给本卷出题最少的关联知识点。
            coverage = min(topic_counts[c] for c in q["topic_codes"])
            difficulty = min(3, max(1, q["difficulty"]))
            deficit = weights[difficulty] * count - difficulty_counts[difficulty]
            family = q["content"].get("family_id") or q["id"]
            task = q["content"].get("task_type") or q["question_type"]
            return (q["id"] in recent_ids, coverage, family_counts[family], -deficit,
                    task_counts[task], type_counts[q["question_type"]])

        q = min(pool, key=priority)
        pool.remove(q)
        stem = stem_key(q["content"]["text"])
        if stem in stems:
            continue
        stems.add(stem)
        code = min(q["topic_codes"], key=lambda c: topic_counts[c])
        q = {**q, "topic_code": code, "topic_name": q["topic_names"][code]}
        topic_counts[code] += 1
        type_counts[q["question_type"]] += 1
        family_counts[q["content"].get("family_id") or q["id"]] += 1
        task_counts[q["content"].get("task_type") or q["question_type"]] += 1
        difficulty_counts[min(3, max(1, q["difficulty"]))] += 1
        selected.append({k: v for k, v in q.items() if k not in {"topic_codes", "topic_names"}})
    random.shuffle(selected)
    return selected
