"""词书数据源适配器注册表

聚合层（api/routers/vocab_series.py）只按 source_type 取适配器，
新增一本词书 = 目录表加一行 + 内容走 normalized，不需要再改这里（除非引入新的数据源）。
"""
from typing import Dict

from app.services.vocab_sources.base import (
    EMPTY_PROGRESS, EntryProgress, VocabSourceAdapter, apply_result,
    entry_with_progress, progress_of, to_progress,
)
from app.services.vocab_sources.normalized import NormalizedAdapter
from app.services.vocab_sources.powerup_legacy import PowerupLegacyAdapter
from app.services.vocab_sources.scene_legacy import SceneLegacyAdapter

__all__ = [
    "EntryProgress", "EMPTY_PROGRESS", "VocabSourceAdapter",
    "apply_result", "entry_with_progress", "progress_of", "to_progress",
    "NormalizedAdapter", "PowerupLegacyAdapter", "SceneLegacyAdapter",
    "get_adapter", "ADAPTERS",
]

ADAPTERS: Dict[str, VocabSourceAdapter] = {
    PowerupLegacyAdapter.source_type: PowerupLegacyAdapter(),
    SceneLegacyAdapter.source_type: SceneLegacyAdapter(),
    NormalizedAdapter.source_type: NormalizedAdapter(),
}


def get_adapter(source_type: str) -> VocabSourceAdapter:
    adapter = ADAPTERS.get(source_type)
    if adapter is None:
        raise ValueError(f"未注册词书数据源: {source_type}")
    return adapter
