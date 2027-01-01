"""词条文本归一：写入与查询必须共用同一口径

背景（2026-10-23 词汇收口）：入库写入走 normalize_word()（小写、去空白与连字符），
而词详情查询曾各写一份 word.lower().strip()（保留空格）。两侧口径不一致后，
pencil case / get up / yo-yo 这类含空格或连字符的条目按词查详情必然落空——
库里存的是 pencilcase / getup / yoyo，拿 "get up" 去比永远命中不了。

另一处风险：checkout（word）与 check out（phrase）归一后同为 checkout，
跨分册时唯一键（chapter_id + source_ref）不冲突、两条都能入库，
但按词查询会同时命中两条。故这里再给一个「面形式」比较键，
查询侧优先返回词形真正一致的那条，避免 word 与 phrase 串条。
"""
import re
from typing import Iterable, Optional

_FULL_WIDTH_SPACE = str.maketrans("", "", "\u3000")


def normalize_word(text: str) -> str:
    """比对键：小写、去掉空白与连字符/下划线，保留斜杠多写法（check out → checkout）"""
    t = (text or "").strip().lower().translate(_FULL_WIDTH_SPACE)
    return re.sub(r"[\s\-_]+", "", t)


def surface_key(text: str) -> str:
    """面形式键：小写、连续空白压成一个空格（不删除），用于区分 word 与 phrase 的写法"""
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def pick_entry(rows: Iterable, word: str, *, word_attr: str = "word") -> Optional[object]:
    """在同 normalized_word 的若干条里挑一条：优先面形式与查询词完全一致的，其次退回原顺序首条。

    rows 需已按期望的兜底顺序排好（如 sort_order）。
    """
    candidates = list(rows)
    if not candidates:
        return None
    want = surface_key(word)
    for row in candidates:
        if surface_key(getattr(row, word_attr, "") or "") == want:
            return row
    return candidates[0]
