#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P1 Phase2：把本地 3 条 10-24 新版讲解上传到线上（direction: 本地 -> 生产）。
范围（用户已确认方案 A）：
  860e29b7  UPDATE  「U2·方位介词」(08-20, 325字) -> 「用 in、on、under 说位置」(10-24, markdown)
  e6e12886  INSERT  「用 Where's...? 问位置」
  76dfae1f  INSERT  「this 和 these 的区别」
不做：7 条 U1 旧 HTML 句型版（两版并存，待内容侧按 10-24 体例重写）
用法（在仓库根目录执行）：
  backend/.venv/bin/python backend/scripts/push_explanations_upstream.py            # 生成 tmp/push3_explanations.sql
  backend/.venv/bin/python backend/scripts/push_explanations_upstream.py --apply DB # 应用到指定库（先跑 sim 副本）
"""
import sqlite3
import sys

LOCAL = "backend/ai_learning.db"
SNAP = "/tmp/snap_p1.db"
UP_ID = "860e29b7"      # 唯一 UPDATE 目标（前缀匹配）
INS_IDS = ["e6e12886", "76dfae1f"]
# 只覆盖内容字段，保留线上 view_count / question_count / created_at / created_by
CONTENT_COLS = ["title", "summary", "content", "examples", "key_points", "sections",
                "estimated_time", "common_mistakes", "exam_analysis", "teaching_tips",
                "prerequisites", "extensions", "difficulty_level", "learning_objectives",
                "ai_generated", "updated_at"]
ALL_COLS = ["id", "knowledge_point_id"] + CONTENT_COLS


def q(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def ro(p):
    c = sqlite3.connect(f"file:{p}?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    return c


def pick(db, prefix):
    rows = [dict(r) for r in db.execute(
        "select * from knowledge_explanations where id like ?", (prefix + "%",))]
    assert len(rows) == 1, f"{prefix} 命中 {len(rows)} 行，预期 1"
    return rows[0]


def build():
    loc, snap = ro(LOCAL), ro(SNAP)
    up = pick(loc, UP_ID)
    ins = [pick(loc, p) for p in INS_IDS]

    # 断言 1：本地这 3 条都是 10-24 新作
    for r in [up] + ins:
        assert r["updated_at"].startswith("2026-10-24"), f"{r['id'][:8]} 更新日不是 10-24: {r['updated_at']}"
    assert up["title"] == "用 in、on、under 说位置", up["title"]
    assert "#####" in (up["content"] or ""), "本地版不是 markdown 新体例，拒发"

    # 断言 2：目标 kp 在线上存在且同名（否则插进去是孤儿）
    for r in [up] + ins:
        kp = snap.execute("select name from knowledge_points where id=?", (r["knowledge_point_id"],)).fetchone()
        assert kp is not None, f"{r['id'][:8]} 的 kp {r['knowledge_point_id']} 线上不存在"
        lkp = loc.execute("select name from knowledge_points where id=?", (r["knowledge_point_id"],)).fetchone()
        assert kp["name"] == lkp["name"], "kp 同名校验失败"

    # 断言 3：线上当前状态 = 待改/待插（防重复执行）
    old = snap.execute("select title from knowledge_explanations where id=?", (up["id"],)).fetchone()
    assert old is not None and old["title"] == "U2·方位介词", f"UP 目标线上状态异常: {old and old['title']}"
    for r in ins:
        n = snap.execute("select count(*) from knowledge_explanations where id=?", (r["id"],)).fetchone()[0]
        assert n == 0, f"{r['id'][:8]} 线上已存在，防重复插入失败"

    lines = ["-- P1 Phase2 讲解上传：3 条 10-24 新版（源=本地库，方案 A）", "BEGIN;"]
    lines.append("UPDATE knowledge_explanations SET %s WHERE id=%s AND title='U2·方位介词';" % (
        ", ".join("%s=%s" % (c, q(up[c])) for c in CONTENT_COLS), q(up["id"])))
    for r in ins:
        lines.append("INSERT OR IGNORE INTO knowledge_explanations (%s) VALUES (%s);" % (
            ",".join(ALL_COLS), ", ".join(q(r[c]) for c in ALL_COLS)))
    lines.append("COMMIT;")
    return "\n".join(lines) + "\n", [up] + ins


def orphan_count(con):
    # 线上本来就有 2 条孤儿讲解（0bb81d35 / 962b4ba3，kp 已删），只要求不增加
    return con.execute("select count(*) from knowledge_explanations e left join knowledge_points k "
                       "on k.id=e.knowledge_point_id where k.id is null").fetchone()[0]


def verify(db, rows, base_orphan):
    con = sqlite3.connect(db)
    con.row_factory = sqlite3.Row
    ok = 0
    for r in rows:
        got = con.execute("select * from knowledge_explanations where id=?", (r["id"],)).fetchone()
        assert got is not None, f"回读缺失 {r['id']}"
        for c in CONTENT_COLS:
            assert got[c] == r[c], f"{r['id'][:8]}.{c} 不一致"
        ok += 1
    n = con.execute("select count(*) from knowledge_explanations").fetchone()[0]
    orphan = orphan_count(con)
    con.close()
    print(f"   {db}: 讲解总数={n} 内容逐字段一致={ok}/{len(rows)} 孤儿讲解={orphan}(基线 {base_orphan})")
    return n, ok, orphan


def main():
    sql, rows = build()
    if "--apply" in sys.argv:
        db = sys.argv[sys.argv.index("--apply") + 1]
        con = sqlite3.connect(db)
        base_orphan = orphan_count(con)
        con.executescript(sql)
        con.commit()
        con.close()
        print("应用 ->", db)
        n, ok, orphan = verify(db, rows, base_orphan)
        assert ok == 3 and orphan <= base_orphan, "回读校验失败"
        print("   ✅ 校验通过")
    else:
        open("tmp/push3_explanations.sql", "w").write(sql)
        print("已生成 tmp/push3_explanations.sql：1 条 UPDATE + %d 条 INSERT" % (len(rows) - 1))
        for r in rows:
            print("   %s %-28s len=%d" % (r["id"][:8], r["title"], len(r["content"] or "")))


if __name__ == "__main__":
    main()
