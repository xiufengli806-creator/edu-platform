"""W4: subject → practice entry routing + methods checkpoint_type filter."""
from app.services.learning_methods import search_learning_methods
from app.services.practice_entry import normalize_subject, resolve_practice_entry


def test_normalize_subject_aliases():
    assert normalize_subject("数学") == "MA"
    assert normalize_subject("en") == "EN"
    assert normalize_subject("ZH") == "ZH"
    assert normalize_subject(None) is None


def test_ma_routes_to_math_practice():
    entry = resolve_practice_entry("MA", "kp-math-1")
    assert entry["kind"] == "math_practice"
    assert entry["route_name"] == "MathPracticeHome"
    assert entry["path"] == "/student/math/practice-home"
    assert entry["query"]["kp"] == "kp-math-1"
    assert entry["query"]["from"] == "loop"


def test_en_routes_to_english_practice():
    entry = resolve_practice_entry("EN", "kp-en-1", purpose="retest")
    assert entry["kind"] == "english_practice"
    assert entry["route_name"] == "PracticeSelect"
    assert entry["path"] == "/student/english/practice-select"
    assert entry["query"]["kp"] == "kp-en-1"
    assert entry["query"]["from"] == "loop_retest"


def test_zh_with_kp_routes_to_explanation():
    entry = resolve_practice_entry("ZH", "kp-zh-1")
    assert entry["kind"] == "explanation_practice"
    assert entry["route_name"] == "ExplanationByKp"
    assert entry["path"] == "/explanations/kp/kp-zh-1"


def test_other_without_kp_routes_to_practice_set():
    entry = resolve_practice_entry("PH", None)
    assert entry["kind"] == "practice_set"
    assert entry["route_name"] == "StudentRecommendations"
    assert entry["query"]["subject"] == "PH"


def test_methods_filter_by_checkpoint_type_not_math_only():
    concept = search_learning_methods(checkpoint_type="concept")
    fluency = search_learning_methods(checkpoint_type="fluency")
    transfer = search_learning_methods(checkpoint_type="transfer")
    assert concept["items"]
    assert fluency["items"]
    assert transfer["items"]
    # English / 通用 / 政史地 methods present — not math-only copy
    subjects = {m["subject"] for m in concept["items"]}
    assert subjects - {"数学"}
    for m in fluency["items"]:
        types = (m.get("applicability") or {}).get("checkpoint_types") or []
        assert not types or "fluency" in types
