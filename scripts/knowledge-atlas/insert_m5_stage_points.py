#!/usr/bin/env python3
"""Insert ZH-J-* and ZH-S-* knowledge points and bind text lessons.

Insert-only. Aborts when a code already exists with a different
name, level, or unit. Never updates a primary ZH-* row, never writes
explanations or questions, and never approves prerequisites.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KP_DIR = ROOT / "docs/knowledge-atlas/kp"
SOURCES = ROOT / "docs/knowledge-atlas/sources"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
DB_PATH = ROOT / "backend/ai_learning.db"
NS = uuid.UUID("c5a1e0b2-7d44-4e1a-9c3f-2b8a6d0e4f71")
NAME_LIMIT = 100
CODE_LIMIT = 50
LEVEL_LIMIT = 20

SPECS = [
    {
        "edition_id": "pep-zh-2024-7a",
        "ledger": "pep-zh-2024-7a-points.json",
        "source": "pep-zh-2024-7a-directory.json",
        "prefix": "ZH-J-7A",
        "level": "七年上",
        "grade": 7,
    },
    {
        "edition_id": "pep-zh-2024-7b",
        "ledger": "pep-zh-2024-7b-points.json",
        "source": "pep-zh-2024-7b-directory.json",
        "prefix": "ZH-J-7B",
        "level": "七年下",
        "grade": 7,
    },
    {
        "edition_id": "pep-zh-2024-8a",
        "ledger": "pep-zh-2024-8a-points.json",
        "source": "pep-zh-2024-8a-directory.json",
        "prefix": "ZH-J-8A",
        "level": "八年上",
        "grade": 8,
    },
    {
        "edition_id": "pep-zh-2024-8b",
        "ledger": "pep-zh-2024-8b-points.json",
        "source": "pep-zh-2024-8b-directory.json",
        "prefix": "ZH-J-8B",
        "level": "八年下",
        "grade": 8,
    },
    {
        "edition_id": "pep-zh-2024-9a",
        "ledger": "pep-zh-2024-9a-points.json",
        "source": "pep-zh-2024-9a-directory.json",
        "prefix": "ZH-J-9A",
        "level": "九年上",
        "grade": 9,
    },
    {
        "edition_id": "pep-zh-senior-required-upper",
        "ledger": "pep-zh-senior-required-upper-points.json",
        "source": "pep-zh-senior-required-upper-directory.json",
        "prefix": "ZH-S-RU",
        "level": "必修上",
        "grade": None,
    },
    {
        "edition_id": "pep-zh-senior-required-lower",
        "ledger": "pep-zh-senior-required-lower-points.json",
        "source": "pep-zh-senior-required-lower-directory.json",
        "prefix": "ZH-S-RL",
        "level": "必修下",
        "grade": None,
    },
    {
        "edition_id": "pep-zh-senior-selective-upper",
        "ledger": "pep-zh-senior-selective-upper-points.json",
        "source": "pep-zh-senior-selective-upper-directory.json",
        "prefix": "ZH-S-SU",
        "level": "选择性必修上",
        "grade": None,
    },
    {
        "edition_id": "pep-zh-senior-selective-middle",
        "ledger": "pep-zh-senior-selective-middle-points.json",
        "source": "pep-zh-senior-selective-middle-directory.json",
        "prefix": "ZH-S-SM",
        "level": "选择性必修中",
        "grade": None,
    },
    {
        "edition_id": "pep-zh-senior-selective-lower",
        "ledger": "pep-zh-senior-selective-lower-points.json",
        "source": "pep-zh-senior-selective-lower-directory.json",
        "prefix": "ZH-S-SL",
        "level": "选择性必修下",
        "grade": None,
    },
]

PENDING_NOTE = "课文已对应知识点，讲解待编写，不显示掌握率。"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def entry_id_of(item: dict) -> str:
    value = item.get("entry_id") or item.get("source_entry_id")
    if not isinstance(value, str) or not value.strip():
        raise SystemExit(f"point {item.get('code')} is missing entry_id/source_entry_id")
    return value


def is_text_lesson(entry: dict) -> bool:
    number = entry.get("lesson_number")
    return entry.get("kind") == "text" and isinstance(number, int) and number > 0


def fingerprint(name, level, unit) -> tuple:
    return (name, level, unit)


def collect_points(specs=SPECS) -> list[dict]:
    planned: list[dict] = []
    seen: dict[str, str] = {}
    for spec in specs:
        ledger = load_json(KP_DIR / spec["ledger"])
        source = load_json(SOURCES / spec["source"])
        if source.get("catalog_status") != "crosschecked":
            raise SystemExit(f"{spec['edition_id']} is not crosschecked")
        texts = [entry for entry in source.get("entries") or [] if is_text_lesson(entry)]
        by_entry: dict[str, dict] = {}
        for point in ledger.get("points") or []:
            code = point.get("code")
            if not isinstance(code, str) or not (code.startswith("ZH-J-") or code.startswith("ZH-S-")):
                raise SystemExit(f"refusing non stage code {code!r}")
            if code.startswith("ZH-") and not (code.startswith("ZH-J-") or code.startswith("ZH-S-")):
                raise SystemExit(f"refusing primary code {code}")
            if len(code) > CODE_LIMIT:
                raise SystemExit(f"{code} exceeds {CODE_LIMIT} characters")
            name = point.get("name")
            if not isinstance(name, str) or not name or len(name) > NAME_LIMIT:
                raise SystemExit(f"{code} name missing or longer than {NAME_LIMIT}; not truncating")
            level = point.get("level")
            if level != spec["level"] or not isinstance(level, str) or len(level) > LEVEL_LIMIT:
                raise SystemExit(f"{code} level {level!r} is not {spec['level']}")
            if "高一" in level or "高二" in level or "高三" in level:
                raise SystemExit(f"{code} invents a senior grade in level")
            if point.get("grade") != spec["grade"]:
                raise SystemExit(f"{code} grade {point.get('grade')!r} is not {spec['grade']!r}")
            eid = entry_id_of(point)
            if eid in by_entry:
                raise SystemExit(f"duplicate point for {eid}")
            if code in seen:
                raise SystemExit(f"duplicate code {code}")
            seen[code] = eid
            by_entry[eid] = point
        if len(by_entry) != len(texts):
            raise SystemExit(
                f"{spec['edition_id']} has {len(texts)} text lessons and {len(by_entry)} points"
            )
        for entry in texts:
            point = by_entry.get(entry["id"])
            if not point:
                raise SystemExit(f"{entry['id']} has no point")
            number = entry["lesson_number"]
            expected = f"{spec['prefix']}-L{number:02d}"
            if point["code"] != expected:
                raise SystemExit(f"{entry['id']} code {point['code']} != {expected}")
            title = entry.get("title")
            if not isinstance(title, str) or len(title) > NAME_LIMIT:
                raise SystemExit(f"{entry['id']} title too long; not truncating")
            if point["name"] != title:
                raise SystemExit(f"{entry['id']} name does not equal the directory title")
            if point.get("unit") != entry.get("unit"):
                raise SystemExit(f"{entry['id']} unit does not match the directory")
            if point.get("lesson_number") != number:
                raise SystemExit(f"{entry['id']} lesson_number does not match the directory")
            planned.append(
                {
                    "edition_id": spec["edition_id"],
                    "entry_id": entry["id"],
                    "code": point["code"],
                    "name": title,
                    "level": spec["level"],
                    "unit": entry["unit"],
                    "grade": spec["grade"],
                    "curriculum": point.get("curriculum") or "pep-unified-chinese",
                    "subject": "ZH",
                }
            )
        extra = set(by_entry) - {entry["id"] for entry in texts}
        if extra:
            raise SystemExit(f"{spec['edition_id']} points are not text lessons: {sorted(extra)}")
    return planned


def bind_editions(points: list[dict], specs=SPECS) -> tuple[dict, dict]:
    document = load_json(EDITIONS)
    editions = {edition.get("id"): edition for edition in document.get("editions") or []}
    by_entry: dict[tuple, dict] = {}
    for point in points:
        by_entry[(point["edition_id"], point["entry_id"])] = point
    bound = 0
    for spec in specs:
        edition = editions.get(spec["edition_id"])
        if not edition:
            raise SystemExit(f"{spec['edition_id']} missing from editions.json")
        if edition.get("status") != "directory_available":
            raise SystemExit(f"{spec['edition_id']} is not directory_available")
        for entry in edition.get("entries") or []:
            key = (spec["edition_id"], entry.get("id"))
            point = by_entry.get(key)
            if is_text_lesson(entry):
                if not point:
                    raise SystemExit(f"{entry.get('id')} text lesson has no point to bind")
                binding = {
                    "code": point["code"],
                    "name": entry["title"],
                    "level": point["level"],
                    "unit": entry["unit"],
                }
                if binding["name"] != point["name"]:
                    raise SystemExit(f"{entry.get('id')} binding name would not equal the directory title")
                existing = entry.get("binding")
                if existing is not None:
                    current = fingerprint(
                        (existing or {}).get("name"),
                        (existing or {}).get("level"),
                        (existing or {}).get("unit"),
                    )
                    wanted = fingerprint(binding["name"], binding["level"], binding["unit"])
                    if existing.get("code") != binding["code"] or current != wanted:
                        raise SystemExit(f"{entry.get('id')} already bound to a different fingerprint")
                entry["binding"] = binding
                if not existing:
                    entry["content_review"] = "pending"
                    entry["mapping_status"] = "bound_pending_content_review"
                bound += 1
            else:
                if entry.get("binding") is not None:
                    raise SystemExit(f"{entry.get('id')} non-text entry must stay unbound")
                entry["binding"] = None
                if entry.get("content_review") not in (None, "pending"):
                    raise SystemExit(f"{entry.get('id')} content_review is not pending")
                entry["content_review"] = "pending"
        if all(entry.get("content_review") == "reviewed" for entry in edition["entries"] if is_text_lesson(entry)):
            continue
        scope = edition.get("source_scope") or ""
        if "无知识点绑定" in scope:
            edition["source_scope"] = scope.replace("无知识点绑定", "课文已绑定新知识点，讲解待编写")
        elif "讲解待编写" not in scope:
            edition["source_scope"] = (scope.rstrip("。") + "。课文已绑定新知识点，讲解待编写。").strip()
        note = edition.get("version_note") or ""
        if "未建知识点" in note:
            edition["version_note"] = note.replace("未建知识点", "课文已对应知识点，讲解待编写")
        elif "讲解待编写" not in note:
            edition["version_note"] = note.rstrip("。") + "。" + PENDING_NOTE
    return document, {"bound_text_lessons": bound, "points": len(points)}


def insert_points(points: list[dict], apply: bool) -> dict:
    if not DB_PATH.is_file():
        raise SystemExit(f"missing database {DB_PATH}")
    uri = DB_PATH.resolve().as_uri() + ("?mode=rw" if apply else "?mode=ro")
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    backup = None
    try:
        if apply:
            conn.execute("BEGIN IMMEDIATE")
        explanation_count = conn.execute("SELECT COUNT(*) FROM knowledge_explanations").fetchone()[0]
        question_count = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
        prerequisite_count = conn.execute("SELECT COUNT(*) FROM kp_prerequisites").fetchone()[0]
        pending = []
        skipped = 0
        for point in points:
            code = point["code"]
            if not (code.startswith("ZH-J-") or code.startswith("ZH-S-")):
                raise SystemExit(f"refusing to write {code}")
            kid = str(uuid.uuid5(NS, code))
            existing = conn.execute(
                "SELECT id, code, name, level, unit, subject FROM knowledge_points WHERE code = ?",
                (code,),
            ).fetchone()
            if existing:
                if not (existing["code"].startswith("ZH-J-") or existing["code"].startswith("ZH-S-")):
                    raise SystemExit(f"refusing to modify primary code {existing['code']}")
                current = fingerprint(existing["name"], existing["level"], existing["unit"])
                wanted = fingerprint(point["name"], point["level"], point["unit"])
                if existing["subject"] != "ZH" or current != wanted:
                    raise SystemExit(
                        f"{code} exists with a different name/level/unit; aborting without update"
                    )
                skipped += 1
                continue
            occupied = conn.execute(
                "SELECT code FROM knowledge_points WHERE id = ?",
                (kid,),
            ).fetchone()
            if occupied:
                raise SystemExit(f"id for {code} is already used by {occupied['code']}")
            pending.append((kid, point))
        if apply and pending:
            backup = DB_PATH.with_name(
                DB_PATH.name + ".bak_m5kp_" + datetime.now().strftime("%m%d_%H%M%S_%f")
            )
            with sqlite3.connect(DB_PATH) as source, sqlite3.connect(backup) as target:
                source.backup(target)
            now = datetime.now(timezone.utc).isoformat()
            for kid, point in pending:
                conn.execute(
                    """
                    INSERT INTO knowledge_points
                      (id, subject, grade, name, created_at, updated_at, code, curriculum, level, stage, unit)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                    """,
                    (
                        kid,
                        "ZH",
                        point["grade"],
                        point["name"],
                        now,
                        now,
                        point["code"],
                        point["curriculum"],
                        point["level"],
                        point["unit"],
                    ),
                )
            conn.commit()
        elif apply:
            conn.commit()
        after_explanations = conn.execute("SELECT COUNT(*) FROM knowledge_explanations").fetchone()[0]
        after_questions = conn.execute("SELECT COUNT(*) FROM questions").fetchone()[0]
        after_prerequisites = conn.execute("SELECT COUNT(*) FROM kp_prerequisites").fetchone()[0]
        if (after_explanations, after_questions, after_prerequisites) != (
            explanation_count,
            question_count,
            prerequisite_count,
        ):
            raise SystemExit("explanations, questions, or prerequisites changed; aborting")
        return {
            "inserted": len(pending) if apply else 0,
            "would_insert": len(pending),
            "skipped_same_fingerprint": skipped,
            "backup": str(backup) if backup else None,
            "explanations_unchanged": True,
            "questions_unchanged": True,
            "prerequisites_unchanged": True,
        }
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Insert rows and write editions.json")
    parser.add_argument("--edition", choices=[spec["edition_id"] for spec in SPECS])
    args = parser.parse_args()
    specs = [spec for spec in SPECS if args.edition in (None, spec["edition_id"])]
    points = collect_points(specs)
    document, binding_summary = bind_editions(points, specs)
    db_summary = insert_points(points, apply=args.apply)
    if args.apply:
        text = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
        EDITIONS.write_text(text, encoding="utf-8")
    summary = {
        "mode": "applied" if args.apply else "dry_run",
        "points": len(points),
        "by_level": {},
        **binding_summary,
        **db_summary,
    }
    for point in points:
        summary["by_level"][point["level"]] = summary["by_level"].get(point["level"], 0) + 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
