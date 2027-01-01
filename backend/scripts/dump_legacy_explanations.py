#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把旧体例（HTML / 纯文本）讲解导出为「原文底稿 + 盘点清单」，供逐条人工改写。

为什么先落盘再改：
  - html-source/ 是可读回滚源（改写只覆盖 content，库里没有旧版副本）
  - inventory.json 是 md-rewrite/<维度>.json 的骨架，改写时只填 new_content，
    避免手抄 id 抄错（id 是 36 位 UUID，必须整条带上前缀校验）

用法（仓库根目录执行）：
  backend/.venv/bin/python backend/scripts/dump_legacy_explanations.py            # 全部 7 个英语维度
  backend/.venv/bin/python backend/scripts/dump_legacy_explanations.py phonics    # 只做一批
"""
import json
import os
import sqlite3
import sys

LOCAL = "backend/ai_learning.db"
OUT_DIR = "backend/data/explanations"
# 只动英语：MA 的 61 条纯文本讲解属数学产品线，另立项处理
DIMENSIONS = ["phonics", "literature", "cross_curricular", "text",
              "grammar", "vocabulary", "pattern"]


def is_legacy(content):
    c = (content or "").strip()
    return bool(c) and not c.startswith("####")


def rows_by_dim(con, dims):
    q = """select e.id, e.knowledge_point_id, e.title, e.summary, e.content,
                  e.difficulty_level, e.estimated_time, e.key_points, e.ai_generated,
                  kp.subject, kp.dimension, kp.name as kp_name, kp.unit
           from knowledge_explanations e
           left join knowledge_points kp on kp.id = e.knowledge_point_id
           order by kp.dimension, kp.unit, e.title"""
    out = {}
    for r in con.execute(q):
        if r["subject"] != "EN" or r["dimension"] not in dims:
            continue
        if not is_legacy(r["content"]):
            continue
        out.setdefault(r["dimension"], []).append(dict(r))
    return out


def main():
    con = sqlite3.connect(LOCAL)
    con.row_factory = sqlite3.Row
    dims = sys.argv[1:] or DIMENSIONS
    data = rows_by_dim(con, dims)

    total = 0
    for dim in dims:
        items = data.get(dim, [])
        if not items:
            print(f"   {dim}: 无旧体例条目，跳过")
            continue
        src_dir = os.path.join(OUT_DIR, "html-source", dim)
        os.makedirs(src_dir, exist_ok=True)
        inv = []
        for it in items:
            with open(os.path.join(src_dir, f"{it['id']}.html"), "w", encoding="utf-8") as f:
                f.write(it["content"])
            inv.append({
                "id": it["id"],
                "kp_name": it["kp_name"],
                "unit": it["unit"],
                "old_title": it["title"],
                "old_summary": it["summary"],
                "difficulty_level": it["difficulty_level"],
                "estimated_time": it["estimated_time"],
                "key_points": json.loads(it["key_points"]) if it["key_points"] else [],
                "html_file": f"html-source/{dim}/{it['id']}.html",
                "new_title": it["title"],
                "new_summary": "",
                "new_content": "",
            })
        path = os.path.join(OUT_DIR, f"inventory-{dim}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(inv, f, ensure_ascii=False, indent=2)
        print(f"   {dim}: {len(items)} 条 -> {src_dir}/ + {path}")
        total += len(items)
    con.close()
    print(f"合计 {total} 条")


if __name__ == "__main__":
    main()
