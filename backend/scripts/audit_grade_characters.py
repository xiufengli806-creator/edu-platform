"""学习字库数据质检与修复（幂等可重复执行）

针对 AI 批量生成字卡后发现的四类问题：
1. 结构值超出约定枚举（如"包围"应为"全包围"）——AI 措辞不统一
2. 笔画数明显错误（如"灯"6画被写成13画）——用常见字笔画表校正
3. 同册重复字——教材同册多课出现同一字（如"首"在识字4与课文5），学习字库应每册一条
4. 空详情统计——报告尚未补全的字数，供后续继续跑 --details

用法:
    cd backend && python scripts/audit_grade_characters.py            # 只体检，输出报告
    cd backend && python scripts/audit_grade_characters.py --fix      # 体检并修复
"""
import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

DB_PATH = os.environ.get("DB_PATH") or str(Path(__file__).resolve().parent.parent / "ai_learning.db")

VALID_STRUCTURES = {"独体", "左右", "上下", "半包围", "全包围", "品字形", "左中右", "上中下"}

# AI 常见的结构措辞 -> 约定枚举
STRUCTURE_ALIAS = {
    "包围": "全包围",
    "全包围结构": "全包围",
    "半包围结构": "半包围",
    "左右结构": "左右",
    "上下结构": "上下",
    "独体字": "独体",
    "单一": "独体",
    "左中右结构": "左中右",
    "上中下结构": "上中下",
    "品字形结构": "品字形",
}

# 抽查中发现 AI 笔画数出错的字（值取自《现代汉语词典》规范笔画）
STROKE_FIX = {
    "灯": 6, "嘛": 14, "班": 10, "影": 15, "熟": 15, "群": 13,
    "野": 11, "蛙": 12, "终": 8, "靴": 13, "晓": 10, "炎": 8,
    "冬": 5, "哪": 9, "羽": 6,
}


def audit(conn, fix: bool) -> None:
    cur = conn.cursor()
    fixed = 0

    # ---- 1. 结构值规整 ----
    cur.execute(
        "SELECT id, character, structure FROM grade_characters "
        "WHERE structure IS NOT NULL AND structure != '' AND structure NOT IN ({})".format(
            ",".join("?" * len(VALID_STRUCTURES))
        ),
        tuple(VALID_STRUCTURES),
    )
    bad_struct = cur.fetchall()
    print(f"1. 结构值非法: {len(bad_struct)} 条")
    for cid, ch, st in bad_struct:
        mapped = STRUCTURE_ALIAS.get(st.strip())
        if mapped:
            print(f"   {ch}: '{st}' → '{mapped}'" + ("" if fix else "（未修复）"))
            if fix:
                cur.execute("UPDATE grade_characters SET structure=? WHERE id=?", (mapped, cid))
                fixed += 1
        else:
            print(f"   ⚠️ {ch}: '{st}' 无法自动映射，需人工处理")

    # ---- 2. 笔画数校正 ----
    wrong_stroke = []
    for ch, correct in STROKE_FIX.items():
        cur.execute(
            "SELECT id, grade, semester, stroke_count FROM grade_characters "
            "WHERE character=? AND stroke_count IS NOT NULL AND stroke_count != ?",
            (ch, correct),
        )
        for cid, g, s, got in cur.fetchall():
            wrong_stroke.append((cid, ch, g, s, got, correct))
    print(f"\n2. 笔画数错误: {len(wrong_stroke)} 条")
    for cid, ch, g, s, got, correct in wrong_stroke:
        print(f"   {g}年级{'上' if s == 'upper' else '下'} {ch}: {got}画 → {correct}画" + ("" if fix else "（未修复）"))
        if fix:
            cur.execute("UPDATE grade_characters SET stroke_count=? WHERE id=?", (correct, cid))
            fixed += 1

    # ---- 3. 同册重复字去重（保留详情最全的那条）----
    cur.execute("""
        SELECT grade, semester, character, COUNT(*) FROM grade_characters
        GROUP BY grade, semester, character HAVING COUNT(*) > 1
    """)
    dups = cur.fetchall()
    print(f"\n3. 同册重复字: {len(dups)} 组")
    removed = 0
    for g, s, ch, cnt in dups:
        cur.execute("""
            SELECT id, unit, pinyin, meaning, example_sentence, order_index
            FROM grade_characters WHERE grade=? AND semester=? AND character=?
            ORDER BY (CASE WHEN pinyin IS NULL OR pinyin='' THEN 1 ELSE 0 END),
                     (CASE WHEN meaning IS NULL OR meaning='' THEN 1 ELSE 0 END),
                     order_index
        """, (g, s, ch))
        rows = cur.fetchall()
        keep, drops = rows[0], rows[1:]
        drop_ids = [r[0] for r in drops]
        print(f"   {g}年级{'上' if s == 'upper' else '下'} {ch}: {cnt} 条 → 保留「{keep[1]}」"
              + ("" if fix else "（未处理）"))
        if fix:
            # 迁移学习记录后再删，避免丢学生数据
            for did in drop_ids:
                cur.execute(
                    "UPDATE OR IGNORE student_character_records SET character_id=? WHERE character_id=?",
                    (keep[0], did),
                )
                cur.execute("DELETE FROM student_character_records WHERE character_id=?", (did,))
                cur.execute("DELETE FROM grade_characters WHERE id=?", (did,))
                removed += 1

    # ---- 4. 空详情统计 ----
    cur.execute("""
        SELECT grade, semester, COUNT(*),
               SUM(CASE WHEN pinyin IS NULL OR pinyin='' THEN 1 ELSE 0 END)
        FROM grade_characters GROUP BY grade, semester ORDER BY grade, semester
    """)
    print("\n4. 字库分布与详情完成度:")
    total = no_detail = 0
    for g, s, cnt, nd in cur.fetchall():
        total += cnt
        no_detail += nd
        flag = "✅ 完整" if nd == 0 else f"待补 {nd}"
        print(f"   {g}年级{'上' if s == 'upper' else '下'}册: {cnt:>3} 字  {flag}")
    print(f"   ── 合计 {total} 字：已完整 {total - no_detail}，待补详情 {no_detail}")
    if no_detail:
        print(f"   继续补全: python scripts/fill_grade_characters.py --all --details")

    if fix:
        conn.commit()
        print(f"\n✅ 已修复 {fixed} 处字段问题，删除 {removed} 条重复记录")
    elif bad_struct or wrong_stroke or dups:
        print("\n（体检模式，未写库；加 --fix 执行修复）")
    else:
        print("\n✅ 未发现问题")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fix", action="store_true", help="执行修复（默认只体检）")
    args = parser.parse_args()

    if not Path(DB_PATH).exists():
        print(f"❌ 数据库不存在: {DB_PATH}")
        return 1
    print(f"学习字库质检（{DB_PATH}）\n")
    conn = sqlite3.connect(DB_PATH)
    audit(conn, args.fix)
    conn.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
