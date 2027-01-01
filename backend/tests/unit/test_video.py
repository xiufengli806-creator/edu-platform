"""
视频跟读核心纯逻辑单元测试：
- _derive_status：句级进度 -> new/learning/done 推导
- _parse_range：HTTP Range 头解析（按句 seek 的底层能力）

不触库、不依赖 async，规避当前测试环境未装 pytest-asyncio 的限制。
"""
from app.api.routers.video import _derive_status, _parse_range, DONE_SCORE_THRESHOLD


class TestDeriveStatus:
    def test_no_states_is_new(self):
        assert _derive_status(5, None) == "new"
        assert _derive_status(5, {}) == "new"

    def test_zero_sentence_count_is_new(self):
        assert _derive_status(0, {"0": {"listened": True, "best_score": 100}}) == "new"

    def test_partial_listen_is_learning(self):
        states = {"0": {"listened": True, "best_score": 90}}
        assert _derive_status(3, states) == "learning"

    def test_all_listened_but_score_below_threshold_is_learning(self):
        states = {str(i): {"listened": True, "best_score": DONE_SCORE_THRESHOLD - 1} for i in range(3)}
        assert _derive_status(3, states) == "learning"

    def test_all_listened_and_scored_is_done(self):
        states = {str(i): {"listened": True, "best_score": DONE_SCORE_THRESHOLD} for i in range(3)}
        assert _derive_status(3, states) == "done"

    def test_listened_all_but_one_missing_score_is_learning(self):
        states = {str(i): {"listened": True, "best_score": 80} for i in range(3)}
        states["1"] = {"listened": True}  # 听过但没跟读分
        assert _derive_status(3, states) == "learning"

    def test_score_ok_but_not_listened_is_learning(self):
        states = {str(i): {"best_score": 100} for i in range(2)}
        assert _derive_status(2, states) == "learning"


class TestParseRange:
    def test_no_header_returns_none(self):
        assert _parse_range("", 1000) is None
        assert _parse_range(None, 1000) is None

    def test_closed_range(self):
        assert _parse_range("bytes=0-499", 1000) == (0, 499)

    def test_open_ended_start(self):
        assert _parse_range("bytes=500-", 1000) == (500, 999)

    def test_end_clamped_to_file_size(self):
        assert _parse_range("bytes=0-99999", 1000) == (0, 999)

    def test_suffix_range(self):
        # bytes=-N 表示最后 N 字节
        assert _parse_range("bytes=-100", 1000) == (900, 999)

    def test_start_greater_than_end_returns_none(self):
        assert _parse_range("bytes=600-500", 1000) is None

    def test_garbage_returns_none(self):
        assert _parse_range("items=0-10", 1000) is None
