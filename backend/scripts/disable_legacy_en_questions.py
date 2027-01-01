"""
C1 续：英语随手练旧题整体下架（改用新模板生题后，遗留题库全部停用）

背景：样板题规范 v0.3（24 模板）已定，31 道样例经浏览器校验通过。
用户决定：旧方式产生的 EN 题库（llm_import / crawl_import / ai_generate / json_import）
整体下架，之后一律用新模板生成，质量更可控。

只下架 LEGACY_SOURCES 四类来源，且跳过已 disabled 的题（幂等）：
- 绝不触碰 source='sample_v2'（新模板题）
- 绝不触碰 subject!='EN'（如 subject='英语' 的 PU0 种子题、数学/语文等）
- 不删除，仅置 status='disabled' + disabled_reason='replaced_by_template'（可回滚）

运行:
  cd backend
  python scripts/disable_legacy_en_questions.py            # dry-run 预览
  python scripts/disable_legacy_en_questions.py --apply    # 正式写库（请先备份）
"""
import argparse
import sqlite3
import sys
from datetime import datetime

DB_PATH = "ai_learning.db"
SUBJECT = "EN"
LEGACY_SOURCES = ("llm_import", "crawl_import", "ai_generate", "json_import")
REASON = "replaced_by_template"


def preview(cur):
    cur.execute(
        """SELECT source, question_type, COUNT(*) FROM questions
           WHERE subject=? AND source IN ({}) AND COALESCE(status,'active')!='disabled'
           GROUP BY source, question_type ORDER BY source""".format(
            ",".join("?" * len(LEGACY_SOURCES))),
        (SUBJECT, *LEGACY_SOURCES),
    )
    return cur.fetchall()


def run(apply: bool):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    rows = preview(cur)
    total = sum(c for _, _, c in rows)
    print(f"将下架旧题总数: {total}")
    for source, qtype, cnt in rows:
        print(f"  {source:<14} {qtype:<12} {cnt}")

    # 保留项核对
    cur.execute(
        "SELECT COUNT(*) FROM questions WHERE subject=? AND source='sample_v2' AND COALESCE(status,'active')!='disabled'",
        (SUBJECT,),
    )
    kept_sample = cur.fetchone()[0]
    cur.execute(
        "SELECT COUNT(*) FROM questions WHERE subject='英语' AND COALESCE(status,'active')!='disabled'"
    )
    kept_pu0 = cur.fetchone()[0]
    print(f"\n保留不动 → sample_v2 新模板题 {kept_sample} | subject='英语' PU0 种子 {kept_pu0}")

    if not apply:
        print("\n[dry-run] 未写库。加 --apply 正式下架。")
        conn.close()
        return

    now = datetime.utcnow().isoformat()
    cur.execute(
        """UPDATE questions SET status='disabled', disabled_reason=?, updated_at=?
           WHERE subject=? AND source IN ({}) AND COALESCE(status,'active')!='disabled'""".format(
            ",".join("?" * len(LEGACY_SOURCES))),
        (REASON, now, SUBJECT, *LEGACY_SOURCES),
    )
    changed = cur.rowcount
    conn.commit()

    # 验证
    cur.execute(
        "SELECT COALESCE(status,'(null)'), COUNT(*) FROM questions WHERE subject=? GROUP BY 1",
        (SUBJECT,),
    )
    dist = cur.fetchall()
    cur.execute(
        "SELECT COUNT(*) FROM questions WHERE subject=? AND COALESCE(status,'active')!='disabled'",
        (SUBJECT,),
    )
    active = cur.fetchone()[0]
    conn.close()

    print(f"\n✅ 已下架 {changed} 道旧题（reason={REASON}）")
    print(f"   EN 状态分布: {dict(dist)}")
    print(f"   EN 剩余活跃题: {active}（应≈sample_v2 的 {kept_sample}）")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    args = parser.parse_args()
    run(apply=args.apply)
