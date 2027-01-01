"""讲解学习进度语义单元测试（A2：作答推进学习进度）

覆盖两条口径：
1. 进度只升不降（滚动上报不得把已完成拽回学习中）；
2. 提交作答顶到完成线即转 completed 并写入 completed_at。
"""
import asyncio

from app.models.explanation import ExplanationLearningRecord
from app.services.explanation_service import LearningRecordService


def _record(progress: int, status: str) -> ExplanationLearningRecord:
    return ExplanationLearningRecord(
        user_id="u-1",
        explanation_id="e-1",
        progress=progress,
        status=status,
        time_spent=0,
    )


class TestProgressWatermark:
    def test_progress_never_regresses(self):
        rec = _record(LearningRecordService.LEARNED_PROGRESS_FLOOR, "completed")
        rec.update_progress(20)
        assert rec.progress == LearningRecordService.LEARNED_PROGRESS_FLOOR
        assert rec.status == "completed"

    def test_higher_progress_still_applies(self):
        rec = _record(40, "learning")
        rec.update_progress(70)
        assert rec.progress == 70
        assert rec.status == "learning"

    def test_progress_is_clamped(self):
        rec = _record(0, "not_started")
        rec.update_progress(250)
        assert rec.progress == 100
        assert rec.status == "completed"


class TestMarkLearned:
    """mark_learned 两条分支：未完成顶到完成线，已完成只累加时长"""

    async def _mark(self, rec, time_increment=0):
        class FakeDB:
            async def flush(self):
                return None

        async def fake_get_or_create(db, user_id, explanation_id):
            return rec

        original = LearningRecordService.get_or_create
        LearningRecordService.get_or_create = staticmethod(fake_get_or_create)
        try:
            return await LearningRecordService.mark_learned(
                FakeDB(), "u-1", "e-1", time_increment=time_increment
            )
        finally:
            LearningRecordService.get_or_create = original

    def test_marks_unfinished_as_learned(self):
        rec = _record(10, "learning")
        out = asyncio.run(self._mark(rec))
        assert out.status == "completed"
        assert out.progress == LearningRecordService.LEARNED_PROGRESS_FLOOR
        assert out.completed_at

    def test_already_completed_keeps_completed_at(self):
        rec = _record(95, "completed")
        rec.completed_at = "2026-10-10T00:00:00"
        out = asyncio.run(self._mark(rec, time_increment=30))
        assert out.completed_at == "2026-10-10T00:00:00"
        assert out.time_spent == 30
