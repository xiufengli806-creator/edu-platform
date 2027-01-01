#!/usr/bin/env python3
"""Shared read-only gate for one M5 Chinese volume/module body phase."""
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
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
REVIEWS = ROOT / "backend/data/knowledge-atlas/reviews.json"
DB = ROOT / "backend/ai_learning.db"
PROFILE = ROOT / "backend/data/knowledge-atlas/regional-profile.json"
VUE = ROOT / "frontend/src/views/student/KnowledgeAtlasLibrary.vue"

BODY_RESOLVED = frozenset({"body_ok", "body_reuse_scoped", "conflict_parked", "blocked"})
PRACTICE_RESOLVED = frozenset(
    {"practice_ok", "not_assessable", "conflict_parked", "blocked"}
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


def md_kp_codes(bodies: Path) -> set[str]:
    found: set[str] = set()
    if not bodies.is_dir():
        return found
    for path in bodies.rglob("*.md"):
        text = path.read_text(encoding="utf-8")
        for line in text.splitlines()[:40]:
            if line.startswith("kp_code:"):
                code = line.split(":", 1)[1].split("#", 1)[0].strip()
                if code:
                    found.add(code)
                break
    return found


def build_report(cfg: dict) -> dict:
    label = cfg["label"]
    expected = cfg["expected"]
    prefix = cfg["prefix"]
    edition_id = cfg["edition_id"]
    expected_fp = cfg["binding_fp"]
    plan = ROOT / cfg["plan"]
    report_path = ROOT / cfg["report"]
    dispositions_path = ROOT / cfg["dispositions"]
    points_path = ROOT / cfg["points"]
    bodies = ROOT / cfg["bodies"]
    practice_path = ROOT / cfg["practice"]
    receipt_path = ROOT / cfg["receipt"]
    e2e_md = ROOT / cfg["e2e_md"]
    practice_expected = cfg["practice_questions"]
    like = prefix + "%"

    blockers: list[str] = []
    notes = [
        f"{label}正文门禁：{expected} 课 body_ok + practice_ok/not_assessable；binding 指纹不变；无数学入库。",
        "READY 不是 M5=complete。",
        "Structural existence must not invent body_ok/practice_ok.",
    ]

    if not plan.is_file():
        blockers.append(f"missing {cfg['plan']}")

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

    points_doc = load_json(points_path) if points_path.is_file() else {}
    point_codes = [p["code"] for p in (points_doc.get("points") or [])]
    if len(point_codes) != expected or any(not c.startswith(prefix) for c in point_codes):
        blockers.append(f"ledger points={len(point_codes)} (expected {expected} {prefix}*)")

    dispositions = load_json(dispositions_path) if dispositions_path.is_file() else {}
    entries = dispositions.get("entries") or []
    if not dispositions_path.is_file():
        blockers.append(f"missing {cfg['dispositions']}")
    elif len(entries) != expected:
        blockers.append(f"dispositions entries={len(entries)} (expected {expected})")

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

    md_codes = md_kp_codes(bodies)
    missing_md = [c for c in point_codes if c not in md_codes]
    if missing_md:
        blockers.append(f"missing body md for {len(missing_md)} codes")

    practice_questions = 0
    if practice_path.is_file():
        batch = load_json(practice_path)
        qs = batch.get("questions") or []
        practice_questions = len(qs)
        covered = {q.get("kp_code") for q in qs}
        if batch.get("scope") != "local_only":
            blockers.append(f"{practice_path.name} scope must be local_only")
        assessable = [
            c
            for c in point_codes
            if disp_by_code.get(c, {}).get("practice_status") == "practice_ok"
        ]
        if practice_questions != practice_expected:
            blockers.append(
                f"practice questions={practice_questions} (expected {practice_expected})"
            )
        missing_q = [c for c in assessable if c not in covered]
        if missing_q:
            blockers.append(f"practice missing {len(missing_q)} assessable codes")
        for q in qs:
            for ref in q.get("source_refs") or []:
                if not (ROOT / ref).is_file():
                    blockers.append(f"practice source_ref missing: {ref}")
                    break
    else:
        blockers.append(f"missing {cfg['practice']}")

    db_explanations = 0
    db_practice_links = 0
    if DB.is_file():
        conn = sqlite3.connect(f"file:{DB.resolve()}?mode=ro", uri=True)
        try:
            db_explanations = conn.execute(
                """
                SELECT COUNT(*) FROM knowledge_explanations ke
                JOIN knowledge_points kp ON kp.id = ke.knowledge_point_id
                WHERE kp.code LIKE ?
                  AND length(trim(coalesce(ke.content,''))) > 0
                """,
                (like,),
            ).fetchone()[0]
            db_practice_links = conn.execute(
                """
                SELECT COUNT(DISTINCT kp.code) FROM question_knowledge_points qkp
                JOIN knowledge_points kp ON kp.id = qkp.knowledge_point_id
                JOIN questions q ON q.id = qkp.question_id
                WHERE kp.code LIKE ? AND q.status='active'
                """,
                (like,),
            ).fetchone()[0]
        finally:
            conn.close()
    else:
        blockers.append("missing backend/ai_learning.db")

    if body_counts.get("body_ok", 0) == expected and db_explanations != expected:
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
        (e for e in (editions.get("editions") or []) if e.get("id") == edition_id),
        None,
    )
    binding_fp = None
    unbound_nontext = 0
    reviewed_texts = 0
    if not edition:
        blockers.append(f"{edition_id} missing from editions.json")
    else:
        binding_fp = binding_fingerprint(edition)
        if binding_fp != expected_fp:
            blockers.append(f"{edition_id} binding fingerprint changed")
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
    review_hits = sum(
        1 for c in point_codes if c in node_reviews and node_reviews[c].get("content_sha256")
    )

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

    require_e2e = cfg.get("require_e2e", True)
    e2e_pass = False
    if e2e_md.is_file():
        e2e_json = e2e_md.with_suffix(".json")
        if e2e_json.is_file():
            blob = load_json(e2e_json)
            status = blob.get("status") or (
                blob.get("result") if isinstance(blob.get("result"), str) else None
            )
            if isinstance(blob.get("paths"), dict):
                statuses = []
                for path in blob["paths"].values():
                    if isinstance(path, dict):
                        statuses.append(path.get("status") or path.get("result"))
                if statuses:
                    e2e_pass = all(
                        str(s).lower() in ("pass", "passed", "ok")
                        for s in statuses
                        if s is not None
                    )
            elif status:
                e2e_pass = str(status).lower() in ("pass", "passed", "ok")
        if not e2e_pass:
            text = e2e_md.read_text(encoding="utf-8")
            e2e_pass = "整体：**pass**" in text or "整体: pass" in text.lower()
    elif require_e2e:
        blockers.append(f"missing {cfg['e2e_md']}")
    else:
        e2e_pass = True  # module covered by sibling gold path (W4: ≥1 across four)

    if body_unresolved:
        blockers.append(f"body unresolved={body_unresolved}")
    if practice_unresolved:
        blockers.append(f"practice unresolved={practice_unresolved}")
    if body_counts.get("body_ok", 0) == expected and reviewed_texts != expected:
        blockers.append(
            f"editions content_review reviewed texts={reviewed_texts} (expected {expected})"
        )
    if body_counts.get("body_ok", 0) == expected and review_hits != expected:
        blockers.append(f"reviews content_sha256={review_hits} (expected {expected})")
    if body_counts.get("body_ok", 0) == expected and not receipt_path.is_file():
        blockers.append(f"missing {cfg['receipt']} after apply")
    if body_counts.get("body_ok", 0) == expected and not e2e_pass:
        blockers.append("E2E not pass")
    if body_counts.get("body_ok", 0) == expected and not report_path.is_file():
        blockers.append(f"missing {cfg['report']}")

    gate = "READY" if not blockers else "BLOCKED"
    if gate == "READY" and m5_status != "in_progress":
        gate = "BLOCKED"
        blockers.append("READY refused because M5 is not in_progress")

    return {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "gate": gate,
        "volume": cfg.get("slug"),
        "m5_status": m5_status,
        "next": None if not m5 else m5.get("next"),
        "plan": str(plan.relative_to(ROOT)) if plan.is_file() else None,
        "report": str(report_path.relative_to(ROOT)) if report_path.is_file() else None,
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
            "receipt": receipt_path.is_file(),
        },
        "edition": {
            "id": edition_id,
            "binding_fingerprint": binding_fp,
            "binding_fingerprint_ok": binding_fp == expected_fp,
            "reviewed_texts": reviewed_texts,
            "unbound_nontext": unbound_nontext,
            "node_reviews_with_sha": review_hits,
        },
        "e2e": {
            "path": str(e2e_md.relative_to(ROOT)) if e2e_md.is_file() else None,
            "pass": e2e_pass,
        },
        "blockers": blockers,
        "notes": notes,
    }


def main_for(cfg: dict) -> int:
    parser = argparse.ArgumentParser(description=cfg.get("doc") or __doc__)
    parser.add_argument("--json", type=Path, help="Optional path to write the report JSON")
    args = parser.parse_args()
    report = build_report(cfg)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    print(text)
    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(text + "\n", encoding="utf-8")
        print(f"\nWrote {args.json}", flush=True)
    print(
        f"\nM5 {cfg['label']} gate: {report['gate']} | m5_status={report['m5_status']}",
        flush=True,
    )
    print("A READY gate is not M5=complete.", flush=True)
    if report["blockers"]:
        print("Blockers:", flush=True)
        for item in report["blockers"]:
            print(f"  - {item}", flush=True)
    return 0 if report["gate"] == "READY" else 1
