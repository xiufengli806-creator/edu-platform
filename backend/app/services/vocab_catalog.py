"""
词书目录的元数据与播种

目录表 `vocab_series_catalog` 上线后成为词书列表的唯一数据源，
但存量两本书（powerup / scene）的元数据原本写在 API 的 SERIES 常量里，
这里保留一份等价的 legacy 元数据，用于：

1. 启动/迁移时把这两本播进目录表（幂等，只补不覆盖）；
2. 目录表尚未播种完成时，接口读取 legacy 词书的兜底元数据（levels）。
"""
from typing import Dict

from sqlalchemy import select

from app.models.vocab_catalog import VocabSeriesCatalog

# 存量两本词书的目录元数据（source_type 决定走哪个 legacy 适配器）
LEGACY_SERIES: Dict[str, Dict] = {
    "powerup": {
        "name": "PowerUP",
        "icon": "📘",
        "description": "剑桥 PowerUP 教材同步词汇，从 PU0 到 PU4 逐级推进",
        "cover_theme": "green",
        "source_type": "powerup_legacy",
        "sort_order": 1,
        "levels": ["PU0", "PU1", "PU2", "PU3", "PU4"],  # legacy 适配器展开册用
    },
    "scene": {
        "name": "场景词书",
        "icon": "🌍",
        "description": "按生活场景拓展的词汇，一册一个场景",
        "cover_theme": "blue",
        "source_type": "scene_legacy",
        "sort_order": 2,
    },
}


async def ensure_legacy_rows(session) -> int:
    """把存量两本书补进目录表（已存在的 key 不动），返回插入行数"""
    res = await session.execute(select(VocabSeriesCatalog.key))
    existing = set(res.scalars().all())
    inserted = 0
    for key, meta in LEGACY_SERIES.items():
        if key in existing:
            continue
        session.add(VocabSeriesCatalog(
            key=key,
            name=meta["name"],
            description=meta["description"],
            icon=meta["icon"],
            cover_theme=meta["cover_theme"],
            source_type=meta["source_type"],
            sort_order=meta["sort_order"],
            status="published",
            content_version="legacy",
            source_name="存量数据（教材同步 / 主题词库）",
            source_version="legacy",
        ))
        inserted += 1
    if inserted:
        await session.commit()
    return inserted


async def seed_catalog(session) -> int:
    """目录表为空时插入存量两本书，返回插入行数（非空则直接跳过）"""
    res = await session.execute(select(VocabSeriesCatalog.id).limit(1))
    if res.scalar_one_or_none() is not None:
        return 0
    return await ensure_legacy_rows(session)
