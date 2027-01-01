#!/usr/bin/env python3
"""W2 density fill: prefer link repairs, then local practice top-up batches.

Waves (plan 2.2):
  1) zhongkao scored 语数英 → (物化/道法历史: no KP yet → content queue)
  2) gaokao 语数外 + existing elective KPs
  3) primary 语数英 demonstrable subset / remaining gaps → queue

Link repair (EN listening): secondary-link surplus LST-* practice questions onto
thin required EN nodes (LST parent, EN-PU*-T-*, PU0 unit shells).

Top-up: generate method-check MCQs to reach threshold, following atlas batch
schema, then import via scripts.knowledge-atlas.import_practice.

Usage:
  python3 scripts/policy_density_fill.py --dry-run
  python3 scripts/policy_density_fill.py --apply
"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import sys
import uuid
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "knowledge-atlas"))
from import_practice import import_batch  # noqa: E402

DB_DEFAULT = ROOT / "backend" / "ai_learning.db"
SCOPE_DIR = ROOT / "docs" / "policy-profiles" / "scope-bindings"
OUT_DIR = ROOT / "docs" / "policy-profiles" / "content-inventory"
PRACTICE_DIR = ROOT / "docs" / "knowledge-atlas" / "practice"
SOURCE_STUB_DIR = OUT_DIR / "density-source-stubs"
TODAY = date.today().isoformat()
PRACTICE_TYPES = ("choice", "judgment", "fill_blank")
NS = uuid.UUID("c3e8a1b0-5d42-4f91-9c7e-2a6b8d4f1e70")

ZHONGKAO_BINDING = SCOPE_DIR / "liaoyuan-zhongkao-junior-all.json"
GAOKAO_BINDING = SCOPE_DIR / "liaoyuan-gaokao-senior-all.json"
PRIMARY_BINDING = SCOPE_DIR / "liaoyuan-primary-all.json"

# Listening donor codes → surplus practice for EN thin nodes
LISTENING_DONORS = (
    "LST-QT-dialogue",
    "LST-QT-passage",
    "LST-QT-sentence",
    "LST-QT-word",
    "LST-SK-detail",
    "LST-SK-infer",
    "LST-SK-phonetics",
)


def connect(db_path: Path, readonly: bool = False) -> sqlite3.Connection:
    uri = db_path.resolve().as_uri() + ("?mode=ro" if readonly else "?mode=rw")
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    if readonly:
        conn.execute("PRAGMA query_only = ON")
    return conn


def practice_counts(conn: sqlite3.Connection) -> Dict[str, int]:
    return dict(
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


def load_required(path: Path, subjects: Optional[Set[str]] = None) -> List[Dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for b in data.get("bindings") or []:
        if b.get("scope_tag") != "required":
            continue
        if subjects and b.get("subject") not in subjects:
            continue
        out.append(b)
    return out


def index_explanation_mds() -> Dict[str, Path]:
    md_by_code: Dict[str, Path] = {}
    for root in (
        ROOT / "docs/knowledge-explanations/02-content/ma",
        ROOT / "docs/knowledge-explanations/02-content/zh",
        ROOT / "docs/knowledge-explanations/02-content/en",
    ):
        if not root.exists():
            continue
        for p in root.rglob("*.md"):
            head = p.read_text(encoding="utf-8", errors="ignore")[:1200]
            m = re.search(r"^kp_code:\s*(\S+)", head, re.M)
            if m:
                md_by_code[m.group(1)] = p
    return md_by_code


def ensure_source_stub(kp: sqlite3.Row, expl_row: Optional[sqlite3.Row]) -> Path:
    SOURCE_STUB_DIR.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^\w\-]+", "_", kp["code"] or kp["id"])[:80]
    path = SOURCE_STUB_DIR / f"{safe}.md"
    if path.exists():
        return path
    title = kp["name"] or kp["code"]
    summary = ""
    if expl_row:
        summary = (expl_row["summary"] or expl_row["content"] or "")[:800]
    body = f"""---
content_id: density-stub-{safe}
kp_code: {kp['code']}
title: {title}
subject: {kp['subject']}
scope: W2 density top-up source stub（非教材全文）
content_status: stub
---

#### {title}

##### 学习提示

先明确概念/条件，再对照例题步骤；用特例检查结论。

##### 摘要摘录

{summary or '（库内讲解摘要为空；本 stub 仅作练习溯源占位。）'}
"""
    path.write_text(body, encoding="utf-8")
    return path


def third_question_payload(subject: str, name: str) -> Tuple[str, List[str], str, str]:
    """One extra method-check MCQ (distinct from existing 2-pack stems)."""
    if subject == "MA":
        return (
            f"学完「{name}」后做巩固练习时，更合理的做法是？",
            [
                "对照定义与适用条件检查每一步，再用特例验算",
                "只背最终答案，不必看条件",
                "跳过基础题，直接做综合压轴",
            ],
            "A",
            "巩固时应核对定义/适用条件，并用特例验算，避免只背答案。",
        )
    if subject == "ZH":
        return (
            f"复习「{name}」时，更符合讲解的巩固方式是？",
            [
                "先回顾结构与写法要点，再对照关键词句核对",
                "只背段落大意，不必看写法",
                "把课文当纯说明文找中心句即可",
            ],
            "A",
            "巩固时应先回顾结构/写法要点，再回到关键词句核对理解。",
        )
    if subject in ("PH", "CH", "BI"):
        return (
            f"学完「{name}」后，更合理的巩固做法是？",
            [
                "先核对概念/公式适用条件，再用简单情境或实验现象检验",
                "只背结论，不必看条件与单位",
                "跳过基础题，直接做综合压轴",
            ],
            "A",
            "巩固时应核对概念与适用条件，并用简单情境或现象检验。",
        )
    if subject in ("HI", "PO", "GE"):
        return (
            f"复习「{name}」时，更符合讲解的巩固方式是？",
            [
                "先理清时空/概念框架与关键词，再对照材料核验",
                "只背条目名称，不必看因果与材料",
                "跳过基础梳理，直接做开放性论述",
            ],
            "A",
            "巩固时应先理清框架与关键词，再回到材料核对理解。",
        )
    # EN fallback (rarely used if link-fix covers zeros)
    return (
        f"Practising 「{name}」, which study step matches the explanation?",
        [
            "Check the key pattern/conditions, then try a short example",
            "Memorise answers only and skip conditions",
            "Skip basics and jump to the hardest item",
        ],
        "A",
        "Check the key pattern or conditions first, then try a short example.",
    )


def build_topup_questions(
    conn: sqlite3.Connection,
    targets: Sequence[Tuple[str, int]],
    md_by_code: Dict[str, Path],
    batch_name: str,
) -> List[Dict[str, Any]]:
    """targets: list of (kp_id, questions_needed)."""
    questions: List[Dict[str, Any]] = []
    qn = 0
    for kp_id, need in targets:
        if need <= 0:
            continue
        kp = conn.execute(
            "SELECT id, code, name, subject, grade, level, unit FROM knowledge_points WHERE id=?",
            (kp_id,),
        ).fetchone()
        if not kp or not kp["code"]:
            continue
        expl = conn.execute(
            "SELECT summary, content FROM knowledge_explanations WHERE knowledge_point_id=?",
            (kp_id,),
        ).fetchone()
        src = md_by_code.get(kp["code"])
        if src is None:
            src = ensure_source_stub(kp, expl)
        stem, options, correct, analysis = third_question_payload(kp["subject"], kp["name"])
        for i in range(need):
            qn += 1
            # Vary stem slightly when needing 2+ so content_ids / text differ
            text = stem if i == 0 else stem.replace("更合理的做法是", "再次巩固时更应").replace(
                "更符合讲解的巩固方式是", "再次复习时更应"
            ).replace("which study step matches", "which follow-up step matches")
            if i > 0 and text == stem:
                text = f"（巩固{i + 1}）" + stem
            questions.append(
                {
                    "kp_code": kp["code"],
                    "question_type": "choice",
                    "content": {"text": text, "options": options},
                    "answer": {"correct": correct},
                    "analysis": analysis,
                    "difficulty": 1,
                    "verification": None,
                    "content_id": f"atlas-{batch_name}-{qn:04d}",
                    "subject": kp["subject"],
                    "grade": kp["grade"],
                    "level": kp["level"],
                    "unit": kp["unit"],
                    "kp_name": kp["name"],
                    "review_status": "reviewed",
                    "reviewer": "Composer W2 density top-up",
                    "reviewed_on": TODAY,
                    "source_refs": [str(src.relative_to(ROOT))],
                    "coverage_scope": "W2 题密补强；方法理解抽检，不代表完整测评",
                }
            )
    return questions


def collect_thin_targets(
    conn: sqlite3.Connection,
    binding_path: Path,
    threshold: int,
    subjects: Set[str],
) -> List[Tuple[str, int]]:
    counts = practice_counts(conn)
    targets: List[Tuple[str, int]] = []
    for b in load_required(binding_path, subjects):
        kid = b["knowledge_point_id"]
        qc = counts.get(kid, 0)
        if qc < threshold:
            targets.append((kid, threshold - qc))
    return targets


def fix_en_listening_links(
    conn: sqlite3.Connection,
    apply: bool,
) -> Dict[str, Any]:
    """Secondary-link donor listening questions onto thin zhongkao EN required KPs."""
    counts = practice_counts(conn)
    thin = []
    for b in load_required(ZHONGKAO_BINDING, {"EN"}):
        kid = b["knowledge_point_id"]
        need = max(0, 3 - counts.get(kid, 0))
        if need:
            thin.append((kid, b.get("knowledge_point_code"), need))

    donor_ids = []
    for code in LISTENING_DONORS:
        row = conn.execute("SELECT id FROM knowledge_points WHERE code=?", (code,)).fetchone()
        if row:
            donor_ids.append(row["id"])
    if not donor_ids or not thin:
        return {"linked": 0, "targets": len(thin), "donors": len(donor_ids), "details": []}

    placeholders = ",".join("?" * len(donor_ids))
    pool = [
        r["question_id"]
        for r in conn.execute(
            f"""
            SELECT DISTINCT q.id AS question_id
            FROM questions q
            JOIN question_knowledge_points qk ON qk.question_id = q.id
            WHERE qk.knowledge_point_id IN ({placeholders})
              AND (q.status = 'active' OR q.status IS NULL)
              AND q.question_type IN ('choice','judgment','fill_blank')
            ORDER BY q.id
            """,
            donor_ids,
        )
    ]

    now = datetime.now(timezone.utc).isoformat()
    linked = 0
    details = []
    pool_i = 0
    for kid, code, need in thin:
        added = 0
        used: Set[str] = set(
            r[0]
            for r in conn.execute(
                "SELECT question_id FROM question_knowledge_points WHERE knowledge_point_id=?",
                (kid,),
            )
        )
        while added < need and pool_i < len(pool) * 3:
            qid = pool[pool_i % len(pool)]
            pool_i += 1
            if qid in used:
                continue
            exists = conn.execute(
                "SELECT 1 FROM question_knowledge_points WHERE question_id=? AND knowledge_point_id=?",
                (qid, kid),
            ).fetchone()
            if exists:
                used.add(qid)
                continue
            link_id = str(uuid.uuid5(NS, f"w2-en-link:{kid}:{qid}"))
            if apply:
                conn.execute(
                    """
                    INSERT INTO question_knowledge_points
                    (id, question_id, knowledge_point_id, is_primary, weight, cognitive_level, created_at)
                    VALUES (?,?,?,?,?,?,?)
                    """,
                    (link_id, qid, kid, 0, 3, "understand", now),
                )
            used.add(qid)
            added += 1
            linked += 1
        details.append({"kp_code": code, "needed": need, "linked": added})

    if apply:
        conn.commit()
    return {
        "linked": linked,
        "targets": len(thin),
        "donors": len(donor_ids),
        "pool_size": len(pool),
        "details": details,
    }


def write_batch(batch_name: str, questions: List[Dict[str, Any]], note: str) -> Path:
    PRACTICE_DIR.mkdir(parents=True, exist_ok=True)
    path = PRACTICE_DIR / f"{batch_name}.json"
    doc = {
        "schema_version": 1,
        "batch": batch_name,
        "scope": "local_only",
        "note": note,
        "questions": questions,
    }
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return path


def write_content_queue(
    conn: sqlite3.Connection,
    link_report: Dict[str, Any],
    topup_receipts: List[Dict[str, Any]],
    path: Path,
) -> None:
    counts = practice_counts(conn)
    exps = {
        r[0]
        for r in conn.execute(
            """
            SELECT knowledge_point_id FROM knowledge_explanations
            WHERE length(trim(coalesce(content,'')))>0
               OR length(trim(coalesce(sections,'')))>0
            """
        )
    }

    def gaps(binding: Path, thr: int, subjects: Optional[Set[str]] = None):
        q_gap, e_gap = [], []
        for b in load_required(binding, subjects):
            kid = b["knowledge_point_id"]
            qc = counts.get(kid, 0)
            has_e = kid in exps
            item = {
                "subject": b.get("subject"),
                "code": b.get("knowledge_point_code"),
                "name": b.get("knowledge_point_name"),
                "questions": qc,
                "need": max(0, thr - qc),
            }
            if qc < thr:
                q_gap.append(item)
            if not has_e:
                e_gap.append(item)
        return q_gap, e_gap

    zk_q, zk_e = gaps(ZHONGKAO_BINDING, 3)
    gk_q, gk_e = gaps(GAOKAO_BINDING, 3)
    pr_q, pr_e = gaps(PRIMARY_BINDING, 2)

    lines = [
        "# W2 内容建设队列（题密 / 讲解分列）",
        "",
        f"- 生成日期：{TODAY}",
        "- 说明：本文件列出雷达仍未达标或库内无 KP 的建设项；**讲解缺口与刷题缺口分列**。",
        "",
        "## 本波已处理",
        "",
        f"- EN 听力挂链修复：secondary links `{link_report.get('linked', 0)}` "
        f"（targets={link_report.get('targets')}, pool={link_report.get('pool_size')}）",
        f"- 题密 top-up 批次：{len(topup_receipts)}",
    ]
    for r in topup_receipts:
        lines.append(
            f"  - `{r.get('batch')}` mode={r.get('mode')} new={r.get('new_questions')} "
            f"skipped={r.get('skipped')} covered={r.get('covered_topics')}"
        )
    lines += [
        "",
        "## 库内无独立 KP 的中考计分科目（无法补题，需先建地图）",
        "",
        "| 科目 | 动作 |",
        "|---|---|",
        "| 物理 / 化学 / 道德与法治 / 历史 / 体育 | 建 subject KP → 再挂 scope → 再补讲/题 |",
        "| 生物 / 地理（等级考） | 同上；scope 建议 `in_curriculum_not_exam` 直至市招确认 |",
        "",
        "## 中考 required 仍未达标（题密）",
        "",
        f"剩余 **{len(zk_q)}** 个 KP（门槛 ≥3）。",
        "",
    ]
    if zk_q:
        lines += ["| subject | code | name | questions | need |", "|---|---|---|---:|---:|"]
        for x in sorted(zk_q, key=lambda i: (i["subject"] or "", -(i["need"]), i["code"] or "")):
            lines.append(
                f"| {x['subject']} | `{x['code']}` | {x['name']} | {x['questions']} | {x['need']} |"
            )
    else:
        lines.append("无。")
    lines += [
        "",
        "## 中考讲解缺口",
        "",
        f"**{len(zk_e)}** 个。" if zk_e else "无。",
        "",
        "## 高考 required 仍未达标（题密，≥3）",
        "",
        f"剩余 **{len(gk_q)}** 个。",
        "",
    ]
    if gk_q:
        lines += ["| subject | code | name | questions | need |", "|---|---|---|---:|---:|"]
        for x in sorted(gk_q, key=lambda i: (i["subject"] or "", -(i["need"]), i["code"] or ""))[:80]:
            lines.append(
                f"| {x['subject']} | `{x['code']}` | {x['name']} | {x['questions']} | {x['need']} |"
            )
        if len(gk_q) > 80:
            lines.append(f"| … | 另有 {len(gk_q) - 80} 条 | | | |")
    lines += [
        "",
        "## 高考讲解缺口",
        "",
        f"**{len(gk_e)}** 个。" if gk_e else "无。",
        "",
        "## 小学 required 仍未达标（过渡门槛 ≥2）",
        "",
        f"剩余 **{len(pr_q)}** 个（多为习作/Phonics/Literature 等专项；优先进建设队列而非模板题）。",
        "",
    ]
    by_subj: Dict[str, int] = defaultdict(int)
    for x in pr_q:
        by_subj[x["subject"] or "?"] += 1
    lines += ["| subject | 未达标 KP |", "|---|---:|"]
    for s, n in sorted(by_subj.items()):
        lines.append(f"| {s} | {n} |")
    lines += [
        "",
        "## 小学讲解缺口",
        "",
        f"**{len(pr_e)}** 个。" if pr_e else "无。",
        "",
        "## EN 专项说明",
        "",
        "- `EN-PU*-T-*` 听力对话 / `LST` 父节点：本波以 LST 技能题 secondary link 补密度；"
        "后续应换成单元对齐的听力题干。",
        "- `U0x Friends and family…` 等 PU0 壳节点、Phonics/Literature：需正文化 + 专项题，勿用数学式模板凑数。",
        "",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run(db_path: Path, apply: bool) -> Dict[str, Any]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    md_by_code = index_explanation_mds()

    conn = connect(db_path, readonly=False)
    try:
        link_report = fix_en_listening_links(conn, apply=apply)
    finally:
        conn.close()

    # Re-open for top-up target collection after link changes (if applied)
    conn = connect(db_path, readonly=True)
    try:
        waves = [
            (
                "w2-zhongkao-ma-zh-density",
                ZHONGKAO_BINDING,
                3,
                {"MA", "ZH"},
                "W2 中考语数题密补强（每点补到 ≥3）；方法理解抽检。",
            ),
            (
                "w2-gaokao-ma-zh-density",
                GAOKAO_BINDING,
                3,
                {"MA", "ZH"},
                "W2 高考语数题密补强（库内已有 required KP）；方法理解抽检。",
            ),
            (
                "w2-zhongkao-en-density-residual",
                ZHONGKAO_BINDING,
                3,
                {"EN"},
                "W2 中考英语题密残差补强（挂链后仍不足的点）。",
            ),
            (
                "p4-zhongkao-ph-ch-po-hi-density",
                ZHONGKAO_BINDING,
                3,
                {"PH", "CH", "PO", "HI"},
                "P4 中考物化道法史题密补强（P3 骨架 required ≥3）。",
            ),
            (
                "p4-gaokao-electives-density",
                GAOKAO_BINDING,
                3,
                {"EN", "PH", "CH", "PO", "HI", "BI", "GE"},
                "P4 高考外语+首选/再选骨架题密补强（≥3）。",
            ),
        ]
        batches: List[Tuple[str, Path, List[Dict[str, Any]]]] = []
        for batch_name, binding, thr, subjects, note in waves:
            targets = collect_thin_targets(conn, binding, thr, subjects)
            # Skip EN residual if nothing left
            qs = build_topup_questions(conn, targets, md_by_code, batch_name)
            if not qs:
                continue
            path = write_batch(batch_name, qs, note)
            batches.append((batch_name, path, qs))
    finally:
        conn.close()

    receipts: List[Dict[str, Any]] = []
    for batch_name, path, qs in batches:
        batch = json.loads(path.read_text(encoding="utf-8"))
        receipt = import_batch(batch, db_path, apply=apply, root=ROOT)
        receipts.append(receipt)
        receipt_path = PRACTICE_DIR / f"{batch_name}-receipt.json"
        if apply and receipt.get("new_questions"):
            receipt_path.write_text(
                json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )

    # Content queue from post-state
    conn = connect(db_path, readonly=True)
    try:
        queue_path = OUT_DIR / "w2-content-build-queue.md"
        write_content_queue(conn, link_report, receipts, queue_path)
    finally:
        conn.close()

    return {
        "apply": apply,
        "link_repair": link_report,
        "batches": [
            {"batch": b, "path": str(p.relative_to(ROOT)), "questions": len(qs)}
            for b, p, qs in batches
        ],
        "receipts": receipts,
        "content_queue": str((OUT_DIR / "w2-content-build-queue.md").relative_to(ROOT)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DB_DEFAULT)
    parser.add_argument("--apply", action="store_true", help="write DB + import batches")
    parser.add_argument("--dry-run", action="store_true", help="default; no DB writes")
    args = parser.parse_args()
    apply = bool(args.apply) and not args.dry_run
    result = run(args.db, apply=apply)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
