"""
词书数据源适配器 —— 把"本 → 册 → 词条"的读取与掌握记录读写收敛到统一接口

三套实现：
- powerup_legacy：读 knowledge_points(EN/vocabulary).content_items，记录写 word_card_records
- scene_legacy  ：读 vocab_books.content_items，记录写 vocab_book_records
- normalized    ：读 vocab_series_chapters + vocab_entries，记录写 vocab_entry_records

契约（不可破坏，聚合层与前端都依赖）：
- chapter 字典：id / name / emoji / category / difficulty / source_type / source_id /
                unit_count / entries（global_offset、word_count 由聚合层统一编号）
- entry 字典：word / type / phonetic / meaning / example / phrase / unit /
              source_type / source_id / chapter_id / knowledge_point_id / item_index /
              word_index / global_index（normalized 额外带 entry_id）
- legacy 的 source_type 继续是 "pu" / "book"，normalized 为 "normalized"
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

# 间隔排期（与 vocab.py / vocab_book.py / vocab_series.py 保持一致）
CORRECT_REVIEW_INTERVAL = 3
WRONG_REVIEW_INTERVAL = 1
MASTER_STREAK = 2


@dataclass
class EntryProgress:
    """一个词条上的掌握状态（各适配器的记录表统一映射到这个结构）"""
    mastery_level: Optional[str] = None
    learn_count: int = 0
    streak: int = 0
    next_review_at: Optional[datetime] = None

    def to_entry_patch(self) -> Dict[str, Any]:
        """贴到词条上输出前端统一词表结构：instant=掌握，有学习次数=学习中，其余=未学"""
        if self.mastery_level == "instant":
            status = "mastered"
        elif self.learn_count:
            status = "learning"
        else:
            status = "new"
        return {
            "status": status,
            "streak": self.streak or 0,
            "next_review": self.next_review_at.isoformat() if self.next_review_at else None,
        }


EMPTY_PROGRESS = EntryProgress()


class VocabSourceAdapter(ABC):
    """一本词书的数据源

    series 参数是 vocab_series_catalog 的元数据字典（key/name/source_type/…），
    legacy 适配器另外读 series["levels"] 等兜底元数据。
    """

    source_type: str = ""

    @abstractmethod
    async def list_chapters(self, db, series: Dict[str, Any]) -> List[Dict[str, Any]]:
        """按册顺序返回整本书，每册带 entries（未编号，编号由聚合层做）"""

    @abstractmethod
    async def progress_map(self, db, student_id: str, chapters: List[Dict[str, Any]]) -> Dict[Any, EntryProgress]:
        """批量取掌握记录，键由 _progress_key(entry) 决定"""

    @abstractmethod
    def progress_key(self, entry: Dict[str, Any]) -> Any:
        """词条 → 进度字典的键"""

    @abstractmethod
    async def upsert_record(self, db, student_id: str, entry: Dict[str, Any], *,
                            correct: Optional[bool] = None, mastered: Optional[bool] = None,
                            word: Optional[str] = None) -> EntryProgress:
        """写入学习结果并回写后的进度（correct=答题，mastered=词表页手动标记）"""

    @abstractmethod
    def locate_entry(self, chapter: Dict[str, Any], *, entry_id: Optional[str] = None,
                     knowledge_point_id: Optional[str] = None, item_index: Optional[int] = None,
                     word_index: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """在校验过的册范围内定位词条，定位不到返回 None（聚合层转 404）"""

    async def list_entries(self, db, series: Dict[str, Any], chapter_id: str) -> List[Dict[str, Any]]:
        """默认实现：从整本书里取一册（数据量大时可覆盖为按册查询）"""
        for ch in await self.list_chapters(db, series):
            if ch["id"] == chapter_id:
                return ch["entries"]
        return []

    async def chapter_list(self, db, series: Dict[str, Any]) -> List[Dict[str, Any]]:
        """册清单（不含 entries，带 word_count）：算全局偏移、册卡片只需要它

        默认实现由 list_chapters 折出来；千词级数据源应覆盖为聚合查询，
        否则每打开一次词书都要把整本词条正文读进内存。
        """
        return [chapter_head(ch) for ch in await self.list_chapters(db, series)]

    async def chapter_stats(self, db, series: Dict[str, Any], student_id: str) -> Dict[str, Dict[str, int]]:
        """按册汇总三态：{chapter_id: {mastered, learning, new}}

        默认实现展开全量词条；大数据源应覆盖为 SQL 聚合。
        """
        chapters = await self.list_chapters(db, series)
        pmap = await self.progress_map(db, student_id, chapters)
        out: Dict[str, Dict[str, int]] = {}
        for ch in chapters:
            mastered = learning = 0
            for entry in ch["entries"]:
                status = entry_with_progress(
                    entry, progress_of(pmap, self.progress_key(entry)))["status"]
                if status == "mastered":
                    mastered += 1
                elif status == "learning":
                    learning += 1
            total = len(ch["entries"])
            out[ch["id"]] = {
                "mastered": mastered,
                "learning": learning,
                "new": max(0, total - mastered - learning),
            }
        return out

    async def shelf_stats(self, db, series: Dict[str, Any], student_id: str) -> Dict[str, Any]:
        """书架卡摘要：词量/三态/册数，默认全量展开（大数据源应覆盖为聚合查询）"""
        chapters = await self.list_chapters(db, series)
        pmap = await self.progress_map(db, student_id, chapters)
        mastered = learning = 0
        total = 0
        for ch in chapters:
            for entry in ch["entries"]:
                total += 1
                status = entry_with_progress(entry, progress_of(pmap, self.progress_key(entry)))["status"]
                if status == "mastered":
                    mastered += 1
                elif status == "learning":
                    learning += 1
        return {
            "chapter_count": len(chapters),
            "word_count": total,
            "mastered": mastered,
            "learning": learning,
            "new": max(0, total - mastered - learning),
            "chapters_meta": [
                {"id": ch["id"], "name": ch["name"], "code": ch.get("code") or ch.get("source_id")}
                for ch in chapters
            ],
        }


def chapter_head(chapter: Dict[str, Any]) -> Dict[str, Any]:
    """去掉 entries、补上 word_count 的册字典（global_offset 仍由聚合层统一编号）"""
    head = {k: v for k, v in chapter.items() if k != "entries"}
    head["word_count"] = len(chapter.get("entries") or [])
    return head


def entry_with_progress(entry: Dict[str, Any], progress: EntryProgress) -> Dict[str, Any]:
    return {**entry, **progress.to_entry_patch()}


def progress_of(progress_map: Dict[Any, EntryProgress], key: Any) -> EntryProgress:
    """取进度，无记录给一个空记录（前端统一当成"未学"）"""
    return progress_map.get(key) or EMPTY_PROGRESS


def apply_result(record, *, correct: Optional[bool], mastered: Optional[bool], now: datetime) -> None:
    """把答题/手动标记的结果写进记录行

    三套记录表（word_card_records / vocab_book_records / vocab_entry_records）
    字段同名，规则共用：答题会累加学习次数，手动标记不会。
    """
    if correct is not None:
        record.learn_count = (record.learn_count or 0) + 1
        record.last_learned_at = now
        if correct:
            record.streak = (record.streak or 0) + 1
            record.mastery_level = "instant" if record.streak >= MASTER_STREAK else (
                "hint1" if record.streak == 1 else "hint2plus"
            )
            record.next_review_at = now + timedelta(days=CORRECT_REVIEW_INTERVAL)
        else:
            record.streak = 0
            record.mastery_level = "unknown"
            record.next_review_at = now + timedelta(days=WRONG_REVIEW_INTERVAL)
    elif mastered is not None:
        if mastered:
            record.mastery_level = "instant"
            record.streak = max(record.streak or 0, MASTER_STREAK)
            record.next_review_at = now + timedelta(days=CORRECT_REVIEW_INTERVAL)
        else:
            record.mastery_level = "hint1" if (record.learn_count or 0) > 0 else "unknown"
            record.streak = 0
            record.next_review_at = None


def to_progress(record) -> EntryProgress:
    return EntryProgress(
        mastery_level=record.mastery_level,
        learn_count=record.learn_count or 0,
        streak=record.streak or 0,
        next_review_at=record.next_review_at,
    )
