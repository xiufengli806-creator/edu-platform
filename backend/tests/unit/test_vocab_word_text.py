"""normalize_word / surface_key / pick_entry 的纯函数用例（词汇入库收口）

只需守住三件事：
  1. 写入与查询用同一个归一函数（历史上查询侧另写了一份 word.lower().strip()）；
  2. 面形式键保留空格，用来区分 checkout 与 check out；
  3. 同归一键的多条里，pick_entry 优先词形真正一致的那条，兜底保持原顺序。
"""
import sys
from pathlib import Path

import pytest

from app.core.word_text import normalize_word, pick_entry, surface_key

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))


class Row:
    def __init__(self, word: str, etype: str = "word", sort_order: int = 0):
        self.word = word
        self.type = etype
        self.sort_order = sort_order


def test_normalize_word_matches_import_writer():
    """与入库写入侧（scripts/vocab_series_common.normalize_word）必须完全同值"""
    from vocab_series_common import normalize_word as writer_norm

    for w in ("check out", "checkout", "pencil case", "yo-yo", "get_up",
              "ICE CREAM", "a/b test", " 书 "):
        assert normalize_word(w) == writer_norm(w), f"读写口径分叉：{w!r}"


@pytest.mark.parametrize(
    "text,expected",
    [
        ("check out", "checkout"),
        ("Pencil Case", "pencilcase"),
        ("yo-yo", "yoyo"),
        ("ice cream", "icecream"),
        ("a/b", "a/b"),          # 斜杠多写法要保留
        ("  get up  ", "getup"),
        ("", ""),
    ],
)
def test_normalize_word(text, expected):
    assert normalize_word(text) == expected


@pytest.mark.parametrize(
    "text,expected",
    [
        ("check out", "check out"),
        ("Check   Out", "check out"),
        ("checkout", "checkout"),
        (" pencil case ", "pencil case"),
    ],
)
def test_surface_key_keeps_one_space(text, expected):
    assert surface_key(text) == expected


def test_pick_entry_prefers_matching_surface_form():
    rows = [Row("checkout", "word", 5), Row("check out", "phrase", 6)]
    assert pick_entry(rows, "check out").type == "phrase"
    assert pick_entry(rows, "checkout").type == "word"
    # 大小写与多余空格不影响面形式比较
    assert pick_entry(rows, "CHECK   OUT").type == "phrase"


def test_pick_entry_falls_back_to_first_row():
    """面形式全不匹配时退回原顺序首条：库里只有 get up / get-up，查询给的是紧凑写法"""
    rows = [Row("get up", "word", 4), Row("get-up", "word", 9)]
    assert all(normalize_word(r.word) == "getup" for r in rows), "两条应属同一归一键"
    assert pick_entry(rows, "getup") is rows[0]


def test_pick_entry_edge_cases():
    assert pick_entry([], "anything") is None
    only = [Row("pencil case", "phrase")]
    assert pick_entry(only, "pencilcase") is only[0]
