#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P1 Phase1：把线上「千字文」乐园单元的 5 道 active 语文题回拉到本地库。
口径：以线上快照 /tmp/snap_p1.db 为源，逐行断言后生成幂等 INSERT OR IGNORE。
注意：SNAP 是一次性快照（临时文件不随仓库保存），重跑前需先从线上重新拉一份
      （手法见 scripts/check-data-sync.sh --deep：sqlite3 .backup -> gzip -> scp -> gunzip）。
用法（在仓库根目录执行）：
  backend/.venv/bin/python backend/scripts/pull_park_unit_questions.py            # 生成 tmp/pull5_questions.sql
  backend/.venv/bin/python backend/scripts/pull_park_unit_questions.py --apply DB # 应用到指定库（建议先跑 sim 副本）
"""
import sqlite3
import sys

SNAP = "/tmp/snap_p1.db"
LOCAL = "backend/ai_learning.db"
UNIT = "9a19b07d-3001-4d7a-a9e3-f3731af3ea12"  # 认识《千字文》：一夜白头写出的奇书
QCOLS = ["id", "subject", "grade", "question_type", "difficulty", "content", "answer",
         "analysis", "source", "created_by", "created_at", "updated_at", "status",
         "disabled_reason"]
PCOLS = ["id", "unit_id", "question_id", "question_source", "created_at"]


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


def build():
    src, loc = ro(SNAP), ro(LOCAL)
    # 断言 1：线上该单元恰好 5 题，全 active
    qrows = [dict(r) for r in src.execute(
        "select #{c} from questions q join park_unit_questions p on p.question_id=q.id "
        "where p.unit_id=?".replace("#{c}", ",".join("q." + c for c in QCOLS)), (UNIT,))]
    assert len(qrows) == 5, f"线上该单元题数={len(qrows)}，预期 5"
    assert all(r["status"] == "active" for r in qrows), "存在非 active 行，需人工复核"
    prows = [dict(r) for r in src.execute(
        "select %s from park_unit_questions where unit_id=?" % ",".join(PCOLS), (UNIT,))]
    assert len(prows) == 5, f"挂题行数={len(prows)}，预期 5"

    # 断言 2：本地同 id 一条都没有（否则说明不是缺口，别重复插）
    for r in qrows:
        n = loc.execute("select count(*) from questions where id=?", (r["id"],)).fetchone()[0]
        assert n == 0, f"本地已存在题目 {r['id']}，回拉前提不成立"
    for r in prows:
        n = loc.execute("select count(*) from park_unit_questions where id=?", (r["id"],)).fetchone()[0]
        assert n == 0, f"本地已存在挂题行 {r['id']}"

    # 断言 3：单元本地存在（否则插进去是孤儿）
    assert loc.execute("select count(*) from park_units where id=?", (UNIT,)).fetchone()[0] == 1, \
        "本地缺 park_units 行，需先同步单元"

    lines = ["-- P1 Phase1 回拉：千字文单元 5 道 active 语文题（源=/tmp/snap_p1.db 快照）",
             "BEGIN;"]
    for r in qrows:
        lines.append("INSERT OR IGNORE INTO questions (%s) VALUES (%s);" % (
            ",".join(QCOLS), ", ".join(q(r[c]) for c in QCOLS)))
    for r in prows:
        lines.append("INSERT OR IGNORE INTO park_unit_questions (%s) VALUES (%s);" % (
            ",".join(PCOLS), ", ".join(q(r[c]) for c in PCOLS)))
    lines.append("COMMIT;")
    return "\n".join(lines) + "\n", qrows, prows


def apply(db, sql):
    con = sqlite3.connect(db)
    con.executescript(sql)
    con.commit()
    # 回读校验：单元题目数、总数
    n_unit = con.execute("select count(*) from park_unit_questions where unit_id=?", (UNIT,)).fetchone()[0]
    n_q = con.execute("select count(*) from questions").fetchone()[0]
    n_p = con.execute("select count(*) from park_unit_questions").fetchone()[0]
    orphan = con.execute("select count(*) from park_unit_questions p left join questions q "
                         "on q.id=p.question_id where q.id is null").fetchone()[0]
    con.close()
    print(f"   {db}: questions={n_q} park_unit_questions={n_p} 该单元={n_unit} 孤儿挂题={orphan}")
    return n_unit, orphan


def main():
    sql, qrows, prows = build()
    if "--apply" in sys.argv:
        db = sys.argv[sys.argv.index("--apply") + 1]
        print("应用 ->", db)
        n_unit, orphan = apply(db, sql)
        assert n_unit == 5, "回读失败：该单元题目数不是 5"
        assert orphan == 0, "出现孤儿挂题行"
        print("   ✅ 校验通过")
        return
    open("tmp/pull5_questions.sql", "w").write(sql)
    print("已生成 tmp/pull5_questions.sql：%d 条题目 + %d 条挂题行" % (len(qrows), len(prows)))
    for r in qrows:
        print("   %s %s %s" % (r["id"][:8], r["question_type"], r["status"]))


if __name__ == "__main__":
    main()
