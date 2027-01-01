"""
KET 词卡自然日课表

权威来源：词卡生产流水线的 weekly-calendar（每天最多 6 新词，第 7 天复习栏）。
平台只读这份精简课表（backend/data/ket/card-schedule.json），按学生计划的
started_at（上海时区自然日）映射到词卡相对第 N 天，返回当日词条。

新词日：chapter_code + 主题内 1-based first/last_position。
复习日：复用同周全部新词日的词条（与词卡复习栏一致），不依赖冻结 UUID。
"""
from __future__ import annotations

import json
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional
from zoneinfo import ZoneInfo

KET_SERIES_KEY = "ket"
KET_DAILY_WORDS = 6
SHANGHAI = ZoneInfo("Asia/Shanghai")

_SCHEDULE_CANDIDATES = (
    Path(__file__).resolve().parents[2] / "data" / "ket" / "card-schedule.json",
    Path(__file__).resolve().parents[3]
    / "deliverables" / "knowledge-cards" / "ket-production" / "weekly-calendar.json",
)


def is_ket_series(key: str) -> bool:
    return key == KET_SERIES_KEY


def shanghai_today(now: Optional[datetime] = None) -> date:
    if now is None:
        now = datetime.now(tz=SHANGHAI)
    elif now.tzinfo is None:
        now = now.replace(tzinfo=SHANGHAI)
    else:
        now = now.astimezone(SHANGHAI)
    return now.date()


def plan_start_date(started_at: datetime) -> date:
    """计划开始日按上海日历；naive UTC 存库时按 UTC 日期再转到上海日界。"""
    if started_at.tzinfo is None:
        # 历史字段按 UTC naive 写入；转到上海自然日，避免晚间开计划跨日偏差过大
        started_at = started_at.replace(tzinfo=ZoneInfo("UTC")).astimezone(SHANGHAI)
    else:
        started_at = started_at.astimezone(SHANGHAI)
    return started_at.date()


@lru_cache(maxsize=1)
def _load_raw_schedule() -> Dict[str, Any]:
    for path in _SCHEDULE_CANDIDATES:
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    raise FileNotFoundError("KET card-schedule.json not found")


def load_schedule(path: Optional[Path] = None) -> Dict[str, Any]:
    if path is not None:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    return _load_raw_schedule()


def clear_schedule_cache() -> None:
    _load_raw_schedule.cache_clear()


def schedule_days(schedule: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    data = schedule or load_schedule()
    return list(data.get("days") or [])


def max_calendar_day(schedule: Optional[Dict[str, Any]] = None) -> int:
    days = schedule_days(schedule)
    return max((d["calendar_day"] for d in days), default=0)


def calendar_day_for(started_at: datetime, today: Optional[date] = None) -> int:
    start = plan_start_date(started_at)
    today = today or shanghai_today()
    return max(1, (today - start).days + 1)


def day_at(calendar_day: int, schedule: Optional[Dict[str, Any]] = None) -> Optional[Dict[str, Any]]:
    for d in schedule_days(schedule):
        if d["calendar_day"] == calendar_day:
            return d
    return None


def chapters_by_code(chapters: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for ch in chapters:
        code = ch.get("code") or ch.get("source_id")
        if code:
            out[str(code)] = ch
    return out


def slice_chapter_entries(chapter: Dict[str, Any], first_position: int, last_position: int) -> List[Dict[str, Any]]:
    """主题内 1-based 闭区间切片；越界则截到现有词条。"""
    entries = chapter.get("entries") or []
    lo = max(1, int(first_position))
    hi = max(lo, int(last_position))
    return entries[lo - 1:hi]


def entries_for_new_day(day: Dict[str, Any], by_code: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    code = day.get("chapter_code")
    chapter = by_code.get(code) if code else None
    if not chapter:
        return []
    return slice_chapter_entries(chapter, day["first_position"], day["last_position"])


def entries_for_review_day(day: Dict[str, Any], schedule: Dict[str, Any],
                           by_code: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    week = day["week"]
    collected: List[Dict[str, Any]] = []
    for d in schedule_days(schedule):
        if d.get("week") == week and d.get("kind") == "new":
            collected.extend(entries_for_new_day(d, by_code))
    return collected


def resolve_day_entries(day: Dict[str, Any], chapters: List[Dict[str, Any]],
                        schedule: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    data = schedule or load_schedule()
    by_code = chapters_by_code(chapters)
    kind = day.get("kind")
    if kind == "new":
        return entries_for_new_day(day, by_code)
    if kind == "review":
        return entries_for_review_day(day, data, by_code)
    return []


def completed_new_words_before(calendar_day: int, schedule: Optional[Dict[str, Any]] = None) -> int:
    """词卡第 N 天开始前，已经排过的新词总数（用于进度条对齐自然日）。"""
    total = 0
    for d in schedule_days(schedule):
        if d["calendar_day"] >= calendar_day:
            break
        if d.get("kind") == "new":
            total += int(d.get("new_words") or 0)
    return total


def last_new_chapter_code(calendar_day: int, schedule: Optional[Dict[str, Any]] = None) -> Optional[str]:
    code = None
    for d in schedule_days(schedule):
        if d["calendar_day"] > calendar_day:
            break
        if d.get("kind") == "new" and d.get("chapter_code"):
            code = d["chapter_code"]
    return code


def schedule_progress_view(calendar_day: int, total_words: int,
                           schedule: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    data = schedule or load_schedule()
    span = max_calendar_day(data)
    # 含当日新词：自然日当天词卡已翻开，进度条跟词卡第 N 天对齐
    completed = min(completed_new_words_before(calendar_day + 1, data), total_words)
    day = day_at(calendar_day, data) if calendar_day <= span else None
    finished = calendar_day > span or (day is not None and day.get("kind") == "after_new_vocabulary_completed")
    return {
        "completed_words": completed,
        "total_words": total_words,
        "remaining": max(0, total_words - completed),
        "current_day": min(calendar_day, span) if span else calendar_day,
        "total_days": span,
        "is_finished": finished,
    }


def build_today_payload(*, plan_started_at: datetime, chapters: List[Dict[str, Any]],
                        today: Optional[date] = None,
                        schedule: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """组装今日批次元数据（不含逐词 progress 贴片）。"""
    data = schedule or load_schedule()
    span = max_calendar_day(data)
    cal_day = calendar_day_for(plan_started_at, today=today)
    day = day_at(cal_day, data) if cal_day <= span else None
    if day is None and cal_day > span:
        kind = "finished"
        entries: List[Dict[str, Any]] = []
        meta = {
            "calendar_day": cal_day,
            "week": None,
            "weekday": None,
            "kind": kind,
            "new_words": 0,
        }
    elif day is None:
        kind = "missing"
        entries = []
        meta = {
            "calendar_day": cal_day,
            "week": None,
            "weekday": None,
            "kind": kind,
            "new_words": 0,
        }
    else:
        kind = day.get("kind") or "new"
        entries = resolve_day_entries(day, chapters, data)
        meta = {
            "calendar_day": day["calendar_day"],
            "week": day.get("week"),
            "weekday": day.get("weekday"),
            "kind": kind,
            "new_words": int(day.get("new_words") or 0),
            "chapter_code": day.get("chapter_code"),
            "new_day": day.get("new_day"),
            "review_words": day.get("review_words"),
        }

    flat = [e for ch in chapters for e in ch["entries"]]
    progress = schedule_progress_view(meta["calendar_day"], len(flat), data)
    return {
        "schedule_mode": "ket_card_calendar",
        "daily_words": KET_DAILY_WORDS,
        "day": meta,
        "entries": entries,
        "flat": flat,
        # 偏移量 = 今日之前已排新词，复习日不占新词偏移
        "offset": completed_new_words_before(meta["calendar_day"], data),
        "progress": progress,
    }
