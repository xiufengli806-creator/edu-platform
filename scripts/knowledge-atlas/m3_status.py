#!/usr/bin/env python3
"""Read-only M3 checklist: grade-1 body/practice unresolved, conflict parked, E2E evidence.

Does not modify KP IDs, learning records, or claim content quality / M3 complete.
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
DISPOSITIONS = ROOT / "docs/knowledge-atlas/grade-one-content-dispositions.json"
AUDIT = ROOT / "docs/knowledge-atlas/grade-one-audit.json"
PLAN = ROOT / "docs/knowledge-atlas/M3完成长程计划.md"
REPORT = ROOT / "docs/knowledge-atlas/M3一年级学习链路报告.md"

BODY_RESOLVED = frozenset({"body_ok", "body_reuse_scoped", "conflict_parked", "blocked"})
PRACTICE_RESOLVED = frozenset(
    {"practice_ok", "not_assessable", "conflict_parked", "blocked"}
)
BODY_UNRESOLVED = frozenset({None, "body_pending"})
PRACTICE_UNRESOLVED = frozenset({None, "practice_pending"})

EXPECTED_POINTS = 225
VOLUME_KEYS = (
    ("MA", "一年上"),
    ("MA", "一年下"),
    ("ZH", "一年上"),
    ("ZH", "一年下"),
)


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def norm_status(value):
    if value is None:
        return None
    if isinstance(value, str) and value.strip() == "":
        return None
    return value


def volume_label(subject: str, level: str) -> str:
    subj = "数学" if subject == "MA" else "语文"
    return f"{subj}{level}"


def e2e_pass(blob) -> bool:
    if blob is None:
        return False
    if isinstance(blob, bool):
        return blob
    if isinstance(blob, str):
        return blob.lower() in ("pass", "passed", "ok", "complete")
    if isinstance(blob, dict):
        status = blob.get("status")
        return e2e_pass(status)
    return False


def build_report() -> dict:
    progress = load_json(PROGRESS)
    m3 = next(m for m in progress["milestones"] if m["id"] == "M3")
    e2e = progress.get("m3_learning_path_e2e") or {}
    grade_audit = progress.get("grade_one_audit") or {}

    blockers: list[str] = []
    notes = [
        "M3 gate is grade-1 learning path + content dispositions only; M4/M5 out of scope.",
        "Structural existence (explanation / basic questions) must not be reported as body_ok/practice_ok.",
        "conflict_parked and blocked count as registered conclusions, not unresolved.",
    ]

    if not PLAN.is_file():
        blockers.append("missing docs/knowledge-atlas/M3完成长程计划.md")

    dispositions_doc = None
    entries: list[dict] = []
    if not DISPOSITIONS.is_file():
        blockers.append("missing docs/knowledge-atlas/grade-one-content-dispositions.json")
    else:
        dispositions_doc = load_json(DISPOSITIONS)
        entries = dispositions_doc.get("entries") or []
        if len(entries) != EXPECTED_POINTS:
            blockers.append(
                f"dispositions entries={len(entries)} (expected {EXPECTED_POINTS} grade-1 codes)"
            )

    audit_points = None
    if AUDIT.is_file():
        audit = load_json(AUDIT)
        audit_points = (audit.get("totals") or {}).get("points")
        if audit_points is not None and audit_points != EXPECTED_POINTS:
            notes.append(f"grade-one-audit.json totals.points={audit_points}")

    by_volume: dict[str, dict] = {}
    body_unresolved_rows: list[dict] = []
    practice_unresolved_rows: list[dict] = []
    conflict_parked_rows: list[dict] = []
    body_status_counts: Counter[str] = Counter()
    practice_status_counts: Counter[str] = Counter()

    for subject, level in VOLUME_KEYS:
        by_volume[volume_label(subject, level)] = {
            "subject": subject,
            "level": level,
            "entries": 0,
            "body_unresolved": 0,
            "practice_unresolved": 0,
            "conflict_parked": 0,
        }

    for entry in entries:
        subject = entry.get("subject")
        level = entry.get("level")
        label = volume_label(subject, level) if subject and level else "未知"
        if label not in by_volume:
            by_volume[label] = {
                "subject": subject,
                "level": level,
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

        row_ref = {
            "code": entry.get("code"),
            "subject": subject,
            "level": level,
            "name": entry.get("name"),
            "body_status": body,
            "practice_status": practice,
        }

        if body in BODY_UNRESOLVED or body not in BODY_RESOLVED:
            if body not in BODY_RESOLVED:
                vol["body_unresolved"] += 1
                body_unresolved_rows.append(row_ref)
        if practice in PRACTICE_UNRESOLVED or practice not in PRACTICE_RESOLVED:
            if practice not in PRACTICE_RESOLVED:
                vol["practice_unresolved"] += 1
                practice_unresolved_rows.append(row_ref)

        if body == "conflict_parked" or practice == "conflict_parked":
            vol["conflict_parked"] += 1
            conflict_parked_rows.append(row_ref)

    flagged_not_parked = [
        e.get("code")
        for e in entries
        if "known_curriculum_conflict" in (e.get("flags") or [])
        and e.get("body_status") != "conflict_parked"
        and e.get("practice_status") != "conflict_parked"
    ]

    body_unresolved = len(body_unresolved_rows)
    practice_unresolved = len(practice_unresolved_rows)
    conflict_parked = len({r["code"] for r in conflict_parked_rows})

    zh_e2e = e2e.get("zh")
    ma_e2e = e2e.get("ma")
    zh_ok = e2e_pass(zh_e2e)
    ma_ok = e2e_pass(ma_e2e)

    if body_unresolved:
        blockers.append(f"body unresolved={body_unresolved} (need 0 except registered parked/blocked)")
    if practice_unresolved:
        blockers.append(
            f"practice unresolved={practice_unresolved} (need 0 except registered parked/blocked/not_assessable)"
        )
    if flagged_not_parked:
        blockers.append(
            f"known curriculum conflicts not yet conflict_parked: {flagged_not_parked}"
        )
    if not zh_ok:
        blockers.append(f"m3_learning_path_e2e.zh status={zh_e2e!r} (need pass)")
    if not ma_ok:
        blockers.append(f"m3_learning_path_e2e.ma status={ma_e2e!r} (need pass)")
    if not REPORT.is_file():
        blockers.append("missing docs/knowledge-atlas/M3一年级学习链路报告.md")
    if m3.get("status") == "complete":
        notes.append("progress marks M3 complete — content re-check allowed for M6 audit")

    report = {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "m3_status": m3.get("status"),
        "plan": str(PLAN.relative_to(ROOT)) if PLAN.is_file() else None,
        "resume": progress.get("resume"),
        "next": m3.get("next"),
        "expected_points": EXPECTED_POINTS,
        "disposition_totals": {
            "entries": len(entries),
            "body_unresolved": body_unresolved,
            "practice_unresolved": practice_unresolved,
            "conflict_parked": conflict_parked,
            "conflict_flagged_not_parked": flagged_not_parked,
            "by_body_status": dict(body_status_counts),
            "by_practice_status": dict(practice_status_counts),
        },
        "by_volume": by_volume,
        "progress_grade_one_audit": {
            "points": grade_audit.get("points"),
            "maintainable_body_sources": grade_audit.get("maintainable_body_sources"),
            "without_supported_active_practice": grade_audit.get(
                "without_supported_active_practice"
            ),
            "note": grade_audit.get("note"),
        },
        "audit_file_points": audit_points,
        "e2e": {
            "zh": zh_e2e,
            "ma": ma_e2e,
            "zh_pass": zh_ok,
            "ma_pass": ma_ok,
            "evidence_fields_present": bool(e2e),
        },
        "m3_evidence": m3.get("evidence"),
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
    print(f"\nM3 gate: {report['gate']} | status={report['m3_status']}", flush=True)
    if report["blockers"]:
        print("Blockers:", flush=True)
        for b in report["blockers"]:
            print(f"  - {b}", flush=True)
    return 0 if report["gate"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
