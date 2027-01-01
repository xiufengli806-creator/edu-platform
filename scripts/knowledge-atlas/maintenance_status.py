#!/usr/bin/env python3
"""Read-only gate for maintenance-period closure tracks.

READY when every gated track has a terminal state (learnable or honest
researching/blocked + QA), overall_status/M0–M6 stay complete, math is not
falsely city-locked, and the closure report exists once W8 lands.
Does not deploy and does not reopen M0–M6.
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
PLAN = ROOT / "docs/knowledge-atlas/维护期收口长程计划.md"
REPORT = ROOT / "docs/knowledge-atlas/维护期收口报告.md"
SOURCES = ROOT / "docs/knowledge-atlas/sources"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
PROFILE = ROOT / "backend/data/knowledge-atlas/regional-profile.json"
OFFICIAL = ROOT / "docs/knowledge-atlas/official-sources.json"
BRIDGES = ROOT / "backend/data/knowledge-atlas/standard-bridges.json"
REVIEWS = ROOT / "backend/data/knowledge-atlas/reviews.json"
QA_DIR = ROOT / "docs/knowledge-atlas/qa"
BACKLOG = ROOT / "docs/knowledge-atlas/qa/2026-11-06-非阻塞积压台账.json"
MAINT = ROOT / "docs/knowledge-atlas/M6维护与回滚.md"

AFFIRMATIVE_LOCK = re.compile(
    r"(南京数学版本已锁定|全市已锁定采用|全市已锁定(?!采用说明)|已锁定采用|南京现行已锁定)"
)

MATH_9 = {
    "9a": "sujiao-science-ma-2024-9a-directory.json",
    "9b": "sujiao-science-ma-2024-9b-directory.json",
}
ZH_GATED = {
    "9a": "pep-zh-2024-9a-directory.json",
    "9b": "pep-zh-2024-9b-directory.json",
    "selective_lower": "pep-zh-senior-selective-lower-directory.json",
}


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def claims_city_lock(text: str) -> bool:
    if AFFIRMATIVE_LOCK.search(text):
        return True
    if "全市唯一版本" in text and not any(
        x in text
        for x in ("不写成全市唯一", "不能把候选写成全市唯一", "不把候选写成全市唯一")
    ):
        return True
    return False


def _source_terminal(doc: dict, label: str, blockers: list[str], tracks: dict) -> None:
    status = doc.get("catalog_status")
    entries = doc.get("entries") or []
    row = {
        "catalog_status": status,
        "entries": len(entries),
        "edition_id": doc.get("edition_id"),
    }
    tracks[label] = row
    if status == "crosschecked":
        if not entries:
            blockers.append(f"{label} crosschecked but entries empty")
        tocs = doc.get("toc_corroboration") or []
        if len(tocs) < 2:
            blockers.append(f"{label} crosschecked needs two independent TOCs")
    elif status == "researching":
        if entries:
            blockers.append(f"{label} researching but entries are not empty")
        if not (doc.get("block_reason") or doc.get("blockers")):
            blockers.append(f"{label} researching without a block reason")
    else:
        blockers.append(f"{label} catalog_status={status}")


def build_report() -> dict:
    blockers: list[str] = []
    notes: list[str] = [
        "Maintenance closure. M0–M6 and overall_status must stay complete.",
        "Honest researching/blocked is a valid terminal state for gated tracks.",
        "Do not deploy production from this gate.",
    ]
    tracks: dict = {}

    if not PLAN.is_file():
        blockers.append("missing docs/knowledge-atlas/维护期收口长程计划.md")

    progress = load_json(PROGRESS) if PROGRESS.is_file() else {}
    if progress.get("overall_status") != "complete":
        blockers.append(f"overall_status={progress.get('overall_status')} (expected complete)")
    for mid in ("M0", "M1", "M2", "M3", "M4", "M5", "M6"):
        m = next((x for x in progress.get("milestones") or [] if x.get("id") == mid), None)
        if not m:
            blockers.append(f"progress missing milestone {mid}")
        elif m.get("status") != "complete":
            blockers.append(f"{mid} status={m.get('status')} (must stay complete)")

    # W1 math 9a/9b
    for key, name in MATH_9.items():
        path = SOURCES / name
        if not path.is_file():
            blockers.append(f"missing math source {name}")
            tracks[f"ma_{key}"] = {"present": False}
            continue
        _source_terminal(load_json(path), f"ma_{key}", blockers, tracks)

    # W2 Chinese gated volumes
    for key, name in ZH_GATED.items():
        path = SOURCES / name
        if not path.is_file():
            blockers.append(f"missing zh source {name}")
            tracks[f"zh_{key}"] = {"present": False}
            continue
        _source_terminal(load_json(path), f"zh_{key}", blockers, tracks)

    # W3 senior bridge
    bridges = load_json(BRIDGES) if BRIDGES.is_file() else {}
    senior = bridges.get("senior") or {}
    zh_bridge = ((senior.get("bridges") or {}).get("ZH")) or {}
    ma_bridge = ((senior.get("bridges") or {}).get("MA")) or {}
    for label, block in (("zh_bridge", zh_bridge), ("ma_bridge", ma_bridge)):
        status = block.get("status") or senior.get("status")
        topics = block.get("topics")
        if topics is None:
            topics = senior.get("topics")
        topics = topics or []
        tracks[label] = {"status": status, "topics": len(topics)}
        if status == "available" or status == "selected_standard_themes":
            if not topics:
                blockers.append(f"{label} marked available but topics empty")
            for t in topics:
                if not (t.get("pdf_page") or t.get("printed_page")):
                    blockers.append(f"{label} topic missing page citation")
        elif status == "researching":
            if topics:
                blockers.append(f"{label} researching but topics not empty")
        else:
            blockers.append(f"{label} status={status}")

    # W4 math adoption provisional
    profile = load_json(PROFILE) if PROFILE.is_file() else {}
    other = profile.get("other_stages") or {}
    junior_ma = ((other.get("junior") or {}).get("subjects") or {}).get("MA") or {}
    senior_ma = ((other.get("senior") or {}).get("subjects") or {}).get("MA") or {}
    for label, block in (("junior_ma", junior_ma), ("senior_ma", senior_ma)):
        blob = json.dumps(block, ensure_ascii=False)
        if claims_city_lock(blob):
            blockers.append(f"{label} claims city-locked adoption")
        status = block.get("status")
        tf = block.get("textbook_family")
        tracks[label] = {"status": status, "textbook_family": tf}
        if tf and status not in ("candidate_provisional", "adoption_confirmed"):
            blockers.append(f"{label} status={status} unexpected with textbook_family set")
        if status == "candidate_provisional":
            if "南京候选，待市教育局选用公示" not in blob and "candidate_provisional" not in blob:
                blockers.append(f"{label} missing candidate phrase")

    official_raw = OFFICIAL.read_text(encoding="utf-8") if OFFICIAL.is_file() else ""
    for issue_id in ("NJ-JUNIOR-MA-ADOPTION-UNCONFIRMED", "NJ-SENIOR-MA-ADOPTION-UNCONFIRMED"):
        if issue_id not in official_raw:
            blockers.append(f"missing open issue {issue_id}")

    # W5 primary C/D honesty
    editions_doc = load_json(EDITIONS) if EDITIONS.is_file() else {}
    editions = {e.get("id"): e for e in (editions_doc.get("editions") or [])}
    c_keep = []
    d_keep = []
    for eid, ed in editions.items():
        tier = ed.get("verification_tier") or ed.get("tier")
        scope = ed.get("directory_scope")
        # C-layer Sujiao outlines use unit_outline (historical M1 tier C)
        if eid.startswith("sujiao-ma-2024") and (
            tier == "C" or scope == "unit_outline" or str(eid).endswith("-outline")
        ):
            c_keep.append(eid)
        if eid in ("pep-zh-2024-4b", "pep-zh-2024-5b", "pep-zh-2024-6b"):
            d_keep.append(eid)
            status = ed.get("catalog_status") or ed.get("status")
            if status not in (None, "researching", "directory_pending"):
                if status not in ("researching",):
                    notes.append(f"{eid} status={status} (expected researching/D unless upgraded)")
            entries = ed.get("entries") or []
            if (tier == "D" or status == "researching") and entries:
                blockers.append(f"{eid} D/researching must not invent entries")
    tracks["primary_sujiao_C"] = {"count": len(c_keep), "ids": c_keep[:12]}
    tracks["primary_pep_D"] = {"count": len(d_keep), "ids": d_keep}
    if BACKLOG.is_file():
        tracks["backlog_ledger"] = "present"
    else:
        notes.append("primary backlog ledger missing; W5 should refresh it")

    # W6 limited prereq — forbid bulk claim; require reviews audit path exists
    reviews = load_json(REVIEWS) if REVIEWS.is_file() else {}
    relations = reviews.get("relations") or []
    approved = [r for r in relations if r.get("review_status") == "approved"]
    missing_sha = [
        r
        for r in approved
        if not r.get("evidence_files")
        or any(not f.get("sha256") for f in (r.get("evidence_files") or []))
    ]
    if missing_sha:
        blockers.append(f"{len(missing_sha)} approved relations missing evidence sha")
    tracks["relations"] = {
        "total": len(relations),
        "approved": len(approved),
        "candidate": sum(1 for r in relations if r.get("review_status") == "candidate"),
    }
    if progress.get("baseline_totals", {}).get("existing_prerequisites_to_audit") == 550:
        notes.append("550 historical AI prerequisites remain inventory-only (no bulk approve)")

    # W7 device / rollback checklist presence
    if not MAINT.is_file():
        blockers.append("missing M6维护与回滚.md")
    else:
        maint_text = MAINT.read_text(encoding="utf-8")
        if "生产发布默认不执行" not in maint_text and "不执行" not in maint_text:
            notes.append("rollback doc should keep non-deploy default language")
    mobile = progress.get("mobile_qa") or {}
    desktop = progress.get("desktop_qa") or {}
    tracks["device"] = {
        "mobile_status": mobile.get("status"),
        "mobile_not_covered": mobile.get("not_covered") or [],
        "desktop_status": desktop.get("status"),
        "desktop_not_covered": desktop.get("not_covered") or [],
    }

    # Per-wave QA presence (dated 2026-11-07 maintenance run preferred)
    qa_needed = {
        "w1_ma9a": "苏科数学9年级上册目录",
        "w1_ma9b": "苏科数学9年级下册目录",
        "w2_zh": "语文九",  # soft
        "w4_adoption": "数学选用公示校核",
    }
    qa_hits = {}
    if QA_DIR.is_dir():
        names = [p.name for p in QA_DIR.iterdir()]
        for key, needle in qa_needed.items():
            qa_hits[key] = any(needle in n for n in names)
    tracks["qa"] = qa_hits

    resume = progress.get("resume") or {}
    wave = resume.get("wave") or ""
    report_needed = wave in ("mnt-w8-done", "maintenance_standby", "W8_done") or (
        isinstance(wave, str) and ("w8" in wave.lower() or "standby" in wave.lower())
    )
    if report_needed and not REPORT.is_file():
        blockers.append("missing 维护期收口报告.md for W8/standby")
    tracks["report_present"] = REPORT.is_file()
    tracks["plan_present"] = PLAN.is_file()

    # Terminal coverage: each gated track must be researching or crosschecked
    for key in ("ma_9a", "ma_9b", "zh_9a", "zh_9b", "zh_selective_lower"):
        row = tracks.get(key) or {}
        if row.get("present") is False:
            continue
        if row.get("catalog_status") not in ("researching", "crosschecked"):
            blockers.append(f"{key} lacks terminal catalog_status")

    gate = "READY" if not blockers else "BLOCKED"
    # During W0–W7, READY means tracks have honest terminals + no regressions;
    # report may still be absent until W8.
    return {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "gate": gate,
        "blockers": blockers,
        "notes": notes,
        "overall_status": progress.get("overall_status"),
        "resume": resume,
        "tracks": tracks,
        "deployed": False,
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
        for b in report["blockers"]:
            print(f"BLOCKER: {b}")
        for n in report["notes"]:
            print(f"NOTE: {n}")
    return 0 if report["gate"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
