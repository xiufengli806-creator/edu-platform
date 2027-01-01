"""Summarize completed home-page learning activity by China calendar day."""
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import event, func, inspect, select

from app.models.calc_session import CalcSession
from app.models.character import StudentCharacterRecord
from app.models.daily_learning import DailyLearningEvent
from app.models.vocab_book import VocabBookRecord
from app.models.vocab_catalog import VocabEntryRecord
from app.models.wordcard import WordCardRecord

CHINA_TIME = ZoneInfo("Asia/Shanghai")
ACTIVITY_SOURCES = {
    WordCardRecord: ("words", "word", "last_learned_at"),
    VocabBookRecord: ("words", "word", "last_learned_at"),
    VocabEntryRecord: ("words", "word", "last_learned_at"),
    StudentCharacterRecord: ("characters", "character", "last_reviewed_at"),
}


def _local_date(timestamp):
    return timestamp.replace(tzinfo=timezone.utc).astimezone(CHINA_TIME).date()


def _item_key(item, record_id):
    return (item or "").strip().casefold() or record_id


def _record_activity(mapper, connection, record):
    kind, item_attr, time_attr = ACTIVITY_SOURCES[mapper.class_]
    timestamp = getattr(record, time_attr)
    history = inspect(record).attrs[time_attr].history
    if timestamp is None or not history.has_changes():
        return

    timestamps = [timestamp]
    # Keep the previous day when a pre-existing record is reviewed again.
    timestamps.extend(
        previous for previous in history.deleted
        if previous is not None and _local_date(previous) != _local_date(timestamp)
    )
    connection.execute(DailyLearningEvent.__table__.insert(), [
        {
            "kind": kind,
            "owner_id": record.student_id,
            "item": _item_key(getattr(record, item_attr), record.id),
            "occurred_at": occurred_at,
        }
        for occurred_at in timestamps
    ])


for model in ACTIVITY_SOURCES:
    # Mapper events share the source write's transaction.
    event.listen(model, "after_insert", _record_activity)
    event.listen(model, "after_update", _record_activity)


async def get_daily_learning(db, student_id, user_id, *, today=None):
    today = today or datetime.now(CHINA_TIME).date()
    dates = [today - timedelta(days=offset) for offset in range(6, -1, -1)]
    start = datetime.combine(dates[0], time.min, CHINA_TIME).astimezone(timezone.utc).replace(tzinfo=None)
    end = start + timedelta(days=7)
    days = {
        day: {"date": day.isoformat(), "words": set(), "characters": set(), "math_questions": 0, "math_correct": 0}
        for day in dates
    }

    owners = {"words": student_id, "characters": user_id}
    for kind, owner in owners.items():
        recorded = await db.execute(
            select(DailyLearningEvent.item, DailyLearningEvent.occurred_at).where(
                DailyLearningEvent.kind == kind,
                DailyLearningEvent.owner_id == owner,
                DailyLearningEvent.occurred_at >= start,
                DailyLearningEvent.occurred_at < end,
            )
        )
        for item, timestamp in recorded:
            days[_local_date(timestamp)][kind].add(item)

    # Older records retained the latest learning/review timestamp per item.
    for model, (kind, item_attr, time_attr) in ACTIVITY_SOURCES.items():
        item_column, timestamp_column = getattr(model, item_attr), getattr(model, time_attr)
        records = await db.execute(
            select(model.id, item_column, timestamp_column).where(
                model.student_id == owners[kind], timestamp_column >= start, timestamp_column < end,
            )
        )
        for record_id, item, timestamp in records:
            days[_local_date(timestamp)][kind].add(_item_key(item, record_id))

    completed = func.coalesce(CalcSession.completed_at, CalcSession.created_at)
    sessions = await db.execute(
        select(completed, CalcSession.question_count, CalcSession.correct_count).where(
            CalcSession.student_id == student_id, CalcSession.status == "completed",
            completed >= start, completed < end,
        )
    )
    for timestamp, questions, correct in sessions:
        day = days[_local_date(timestamp)]
        day["math_questions"] += questions or 0
        day["math_correct"] += correct or 0

    return [
        {**day, "words": len(day["words"]), "characters": len(day["characters"])}
        for day in days.values()
    ]
