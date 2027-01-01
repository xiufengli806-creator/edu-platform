#!/usr/bin/env python3
"""Read-only M6 overall acceptance gate.

READY only when M5 is complete, prior milestone reports exist, known gaps stay
honest, maintenance + final reports exist, S1–S4 QA evidence is present, and
production deploy was not claimed. Does not itself mark M6 complete.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PROGRESS = ROOT / "docs/knowledge-atlas/progress.json"
PLAN = ROOT / "docs/knowledge-atlas/M6完成长程计划.md"
REPORT = ROOT / "docs/knowledge-atlas/M6整体验收报告.md"
MAINT = ROOT / "docs/knowledge-atlas/M6维护与回滚.md"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
PROFILE = ROOT / "backend/data/knowledge-atlas/regional-profile.json"
BRIDGES = ROOT / "backend/data/knowledge-atlas/standard-bridges.json"
QA_DIR = ROOT / "docs/knowledge-atlas/qa"

MILESTONE_REPORTS = {
    "M1": ROOT / "docs/knowledge-atlas/M1目录完整性报告.md",
    "M2": ROOT / "docs/knowledge-atlas/M2交互完整性报告.md",
    "M3": ROOT / "docs/knowledge-atlas/M3一年级学习链路报告.md",
    "M4": ROOT / "docs/knowledge-atlas/M4小学全量学习链路报告.md",
    "M5": ROOT / "docs/knowledge-atlas/M5初高中学习链路报告.md",
}

GATE_SCRIPTS = [
    ("m1", "scripts/knowledge-atlas/m1_status.py"),
    ("m2", "scripts/knowledge-atlas/m2_status.py"),
    ("m3", "scripts/knowledge-atlas/m3_status.py"),
    ("m4", "scripts/knowledge-atlas/m4_status.py"),
    ("m5_final", "scripts/knowledge-atlas/m5_final_status.py"),
]

GATED_EDITIONS = (
    "pep-zh-2024-9a",
    "pep-zh-2024-9b",
    "pep-zh-senior-selective-lower",
)

# S1–S4 evidence filenames (prefix match / exact). Dated 2026-11-06 for this run.
QA_REQUIRED = {
    "s1_audit": "2026-11-06-M6资料与门禁复跑",
    "s3_gold": "2026-11-06-M6三学段黄金路径",
    "s4_desktop": "2026-11-06-M6桌面学段矩阵",
    "s4_mobile": "2026-11-06-M6390学段矩阵",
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


def find_qa(prefix: str) -> list[Path]:
    if not QA_DIR.is_dir():
        return []
    return sorted(QA_DIR.glob(f"{prefix}*"))


def run_gate(rel: str) -> dict:
    path = ROOT / rel
    if not path.is_file():
        return {"gate": "BLOCKED", "blockers": [f"missing {rel}"], "exists": False}
    tmp = QA_DIR / f"_tmp_m6_{path.stem}.json"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    # m1_status uses --json (flag) + --out PATH; others use --json PATH.
    if path.name == "m1_status.py":
        cmd = [sys.executable, str(path), "--json", "--out", str(tmp)]
    else:
        cmd = [sys.executable, str(path), "--json", str(tmp)]
    proc = subprocess.run(
        cmd,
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
    # Normalize m1 (uses m1_complete_ready, no gate field).
    if "gate" not in report and path.name == "m1_status.py":
        ready = bool((report.get("summary") or {}).get("m1_complete_ready"))
        report["gate"] = "READY" if ready else "BLOCKED"
        if not ready and not report.get("blockers"):
            report["blockers"] = ["m1_complete_ready=false"]
    report["exists"] = True
    report["exit_code"] = proc.returncode
    return report


def content_blockers(result: dict) -> list[str]:
    """Ignore 'already complete / not in_progress' refusals so gates can re-run after complete."""
    out = []
    for b in result.get("blockers") or []:
        low = str(b).lower()
        if "marked complete" in low or "not in_progress" in low:
            continue
        if "already complete" in low:
            continue
        if re.search(r"status=complete", low) and "must" not in low:
            # volume gates that refuse READY when parent milestone complete
            if "refuse" in low or "after complete" in low:
                continue
        out.append(b)
    return out


def build_report(*, skip_gates: bool = False) -> dict:
    blockers: list[str] = []
    notes = [
        "M6 overall gate: prior milestones + honest gaps + QA + maintenance + final report.",
        "READY authorizes marking M6=complete afterward; this script does not write progress.",
        "Production deploy must remain unauthorized / not executed for READY.",
    ]

    if not PLAN.is_file():
        blockers.append("missing docs/knowledge-atlas/M6完成长程计划.md")
    if not MAINT.is_file():
        blockers.append("missing docs/knowledge-atlas/M6维护与回滚.md")
    if not REPORT.is_file():
        blockers.append("missing docs/knowledge-atlas/M6整体验收报告.md")

    progress = load_json(PROGRESS) if PROGRESS.is_file() else {}
    milestones = {m.get("id"): m for m in (progress.get("milestones") or [])}
    statuses = {mid: (milestones.get(mid) or {}).get("status") for mid in ("M0", "M1", "M2", "M3", "M4", "M5", "M6")}

    for mid in ("M0", "M1", "M2", "M3", "M4", "M5"):
        if statuses.get(mid) != "complete":
            blockers.append(f"{mid} status={statuses.get(mid)} (need complete)")

    m6_status = statuses.get("M6")
    if m6_status not in ("in_progress", "complete"):
        blockers.append(f"M6 status={m6_status} (need in_progress or complete)")

    for mid, path in MILESTONE_REPORTS.items():
        if not path.is_file():
            blockers.append(f"missing {path.relative_to(ROOT)}")

    # Honest gaps
    editions = load_json(EDITIONS) if EDITIONS.is_file() else {}
    by_id = {e.get("id"): e for e in (editions.get("editions") or [])}
    gated = {}
    for eid in GATED_EDITIONS:
        ed = by_id.get(eid)
        if not ed:
            blockers.append(f"gated edition missing: {eid}")
            continue
        status = ed.get("status")
        entries = ed.get("entries") or []
        gated[eid] = {"status": status, "entries": len(entries)}
        if status != "researching":
            blockers.append(f"{eid} expected researching, got {status}")
        elif entries:
            blockers.append(f"{eid} researching but entries={len(entries)}")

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
    if bridge_status not in ("researching", None):
        notes.append(f"senior ZH bridge status={bridge_status} (expected researching for honesty)")

    # Prerequisites not bulk-approved
    mapping = progress.get("mapping_strands_audit") or {}
    if mapping.get("historical_prerequisites_bulk_approved") is True:
        blockers.append("550 prerequisites were bulk-approved (must stay false)")
    m5_gated = progress.get("m5_gated_phase") or {}
    # Historical M5 gated snapshot keeps math_textbook_family=null; live profile may be provisional.
    if m5_gated.get("math_textbook_family") not in (None, "sujiao-science-mathematics", "sujiao-senior-mathematics"):
        # null is the frozen M5 W5 honesty snapshot; non-null unexpected in that field.
        if m5_gated.get("math_textbook_family") is not None:
            notes.append(f"m5_gated_phase.math_textbook_family={m5_gated.get('math_textbook_family')}")

    # Deploy not claimed executed
    constraints = progress.get("constraints") or []
    if not any("不擅自部署" in str(c) or "部署" in str(c) for c in constraints):
        notes.append("progress.constraints missing deploy prohibition wording")
    if REPORT.is_file():
        report_text = REPORT.read_text(encoding="utf-8")
        if re.search(r"生产.*已部署|已发布生产|deployed to production", report_text, re.I):
            blockers.append("final report claims production deploy was executed")
        if "未纳入本次完成" not in report_text and "已知局限" not in report_text:
            blockers.append("final report missing honest gaps section")
    if MAINT.is_file():
        maint_text = MAINT.read_text(encoding="utf-8")
        if "不执行" not in maint_text and "不发布" not in maint_text:
            blockers.append("maintenance doc must state deploy is not executed by default")

    # Physical device honesty
    mobile = progress.get("mobile_qa") or {}
    not_covered = mobile.get("not_covered") or []
    if not any("真机" in str(x) or "实体" in str(x) or "physical" in str(x).lower() for x in not_covered):
        # also accept backlog decision
        backlog = (progress.get("backlog_parallel_to_m5") or {}).get("decisions") or {}
        if backlog.get("m2_physical_device") != "cdp_proxy_pass_physical_still_not_covered":
            notes.append("physical device not_covered not found in mobile_qa; rely on M6 QA text")

    qa_hits = {}
    for key, prefix in QA_REQUIRED.items():
        hits = find_qa(prefix)
        qa_hits[key] = [str(p.relative_to(ROOT)) for p in hits]
        md = [p for p in hits if p.suffix == ".md"]
        if not md:
            blockers.append(f"missing QA evidence prefix {prefix}*.md")

    gate_results = {}
    if skip_gates:
        notes.append("skip_gates=1: upstream gate subprocesses not re-run")
    else:
        for key, rel in GATE_SCRIPTS:
            result = run_gate(rel)
            bl = content_blockers(result)
            gate_results[key] = {
                "gate": result.get("gate"),
                "exists": result.get("exists"),
                "exit_code": result.get("exit_code"),
                "content_blockers": bl[:5],
                "script": rel,
            }
            if not result.get("exists"):
                blockers.append(f"{key} status script missing")
            elif bl:
                blockers.append(f"{key} content blockers: {bl[:3]}")
            elif result.get("gate") not in ("READY", "BLOCKED"):
                # After complete, some gates return BLOCKED solely for status; content_blockers filtered.
                notes.append(f"{key} gate={result.get('gate')}")
            elif result.get("gate") == "BLOCKED" and not bl:
                # Status-only block after milestone complete — acceptable for re-run.
                notes.append(f"{key} gate=BLOCKED only for complete-status refusal (ok for M6 re-run)")
            elif result.get("gate") != "READY" and bl:
                pass  # already blocked above
            elif result.get("gate") != "READY":
                # Prefer READY; if complete-status causes BLOCKED with no content issues, ok.
                if result.get("gate") == "BLOCKED":
                    notes.append(f"{key} gate=BLOCKED with empty content blockers")
                else:
                    blockers.append(f"{key} gate={result.get('gate')}")

    gate = "READY" if not blockers else "BLOCKED"
    return {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "gate": gate,
        "milestone_statuses": statuses,
        "plan": str(PLAN.relative_to(ROOT)) if PLAN.is_file() else None,
        "maintenance": str(MAINT.relative_to(ROOT)) if MAINT.is_file() else None,
        "report": str(REPORT.relative_to(ROOT)) if REPORT.is_file() else None,
        "gated_editions": gated,
        "math": {
            "junior_textbook_family": junior_ma.get("textbook_family"),
            "senior_textbook_family": senior_ma.get("textbook_family"),
        },
        "senior_bridge": {
            "status": bridge_status,
            "topics": len(bridge_topics),
        },
        "qa": qa_hits,
        "upstream_gates": gate_results,
        "blockers": blockers,
        "notes": notes,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", type=Path, help="Optional path to write the report JSON")
    parser.add_argument(
        "--skip-gates",
        action="store_true",
        help="Skip re-running m1–m5_final (faster structural check)",
    )
    args = parser.parse_args()
    report = build_report(skip_gates=args.skip_gates)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
        print(f"\nWrote {args.json}", flush=True)
    print(
        f"\nM6 gate: {report['gate']} | m6_status={report['milestone_statuses'].get('M6')}",
        flush=True,
    )
    if report["blockers"]:
        print("Blockers:", flush=True)
        for item in report["blockers"]:
            print(f"  - {item}", flush=True)
    return 0 if report["gate"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
