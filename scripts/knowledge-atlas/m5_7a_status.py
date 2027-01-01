#!/usr/bin/env python3
"""Read-only M5 七上 body/practice gate.

Covers ZH-J-7A-L01..L24 only. Does not mark M5 complete.
Existence of explanations or basic questions ≠ body_ok / practice_ok
until dispositions record an explicit reviewed conclusion.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PROGRESS = ROOT / "docs/knowledge-atlas/progress.json"
PLAN = ROOT / "docs/knowledge-atlas/M5七上正文计划.md"
REPORT = ROOT / "docs/knowledge-atlas/M5七上正文报告.md"
DISPOSITIONS = ROOT / "docs/knowledge-atlas/kp/pep-zh-2024-7a-content-dispositions.json"
POINTS = ROOT / "docs/knowledge-atlas/kp/pep-zh-2024-7a-points.json"
BODIES = ROOT / "docs/knowledge-explanations/02-content/zh/七年级/上"
PRACTICE = ROOT / "docs/knowledge-atlas/practice/zh-7a-basic.json"
RECEIPT = ROOT / "docs/knowledge-atlas/practice/zh-7a-basic-receipt.json"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
REVIEWS = ROOT / "backend/data/knowledge-atlas/reviews.json"
DB = ROOT / "backend/ai_learning.db"
E2E_MD = ROOT / "docs/knowledge-atlas/qa/2026-11-06-M5七上黄金E2E.md"
PROFILE = ROOT / "backend/data/knowledge-atlas/regional-profile.json"
VUE = ROOT / "frontend/src/views/student/KnowledgeAtlasLibrary.vue"

EXPECTED = 24
PREFIX = "ZH-J-7A-"
EDITION_ID = "pep-zh-2024-7a"
BODY_RESOLVED = frozenset({"body_ok", "body_reuse_scoped", "conflict_parked", "blocked"})
PRACTICE_RESOLVED = frozenset(
    {"practice_ok", "not_assessable", "conflict_parked", "blocked"}
)
# Binding fingerprint snapshot from KP-ingest phase (code/name/level/unit only).
EXPECTED_BINDING_FP = (
    "affe4724300b05f2e2ca5a5e2140b2cf28715f051dbba7b402b6c501228858e6"
)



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


def norm_status(value):
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    return value


def binding_fingerprint(edition: dict) -> str:
    binds = []
    for entry in edition.get("entries") or []:
        binding = entry.get("binding")
        if not binding:
            continue
        binds.append(
            {
                "code": binding.get("code"),
                "name": binding.get("name"),
                "level": binding.get("level"),
                "unit": binding.get("unit"),
            }
        )
    binds.sort(key=lambda row: row["code"] or "")
    return hashlib.sha256(
        json.dumps(binds, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()


def md_kp_codes() -> set[str]:
    found: set[str] = set()
    if not BODIES.is_dir():
        return found
    for path in BODIES.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines()[:40]:
            if line.startswith("kp_code:"):
                code = line.split(":", 1)[1].split("#", 1)[0].strip()
                if code:
                    found.add(code)
                break
    return found


def build_report() -> dict:
    blockers: list[str] = []
    notes = [
        "七上正文门禁：24 课 body_ok + practice_ok/not_assessable；binding 指纹不变；无数学入库。",
        "READY 不是 M5=complete。下一步另开七下正文计划。",
        "Structural existence must not invent body_ok/practice_ok.",
    ]

    if not PLAN.is_file():
        blockers.append("missing docs/knowledge-atlas/M5七上正文计划.md")

    progress = load_json(PROGRESS) if PROGRESS.is_file() else {}
    milestones = progress.get("milestones") or []
    m5 = next((item for item in milestones if item.get("id") == "M5"), None)
    m4 = next((item for item in milestones if item.get("id") == "M4"), None)
    m5_status = None if not m5 else m5.get("status")
    if not m5:
        blockers.append("progress.json has no M5")
    elif m5_status == "complete":
        blockers.append("M5 is marked complete; this gate must leave it in_progress")
    elif m5_status != "in_progress":
        blockers.append(f"M5 status={m5_status} (expected in_progress)")
    if m4 and m4.get("status") != "complete":
        blockers.append("M4 must remain complete (do not rewrite M4)")

    points_doc = load_json(POINTS) if POINTS.is_file() else {}
    point_codes = [p["code"] for p in (points_doc.get("points") or [])]
    if len(point_codes) != EXPECTED or any(not c.startswith(PREFIX) for c in point_codes):
        blockers.append(f"ledger points={len(point_codes)} (expected {EXPECTED} {PREFIX}*)")

    dispositions = load_json(DISPOSITIONS) if DISPOSITIONS.is_file() else {}
    entries = dispositions.get("entries") or []
    if not DISPOSITIONS.is_file():
        blockers.append("missing pep-zh-2024-7a-content-dispositions.json")
    elif len(entries) != EXPECTED:
        blockers.append(f"dispositions entries={len(entries)} (expected {EXPECTED})")

    disp_by_code = {e.get("code"): e for e in entries}
    body_counts: Counter[str] = Counter()
    practice_counts: Counter[str] = Counter()
    body_unresolved = 0
    practice_unresolved = 0
    for code in point_codes:
        entry = disp_by_code.get(code)
        if not entry:
            blockers.append(f"disposition missing for {code}")
            continue
        body = norm_status(entry.get("body_status"))
        practice = norm_status(entry.get("practice_status"))
        body_counts[str(body)] += 1
        practice_counts[str(practice)] += 1
        if body not in BODY_RESOLVED:
            body_unresolved += 1
        if practice not in PRACTICE_RESOLVED:
            practice_unresolved += 1

    md_codes = md_kp_codes()
    missing_md = [c for c in point_codes if c not in md_codes]
    if missing_md:
        blockers.append(f"missing body md for {len(missing_md)} codes")

    practice_ok_count = 0
    practice_questions = 0
    if PRACTICE.is_file():
        batch = load_json(PRACTICE)
        qs = batch.get("questions") or []
        practice_questions = len(qs)
        covered = {q.get("kp_code") for q in qs}
        if batch.get("scope") != "local_only":
            blockers.append("zh-7a-basic scope must be local_only")
        if practice_questions != 48:
            blockers.append(f"practice questions={practice_questions} (expected 48)")
        missing_q = [c for c in point_codes if c not in covered]
        if missing_q:
            blockers.append(f"practice missing {len(missing_q)} codes")
        for q in qs:
            for ref in q.get("source_refs") or []:
                if not (ROOT / ref).is_file():
                    blockers.append(f"practice source_ref missing: {ref}")
                    break
    else:
        blockers.append("missing docs/knowledge-atlas/practice/zh-7a-basic.json")

    db_explanations = 0
    db_practice_links = 0
    if DB.is_file():
        conn = sqlite3.connect(f"file:{DB.resolve()}?mode=ro", uri=True)
        try:
            db_explanations = conn.execute(
                """
                SELECT COUNT(*) FROM knowledge_explanations ke
                JOIN knowledge_points kp ON kp.id = ke.knowledge_point_id
                WHERE kp.code LIKE 'ZH-J-7A-%'
                  AND length(trim(coalesce(ke.content,''))) > 0
                """
            ).fetchone()[0]
            db_practice_links = conn.execute(
                """
                SELECT COUNT(DISTINCT kp.code) FROM question_knowledge_points qkp
                JOIN knowledge_points kp ON kp.id = qkp.knowledge_point_id
                JOIN questions q ON q.id = qkp.question_id
                WHERE kp.code LIKE 'ZH-J-7A-%' AND q.status='active'
                """
            ).fetchone()[0]
        finally:
            conn.close()
    else:
        blockers.append("missing backend/ai_learning.db")

    if body_counts.get("body_ok", 0) == EXPECTED and db_explanations != EXPECTED:
        blockers.append(
            f"body_ok={body_counts.get('body_ok')} but DB explanations={db_explanations}"
        )
    if practice_counts.get("practice_ok", 0) and db_practice_links < practice_counts.get(
        "practice_ok", 0
    ):
        blockers.append(
            f"practice_ok={practice_counts.get('practice_ok')} but DB covered codes={db_practice_links}"
        )

    editions = load_json(EDITIONS) if EDITIONS.is_file() else {}
    edition = next(
        (e for e in (editions.get("editions") or []) if e.get("id") == EDITION_ID),
        None,
    )
    binding_fp = None
    unbound_nontext = 0
    reviewed_texts = 0
    if not edition:
        blockers.append(f"{EDITION_ID} missing from editions.json")
    else:
        binding_fp = binding_fingerprint(edition)
        if binding_fp != EXPECTED_BINDING_FP:
            blockers.append("pep-zh-2024-7a binding fingerprint changed")
        for entry in edition.get("entries") or []:
            if entry.get("kind") == "text" and entry.get("lesson_number"):
                if not entry.get("binding"):
                    blockers.append(f"{entry.get('id')} text lost binding")
                elif entry.get("content_review") in (
                    "reviewed",
                    "method_guidance_reviewed",
                    "partial_verified",
                ):
                    reviewed_texts += 1
            else:
                if entry.get("binding") is not None:
                    blockers.append(f"{entry.get('id')} non-text became bound")
                else:
                    unbound_nontext += 1

    reviews = load_json(REVIEWS) if REVIEWS.is_file() else {}
    node_reviews = reviews.get("node_reviews") or {}
    review_hits = sum(1 for c in point_codes if c in node_reviews and node_reviews[c].get("content_sha256"))

    # Math must not be ingested for junior/senior.
    for ed in editions.get("editions") or []:
        if ed.get("subject") == "MA" and ed.get("stage") in ("junior", "senior"):
            blockers.extend(_math_edition_ok(ed))

    profile = load_json(PROFILE) if PROFILE.is_file() else {}
    other = profile.get("other_stages") or {}
    junior_ma = ((other.get("junior") or {}).get("subjects") or {}).get("MA") or {}
    blockers.extend(_math_candidate_ok(junior_ma, "sujiao-science-mathematics"))

    if VUE.is_file():
        vue = VUE.read_text(encoding="utf-8")
        if "const primaryGrades = [1, 2, 3, 4, 5, 6]" not in vue:
            blockers.append("primary map grades are not locked to 1–6")
    else:
        blockers.append("missing KnowledgeAtlasLibrary.vue")

    e2e_pass = False
    if E2E_MD.is_file():
        text = E2E_MD.read_text(encoding="utf-8").lower()
        e2e_pass = "整体：**pass**" in E2E_MD.read_text(encoding="utf-8") or (
            "整体: pass" in text or "result**: pass" in text or "| **pass**" in E2E_MD.read_text(encoding="utf-8")
        )
        # Prefer explicit status field in companion JSON if present.
        e2e_json = E2E_MD.with_suffix(".json")
        if e2e_json.is_file():
            blob = load_json(e2e_json)
            status = blob.get("status") or (blob.get("result") if isinstance(blob.get("result"), str) else None)
            if isinstance(blob.get("paths"), dict):
                statuses = []
                for path in blob["paths"].values():
                    if isinstance(path, dict):
                        statuses.append(path.get("status") or path.get("result"))
                if statuses:
                    e2e_pass = all(
                        str(s).lower() in ("pass", "passed", "ok") for s in statuses if s is not None
                    )
            elif status:
                e2e_pass = str(status).lower() in ("pass", "passed", "ok")
    else:
        blockers.append("missing qa/2026-11-06-M5七上黄金E2E.md")

    if body_unresolved:
        blockers.append(f"body unresolved={body_unresolved}")
    if practice_unresolved:
        blockers.append(f"practice unresolved={practice_unresolved}")
    if body_counts.get("body_ok", 0) == EXPECTED and reviewed_texts != EXPECTED:
        blockers.append(f"editions content_review reviewed texts={reviewed_texts} (expected {EXPECTED})")
    if body_counts.get("body_ok", 0) == EXPECTED and review_hits != EXPECTED:
        blockers.append(f"reviews content_sha256={review_hits} (expected {EXPECTED})")
    if body_counts.get("body_ok", 0) == EXPECTED and not RECEIPT.is_file():
        blockers.append("missing zh-7a-basic-receipt.json after apply")
    if body_counts.get("body_ok", 0) == EXPECTED and not e2e_pass:
        blockers.append("E2E not pass")
    if body_counts.get("body_ok", 0) == EXPECTED and not REPORT.is_file():
        blockers.append("missing M5七上正文报告.md")

    gate = "READY" if not blockers else "BLOCKED"
    if gate == "READY" and m5_status != "in_progress":
        gate = "BLOCKED"
        blockers.append("READY refused because M5 is not in_progress")

    return {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "gate": gate,
        "m5_status": m5_status,
        "next": None if not m5 else m5.get("next"),
        "plan": str(PLAN.relative_to(ROOT)) if PLAN.is_file() else None,
        "report": str(REPORT.relative_to(ROOT)) if REPORT.is_file() else None,
        "points": len(point_codes),
        "dispositions": {
            "entries": len(entries),
            "body_status": dict(body_counts),
            "practice_status": dict(practice_counts),
            "body_unresolved": body_unresolved,
            "practice_unresolved": practice_unresolved,
        },
        "bodies": {
            "md_files_with_kp_code": len(md_codes),
            "db_explanations": db_explanations,
            "missing_md": missing_md,
        },
        "practice": {
            "questions": practice_questions,
            "db_codes_with_active_questions": db_practice_links,
            "receipt": RECEIPT.is_file(),
        },
        "edition": {
            "id": EDITION_ID,
            "binding_fingerprint": binding_fp,
            "binding_fingerprint_ok": binding_fp == EXPECTED_BINDING_FP,
            "reviewed_texts": reviewed_texts,
            "unbound_nontext": unbound_nontext,
            "node_reviews_with_sha": review_hits,
        },
        "e2e": {"path": str(E2E_MD.relative_to(ROOT)) if E2E_MD.is_file() else None, "pass": e2e_pass},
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
        f"\nM5 七上 gate: {report['gate']} | m5_status={report['m5_status']}",
        flush=True,
    )
    print("A READY gate is not M5=complete.", flush=True)
    if report["blockers"]:
        print("Blockers:", flush=True)
        for item in report["blockers"]:
            print(f"  - {item}", flush=True)
    return 0 if report["gate"] == "READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
