"""词卡（Phase 3B）核心逻辑单元测试：复习排期与画像事件映射"""
from datetime import datetime, timedelta

from app.services.wordcard_service import (
    next_schedule,
    mastery_event_of,
    REQUEUE_LEVELS,
)

NOW = datetime(2026, 7, 30, 12, 0, 0)


def days_later(dt, days):
    return dt == NOW + timedelta(days=days)


class TestNextSchedule:
    """间隔递增排期"""

    def test_instant_intervals_grow(self):
        # 秒答：3 -> 7 -> 15 -> 30，streak 递增
        streak, at = next_schedule("instant", 0, NOW)
        assert streak == 1 and days_later(at, 3)
        streak, at = next_schedule("instant", 1, NOW)
        assert streak == 2 and days_later(at, 7)
        streak, at = next_schedule("instant", 2, NOW)
        assert streak == 3 and days_later(at, 15)
        streak, at = next_schedule("instant", 3, NOW)
        assert streak == 4 and days_later(at, 30)

    def test_instant_interval_caps_at_30(self):
        # 连对很多次后间隔封顶
        _, at = next_schedule("instant", 10, NOW)
        assert days_later(at, 30)

    def test_hint1_intervals(self):
        streak, at = next_schedule("hint1", 0, NOW)
        assert streak == 1 and days_later(at, 1)
        streak, at = next_schedule("hint1", 1, NOW)
        assert streak == 2 and days_later(at, 3)
        _, at = next_schedule("hint1", 5, NOW)
        assert days_later(at, 7)  # 封顶

    def test_weak_levels_reset_streak_and_next_day(self):
        # 多次提示/不会：连对清零、次日复习
        for level in ["hint2plus", "unknown"]:
            streak, at = next_schedule(level, 5, NOW)
            assert streak == 0, f"{level} 应清零 streak"
            assert days_later(at, 1), f"{level} 应次日复习"

    def test_requeue_levels(self):
        assert "hint2plus" in REQUEUE_LEVELS
        assert "unknown" in REQUEUE_LEVELS
        assert "instant" not in REQUEUE_LEVELS
        assert "hint1" not in REQUEUE_LEVELS


class TestMasteryEventMapping:
    """词卡等级 -> 四态画像事件"""

    def test_instant_maps_to_confident_correct(self):
        assert mastery_event_of("instant") == (1, "sure")

    def test_hint1_maps_to_unsure_correct(self):
        assert mastery_event_of("hint1") == (1, "unsure")

    def test_hint2plus_maps_to_unsure_wrong(self):
        assert mastery_event_of("hint2plus") == (0, "unsure")

    def test_unknown_maps_to_unknown_wrong(self):
        assert mastery_event_of("unknown") == (0, "unknown")

    def test_invalid_level_falls_back_safely(self):
        assert mastery_event_of("bogus") == (0, "unknown")
