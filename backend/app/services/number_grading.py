"""
统一数值与题目判分口径

口算天天练、数学随手练、题库完整性校验共用同一套规则，避免出现
「展示一个答案、判分另一个答案」或「前端一套、后端一套」的情况：
- 百分数、分数一律用精确有理数（Fraction），不做整数截断、不引入二进制浮点误差
- 分数按等价比较：3/4 ≡ 6/8 ≡ 0.75，但 3 ≢ 3/4
- 选择题先把选项文本归一到选项字母，再比较
- 判断题对 对/错/√/×/T/F/true/false/yes/no 做归一
"""
import json
import re
from dataclasses import dataclass
from decimal import InvalidOperation
from fractions import Fraction
from typing import Any, Dict, List, Optional

_FULL_WIDTH = str.maketrans("０１２３４５６７８９．／：（）－＋", "0123456789./:()-+")
_NUM = r"[-+]?\d+(?:\.\d+)?"
_TRUE_SET = {"对", "正确", "true", "t", "√", "yes", "y", "是"}
_FALSE_SET = {"错", "错误", "false", "f", "×", "x", "no", "n", "否"}
_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
# 小学题目常用带圈数字作选项标号（①29÷6 / ②54÷6 / ③48÷7），必须能按标号定位
_CIRCLED = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


def loads_dict(raw: Any) -> Dict[str, Any]:
    """content/answer 兼容 dict 与 JSON 字符串（历史数据）两种存量形态"""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        try:
            data = json.loads(raw)
        except Exception:
            return {}
        return data if isinstance(data, dict) else {}
    return {}


def norm_text(value: Any) -> str:
    """文本归一：全角转半角、去空格、小写"""
    text = str(value if value is not None else "").translate(_FULL_WIDTH)
    return text.replace(" ", "").replace("\u3000", "").strip().lower()


def num_of(text: str) -> Optional[Fraction]:
    try:
        return Fraction(text)
    except (ValueError, ZeroDivisionError, InvalidOperation):
        return None


def parse_number(value: Any) -> Optional[Fraction]:
    """把 '3/4'、'0.75'、'-2'、'12.5'、'25%' 解析为精确有理数；非数值返回 None"""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return Fraction(str(value))
    text = norm_text(value)
    if not text:
        return None
    if text.endswith("%"):
        head = parse_number(text[:-1])
        return head / 100 if head is not None else None
    m = re.fullmatch(rf"({_NUM})/({_NUM})", text)
    if m:
        den = num_of(m.group(2))
        if den is None or den == 0:
            return None
        numerator = num_of(m.group(1))
        return numerator / den if numerator is not None else None
    return num_of(text)


def judgment_value(value: Any) -> str:
    """判断题答案归一：'T' / 'F' / 原始文本（无法识别时）"""
    text = str(value if value is not None else "").translate(_FULL_WIDTH).strip()
    key = text.lower()
    if key in _TRUE_SET or text in _TRUE_SET:
        return "T"
    if key in _FALSE_SET or text in _FALSE_SET:
        return "F"
    return key


def format_number(value: Fraction) -> str:
    """答案展示：整数不带小数点，有限小数直接给小数"""
    if value.denominator == 1:
        return str(value.numerator)
    return f"{float(value):.10g}"


def format_expected(expr: str, value: Fraction) -> str:
    """展示形式跟题干一致：分数运算题给 a/b，百分数题给小数"""
    if value.denominator != 1 and "/" in (expr or ""):
        return f"{value.numerator}/{value.denominator}"
    return format_number(value)


def tokenize_arithmetic(text: str) -> Optional[List[str]]:
    """数字/运算符交替扫描；正负号只在「应出数字」的位置生效，避免 12-7 被读成 12 与 -7"""
    tokens: List[str] = []
    pos = 0
    expect_number = True
    while pos < len(text):
        if expect_number:
            match = re.match(rf"[-+]?\d+(?:\.\d+)?(?:/[-+]?\d+(?:\.\d+)?)?", text[pos:])
            if not match:
                return None
            tokens.append(match.group(0))
            pos += len(match.group(0))
        else:
            match = re.match(r"[+\-×÷*/]", text[pos:])
            if not match:
                return None
            tokens.append(match.group(0))
            pos += 1
        expect_number = not expect_number
    if expect_number:
        return None  # 以运算符结尾，式子不完整
    return tokens


def solve_expression(expr: str) -> Optional[Fraction]:
    """由表达式反推标准答案，覆盖口算已生成的全部形态；识别不了返回 None。

    服务端以此为准，不直接相信前端上报的 is_correct。
    """
    text = str(expr or "").translate(_FULL_WIDTH).replace("(", "").replace(")", "")
    text = text.replace("＝", "=").strip().rstrip("=").strip()
    text = re.sub(r",\s*x$|，\s*x$", "", text).strip()
    if not text:
        return None

    # X 的 Y%
    m = re.fullmatch(rf"({_NUM})\s*的\s*({_NUM})%", text)
    if m:
        base, percent = num_of(m.group(1)), num_of(m.group(2))
        if base is None or percent is None:
            return None
        return base * percent / 100

    # a:b = c:x
    m = re.fullmatch(rf"({_NUM}):({_NUM})\s*=\s*({_NUM}):x", text)
    if m:
        a, b, c = num_of(m.group(1)), num_of(m.group(2)), num_of(m.group(3))
        if a is None or b is None or c is None or a == 0:
            return None
        return b * c / a

    tokens = tokenize_arithmetic(text.replace(" ", ""))
    if not tokens:
        return None
    nums, ops = tokens[0::2], tokens[1::2]

    values: List[Fraction] = []
    for token in nums:
        if "/" in token:
            left, _, right = token.partition("/")
            lv, rv = num_of(left), num_of(right)
            if lv is None or rv is None or rv == 0:
                return None
            values.append(lv / rv)
        else:
            value = num_of(token)
            if value is None:
                return None
            values.append(value)

    # 先乘除、后加减
    folded: List[Fraction] = [values[0]]
    folded_ops: List[str] = []
    for i, op in enumerate(ops):
        rhs = values[i + 1]
        if op in ("×", "*"):
            folded[-1] = folded[-1] * rhs
        elif op in ("÷", "/"):
            if rhs == 0:
                return None
            folded[-1] = folded[-1] / rhs
        else:
            folded_ops.append(op)
            folded.append(rhs)

    total = folded[0]
    for i, op in enumerate(folded_ops):
        total = total + folded[i + 1] if op == "+" else total - folded[i + 1]
    return total


def is_answer_equal(student_answer: Any, expected: Any) -> bool:
    """数值等价比较：3/4 与 6/8、0.75 等价；3 与 3/4 不等价"""
    expected_value = expected if isinstance(expected, Fraction) else parse_number(expected)
    student_value = parse_number(student_answer)
    if expected_value is None or student_value is None:
        return False
    return expected_value == student_value


# ============ 题库题目判分 ============

@dataclass
class GradingResult:
    is_correct: bool
    correct_display: str
    judgeable: bool = True


def expected_raw_text(answer: Any) -> str:
    """从 answer JSON 里取标准答案文本：兼容 correct / text / value / answer 四种历史键"""
    data = loads_dict(answer)
    for key in ("correct", "text", "value", "answer"):
        raw = data.get(key)
        if isinstance(raw, (list, tuple)):
            raw = "、".join(str(x) for x in raw)
        text = str(raw if raw is not None else "").strip()
        if text:
            return text
    return ""


def option_list(content: Any) -> List[str]:
    data = loads_dict(content)
    options = data.get("options")
    if isinstance(options, dict):
        return [str(options[k]) for k in sorted(options.keys(), key=str)]
    if isinstance(options, (list, tuple)):
        return [str(o) for o in options]
    return []


def question_text(content: Any) -> str:
    data = loads_dict(content)
    for key in ("question", "text", "stem", "title"):
        text = str(data.get(key) or "").strip()
        if text:
            return text
    return ""


def _letter_index(text: Any) -> Optional[int]:
    """把 'A'、'B. 93'、'（C）'、'②' 解析成选项下标；不是选项标号则返回 None"""
    cleaned = str(text if text is not None else "").translate(_FULL_WIDTH).strip().strip("（）()、.．:： ")
    if not cleaned:
        return None
    if cleaned[0] in _CIRCLED:
        return _CIRCLED.index(cleaned[0])
    head = cleaned[0].upper()
    if head in _LETTERS:
        return _LETTERS.index(head)
    return None


def resolve_choice_index(options: List[str], value: Any) -> Optional[int]:
    """选项文本、选项字母或带圈标号 → 下标"""
    index = _letter_index(value)
    if index is not None and index < len(options):
        return index
    target = norm_text(value)
    for i, opt in enumerate(options):
        if norm_text(opt) == target:
            return i
    return None


def choice_display(options: List[str], index: int) -> str:
    """选项展示为 'A. 文本'；若题库文本自带同一字母前缀则不重复拼"""
    text = str(options[index]).strip()
    if text[:1] in _CIRCLED:
        # 带圈数字自己就是标号（②54÷6），再加字母会变成 'B. ②54÷6'
        return text
    m = re.match(r"^\s*[（(]?([A-Ea-e])[）)]?\s*[.．、:：]?\s*", text)
    if m and m.group(1).upper() == _LETTERS[index]:
        text = text[m.end():].strip()
    return f"{_LETTERS[index]}. {text}" if text else _LETTERS[index]


def is_question_judgeable(question_type: str, content: Any, answer: Any) -> bool:
    """能否服务端判分：缺答案的题禁止以空答案参与判分（F09 的隔离依据）"""
    expected = expected_raw_text(answer)
    if not expected:
        return False
    qtype = str(question_type or "")
    if qtype == "choice":
        options = option_list(content)
        if len(options) < 2:
            return False
        index = resolve_choice_index(options, expected)
        if index is None:
            # 答案既不是合法选项字母，也不匹配任何选项文本（如仅两项却标 D）
            return False
        return True
    if qtype == "judgment":
        return judgment_value(expected) in ("T", "F")
    return True


def _loose_equal(student: str, expected: str) -> bool:
    """数值优先，其次文本；答案带单位（'12.5 厘米'）时按数值部分比较"""
    if not expected or not student:
        return False
    sv, ev = parse_number(student), parse_number(expected)
    if ev is None:
        stripped = re.sub(r"[^\d./%+\-]", "", norm_text(expected))
        ev = parse_number(stripped) if stripped else None
    if sv is not None and ev is not None:
        return sv == ev
    if sv is not None or ev is not None:
        return norm_text(student) == norm_text(expected)
    return norm_text(student) == norm_text(expected)


def grade_answer(question_type: str, content: Any, answer: Any, student_answer: Any) -> GradingResult:
    """按题型判分，同时给出用于展示与入库的标准答案文本"""
    qtype = str(question_type or "")
    expected = expected_raw_text(answer)
    student = str(student_answer if student_answer is not None else "").strip()

    if not expected:
        return GradingResult(is_correct=False, correct_display="", judgeable=False)
    if not student:
        return GradingResult(is_correct=False, correct_display=expected)

    if qtype == "choice":
        options = option_list(content)
        correct_index = resolve_choice_index(options, expected) if options else None
        if correct_index is None:
            # 坏题（缺选项/答案越界）：退化为文本比较并标记不可靠
            return GradingResult(
                is_correct=_loose_equal(student, expected),
                correct_display=expected,
                judgeable=False,
            )
        correct_display = choice_display(options, correct_index)
        student_index = resolve_choice_index(options, student)
        if student_index is not None:
            return GradingResult(is_correct=student_index == correct_index, correct_display=correct_display)
        return GradingResult(
            is_correct=_loose_equal(student, options[correct_index]),
            correct_display=correct_display,
        )

    if qtype == "judgment":
        expected_flag = judgment_value(expected)
        return GradingResult(
            is_correct=judgment_value(student) == expected_flag != "",
            correct_display="正确" if expected_flag == "T" else "错误",
        )

    return GradingResult(is_correct=_loose_equal(student, expected), correct_display=expected)
