#!/usr/bin/env python3
"""Read-only M4 checklist: primary 1342 dispositions, practice gaps, edition honesty.

Does not modify KP IDs, learning records, or claim content quality / M4 complete.
Existence of explanations or basic questions ≠ body_ok / practice_ok.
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
DISPOSITIONS = ROOT / "docs/knowledge-atlas/primary-content-dispositions.json"
CATALOG = ROOT / "backend/data/knowledge-atlas/catalog.json"
AUDIT = ROOT / "docs/knowledge-atlas/primary-audit.json"
PLAN = ROOT / "docs/knowledge-atlas/M4完成长程计划.md"
REPORT = ROOT / "docs/knowledge-atlas/M4小学全量学习链路报告.md"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"

BODY_RESOLVED = frozenset({"body_ok", "body_reuse_scoped", "conflict_parked", "blocked"})
PRACTICE_RESOLVED = frozenset(
    {"practice_ok", "not_assessable", "conflict_parked", "blocked"}
)
BODY_UNRESOLVED = frozenset({None, "body_pending"})
PRACTICE_UNRESOLVED = frozenset({None, "practice_pending"})

EXPECTED_POINTS = 1342
CN_GRADE = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六"}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def norm_status(value):
    if value is None:
        return None
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


def volume_label(subject: str, grade: int, term: str) -> str:
    subj = "数学" if subject == "MA" else "语文"
    return f"{subj}{CN_GRADE.get(grade, grade)}年{term}"


def level_of(grade: int, term: str) -> str:
    return f"{CN_GRADE[grade]}年{term}"


def build_report() -> dict:
    progress = load_json(PROGRESS)
    m4 = next(m for m in progress["milestones"] if m["id"] == "M4")
    blockers: list[str] = []
    notes = [
        "M4 gate is primary (grades 1–6) content dispositions + relations honesty; M5 out of scope.",
        "Structural existence (explanation / basic questions) must not be reported as body_ok/practice_ok.",
        "conflict_parked / blocked / not_assessable count as registered conclusions, not unresolved.",
        "Grade-1 catalog rows should inherit M3; 15 non-catalog M3 codes stay on M3 ledger only.",
    ]

    if not PLAN.is_file():
        blockers.append("missing docs/knowledge-atlas/M4完成长程计划.md")

    catalog_entries = []
    if not CATALOG.is_file():
        blockers.append("missing backend/data/knowledge-atlas/catalog.json")
    else:
        catalog_entries = load_json(CATALOG).get("entries") or []
        if len(catalog_entries) != EXPECTED_POINTS:
            blockers.append(
                f"catalog entries={len(catalog_entries)} (expected {EXPECTED_POINTS})"
            )

    dispositions_doc = None
    entries: list[dict] = []
    if not DISPOSITIONS.is_file():
        blockers.append("missing docs/knowledge-atlas/primary-content-dispositions.json")
    else:
        dispositions_doc = load_json(DISPOSITIONS)
        entries = dispositions_doc.get("entries") or []
        if len(entries) != EXPECTED_POINTS:
            blockers.append(
                f"dispositions entries={len(entries)} (expected {EXPECTED_POINTS})"
            )

    catalog_codes = {e["code"] for e in catalog_entries}
    disp_codes = {e["code"] for e in entries}
    missing_from_disp = sorted(catalog_codes - disp_codes)
    extra_in_disp = sorted(disp_codes - catalog_codes)
    if missing_from_disp:
        blockers.append(f"catalog codes missing from dispositions: {len(missing_from_disp)}")
    if extra_in_disp:
        blockers.append(f"dispositions codes not in catalog: {len(extra_in_disp)}")

    by_volume: dict[str, dict] = {}
    body_unresolved_rows: list[dict] = []
    practice_unresolved_rows: list[dict] = []
    conflict_parked_rows: list[dict] = []
    body_status_counts: Counter[str] = Counter()
    practice_status_counts: Counter[str] = Counter()
    grade1_inherited = 0

    for entry in entries:
        subject = entry.get("subject")
        grade = entry.get("grade")
        term = entry.get("term")
        label = (
            volume_label(subject, grade, term)
            if subject and grade and term
            else "未知"
        )
        if label not in by_volume:
            by_volume[label] = {
                "subject": subject,
                "grade": grade,
                "term": term,
                "entries": 0,
                "body_unresolved": 0,
                "practice_unresolved": 0,
                "conflict_parked": 0,
            }
        vol = by_volume[label]
        vol["entries"] += 1

        body = norm_status(entry.get("body_status"))
        practice = norm_status(entry.get("practice_status"))
        body_status_counts[str(body)] += 1
        practice_status_counts[str(practice)] += 1

        if entry.get("inherited_from") == "M3":
            grade1_inherited += 1

        row_ref = {
            "code": entry.get("code"),
            "subject": subject,
            "grade": grade,
            "term": term,
            "name": entry.get("name"),
            "body_status": body,
            "practice_status": practice,
        }

        if body not in BODY_RESOLVED:
            vol["body_unresolved"] += 1
            body_unresolved_rows.append(row_ref)
        if practice not in PRACTICE_RESOLVED:
            vol["practice_unresolved"] += 1
            practice_unresolved_rows.append(row_ref)
        if body == "conflict_parked" or practice == "conflict_parked":
            vol["conflict_parked"] += 1
            conflict_parked_rows.append(row_ref)

    body_unresolved = len(body_unresolved_rows)
    practice_unresolved = len(practice_unresolved_rows)
    conflict_parked = len({r["code"] for r in conflict_parked_rows})

    # Edition honesty snapshots
    edition_notes = []
    d_researching = []
    if EDITIONS.is_file():
        editions = load_json(EDITIONS).get("editions") or []
        for e in editions:
            if e.get("grade") not in range(1, 7):
                continue
            if e.get("status") == "researching" or e.get("directory_scope") == "researching":
                d_researching.append(e["id"])
            if e.get("id", "").startswith("pep-zh-2024-") and e.get("grade") in range(1, 7):
                binds = sum(1 for x in (e.get("entries") or []) if x.get("binding"))
                if binds and e.get("directory_scope") == "lesson_catalog":
                    edition_notes.append(f"{e['id']} has {binds} bindings (ok if reviewed)")
                elif e.get("status") == "directory_available" and binds == 0:
                    edition_notes.append(f"{e['id']}: binding=0 (honest)")

    if body_unresolved:
        blockers.append(
            f"body unresolved={body_unresolved} (need 0 except registered parked/blocked)"
        )
    if practice_unresolved:
        blockers.append(
            f"practice unresolved={practice_unresolved} "
            "(need 0 except registered parked/blocked/not_assessable)"
        )
    if not REPORT.is_file():
        blockers.append("missing docs/knowledge-atlas/M4小学全量学习链路报告.md")
    if m4.get("status") == "complete":
        notes.append("progress marks M4 complete — content re-check allowed for M6 audit")

    audit_points = None
    if AUDIT.is_file():
        audit_points = (load_json(AUDIT).get("totals") or {}).get("points")

    report = {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "m4_status": m4.get("status"),
        "plan": str(PLAN.relative_to(ROOT)) if PLAN.is_file() else None,
        "resume": progress.get("resume"),
        "next": m4.get("next"),
        "expected_points": EXPECTED_POINTS,
        "disposition_totals": {
            "entries": len(entries),
            "body_unresolved": body_unresolved,
            "practice_unresolved": practice_unresolved,
            "conflict_parked": conflict_parked,
            "grade1_inherited_from_m3": grade1_inherited,
            "by_body_status": dict(body_status_counts),
            "by_practice_status": dict(practice_status_counts),
        },
        "by_volume": dict(sorted(by_volume.items())),
        "catalog_alignment": {
            "catalog_points": len(catalog_entries),
            "missing_from_dispositions": missing_from_disp[:12],
            "extra_in_dispositions": extra_in_disp[:12],
        },
        "audit_file_points": audit_points,
        "editions": {
            "researching_or_D": d_researching,
            "notes": edition_notes[:20],
        },
        "m4_evidence": m4.get("evidence"),
        "integrity_report_present": REPORT.is_file(),
        "sample_unresolved": {
            "body": body_unresolved_rows[:8],
            "practice": practice_unresolved_rows[:8],
        },
        "blockers": blockers,
        "gate": "BLOCKED" if blockers else "READY",
        "notes": notes,
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, help="Optional path to write the report JSON")
    args = parser.parse_args()
    report = build_report()
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
        print(f"\nWrote {args.json}", flush=True)
    print(f"\nM4 gate: {report['gate']} | status={report['m4_status']}", flush=True)
    if report["blockers"]:
        print("Blockers:", flush=True)
        for b in report["blockers"]:
            print(f"  - {b}", flush=True)
    return 0 if report["gate"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
