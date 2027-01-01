"""KET 词卡自然日课表：按相对第 N 天切新词 / 复用复习栏。"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.services import ket_card_schedule as ket


MINI = {
    "version": "test",
    "week_count": 1,
    "days": [
        {"calendar_day": 1, "week": 1, "weekday": 1, "kind": "new", "new_words": 6,
         "chapter_code": "k-person", "first_position": 1, "last_position": 6, "new_day": 1},
        {"calendar_day": 2, "week": 1, "weekday": 2, "kind": "new", "new_words": 6,
         "chapter_code": "k-person", "first_position": 7, "last_position": 12, "new_day": 2},
        {"calendar_day": 7, "week": 1, "weekday": 7, "kind": "review", "new_words": 0, "review_words": 12},
    ],
}


def _chapters():
    words = [f"w{i}" for i in range(1, 13)]
    entries = [
        {"entry_id": f"e{i}", "word": w, "chapter_id": "ch1", "meaning": w}
        for i, w in enumerate(words, 1)
    ]
    return [{"id": "ch1", "code": "k-person", "name": "个人", "emoji": "📗", "entries": entries}]


def test_calendar_day_from_started_at():
    started = datetime(2026, 10, 27, 8, 0, 0, tzinfo=ZoneInfo("Asia/Shanghai"))
    assert ket.calendar_day_for(started, today=date(2026, 10, 27)) == 1
    assert ket.calendar_day_for(started, today=date(2026, 11, 2)) == 7


def test_new_day_slices_six_words():
    day = MINI["days"][0]
    got = ket.resolve_day_entries(day, _chapters(), MINI)
    assert [e["word"] for e in got] == ["w1", "w2", "w3", "w4", "w5", "w6"]


def test_review_day_reuses_same_week_new_words():
    day = MINI["days"][2]
    got = ket.resolve_day_entries(day, _chapters(), MINI)
    assert [e["word"] for e in got] == [f"w{i}" for i in range(1, 13)]


def test_build_today_payload_day1():
    started = datetime(2026, 10, 27, 1, 0, 0)  # naive UTC
    payload = ket.build_today_payload(
        plan_started_at=started, chapters=_chapters(),
        today=date(2026, 10, 27), schedule=MINI,
    )
    assert payload["schedule_mode"] == "ket_card_calendar"
    assert payload["day"]["kind"] == "new"
    assert payload["day"]["calendar_day"] == 1
    assert [e["word"] for e in payload["entries"]] == ["w1", "w2", "w3", "w4", "w5", "w6"]
    assert payload["progress"]["completed_words"] == 6


def test_real_card_schedule_loads_and_day1_positions():
    data = ket.load_schedule()
    assert data["day_count"] >= 280 or len(data["days"]) >= 280
    day1 = ket.day_at(1, data)
    assert day1["kind"] == "new"
    assert day1["chapter_code"] == "k-person"
    assert day1["first_position"] == 1 and day1["last_position"] == 6
    rev = ket.day_at(7, data)
    assert rev["kind"] == "review"
