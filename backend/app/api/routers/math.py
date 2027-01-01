"""
数学乐园 API 路由
包含：口算天天练（出题/提交/统计）、数学乐园概览
"""
import random
from datetime import datetime, date
from fractions import Fraction
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User, UserRole
from app.models.student import Student
from app.models.calc_session import CalcSession
from app.models.practice import PracticeSession
from app.models.knowledge_point import KnowledgePoint
from app.models.question import Question, QuestionKnowledgePoint
from app.models.mistake_record import MistakeRecord
from app.services.number_grading import (
    expected_raw_text,
    format_expected as _format_expected,
    grade_answer,
    is_answer_equal,
    is_question_judgeable,
    loads_dict,
    option_list,
    question_text,
    solve_expression,
)

router = APIRouter(prefix="/math", tags=["math"])


# 口算与随手练共用统一判分口径，内核见 app/services/number_grading.py


# ============ 口算出题算法 ============

# 数学知识点定义（按年级组织）
MATH_KNOWLEDGE_POINTS: dict[int, list[dict]] = {
    1: [
        {"id": "g1_add_20_carry", "name": "20以内带进位加法", "desc": "两个一位数相加，和超过10"},
        {"id": "g1_sub_20_borrow", "name": "20以内带退位减法", "desc": "个位不够减，需向十位退位"},
        {"id": "g1_add_sub_10", "name": "10以内加减法", "desc": "一轮同时练习加法和减法，和与被减数不超过10"},
        {"id": "g1_add_sub_20", "name": "20以内加减法", "desc": "一轮同时练习加法和减法，和与被减数不超过20"},
        {
            "id": "g1_add_sub_20_no_carry_borrow",
            "name": "20以内不进位、不退位加减法",
            "desc": "一轮混练不进位加法和不退位减法，和与被减数不超过20",
        },
        {"id": "g1_add_10", "name": "10以内加法", "desc": "两个数相加，和不超过10"},
        {"id": "g1_sub_10", "name": "10以内减法", "desc": "被减数不超过10"},
        {"id": "g1_add_20", "name": "20以内加法", "desc": "两个数相加，和不超过20"},
        {"id": "g1_sub_20", "name": "20以内减法", "desc": "被减数不超过20"},
        {"id": "g1_add_20_no_carry", "name": "20以内不带进位加法", "desc": "个位相加不满十，和不超过20"},
        {"id": "g1_sub_20_no_borrow", "name": "20以内不带退位减法", "desc": "个位够减，不需要退位"},
    ],
    2: [
        {"id": "g2_add_sub_100", "name": "100以内加减法", "desc": "一轮同时练习加法和减法，和与被减数不超过100"},
        {"id": "g2_add_100", "name": "100以内加法", "desc": "两个数相加，和不超过100（含进退位混合）"},
        {"id": "g2_sub_100", "name": "100以内减法", "desc": "被减数不超过100（含进退位混合）"},
        {"id": "g2_add_100_carry", "name": "100以内带进位加法", "desc": "个位相加满十，需要向十位进位"},
        {"id": "g2_add_100_no_carry", "name": "100以内不带进位加法", "desc": "个位相加不满十，不需要进位"},
        {"id": "g2_sub_100_borrow", "name": "100以内带退位减法", "desc": "个位不够减，需要向十位退位"},
        {"id": "g2_sub_100_no_borrow", "name": "100以内不带退位减法", "desc": "个位够减，不需要退位"},
        {"id": "g2_mul_table", "name": "表内乘法", "desc": "九九乘法表内的乘法"},
        {"id": "g2_div_table", "name": "表内除法", "desc": "用乘法口诀求商"},
    ],
    3: [
        {"id": "g3_add_10000", "name": "万以内加法", "desc": "多位数加法"},
        {"id": "g3_sub_10000", "name": "万以内减法", "desc": "多位数减法"},
        {"id": "g3_mul_multi", "name": "多位数乘一位数", "desc": "两位数乘一位数"},
        {"id": "g3_div_multi", "name": "多位数除以一位数", "desc": "两三位数除以一位数"},
    ],
    4: [
        {"id": "g4_add_large", "name": "大数加法", "desc": "五位数以内的加法"},
        {"id": "g4_sub_large", "name": "大数减法", "desc": "五位数以内的减法"},
        {"id": "g4_mul_multi", "name": "多位数乘法", "desc": "三位数乘两位数"},
        {"id": "g4_div_multi", "name": "多位数除法", "desc": "两三位数除以两位数"},
    ],
    5: [
        {"id": "g5_decimal_add", "name": "小数加法", "desc": "一位小数的加法"},
        {"id": "g5_decimal_sub", "name": "小数减法", "desc": "一位小数的减法"},
        {"id": "g5_decimal_mul", "name": "小数乘法", "desc": "小数乘整数"},
        {"id": "g5_mixed", "name": "混合运算", "desc": "四则混合运算"},
    ],
    6: [
        {"id": "g6_percent", "name": "百分数", "desc": "百分数的计算"},
        {"id": "g6_fraction", "name": "分数运算", "desc": "分数的加减"},
        {"id": "g6_negative", "name": "负数运算", "desc": "负数的加减"},
        {"id": "g6_ratio", "name": "比例", "desc": "解比例"},
    ],
}


def generate_calc_questions(grade: int, count: int, knowledge_point_id: str | None = None) -> List[Dict[str, Any]]:
    """根据年级和知识点生成口算题目（自动去重）"""
    mixed_points = {
        "g1_add_sub_10": ("g1_add_10", "g1_sub_10"),
        "g1_add_sub_20": ("g1_add_20", "g1_sub_20"),
        "g1_add_sub_20_no_carry_borrow": ("g1_add_20_no_carry", "g1_sub_20_no_borrow"),
        "g2_add_sub_100": ("g2_add_100", "g2_sub_100"),
    }
    if knowledge_point_id in mixed_points:
        add_point, sub_point = mixed_points[knowledge_point_id]
        add_count = count // 2
        questions = generate_calc_questions(grade, add_count, add_point)
        questions += generate_calc_questions(grade, count - add_count, sub_point)
        random.shuffle(questions)
        return questions

    questions = []
    seen = set()
    max_attempts = count * 5  # 防止死循环
    attempts = 0
    while len(questions) < count and attempts < max_attempts:
        q = _gen_one(grade, knowledge_point_id)
        expr = q["expression"]
        if expr not in seen:
            seen.add(expr)
            questions.append(q)
        attempts += 1
    # 如果去重后仍不足，允许重复补充
    while len(questions) < count:
        questions.append(_gen_one(grade, knowledge_point_id))
    return questions


def _gen_one(grade: int, knowledge_point_id: str | None = None) -> Dict[str, Any]:
    """生成单道口算题"""
    if knowledge_point_id:
        return _gen_by_kp(knowledge_point_id)
    if grade == 1:
        return _gen_grade1()
    elif grade == 2:
        return _gen_grade2()
    elif grade == 3:
        return _gen_grade3()
    elif grade == 4:
        return _gen_grade4()
    elif grade == 5:
        return _gen_grade5()
    else:
        return _gen_grade6()


def _gen_by_kp(kp_id: str) -> Dict[str, Any]:
    """按知识点生成单道口算题"""
    gen_map = {
        "g1_add_10": _gen_kp_add_10,
        "g1_sub_10": _gen_kp_sub_10,
        "g1_add_20": _gen_kp_add_20,
        "g1_sub_20": _gen_kp_sub_20,
        "g1_add_20_carry": _gen_kp_add_20_carry,
        "g1_add_20_no_carry": _gen_kp_add_20_no_carry,
        "g1_sub_20_borrow": _gen_kp_sub_20_borrow,
        "g1_sub_20_no_borrow": _gen_kp_sub_20_no_borrow,
        "g2_add_100": _gen_kp_add_100,
        "g2_sub_100": _gen_kp_sub_100,
        "g2_add_100_carry": _gen_kp_add_100_carry,
        "g2_add_100_no_carry": _gen_kp_add_100_no_carry,
        "g2_sub_100_borrow": _gen_kp_sub_100_borrow,
        "g2_sub_100_no_borrow": _gen_kp_sub_100_no_borrow,
        "g2_mul_table": _gen_kp_mul_table,
        "g2_div_table": _gen_kp_div_table,
        "g3_add_10000": _gen_kp_add_10000,
        "g3_sub_10000": _gen_kp_sub_10000,
        "g3_mul_multi": _gen_kp_mul_multi,
        "g3_div_multi": _gen_kp_div_multi,
        "g4_add_large": _gen_kp_add_large,
        "g4_sub_large": _gen_kp_sub_large,
        "g4_mul_multi": _gen_kp_mul_multi2,
        "g4_div_multi": _gen_kp_div_multi2,
        "g5_decimal_add": _gen_kp_decimal_add,
        "g5_decimal_sub": _gen_kp_decimal_sub,
        "g5_decimal_mul": _gen_kp_decimal_mul,
        "g5_mixed": _gen_kp_mixed,
        "g6_percent": _gen_kp_percent,
        "g6_fraction": _gen_kp_fraction,
        "g6_negative": _gen_kp_negative,
        "g6_ratio": _gen_kp_ratio,
    }
    fn = gen_map.get(kp_id)
    if fn:
        return fn()
    # 回退：找不到知识点时按默认一年级出题
    return _gen_grade1()


def _gen_grade1() -> Dict[str, Any]:
    """一年级：20以内加减法（80%带进退位，20%不带）"""
    op = random.choice(['+', '-'])
    # 80% 概率出带进退位的题
    use_hard = random.random() < 0.8
    if op == '+':
        if use_hard:
            return _gen_kp_add_20_carry()
        else:
            return _gen_kp_add_20_no_carry()
    else:
        if use_hard:
            return _gen_kp_sub_20_borrow()
        else:
            return _gen_kp_sub_20_no_borrow()


def _gen_grade2() -> Dict[str, Any]:
    """二年级：100以内加减、表内乘除"""
    op = random.choice(['+', '-', '×', '÷'])
    if op == '+':
        a = random.randint(11, 89)
        b = random.randint(1, 100 - a)
        answer = a + b
    elif op == '-':
        a = random.randint(12, 100)
        b = random.randint(1, a - 1)
        answer = a - b
    elif op == '×':
        a = random.randint(2, 9)
        b = random.randint(2, 9)
        answer = a * b
    else:
        b = random.randint(2, 9)
        answer = random.randint(2, 9)
        a = b * answer
    return {"expression": f"{a} {op} {b} =", "answer": answer}


def _gen_grade3() -> Dict[str, Any]:
    """三年级：万以内加减、两位数乘一位数、简单除法"""
    op = random.choice(['+', '-', '×', '÷'])
    if op == '+':
        a = random.randint(100, 5000)
        b = random.randint(100, 5000)
        answer = a + b
    elif op == '-':
        a = random.randint(200, 10000)
        b = random.randint(100, a - 100)
        answer = a - b
    elif op == '×':
        a = random.randint(11, 99)
        b = random.randint(2, 9)
        answer = a * b
    else:
        b = random.randint(2, 9)
        answer = random.randint(11, 99)
        a = b * answer
    return {"expression": f"{a} {op} {b} =", "answer": answer}


def _gen_grade4() -> Dict[str, Any]:
    """四年级：多位数四则运算"""
    op = random.choice(['+', '-', '×', '÷'])
    if op == '+':
        a = random.randint(1000, 99999)
        b = random.randint(1000, 99999)
        answer = a + b
    elif op == '-':
        a = random.randint(2000, 99999)
        b = random.randint(1000, a - 1000)
        answer = a - b
    elif op == '×':
        a = random.randint(100, 999)
        b = random.randint(11, 99)
        answer = a * b
    else:
        b = random.randint(11, 99)
        answer = random.randint(10, 99)
        a = b * answer
    return {"expression": f"{a} {op} {b} =", "answer": answer}


def _gen_grade5() -> Dict[str, Any]:
    """五年级：小数四则、混合运算"""
    mode = random.choice(['decimal_add', 'decimal_sub', 'decimal_mul', 'mixed'])
    if mode == 'decimal_add':
        a = round(random.uniform(1, 50), 1)
        b = round(random.uniform(1, 50), 1)
        answer = round(a + b, 1)
    elif mode == 'decimal_sub':
        a = round(random.uniform(10, 99), 1)
        b = round(random.uniform(1, a - 1), 1)
        answer = round(a - b, 1)
    elif mode == 'decimal_mul':
        a = round(random.uniform(1.1, 9.9), 1)
        b = random.randint(2, 9)
        answer = round(a * b, 1)
    else:
        # 简单混合运算 a + b × c 或 a × b - c
        a = random.randint(2, 9)
        b = random.randint(2, 9)
        c = random.randint(1, 20)
        if random.random() > 0.5:
            answer = a * b + c
            expr = f"{a} × {b} + {c} ="
        else:
            answer = a * b - c
            expr = f"{a} × {b} - {c} ="
        return {"expression": expr, "answer": answer}
    return {"expression": f"{a} {'+'if mode=='decimal_add' else '-' if mode=='decimal_sub' else '×'} {b} =", "answer": answer}


def _gen_grade6() -> Dict[str, Any]:
    """六年级：分数、百分数、比例"""
    mode = random.choice(['percent', 'fraction_simple', 'negative', 'ratio'])
    if mode == 'percent':
        # 求百分数：X的Y%是多少
        base = random.choice([100, 200, 300, 400, 500, 1000, 50, 80])
        percent = random.choice([10, 20, 25, 30, 40, 50, 75])
        answer = _percent_result(base, percent)
        expr = f"{base} 的 {percent}% ="
        return {"expression": expr, "answer": answer, "answer_display": _num_text(answer)}
    elif mode == 'fraction_simple':
        # 简单分数计算：答案给最简分数，与判分口径一致
        denom = random.choice([2, 3, 4, 5, 6, 8])
        a = random.randint(1, denom - 1)
        b = random.randint(1, denom - a)
        expr = f"{a}/{denom} + {b}/{denom} ="
        text = _format_expected(expr, Fraction(a + b, denom))
        return {"expression": expr, "answer": text, "answer_display": text}
    elif mode == 'negative':
        # 负数运算
        a = random.randint(-20, 20)
        b = random.randint(-20, 20)
        answer = a + b
        expr = f"({a}) + ({b}) ="
    else:
        # 比例：a:b = c:x 求x
        a = random.randint(2, 9)
        b = random.randint(2, 9)
        c = a * random.randint(2, 5)
        answer = b * (c // a)
        expr = f"{a}:{b} = {c}:x, x ="
    return {"expression": expr, "answer": answer}


# ============ 知识点出题函数 ============

def _gen_kp_add_10() -> Dict[str, Any]:
    a = random.randint(1, 9)
    b = random.randint(1, 10 - a)
    return {"expression": f"{a} + {b} =", "answer": a + b}

def _gen_kp_sub_10() -> Dict[str, Any]:
    a = random.randint(2, 10)
    b = random.randint(1, a)
    return {"expression": f"{a} - {b} =", "answer": a - b}

def _gen_kp_add_20() -> Dict[str, Any]:
    """20以内加法（混合进退位）"""
    if random.random() < 0.8:
        return _gen_kp_add_20_carry()
    return _gen_kp_add_20_no_carry()

def _gen_kp_sub_20() -> Dict[str, Any]:
    """20以内减法（混合退位）"""
    if random.random() < 0.8:
        return _gen_kp_sub_20_borrow()
    return _gen_kp_sub_20_no_borrow()

def _gen_kp_add_20_carry() -> Dict[str, Any]:
    """20以内带进位加法：两个一位数相加，和 > 10"""
    a = random.randint(2, 9)
    b = random.randint(2, 9)
    while a + b > 20:
        b = random.randint(2, 9)
    while a + b <= 10:
        b = random.randint(2, 9)
    return {"expression": f"{a} + {b} =", "answer": a + b}

def _gen_kp_add_20_no_carry() -> Dict[str, Any]:
    """20以内不带进位加法：个位相加不满十。"""
    a = random.randint(1, 18)
    b = random.choice([n for n in range(1, 21 - a) if a % 10 + n % 10 < 10])
    return {"expression": f"{a} + {b} =", "answer": a + b}

def _gen_kp_sub_20_borrow() -> Dict[str, Any]:
    """20以内带退位减法：被减数个位 < 减数，需退位"""
    a = random.randint(11, 18)
    ones_a = a % 10
    b = random.randint(ones_a + 1, 9)
    return {"expression": f"{a} - {b} =", "answer": a - b}

def _gen_kp_sub_20_no_borrow() -> Dict[str, Any]:
    """20以内不带退位减法：被减数个位 >= 减数"""
    a = random.randint(2, 20)
    ones_a = a % 10
    if ones_a == 0:
        # 如 20-0 无意义，改为 10 以内
        a = random.randint(2, 9)
        ones_a = a
    b = random.randint(0, ones_a)
    if b == 0:
        b = random.randint(1, ones_a) if ones_a > 0 else 1
    return {"expression": f"{a} - {b} =", "answer": a - b}

def _gen_kp_add_100() -> Dict[str, Any]:
    a = random.randint(1, 99)
    b = random.randint(1, 100 - a)
    return {"expression": f"{a} + {b} =", "answer": a + b}

def _gen_kp_sub_100() -> Dict[str, Any]:
    a = random.randint(2, 100)
    b = random.randint(1, a)
    return {"expression": f"{a} - {b} =", "answer": a - b}

def _gen_kp_add_100_carry() -> Dict[str, Any]:
    """100以内带进位加法：个位相加>=10"""
    while True:
        a = random.randint(11, 89)
        b = random.randint(2, 100 - a)
        if (a % 10) + (b % 10) >= 10:  # 个位相加满十
            return {"expression": f"{a} + {b} =", "answer": a + b}

def _gen_kp_add_100_no_carry() -> Dict[str, Any]:
    """100以内不带进位加法：个位相加<10"""
    while True:
        a = random.randint(11, 89)
        b = random.randint(1, 100 - a)
        if (a % 10) + (b % 10) < 10:  # 个位相加不满十
            return {"expression": f"{a} + {b} =", "answer": a + b}

def _gen_kp_sub_100_borrow() -> Dict[str, Any]:
    """100以内带退位减法：个位不够减"""
    while True:
        a = random.randint(12, 100)
        b = random.randint(2, a - 1)
        if (a % 10) < (b % 10):  # 被减数个位 < 减数个位
            return {"expression": f"{a} - {b} =", "answer": a - b}

def _gen_kp_sub_100_no_borrow() -> Dict[str, Any]:
    """100以内不带退位减法：个位够减"""
    while True:
        a = random.randint(11, 100)
        b = random.randint(1, a - 1)
        if (a % 10) >= (b % 10):  # 被减数个位 >= 减数个位
            return {"expression": f"{a} - {b} =", "answer": a - b}

def _gen_kp_mul_table() -> Dict[str, Any]:
    a = random.randint(2, 9)
    b = random.randint(2, 9)
    return {"expression": f"{a} × {b} =", "answer": a * b}

def _gen_kp_div_table() -> Dict[str, Any]:
    b = random.randint(2, 9)
    answer = random.randint(2, 9)
    a = b * answer
    return {"expression": f"{a} ÷ {b} =", "answer": answer}

def _gen_kp_add_10000() -> Dict[str, Any]:
    a = random.randint(100, 5000)
    b = random.randint(100, 10000 - a)
    return {"expression": f"{a} + {b} =", "answer": a + b}

def _gen_kp_sub_10000() -> Dict[str, Any]:
    a = random.randint(200, 10000)
    b = random.randint(100, a)
    return {"expression": f"{a} - {b} =", "answer": a - b}

def _gen_kp_mul_multi() -> Dict[str, Any]:
    a = random.randint(11, 99)
    b = random.randint(2, 9)
    return {"expression": f"{a} × {b} =", "answer": a * b}

def _gen_kp_div_multi() -> Dict[str, Any]:
    b = random.randint(2, 9)
    answer = random.randint(11, 99)
    a = b * answer
    return {"expression": f"{a} ÷ {b} =", "answer": answer}

def _gen_kp_add_large() -> Dict[str, Any]:
    a = random.randint(1000, 50000)
    b = random.randint(1000, 99999 - a)
    return {"expression": f"{a} + {b} =", "answer": a + b}

def _gen_kp_sub_large() -> Dict[str, Any]:
    a = random.randint(2000, 99999)
    b = random.randint(1000, a)
    return {"expression": f"{a} - {b} =", "answer": a - b}

def _gen_kp_mul_multi2() -> Dict[str, Any]:
    a = random.randint(100, 999)
    b = random.randint(11, 99)
    return {"expression": f"{a} × {b} =", "answer": a * b}

def _gen_kp_div_multi2() -> Dict[str, Any]:
    b = random.randint(11, 49)
    answer = random.randint(10, 49)
    a = b * answer
    return {"expression": f"{a} ÷ {b} =", "answer": answer}

def _gen_kp_decimal_add() -> Dict[str, Any]:
    a = round(random.uniform(1, 50), 1)
    b = round(random.uniform(1, 50), 1)
    return {"expression": f"{a} + {b} =", "answer": round(a + b, 1)}

def _gen_kp_decimal_sub() -> Dict[str, Any]:
    a = round(random.uniform(10, 99), 1)
    b = round(random.uniform(1, a - 1), 1)
    return {"expression": f"{a} - {b} =", "answer": round(a - b, 1)}

def _gen_kp_decimal_mul() -> Dict[str, Any]:
    a = round(random.uniform(1.1, 9.9), 1)
    b = random.randint(2, 9)
    return {"expression": f"{a} × {b} =", "answer": round(a * b, 1)}

def _gen_kp_mixed() -> Dict[str, Any]:
    a = random.randint(2, 9)
    b = random.randint(2, 9)
    c = random.randint(1, 20)
    if random.random() > 0.5:
        answer = a * b + c
        expr = f"{a} × {b} + {c} ="
    else:
        answer = a * b - c
        expr = f"{a} × {b} - {c} ="
    return {"expression": expr, "answer": answer}

def _percent_result(base: int, percent: int) -> Any:
    """base 的 percent%：整除则给整数，否则给精确小数（50×25% = 12.5，不能截断成 12）"""
    value = Fraction(base * percent, 100)
    if value.denominator == 1:
        return int(value)
    return float(value)


def _num_text(value: Any) -> str:
    """数值答案的展示文本：12.5 → '12.5'，18.0 → '18'"""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def _gen_kp_percent() -> Dict[str, Any]:
    base = random.choice([100, 200, 300, 400, 500, 1000, 50, 80])
    percent = random.choice([10, 20, 25, 30, 40, 50, 75])
    answer = _percent_result(base, percent)
    return {"expression": f"{base} 的 {percent}% =", "answer": answer, "answer_display": _num_text(answer)}

def _gen_kp_fraction() -> Dict[str, Any]:
    denom = random.choice([2, 3, 4, 5, 6, 8])
    a = random.randint(1, denom - 1)
    b = random.randint(1, denom - a)
    expr = f"{a}/{denom} + {b}/{denom} ="
    text = _format_expected(expr, Fraction(a + b, denom))
    return {"expression": expr, "answer": text, "answer_display": text}

def _gen_kp_negative() -> Dict[str, Any]:
    a = random.randint(-20, 20)
    b = random.randint(-20, 20)
    answer = a + b
    return {"expression": f"({a}) + ({b}) =", "answer": answer}

def _gen_kp_ratio() -> Dict[str, Any]:
    a = random.randint(2, 9)
    b = random.randint(2, 9)
    c = a * random.randint(2, 5)
    answer = b * (c // a)
    return {"expression": f"{a}:{b} = {c}:x, x =", "answer": answer}


# ============ Schemas ============

class CalcGenerateRequest(BaseModel):
    grade: int = Field(..., ge=1, le=6)
    count: int = Field(20, ge=5, le=50)
    knowledge_point_id: Optional[str] = None


class CalcQuestionResult(BaseModel):
    expression: str
    student_answer: str
    is_correct: bool
    time_seconds: float = 0


class CalcSubmitRequest(BaseModel):
    grade: int = Field(..., ge=1, le=6)
    results: List[CalcQuestionResult]
    total_time_seconds: float


# ============ API Endpoints ============

@router.get("/knowledge-points")
async def get_math_knowledge_points(grade: int, user: User = Depends(get_current_user)):
    """获取指定年级的数学知识点列表"""
    kps = MATH_KNOWLEDGE_POINTS.get(grade, [])
    return {"items": kps, "grade": grade}


@router.post("/calc/generate")
async def generate_calc(
    req: CalcGenerateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """生成口算题目"""
    questions = generate_calc_questions(req.grade, req.count, req.knowledge_point_id)
    return {
        "questions": questions,
        "grade": req.grade,
        "count": req.count,
        "knowledge_point_id": req.knowledge_point_id,
    }


@router.post("/calc/submit")
async def submit_calc(
    req: CalcSubmitRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交口算结果"""
    # 查找学生
    result = await db.execute(
        select(Student).where(Student.user_id == user.id)
    )
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="未找到学生信息")

    # 服务端按表达式重算对错（F01/F02）：客户端上报仅作表达式识别不了时的兜底
    questions_data = []
    correct_count = 0
    for r in req.results:
        expected = solve_expression(r.expression)
        if expected is None:
            is_correct = bool(r.is_correct)
            correct_display = ""
        else:
            is_correct = is_answer_equal(r.student_answer, expected)
            correct_display = _format_expected(r.expression, expected)
        if is_correct:
            correct_count += 1
        questions_data.append({
            "expression": r.expression,
            "student_answer": r.student_answer,
            "is_correct": is_correct,
            "correct_answer": correct_display,
            "time_seconds": r.time_seconds,
        })

    total = len(req.results)
    accuracy = round(correct_count / total * 100, 1) if total > 0 else 0

    session = CalcSession(
        student_id=student.id,
        grade=req.grade,
        question_count=total,
        total_time_seconds=req.total_time_seconds,
        correct_count=correct_count,
        accuracy=accuracy,
        status="completed",
        questions=questions_data,
        date_str=date.today().isoformat(),
        completed_at=datetime.utcnow(),
    )
    db.add(session)
    await db.flush()

    return {
        "session_id": session.id,
        "correct_count": correct_count,
        "total_count": total,
        "accuracy": accuracy,
        "total_time_seconds": req.total_time_seconds,
        # 服务端判分后的逐题结果，前端以此展示，保证与入库数据一致
        "results": questions_data,
    }


@router.get("/calc/stats")
async def get_calc_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """口算天天练统计：近7天趋势 + 整体评估"""
    result = await db.execute(
        select(Student).where(Student.user_id == user.id)
    )
    student = result.scalar_one_or_none()
    if not student:
        return {"total_sessions": 0, "streak_days": 0, "recent_7days": [],
                "overall_accuracy": 0, "overall_avg_time": 0, "assessment": ""}

    # 总会话数
    total_result = await db.execute(
        select(func.count(CalcSession.id)).where(
            CalcSession.student_id == student.id,
            CalcSession.status == "completed",
        )
    )
    total_sessions = total_result.scalar() or 0

    # 连续打卡
    streak = await _calc_streak(db, student.id)

    # 近7天每日数据
    from datetime import timedelta
    seven_days_ago = (date.today() - timedelta(days=6)).isoformat()
    recent_result = await db.execute(
        select(CalcSession).where(
            CalcSession.student_id == student.id,
            CalcSession.status == "completed",
            CalcSession.date_str >= seven_days_ago,
        ).order_by(CalcSession.date_str)
    )
    recent_sessions = recent_result.scalars().all()

    # 按日期聚合（同一天多次取最新）
    day_map: Dict[str, Dict] = {}
    for s in recent_sessions:
        d = s.date_str
        day_map[d] = {
            "date": d,
            "accuracy": s.accuracy,
            "avg_time": round(s.total_time_seconds / s.question_count, 1) if s.question_count else 0,
            "question_count": s.question_count,
        }
    recent_7days = list(day_map.values())

    # 整体统计
    all_result = await db.execute(
        select(CalcSession).where(
            CalcSession.student_id == student.id,
            CalcSession.status == "completed",
        )
    )
    all_sessions = all_result.scalars().all()
    if all_sessions:
        overall_accuracy = round(sum(s.accuracy for s in all_sessions) / len(all_sessions), 1)
        total_time = sum(s.total_time_seconds or 0 for s in all_sessions)
        total_q = sum(s.question_count or 0 for s in all_sessions)
        overall_avg_time = round(total_time / total_q, 1) if total_q else 0
    else:
        overall_accuracy = 0
        overall_avg_time = 0

    # 评估
    assessment = _calc_assessment(overall_accuracy, overall_avg_time, total_sessions)

    return {
        "total_sessions": total_sessions,
        "streak_days": streak,
        "recent_7days": recent_7days,
        "overall_accuracy": overall_accuracy,
        "overall_avg_time": overall_avg_time,
        "assessment": assessment,
    }


def _calc_assessment(accuracy: float, avg_time: float, total_sessions: int) -> str:
    """根据正确率和速度给出评估"""
    if total_sessions == 0:
        return "还没有练习记录，快来开始第一次挑战吧！"
    if accuracy >= 95 and avg_time <= 5:
        return "口算小达人！又快又准 🌟"
    elif accuracy >= 90 and avg_time > 8:
        return "正确率很高，再练练速度就更好了 👍"
    elif accuracy >= 90:
        return "表现优秀，继续保持！ ✨"
    elif accuracy >= 70:
        return "基础不错，注意易错题型哦 💪"
    else:
        return "建议先巩固知识点，再回来挑战 📖"


@router.get("/stats/overview")
async def get_math_stats(
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """数学乐园概览统计"""
    result = await db.execute(
        select(Student).where(Student.user_id == user.id)
    )
    student = result.scalar_one_or_none()
    if not student:
        return {"today_calc_done": False, "today_accuracy": 0, "streak_days": 0,
                "today_count": 0, "total_sessions": 0}

    today_str = date.today().isoformat()

    # 今日口算
    today_result = await db.execute(
        select(CalcSession).where(
            CalcSession.student_id == student.id,
            CalcSession.date_str == today_str,
            CalcSession.status == "completed",
        ).order_by(CalcSession.created_at.desc()).limit(1)
    )
    today_session = today_result.scalar_one_or_none()

    # 总练习次数
    total_result = await db.execute(
        select(func.count(CalcSession.id)).where(
            CalcSession.student_id == student.id,
            CalcSession.status == "completed",
        )
    )
    total_sessions = total_result.scalar() or 0

    # 今日题目数
    today_count = today_session.question_count if today_session else 0

    # 连续打卡天数
    streak = await _calc_streak(db, student.id)

    return {
        "today_calc_done": today_session is not None,
        "today_accuracy": today_session.accuracy if today_session else 0,
        "streak_days": streak,
        "today_count": today_count,
        "total_sessions": total_sessions,
    }


async def _calc_streak(db: AsyncSession, student_id: str) -> int:
    """计算连续打卡天数"""
    result = await db.execute(
        select(CalcSession.date_str).where(
            CalcSession.student_id == student_id,
            CalcSession.status == "completed",
        ).distinct()
    )
    dates = sorted(set(row[0] for row in result.fetchall() if row[0]), reverse=True)

    if not dates:
        return 0

    streak = 1
    today = date.today()

    # 检查今天是否在列表中
    if dates[0] != today.isoformat():
        # 如果最近一天是昨天，从今天开始计算
        from datetime import timedelta
        if dates[0] == (today - timedelta(days=1)).isoformat():
            pass  # 从昨天开始算连续
        else:
            return 0

    for i in range(1, len(dates)):
        try:
            d1 = datetime.strptime(dates[i - 1], "%Y-%m-%d").date()
            d2 = datetime.strptime(dates[i], "%Y-%m-%d").date()
            if (d1 - d2).days == 1:
                streak += 1
            else:
                break
        except ValueError:
            break

    return streak


@router.get("/calc/history")
async def get_calc_history(
    limit: int = 10,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """口算历史记录"""
    result = await db.execute(
        select(Student).where(Student.user_id == user.id)
    )
    student = result.scalar_one_or_none()
    if not student:
        return {"sessions": []}

    sessions_result = await db.execute(
        select(CalcSession).where(
            CalcSession.student_id == student.id,
            CalcSession.status == "completed",
        ).order_by(CalcSession.created_at.desc()).limit(limit)
    )
    sessions = sessions_result.scalars().all()

    return {
        "sessions": [
            {
                "id": s.id,
                "date": s.date_str,
                "grade": s.grade,
                "question_count": s.question_count,
                "correct_count": s.correct_count,
                "accuracy": s.accuracy,
                "total_time_seconds": s.total_time_seconds,
            }
            for s in sessions
        ]
    }


# ============ 数学随手练 API ============

class MathPracticeCreateRequest(BaseModel):
    knowledge_point_ids: List[str] = Field(..., min_length=1, max_length=3)
    question_count: int = Field(5, ge=3, le=10)
    grade: int = Field(..., ge=1, le=6)


class MathAnswerItem(BaseModel):
    question_id: str
    student_answer: str
    is_correct: bool = False  # 仅作旧客户端兼容回填，服务端不信任此字段
    confidence: str = "sure"


class MathSingleAnswerRequest(BaseModel):
    """逐题提交：服务端判分并写回草稿（退出后可恢复）"""
    question_id: str
    student_answer: str
    confidence: str = "sure"


class MathPracticeSubmitRequest(BaseModel):
    results: List[MathAnswerItem]


def _question_analysis(q: Question) -> str:
    data = loads_dict(q.answer)
    return str(q.analysis or data.get("explanation") or data.get("analysis") or "").strip()


def _grade_math_answer(q: Question, student_answer: str):
    """题目级判分：统走 number_grading 口径（选择/判断/数值/分数）"""
    return grade_answer(q.question_type, q.content, q.answer, student_answer)


def _math_signal(is_correct: int, confidence: Optional[str]) -> str:
    """复盘信号：自信地错(假会) / 运气对 / 普通"""
    if is_correct == 0 and confidence in (None, "sure"):
        return "confident_wrong"
    if is_correct == 1 and confidence == "unknown":
        return "lucky_guess"
    return "normal"


def _math_question_payload(q: Question, with_answer: bool = False) -> dict:
    """面向学生端的题目数据契约：答题阶段不下发答案，复盘阶段才下发"""
    content = loads_dict(q.content)
    payload = {
        "id": q.id,
        "question_type": q.question_type,
        "content": content,
        "text": question_text(content),
        "options": option_list(content),
        "difficulty": q.difficulty,
    }
    if with_answer:
        payload["answer"] = loads_dict(q.answer)
        payload["correct_answer"] = expected_raw_text(q.answer)
        payload["analysis"] = _question_analysis(q)
    return payload


@router.post("/practice/create")
async def create_math_practice(
    req: MathPracticeCreateRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """创建数学随手练会话"""
    result = await db.execute(select(Student).where(Student.user_id == user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="未找到学生信息")

    # 获取知识点
    kp_result = await db.execute(
        select(KnowledgePoint).where(KnowledgePoint.id.in_(req.knowledge_point_ids))
    )
    kps = list(kp_result.scalars().all())
    if not kps:
        raise HTTPException(status_code=400, detail="未找到所选知识点")

    kp_ids = [kp.id for kp in kps]

    # 从题库抽取与所选知识点关联的数学题目
    # 优先通过 QuestionKnowledgePoint 关联表筛选；只取已启用且可服务端判分的题（F03/F09）
    q_result = await db.execute(
        select(Question)
        .join(QuestionKnowledgePoint, Question.id == QuestionKnowledgePoint.question_id)
        .where(
            Question.subject == "MA",
            Question.status == "active",
            Question.question_type.in_(["choice", "fill_blank", "judgment"]),
            QuestionKnowledgePoint.knowledge_point_id.in_(kp_ids),
        )
        .order_by(func.random())
        .limit(req.question_count * 6)
    )
    questions = list(q_result.scalars().all())

    # 如果关联题目不足，尝试通过旧 QuestionTag 表补充
    if len(questions) < req.question_count:
        from app.models.question import QuestionTag
        existing_ids = {q.id for q in questions}
        tag_result = await db.execute(
            select(Question)
            .join(QuestionTag, Question.id == QuestionTag.question_id)
            .where(
                Question.subject == "MA",
                Question.status == "active",
                Question.question_type.in_(["choice", "fill_blank", "judgment"]),
                QuestionTag.knowledge_point_id.in_(kp_ids),
                ~Question.id.in_(existing_ids) if existing_ids else True,
            )
            .order_by(func.random())
            .limit(req.question_count * 4)
        )
        questions.extend(tag_result.scalars().all())

    # 去重 + 隔离不可判分题（缺答案/缺选项），避免学生答对也被记错
    seen_ids: set = set()
    candidates: List[Question] = []
    skipped = 0
    for q in questions:
        if q.id in seen_ids:
            continue
        seen_ids.add(q.id)
        if is_question_judgeable(q.question_type, q.content, q.answer):
            candidates.append(q)
        else:
            skipped += 1

    # 如果题库题目不足，不再用口算题/AI 即时出题填充（题目须走 生成→审核→入库 流程），
    # 按实际抽到数量降级；完全无题时提示换知识点

    if not candidates:
        detail = "所选知识点暂时没有可练习的题目"
        if skipped:
            detail += f"（有 {skipped} 道题因缺标准答案或选项而暂不可用，已隔离）"
        raise HTTPException(status_code=502, detail=detail + "，请换其他知识点试试")

    import random
    random.shuffle(candidates)
    questions = candidates[:req.question_count]

    session = PracticeSession(
        student_id=student.id,
        subject="MA",
        knowledge_point_ids=kp_ids,
        question_ids=[q.id for q in questions],
        status="in_progress",
        total_count=len(questions),
        created_at=datetime.utcnow(),
    )
    db.add(session)
    await db.flush()

    return {
        "session_id": session.id,
        "knowledge_points": [{"id": kp.id, "name": kp.name} for kp in kps],
        "questions": [_math_question_payload(q) for q in questions],
    }


@router.get("/practice/{session_id}")
async def get_math_practice(
    session_id: str,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取数学练习会话和题目"""
    result = await db.execute(select(Student).where(Student.user_id == user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="未找到学生信息")

    session_result = await db.execute(
        select(PracticeSession).where(
            PracticeSession.id == session_id,
            PracticeSession.student_id == student.id,
            PracticeSession.subject == "MA",
        )
    )
    session = session_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="未找到练习会话")

    q_result = await db.execute(
        select(Question).where(Question.id.in_(session.question_ids or []))
    )
    q_map = {q.id: q for q in q_result.scalars().all()}
    ordered = [q_map[qid] for qid in (session.question_ids or []) if qid in q_map]
    reviewed = session.status in ("submitted", "reviewed")
    draft = [d for d in (session.details or []) if isinstance(d, dict)]
    return {
        "session_id": session.id,
        "status": session.status,
        "total_count": session.total_count or len(ordered),
        # 答题阶段不下发答案；已交卷的会话返回带标准答案的复盘数据
        "questions": [_math_question_payload(q, with_answer=reviewed) for q in ordered],
        # 逐题草稿：中途退出后可据此恢复进度
        "details": draft,
    }


@router.post("/practice/{session_id}/answer")
async def answer_math_practice(
    session_id: str,
    req: MathSingleAnswerRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """逐题判分：客户端只上报实际作答，对错由服务端统一判定并写回草稿（F03）"""
    result = await db.execute(select(Student).where(Student.user_id == user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="未找到学生信息")

    session_result = await db.execute(
        select(PracticeSession).where(
            PracticeSession.id == session_id,
            PracticeSession.student_id == student.id,
            PracticeSession.subject == "MA",
        )
    )
    session = session_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="未找到练习会话")
    if session.status != "in_progress":
        raise HTTPException(status_code=409, detail="本次练习已提交，不能修改作答")

    order = list(session.question_ids or [])
    if req.question_id not in order:
        raise HTTPException(status_code=404, detail="题目不在本次练习中")
    question = await db.get(Question, req.question_id)
    if not question:
        raise HTTPException(status_code=404, detail="未找到题目")

    graded = _grade_math_answer(question, req.student_answer)
    is_correct = 1 if graded.is_correct else 0
    entry = {
        "question_id": question.id,
        "student_answer": req.student_answer,
        "correct_answer": graded.correct_display,
        "is_correct": is_correct,
        "confidence": req.confidence,
        "signal": _math_signal(is_correct, req.confidence),
    }
    by_id = {
        d.get("question_id"): d
        for d in (session.details or [])
        if isinstance(d, dict) and d.get("question_id")
    }
    by_id[question.id] = entry
    session.details = [by_id[qid] for qid in order if qid in by_id]
    await db.flush()

    return {
        "question_id": question.id,
        "is_correct": bool(is_correct),
        "student_answer": req.student_answer,
        "correct_answer": graded.correct_display,
        "analysis": _question_analysis(question),
        "judgeable": graded.judgeable,
        "answered_count": len(session.details or []),
        "total_count": session.total_count or len(order),
    }


@router.post("/practice/{session_id}/submit")
async def submit_math_practice(
    session_id: str,
    req: MathPracticeSubmitRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交数学练习结果：服务端逐题重判，不信任客户端上报的 is_correct（F03）"""
    result = await db.execute(select(Student).where(Student.user_id == user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="未找到学生信息")

    session_result = await db.execute(
        select(PracticeSession).where(
            PracticeSession.id == session_id,
            PracticeSession.student_id == student.id,
            PracticeSession.subject == "MA",
        )
    )
    session = session_result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="未找到练习会话")

    order = list(session.question_ids or [])
    answers = {r.question_id: r for r in req.results}
    draft = {
        d.get("question_id"): d
        for d in (session.details or [])
        if isinstance(d, dict) and d.get("question_id")
    }
    q_result = await db.execute(select(Question).where(Question.id.in_(order)))
    q_map = {q.id: q for q in q_result.scalars().all()}

    details: List[Dict[str, Any]] = []
    review: List[Dict[str, Any]] = []
    correct_count = 0
    for qid in order:
        question = q_map.get(qid)
        if question is None:
            continue
        if qid in answers:
            student_answer = str(answers[qid].student_answer or "")
            confidence = answers[qid].confidence or "sure"
        elif isinstance(draft.get(qid), dict):
            student_answer = str(draft[qid].get("student_answer") or "")
            confidence = str(draft[qid].get("confidence") or "sure")
        else:
            # 未作答也按错记录，保证分母与实际出题数一致
            student_answer, confidence = "", "sure"
        graded = _grade_math_answer(question, student_answer)
        is_correct = 1 if graded.is_correct else 0
        correct_count += is_correct
        entry = {
            "question_id": qid,
            "student_answer": student_answer,
            "correct_answer": graded.correct_display,
            "is_correct": is_correct,
            "confidence": confidence,
            "signal": _math_signal(is_correct, confidence),
        }
        details.append(entry)
        review.append({
            **entry,
            "is_correct": bool(is_correct),
            "analysis": _question_analysis(question),
        })

    total = len(details)
    session.status = "submitted"
    session.total_count = total
    session.correct_count = correct_count
    session.details = details
    session.submitted_at = datetime.utcnow()

    # 错题写入错题本：同题已有记录则更新，不重复插入
    wrong_ids = [d["question_id"] for d in details if not d["is_correct"]]
    if wrong_ids:
        existing_result = await db.execute(
            select(MistakeRecord).where(
                MistakeRecord.student_id == student.id,
                MistakeRecord.question_id.in_(wrong_ids),
            )
        )
        existing = {m.question_id: m for m in existing_result.scalars().all()}
        for entry in details:
            if entry["is_correct"]:
                continue
            record = existing.get(entry["question_id"])
            if record:
                record.wrong_answer = entry["student_answer"]
                record.confidence = entry["confidence"]
                record.entry_reason = "wrong"
                record.last_wrong_at = datetime.utcnow()
                record.mastery_level = max(0, (record.mastery_level or 0) - 1)
            else:
                db.add(MistakeRecord(
                    student_id=student.id,
                    question_id=entry["question_id"],
                    wrong_answer=entry["student_answer"],
                    source_type="practice",
                    source_id=session_id,
                    confidence=entry["confidence"],
                    entry_reason="wrong",
                ))

    await db.flush()

    return {
        "correct_count": correct_count,
        "total_count": total,
        "accuracy": round(correct_count / total * 100, 1) if total > 0 else 0,
        "results": review,
    }
