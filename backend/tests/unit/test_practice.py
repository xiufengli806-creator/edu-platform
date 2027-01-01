"""随手练（Phase 3A）核心逻辑单元测试：判分与复盘信号"""
import pytest

from app.api.routers.practice import _judge_answer, _signal_of


class FakeQuestion:
    def __init__(self, question_type: str, correct: str):
        self.question_type = question_type
        self.answer = {"correct": correct}


class TestJudgeAnswer:
    """选择/判断题判分"""

    def test_choice_exact_match(self):
        q = FakeQuestion("choice", "A")
        assert _judge_answer(q, "A") == 1

    def test_choice_case_insensitive(self):
        q = FakeQuestion("choice", "b")
        assert _judge_answer(q, "B") == 1

    def test_choice_answer_with_option_text(self):
        # AI 生成的答案可能是 "A. am" 形式，学生提交 "A"
        q = FakeQuestion("choice", "A. am")
        assert _judge_answer(q, "A") == 1

    def test_choice_wrong(self):
        q = FakeQuestion("choice", "A")
        assert _judge_answer(q, "C") == 0

    def test_choice_empty_answer(self):
        q = FakeQuestion("choice", "A")
        assert _judge_answer(q, "") == 0

    def test_judgment_chinese(self):
        q = FakeQuestion("judgment", "对")
        assert _judge_answer(q, "对") == 1
        assert _judge_answer(q, "错") == 0

    def test_judgment_mixed_formats(self):
        # AI 答案可能是 T/F、正确/错误、√/× 等多种表述
        for correct in ["T", "TRUE", "正确", "√", "对"]:
            q = FakeQuestion("judgment", correct)
            assert _judge_answer(q, "对") == 1, f"correct={correct} 应判对"
        for correct in ["F", "FALSE", "错误", "×", "错"]:
            q = FakeQuestion("judgment", correct)
            assert _judge_answer(q, "错") == 1, f"correct={correct} 应判对"
            assert _judge_answer(q, "对") == 0, f"correct={correct} 学生答'对'应判错"


class TestSignalOf:
    """复盘信号：自信地错(假会) / 蒙对 / 普通"""

    def test_confident_wrong_marked_sure(self):
        assert _signal_of(0, "sure") == "confident_wrong"

    def test_confident_wrong_unmarked(self):
        # 未标记视为"确认会"
        assert _signal_of(0, None) == "confident_wrong"

    def test_lucky_guess(self):
        assert _signal_of(1, "unknown") == "lucky_guess"

    def test_normal_correct_sure(self):
        assert _signal_of(1, "sure") == "normal"

    def test_normal_wrong_unsure(self):
        # 标"模棱两可"答错不算假会
        assert _signal_of(0, "unsure") == "normal"

    def test_normal_wrong_unknown(self):
        # 标"不会"答错是诚实的不会，不算假会
        assert _signal_of(0, "unknown") == "normal"

    def test_normal_correct_unsure(self):
        assert _signal_of(1, "unsure") == "normal"
