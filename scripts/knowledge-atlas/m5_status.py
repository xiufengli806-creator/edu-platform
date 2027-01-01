#!/usr/bin/env python3
"""Read-only M5 directory gate.

Checks junior Chinese volume conclusions, unbound ingested catalogs,
math still unselected, and that the primary map stays on grades 1–6.
Does not create knowledge points or mark M5 complete.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PROGRESS = ROOT / "docs/knowledge-atlas/progress.json"
PLAN = ROOT / "docs/knowledge-atlas/M5目录长程计划.md"
REPORT = ROOT / "docs/knowledge-atlas/M5目录阶段报告.md"
SOURCES = ROOT / "docs/knowledge-atlas/sources"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
PROFILE = ROOT / "backend/data/knowledge-atlas/regional-profile.json"
VUE = ROOT / "frontend/src/views/student/KnowledgeAtlasLibrary.vue"
SERVICE = ROOT / "backend/app/services/knowledge_atlas_service.py"

JUNIOR = {
    "7a": "pep-zh-2024-7a-directory.json",
    "7b": "pep-zh-2024-7b-directory.json",
    "8a": "pep-zh-2024-8a-directory.json",
    "8b": "pep-zh-2024-8b-directory.json",
    "9a": "pep-zh-2024-9a-directory.json",
    "9b": "pep-zh-2024-9b-directory.json",
}
SENIOR = [
    "pep-zh-senior-required-upper-directory.json",
    "pep-zh-senior-required-lower-directory.json",
    "pep-zh-senior-selective-upper-directory.json",
    "pep-zh-senior-selective-middle-directory.json",
    "pep-zh-senior-selective-lower-directory.json",
]



def _math_candidate_ok(block: dict, expected_family: str | None = None) -> list[str]:
    """Allow null (legacy) or candidate_provisional working family."""
    errs: list[str] = []
    tf = block.get("textbook_family")
    status = block.get("status")
    if tf is None:
        return errs
    if status != "candidate_provisional":
        errs.append(f"math status={status} with textbook_family set (need candidate_provisional)")
    if expected_family and tf != expected_family:
        errs.append(f"math textbook_family={tf!r} (need {expected_family})")
    blob = str(block)
    if "南京候选，待市教育局选用公示" not in blob and "candidate_provisional" not in blob:
        errs.append("math profile missing candidate phrase")
    if "全市已锁定" in blob or "南京数学版本已锁定" in blob:
        errs.append("math profile claims city lock")
    return errs


def _math_edition_ok(edition: dict) -> list[str]:
    errs: list[str] = []
    blob = str(edition).lower()
    if "candidate" not in blob and "provisional" not in blob and "候选" not in str(edition):
        errs.append(f"math edition {edition.get('id')} missing provisional/candidate mark")
    if edition.get("stage") == "senior" and edition.get("grade") not in (None,):
        errs.append(f"senior math edition {edition.get('id')} invents grade")
    return errs

def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def build_report() -> dict:
    blockers: list[str] = []
    notes = [
        "Directory phase only. Knowledge points, mastery, and math ingestion are out of scope.",
        "M5 stays in_progress after this gate. A READY gate is not M5=complete.",
    ]
    volumes = []

    if not PLAN.is_file():
        blockers.append("missing docs/knowledge-atlas/M5目录长程计划.md")

    progress = load_json(PROGRESS) if PROGRESS.is_file() else {}
    milestones = progress.get("milestones") or []
    m5 = next((m for m in milestones if m.get("id") == "M5"), None)
    m4 = next((m for m in milestones if m.get("id") == "M4"), None)
    if not m5:
        blockers.append("progress.json has no M5")
    elif m5.get("status") == "complete":
        blockers.append("M5 is marked complete; directory phase must leave it in_progress")
    elif m5.get("status") != "in_progress":
        blockers.append(f"M5 status={m5.get('status')} (expected in_progress)")
    if m4 and m4.get("status") != "complete":
        notes.append(f"M4 status={m4.get('status')}")

    for key, name in JUNIOR.items():
        path = SOURCES / name
        if not path.is_file():
            blockers.append(f"missing junior source {name}")
            continue
        doc = load_json(path)
        status = doc.get("catalog_status")
        entries = doc.get("entries") or []
        row = {
            "volume": key,
            "catalog_status": status,
            "entries": len(entries),
            "edition_id": doc.get("edition_id"),
        }
        volumes.append(row)
        if status == "crosschecked":
            if not entries:
                blockers.append(f"{key} crosschecked but entries empty")
            official = doc.get("official_revision_source") or {}
            if not official.get("url"):
                blockers.append(f"{key} missing official revision url")
            tocs = doc.get("toc_corroboration") or []
            if len(tocs) < 2:
                blockers.append(f"{key} needs two independent TOCs")
        elif status == "researching":
            if entries:
                blockers.append(f"{key} researching but entries are not empty")
            if not (doc.get("block_reason") or doc.get("blockers")):
                blockers.append(f"{key} researching without a block reason")
        else:
            blockers.append(f"{key} catalog_status={status} (need crosschecked or researching)")

    eight_b = SOURCES / JUNIOR["8b"]
    if eight_b.is_file():
        titles = [e.get("title") or "" for e in load_json(eight_b).get("entries") or []]
        if any("回忆鲁迅先生" in title for title in titles):
            blockers.append("8b contains 回忆鲁迅先生; Wang Lijun clause was not corroborated")

    senior_rows = []
    for name in SENIOR:
        path = SOURCES / name
        if not path.is_file():
            blockers.append(f"missing senior source {name}")
            continue
        doc = load_json(path)
        senior_rows.append(
            {
                "file": name,
                "catalog_status": doc.get("catalog_status"),
                "entries": len(doc.get("entries") or []),
                "grade": doc.get("grade"),
                "module": doc.get("module"),
            }
        )
        if doc.get("grade") not in (None,):
            blockers.append(f"{name} has a grade; senior modules must not invent a grade")
        if doc.get("catalog_status") == "crosschecked" and not doc.get("entries"):
            blockers.append(f"{name} crosschecked but entries empty")
        if doc.get("catalog_status") == "researching" and doc.get("entries"):
            blockers.append(f"{name} researching but entries are not empty")
        label = doc.get("label") or ""
        if "高一" in label or "高二" in label or "高三" in label:
            blockers.append(f"{name} label invents a senior grade")

    editions = load_json(EDITIONS).get("editions") or [] if EDITIONS.is_file() else []
    if not EDITIONS.is_file():
        blockers.append("missing editions.json")
    ingested = []
    for edition in editions:
        stage = edition.get("stage")
        grade = edition.get("grade")
        if stage == "primary" or (stage is None and (grade or 0) < 7):
            if isinstance(grade, int) and grade >= 7:
                blockers.append(f"primary edition {edition.get('id')} has grade {grade}")
            continue
        if stage not in ("junior", "senior"):
            if isinstance(grade, int) and grade >= 7:
                blockers.append(f"{edition.get('id')} grade>=7 without stage junior/senior")
            continue
        if edition.get("subject") == "MA":
            blockers.extend(_math_edition_ok(edition))
            continue
        family = edition.get("textbook_family")
        if family and edition.get("subject") == "ZH":
            pass  # ZH families are expected on Chinese editions when present
        bindings = 0
        for entry in edition.get("entries") or []:
            if entry.get("binding"):
                bindings += 1
            if entry.get("resource_candidates"):
                blockers.append(f"{edition.get('id')} entry {entry.get('id')} has resource_candidates")
        if edition.get("directory_scope") == "lesson_catalog" and edition.get("status") == "directory_available":
            if bindings:
                blockers.append(f"{edition.get('id')} has {bindings} knowledge-point bindings")
            ingested.append(edition.get("id"))
        elif edition.get("status") == "directory_available":
            blockers.append(f"{edition.get('id')} is selectable without lesson_catalog")
        if stage == "senior" and edition.get("grade") not in (None,):
            blockers.append(f"senior edition {edition.get('id')} has grade")

    for key, name in JUNIOR.items():
        path = SOURCES / name
        if not path.is_file():
            continue
        doc = load_json(path)
        edition_id = doc.get("edition_id")
        match = next((e for e in editions if e.get("id") == edition_id), None)
        if doc.get("catalog_status") == "crosschecked":
            if not match:
                blockers.append(f"{key} crosschecked but missing from editions.json")
            elif match.get("status") != "directory_available":
                blockers.append(f"{key} edition status={match.get('status')}")
        elif doc.get("catalog_status") == "researching" and match:
            if match.get("status") == "directory_available" or match.get("entries"):
                blockers.append(f"{key} researching volume is selectable or has entries")

    profile = load_json(PROFILE) if PROFILE.is_file() else {}
    other = (profile.get("other_stages") or {})
    junior_ma = ((other.get("junior") or {}).get("subjects") or {}).get("MA") or {}
    senior_ma = ((other.get("senior") or {}).get("subjects") or {}).get("MA") or {}
    blockers.extend(_math_candidate_ok(junior_ma, "sujiao-science-mathematics"))
    blockers.extend(_math_candidate_ok(senior_ma, "sujiao-senior-mathematics"))
    checked = ((other.get("junior") or {}).get("subjects") or {}).get("ZH", {}).get("volumes_crosschecked") or []
    if len(checked) < 6:
        blockers.append(f"volumes_crosschecked has {len(checked)} rows (expected 6 conclusions)")

    vue = VUE.read_text(encoding="utf-8") if VUE.is_file() else ""
    if "const primaryGrades = [1, 2, 3, 4, 5, 6]" not in vue:
        blockers.append("primary map grades are not locked to 1–6")
    if "const juniorGrades = [7, 8, 9]" not in vue:
        blockers.append("junior panorama is not grades 7–9")
    if not VUE.is_file():
        blockers.append("missing KnowledgeAtlasLibrary.vue")

    service = SERVICE.read_text(encoding="utf-8") if SERVICE.is_file() else ""
    if "def edition_stage" not in service or "requested_stage" not in service:
        blockers.append("atlas service does not filter editions by stage")

    if not REPORT.is_file():
        blockers.append("missing docs/knowledge-atlas/M5目录阶段报告.md")

    return {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "m5_status": None if not m5 else m5.get("status"),
        "plan": str(PLAN.relative_to(ROOT)) if PLAN.is_file() else None,
        "next": None if not m5 else m5.get("next"),
        "parallel": None if not m5 else m5.get("parallel"),
        "junior_volumes": volumes,
        "senior_modules": senior_rows,
        "ingested_catalogs": ingested,
        "math": {
            "junior_textbook_family": junior_ma.get("textbook_family"),
            "senior_textbook_family": senior_ma.get("textbook_family"),
        },
        "report_present": REPORT.is_file(),
        "blockers": blockers,
        "gate": "BLOCKED" if blockers else "READY",
        "notes": notes,
    }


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
    print(f"\nM5 directory gate: {report['gate']} | status={report['m5_status']}", flush=True)
    if report["blockers"]:
        print("Blockers:", flush=True)
        for item in report["blockers"]:
            print(f"  - {item}", flush=True)
    return 0 if report["gate"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
