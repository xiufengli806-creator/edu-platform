#!/usr/bin/env python3
"""W2 density radar: question count + explanation coverage for main-path scope KPs.

Reads Liaoyuan zhongkao / gaokao / primary scope-bindings and local ai_learning.db.
Writes a reviewable total table + per-subject sorted detail under
docs/policy-profiles/content-inventory/.

Usage:
  python3 scripts/policy_density_radar.py
  python3 scripts/policy_density_radar.py --label baseline
  python3 scripts/policy_density_radar.py --label after-fill
"""
from __future__ import annotations

import argparse
import csv
import json
import sqlite3
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DB_DEFAULT = ROOT / "backend" / "ai_learning.db"
SCOPE_DIR = ROOT / "docs" / "policy-profiles" / "scope-bindings"
OUT_DIR = ROOT / "docs" / "policy-profiles" / "content-inventory"

PRACTICE_TYPES = ("choice", "judgment", "fill_blank")

# Main-path profiles → binding files (draft_unverified ok)
PROFILES: List[Dict[str, Any]] = [
    {
        "profile_id": "liaoyuan-zhongkao-2025-2026",
        "label_zh": "辽源中考",
        "binding": "liaoyuan-zhongkao-junior-all.json",
        "threshold": 3,
        "threshold_note": "升学主路径 ≥3",
        "scope_tags": ("required",),
        "priority_subjects": ("ZH", "MA", "EN", "PH", "CH", "PO", "HI"),
    },
    {
        "profile_id": "liaoyuan-gaokao-2025-2026",
        "label_zh": "辽源高考",
        "binding": "liaoyuan-gaokao-senior-all.json",
        "threshold": 3,
        "threshold_note": "升学主路径 ≥3",
        "scope_tags": ("required",),
        "priority_subjects": ("ZH", "MA", "EN", "PH", "HI", "CH", "BI", "PO", "GE"),
    },
    {
        "profile_id": "liaoyuan-primary-curriculum-2025-2026",
        "label_zh": "辽源小学课标",
        "binding": "liaoyuan-primary-all.json",
        "threshold": 2,
        "threshold_note": "小学过渡门槛 ≥2（正式升学门槛仍按 ≥3 单列）",
        "threshold_formal": 3,
        "scope_tags": ("required",),
        "priority_subjects": ("ZH", "MA", "EN"),
    },
]

SUBJECT_ORDER = {
    "ZH": 0,
    "MA": 1,
    "EN": 2,
    "PH": 3,
    "CH": 4,
    "PO": 5,
    "HI": 6,
    "BI": 7,
    "GE": 8,
}


def connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path.resolve().as_uri() + "?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA query_only = ON")
    return conn


def load_counts(conn: sqlite3.Connection) -> Tuple[Dict[str, int], Dict[str, bool], Dict[str, Dict[str, Any]]]:
    qcounts = dict(
        conn.execute(
            f"""
            SELECT qk.knowledge_point_id, COUNT(DISTINCT q.id)
            FROM question_knowledge_points qk
            JOIN questions q ON q.id = qk.question_id
            WHERE (q.status = 'active' OR q.status IS NULL)
              AND q.question_type IN ({",".join("?" * len(PRACTICE_TYPES))})
            GROUP BY qk.knowledge_point_id
            """,
            PRACTICE_TYPES,
        )
    )
    # Non-empty explanation body (content or sections)
    exps = {
        r[0]: True
        for r in conn.execute(
            """
            SELECT knowledge_point_id FROM knowledge_explanations
            WHERE length(trim(coalesce(content, ''))) > 0
               OR length(trim(coalesce(sections, ''))) > 0
            """
        )
    }
    kps = {
        r["id"]: dict(r)
        for r in conn.execute(
            "SELECT id, code, name, subject, grade, level, unit FROM knowledge_points"
        )
    }
    return qcounts, exps, kps


def iter_bindings(path: Path, scope_tags: Iterable[str]) -> List[Dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    tags = set(scope_tags)
    return [b for b in data.get("bindings") or [] if b.get("scope_tag") in tags]


def analyze_profile(
    cfg: Dict[str, Any],
    qcounts: Dict[str, int],
    exps: Dict[str, bool],
    kps: Dict[str, Dict[str, Any]],
) -> Dict[str, Any]:
    path = SCOPE_DIR / cfg["binding"]
    bindings = iter_bindings(path, cfg["scope_tags"])
    thr = int(cfg["threshold"])
    thr_formal = int(cfg.get("threshold_formal") or thr)

    rows: List[Dict[str, Any]] = []
    for b in bindings:
        kid = b["knowledge_point_id"]
        kp = kps.get(kid) or {}
        qc = int(qcounts.get(kid, 0))
        has_exp = bool(exps.get(kid))
        subject = b.get("subject") or kp.get("subject") or "?"
        grade = b.get("grade") if b.get("grade") is not None else kp.get("grade")
        meet = qc >= thr
        meet_formal = qc >= thr_formal
        gap_q = max(0, thr - qc)
        rows.append(
            {
                "profile_id": cfg["profile_id"],
                "profile_label": cfg["label_zh"],
                "binding_id": b.get("binding_id"),
                "knowledge_point_id": kid,
                "knowledge_point_code": b.get("knowledge_point_code") or kp.get("code"),
                "knowledge_point_name": b.get("knowledge_point_name") or kp.get("name"),
                "subject": subject,
                "grade": grade,
                "level": kp.get("level"),
                "unit": kp.get("unit"),
                "scope_tag": b.get("scope_tag"),
                "question_count": qc,
                "has_explanation": has_exp,
                "threshold": thr,
                "meets_threshold": meet,
                "threshold_formal": thr_formal,
                "meets_formal_threshold": meet_formal,
                "questions_needed": gap_q,
                "gap_kind": (
                    "both"
                    if (not meet and not has_exp)
                    else ("question" if not meet else ("explanation" if not has_exp else "ok"))
                ),
            }
        )

    by_subject: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {
            "n": 0,
            "meet": 0,
            "meet_formal": 0,
            "q0": 0,
            "exp_miss": 0,
            "both_miss": 0,
            "sum_q": 0,
            "need_q": 0,
        }
    )
    for r in rows:
        s = by_subject[r["subject"]]
        s["n"] += 1
        s["sum_q"] += r["question_count"]
        s["need_q"] += r["questions_needed"]
        if r["meets_threshold"]:
            s["meet"] += 1
        if r["meets_formal_threshold"]:
            s["meet_formal"] += 1
        if r["question_count"] == 0:
            s["q0"] += 1
        if not r["has_explanation"]:
            s["exp_miss"] += 1
        if r["gap_kind"] == "both":
            s["both_miss"] += 1

    subject_summary = []
    for subject, s in sorted(
        by_subject.items(), key=lambda kv: (SUBJECT_ORDER.get(kv[0], 99), kv[0])
    ):
        n = s["n"] or 1
        subject_summary.append(
            {
                "subject": subject,
                "required_kps": s["n"],
                "meet_threshold": s["meet"],
                "meet_pct": round(100.0 * s["meet"] / s["n"], 1) if s["n"] else 0.0,
                "meet_formal_threshold": s["meet_formal"],
                "meet_formal_pct": round(100.0 * s["meet_formal"] / s["n"], 1) if s["n"] else 0.0,
                "q0": s["q0"],
                "explanation_missing": s["exp_miss"],
                "both_missing": s["both_miss"],
                "avg_questions": round(s["sum_q"] / n, 2) if s["n"] else 0.0,
                "questions_needed_to_threshold": s["need_q"],
                "threshold": thr,
                "threshold_formal": thr_formal,
            }
        )

    # Priority subject rollup (语数英)
    pri = set(cfg.get("priority_subjects") or ())
    pri_rows = [r for r in rows if r["subject"] in pri] if pri else rows
    pri_meet = sum(1 for r in pri_rows if r["meets_threshold"])
    return {
        "profile_id": cfg["profile_id"],
        "label_zh": cfg["label_zh"],
        "binding_file": cfg["binding"],
        "threshold": thr,
        "threshold_formal": thr_formal,
        "threshold_note": cfg["threshold_note"],
        "scope_tags": list(cfg["scope_tags"]),
        "totals": {
            "required_kps": len(rows),
            "meet_threshold": sum(1 for r in rows if r["meets_threshold"]),
            "meet_pct": round(100.0 * sum(1 for r in rows if r["meets_threshold"]) / len(rows), 1)
            if rows
            else 0.0,
            "explanation_missing": sum(1 for r in rows if not r["has_explanation"]),
            "question_gap_kps": sum(1 for r in rows if not r["meets_threshold"]),
            "priority_subjects": sorted(pri),
            "priority_required_kps": len(pri_rows),
            "priority_meet_threshold": pri_meet,
            "priority_meet_pct": round(100.0 * pri_meet / len(pri_rows), 1) if pri_rows else 0.0,
        },
        "by_subject": subject_summary,
        "rows": rows,
    }


def write_markdown(report: Dict[str, Any], path: Path) -> None:
    lines: List[str] = []
    lines.append(f"# 全科题密与讲解雷达 — {report['label']}")
    lines.append("")
    lines.append(f"- 生成时间：`{report['generated_at']}`")
    lines.append(f"- 数据库：`{report['database']}`")
    lines.append(f"- 练习题型：`{', '.join(PRACTICE_TYPES)}`（active）")
    lines.append("- 讲解判定：`knowledge_explanations` 的 content/sections 非空")
    lines.append("- Profile 状态保持 draft / draft_unverified（本报告不改 active）")
    lines.append("")
    lines.append("## 总表")
    lines.append("")
    lines.append(
        "| 学段 | profile | 门槛 | required KP | 达标 | 达标% | 语数英达标% | 讲解缺失 | 题密缺口 KP |"
    )
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for p in report["profiles"]:
        t = p["totals"]
        lines.append(
            f"| {p['label_zh']} | `{p['profile_id']}` | ≥{p['threshold']} | "
            f"{t['required_kps']} | {t['meet_threshold']} | {t['meet_pct']}% | "
            f"{t['priority_meet_pct']}% | {t['explanation_missing']} | {t['question_gap_kps']} |"
        )
    lines.append("")

    for p in report["profiles"]:
        lines.append(f"## {p['label_zh']}（`{p['profile_id']}`）")
        lines.append("")
        lines.append(f"- 绑定文件：`scope-bindings/{p['binding_file']}`")
        lines.append(f"- {p['threshold_note']}")
        if p["threshold_formal"] != p["threshold"]:
            lines.append(
                f"- 正式升学门槛 ≥{p['threshold_formal']} 单列（meet_formal_* 列）"
            )
        lines.append("")
        lines.append("### 按学科汇总（学科排序）")
        lines.append("")
        hdr = (
            "| subject | required | 达标 | 达标% | q=0 | 讲解缺失 | 双缺 | 均题量 | 待补题数 |"
        )
        sep = "|---|---:|---:|---:|---:|---:|---:|---:|---:|"
        if p["threshold_formal"] != p["threshold"]:
            hdr = (
                "| subject | required | 达标(≥"
                + str(p["threshold"])
                + ") | 达标% | 正式≥"
                + str(p["threshold_formal"])
                + " | 正式% | q=0 | 讲解缺失 | 双缺 | 均题量 | 待补题数 |"
            )
            sep = "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"
        lines.append(hdr)
        lines.append(sep)
        for s in p["by_subject"]:
            if p["threshold_formal"] != p["threshold"]:
                lines.append(
                    f"| {s['subject']} | {s['required_kps']} | {s['meet_threshold']} | "
                    f"{s['meet_pct']}% | {s['meet_formal_threshold']} | {s['meet_formal_pct']}% | "
                    f"{s['q0']} | {s['explanation_missing']} | {s['both_missing']} | "
                    f"{s['avg_questions']} | {s['questions_needed_to_threshold']} |"
                )
            else:
                lines.append(
                    f"| {s['subject']} | {s['required_kps']} | {s['meet_threshold']} | "
                    f"{s['meet_pct']}% | {s['q0']} | {s['explanation_missing']} | "
                    f"{s['both_missing']} | {s['avg_questions']} | "
                    f"{s['questions_needed_to_threshold']} |"
                )
        lines.append("")

        # Question gaps vs explanation gaps (separate lists)
        q_gaps = [r for r in p["rows"] if not r["meets_threshold"]]
        e_gaps = [r for r in p["rows"] if not r["has_explanation"]]
        lines.append("### 题密缺口（与讲解缺口分列）")
        lines.append("")
        lines.append(f"题密未达标 KP：**{len(q_gaps)}**；讲解缺失 KP：**{len(e_gaps)}**。")
        lines.append("")
        if e_gaps:
            lines.append("#### 讲解缺口清单")
            lines.append("")
            lines.append("| subject | grade | code | name | questions |")
            lines.append("|---|---|---|---|---:|")
            for r in sorted(
                e_gaps,
                key=lambda x: (SUBJECT_ORDER.get(x["subject"], 99), x["subject"], x["grade"] or 0, x["knowledge_point_code"] or ""),
            ):
                lines.append(
                    f"| {r['subject']} | {r['grade']} | `{r['knowledge_point_code']}` | "
                    f"{r['knowledge_point_name']} | {r['question_count']} |"
                )
            lines.append("")
        else:
            lines.append("讲解缺口清单：无（本 profile required 均有非空讲解）。")
            lines.append("")

        lines.append("#### 题密缺口明细（按学科 → 缺口题数 → code）")
        lines.append("")
        lines.append(
            "| subject | grade | code | name | questions | need | has_explanation |"
        )
        lines.append("|---|---|---|---|---:|---:|---|")
        for r in sorted(
            q_gaps,
            key=lambda x: (
                SUBJECT_ORDER.get(x["subject"], 99),
                x["subject"],
                -x["questions_needed"],
                x["grade"] or 0,
                x["knowledge_point_code"] or "",
            ),
        ):
            lines.append(
                f"| {r['subject']} | {r['grade']} | `{r['knowledge_point_code']}` | "
                f"{r['knowledge_point_name']} | {r['question_count']} | "
                f"{r['questions_needed']} | {'Y' if r['has_explanation'] else 'N'} |"
            )
        lines.append("")

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_csv(report: Dict[str, Any], path: Path) -> None:
    fields = [
        "profile_id",
        "profile_label",
        "subject",
        "grade",
        "level",
        "unit",
        "scope_tag",
        "knowledge_point_code",
        "knowledge_point_name",
        "knowledge_point_id",
        "question_count",
        "has_explanation",
        "threshold",
        "meets_threshold",
        "threshold_formal",
        "meets_formal_threshold",
        "questions_needed",
        "gap_kind",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for p in report["profiles"]:
            for r in sorted(
                p["rows"],
                key=lambda x: (
                    SUBJECT_ORDER.get(x["subject"], 99),
                    x["subject"],
                    x["grade"] or 0,
                    x["knowledge_point_code"] or "",
                ),
            ):
                w.writerow(r)


def write_summary_json(report: Dict[str, Any], path: Path) -> None:
    slim = {
        "schema_version": 1,
        "generated_at": report["generated_at"],
        "label": report["label"],
        "database": report["database"],
        "profiles": [
            {
                "profile_id": p["profile_id"],
                "label_zh": p["label_zh"],
                "binding_file": p["binding_file"],
                "threshold": p["threshold"],
                "threshold_formal": p["threshold_formal"],
                "totals": p["totals"],
                "by_subject": p["by_subject"],
            }
            for p in report["profiles"]
        ],
    }
    path.write_text(json.dumps(slim, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(db_path: Path, label: str) -> Dict[str, Any]:
    conn = connect(db_path)
    try:
        qcounts, exps, kps = load_counts(conn)
        profiles = [analyze_profile(cfg, qcounts, exps, kps) for cfg in PROFILES]
    finally:
        conn.close()
    rel_db = str(db_path.relative_to(ROOT)) if db_path.is_relative_to(ROOT) else str(db_path)
    return {
        "schema_version": 1,
        "label": label,
        "generated_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(),
        "database": rel_db,
        "profiles": profiles,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DB_DEFAULT)
    parser.add_argument("--label", default="latest", help="filename suffix, e.g. baseline / after-fill")
    parser.add_argument("--out-dir", type=Path, default=OUT_DIR)
    args = parser.parse_args()

    report = build(args.db, args.label)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"density-radar-{args.label}"
    md_path = args.out_dir / f"{stem}.md"
    csv_path = args.out_dir / f"{stem}.csv"
    json_path = args.out_dir / f"{stem}-summary.json"
    write_markdown(report, md_path)
    write_csv(report, csv_path)
    write_summary_json(report, json_path)

    # Console rollup for CI / agent logs
    print(json.dumps(
        {
            "label": args.label,
            "outputs": {
                "markdown": str(md_path.relative_to(ROOT)),
                "csv": str(csv_path.relative_to(ROOT)),
                "summary": str(json_path.relative_to(ROOT)),
            },
            "profiles": [
                {
                    "profile_id": p["profile_id"],
                    "threshold": p["threshold"],
                    "totals": p["totals"],
                    "by_subject": [
                        {
                            "subject": s["subject"],
                            "required_kps": s["required_kps"],
                            "meet_threshold": s["meet_threshold"],
                            "meet_pct": s["meet_pct"],
                        }
                        for s in p["by_subject"]
                    ],
                }
                for p in report["profiles"]
            ],
        },
        ensure_ascii=False,
        indent=2,
    ))


if __name__ == "__main__":
    main()
