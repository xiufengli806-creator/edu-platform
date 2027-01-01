from collections import Counter
from types import SimpleNamespace

from app.services.grammar_questions import assemble_questions, challenge_content


def question(**overrides):
    values = dict(question_type="choice", content={"text": "He ____ happy.", "options": ["is", "are"]},
                  answer={"correct": "A", "explanation": "主语 he 是第三人称单数，be 动词用 is。"}, analysis=None)
    return SimpleNamespace(**{**values, **overrides})


def candidate(i, code="a", difficulty=2, text=None, codes=None):
    return dict(id=str(i), topic_codes=codes or [code], topic_names={"a": "A", "b": "B"},
                question_type="choice", difficulty=difficulty, content={"text": text or f"Question {i}"})


def test_display_prefers_answer_column_and_normalizes_array():
    content = challenge_content(question(content={"text": "He ____ happy.", "options": ["A. is", "B. are"], "answer": "B"}))
    assert content["options"] == {"A": "is", "B": "are"}
    assert content["answer"] == "A"
    assert content["explanation"]


def test_duplicate_options_with_different_labels_are_excluded():
    assert challenge_content(question(content={"text": "He ____ happy.", "options": ["A. is", "B. IS"]})) is None


def test_missing_explanation_or_unsupported_type_is_excluded():
    assert challenge_content(question(answer={"correct": "A"})) is None
    assert challenge_content(question(question_type="short_answer")) is None


def test_judgment_and_answer_fallback():
    q = question(question_type="judgment", content={"text": "He is happy. 语法正确吗？", "answer": "T"},
                 answer={"explanation": "第三人称单数 he 后用 is，句子语法正确。"})
    assert challenge_content(q)["answer"] == "正确"


def test_fill_blank_stays_text_not_boolean():
    q = question(question_type="fill_blank", content={"text": "Yesterday he ____ (go) home."},
                 answer={"correct": "went", "explanation": "yesterday 表过去，go 的过去式是不规则变化 went。"})
    assert challenge_content(q)["answer"] == "went"


def test_sparse_topic_does_not_leave_empty_quota():
    pool = [candidate(0, "b")] + [candidate(i) for i in range(1, 10)]
    result = assemble_questions(pool, 8)
    assert len(result) == 8
    assert {q["topic_code"] for q in result} == {"a", "b"}


def test_unseen_questions_precede_recent_and_fallback_when_exhausted():
    pool = [candidate(i) for i in range(8)]
    recent = {str(i) for i in range(4)}
    assert {q["id"] for q in assemble_questions(pool, 4, recent)} == {"4", "5", "6", "7"}
    assert len(assemble_questions(pool, 8, recent)) == 8


def test_deduplicate_stems_even_across_topics():
    pool = [candidate(1, text="Same  question"), candidate(2, "b", text="Ｓame question"), candidate(3)]
    assert len(assemble_questions(pool, 3)) == 2


def test_balanced_coverage_and_available_difficulty_mix():
    pool = [candidate(f"{d}-{i}", difficulty=d) for d in (1, 2, 3) for i in range(12)]
    assert Counter(q["difficulty"] for q in assemble_questions(pool, 10)) == {1: 3, 2: 5, 3: 2}
    pool = [candidate(i, "a" if i % 2 else "b") for i in range(30)]
    assert Counter(q["topic_code"] for q in assemble_questions(pool, 10)) == {"a": 5, "b": 5}


def test_family_rotation_and_sparse_family_fallback():
    pool = [candidate(i) for i in range(12)]
    for i, q in enumerate(pool):
        q["content"]["family_id"] = "same-solution" if i < 8 else f"other-{i % 2}"
    result = assemble_questions(pool, 6)
    assert Counter(q["content"]["family_id"] for q in result) == {"same-solution": 2, "other-0": 2, "other-1": 2}
    assert len(assemble_questions(pool, 12)) == 12
