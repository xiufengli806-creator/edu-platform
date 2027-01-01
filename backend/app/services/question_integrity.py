"""题库完整性校验（审计 F09）

一条题在进入学生端之前必须过同一套检查，避免「渲染出来却没有可选答案」
「答对了也被判错」这类结构性坏题：

- 出题路由：与 number_grading.is_question_judgeable 一起用，坏题当场隔离
- 入库路径：create / import 前调用 audit_question，结构性问题一律挡在门外
- 盘点脚本：scripts/check_question_integrity.py 全库扫描 + 批量隔离

这里只判「结构」，不判「知识点讲得对不对」；缺解析（missing_explanation）
只是质量提示，不作为下架依据。
"""
from typing import Any, Dict, List, Optional, Tuple

from app.services.number_grading import (
    _LETTERS,
    expected_raw_text,
    judgment_value,
    loads_dict,
    option_list,
    question_text,
    resolve_choice_index,
)

# 结构问题码（英文标识，便于程序判断；中文描述用于提示文案）
MISSING_ANSWER = "missing_answer"
MISSING_OPTIONS = "missing_options"
DUPLICATE_OPTIONS = "duplicate_options"
ANSWER_OUT_OF_RANGE = "answer_out_of_range"
BROKEN_TEXT = "broken_text"
MISSING_EXPLANATION = "missing_explanation"

ISSUE_LABELS: Dict[str, str] = {
    MISSING_ANSWER: "缺少标准答案",
    MISSING_OPTIONS: "选择题没有选项",
    DUPLICATE_OPTIONS: "选择题选项重复",
    ANSWER_OUT_OF_RANGE: "标准答案落在选项之外",
    BROKEN_TEXT: "题干或选项文本残缺（公式/被指代句丢失）",
    MISSING_EXPLANATION: "缺少解析（仅提示，不下架）",
}

# 会导致坏题出现在学生面前的结构性问题
BLOCKING_ISSUES = (
    MISSING_ANSWER,
    MISSING_OPTIONS,
    DUPLICATE_OPTIONS,
    ANSWER_OUT_OF_RANGE,
    BROKEN_TEXT,
)

# 题干残缺的明显痕迹：OCR/公式丢了内容，却留下空壳
_BROKEN_PATTERNS = (
    "÷(+)",           # 分数被吃掉：1÷(1/4+1/6) → 1÷(+)
    "(+)",
    "画“”",           # 指代的句子没跟过来
    "画\"\"",
)
# 「如图」类题干只在图片真的没入库时才算残缺
_FIGURE_HINTS = ("如图", "如右图", "下图", "圆圈里", "看图片")
_OPTION_INNER_LABEL = ("A.", "B.", "C.", "D.", "E.")


def has_explanation(content: Any, answer: Any, analysis: Any) -> bool:
    """解析可以放在三处历史位置，任一有值即算有解析"""
    if str(analysis or "").strip():
        return True
    c, a = loads_dict(content), loads_dict(answer)
    for holder in (a, c):
        for key in ("explanation", "analysis"):
            if str(holder.get(key) or "").strip():
                return True
    return False


def audit_question(
    question_type: str,
    content: Any,
    answer: Any,
    analysis: Any = None,
) -> List[str]:
    """返回该题的结构问题列表（空列表 = 结构完好）"""
    qtype = str(question_type or "")
    c = loads_dict(content)
    issues: List[str] = []
    expected = expected_raw_text(answer)

    if not question_text(c):
        issues.append(BROKEN_TEXT)

    if qtype == "choice":
        options = option_list(c)
        if len(options) < 2:
            issues.append(MISSING_OPTIONS)
        else:
            texts = [str(o).strip() for o in options]
            if len(set(texts)) != len(texts):
                issues.append(DUPLICATE_OPTIONS)
            if not expected:
                issues.append(MISSING_ANSWER)
            elif resolve_choice_index(options, expected) is None:
                issues.append(ANSWER_OUT_OF_RANGE)
            # 选项里又嵌了一层选项字母，说明原始选项被合并过（两选项合一行的坏题）
            merged = [t for t in texts if any(lbl in t[1:] for lbl in _OPTION_INNER_LABEL)]
            if merged and len(options) < 4:
                issues.append(BROKEN_TEXT)
    elif qtype == "judgment":
        if not expected:
            issues.append(MISSING_ANSWER)
        elif judgment_value(expected) not in ("T", "F"):
            issues.append(ANSWER_OUT_OF_RANGE)
    else:
        # fill_blank / short_answer / answer：没有标准答案就无法判分
        if not expected:
            issues.append(MISSING_ANSWER)

    blob = question_text(c) + " " + " ".join(str(o) for o in option_list(c))
    if any(p in blob for p in _BROKEN_PATTERNS):
        if BROKEN_TEXT not in issues:
            issues.append(BROKEN_TEXT)
    # 题面要求看图、却没有图片与图片地址，学生只能看到一句「如图」
    if not c.get("images") and any(h in question_text(c) for h in _FIGURE_HINTS):
        if BROKEN_TEXT not in issues:
            issues.append(BROKEN_TEXT)

    if not has_explanation(c, answer, analysis) and MISSING_EXPLANATION not in issues:
        issues.append(MISSING_EXPLANATION)
    return issues


def is_blocking(issue: str) -> bool:
    return issue in BLOCKING_ISSUES


def blocking_issues(issues: List[str]) -> List[str]:
    return [i for i in issues if is_blocking(i)]


def quarantine_reason(question_type: str, issues: List[str], analysis: Any = None) -> Optional[str]:
    """该不该下架；返回写入 questions.disabled_reason 的短原因（列长 50）

    判分型题型（choice/judgment）缺答案就是坏题；填空与问答若同时缺答案和
    解析，学生既答不了也看不到讲解，同样先隔离，等人工补全再放开。
    """
    qtype = str(question_type or "")
    blocking = blocking_issues(issues)
    if not blocking:
        return None
    if MISSING_ANSWER in blocking and qtype not in ("choice", "judgment"):
        # 只有「答案 + 解析」都没有才隔离，避免误伤可自评的口算/书写题
        if has_explanation({}, {}, analysis):
            blocking = [i for i in blocking if i != MISSING_ANSWER]
        if not blocking:
            return None
    label = ISSUE_LABELS[blocking[0]]
    return f"结构异常-{label}"[:50]


def dedupe_options(content: Any, answer: Any) -> Tuple[Dict[str, Any], Dict[str, Any], bool]:
    """选项去重：删掉重复项并按原顺序重排字母，标准答案跟着改到新位置

    只处理「完全同文」的重复选项（题库生成时误把同一个干扰项写了两遍），
    正确项文本保持不变，因此不会改变题目含义。选项既可以是 list，
    也可以是存量的 {"A": …, "B": …} 形式。
    """
    c, a = dict(loads_dict(content)), dict(loads_dict(answer))
    raw_options = c.get("options")
    as_dict = isinstance(raw_options, dict)
    if as_dict:
        options = [str(raw_options[k]) for k in sorted(raw_options.keys(), key=str)]
    elif isinstance(raw_options, (list, tuple)):
        options = [str(o) for o in raw_options]
    else:
        return c, a, False
    if len(options) < 2:
        return c, a, False

    kept: List[str] = []
    for opt in options:
        if str(opt).strip() not in [str(k).strip() for k in kept]:
            kept.append(opt)
    if len(kept) == len(options):
        return c, a, False

    correct_index = resolve_choice_index(options, expected_raw_text(a))
    if correct_index is None:
        return c, a, False
    target = str(options[correct_index]).strip()
    new_index = next(
        (i for i, opt in enumerate(kept) if str(opt).strip() == target), None
    )
    if new_index is None:
        return c, a, False

    if as_dict:
        c["options"] = {_LETTERS[i]: kept[i] for i in range(len(kept))}
    else:
        c["options"] = kept
    raw = a.get("correct")
    # 标准答案存的是单个字母时跟着换位；存的是选项文本时不动（文本仍与新列表匹配）
    if isinstance(raw, str) and len(raw.strip()) == 1 and raw.strip().upper() in _LETTERS:
        a["correct"] = _LETTERS[new_index]
    return c, a, True


def describe(issues: List[str]) -> str:
    """给接口/脚本用的一行中文说明"""
    return "；".join(ISSUE_LABELS.get(i, i) for i in issues)
