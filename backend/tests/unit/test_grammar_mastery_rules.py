"""语法掌握度判定规则（审计 F04 的纯函数部分）

规则要点：证据不足只算“学习中”；已掌握后设置回落缓冲，避免单次波动反复抖动。
"""
import pytest

from app.api.routers.grammar import (
    MASTERY_ACCURACY,
    MASTERY_MIN_ANSWERS,
    _next_status,
    _topic_codes_of,
)


@pytest.mark.parametrize("practice,correct,current,expected", [
    (1, 1, "not_started", "learning"),                    # 一道全对不足以证明掌握
    (MASTERY_MIN_ANSWERS - 1, 4, "learning", "learning"),  # 差一题也只算学习中
    (MASTERY_MIN_ANSWERS, 3, "learning", "learning"),      # 够量但正确率不达标
    (MASTERY_MIN_ANSWERS, 4, "learning", "mastered"),      # 够量且正确率达标
    (10, 7, "mastered", "mastered"),                       # 已掌握留出回落缓冲
    (10, 4, "mastered", "learning"),
    (0, 0, "not_started", "not_started"),
])
def test_next_status_thresholds(practice, correct, current, expected):
    assert _next_status(practice, correct, current) == expected


def test_mastery_accuracy_is_stricter_than_pass_line():
    """掌握线必须高于闯关及格线 0.6，否则做对一半就算掌握"""
    assert MASTERY_ACCURACY >= 0.8


def test_topic_codes_of_keeps_only_real_links():
    assert _topic_codes_of({"grammar_topic_codes": ["t01", "t99"]}, {"t01", "t02"}) == ["t01"]
    assert _topic_codes_of({"grammar_topic_codes": "t02"}, {"t02"}) == ["t02"]  # 存量字符串写法
    assert _topic_codes_of({}, {"t02"}) == []
    assert _topic_codes_of('{"grammar_topic_codes": ["t02"]}', {"t02"}) == ["t02"]  # 存量 JSON 字符串
