"""词汇模块显示口径归一的纯函数用例（2026-10-23 词汇收口）

守住三件事：
  1. 内容契约形态（{core, members}、[{word, difference}]、{parts[]}）必须转成前端读的字段，
     否则新五书入库后词族/易混/词缀三个模块整块空白；
  2. 已是前端口径的 PU 存量数据必须原样透传，转一遍不能把 rhyme_sentence 之类洗掉；
  3. null、未知形态、非 dict 输入都不能抛异常（词卡与学习页共用这份出口）。
"""
import pytest

from app.core.vocab_modules import to_display_modules


def test_contract_word_family_becomes_display_shape():
    out = to_display_modules({
        "word_family": {"core": "follow", "members": ["follow", "follower"], "note": "the following day 次日"},
    })["word_family"]
    assert out["pattern"] == "follow"
    assert out["family_words"] == [{"word": "follow", "meaning": ""}, {"word": "follower", "meaning": ""}]
    assert out["rhyme_sentence"] == "the following day 次日"


def test_pu_word_family_passes_through_unchanged():
    pu = {"pattern": "-ool", "family_words": [{"word": "cool", "meaning": "凉爽的"}], "rhyme_sentence": "A cool fool"}
    assert to_display_modules({"word_family": pu})["word_family"] == pu


def test_confusion_from_contract_and_from_pu():
    got = to_display_modules({"confusion_pairs": [{"word": "hollow", "difference": "同韵，只差首辅音"}]})
    assert got["confusion_pairs"] == [{"confuse_with": "hollow", "compare": "同韵，只差首辅音", "trick": None}]
    # PU 存量写的是 explain，同样要落到 compare
    got = to_display_modules({"confusion_pairs": [{"word": "bird", "explain": "都以 b 开头"}]})
    assert got["confusion_pairs"][0]["compare"] == "都以 b 开头"
    # 已是前端口径的不再加工
    shown = [{"confuse_with": "a", "compare": "b", "trick": "c"}]
    assert to_display_modules({"confusion_pairs": shown})["confusion_pairs"] == shown


def test_word_parts_affix_and_compound():
    """带 - 标记的才分前后缀槽；全裸写法（合成词）一律归词根，避免三个槽空两个"""
    got = to_display_modules({"word_parts": {"parts": ["teach", "-er"], "explain": "动词 + 施事后缀"}})["word_parts"]
    assert (got["prefix"], got["root"], got["suffix"]) == (None, "teach", "-er")
    assert got["explain"] == "动词 + 施事后缀"

    got = to_display_modules({"word_parts": {"parts": ["pencil", "case"], "explain": "合成词"}})["word_parts"]
    assert got["root"] == "pencil + case"
    assert got["prefix"] is None and got["suffix"] is None

    got = to_display_modules({"word_parts": {"parts": ["un-", "happy"], "explain": "反义前缀"}})["word_parts"]
    assert (got["prefix"], got["root"]) == ("un-", "happy")

    # 首尾都带 - 的是词根（adequate = ad- + equ + -ate），当成前缀会显示成 ad--equ-
    got = to_display_modules({"word_parts": {"parts": ["ad-", "-equ-", "-ate"],
                                              "explain": "前缀 + 词根 + 后缀"}})["word_parts"]
    assert (got["prefix"], got["root"], got["suffix"]) == ("ad-", "equ", "-ate")


def test_word_parts_display_shape_passthrough():
    pu = {"prefix": "un", "root": "happy", "suffix": None, "explain": "前缀 un-"}
    assert to_display_modules({"word_parts": pu})["word_parts"] == pu


@pytest.mark.parametrize("payload", [
    {"word_family": None, "confusion_pairs": None, "word_parts": None},
    {"word_family": [], "confusion_pairs": {}, "word_parts": "oops"},
    {"memory_tip": "只有助记"},
    {},
])
def test_nulls_and_unknown_shapes_do_not_raise(payload):
    out = to_display_modules(dict(payload))
    for key in ("word_family", "confusion_pairs", "word_parts"):
        if key in payload:
            assert out[key] == payload[key]


def test_non_dict_detail_is_returned_as_is():
    assert to_display_modules(None) is None
    assert to_display_modules([1, 2]) == [1, 2]
