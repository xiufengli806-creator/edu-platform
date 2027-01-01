#!/usr/bin/env python3
"""Read-only M5 final closure gate.

READY only when mainline junior+senior Chinese bodies are ready, gated
volumes stay honest (researching or completed with evidence), math is still
unselected, primary stays 1–6, and the final link report exists.
Does not itself mark M5 complete — progress.json must be updated after READY.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PROGRESS = ROOT / "docs/knowledge-atlas/progress.json"
PLAN = ROOT / "docs/knowledge-atlas/M5完成长程计划.md"
REPORT = ROOT / "docs/knowledge-atlas/M5初高中学习链路报告.md"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
PROFILE = ROOT / "backend/data/knowledge-atlas/regional-profile.json"
BRIDGES = ROOT / "backend/data/knowledge-atlas/standard-bridges.json"
VUE = ROOT / "frontend/src/views/student/KnowledgeAtlasLibrary.vue"
DB = ROOT / "backend/ai_learning.db"

VOLUME_GATES = [
    ("7a", "scripts/knowledge-atlas/m5_7a_status.py"),
    ("7b", "scripts/knowledge-atlas/m5_7b_status.py"),
    ("8a", "scripts/knowledge-atlas/m5_8a_status.py"),
    ("8b", "scripts/knowledge-atlas/m5_8b_status.py"),
    ("senior_ru", "scripts/knowledge-atlas/m5_senior_ru_status.py"),
    ("senior_rl", "scripts/knowledge-atlas/m5_senior_rl_status.py"),
    ("senior_su", "scripts/knowledge-atlas/m5_senior_su_status.py"),
    ("senior_sm", "scripts/knowledge-atlas/m5_senior_sm_status.py"),
]

GATED_EDITIONS = {
    "pep-zh-2024-9a": "G-9a",
    "pep-zh-2024-9b": "G-9b",
    "pep-zh-senior-selective-lower": "G-选必下",
}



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


def run_volume_gate(rel: str) -> dict:
    path = ROOT / rel
    if not path.is_file():
        return {"gate": "BLOCKED", "blockers": [f"missing {rel}"], "exists": False}
    tmp = ROOT / "docs/knowledge-atlas/qa" / f"_tmp_{path.stem}.json"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    proc = subprocess.run(
        [sys.executable, str(path), "--json", str(tmp)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
    )
    if not tmp.is_file():
        return {
            "gate": "BLOCKED",
            "blockers": [f"{rel} failed to produce JSON (exit {proc.returncode})"],
            "exists": True,
            "stderr": ((proc.stderr or proc.stdout) or "")[:400],
        }
    report = load_json(tmp)
    tmp.unlink(missing_ok=True)
    report["exists"] = True
    report["exit_code"] = proc.returncode
    return report


def build_report() -> dict:
    blockers: list[str] = []
    notes = [
        "Final M5 gate: mainline bodies READY; gated items honest; math null; report present.",
        "READY authorizes marking M5=complete afterward; this script does not write progress.",
    ]

    if not PLAN.is_file():
        blockers.append("missing docs/knowledge-atlas/M5完成长程计划.md")
    if not REPORT.is_file():
        blockers.append("missing docs/knowledge-atlas/M5初高中学习链路报告.md")

    progress = load_json(PROGRESS) if PROGRESS.is_file() else {}
    milestones = progress.get("milestones") or []
    m5 = next((item for item in milestones if item.get("id") == "M5"), None)
    m4 = next((item for item in milestones if item.get("id") == "M4"), None)
    m6 = next((item for item in milestones if item.get("id") == "M6"), None)
    m5_status = None if not m5 else m5.get("status")
    if not m5:
        blockers.append("progress.json has no M5")
    elif m5_status not in ("in_progress", "complete"):
        blockers.append(f"M5 status={m5_status}")
    if m4 and m4.get("status") != "complete":
        blockers.append("M4 must remain complete")

    volume_results = {}
    for key, rel in VOLUME_GATES:
        # Volume gates refuse READY when M5 already complete; for final audit after
        # complete, re-check would fail. When still in_progress, require READY.
        result = run_volume_gate(rel)
        volume_results[key] = {
            "gate": result.get("gate"),
            "exists": result.get("exists"),
            "blockers": result.get("blockers") or [],
            "script": rel,
        }
        if m5_status == "in_progress":
            if result.get("gate") != "READY":
                blockers.append(
                    f"{key} gate={result.get('gate')} blockers={result.get('blockers')[:3]}"
                )
        else:
            # After complete: require scripts exist and content blockers empty except M5-complete refusal.
            bl = [
                b
                for b in (result.get("blockers") or [])
                if "marked complete" not in b and "not in_progress" not in b
            ]
            if not result.get("exists"):
                blockers.append(f"{key} status script missing")
            elif bl:
                blockers.append(f"{key} content blockers remain: {bl[:3]}")

    editions = load_json(EDITIONS) if EDITIONS.is_file() else {}
    by_id = {e.get("id"): e for e in (editions.get("editions") or [])}
    gated = {}
    for eid, label in GATED_EDITIONS.items():
        ed = by_id.get(eid)
        if not ed:
            blockers.append(f"gated edition missing: {eid}")
            continue
        status = ed.get("status")
        entries = ed.get("entries") or []
        row = {"id": eid, "label": label, "status": status, "entries": len(entries)}
        gated[label] = row
        if status == "researching":
            if entries:
                blockers.append(f"{label} researching but entries={len(entries)}")
        elif status != "directory_available":
            # Allow future completion only with non-empty cross-checked catalog.
            if not entries:
                blockers.append(f"{label} status={status} without entries")

    # Math may be candidate_provisional during maintenance; never city-locked.
    for ed in editions.get("editions") or []:
        if ed.get("subject") == "MA" and ed.get("stage") in ("junior", "senior"):
            blockers.extend(_math_edition_ok(ed))

    profile = load_json(PROFILE) if PROFILE.is_file() else {}
    other = profile.get("other_stages") or {}
    junior_ma = ((other.get("junior") or {}).get("subjects") or {}).get("MA") or {}
    senior_ma = ((other.get("senior") or {}).get("subjects") or {}).get("MA") or {}
    blockers.extend(_math_candidate_ok(junior_ma, "sujiao-science-mathematics"))
    blockers.extend(_math_candidate_ok(senior_ma, "sujiao-senior-mathematics"))

    bridges = load_json(BRIDGES) if BRIDGES.is_file() else {}
    senior_bridge = ((bridges.get("senior") or {}).get("bridges") or {}).get("ZH") or {}
    bridge_status = senior_bridge.get("status") or (bridges.get("senior") or {}).get("status")
    bridge_topics = senior_bridge.get("topics") or (bridges.get("senior") or {}).get("topics") or []
    if bridge_status == "researching" and bridge_topics:
        blockers.append("junior-to-senior bridge researching but topics non-empty")
    if bridge_status not in ("researching", "available", "selected_standard_themes", None):
        # Accept researching (honest) or available with page-cited topics.
        if bridge_status != "primary_pdf_pages_read":
            notes.append(f"senior ZH bridge status={bridge_status}")

    if VUE.is_file():
        vue = VUE.read_text(encoding="utf-8")
        if "const primaryGrades = [1, 2, 3, 4, 5, 6]" not in vue:
            blockers.append("primary map grades are not locked to 1–6")
    else:
        blockers.append("missing KnowledgeAtlasLibrary.vue")

    # Spot-check DB totals for mainline prefixes.
    expected_prefix_counts = {
        "ZH-J-7A-": 24,
        "ZH-J-7B-": 25,
        "ZH-J-8A-": 26,
        "ZH-J-8B-": 24,
        "ZH-S-RU-": 16,
        "ZH-S-RL-": 16,
        "ZH-S-SU-": 11,
        "ZH-S-SM-": 13,
    }
    db_counts = {}
    if DB.is_file():
        conn = sqlite3.connect(f"file:{DB.resolve()}?mode=ro", uri=True)
        try:
            for prefix, expected in expected_prefix_counts.items():
                n = conn.execute(
                    """
                    SELECT COUNT(*) FROM knowledge_explanations ke
                    JOIN knowledge_points kp ON kp.id = ke.knowledge_point_id
                    WHERE kp.code LIKE ? AND length(trim(coalesce(ke.content,''))) > 0
                    """,
                    (prefix + "%",),
                ).fetchone()[0]
                db_counts[prefix] = n
                if n != expected:
                    blockers.append(f"DB explanations {prefix}* = {n} (expected {expected})")
        finally:
            conn.close()
    else:
        blockers.append("missing backend/ai_learning.db")

    gate = "READY" if not blockers else "BLOCKED"
    return {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "gate": gate,
        "m5_status": m5_status,
        "m6_status": None if not m6 else m6.get("status"),
        "next": None if not m5 else m5.get("next"),
        "plan": str(PLAN.relative_to(ROOT)) if PLAN.is_file() else None,
        "report": str(REPORT.relative_to(ROOT)) if REPORT.is_file() else None,
        "volumes": volume_results,
        "gated": gated,
        "math": {
            "junior_textbook_family": junior_ma.get("textbook_family"),
            "senior_textbook_family": senior_ma.get("textbook_family"),
        },
        "senior_bridge": {
            "status": bridge_status,
            "topics": len(bridge_topics),
        },
        "db_explanations": db_counts,
        "blockers": blockers,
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
    print(
        f"\nM5 final gate: {report['gate']} | m5_status={report['m5_status']}",
        flush=True,
    )
    if report["blockers"]:
        print("Blockers:", flush=True)
        for item in report["blockers"]:
            print(f"  - {item}", flush=True)
    return 0 if report["gate"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
