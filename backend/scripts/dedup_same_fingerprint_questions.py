#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""同指纹重复题去重（默认干跑，--apply 才落库）。

口径（按 (题型, 题干, 答案) 分组建指纹组，每组只保留 1 条**可见**行）：
  选主：有 active 就先在 active 里选，再按 用户/考试引用多 > 知识点映射多 > created_at 最早
  其余行分三类：
    ① 无任何"用户/考试"引用（HARD）       -> 迁移知识点/标签映射给主行，然后删除
    ② 有 HARD 引用且仍 active             -> 软下架（status=disabled），保住引用不悬空
    ③ 有 HARD 引用但已 disabled            -> 原样保留（学生看不到，删除会打断考试/答题历史）
  所以"430 条重复"里真正影响学生的是 ①中那些 active 多余行；③ 属于历史留档，清不掉也不该清。

落库后强校验：无两行同为 active 的同指纹组、知识点覆盖不减、悬空映射不增加、integrity ok。
用法：
  backend/.venv/bin/python backend/scripts/dedup_same_fingerprint_questions.py --db /tmp/sim.db          # 干跑
  backend/.venv/bin/python backend/scripts/dedup_same_fingerprint_questions.py --db /tmp/sim.db --apply  # 落库
"""
import argparse
import json
import sqlite3
import uuid
from collections import defaultdict

HARD = ["answer_items", "mistake_records", "exam_questions", "reading_book_questions",
        "park_unit_questions", "answer_diagnoses", "grammar_deployment_question_history",
        "grammar_question_revisions"]
SOFT = [("question_knowledge_points", "knowledge_point_id"), ("question_tags", "knowledge_point_id")]
DISABLE_REASON = "重复题归并（内容与同组留存题完全一致）"


def has_table(c, name):
    """线上有、本地可能没有的表（如 grammar_deployment_question_history），
    缺失时不能当成错误 —— 按存在的表计数，口径变窄但结论不会反。"""
    return c.execute("select 1 from sqlite_master where type='table' and name=?", (name,)).fetchone() is not None


def fp(r):
    try:
        text = (json.loads(r["content"] or "{}").get("text") or "").strip()
    except Exception:
        text = ""
    return (r["question_type"], text, (r["answer"] or "").strip())


def q(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def groups(c):
    g = defaultdict(list)
    for r in c.execute("select * from questions"):
        g[fp(r)].append(r)
    return g


def ref_counts(c, qid):
    hard = sum(c.execute("select count(*) from %s where question_id=?" % t, (qid,)).fetchone()[0]
               for t in HARD if has_table(c, t))
    soft = sum(c.execute("select count(*) from %s where question_id=?" % t, (qid,)).fetchone()[0]
               for t, _ in SOFT if has_table(c, t))
    return hard, soft


def pick_keeper(c, value):
    actives = [r for r in value if r["status"] == "active"]
    pool = actives or value
    return sorted(pool, key=lambda r: (-ref_counts(c, r["id"])[0], -ref_counts(c, r["id"])[1],
                                       r["created_at"] or ""))[0]


def plan(c):
    ops, kept = [], []
    for value in [v for v in groups(c).values() if len(v) > 1]:
        keeper = pick_keeper(c, value)
        for r in value:
            if r["id"] == keeper["id"]:
                continue
            hard, _ = ref_counts(c, r["id"])
            if hard == 0:
                ops.append(("delete", keeper, r))
            elif r["status"] == "active":
                ops.append(("disable", keeper, r))
            else:
                kept.append(r)
    return ops, kept


def build_sql(c, ops):
    lines = ["-- 同指纹重复题去重：① 无引用直接删 ② 有引用且 active 软下架", "BEGIN;"]
    for kind, keeper, r in ops:
        if kind == "delete":
            for table, kpcol in SOFT:
                if not has_table(c, table):
                    continue
                for row in c.execute("select * from %s where question_id=?" % table, (r["id"],)).fetchall():
                    dup_link = c.execute("select id from %s where question_id=? and %s=?" % (table, kpcol),
                                         (keeper["id"], row[kpcol])).fetchone()
                    if dup_link:
                        continue
                    cols = [d[0] for d in c.execute("select * from %s limit 0" % table).description]
                    vals = {}
                    for col in cols:
                        # id 是 VARCHAR(36) 主键、无默认值，迁移时重新发一个
                        vals[col] = str(uuid.uuid4()) if col == "id" else row[col]
                    vals["question_id"] = keeper["id"]
                    if "is_primary" in vals:
                        has_primary = c.execute(
                            "select count(*) from %s where question_id=? and is_primary=1" % table,
                            (keeper["id"],)).fetchone()[0]
                        if has_primary:
                            vals["is_primary"] = 0
                    lines.append("INSERT INTO %s (%s) VALUES (%s);" % (
                        table, ",".join(vals), ", ".join(q(v) for v in vals.values())))
                lines.append("DELETE FROM %s WHERE question_id=%s;" % (table, q(r["id"])))
            lines.append("DELETE FROM questions WHERE id=%s;" % q(r["id"]))
        else:
            lines.append("UPDATE questions SET status='disabled', disabled_reason=%s, "
                         "updated_at=strftime('%%Y-%%m-%%d %%H:%%M:%%f','now') WHERE id=%s;"
                         % (q(DISABLE_REASON), q(r["id"])))
    lines.append("COMMIT;")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--out", default="tmp/dedup_questions.sql")
    a = ap.parse_args()

    c = sqlite3.connect(a.db)
    c.row_factory = sqlite3.Row
    base = {
        "rows": c.execute("select count(*) from questions").fetchone()[0],
        "kps": c.execute("select count(distinct knowledge_point_id) from question_knowledge_points k "
                         "join questions q on q.id=k.question_id").fetchone()[0],
        "orphan_kp": c.execute("select count(*) from question_knowledge_points k left join questions q "
                               "on q.id=k.question_id where q.id is null").fetchone()[0],
        "orphan_tag": c.execute("select count(*) from question_tags t left join questions q "
                                "on q.id=t.question_id where q.id is null").fetchone()[0],
    }
    sys_groups = {k: v for k, v in groups(c).items() if len(v) > 1}
    ops, kept = plan(c)
    dup_extra = base["rows"] - len(groups(c))
    visible_extra = sum(len([r for r in v if r["status"] == "active"]) - 1
                        for v in sys_groups.values()
                        if len([r for r in v if r["status"] == "active"]) > 1)
    n_del = sum(1 for k, _, _ in ops if k == "delete")
    n_dis = len(ops) - n_del
    print(f"   行数 {base['rows']} / 唯一指纹 {len(groups(c))} / 重复多余 {dup_extra}")
    print(f"   学生可见重复（同组多条 active 的多余行）{visible_extra} 条")
    print(f"   计划：删除 {n_del} 条（无用户/考试引用）｜软下架 {n_dis} 条（有引用且仍 active）"
          f"｜保留 {len(kept)} 条（有引用但已 disabled，本来就不可见）")
    assert n_del + n_dis + len(kept) == dup_extra, "分桶计数不自洽"

    sql = build_sql(c, ops)
    if not a.apply:
        c.close()
        open(a.out, "w").write(sql)
        print(f"   干跑结束，SQL 已写入 {a.out}")
        return

    c.executescript(sql)
    c.commit()
    after = {
        "rows": c.execute("select count(*) from questions").fetchone()[0],
        "active": c.execute("select count(*) from questions where status='active'").fetchone()[0],
        "kps": c.execute("select count(distinct knowledge_point_id) from question_knowledge_points k "
                         "join questions q on q.id=k.question_id").fetchone()[0],
        "orphan_kp": c.execute("select count(*) from question_knowledge_points k left join questions q "
                               "on q.id=k.question_id where q.id is null").fetchone()[0],
        "orphan_tag": c.execute("select count(*) from question_tags t left join questions q "
                                "on q.id=t.question_id where q.id is null").fetchone()[0],
        "multi_active": sum(1 for v in groups(c).values()
                            if len([r for r in v if r["status"] == "active"]) > 1),
        "integrity": c.execute("PRAGMA integrity_check").fetchone()[0],
    }
    c.close()
    print(f"   落库后：行数 {after['rows']}（应={base['rows'] - n_del}） active {after['active']} "
          f"可见重复组 {after['multi_active']}（应=0）")
    print(f"           知识点 {base['kps']}→{after['kps']}（应不减） 悬空映射 "
          f"{after['orphan_kp']}（基线 {base['orphan_kp']}）/ 标签 {after['orphan_tag']}"
          f"（基线 {base['orphan_tag']}） integrity={after['integrity']}")
    assert after["rows"] == base["rows"] - n_del
    assert after["multi_active"] == 0, "仍有同组两条 active"
    assert after["kps"] >= base["kps"], "知识点覆盖减少"
    assert after["orphan_kp"] <= base["orphan_kp"] and after["orphan_tag"] <= base["orphan_tag"]
    assert after["integrity"] == "ok"


if __name__ == "__main__":
    main()
