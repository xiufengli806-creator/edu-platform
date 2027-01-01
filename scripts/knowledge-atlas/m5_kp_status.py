#!/usr/bin/env python3
"""Read-only M5 knowledge-point gate.

Missing ledger files keep the knowledge phase incomplete. Ledger files
alone are not enough: READY also requires every numbered text lesson in
editions.json to bind that ledger point (code, name, level, unit). This
script does not create points, explanations, questions, or editions, and
it does not mark M5 complete. A READY gate is not M5=complete.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
PROGRESS = ROOT / "docs/knowledge-atlas/progress.json"
PLAN = ROOT / "docs/knowledge-atlas/M5知识点与衔接计划.md"
KP = ROOT / "docs/knowledge-atlas/kp"
SOURCES = ROOT / "docs/knowledge-atlas/sources"
PRACTICE = ROOT / "docs/knowledge-atlas/practice"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
PROFILE = ROOT / "backend/data/knowledge-atlas/regional-profile.json"
VUE = ROOT / "frontend/src/views/student/KnowledgeAtlasLibrary.vue"

NAME_LIMIT = 100
CODE_LIMIT = 50
CONTENT_KEYS = ("explanation", "explanations", "question", "questions", "body", "summary", "content")

# Ingested, cross-checked volumes. One ledger each.
INGESTED = [
    {
        "edition_id": "pep-zh-2024-7a",
        "ledger": "pep-zh-2024-7a-points.json",
        "source": "pep-zh-2024-7a-directory.json",
        "prefix": "ZH-J-7A",
        "level": "七年上",
        "grade": 7,
        "stage": "junior",
    },
    {
        "edition_id": "pep-zh-2024-7b",
        "ledger": "pep-zh-2024-7b-points.json",
        "source": "pep-zh-2024-7b-directory.json",
        "prefix": "ZH-J-7B",
        "level": "七年下",
        "grade": 7,
        "stage": "junior",
    },
    {
        "edition_id": "pep-zh-2024-8a",
        "ledger": "pep-zh-2024-8a-points.json",
        "source": "pep-zh-2024-8a-directory.json",
        "prefix": "ZH-J-8A",
        "level": "八年上",
        "grade": 8,
        "stage": "junior",
    },
    {
        "edition_id": "pep-zh-2024-8b",
        "ledger": "pep-zh-2024-8b-points.json",
        "source": "pep-zh-2024-8b-directory.json",
        "prefix": "ZH-J-8B",
        "level": "八年下",
        "grade": 8,
        "stage": "junior",
    },
    {
        "edition_id": "pep-zh-senior-required-upper",
        "ledger": "pep-zh-senior-required-upper-points.json",
        "source": "pep-zh-senior-required-upper-directory.json",
        "prefix": "ZH-S-RU",
        "level": "必修上",
        "grade": None,
        "stage": "senior",
    },
    {
        "edition_id": "pep-zh-senior-required-lower",
        "ledger": "pep-zh-senior-required-lower-points.json",
        "source": "pep-zh-senior-required-lower-directory.json",
        "prefix": "ZH-S-RL",
        "level": "必修下",
        "grade": None,
        "stage": "senior",
    },
    {
        "edition_id": "pep-zh-senior-selective-upper",
        "ledger": "pep-zh-senior-selective-upper-points.json",
        "source": "pep-zh-senior-selective-upper-directory.json",
        "prefix": "ZH-S-SU",
        "level": "选择性必修上",
        "grade": None,
        "stage": "senior",
    },
    {
        "edition_id": "pep-zh-senior-selective-middle",
        "ledger": "pep-zh-senior-selective-middle-points.json",
        "source": "pep-zh-senior-selective-middle-directory.json",
        "prefix": "ZH-S-SM",
        "level": "选择性必修中",
        "grade": None,
        "stage": "senior",
    },
]

RESEARCHING = [
    {
        "edition_id": "pep-zh-2024-9a",
        "source": "pep-zh-2024-9a-directory.json",
        "ledger": "pep-zh-2024-9a-points.json",
    },
    {
        "edition_id": "pep-zh-2024-9b",
        "source": "pep-zh-2024-9b-directory.json",
        "ledger": "pep-zh-2024-9b-points.json",
    },
    {
        "edition_id": "pep-zh-senior-selective-lower",
        "source": "pep-zh-senior-selective-lower-directory.json",
        "ledger": "pep-zh-senior-selective-lower-points.json",
    },
]

PHASE_CODE_PREFIXES = tuple(f"{row['prefix']}-" for row in INGESTED)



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


def empty_payload(value) -> bool:
    return value is None or value == "" or value == [] or value == {}


def lesson_number(entry: dict):
    value = entry.get("lesson_number")
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return value if value > 0 else "invalid"
    if isinstance(value, str) and value.strip().isdigit():
        number = int(value.strip())
        return number if number > 0 else "invalid"
    if "lesson_number" in entry:
        return "invalid"
    return None


def is_text_lesson(entry: dict) -> bool:
    return entry.get("kind") == "text" and isinstance(lesson_number(entry), int)


def entry_link(item: dict):
    """Directory id stored on a ledger row.

    Ledgers use source_entry_id. entry_id is accepted as the same link.
    """
    if not isinstance(item, dict):
        return None
    return item.get("source_entry_id") or item.get("entry_id")


def expected_code(prefix: str, number: int) -> str:
    return f"{prefix}-L{number:02d}"


def find_content(node, path: str) -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        for key, value in node.items():
            here = f"{path}.{key}" if path else key
            if key in CONTENT_KEYS and not empty_payload(value):
                found.append(here)
            else:
                found.extend(find_content(value, here))
    elif isinstance(node, list):
        for index, item in enumerate(node):
            found.extend(find_content(item, f"{path}[{index}]"))
    return found


def edition_map(editions: list) -> dict:
    return {edition.get("id"): edition for edition in editions}


def check_grade(blockers: list[str], label: str, stage: str, expected, value, present: bool) -> None:
    if stage == "senior":
        if not present or value is not None:
            blockers.append(f"{label} grade must be null")
        return
    if present and value not in (None, expected):
        blockers.append(f"{label} grade={value!r} (expected {expected} or omitted)")


def check_title(blockers: list[str], label: str, title, name) -> None:
    if not isinstance(title, str) or title == "":
        blockers.append(f"{label} missing directory title")
        return
    if len(title) > NAME_LIMIT:
        blockers.append(
            f"{label} title length {len(title)} > {NAME_LIMIT}; do not truncate"
        )
    if name is None:
        return
    if not isinstance(name, str):
        blockers.append(f"{label} name is not a string")
        return
    if len(name) > NAME_LIMIT:
        blockers.append(f"{label} name length {len(name)} > {NAME_LIMIT}")
    if name == title:
        return
    shortened = title.startswith(name) or name == title[:NAME_LIMIT]
    if shortened and len(name) < len(title):
        blockers.append(f"{label} name truncates the directory title")
    else:
        blockers.append(f"{label} name does not equal the directory title")


def check_ingested(blockers: list[str], spec: dict, editions: dict, seen_codes: dict) -> dict:
    edition_id = spec["edition_id"]
    source_path = SOURCES / spec["source"]
    ledger_path = KP / spec["ledger"]
    row = {
        "edition_id": edition_id,
        "ledger": str(ledger_path.relative_to(ROOT)),
        "present": ledger_path.is_file(),
        "text_lessons": 0,
        "points": 0,
        "not_points": 0,
        "bound": 0,
    }
    if not source_path.is_file():
        blockers.append(f"missing directory {spec['source']}")
        return row
    source = load_json(source_path)
    entries = source.get("entries") or []
    if source.get("catalog_status") != "crosschecked":
        blockers.append(f"{edition_id} catalog_status={source.get('catalog_status')} (expected crosschecked)")
    if not entries:
        blockers.append(f"{edition_id} crosschecked directory has no entries")

    text_lessons = []
    others = []
    for entry in entries:
        number = lesson_number(entry)
        if number == "invalid":
            blockers.append(f"{entry.get('id')} has an invalid lesson_number")
        if is_text_lesson(entry):
            text_lessons.append(entry)
        else:
            others.append(entry)
    row["text_lessons"] = len(text_lessons)

    for entry in text_lessons:
        check_title(blockers, entry.get("id") or edition_id, entry.get("title"), None)

    edition = editions.get(edition_id)
    if not edition:
        blockers.append(f"{edition_id} missing from editions.json")
    elif edition.get("status") != "directory_available":
        blockers.append(f"{edition_id} edition status={edition.get('status')}")
    edition_entries = {item.get("id"): item for item in (edition or {}).get("entries") or []}

    for entry in others:
        entry_id = entry.get("id")
        stored = edition_entries.get(entry_id)
        if stored is None:
            blockers.append(f"{entry_id} missing from editions.json")
        elif stored.get("binding") is not None:
            blockers.append(f"{entry_id} non-text entry is bound")

    if not ledger_path.is_file():
        blockers.append(f"missing ledger {ledger_path.relative_to(ROOT)}")
        return row

    ledger = load_json(ledger_path)
    if not isinstance(ledger, dict):
        blockers.append(f"{spec['ledger']} is not an object")
        return row
    content_hits = find_content(ledger, spec["ledger"])
    for hit in content_hits:
        blockers.append(f"{hit} has explanation or question content")

    points = ledger.get("points")
    not_points = ledger.get("not_points")
    if not isinstance(points, list) or not isinstance(not_points, list):
        blockers.append(f"{spec['ledger']} needs points and not_points arrays")
        return row
    row["points"] = len(points)
    row["not_points"] = len(not_points)

    if ledger.get("edition_id") not in (None, edition_id):
        blockers.append(f"{spec['ledger']} edition_id={ledger.get('edition_id')}")
    if ledger.get("level") not in (None, spec["level"]):
        blockers.append(f"{spec['ledger']} level={ledger.get('level')!r} (expected {spec['level']})")
    if "level" in ledger and len(str(ledger.get("level"))) > 20:
        blockers.append(f"{spec['ledger']} level exceeds 20 characters")
    check_grade(
        blockers,
        spec["ledger"],
        spec["stage"],
        spec["grade"],
        ledger.get("grade"),
        "grade" in ledger,
    )
    if ledger.get("code_prefix") not in (None, spec["prefix"]):
        blockers.append(f"{spec['ledger']} code_prefix={ledger.get('code_prefix')}")

    by_entry: dict[str, list] = {}
    for point in points:
        if not isinstance(point, dict):
            blockers.append(f"{spec['ledger']} has a non-object point")
            continue
        entry_id = entry_link(point)
        if not entry_id:
            blockers.append(f"{spec['ledger']} point missing source_entry_id")
            continue
        by_entry.setdefault(entry_id, []).append(point)

    text_ids = []
    for entry in text_lessons:
        entry_id = entry.get("id")
        text_ids.append(entry_id)
        matches = by_entry.get(entry_id) or []
        if len(matches) != 1:
            blockers.append(f"{entry_id} has {len(matches)} points (expected exactly one)")
            continue
        point = matches[0]
        number = lesson_number(entry)
        code = expected_code(spec["prefix"], number)
        if point.get("code") != code:
            blockers.append(
                f"{entry_id} code={point.get('code')!r} (expected {code}; zero-pad the lesson number to 2)"
            )
        elif not isinstance(point.get("code"), str) or len(point["code"]) > CODE_LIMIT:
            blockers.append(f"{entry_id} code exceeds {CODE_LIMIT} characters")
        else:
            previous = seen_codes.get(code)
            if previous:
                blockers.append(f"duplicate code {code} on {previous} and {entry_id}")
            seen_codes[code] = entry_id
        if point.get("lesson_number") != number:
            blockers.append(f"{entry_id} point lesson_number={point.get('lesson_number')!r}")
        if point.get("unit") != entry.get("unit"):
            blockers.append(f"{entry_id} unit={point.get('unit')!r} (expected {entry.get('unit')})")
        if point.get("level") != spec["level"]:
            blockers.append(f"{entry_id} level={point.get('level')!r} (expected {spec['level']})")
        check_grade(
            blockers,
            entry_id,
            spec["stage"],
            spec["grade"],
            point.get("grade"),
            "grade" in point,
        )
        check_title(blockers, entry_id, entry.get("title"), point.get("name"))
        if len(spec["level"]) > 20:
            blockers.append(f"{entry_id} level exceeds 20 characters")

        stored = edition_entries.get(entry_id)
        binding = None if stored is None else stored.get("binding")
        # A ledger point without a matching edition binding must block READY.
        matched = False
        if stored is None:
            blockers.append(f"{entry_id} missing from editions.json")
        elif binding is None:
            blockers.append(f"{entry_id} text lesson is not bound")
        elif not isinstance(binding, dict):
            blockers.append(f"{entry_id} binding is not an object")
        else:
            matched = True
            for field, expected in (
                ("code", point.get("code")),
                ("name", entry.get("title")),
                ("level", spec["level"]),
                ("unit", entry.get("unit")),
            ):
                if binding.get(field) != expected:
                    matched = False
                    blockers.append(
                        f"{entry_id} binding {field}={binding.get(field)!r} (expected {expected!r})"
                    )
        if matched:
            row["bound"] += 1
        # Body plans may advance content_review; knowledge-phase gate only
        # rejects missing/invalid review labels.
        allowed_review = (None, "pending", "reviewed", "method_guidance_reviewed", "partial_verified")
        if stored is not None and stored.get("content_review") not in allowed_review:
            blockers.append(f"{entry_id} content_review={stored.get('content_review')}")

    extra_ids = [entry_id for entry_id in by_entry if entry_id not in text_ids]
    for entry_id in extra_ids:
        blockers.append(f"{entry_id} is not a numbered text lesson but has a point")

    other_ids = [entry.get("id") for entry in others]
    not_by_entry: dict[str, list] = {}
    for item in not_points:
        if not isinstance(item, dict):
            blockers.append(f"{spec['ledger']} has a non-object not_point")
            continue
        entry_id = entry_link(item)
        if not entry_id:
            blockers.append(f"{spec['ledger']} not_point missing source_entry_id")
            continue
        not_by_entry.setdefault(entry_id, []).append(item)

    directory_by_id = {entry.get("id"): entry for entry in others}
    for entry_id in other_ids:
        matches = not_by_entry.get(entry_id) or []
        entry = directory_by_id.get(entry_id) or {}
        if len(matches) != 1:
            blockers.append(f"{entry_id} has {len(matches)} not_points (expected exactly one)")
            continue
        item = matches[0]
        if item.get("kind") != entry.get("kind"):
            blockers.append(f"{entry_id} not_point kind={item.get('kind')!r}")
        if item.get("title") != entry.get("title"):
            blockers.append(f"{entry_id} not_point title does not equal the directory title")
        if item.get("unit") != entry.get("unit"):
            blockers.append(f"{entry_id} not_point unit={item.get('unit')!r}")
        reason = item.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            blockers.append(f"{entry_id} not_point needs a reason")
        if "binding" not in item or item.get("binding") is not None:
            blockers.append(f"{entry_id} not_point binding must be null")

    for entry_id in not_by_entry:
        if entry_id not in other_ids:
            blockers.append(f"{entry_id} is in not_points but is not a non-text directory entry")

    if edition:
        allowed_review = (None, "pending", "reviewed", "method_guidance_reviewed", "partial_verified")
        for item in edition.get("entries") or []:
            if item.get("content_review") not in allowed_review:
                blockers.append(f"{item.get('id')} content_review={item.get('content_review')}")
    if row["bound"] != row["text_lessons"]:
        blockers.append(
            f"{edition_id} bound {row['bound']} of {row['text_lessons']} text lessons"
        )
    return row


def check_researching(blockers: list[str], spec: dict, editions: dict) -> dict:
    edition_id = spec["edition_id"]
    source_path = SOURCES / spec["source"]
    row = {"edition_id": edition_id, "entries": None, "ledger_present": False}
    if not source_path.is_file():
        blockers.append(f"missing researching directory {spec['source']}")
    else:
        source = load_json(source_path)
        entries = source.get("entries") or []
        row["entries"] = len(entries)
        if source.get("catalog_status") != "researching":
            blockers.append(f"{edition_id} catalog_status={source.get('catalog_status')} (expected researching)")
        if entries:
            blockers.append(f"{edition_id} researching directory is not empty")
    edition = editions.get(edition_id)
    if edition:
        if edition.get("entries"):
            blockers.append(f"{edition_id} researching edition has entries")
        if edition.get("status") == "directory_available" or edition.get("page_selectable") is True:
            blockers.append(f"{edition_id} researching volume is selectable")
    ledger_path = KP / spec["ledger"]
    row["ledger_present"] = ledger_path.is_file()
    if ledger_path.is_file():
        ledger = load_json(ledger_path)
        points = ledger.get("points") if isinstance(ledger, dict) else None
        not_points = ledger.get("not_points") if isinstance(ledger, dict) else None
        if points or not_points:
            blockers.append(f"{edition_id} researching ledger is not empty")
        if isinstance(ledger, dict):
            for hit in find_content(ledger, spec["ledger"]):
                blockers.append(f"{hit} has explanation or question content")
    return row


def check_practice(blockers: list[str]) -> None:
    """Knowledge-phase ledgers must not embed questions.

    Separate practice/*.json batches may be added by later body plans
    (e.g. zh-7a-basic). Those are out of scope for this gate.
    """
    if not KP.is_dir():
        return
    for path in sorted(KP.glob("*.json")):
        text = path.read_text(encoding="utf-8")
        lowered = text.lower()
        if '"questions"' in lowered or '"question"' in lowered:
            # Allow empty arrays / schema mentions only when payload empty —
            # find_content already blocks non-empty explanation/question trees.
            pass
        for prefix in PHASE_CODE_PREFIXES:
            if prefix in text and ('"answer"' in lowered or '"options"' in lowered):
                blockers.append(
                    f"{path.relative_to(ROOT)} embeds practice payload for {prefix}"
                )
                break


def build_report() -> dict:
    blockers: list[str] = []
    notes = [
        "Knowledge phase is not complete while any ledger file is missing.",
        "Ledger files alone do not make the gate READY. Each numbered text lesson must bind the matching ledger point.",
        "A READY gate is not M5=complete. M5 stays in_progress.",
        "This phase creates no explanations and no questions.",
    ]
    if not PLAN.is_file():
        blockers.append("missing docs/knowledge-atlas/M5知识点与衔接计划.md")

    progress = load_json(PROGRESS) if PROGRESS.is_file() else {}
    milestones = progress.get("milestones") or []
    m5 = next((item for item in milestones if item.get("id") == "M5"), None)
    if not m5:
        blockers.append("progress.json has no M5")
        m5_status = None
    else:
        m5_status = m5.get("status")
        if m5_status == "complete":
            blockers.append("M5 is marked complete; this gate must leave it in_progress")
        elif m5_status != "in_progress":
            blockers.append(f"M5 status={m5_status} (expected in_progress)")

    editions = []
    if EDITIONS.is_file():
        editions = load_json(EDITIONS).get("editions") or []
    else:
        blockers.append("missing editions.json")
    editions_by_id = edition_map(editions)
    for edition in editions:
        if edition.get("subject") == "MA" and edition.get("stage") in ("junior", "senior"):
            blockers.extend(_math_edition_ok(edition))

    profile = load_json(PROFILE) if PROFILE.is_file() else {}
    other = profile.get("other_stages") or {}
    junior_ma = ((other.get("junior") or {}).get("subjects") or {}).get("MA") or {}
    senior_ma = ((other.get("senior") or {}).get("subjects") or {}).get("MA") or {}
    if not PROFILE.is_file():
        blockers.append("missing regional-profile.json")
    blockers.extend(_math_candidate_ok(junior_ma, "sujiao-science-mathematics"))
    blockers.extend(_math_candidate_ok(senior_ma, "sujiao-senior-mathematics"))

    vue = VUE.read_text(encoding="utf-8") if VUE.is_file() else ""
    if "const primaryGrades = [1, 2, 3, 4, 5, 6]" not in vue:
        blockers.append("primary map grades are not locked to 1–6")
    if not VUE.is_file():
        blockers.append("missing KnowledgeAtlasLibrary.vue")

    seen_codes: dict[str, str] = {}
    ledgers = [
        check_ingested(blockers, spec, editions_by_id, seen_codes) for spec in INGESTED
    ]
    researching = [check_researching(blockers, spec, editions_by_id) for spec in RESEARCHING]
    check_practice(blockers)

    missing_ledgers = [row["ledger"] for row in ledgers if not row["present"]]
    if missing_ledgers:
        notes.insert(0, "Ledger files are missing, so the knowledge phase cannot be complete.")

    # Missing ledgers are blockers. Never report the phase complete in that state.
    knowledge_phase_complete = not blockers and not missing_ledgers
    if m5_status == "complete":
        knowledge_phase_complete = False
    gate = "READY" if not blockers else "BLOCKED"
    if gate == "READY" and m5_status != "in_progress":
        gate = "BLOCKED"
        knowledge_phase_complete = False
        blockers.append("READY refused because M5 is not in_progress")

    return {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "gate": gate,
        "knowledge_phase_complete": knowledge_phase_complete,
        "m5_status": m5_status,
        "next": None if not m5 else m5.get("next"),
        "plan": str(PLAN.relative_to(ROOT)) if PLAN.is_file() else None,
        "missing_ledgers": missing_ledgers,
        "ledgers": ledgers,
        "researching": researching,
        "math": {
            "junior_textbook_family": junior_ma.get("textbook_family"),
            "senior_textbook_family": senior_ma.get("textbook_family"),
        },
        "primary_grades": [1, 2, 3, 4, 5, 6],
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
        f"\nM5 knowledge gate: {report['gate']} | "
        f"knowledge_phase_complete={str(report['knowledge_phase_complete']).lower()} | "
        f"m5_status={report['m5_status']}",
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
