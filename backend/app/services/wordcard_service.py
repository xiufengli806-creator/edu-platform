"""
词卡复习排期服务（Phase 3B）

间隔递增原则：掌握越好间隔越长。
四档等级的排期规则（天）：
  instant   秒答      streak 驱动递增: 3 -> 7 -> 15 -> 30（封顶）
  hint1     提示后会  streak 驱动递增: 1 -> 3 -> 7（封顶）
  hint2plus 多次提示  当轮回流 + 次日复习（streak 清零）
  unknown   不会      当轮回流 + 次日复习（streak 清零）

画像映射：词卡等级 -> 做题事件（供 MasteryService 聚合，与 3A 随手练汇成同一张四态画像）
  instant   -> 答对 + 确认会(sure)
  hint1     -> 答对 + 模棱两可(unsure)
  hint2plus -> 答错 + 模棱两可(unsure)
  unknown   -> 答错 + 不会(unknown)
"""
from datetime import datetime, timedelta
from typing import Optional, Tuple

# 各等级的间隔梯度（天），下标由 streak 决定并封顶
INSTANT_INTERVALS = [3, 7, 15, 30]
HINT1_INTERVALS = [1, 3, 7]

# 等级 -> (is_correct, confidence) 画像事件映射
LEVEL_TO_MASTERY_EVENT = {
    "instant": (1, "sure"),
    "hint1": (1, "unsure"),
    "hint2plus": (0, "unsure"),
    "unknown": (0, "unknown"),
}

VALID_LEVELS = set(LEVEL_TO_MASTERY_EVENT.keys())

# 需要"当轮回流"的等级
REQUEUE_LEVELS = {"hint2plus", "unknown"}


def next_schedule(level: str, prev_streak: int, now: Optional[datetime] = None) -> Tuple[int, datetime]:
    """计算本次学习后的 (新streak, 下次复习时间)

    Args:
        level: 本次掌握等级 instant/hint1/hint2plus/unknown
        prev_streak: 之前的连续答对次数
        now: 当前时间（测试注入用）
    """
    now = now or datetime.utcnow()

    if level == "instant":
        streak = prev_streak + 1
        interval = INSTANT_INTERVALS[min(streak - 1, len(INSTANT_INTERVALS) - 1)]
    elif level == "hint1":
        streak = prev_streak + 1
        interval = HINT1_INTERVALS[min(streak - 1, len(HINT1_INTERVALS) - 1)]
    else:
        # 多次提示 / 不会：清零连对，次日再见
        streak = 0
        interval = 1

    return streak, now + timedelta(days=interval)


def mastery_event_of(level: str) -> Tuple[int, str]:
    """词卡等级 -> (is_correct, confidence) 画像事件"""
    return LEVEL_TO_MASTERY_EVENT.get(level, (0, "unknown"))
