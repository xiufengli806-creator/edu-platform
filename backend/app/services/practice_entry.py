"""Subject-aware practice entry for learning-loop 对准练 / 短复测.

Routes by checkpoint subject (not math-only):
  MA → math practice home (optional kp preselect)
  EN → english practice select (optional kp preselect)
  ZH / others with kp → explanation-linked practice
  ZH / others without kp → recommendations practice-set
"""
from __future__ import annotations

from typing import Any, Dict, Optional

_SUBJECT_ALIASES = {
    "ma": "MA",
    "math": "MA",
    "mathematics": "MA",
    "数学": "MA",
    "en": "EN",
    "eng": "EN",
    "english": "EN",
    "英语": "EN",
    "zh": "ZH",
    "chinese": "ZH",
    "语文": "ZH",
    "ph": "PH",
    "physics": "PH",
    "物理": "PH",
    "ch": "CH",
    "chemistry": "CH",
    "化学": "CH",
    "hi": "HI",
    "history": "HI",
    "历史": "HI",
    "bi": "BI",
    "biology": "BI",
    "生物": "BI",
    "ge": "GE",
    "geography": "GE",
    "地理": "GE",
    "po": "PO",
    "politics": "PO",
    "政治": "PO",
    "道德与法治": "PO",
    "道法": "PO",
}


def normalize_subject(subject: Optional[str]) -> Optional[str]:
    if not subject:
        return None
    raw = str(subject).strip()
    if not raw:
        return None
    upper = raw.upper()
    if upper in {"MA", "EN", "ZH", "PH", "CH", "HI", "BI", "GE", "PO"}:
        return upper
    return _SUBJECT_ALIASES.get(raw.casefold()) or _SUBJECT_ALIASES.get(raw) or upper


def resolve_practice_entry(
    subject: Optional[str] = None,
    knowledge_point_id: Optional[str] = None,
    *,
    purpose: str = "practice",
) -> Dict[str, Any]:
    """
    Build a frontend-navigable practice entry for a checkpoint.

    purpose: "practice" (对准练) or "retest" (短复测) — same destinations for W4;
    query.from distinguishes intent.
    """
    code = normalize_subject(subject)
    from_tag = "loop_retest" if purpose == "retest" else "loop"
    kp = (knowledge_point_id or "").strip() or None

    if code == "MA":
        query: Dict[str, str] = {"from": from_tag}
        if kp:
            query["kp"] = kp
        return {
            "kind": "math_practice",
            "subject": "MA",
            "label": "数学随手练",
            "route_name": "MathPracticeHome",
            "path": "/student/math/practice-home",
            "query": query,
        }

    if code == "EN":
        query = {"from": from_tag}
        if kp:
            query["kp"] = kp
        return {
            "kind": "english_practice",
            "subject": "EN",
            "label": "英语每日精练",
            "route_name": "PracticeSelect",
            "path": "/student/english/practice-select",
            "query": query,
        }

    # ZH and other subjects: prefer explanation-linked practice when KP known
    if kp:
        return {
            "kind": "explanation_practice",
            "subject": code,
            "label": "讲解页相关练",
            "route_name": "ExplanationByKp",
            "path": f"/explanations/kp/{kp}",
            "query": {"from": from_tag},
        }

    query = {"from": from_tag}
    if code:
        query["subject"] = code
    return {
        "kind": "practice_set",
        "subject": code,
        "label": "练习推荐 / practice-set",
        "route_name": "StudentRecommendations",
        "path": "/student/recommendations",
        "query": query,
    }
