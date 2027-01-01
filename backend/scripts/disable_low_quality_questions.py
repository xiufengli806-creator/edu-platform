#!/usr/bin/env python3
"""
C1 随手练清洗：低质量英语题下架脚本

背景（2026-09-18 诊断）：
  questions 表 EN 共 941 题，其中：
  - crawl_import 290 题：OCR 直接导入未清洗（227 无答案 + 63 选项错乱）
  - short_answer 152 题：多为连线/书写题，无法自动判分
  - 听录音题：App 无音频，不可作答
  - 看图类无图题：图片未入库，脱离图片无法作答

处理策略（用户已确认）：
  - 不删除，questions 表新增 status/disabled_reason 字段，标记 disabled 下架
  - 出题路由过滤 status='disabled' 的题，存量会话判分不受影响

用法：
  python scripts/disable_low_quality_questions.py           # dry-run 只报告
  python scripts/disable_low_quality_questions.py --apply   # 实际写库
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "ai_learning.db"
APPLY = "--apply" in sys.argv

# ---- 下架规则（按顺序匹配，记录第一条命中原因）----
AUDIO_RE = re.compile(r"听录音|Listen to the (recording|tape)|听一遍录音|听一听")
IMAGE_RE = re.compile(r"看图|看图片|与相应的图片|图片.{0,6}(一致|相连)|连线|四线三格|手写体|规范书写|根据图片|按图片")


def classify(row):
    """返回 (status, reason)；reason 为空表示保留 active"""
    qtype, source, content_raw, answer_raw = row
    try:
        content = json.loads(content_raw or "{}")
    except (ValueError, TypeError):
        content = {}
    try:
        answer = json.loads(answer_raw or "{}")
    except (ValueError, TypeError):
        answer = {}

    text = content.get("text") or ""
    images = content.get("images") or []
    correct = (answer.get("correct") or "").strip() if isinstance(answer, dict) else ""

    # R1: 无答案（任何来源兜底）
    if not correct:
        return "disabled", "no_answer"
    # R2: crawl_import 未清洗脏数据（含选项错乱）
    if source == "crawl_import":
        return "disabled", "crawl_import_dirty"
    # R3: short_answer 不可自动判分
    if qtype == "short_answer":
        return "disabled", "no_auto_grading"
    # R4: 听力依赖题（App 无音频）
    if AUDIO_RE.search(text):
        return "disabled", "audio_dependent"
    # R5: 图片依赖但图片未入库
    if IMAGE_RE.search(text) and not images:
        return "disabled", "image_missing"
    return "active", ""


def main():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # 1) 幂等加列
    cols = {r[1] for r in cur.execute("PRAGMA table_info(questions)")}
    if "status" not in cols:
        cur.execute("ALTER TABLE questions ADD COLUMN status VARCHAR(20) DEFAULT 'active'")
        print("[schema] 已新增 questions.status 列")
    if "disabled_reason" not in cols:
        cur.execute("ALTER TABLE questions ADD COLUMN disabled_reason VARCHAR(50)")
        print("[schema] 已新增 questions.disabled_reason 列")

    # 2) 逐条分类（仅 EN；其他学科统一补 active）
    rows = cur.execute(
        "SELECT id, question_type, source, content, answer FROM questions WHERE subject='EN'"
    ).fetchall()

    updates = []           # (status, reason, id)
    stats = {}             # reason -> count
    kept_by_type = {}      # question_type -> keep count
    for qid, qtype, source, content_raw, answer_raw in rows:
        status, reason = classify((qtype, source, content_raw, answer_raw))
        stats[reason or "KEEP active"] = stats.get(reason or "KEEP active", 0) + 1
        if status == "active":
            kept_by_type[qtype] = kept_by_type.get(qtype, 0) + 1
        updates.append((status, reason or None, qid))

    # 3) 报告
    print(f"\n== EN 共 {len(rows)} 题 ==")
    for reason, cnt in sorted(stats.items(), key=lambda x: -x[1]):
        print(f"  {reason:28s} {cnt}")
    print(f"\n保留可用题按题型：{kept_by_type}")

    if not APPLY:
        print("\n[dry-run] 未写库。加 --apply 执行。")
        conn.close()
        return

    # 4) 写库：EN 按分类结果；非 EN 全部 active
    cur.executemany(
        "UPDATE questions SET status=?, disabled_reason=? WHERE id=?", updates
    )
    cur.execute(
        "UPDATE questions SET status='active', disabled_reason=NULL "
        "WHERE subject != 'EN' AND (status IS NULL OR status != 'active')"
    )
    conn.commit()

    # 5) 验证
    print("\n[apply] 写库完成，验证：")
    for r in cur.execute(
        "SELECT status, disabled_reason, COUNT(*) FROM questions "
        "WHERE subject='EN' GROUP BY 1,2 ORDER BY 3 DESC"
    ):
        print(f"  {r[0]:8s} {str(r[1] or '-'):24s} {r[2]}")
    total_active = cur.execute(
        "SELECT COUNT(*) FROM questions WHERE subject='EN' AND status='active'"
    ).fetchone()[0]
    print(f"\nEN 可用题（active）: {total_active} / {len(rows)}")
    conn.close()


if __name__ == "__main__":
    main()
