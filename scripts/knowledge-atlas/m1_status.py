#!/usr/bin/env python3
"""Read-only M1 status: per-volume edition tier, unresolved mappings/classifications, blockers.

Does not modify KP IDs, learning records, or claim body quality.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]

TIER_BY_SCOPE = {
    "lesson_catalog": "A",
    "unit_directory": "B",
    "unit_outline": "C",
}
RESOLVED_DISPOSITIONS = {
    "confirmed_reuse",
    "candidate_keep",
    "exclude",
    "merge",
    "split",
    "blocked_missing_source",
}
TARGET_VOLUMES = [
    {"subject": "ZH", "grade": g, "term": t}
    for g in range(1, 7)
    for t in ("上", "下")
] + [
    {"subject": "MA", "grade": g, "term": t}
    for g in range(1, 7)
    for t in ("上", "下")
]


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def edition_tier(edition: dict | None) -> str:
    if not edition:
        return "D"
    scope = edition.get("directory_scope")
    if scope in TIER_BY_SCOPE:
        return TIER_BY_SCOPE[scope]
    if edition.get("status") == "researching" or not edition.get("entries"):
        return "D"
    # Historical / directory_available without explicit scope → treat as research gap for Nanjing target.
    return "D"


def is_nanjing_target_edition(edition: dict) -> bool:
    """Grade/term editions that can fill a 24-volume Nanjing slot.

    Historical pep-zh-2011-* is kept for browsing but does not satisfy 2024 ZH target.
    Spring transition MA editions count as interim B for that grade/term with a note.
    """
    eid = edition.get("id", "")
    if edition.get("grade") is None or edition.get("term") is None:
        return False
    if eid.startswith("pep-zh-2011-"):
        return False
    return True


def pick_target_edition(editions: list[dict], subject: str, grade: int, term: str) -> dict | None:
    candidates = [
        e
        for e in editions
        if e.get("subject") == subject
        and e.get("grade") == grade
        and e.get("term") == term
        and is_nanjing_target_edition(e)
    ]
    if not candidates:
        return None
    # Prefer higher directory quality when multiple editions exist for one slot.
    rank = {"A": 0, "B": 1, "C": 2, "D": 3}
    candidates.sort(key=lambda e: (rank[edition_tier(e)], e.get("id", "")))
    return candidates[0]


def volume_label(subject: str, grade: int, term: str) -> str:
    subj = "语文" if subject == "ZH" else "数学"
    return f"{subj}{grade}年级{term}册"


def unresolved_dispositions(dispositions_doc: dict) -> list[dict]:
    entries = dispositions_doc.get("entries") or dispositions_doc.get("dispositions") or []
    unresolved = []
    for entry in entries:
        status = entry.get("status")
        if status in RESOLVED_DISPOSITIONS:
            continue
        unresolved.append(entry)
    return unresolved


def level_key(grade: int, term: str) -> str:
    return f"{['', '一', '二', '三', '四', '五', '六'][grade]}年{term}"


def build_status() -> dict:
    editions_doc = load_json(ROOT / "backend/data/knowledge-atlas/editions.json")
    catalog = load_json(ROOT / "backend/data/knowledge-atlas/catalog.json")
    taxonomy = load_json(ROOT / "backend/data/knowledge-atlas/taxonomy.json")
    official = load_json(ROOT / "docs/knowledge-atlas/official-sources.json")
    dispositions_path = ROOT / "docs/knowledge-atlas/mapping-dispositions.json"
    dispositions_doc = load_json(dispositions_path) if dispositions_path.exists() else {"entries": []}
    baseline_path = ROOT / "docs/knowledge-atlas/baseline.json"
    baseline = load_json(baseline_path) if baseline_path.exists() else {}

    editions = editions_doc.get("editions") or []
    catalog_entries = catalog.get("entries") or []
    unresolved_maps = unresolved_dispositions(dispositions_doc)
    class_pending = [
        n
        for n in catalog_entries
        if n.get("classification_status") in (None, "pending", "draft", "unclassified")
    ]

    open_issues = [
        issue
        for issue in (official.get("open_issues") or [])
        if issue.get("status") in (None, "pending", "open", "blocked")
    ]

    volumes = []
    tier_counts = Counter()
    for slot in TARGET_VOLUMES:
        subject, grade, term = slot["subject"], slot["grade"], slot["term"]
        edition = pick_target_edition(editions, subject, grade, term)
        tier = edition_tier(edition)
        tier_counts[tier] += 1
        level = level_key(grade, term)
        map_unresolved = [
            m
            for m in unresolved_maps
            if m.get("subject") == subject and m.get("level") == level
        ]
        class_unresolved = [
            n
            for n in class_pending
            if n.get("subject") == subject and n.get("grade") == grade and n.get("term") == term
        ]
        blockers = []
        if edition is None:
            blockers.append(
                {
                    "kind": "missing_nanjing_edition",
                    "note": "南京目标版次尚未建册；需 A/B/C 目录或 D 阻塞单",
                }
            )
        elif tier == "D":
            blockers.append(
                {
                    "kind": "directory_researching_or_empty",
                    "edition_id": edition.get("id"),
                    "note": edition.get("version_note") or edition.get("source_scope") or "无可用 directory_scope",
                }
            )
        elif edition.get("directory_scope") == "unit_outline":
            blockers.append(
                {
                    "kind": "outline_gap",
                    "edition_id": edition.get("id"),
                    "note": "当前为 C 层单元框架；升 A 需出版社/可核验逐课目录",
                }
            )
        if "transition" in (edition or {}).get("id", ""):
            blockers.append(
                {
                    "kind": "transition_not_autumn_new",
                    "edition_id": edition["id"],
                    "note": "春过渡目录可计 B；秋新版需另建 edition，不可混称现行全年目录完成",
                }
            )

        volumes.append(
            {
                "volume": volume_label(subject, grade, term),
                "subject": subject,
                "grade": grade,
                "term": term,
                "edition_id": (edition or {}).get("id"),
                "edition_status": (edition or {}).get("status"),
                "directory_scope": (edition or {}).get("directory_scope"),
                "tier": tier,
                "entry_count": len((edition or {}).get("entries") or []),
                "unresolved_mappings": len(map_unresolved),
                "unresolved_classifications": len(class_unresolved),
                "blockers": blockers,
            }
        )

    # Historical editions present but not counting as Nanjing target fill.
    historical = [
        {
            "id": e["id"],
            "subject": e.get("subject"),
            "grade": e.get("grade"),
            "term": e.get("term"),
            "note": "历史对照目录；不计入南京 2024/苏教目标 24 册填空",
        }
        for e in editions
        if e.get("id", "").startswith("pep-zh-2011-")
    ]
    umbrellas = [
        {
            "id": e["id"],
            "subject": e.get("subject"),
            "status": e.get("status"),
            "entries": len(e.get("entries") or []),
            "note": "umbrella；按册落地前不替代单册目标 edition",
        }
        for e in editions
        if e.get("grade") is None and e.get("id") in ("pep-2022-revised", "sujiao-ma-2022-revised")
    ]

    baseline_open = [
        i
        for i in (baseline.get("issues") or [])
        if i.get("kind") in ("mapping_needs_review", "unmapped_source")
        and i.get("status") == "open"
    ]
    # Prefer disposition ledger whenever it exists — including when unresolved==0
    # (do not use `len(unresolved) or baseline` which treats 0 as missing).
    if dispositions_path.exists():
        unresolved_mappings_total = len(unresolved_maps)
        unresolved_mappings_source = "mapping-dispositions.json"
    else:
        unresolved_mappings_total = len(baseline_open)
        unresolved_mappings_source = "baseline.json open mapping issues"

    return {
        "schema_version": 1,
        "generated_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
        "scope": "M1 directory/mapping/classification only; not body or practice quality",
        "limitations": [
            "只读汇总，不修改数据",
            "目录层级不等于正文或练习合格",
            "历史人教一下等非目标 edition 单独列出，不填南京 24 册空位",
            "映射未决以 mapping-dispositions.json 为准；缺失台账时回退 baseline open issues 计数",
        ],
        "summary": {
            "target_volumes": 24,
            "volumes_with_nanjing_edition": sum(1 for v in volumes if v["edition_id"]),
            "volumes_missing_edition": sum(1 for v in volumes if not v["edition_id"]),
            "tier_counts": dict(sorted(tier_counts.items())),
            "unresolved_mappings_total": unresolved_mappings_total,
            "unresolved_mappings_source": unresolved_mappings_source,
            "unresolved_classifications_total": len(class_pending),
            "taxonomy_classification_status": taxonomy.get("classification_status"),
            "catalog_nodes": len(catalog_entries),
            "official_open_issues": len(open_issues),
            "m1_complete_ready": False,
        },
        "volumes": volumes,
        "historical_non_target_editions": historical,
        "umbrella_editions": umbrellas,
        "blockers_flat": [
            {"volume": v["volume"], **b} for v in volumes for b in v["blockers"]
        ],
        "official_open_issues": open_issues,
        "disposition_status_enum": sorted(RESOLVED_DISPOSITIONS),
    }


def print_human(report: dict) -> None:
    s = report["summary"]
    print("M1 status (read-only)")
    print(f"generated_at: {report['generated_at']}")
    print(
        f"volumes: {s['volumes_with_nanjing_edition']}/{s['target_volumes']} "
        f"with Nanjing edition; missing={s['volumes_missing_edition']}"
    )
    print(f"tiers: {s['tier_counts']}")
    print(
        f"unresolved mappings: {s['unresolved_mappings_total']} "
        f"({s['unresolved_mappings_source']})"
    )
    print(
        f"unresolved classifications: {s['unresolved_classifications_total']} "
        f"/ taxonomy={s['taxonomy_classification_status']}"
    )
    print(f"official open issues: {s['official_open_issues']}")
    print()
    print(
        f"{'volume':<14} {'tier':<4} {'edition':<40} {'map?':>5} {'cls?':>5} blockers"
    )
    for v in report["volumes"]:
        blockers = "; ".join(b["kind"] for b in v["blockers"]) or "-"
        eid = v["edition_id"] or "(none)"
        print(
            f"{v['volume']:<14} {v['tier']:<4} {eid:<40} "
            f"{v['unresolved_mappings']:>5} {v['unresolved_classifications']:>5} {blockers}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print full JSON report instead of human table",
    )
    parser.add_argument(
        "--out",
        type=Path,
        help="Optional path to write JSON report",
    )
    args = parser.parse_args()
    report = build_status()
    # M1 complete gate: all 24 have tier A/B/C/D conclusion with edition or explicit D blocker,
    # zero unresolved dispositions, classifications not pending, and no missing edition without blocker.
    # D with missing edition still lists blocker; complete requires every slot has edition row OR
    # registered researching edition — currently missing_edition counts as not ready.
    summary = report["summary"]
    summary["m1_complete_ready"] = (
        summary["volumes_missing_edition"] == 0
        and summary["unresolved_mappings_total"] == 0
        and summary["unresolved_classifications_total"] == 0
        and all(v["tier"] in ("A", "B", "C", "D") for v in report["volumes"])
    )
    if args.out:
        args.out.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human(report)
        if summary["m1_complete_ready"]:
            print("\nM1 gate: READY (still requires integrity report + progress update)")
        else:
            print("\nM1 gate: NOT READY")


if __name__ == "__main__":
    main()
