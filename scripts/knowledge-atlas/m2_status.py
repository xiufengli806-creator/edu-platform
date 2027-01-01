#!/usr/bin/env python3
"""Read-only M2 checklist: edition selectability, relation filters, mobile/scroll evidence.

Does not modify KP IDs, learning records, editions content, or claim body quality / M3 complete.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PROGRESS = ROOT / "docs/knowledge-atlas/progress.json"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
REVIEWS = ROOT / "backend/data/knowledge-atlas/reviews.json"
PLAN = ROOT / "docs/knowledge-atlas/M2完成长程计划.md"

TIER_BY_SCOPE = {
    "lesson_catalog": "A",
    "unit_directory": "B",
    "unit_outline": "C",
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def edition_tier(edition: dict) -> str:
    """A/B/C by directory_scope; D = researching/empty placeholders.

    Historical pep-zh-2011-* with directory_available is selectable legacy (H),
    not a Nanjing D researching slot.
    """
    scope = edition.get("directory_scope")
    if scope in TIER_BY_SCOPE:
        return TIER_BY_SCOPE[scope]
    eid = edition.get("id", "")
    if eid.startswith("pep-zh-2011-") and edition.get("status") == "directory_available":
        return "H"
    if edition.get("status") == "researching" or not edition.get("entries"):
        return "D"
    return "D"


def framework_label_hint(edition: dict) -> bool:
    """C editions should be recognizable as outline/framework in label or notes."""
    blob = " ".join(
        str(edition.get(k) or "")
        for k in ("label", "version_note", "source_scope", "directory_scope")
    )
    keys = ("框架", "outline", "unit_outline", "逐课", "不升", "第三方")
    return any(k in blob for k in keys)


def build_report() -> dict:
    progress = load_json(PROGRESS)
    editions = load_json(EDITIONS)["editions"]
    reviews = load_json(REVIEWS)
    relations = reviews.get("relations") or []

    m2 = next(m for m in progress["milestones"] if m["id"] == "M2")
    mobile = progress.get("mobile_qa") or {}
    scroll = progress.get("scroll_restore_fix") or {}

    by_tier: Counter[str] = Counter()
    selectable = {"A": [], "B": [], "C": [], "D": [], "H": []}
    disabled_d = []
    c_missing_hint = []
    selectable_d_bug = []

    for e in editions:
        tier = edition_tier(e)
        by_tier[tier] += 1
        available = e.get("status") == "directory_available"
        row = {
            "id": e["id"],
            "status": e.get("status"),
            "selectable": available,
            "directory_scope": e.get("directory_scope"),
        }
        if tier == "D":
            # Researching / empty must stay non-browsable as a real directory.
            if available and e.get("entries"):
                selectable_d_bug.append(e["id"])
            else:
                disabled_d.append(e["id"])
            selectable["D"].append(row)
        else:
            selectable[tier].append(row)
            if tier == "C" and available and not framework_label_hint(e):
                c_missing_hint.append(e["id"])

    rel_status = Counter(r.get("review_status") for r in relations)
    approved = rel_status.get("approved", 0)
    candidate = rel_status.get("candidate", 0)

    blockers = []
    # After M2=complete, allow content re-audit (M6) without treating status as a blocker.
    if mobile.get("status") != "pass":
        blockers.append(f"mobile_qa.status={mobile.get('status')!r} (need pass for M2 complete)")
    if scroll.get("mobile_recheck") not in ("pass", "passed", True):
        blockers.append(
            f"scroll_restore_fix.mobile_recheck={scroll.get('mobile_recheck')!r} (need pass)"
        )
    if not scroll.get("desktop_verified"):
        blockers.append("scroll_restore_fix.desktop_verified is not true")
    if selectable_d_bug:
        blockers.append(f"D editions wrongly directory_available with entries: {selectable_d_bug}")
    if c_missing_hint:
        blockers.append(
            f"C editions lack framework/outline wording in label/notes (picker UX still TODO): {c_missing_hint}"
        )
    if not PLAN.is_file():
        blockers.append("missing docs/knowledge-atlas/M2完成长程计划.md")

    # Soft notes: C selectable expected; D disabled expected
    notes = [
        "M2 gate is interaction/UX only; body quality and confirmed_reuse belong to M3/M4.",
        "Student API must expose only approved relations; candidates stay in reviews.json.",
        "Picker C labeling may be enforced in UI even when data hints exist — see stage 1 QA.",
    ]
    if m2.get("status") == "complete":
        notes.append("progress marks M2 complete — content re-check allowed for M6 audit")

    report = {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "m2_status": m2.get("status"),
        "plan": str(PLAN.relative_to(ROOT)) if PLAN.is_file() else None,
        "resume": progress.get("resume"),
        "edition_tiers": dict(by_tier),
        "selectability": {
            "A_available": sum(1 for x in selectable["A"] if x["selectable"]),
            "B_available": sum(1 for x in selectable["B"] if x["selectable"]),
            "C_available": sum(1 for x in selectable["C"] if x["selectable"]),
            "H_historical_available": sum(1 for x in selectable["H"] if x["selectable"]),
            "D_researching_or_empty": len(disabled_d),
            "D_wrongly_selectable": selectable_d_bug,
            "C_missing_framework_hint": c_missing_hint,
        },
        "relations": {
            "total": len(relations),
            "by_status": dict(rel_status),
            "approved": approved,
            "candidate": candidate,
            "note": "API must filter to approved only; this script does not call the live API.",
        },
        "mobile_qa": {
            "status": mobile.get("status"),
            "passed_count": len(mobile.get("passed") or []),
            "not_covered": mobile.get("not_covered"),
            "evidence": mobile.get("evidence"),
        },
        "scroll_restore_fix": {
            "desktop_verified": scroll.get("desktop_verified"),
            "mobile_recheck": scroll.get("mobile_recheck"),
            "evidence": scroll.get("evidence"),
        },
        "m2_evidence": m2.get("evidence"),
        "blockers": blockers,
        "gate": "BLOCKED" if blockers else "READY",
        "notes": notes,
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        type=Path,
        help="Optional path to write the report JSON",
    )
    args = parser.parse_args()
    report = build_report()
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
        print(f"\nWrote {args.json}", flush=True)
    print(f"\nM2 gate: {report['gate']} | status={report['m2_status']}", flush=True)
    if report["blockers"]:
        print("Blockers:", flush=True)
        for b in report["blockers"]:
            print(f"  - {b}", flush=True)
    return 0 if report["gate"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
