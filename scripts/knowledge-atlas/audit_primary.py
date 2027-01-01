#!/usr/bin/env python3
"""Reproducible structural audit for primary catalog (1342). Not pedagogical approval."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "backend/data/knowledge-atlas/catalog.json"
OUT = ROOT / "docs/knowledge-atlas/primary-audit.json"
CN = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六"}
GRADE_DIR = {1: "一年级", 2: "二年级", 3: "三年级", 4: "四年级", 5: "五年级", 6: "六年级"}


def load_parser():
    spec = importlib.util.spec_from_file_location(
        "explanation_import", ROOT / "backend/scripts/import_knowledge_explanations.py"
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def level_of(grade: int, term: str) -> str:
    return f"{CN[grade]}年{term}"


def main() -> int:
    module = load_parser()
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))["entries"]
    assert len(catalog) == 1342

    conn = sqlite3.connect((ROOT / "backend/ai_learning.db").as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    db_by_code = {
        r["code"]: dict(r)
        for r in conn.execute(
            """SELECT k.id,k.code,k.subject,k.level,k.unit,k.name,e.id explanation_id,e.content
               FROM knowledge_points k LEFT JOIN knowledge_explanations e ON e.knowledge_point_id=k.id
               WHERE k.subject IN ('MA','ZH')"""
        )
    }

    sources: dict[str, list] = defaultdict(list)
    source_errors = []
    for subject in ("ma", "zh"):
        base = ROOT / f"docs/knowledge-explanations/02-content/{subject}"
        if not base.is_dir():
            continue
        for path in base.rglob("*.md"):
            try:
                meta = module.parse_md(path)
            except ValueError as exc:
                source_errors.append({"file": str(path.relative_to(ROOT)), "error": str(exc)})
                continue
            code = meta.get("kp_code")
            if code:
                sources[code].append((path, meta))
    for path in (ROOT / "docs/knowledge-atlas/authored").rglob("*.md"):
        try:
            meta = module.parse_md(path)
        except ValueError as exc:
            source_errors.append({"file": str(path.relative_to(ROOT)), "error": str(exc)})
            continue
        code = meta.get("kp_code")
        if code:
            sources[code].append((path, meta))

    rows = []
    for c in catalog:
        code = c["code"]
        p = db_by_code.get(code)
        checks = []
        if not p:
            checks.append("not_in_db")
            rows.append(
                {
                    "id": c.get("id"),
                    "code": code,
                    "subject": c["subject"],
                    "grade": c.get("grade"),
                    "term": c.get("term"),
                    "level": c.get("level") or level_of(c["grade"], c["term"]),
                    "unit": c.get("unit"),
                    "name": c.get("name"),
                    "explanation_id": None,
                    "markdown_sources": [],
                    "checks": checks,
                    "supported_active_practice": 0,
                    "content_quality": "not_approved_by_structural_audit",
                }
            )
            continue

        linked = sources.get(code, [])
        if not linked:
            checks.append("no_explicit_markdown_source")
        if len(linked) > 1:
            checks.append("multiple_markdown_sources")
        matched_files = []
        for path, meta in linked:
            body = meta.get("_body") or ""
            matched_files.append(
                {
                    "file": str(path.relative_to(ROOT)),
                    "source_file": meta.get("source_file"),
                    "source_path": meta.get("source_path"),
                    "body_sha256": hashlib.sha256(body.encode()).hexdigest() if body else None,
                    "declared_status": meta.get("content_status"),
                    "scope": meta.get("scope"),
                }
            )
        if not (p.get("content") or "").strip():
            checks.append("missing_markdown_body")

        practice = list(
            conn.execute(
                """SELECT DISTINCT q.id FROM questions q
                   JOIN question_knowledge_points l ON l.question_id=q.id
                   WHERE l.knowledge_point_id=?
                   AND (q.status='active' OR q.status IS NULL)
                   AND q.question_type IN ('choice','judgment','fill_blank')""",
                (p["id"],),
            )
        )
        if not practice:
            checks.append("no_supported_active_practice")

        rows.append(
            {
                "id": p["id"],
                "code": code,
                "subject": c["subject"],
                "grade": c.get("grade"),
                "term": c.get("term"),
                "level": p.get("level") or c.get("level"),
                "unit": p.get("unit") or c.get("unit"),
                "name": p.get("name") or c.get("name"),
                "explanation_id": p.get("explanation_id"),
                "markdown_sources": matched_files,
                "checks": sorted(set(checks)),
                "supported_active_practice": len(practice),
                "content_quality": "not_approved_by_structural_audit",
            }
        )

    conn.close()

    by_volume = Counter()
    no_practice = []
    for r in rows:
        label = f"{r['subject']}-{r.get('grade')}{r.get('term')}"
        by_volume[label] += 1
        if r["supported_active_practice"] <= 0:
            no_practice.append(r["code"])

    report = {
        "schema_version": 1,
        "scope": "local_read_only_primary_24_volumes_catalog_1342",
        "note": "仅结构核验；正文/题存在≠教材/语义/质量通过；不改 KP/学习记录。",
        "totals": {
            "points": len(rows),
            "with_markdown_source": sum(1 for r in rows if r.get("markdown_sources")),
            "with_db_body": sum(
                1 for r in rows if "missing_markdown_body" not in r.get("checks", []) and "not_in_db" not in r.get("checks", [])
            ),
            "without_supported_active_practice": len(no_practice),
            "source_parse_errors": len(source_errors),
            "by_volume": dict(sorted(by_volume.items())),
            "check_counts": dict(Counter(c for r in rows for c in r.get("checks", []))),
        },
        "practice_gap_codes_sample": no_practice[:40],
        "source_parse_errors": source_errors[:40],
        "entries": rows,
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "wrote": str(OUT.relative_to(ROOT)),
                "points": report["totals"]["points"],
                "without_supported_active_practice": report["totals"]["without_supported_active_practice"],
                "check_counts": report["totals"]["check_counts"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
