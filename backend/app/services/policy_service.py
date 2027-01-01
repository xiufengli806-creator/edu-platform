"""
Policy / exam-region service (学习发展框架 §7)

Loads file-backed Region catalog, ExamRuleProfiles, national principles,
and KnowledgeScopeBinding pilots. Presentation is deferred; this layer is
for product constraints and recommendation filtering.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

DATA = Path(__file__).resolve().parents[2] / "data" / "policy"
PROFILES_DIR = DATA / "profiles"
SCOPE_DIR = DATA / "scope-bindings"
# Docs tree mirror (dev checkout); prefer backend/data copies
DOCS_PROFILES = Path(__file__).resolve().parents[3] / "docs" / "policy-profiles"


def _read_json(path: Path) -> Any:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _regions_catalog() -> Dict[str, Any]:
    data = _read_json(DATA / "regions.json") or {}
    return data


def list_regions() -> List[Dict[str, Any]]:
    return list((_regions_catalog().get("regions") or []))


def get_region(region_id: str) -> Optional[Dict[str, Any]]:
    for r in list_regions():
        if r.get("region_id") == region_id:
            return r
    return None


def default_region_id() -> str:
    return _regions_catalog().get("default_region_id") or "cn-jl-liaoyuan"


DEFAULT_YEAR_ID = "2025-2026"
PRIMARY_PROFILE_ID = "liaoyuan-primary-curriculum-2025-2026"


def list_academic_years() -> List[Dict[str, Any]]:
    return list(_regions_catalog().get("academic_years") or [])


def default_year_id() -> str:
    years = list_academic_years()
    if years and years[0].get("year_id"):
        return str(years[0]["year_id"])
    return DEFAULT_YEAR_ID


def list_exam_types() -> List[Dict[str, Any]]:
    return list(_regions_catalog().get("exam_types") or [])


def exam_type_for_grade(grade: Optional[int]) -> str:
    """Map student grade → exam_type_id (1–6 primary, 7–9 zhongkao, 10–12 gaokao)."""
    if grade is None:
        return "zhongkao"
    try:
        g = int(grade)
    except (TypeError, ValueError):
        return "zhongkao"
    if 1 <= g <= 6:
        return "curriculum_mastery"
    if 7 <= g <= 9:
        return "zhongkao"
    if 10 <= g <= 12:
        return "gaokao"
    return "zhongkao"


def _profile_paths() -> List[Path]:
    paths: List[Path] = []
    if PROFILES_DIR.is_dir():
        paths.extend(sorted(PROFILES_DIR.glob("*.json")))
    if DOCS_PROFILES.is_dir():
        for p in sorted(DOCS_PROFILES.glob("*-2025-2026.json")):
            if p.name not in {x.name for x in paths}:
                paths.append(p)
    return paths


@lru_cache(maxsize=1)
def _all_profiles() -> Dict[str, Dict[str, Any]]:
    out: Dict[str, Dict[str, Any]] = {}
    for path in _profile_paths():
        data = _read_json(path)
        if isinstance(data, dict) and data.get("profile_id"):
            out[data["profile_id"]] = data
    return out


def list_profiles(
    region_id: Optional[str] = None,
    exam_type_id: Optional[str] = None,
    year_id: Optional[str] = None,
    status: Optional[str] = None,
) -> List[Dict[str, Any]]:
    items = list(_all_profiles().values())
    if region_id:
        items = [p for p in items if p.get("region_id") == region_id]
    if exam_type_id:
        items = [p for p in items if p.get("exam_type_id") == exam_type_id]
    if year_id:
        items = [p for p in items if p.get("year_id") == year_id]
    if status:
        items = [p for p in items if p.get("status") == status]
    return items


def get_profile(profile_id: str) -> Optional[Dict[str, Any]]:
    return _all_profiles().get(profile_id)


def resolve_active_profile(
    region_id: str,
    exam_type_id: str = "zhongkao",
    year_id: str = "2025-2026",
) -> Optional[Dict[str, Any]]:
    """Prefer status=active; fall back to draft for the same key (first-period)."""
    cands = list_profiles(region_id=region_id, exam_type_id=exam_type_id, year_id=year_id)
    active = [p for p in cands if p.get("status") == "active"]
    if active:
        return active[0]
    drafts = [p for p in cands if p.get("status") == "draft"]
    return drafts[0] if drafts else None


def resolve_profile_for_grade(
    region_id: str,
    grade: Optional[int] = None,
    year_id: str = DEFAULT_YEAR_ID,
    exam_type_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Resolve ExamRuleProfile by grade band (or explicit exam_type_id override).

    Grades 1–6 prefer profile_id liaoyuan-primary-curriculum-2025-2026 when present;
    7–9 → zhongkao; 10–12 → gaokao.
    """
    yid = year_id or DEFAULT_YEAR_ID
    if exam_type_id:
        profile = resolve_active_profile(region_id, exam_type_id, yid)
        return {
            "region_id": region_id,
            "year_id": yid,
            "exam_type_id": exam_type_id,
            "profile": profile,
            "profile_id": profile.get("profile_id") if profile else None,
            "source": "explicit_exam_type",
        }

    g: Optional[int] = None
    if grade is not None:
        try:
            g = int(grade)
        except (TypeError, ValueError):
            g = None

    if g is not None and 1 <= g <= 6:
        primary = get_profile(PRIMARY_PROFILE_ID)
        if primary:
            return {
                "region_id": region_id,
                "year_id": yid,
                "exam_type_id": primary.get("exam_type_id") or "curriculum_mastery",
                "profile": primary,
                "profile_id": primary.get("profile_id"),
                "source": "primary_profile_id",
            }
        et = "curriculum_mastery"
        profile = resolve_active_profile(region_id, et, yid)
        if not profile:
            et = "grade_exam"
            profile = resolve_active_profile(region_id, et, yid)
        return {
            "region_id": region_id,
            "year_id": yid,
            "exam_type_id": et,
            "profile": profile,
            "profile_id": profile.get("profile_id") if profile else None,
            "source": "grade_band",
        }

    et = exam_type_for_grade(g)
    profile = resolve_active_profile(region_id, et, yid)
    return {
        "region_id": region_id,
        "year_id": yid,
        "exam_type_id": et,
        "profile": profile,
        "profile_id": profile.get("profile_id") if profile else None,
        "source": "grade_band",
    }


def get_national_principles() -> Dict[str, Any]:
    data = _read_json(DATA / "national-principles-summary.json")
    if data:
        return data
    return _read_json(DOCS_PROFILES / "national-principles-summary.json") or {}


@lru_cache(maxsize=1)
def _all_scope_bindings() -> List[Dict[str, Any]]:
    bindings: List[Dict[str, Any]] = []
    dirs = [SCOPE_DIR]
    docs_scope = DOCS_PROFILES / "scope-bindings"
    if docs_scope.is_dir():
        dirs.append(docs_scope)
    seen = set()
    for d in dirs:
        if not d.is_dir():
            continue
        for path in sorted(d.glob("*.json")):
            data = _read_json(path)
            if not isinstance(data, dict):
                continue
            for b in data.get("bindings") or []:
                bid = b.get("binding_id")
                if bid and bid not in seen:
                    seen.add(bid)
                    bindings.append(b)
    return bindings


def list_scope_bindings(
    profile_id: Optional[str] = None,
    scope_tag: Optional[str] = None,
    mapping_status: Optional[str] = None,
) -> List[Dict[str, Any]]:
    items = _all_scope_bindings()
    if profile_id:
        items = [b for b in items if b.get("profile_id") == profile_id]
    if scope_tag:
        items = [b for b in items if b.get("scope_tag") == scope_tag]
    if mapping_status:
        items = [b for b in items if b.get("mapping_status") == mapping_status]
    return items


def scope_map_for_profile(profile_id: str) -> Dict[str, Dict[str, Any]]:
    """knowledge_point_id -> binding (latest)."""
    out: Dict[str, Dict[str, Any]] = {}
    for b in list_scope_bindings(profile_id=profile_id):
        kid = b.get("knowledge_point_id")
        if kid:
            out[kid] = b
    return out


def is_main_path_kp(
    knowledge_point_id: str,
    profile_id: Optional[str],
    *,
    allow_unknown: bool = True,
) -> bool:
    """
    Main-path filter: trust confirmed required/elective;
    candidate required also allowed in pilot; unknown allowed unless disabled.
    """
    if not profile_id:
        return True
    b = scope_map_for_profile(profile_id).get(knowledge_point_id)
    if not b:
        return allow_unknown
    tag = b.get("scope_tag")
    status = b.get("mapping_status")
    if tag in ("out_of_exam",):
        return False
    if tag == "in_curriculum_not_exam" and status == "confirmed":
        return False
    if tag in ("required", "elective"):
        return status in ("candidate", "confirmed")
    return allow_unknown


def clear_caches() -> None:
    _regions_catalog.cache_clear()
    _all_profiles.cache_clear()
    _all_scope_bindings.cache_clear()
