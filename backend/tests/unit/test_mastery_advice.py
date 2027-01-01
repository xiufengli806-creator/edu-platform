"""A3 诊断建议（规则模板）单元测试

覆盖：四态各自的文案取向、蒙对与保鲜期附加提示、无数据时的兜底，
以及写回路径把 advice 与版本水印一起刷新（保证文案与计数自洽）。
不依赖数据库，直接对模型对象求值。
"""
from datetime import datetime, timedelta

from app.models.cognition import KnowledgePointMastery
from app.services.mastery_service import (
    MASTERED_DECAY_DAYS,
    MasteryService,
)


def build(status: str, recent: list, **stats) -> KnowledgePointMastery:
    m = KnowledgePointMastery()
    m.status = status
    m.recent_results = recent
    m.total_count = stats.get("total_count", len(recent))
    m.correct_count = stats.get("correct_count", sum(1 for r in recent if r["correct"] == 1))
    m.wrong_count = stats.get("wrong_count", sum(1 for r in recent if r["correct"] == 0))
    m.confident_wrong_count = stats.get("confident_wrong_count", 0)
    m.unsure_count = stats.get("unsure_count", 0)
    m.unknown_count = stats.get("unknown_count", 0)
    m.lucky_guess_count = stats.get("lucky_guess_count", 0)
    return m


def ev(correct: int, confidence: str = "sure", at: datetime = None) -> dict:
    return {"correct": correct, "confidence": confidence, "at": (at or datetime.utcnow()).isoformat()}


class TestBuildAdvice:
    def test_no_evidence_falls_back(self):
        """没有作答记录时不给结论，只给下一步动作"""
        advice = MasteryService.build_advice(build("blank", []))
        assert "还没有有效作答记录" in advice
        assert "依据：近0次" not in advice

    def test_advice_contains_traceable_evidence(self):
        """文案里必须带可追溯的计数，家长能拿去对上练习记录"""
        m = build("fuzzy", [ev(1), ev(0, "unsure"), ev(1, "unsure")])
        advice = MasteryService.build_advice(m)
        assert "依据：近3次答对2次（67%）" in advice
        assert "「不确定」2次" in advice

    def test_status_templates_are_distinct(self):
        """四态各说各的行动，不能都糊成一句「多练习」"""
        for status, keyword in [
            ("mastered", "真会"),
            ("false_mastery", "假会"),
            ("fuzzy", "模糊"),
            ("blank", "空白"),
        ]:
            advice = MasteryService.build_advice(build(status, [ev(1)]))
            assert f"状态：{keyword}" in advice, status

    def test_false_mastery_points_at_confidence_reset(self):
        """假会的关键动作是这一轮别再用默认「很确定」"""
        advice = MasteryService.build_advice(build("false_mastery", [ev(0, "sure")]))
        assert "「不确定」" in advice
        assert "常见错误" in advice

    def test_lucky_guess_is_called_out(self):
        m = build("fuzzy", [ev(1, "unknown")], lucky_guess_count=2)
        assert "蒙对" in MasteryService.build_advice(m)

    def test_decayed_mastered_asks_review_first(self):
        """真会但过了保鲜期：文案要先安排复习，而不是继续推新"""
        stale = [ev(1, "sure", at=datetime.utcnow() - timedelta(days=MASTERED_DECAY_DAYS + 3))]
        advice = MasteryService.build_advice(build("mastered", stale))
        assert "保鲜期" in advice
        assert "先复习" in advice

    def test_small_sample_warns(self):
        """样本不足时明确告知结论会变动，避免一句话下死判断"""
        advice = MasteryService.build_advice(build("fuzzy", [ev(1, "unsure")], total_count=1))
        assert "样本较少" in advice


class TestRefreshAdvice:
    def test_writes_advice_and_version_watermark(self):
        m = build("mastered", [ev(1), ev(1)], total_count=7)
        advice = MasteryService.refresh_advice(m)
        assert m.ai_advice == advice
        assert m.advice_stat_version == 7

    def test_cache_invalidation_follows_total_count(self):
        """计数一涨，缓存的旧文案就应判为过期（接口据此重新生成）"""
        m = build("fuzzy", [ev(1)], total_count=3)
        MasteryService.refresh_advice(m)
        assert m.advice_stat_version == m.total_count
        m.total_count = 4
        assert m.advice_stat_version != m.total_count
