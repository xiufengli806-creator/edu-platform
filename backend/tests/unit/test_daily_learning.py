import asyncio
from datetime import date, datetime
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.models.base import Base
from app.models.calc_session import CalcSession
from app.models.character import StudentCharacterRecord
from app.models.daily_learning import DailyLearningEvent
from app.models.vocab_book import VocabBookRecord
from app.models.vocab_catalog import VocabEntryRecord
from app.models.wordcard import WordCardRecord
from app.services.daily_learning import get_daily_learning


def test_daily_learning_preserves_reviews_and_uses_china_midnight():
    asyncio.run(_check_daily_learning())


async def _check_daily_learning():
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    models = [
        DailyLearningEvent, WordCardRecord, VocabBookRecord, VocabEntryRecord,
        StudentCharacterRecord, CalcSession,
    ]
    try:
        async with engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all, tables=[model.__table__ for model in models])

        async with AsyncSession(engine, expire_on_commit=False) as db:
            yesterday = datetime(2026, 12, 3, 15, 59)
            today = datetime(2026, 12, 3, 16)
            word = WordCardRecord(
                student_id="student", knowledge_point_id="kp", item_index=0,
                word="Apple", last_learned_at=yesterday,
            )
            character = StudentCharacterRecord(
                student_id="user", character_id="character", character="学", last_reviewed_at=yesterday,
            )
            db.add_all([word, character])
            await db.commit()

            word.last_learned_at = today
            character.last_reviewed_at = today
            db.add_all([
                VocabBookRecord(student_id="student", book_id="book", word_index=0, word="apple", last_learned_at=today),
                CalcSession(student_id="student", grade=1, status="completed", completed_at=today, question_count=6, correct_count=4),
                CalcSession(student_id="student", grade=1, status="completed", completed_at=today, question_count=4, correct_count=3),
                CalcSession(student_id="student", grade=1, status="in_progress", created_at=today, question_count=12),
                CalcSession(student_id="other", grade=1, status="completed", completed_at=today, question_count=12),
            ])
            await db.commit()

            # Core insert mirrors historical data predating the activity table.
            await db.execute(VocabEntryRecord.__table__.insert().values(
                student_id="student", entry_id="old", word="pear", last_learned_at=yesterday,
            ))
            days = await get_daily_learning(db, "student", "user", today=date(2026, 12, 4))

            assert len(days) == 7
            assert days[-2] == {
                "date": "2026-12-03", "words": 2, "characters": 1, "math_questions": 0, "math_correct": 0,
            }
            assert days[-1] == {
                "date": "2026-12-04", "words": 1, "characters": 1, "math_questions": 10, "math_correct": 7,
            }
    finally:
        await engine.dispose()
