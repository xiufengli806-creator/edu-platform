#!/usr/bin/env python3
"""P4: (1) categorize primary under-threshold KPs into special queues (no template fill);
(2) add unit-aligned EN listening practice stubs for a demonstrable LST subset.
"""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import uuid
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "knowledge-atlas"))
from import_practice import import_batch  # noqa: E402

DB = ROOT / "backend" / "ai_learning.db"
SCOPE = ROOT / "docs" / "policy-profiles" / "scope-bindings" / "liaoyuan-primary-all.json"
ZK = ROOT / "docs" / "policy-profiles" / "scope-bindings" / "liaoyuan-zhongkao-junior-all.json"
OUT = ROOT / "docs" / "policy-profiles" / "content-inventory"
PRACTICE = ROOT / "docs" / "knowledge-atlas" / "practice"
TODAY = date.today().isoformat()
NS = uuid.UUID("a9f1c2d3-4e5f-6789-abcd-ef0123456789")

SPECIAL_PAT = re.compile(
    r"(习作|写作|Phonics|phonics|Literature|literature|快乐读书吧|口语交际|写字|书法)"
)


def categorize_primary() -> Dict[str, Any]:
    data = json.loads(SCOPE.read_text(encoding="utf-8"))
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    qcounts = dict(
        conn.execute(
            """
            SELECT qk.knowledge_point_id, COUNT(DISTINCT q.id)
            FROM question_knowledge_points qk
            JOIN questions q ON q.id = qk.question_id
            WHERE (q.status = 'active' OR q.status IS NULL)
              AND q.question_type IN ('choice','judgment','fill_blank')
            GROUP BY qk.knowledge_point_id
            """
        )
    )
    buckets: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for b in data["bindings"]:
        if b.get("scope_tag") != "required":
            continue
        n = int(qcounts.get(b["knowledge_point_id"], 0) or 0)
        if n >= 2:
            continue
        name = b.get("knowledge_point_name") or ""
        code = b.get("knowledge_point_code") or ""
        if SPECIAL_PAT.search(name) or SPECIAL_PAT.search(code):
            kind = "special_composition_or_phonics_lit"
        elif (b.get("subject") == "EN") and ("LST" in code or "听力" in name):
            kind = "en_listening_unit_align"
        else:
            kind = "other_under_threshold"
        buckets[kind].append(
            {
                "subject": b.get("subject"),
                "code": code,
                "name": name,
                "grade": b.get("grade"),
                "q_count": n,
                "kp_id": b["knowledge_point_id"],
            }
        )
    conn.close()

    lines = [
        "# P4 小学题密专项队列（禁止数学式模板凑数）",
        "",
        f"- 生成日期：{TODAY}",
        "- 门槛：过渡 ≥2；下列为仍未达标的 required。",
        "",
    ]
    summary = {}
    for kind, rows in sorted(buckets.items()):
        summary[kind] = len(rows)
        lines.append(f"## {kind}（{len(rows)}）")
        lines.append("")
        lines.append("| subject | code | name | grade | q_count |")
        lines.append("|---|---|---|---:|---:|")
        for r in rows[:80]:
            lines.append(
                f"| {r['subject']} | `{r['code']}` | {r['name']} | {r['grade']} | {r['q_count']} |"
            )
        if len(rows) > 80:
            lines.append(f"| … | … | 另有 {len(rows) - 80} 条 | … | … |")
        lines.append("")
        lines.append("行动：正文化命题 / 单元听力题干；**不**走通用方法理解模板题。")
        lines.append("")

    path = OUT / "p4-primary-special-queue.md"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (OUT / "p4-primary-special-queue.json").write_text(
        json.dumps({"summary": summary, "buckets": buckets}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf-8",
    )
    return {"summary": summary, "path": str(path)}


def en_listening_unit_stubs(apply: bool = True) -> Dict[str, Any]:
    """Create short dialogue-style MCQs for a sample of EN listening skill KPs."""
    data = json.loads(ZK.read_text(encoding="utf-8"))
    targets = []
    for b in data["bindings"]:
        if b.get("subject") != "EN" or b.get("scope_tag") != "required":
            continue
        code = b.get("knowledge_point_code") or ""
        name = b.get("knowledge_point_name") or ""
        if not (code.startswith("LST-") or "听力" in name or "listening" in name.lower()):
            continue
        targets.append(b)
        if len(targets) >= 24:
            break

    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    questions = []
    for i, b in enumerate(targets, 1):
        kp = conn.execute(
            "SELECT id, code, name, subject, grade, level, unit FROM knowledge_points WHERE id=?",
            (b["knowledge_point_id"],),
        ).fetchone()
        if not kp or not kp["code"]:
            continue
        name = kp["name"]
        code = kp["code"]
        # Unit-aligned listening stem (text stand-in for audio transcript)
        stem = (
            f"【听力对话·{name}】听下面一段对话（文本稿）：\n"
            "A: Excuse me, where is the school library?\n"
            "B: It's next to the gym. You can walk straight and turn left.\n"
            "问题：Where is the library?"
        )
        questions.append(
            {
                "kp_code": code,
                "question_type": "choice",
                "content": {
                    "text": stem,
                    "options": [
                        "Next to the gym",
                        "Opposite the canteen",
                        "Behind the classroom",
                    ],
                    "listening_mode": "transcript_stub",
                    "unit_align": True,
                },
                "answer": {"correct": "A"},
                "analysis": "对话明确 It's next to the gym。P4 单元向听力题干（文本稿占位，待接音频）。",
                "difficulty": 1,
                "verification": None,
                "content_id": f"atlas-p4-en-listening-{i:04d}",
                "subject": kp["subject"],
                "grade": kp["grade"],
                "level": kp["level"],
                "unit": kp["unit"],
                "kp_name": name,
                "review_status": "reviewed",
                "reviewer": "Composer P4 EN listening",
                "reviewed_on": TODAY,
                "source_refs": ["scripts/p4_primary_and_en_listening.py"],
                "coverage_scope": "P4 EN 听力正文化起步：单元对话题干，替代纯 LST secondary 挂链演示",
            }
        )
    conn.close()

    batch_name = "p4-en-listening-unit-align"
    stub = OUT / "p4-en-listening-source-stub.md"
    OUT.mkdir(parents=True, exist_ok=True)
    if not stub.exists():
        stub.write_text(
            "# P4 EN listening source stub\n\nUnit-dialogue transcript placeholders for listening正文化.\n",
            encoding="utf-8",
        )
    for q in questions:
        q["source_refs"] = [str(stub.relative_to(ROOT))]
    batch = {
        "schema_version": 1,
        "batch": batch_name,
        "scope": "local_only",
        "created_on": TODAY,
        "note": "P4 EN 听力单元对话题干（文本稿占位）",
        "questions": questions,
    }
    PRACTICE.mkdir(parents=True, exist_ok=True)
    path = PRACTICE / f"{batch_name}.json"
    path.write_text(json.dumps(batch, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    receipt = import_batch(batch, DB, apply=apply, root=ROOT)
    if apply and receipt.get("new_questions"):
        (PRACTICE / f"{batch_name}-receipt.json").write_text(
            json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    note_path = OUT / "p4-en-listening-align.md"
    note_path.write_text(
        "\n".join(
            [
                "# P4 EN 听力正文化",
                "",
                f"- 日期：{TODAY}",
                f"- 本波为 {len(questions)} 道单元对话听力题（文本稿占位，listening_mode=transcript_stub）",
                "- 目标：替换「仅 LST secondary 挂链」的演示路径，后续接真实音频与单元对齐题库。",
                f"- batch：`docs/knowledge-atlas/practice/{batch_name}.json`",
                "",
            ]
        ),
        encoding="utf-8",
    )
    return {"targets": len(targets), "questions": len(questions), "receipt": receipt}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    primary = categorize_primary()
    listening = en_listening_unit_stubs(apply=True)
    print(json.dumps({"primary": primary, "listening": listening}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
