"""PowerUP 存量适配器：册 = PU0~PU4，词条在 knowledge_points.content_items

记录写在 word_card_records（student_id + knowledge_point_id + item_index），
不改数据、不重排，保证已有学习进度继续可用。
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import select

from app.models.knowledge_point import KnowledgePoint
from app.models.wordcard import WordCardRecord
from app.services.vocab_catalog import LEGACY_SERIES
from app.services.vocab_sources.base import (
    EntryProgress, VocabSourceAdapter, apply_result, to_progress,
)
from app.services.vocab_sources.utils import infer_type, parse_items, phrase_brief

DEFAULT_LEVELS = ["PU0", "PU1", "PU2", "PU3", "PU4"]


class PowerupLegacyAdapter(VocabSourceAdapter):
    source_type = "powerup_legacy"

    async def list_chapters(self, db, series: Dict[str, Any]) -> List[Dict[str, Any]]:
        levels = series.get("levels") or LEGACY_SERIES["powerup"]["levels"] or DEFAULT_LEVELS
        result = await db.execute(
            select(KnowledgePoint)
            .where(
                KnowledgePoint.subject == "EN",
                KnowledgePoint.dimension == "vocabulary",
                KnowledgePoint.level.in_(levels),
                KnowledgePoint.content_items.isnot(None),
            )
            .order_by(KnowledgePoint.level, KnowledgePoint.unit, KnowledgePoint.name)
        )
        kps = result.scalars().all()
        by_level: Dict[str, List[KnowledgePoint]] = {}
        for kp in kps:
            by_level.setdefault(kp.level, []).append(kp)

        chapters: List[Dict[str, Any]] = []
        for level in levels:
            group = by_level.get(level)
            if not group:
                continue
            entries: List[Dict[str, Any]] = []
            for kp in group:
                for idx, item in enumerate(parse_items(kp.content_items)):
                    text = item.get("text") or item.get("word", "")
                    entries.append({
                        "word": text,
                        "type": infer_type(text, item.get("type")),
                        "phonetic": item.get("phonetic"),
                        "meaning": item.get("meaning", ""),
                        "example": item.get("example"),
                        "phrase": phrase_brief(item),
                        "unit": kp.unit or "",
                        "source_type": "pu",
                        "source_id": level,
                        "chapter_id": level,
                        "knowledge_point_id": kp.id,
                        "item_index": idx,
                        "word_index": None,
                    })
            chapters.append({
                "id": level,
                "name": level,
                "emoji": "📗",
                "category": "textbook",
                "difficulty": None,
                "source_type": "pu",
                "source_id": level,
                "unit_count": len({kp.unit or "" for kp in group}),
                "entries": entries,
            })
        return chapters

    def progress_key(self, entry: Dict[str, Any]) -> Any:
        return (entry.get("knowledge_point_id"), entry.get("item_index"))

    async def progress_map(self, db, student_id: str, chapters: List[Dict[str, Any]]) -> Dict[Any, EntryProgress]:
        kp_ids = list({e["knowledge_point_id"] for ch in chapters for e in ch["entries"] if e["knowledge_point_id"]})
        if not kp_ids:
            return {}
        res = await db.execute(
            select(WordCardRecord).where(
                WordCardRecord.student_id == student_id,
                WordCardRecord.knowledge_point_id.in_(kp_ids),
            )
        )
        return {
            (r.knowledge_point_id, r.item_index): to_progress(r)
            for r in res.scalars().all()
        }

    def locate_entry(self, chapter, *, entry_id=None, knowledge_point_id=None, item_index=None, word_index=None):
        if not knowledge_point_id or item_index is None:
            return None
        for e in chapter["entries"]:
            if e["knowledge_point_id"] == knowledge_point_id and e["item_index"] == item_index:
                return e
        return None

    async def upsert_record(self, db, student_id: str, entry: Dict[str, Any], *,
                            correct: Optional[bool] = None, mastered: Optional[bool] = None,
                            word: Optional[str] = None) -> EntryProgress:
        now = datetime.utcnow()
        res = await db.execute(
            select(WordCardRecord).where(
                WordCardRecord.student_id == student_id,
                WordCardRecord.knowledge_point_id == entry["knowledge_point_id"],
                WordCardRecord.item_index == entry["item_index"],
            )
        )
        record = res.scalar_one_or_none()
        if not record:
            record = WordCardRecord(
                id=uuid.uuid4().hex[:36],
                student_id=student_id,
                knowledge_point_id=entry["knowledge_point_id"],
                item_index=entry["item_index"],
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
