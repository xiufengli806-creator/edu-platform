"""题库完整性校验单测（审计 F09）

覆盖两类事情：
  1) 结构性坏题必须被识别出来（缺答案 / 缺选项 / 重复选项 / 答案越界 / 题干残缺）
  2) 好题不能被误杀——尤其是带圈标号（①29÷6）和「有图但图确实存在」的题
"""
from app.services.number_grading import grade_answer, is_question_judgeable
from app.services.question_integrity import (
    ANSWER_OUT_OF_RANGE,
    BLOCKING_ISSUES,
    BROKEN_TEXT,
    DUPLICATE_OPTIONS,
    MISSING_ANSWER,
    MISSING_EXPLANATION,
    MISSING_OPTIONS,
    ISSUE_LABELS,
    audit_question,
    blocking_issues,
    dedupe_options,
    describe,
    quarantine_reason,
)


def audit(qtype, content, answer, analysis=None):
    return audit_question(qtype, content, answer, analysis)


class TestGoodQuestionsAreNotFlagged:
    def test_choice_with_four_options(self):
        issues = audit("choice",
                       {"text": "下面哪个是分数？", "options": ["A. 1/2", "B. 0.5", "C. 50", "D. 12"]},
                       {"correct": "A"}, "分数表示把整体平均分")
        assert blocking_issues(issues) == []

    def test_circled_number_labels_are_in_range(self):
        """小学口算题用 ①②③ 标号，曾被误判成「答案越界」——判分器必须认得标号"""
        content = {"text": "下面哪道算式的商最大？",
                   "options": ["①29÷6", "②54÷6", "③48÷7", "④36÷7"]}
        assert blocking_issues(audit("choice", content, {"correct": "②"}, "先算商再比较")) == []
        graded = grade_answer("choice", content, {"correct": "②"}, "②")
        assert graded.is_correct and graded.correct_display == "②54÷6"
        assert is_question_judgeable("choice", content, {"correct": "②"})

    def test_figure_hint_with_images_present(self):
        content = {"text": "如图，求阴影部分面积。", "images": ["/uploads/shadow.png"],
                   "options": ["A. 12", "B. 15"]}
        assert blocking_issues(audit("choice", content, {"correct": "A"}, "数格子")) == []

    def test_short_answer_without_analysis_only_warns(self):
        """缺解析只是质量提示，不能作为下架依据"""
        issues = audit("short_answer", {"text": "3×7 等于多少？"}, {"correct": "21"})
        assert MISSING_EXPLANATION in issues
        assert blocking_issues(issues) == []
        assert quarantine_reason("short_answer", issues) is None


class TestBadQuestionsAreFlagged:
    def test_missing_answer_choice(self):
        issues = audit("choice", {"text": "选一个", "options": ["甲", "乙"]}, {"correct": ""}, "解析")
        assert MISSING_ANSWER in issues
        assert quarantine_reason("choice", issues, "解析") == "结构异常-缺少标准答案"

    def test_missing_options(self):
        issues = audit("choice", {"text": "只题干无选项"}, {"correct": "D"}, "解析")
        assert MISSING_OPTIONS in issues
        assert quarantine_reason("choice", issues, "解析").startswith("结构异常-")

    def test_duplicate_options(self):
        content = {"text": "city 的复数", "options": ["citys", "cities", "citys"]}
        issues = audit("choice", content, {"correct": "B"}, "复数规则")
        assert DUPLICATE_OPTIONS in issues
        assert quarantine_reason("choice", issues, "复数规则") == "结构异常-选择题选项重复"

    def test_answer_out_of_range(self):
        issues = audit("choice", {"text": "选一个", "options": ["甲", "乙"]}, {"correct": "D"}, "解析")
        assert ANSWER_OUT_OF_RANGE in issues

    def test_judgment_answer_not_t_or_f(self):
        issues = audit("judgment", {"text": "0 是偶数。"}, {"correct": "也许"}, "解析")
        assert ANSWER_OUT_OF_RANGE in issues

    def test_broken_formula(self):
        issues = audit("short_answer", {"text": "计算 1÷(+)。"}, {"correct": "12/5"}, "通分")
        assert BROKEN_TEXT in issues

    def test_figure_hint_without_images(self):
        issues = audit("choice", {"text": "如图，哪个最长？", "options": ["甲", "乙"]},
                       {"correct": "A"}, "看高度")
        assert BROKEN_TEXT in issues

    def test_merged_option_labels(self):
        """两个选项挤成一行（A. xxx B. yyy），说明原始选项被合并过"""
        issues = audit("choice", {"text": "选正确的一项",
                                  "options": ["A. apple B. apples", "C. 香蕉"]},
                       {"correct": "A"}, "复数")
        assert BROKEN_TEXT in issues

    def test_short_answer_missing_both_answer_and_analysis(self):
        """答案与解析都没有：既判不了分也讲不明白 → 隔离"""
        issues = audit("short_answer", {"text": "用递等式计算 26×(165－89)。"}, {"correct": ""})
        assert MISSING_ANSWER in issues
        assert quarantine_reason("short_answer", issues) == "结构异常-缺少标准答案"

    def test_short_answer_missing_answer_but_has_analysis_is_not_quarantined(self):
        """有解析的口算/书写题允许自评，先不下架（审计 F09 只挡真正坏题）"""
        issues = audit("fill_blank", {"text": "横线上填几？"}, {"correct": ""}, "把 26 看成 30 试商")
        assert MISSING_ANSWER in issues
        assert quarantine_reason("fill_blank", issues, "把 26 看成 30 试商") is None


class TestDedupeOptions:
    def test_dict_options_remapping(self):
        content = {"text": "city 的复数",
                   "options": {"A": "citys", "B": "cities", "C": "citys"}}
        answer = {"correct": "C"}
        new_c, new_a, changed = dedupe_options(content, answer)
        assert changed
        assert new_c["options"] == {"A": "citys", "B": "cities"}
        # 正确答案原本落在被删的重复项上，换位到文本所在的位置
        assert new_a["correct"] == "A"

    def test_list_options_keep_correct(self):
        content = {"text": "比较", "options": ["more difficult", "most difficult", "more difficult"]}
        new_c, new_a, changed = dedupe_options(content, {"correct": "C"})
        assert changed and new_c["options"] == ["more difficult", "most difficult"]
        assert new_a["correct"] == "A"

    def test_no_change_when_options_unique(self):
        content = {"text": "x", "options": ["a", "b"]}
        assert dedupe_options(content, {"correct": "A"})[2] is False

    def test_deduped_question_passes_audit(self):
        content = {"text": "city 的复数", "options": ["citys", "cities", "citys"]}
        new_c, new_a, _ = dedupe_options(content, {"correct": "B"})
        assert blocking_issues(audit("choice", new_c, new_a, "复数规则")) == []


class TestLabelsFitColumn:
    def test_reason_within_disabled_reason_column(self):
        """questions.disabled_reason 是 VARCHAR(50)，超了会写库失败"""
        for issue in BLOCKING_ISSUES:
            reason = quarantine_reason("choice", [issue], "解析有内容")
            assert reason and len(reason) <= 50
            assert ISSUE_LABELS[issue] in describe([issue])
