"""数学判分口径回归用例（F01/F02/F03）

覆盖三类容易判错的情形：
- 百分数结果不能整数截断（50 的 25% = 12.5）
- 分数按有理数等价比较（3/4 ≡ 6/8 ≡ 0.75，但 3 ≠ 3/4）
- 出题给出的答案必须能被服务端从表达式独立复算出来
"""
import random
from fractions import Fraction

import pytest

from app.api.routers.math import (
    MATH_KNOWLEDGE_POINTS,
    _gen_by_kp,
    _gen_grade6,
    _gen_kp_fraction,
    _gen_kp_percent,
    _gen_one,
)
from app.services.number_grading import (
    expected_raw_text,
    format_expected as _format_expected,
    grade_answer,
    is_answer_equal,
    is_question_judgeable,
    parse_number as _parse_number,
    solve_expression,
)


class TestSolveExpression:
    """服务端由表达式反推标准答案"""

    @pytest.mark.parametrize(
        "expr,expected",
        [
            ("50 的 25% =", Fraction(25, 2)),
            ("50 的 75% =", Fraction(75, 2)),
            ("100 的 40% =", Fraction(40)),
            ("80 的 25% =", Fraction(20)),
            ("12 - 7 =", Fraction(5)),
            ("7 × 8 + 5 =", Fraction(61)),
            ("3 + 4 × 2 =", Fraction(11)),
            ("84 ÷ 7 =", Fraction(12)),
            ("2/4 + 1/4 =", Fraction(3, 4)),
            ("(-5) + (-3) =", Fraction(-8)),
            ("3:4 = 6:x, x =", Fraction(8)),
        ],
    )
    def test_known_shapes(self, expr, expected):
        assert solve_expression(expr) == expected

    def test_full_width_input(self):
        assert solve_expression("１２ － ７ ＝") == Fraction(5)

    @pytest.mark.parametrize("expr", ["", None, "下列哪个数最大", "12 -", "abc + def"])
    def test_unrecognized_returns_none(self, expr):
        assert solve_expression(expr) is None


class TestGeneratedQuestionsMatchSolver:
    """出题答案必须与服务端复算一致，避免展示与判分两套口径"""

    @pytest.mark.parametrize("gen", [_gen_kp_percent, _gen_kp_fraction])
    def test_kp_generators(self, gen):
        for _ in range(60):
            q = gen()
            resolved = solve_expression(q["expression"])
            assert resolved is not None, q
            assert is_answer_equal(q["answer"], resolved), (q, resolved)
            assert q["answer_display"] == _format_expected(q["expression"], resolved), q

    def test_grade6_percent_not_truncated(self):
        random.seed(20261023)
        for _ in range(200):
            q = _gen_grade6()
            if "的" not in q["expression"]:
                continue
            assert solve_expression(q["expression"]) == _parse(q["answer"])
            # 十分位不为 0 时不得被截断成整数
            value = _parse(q["answer"])
            assert value * 100 == solve_expression(q["expression"]) * 100

    def test_all_kp_generators_are_server_solvable(self):
        """每个知识点的口算题都必须能被服务端从表达式复算出同一个答案"""
        random.seed(20261023)
        kp_ids = [kp["id"] for items in MATH_KNOWLEDGE_POINTS.values() for kp in items]
        assert kp_ids, "知识点定义不得为空"
        for kp_id in kp_ids:
            for _ in range(40):
                q = _gen_by_kp(kp_id)
                resolved = solve_expression(q["expression"])
                assert resolved is not None, (kp_id, q)
                assert is_answer_equal(q["answer"], resolved), (kp_id, q, resolved)

    def test_all_grade_generators_are_server_solvable(self):
        random.seed(20261023)
        for grade in MATH_KNOWLEDGE_POINTS:
            for _ in range(60):
                q = _gen_one(grade)
                resolved = solve_expression(q["expression"])
                assert resolved is not None, (grade, q)
                assert is_answer_equal(q["answer"], resolved), (grade, q, resolved)

    def test_default_display_follows_solver(self):
        """带 answer_display 的题，展示文本必须等于服务端判分用的期望值"""
        random.seed(20261023)
        for kp_id in ("g6_percent", "g6_fraction"):
            for _ in range(40):
                q = _gen_by_kp(kp_id)
                assert q["answer_display"] == _format_expected(
                    q["expression"], solve_expression(q["expression"])
                ), q


def _parse(value) -> Fraction:
    result = _parse_number(value)
    assert result is not None, value
    return result


class TestIsAnswerEqual:
    """有理数等价比较：验收点「3 必须错；3/4、6/8 判等；0.75 与提示一致」"""

    def test_equivalent_fractions(self):
        assert is_answer_equal("6/8", "3/4")
        assert is_answer_equal("3/4", Fraction(6, 8))

    def test_decimal_matches_fraction(self):
        assert is_answer_equal("0.75", "3/4")
        assert is_answer_equal(0.75, "3/4")

    def test_integer_three_is_wrong_for_three_quarters(self):
        assert not is_answer_equal("3", "3/4")

    def test_percent_text(self):
        assert is_answer_equal("25%", "0.25")
        assert is_answer_equal("12.5", "50 的 25% 的结果") is False

    def test_unparseable_answer_is_wrong(self):
        assert not is_answer_equal("", "3/4")
        assert not is_answer_equal("三", "3")
        assert not is_answer_equal("4", None)

    def test_trailing_zero_and_spaces(self):
        assert is_answer_equal(" 12.50 ", "12.5")

    def test_negative(self):
        assert is_answer_equal("-8", "-8")
        assert not is_answer_equal("8", "-8")


class TestAnswerDisplay:
    def test_fraction_question_shows_fraction(self):
        assert _format_expected("2/4 + 1/4 =", Fraction(3, 4)) == "3/4"

    def test_percent_question_shows_decimal(self):
        assert _format_expected("50 的 25% =", Fraction(25, 2)) == "12.5"

    def test_integer_has_no_decimal_point(self):
        assert _format_expected("100 的 40% =", Fraction(40)) == "40"


CHOICE = {"text": "下面和90最接近的数是(　　)。", "options": ["89", "93", "99"]}
CHOICE_ANSWER = {"correct": "A", "explanation": None}
FILL = {"question": "1 + 17 =", "text": "1 + 17 ="}
FILL_ANSWER = {"text": "18", "value": "18"}


class TestQuestionGrading:
    """随手练题库判分（F03）：选择题可选项文本或字母作答"""

    def test_choice_by_letter(self):
        graded = grade_answer("choice", CHOICE, CHOICE_ANSWER, "A")
        assert graded.is_correct and graded.correct_display == "A. 89"

    def test_choice_by_option_text(self):
        graded = grade_answer("choice", CHOICE, CHOICE_ANSWER, "89")
        assert graded.is_correct

    def test_choice_wrong_option(self):
        graded = grade_answer("choice", CHOICE, CHOICE_ANSWER, "99")
        assert not graded.is_correct and graded.correct_display == "A. 89"

    def test_fill_blank_numeric_equivalence(self):
        assert grade_answer("fill_blank", FILL, FILL_ANSWER, "18").is_correct
        assert grade_answer("fill_blank", FILL, {"text": "3/4"}, "0.75").is_correct
        assert not grade_answer("fill_blank", FILL, {"text": "3/4"}, "3").is_correct

    def test_fill_blank_empty_answer_is_not_judgeable(self):
        assert not is_question_judgeable("short_answer", {"text": "○表示1个十"}, {"correct": ""})
        assert not is_question_judgeable("fill_blank", FILL, {"text": "", "value": ""})
        assert not grade_answer("fill_blank", FILL, {"correct": ""}, "18").is_correct

    def test_choice_without_options_is_isolated(self):
        assert not is_question_judgeable("choice", {"text": "只题干无选项"}, {"correct": "D"})
        assert not is_question_judgeable("choice", {"text": "x", "options": ["1"]}, {"correct": "A"})

    def test_choice_answer_out_of_range(self):
        # 仅两项却标答案 D（F09 样例形态）
        assert not is_question_judgeable("choice", {"text": "x", "options": ["1", "2"]}, {"correct": "D"})

    def test_judgment(self):
        assert grade_answer("judgment", {"text": "x"}, {"correct": "√"}, "对").is_correct
        assert not grade_answer("judgment", {"text": "x"}, {"correct": "×"}, "对").is_correct

    def test_answer_with_unit(self):
        assert grade_answer("fill_blank", {"text": "x"}, {"text": "12.5 厘米"}, "12.5").is_correct

    def test_expected_raw_text_compat_keys(self):
        assert expected_raw_text({"correct": "", "text": "18", "value": "18"}) == "18"
        assert expected_raw_text('{"correct": "B"}') == "B"  # 历史 JSON 字符串
