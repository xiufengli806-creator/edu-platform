"""normalized 适配器：读 vocab_series_chapters + vocab_entries，记录写 vocab_entry_records

新词书（小学/初中/高中/KET/PET…）都走这一套。词条有稳定 entry_id，
学习记录不再依赖数组下标，内容增删不会影响已有进度。

对外仍输出与 legacy 同构的 chapter / entry 字典：
- entry.source_type = "normalized"，额外带 entry_id
- source_id = 分册 code（稳定、可读，供 word-detail 兜底定位）
- word_index = 册内序号（sort_order - 1），仅为兼容旧定位键而给
"""
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import and_, case, func, select

from app.models.vocab_catalog import VocabEntry, VocabEntryRecord, VocabSeriesChapter
from app.services.vocab_sources.base import (
    EntryProgress, VocabSourceAdapter, apply_result, to_progress,
)

# 与 legacy 保持一致的展示口径：例句取首句，拼成「英文 中文。」
EXAMPLE_JOIN = " "

# 单条 SQL 里 IN 列表的上限：SQLite 默认 SQLITE_MAX_VARIABLE_NUMBER=999，
# 一本书（或一个词书全册）词条数超千时，一次性 IN 会直接报 too many SQL variables。
IN_BATCH = 500


def entry_example(entry: VocabEntry) -> Optional[str]:
    """首句例句，拼成与 PU 一致的「英文 中文。」字符串"""
    sentences = entry.sentences or []
    if isinstance(sentences, list) and sentences:
        s = sentences[0] or {}
        en = (s.get("en") or "").strip()
        zh = (s.get("zh") or "").strip()
        if en:
            return f"{en}{EXAMPLE_JOIN}{zh}" if zh else en
    pos_info = entry.pos_info or []
    if isinstance(pos_info, list) and pos_info:
        ex = (pos_info[0] or {}).get("example")
        if ex:
            return ex
    return None


def _phrase_brief(entry: VocabEntry) -> Optional[str]:
    """兼容旧字段：首条短语「英文｜中文」。词表左右分栏请用 phrases / senses。"""
    phrases = entry.phrases or []
    if isinstance(phrases, list) and phrases:
        p = phrases[0] or {}
        phrase = (p.get("phrase") or "").strip()
        meaning = (p.get("meaning") or "").strip()
        if phrase:
            return f"{phrase}｜{meaning}" if meaning else phrase
    return None


def _senses(entry: VocabEntry) -> List[Dict[str, str]]:
    """词性义项（仅中文释义，不含例句），供词表右栏丰富展示。"""
    out: List[Dict[str, str]] = []
    seen = set()
    for item in entry.pos_info or []:
        if not isinstance(item, dict):
            continue
        pos = (item.get("pos") or "").strip()
        meaning = (item.get("meaning") or "").strip()
        if not meaning:
            continue
        key = (pos, meaning)
        if key in seen:
            continue
        seen.add(key)
        out.append({"pos": pos, "meaning": meaning})
    return out


def _phrases_view(entry: VocabEntry, limit: int = 3) -> List[Dict[str, str]]:
    """短语拆成 en/zh，左栏只取 en、右栏只取 zh。"""
    out: List[Dict[str, str]] = []
    for item in (entry.phrases or [])[:limit]:
        if not isinstance(item, dict):
            continue
        en = (item.get("phrase") or "").strip()
        zh = (item.get("meaning") or "").strip()
        if en or zh:
            out.append({"en": en, "zh": zh})
    return out


def to_entry_dict(entry: VocabEntry, chapter: VocabSeriesChapter) -> Dict[str, Any]:
    return {
        "entry_id": entry.id,
        "word": entry.word,
        "type": entry.type or "word",
        "phonetic": entry.phonetic,
        "meaning": entry.meaning or "",
        "example": entry_example(entry),
        "phrase": _phrase_brief(entry),
        "senses": _senses(entry),
        "phrases": _phrases_view(entry),
        "unit": chapter.code,
        "source_type": "normalized",
        "source_id": chapter.code,
        "chapter_id": chapter.id,
        "knowledge_point_id": None,
        "item_index": None,
        "word_index": max(0, (entry.sort_order or 1) - 1),
    }


def to_chapter_dict(chapter: VocabSeriesChapter) -> Dict[str, Any]:
    return {
        "id": chapter.id,
        "code": chapter.code,
        "name": chapter.name,
        "emoji": "📗",
        "category": None,
        "difficulty": chapter.difficulty,
        "description": chapter.description,
        "source_type": "normalized",
        "source_id": chapter.code,
        "unit_count": 0,
        "entries": [],
    }


class NormalizedAdapter(VocabSourceAdapter):
    source_type = "normalized"

    async def _chapter_rows(self, db, series: Dict[str, Any]) -> List[VocabSeriesChapter]:
        res = await db.execute(
            select(VocabSeriesChapter)
            .where(
                VocabSeriesChapter.series_id == series["id"],
                VocabSeriesChapter.status != "archived",
            )
            .order_by(VocabSeriesChapter.sort_order, VocabSeriesChapter.code)
        )
        return list(res.scalars().all())

    async def _word_counts(self, db, chapter_ids: List[str]) -> Dict[str, int]:
        """每册词条数：只 COUNT，不读词条正文；分批 IN 防 SQLite 变量上限"""
        counts: Dict[str, int] = {}
        for i in range(0, len(chapter_ids), IN_BATCH):
            res = await db.execute(
                select(VocabEntry.chapter_id, func.count())
                .where(
                    VocabEntry.chapter_id.in_(chapter_ids[i:i + IN_BATCH]),
                    VocabEntry.status != "archived",
                )
                .group_by(VocabEntry.chapter_id)
            )
            counts.update({chapter_id: int(n or 0) for chapter_id, n in res.all()})
        return counts

    async def list_chapters(self, db, series: Dict[str, Any]) -> List[Dict[str, Any]]:
        chapters = await self._chapter_rows(db, series)
        if not chapters:
            return []
        entry_res = await db.execute(
            select(VocabEntry)
            .where(
                VocabEntry.chapter_id.in_([c.id for c in chapters]),
                VocabEntry.status != "archived",
            )
            .order_by(VocabEntry.chapter_id, VocabEntry.sort_order, VocabEntry.id)
        )
        by_chapter: Dict[str, List[VocabEntry]] = {}
        for e in entry_res.scalars().all():
            by_chapter.setdefault(e.chapter_id, []).append(e)

        out: List[Dict[str, Any]] = []
        for chapter in chapters:
            payload = to_chapter_dict(chapter)
            payload["entries"] = [to_entry_dict(e, chapter) for e in by_chapter.get(chapter.id, [])]
            out.append(payload)
        return out

    async def chapter_list(self, db, series: Dict[str, Any]) -> List[Dict[str, Any]]:
        """册清单只走两条聚合查询：章行 + 每册词数（不碰词条正文）"""
        chapters = await self._chapter_rows(db, series)
        if not chapters:
            return []
        counts = await self._word_counts(db, [c.id for c in chapters])
        out: List[Dict[str, Any]] = []
        for chapter in chapters:
            payload = to_chapter_dict(chapter)
            payload["word_count"] = counts.get(chapter.id, 0)
            out.append(payload)
        return out

    async def chapter_stats(self, db, series: Dict[str, Any], student_id: str) -> Dict[str, Dict[str, int]]:
        """按册汇总三态：词数走 COUNT，掌握/学习中走记录表分组聚合"""
        chapters = await self._chapter_rows(db, series)
        if not chapters:
            return {}
        chapter_ids = [c.id for c in chapters]
        counts = await self._word_counts(db, chapter_ids)

        mastered_map: Dict[str, int] = {}
        learning_map: Dict[str, int] = {}
        # 与 EntryProgress.to_entry_patch 的口径一致：instant=掌握，否则看有无学习次数
        for i in range(0, len(chapter_ids), IN_BATCH):
            res = await db.execute(
                select(
                    VocabEntry.chapter_id,
                    func.sum(case((VocabEntryRecord.mastery_level == "instant", 1), else_=0)),
                    func.sum(case((
                        and_(
                            func.coalesce(VocabEntryRecord.mastery_level, "") != "instant",
                            VocabEntryRecord.learn_count > 0,
                        ), 1), else_=0)),
                )
                .join(VocabEntry, VocabEntry.id == VocabEntryRecord.entry_id)
                .where(
                    VocabEntryRecord.student_id == student_id,
                    VocabEntry.chapter_id.in_(chapter_ids[i:i + IN_BATCH]),
                    VocabEntry.status != "archived",
                )
                .group_by(VocabEntry.chapter_id)
            )
            for chapter_id, mastered, learning in res.all():
                mastered_map[chapter_id] = int(mastered or 0)
                learning_map[chapter_id] = int(learning or 0)

        out: Dict[str, Dict[str, int]] = {}
        for chapter_id in chapter_ids:
            mastered = mastered_map.get(chapter_id, 0)
            learning = learning_map.get(chapter_id, 0)
            out[chapter_id] = {
                "mastered": mastered,
                "learning": learning,
                "new": max(0, counts.get(chapter_id, 0) - mastered - learning),
            }
        return out

    async def list_entries(self, db, series: Dict[str, Any], chapter_id: str) -> List[Dict[str, Any]]:
        chapter = await self._chapter(db, series, chapter_id)
        if not chapter:
            return []
        res = await db.execute(
            select(VocabEntry)
            .where(VocabEntry.chapter_id == chapter.id, VocabEntry.status != "archived")
            .order_by(VocabEntry.sort_order, VocabEntry.id)
        )
        return [to_entry_dict(e, chapter) for e in res.scalars().all()]

    async def shelf_stats(self, db, series: Dict[str, Any], student_id: str) -> Dict[str, Any]:
        """书架不拉整本词条正文：COUNT + 记录表聚合，避免 KET/初中等千词级拖慢刷新"""
        chapters = await self._chapter_rows(db, series)
        if not chapters:
            return {
                "chapter_count": 0, "word_count": 0, "mastered": 0, "learning": 0, "new": 0,
                "chapters_meta": [],
            }
        chapter_ids = [c.id for c in chapters]
        word_count = sum((await self._word_counts(db, chapter_ids)).values())

        mastered = learning = 0
        # 只扫本词书词条上的记录，避免全表；分批 IN 防 SQLite 变量上限
        for i in range(0, len(chapter_ids), IN_BATCH):
            batch = chapter_ids[i:i + IN_BATCH]
            rec_res = await db.execute(
                select(VocabEntryRecord.mastery_level, VocabEntryRecord.learn_count)
                .join(VocabEntry, VocabEntry.id == VocabEntryRecord.entry_id)
                .where(
                    VocabEntryRecord.student_id == student_id,
                    VocabEntry.chapter_id.in_(batch),
                    VocabEntry.status != "archived",
                )
            )
            for mastery_level, learn_count in rec_res.all():
                if mastery_level == "instant":
                    mastered += 1
                elif learn_count:
                    learning += 1

        return {
            "chapter_count": len(chapters),
            "word_count": word_count,
            "mastered": mastered,
            "learning": learning,
            "new": max(0, word_count - mastered - learning),
            "chapters_meta": [
                {"id": c.id, "name": c.name, "code": c.code} for c in chapters
            ],
        }

    def progress_key(self, entry: Dict[str, Any]) -> Any:
        return entry.get("entry_id")

    async def progress_map(self, db, student_id: str, chapters: List[Dict[str, Any]]) -> Dict[Any, EntryProgress]:
        entry_ids = [e["entry_id"] for ch in chapters for e in ch["entries"] if e.get("entry_id")]
        if not entry_ids:
            return {}
        # 分批查：单个词书动辄 2000~3000 词，一次 IN 全量会超出 SQLite 的变量上限
        pmap: Dict[Any, EntryProgress] = {}
        for i in range(0, len(entry_ids), IN_BATCH):
            res = await db.execute(
                select(VocabEntryRecord).where(
                    VocabEntryRecord.student_id == student_id,
                    VocabEntryRecord.entry_id.in_(entry_ids[i:i + IN_BATCH]),
                )
            )
            pmap.update({r.entry_id: to_progress(r) for r in res.scalars().all()})
        return pmap

    def locate_entry(self, chapter, *, entry_id=None, knowledge_point_id=None, item_index=None, word_index=None):
        if entry_id:
            for e in chapter["entries"]:
                if e["entry_id"] == entry_id:
                    return e
            return None
        if word_index is not None:
            for e in chapter["entries"]:
                if e["word_index"] == word_index:
                    return e
        return None

    async def upsert_record(self, db, student_id: str, entry: Dict[str, Any], *,
                            correct: Optional[bool] = None, mastered: Optional[bool] = None,
                            word: Optional[str] = None) -> EntryProgress:
        now = datetime.utcnow()
        res = await db.execute(
            select(VocabEntryRecord).where(
                VocabEntryRecord.student_id == student_id,
                VocabEntryRecord.entry_id == entry["entry_id"],
            )
        )
        record = res.scalar_one_or_none()
        if not record:
            record = VocabEntryRecord(
                id=uuid.uuid4().hex[:36],
                student_id=student_id,
                entry_id=entry["entry_id"],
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

    async def get_entry_row(self, db, entry_id: str) -> Optional[VocabEntry]:
        """词详情用：按 entry_id 取原始行（含富字段）"""
        res = await db.execute(select(VocabEntry).where(VocabEntry.id == entry_id))
        return res.scalar_one_or_none()

    async def get_entry_row_by_word(self, db, series: Dict[str, Any], word: str,
                                    source_id: Optional[str] = None) -> Optional[VocabEntry]:
        """词详情兜底：按 词书 + 分册 code + 单词 定位

        比对键必须用与入库同一口径的 normalize_word（库里 normalized_word 已去空白与连字符），
        否则 pencil case / get up 这类条目永远查不中。
        """
        from app.core.word_text import normalize_word, pick_entry

        stmt = select(VocabEntry).join(VocabSeriesChapter, VocabEntry.chapter_id == VocabSeriesChapter.id)
        stmt = stmt.where(
            VocabSeriesChapter.series_id == series["id"],
            VocabEntry.normalized_word == normalize_word(word),
            VocabEntry.status != "archived",
        )
        if source_id:
            stmt = stmt.where(VocabSeriesChapter.code == source_id)
        res = await db.execute(stmt.order_by(VocabEntry.sort_order))
        return pick_entry(res.scalars().all(), word)

    async def _chapter(self, db, series: Dict[str, Any], chapter_id: str) -> Optional[VocabSeriesChapter]:
        res = await db.execute(
            select(VocabSeriesChapter).where(
                VocabSeriesChapter.series_id == series["id"],
                VocabSeriesChapter.status != "archived",
                (VocabSeriesChapter.id == chapter_id) | (VocabSeriesChapter.code == chapter_id),
            )
        )
        return res.scalars().first()
