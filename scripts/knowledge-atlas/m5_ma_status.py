#!/usr/bin/env python3
"""Read-only gate for junior/senior math candidate-first maintenance.

Checks provisional/candidate marking, open adoption issues, primary MA still
Sujiao, Chinese mainline intact, and that no city-locked adoption claim appears.
Does not mark M0–M6 incomplete and does not deploy.
"""
from __future__ import annotations

import argparse
import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PROGRESS = ROOT / "docs/knowledge-atlas/progress.json"
PLAN = ROOT / "docs/knowledge-atlas/M5数学完成长程计划.md"
REPORT = ROOT / "docs/knowledge-atlas/M5数学阶段报告.md"
SOURCES = ROOT / "docs/knowledge-atlas/sources"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
PROFILE = ROOT / "backend/data/knowledge-atlas/regional-profile.json"
OFFICIAL = ROOT / "docs/knowledge-atlas/official-sources.json"
VUE = ROOT / "frontend/src/views/student/KnowledgeAtlasLibrary.vue"

JUNIOR_SOURCES = {
    "7a": "sujiao-science-ma-2024-7a-directory.json",
    "7b": "sujiao-science-ma-2024-7b-directory.json",
    "8a": "sujiao-science-ma-2024-8a-directory.json",
    "8b": "sujiao-science-ma-2024-8b-directory.json",
    "9a": "sujiao-science-ma-2024-9a-directory.json",
    "9b": "sujiao-science-ma-2024-9b-directory.json",
}
SENIOR_SOURCES = [
    "sujiao-senior-ma-required-first-directory.json",
    "sujiao-senior-ma-required-second-directory.json",
    "sujiao-senior-ma-selective-first-directory.json",
    "sujiao-senior-ma-selective-second-directory.json",
]
AFFIRMATIVE_LOCK = re.compile(
    r"(南京数学版本已锁定|全市已锁定采用|全市已锁定(?!采用说明)|已锁定采用|南京现行已锁定)"
)


def claims_city_lock(text: str) -> bool:
    if AFFIRMATIVE_LOCK.search(text):
        return True
    # Forbid asserting uniqueness as fact, but allow “不能把候选写成全市唯一版本”.
    if "全市唯一版本" in text and not any(
        x in text for x in ("不写成全市唯一", "不能把候选写成全市唯一", "不把候选写成全市唯一")
    ):
        return True
    return False
CANDIDATE_PHRASE = "南京候选，待市教育局选用公示"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def build_report() -> dict:
    blockers: list[str] = []
    notes = [
        "Candidate-first math maintenance. M0–M6 stay complete; overall_status stays complete.",
        "Adoption issues remain open until a real city catalog notice exists.",
    ]
    volumes: list[dict] = []

    if not PLAN.is_file():
        blockers.append("missing docs/knowledge-atlas/M5数学完成长程计划.md")

    progress = load_json(PROGRESS) if PROGRESS.is_file() else {}
    if progress.get("overall_status") != "complete":
        blockers.append(f"overall_status={progress.get('overall_status')} (expected complete)")
    for mid in ("M0", "M1", "M2", "M3", "M4", "M5", "M6"):
        m = next((x for x in progress.get("milestones") or [] if x.get("id") == mid), None)
        if not m:
            blockers.append(f"progress missing milestone {mid}")
        elif m.get("status") != "complete":
            blockers.append(f"{mid} status={m.get('status')} (must stay complete)")

    profile = load_json(PROFILE) if PROFILE.is_file() else {}
    primary_ma = (profile.get("subjects") or {}).get("MA") or {}
    if primary_ma.get("textbook_family") != "sujiao-mathematics":
        blockers.append("primary MA textbook_family is not sujiao-mathematics")

    other = profile.get("other_stages") or {}
    junior_ma = ((other.get("junior") or {}).get("subjects") or {}).get("MA") or {}
    senior_ma = ((other.get("senior") or {}).get("subjects") or {}).get("MA") or {}

    for label, block, family in (
        ("junior", junior_ma, "sujiao-science-mathematics"),
        ("senior", senior_ma, "sujiao-senior-mathematics"),
    ):
        blob = json.dumps(block, ensure_ascii=False)
        if claims_city_lock(blob):
            blockers.append(f"{label} MA text claims city-locked adoption")
        tf = block.get("textbook_family")
        # W0 may still be null; once family is written it must be provisional candidate.
        if tf is None:
            if block.get("status") not in (
                None,
                "candidate_pending_city_catalog",
                "candidate_provisional",
            ):
                blockers.append(f"{label} MA status={block.get('status')} unexpected while family null")
            if block.get("candidate_family") not in (None, family):
                blockers.append(f"{label} MA candidate_family={block.get('candidate_family')!r}")
            continue
        if tf != family:
            blockers.append(f"{label} MA textbook_family={tf!r} (need {family})")
        if block.get("status") != "candidate_provisional":
            blockers.append(f"{label} MA status={block.get('status')} (need candidate_provisional)")
        note = block.get("note") or ""
        banner = block.get("candidate_banner") or block.get("ui_note") or block.get("label") or ""
        if CANDIDATE_PHRASE not in note and CANDIDATE_PHRASE not in banner:
            blockers.append(f"{label} MA missing candidate UI phrase")

    official = load_json(OFFICIAL) if OFFICIAL.is_file() else {}
    issues = {i.get("id"): i for i in official.get("open_issues") or official.get("issues") or []}
    # official-sources uses top-level list under various keys; also scan whole doc
    raw = OFFICIAL.read_text(encoding="utf-8") if OFFICIAL.is_file() else ""
    for issue_id in ("NJ-JUNIOR-MA-ADOPTION-UNCONFIRMED", "NJ-SENIOR-MA-ADOPTION-UNCONFIRMED"):
        if issue_id not in raw:
            blockers.append(f"missing open issue {issue_id}")
        elif f'"id": "{issue_id}"' in raw or f'"id":"{issue_id}"' in raw:
            # require status open nearby — soft parse via issues list if present
            found = None
            for key in ("open_issues", "issues", "pending_issues"):
                for item in official.get(key) or []:
                    if item.get("id") == issue_id:
                        found = item
                        break
            if found and found.get("status") not in (None, "open"):
                blockers.append(f"{issue_id} status={found.get('status')} (must stay open)")

    editions_doc = load_json(EDITIONS) if EDITIONS.is_file() else {}
    editions = editions_doc.get("editions") or []
    math_stage = [
        e
        for e in editions
        if e.get("subject") == "MA" and e.get("stage") in ("junior", "senior")
    ]
    for ed in math_stage:
        status = ed.get("adoption_status") or ed.get("status_note") or ed.get("version_note") or ""
        blob = json.dumps(ed, ensure_ascii=False)
        if "candidate" not in blob.lower() and "provisional" not in blob.lower() and "候选" not in blob:
            blockers.append(f"math edition {ed.get('id')} missing provisional/candidate mark")
        if claims_city_lock(blob):
            blockers.append(f"math edition {ed.get('id')} claims city-locked adoption")
        if ed.get("stage") == "senior" and ed.get("grade") not in (None,):
            blockers.append(f"senior math edition {ed.get('id')} invents grade={ed.get('grade')}")
        if ed.get("stage") == "junior":
            grade = ed.get("grade")
            if not isinstance(grade, int) or grade < 7 or grade > 9:
                blockers.append(f"junior math edition {ed.get('id')} grade={grade}")

    # Primary atlas must not expose grade>=7 as primary editions
    for ed in editions:
        stage = ed.get("stage")
        grade = ed.get("grade")
        if stage in (None, "primary") and isinstance(grade, int) and grade >= 7 and ed.get("subject") == "MA":
            blockers.append(f"primary-scoped MA edition {ed.get('id')} has grade>={grade}")

    # Chinese mainline still present
    needed_zh = {
        "pep-zh-2024-7a",
        "pep-zh-2024-7b",
        "pep-zh-2024-8a",
        "pep-zh-2024-8b",
        "pep-zh-senior-required-upper",
        "pep-zh-senior-required-lower",
        "pep-zh-senior-selective-upper",
        "pep-zh-senior-selective-middle",
    }
    present = {e.get("id") for e in editions}
    missing_zh = sorted(needed_zh - present)
    if missing_zh:
        blockers.append(f"Chinese mainline editions missing: {missing_zh}")

    for key, name in JUNIOR_SOURCES.items():
        path = SOURCES / name
        if not path.is_file():
            volumes.append({"volume": key, "file": name, "present": False})
            continue
        doc = load_json(path)
        status = doc.get("catalog_status")
        entries = doc.get("entries") or []
        row = {
            "volume": key,
            "file": name,
            "present": True,
            "catalog_status": status,
            "entries": len(entries),
            "edition_id": doc.get("edition_id"),
        }
        volumes.append(row)
        if status == "crosschecked":
            if not entries:
                blockers.append(f"{key} crosschecked but entries empty")
            tocs = doc.get("toc_corroboration") or []
            if len(tocs) < 2:
                blockers.append(f"{key} needs two independent TOCs")
            if doc.get("subject") != "MA" or doc.get("stage") != "junior":
                blockers.append(f"{key} subject/stage wrong")
        elif status == "researching":
            if entries:
                blockers.append(f"{key} researching but entries are not empty")
            if not (doc.get("block_reason") or doc.get("blockers")):
                blockers.append(f"{key} researching without a block reason")
        elif status is not None:
            blockers.append(f"{key} catalog_status={status}")

    senior_rows = []
    for name in SENIOR_SOURCES:
        path = SOURCES / name
        if not path.is_file():
            senior_rows.append({"file": name, "present": False})
            continue
        doc = load_json(path)
        senior_rows.append(
            {
                "file": name,
                "present": True,
                "catalog_status": doc.get("catalog_status"),
                "entries": len(doc.get("entries") or []),
                "grade": doc.get("grade"),
                "module": doc.get("module"),
            }
        )
        if doc.get("grade") not in (None,):
            blockers.append(f"{name} has grade; senior modules must not invent grade")
        if doc.get("catalog_status") == "crosschecked" and not doc.get("entries"):
            blockers.append(f"{name} crosschecked but entries empty")
        if doc.get("catalog_status") == "researching" and doc.get("entries"):
            blockers.append(f"{name} researching but entries are not empty")
        label = doc.get("label") or ""
        if "高一" in label or "高二" in label or "高三" in label:
            blockers.append(f"{name} label invents a senior grade")

    if VUE.is_file():
        vue = VUE.read_text(encoding="utf-8")
        if "candidate_provisional" not in vue and CANDIDATE_PHRASE not in vue and "候选" not in vue:
            notes.append("Vue may rely on curriculum_profile.note for candidate banner")
        if claims_city_lock(vue):
            blockers.append("Vue claims city-locked adoption")

    resume = progress.get("resume") or {}
    gate = "READY" if not blockers else "BLOCKED"
    return {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "gate": gate,
        "blockers": blockers,
        "notes": notes,
        "overall_status": progress.get("overall_status"),
        "resume": resume,
        "math_editions": [
            {
                "id": e.get("id"),
                "stage": e.get("stage"),
                "grade": e.get("grade"),
                "status": e.get("status"),
                "directory_scope": e.get("directory_scope"),
            }
            for e in math_stage
        ],
        "junior_volumes": volumes,
        "senior_modules": senior_rows,
        "profile": {
            "junior_ma": {
                "status": junior_ma.get("status"),
                "textbook_family": junior_ma.get("textbook_family"),
            },
            "senior_ma": {
                "status": senior_ma.get("status"),
                "textbook_family": senior_ma.get("textbook_family"),
            },
            "primary_ma": primary_ma.get("textbook_family"),
        },
        "report_present": REPORT.is_file(),
        "plan_present": PLAN.is_file(),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = build_report()
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"gate={report['gate']} checked_on={report['checked_on']}")
        print(f"overall_status={report['overall_status']}")
        print(f"math_editions={len(report['math_editions'])}")
        for b in report["blockers"]:
            print(f"BLOCKER: {b}")
        for n in report["notes"]:
            print(f"NOTE: {n}")
    return 0 if report["gate"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
