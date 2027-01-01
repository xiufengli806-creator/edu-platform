"""场景词书存量适配器：一册一个场景（vocab_books），记录写 vocab_book_records

学习记录依赖 content_items 数组下标 word_index，因此本适配器的词条顺序
必须与改造前 _build_chapters 的输出完全一致（按 category, difficulty, name 排）。
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import select

from app.models.vocab_book import VocabBook, VocabBookRecord
from app.services.vocab_sources.base import (
    EntryProgress, VocabSourceAdapter, apply_result, to_progress,
)
from app.services.vocab_sources.utils import infer_type, parse_items, phrase_brief


class SceneLegacyAdapter(VocabSourceAdapter):
    source_type = "scene_legacy"

    async def list_chapters(self, db, series: Dict[str, Any]) -> List[Dict[str, Any]]:
        result = await db.execute(
            select(VocabBook).order_by(VocabBook.category, VocabBook.difficulty, VocabBook.name)
        )
        chapters: List[Dict[str, Any]] = []
        for book in result.scalars().all():
            items = parse_items(book.content_items)
            if not items:
                continue
            chapters.append({
                "id": book.id,
                "name": book.name,
                "emoji": book.emoji or "📙",
                "category": book.category,
                "difficulty": book.difficulty,
                "description": book.description,
                "source_type": "book",
                "source_id": book.id,
                "unit_count": 0,
                "entries": [{
                    "word": it["text"],
                    "type": infer_type(it["text"], it.get("type")),
                    "phonetic": it.get("phonetic"),
                    "meaning": it.get("meaning", ""),
                    "example": it.get("example"),
                    "phrase": phrase_brief(it),
                    "unit": "",
                    "source_type": "book",
                    "source_id": book.id,
                    "chapter_id": book.id,
                    "knowledge_point_id": None,
                    "item_index": None,
                    "word_index": idx,
                } for idx, it in enumerate(items)],
            })
        return chapters

    def progress_key(self, entry: Dict[str, Any]) -> Any:
        return (entry.get("source_id"), entry.get("word_index"))

    async def progress_map(self, db, student_id: str, chapters: List[Dict[str, Any]]) -> Dict[Any, EntryProgress]:
        book_ids = list({ch["source_id"] for ch in chapters if ch["source_type"] == "book"})
        if not book_ids:
            return {}
        res = await db.execute(
            select(VocabBookRecord).where(
                VocabBookRecord.student_id == student_id,
                VocabBookRecord.book_id.in_(book_ids),
            )
        )
        return {(r.book_id, r.word_index): to_progress(r) for r in res.scalars().all()}

    def locate_entry(self, chapter, *, entry_id=None, knowledge_point_id=None, item_index=None, word_index=None):
        if word_index is None:
            return None
        for e in chapter["entries"]:
            if e["word_index"] == word_index:
                return e
        return None

    async def upsert_record(self, db, student_id: str, entry: Dict[str, Any], *,
                            correct: Optional[bool] = None, mastered: Optional[bool] = None,
                            word: Optional[str] = None) -> EntryProgress:
        now = datetime.utcnow()
        res = await db.execute(
            select(VocabBookRecord).where(
                VocabBookRecord.student_id == student_id,
                VocabBookRecord.book_id == entry["source_id"],
                VocabBookRecord.word_index == entry["word_index"],
            )
        )
        record = res.scalar_one_or_none()
        if not record:
            record = VocabBookRecord(
                id=uuid.uuid4().hex[:36],
                student_id=student_id,
                book_id=entry["source_id"],
                word_index=entry["word_index"],
                word=word or entry["word"],
                mastery_level="unknown",
                learn_count=0,
                streak=0,
                created_at=now,
                updated_at=now,
            )
            db.add(record)
        apply_result(record, correct=correct, mastered=mastered, now=now)
        record.updated_at = now
        await db.commit()
        return to_progress(record)
