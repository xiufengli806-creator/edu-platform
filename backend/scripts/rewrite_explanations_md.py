#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 backend/data/explanations/md-rewrite/<维度>/ 下的 markdown 讲解写入指定库。

为什么内容放 md 文件而不是写在脚本里：
  - 与 grammar 线一致（md 为事实源 + 脚本入库），改写可 diff、可复核
  - 一个批次一个目录，出错只影响该目录

体例硬判据（不满足直接拒绝落库）：
  1. 首行必须是 `#### <标题>`，且与 manifest.json 里的 title 一致（前端会把首行标题跳过）
  2. `##### ` 分段数必须等于 5
  3. 结尾必须是 `---`
  4. 落库后逐条回读，title/summary/content 必须与写入值完全一致

用法（仓库根目录执行）：
  backend/.venv/bin/python backend/scripts/rewrite_explanations_md.py phonics             # 干跑，只校验
  backend/.venv/bin/python backend/scripts/rewrite_explanations_md.py phonics --apply DB  # 落库
"""
import json
import os
import sqlite3
import sys

DATA = "backend/data/explanations"
EXPECTED_SECTIONS = 5


def load_batch(dim):
    """返回 [(id, title, summary, content)]，按 manifest 顺序。"""
    root = os.path.join(DATA, "md-rewrite", dim)
    manifest = json.load(open(os.path.join(root, "manifest.json"), encoding="utf-8"))
    out = []
    for m in manifest:
        path = os.path.join(root, m["file"])
        assert os.path.exists(path), f"缺少内容文件 {path}"
        content = open(path, encoding="utf-8").read().rstrip() + "\n"
        out.append((m["id"], m["title"], m["summary"], content))
    return out


def check_format(item_id, title, content):
    """三条结构断言，返回错误列表（空=通过）。"""
    errs = []
    lines = content.split("\n")
    first = lines[0].strip()
    if not first.startswith("#### "):
        errs.append("首行不是 `#### 标题`")
    elif first[5:].strip() != title.strip():
        errs.append(f"首行标题 `{first[5:].strip()}` 与 title `{title}` 不一致")
    n = sum(1 for l in lines if l.strip().startswith("##### "))
    if n != EXPECTED_SECTIONS:
        errs.append(f"`##### ` 分段数 {n} ≠ {EXPECTED_SECTIONS}")
    if content.rstrip().split("\n")[-1].strip() != "---":
        errs.append("结尾不是 `---`")
    if "<" in content and ">" in content and content.index("<") < len(content) - 1:
        # 旧体例残留的 HTML 标签（markdown 里不该出现成对标签）
        import re
        if re.search(r"</?(div|p|h[1-6]|span|strong|br)\b", content):
            errs.append("正文残留 HTML 标签")
    return errs


def apply(db, rows):
    con = sqlite3.connect(db)
    c = con.cursor()
    stamp = "2026-10-26T00:00:00+00:00"
    changed = []
    for item_id, title, summary, content in rows:
        got = c.execute("select title, content from knowledge_explanations where id=?", (item_id,)).fetchone()
        assert got, f"{item_id} 在 {db} 中不存在"
        if got[0] == title and got[1] == content:
            continue
        c.execute("update knowledge_explanations set title=?, summary=?, content=?, updated_at=? where id=?",
                  (title, summary, content, stamp, item_id))
        changed.append(item_id)
    con.commit()
    bad = []
    for item_id, title, summary, content in rows:
        got = c.execute("select title, summary, content from knowledge_explanations where id=?", (item_id,)).fetchone()
        if (got[0], got[1], got[2]) != (title, summary, content):
            bad.append(item_id)
    con.close()
    assert not bad, f"回读不一致: {bad}"
    return changed


def main():
    apply_idx = sys.argv.index("--apply") if "--apply" in sys.argv else None
    # 维度 = 非 -- 开头，且不是紧跟在 --apply 后面的库路径
    dims = []
    for i, a in enumerate(sys.argv[1:]):
        if a.startswith("--"):
            continue
        if apply_idx is not None and i == apply_idx:
            continue
        dims.append(a)
    assert dims, "请指定至少一个维度目录名"

    rows = []
    for dim in dims:
        for item_id, title, summary, content in load_batch(dim):
            errs = check_format(item_id, title, content)
            if errs:
                print(f"   ✗ {item_id[:8]} {title}: " + "；".join(errs))
            rows.append((dim, item_id, title, summary, content))
    bad = [r for r in rows if check_format(r[1], r[2], r[4])]
    assert not bad, f"{len(bad)} 条未通过体例断言，拒绝落库"
    print(f"体例校验通过 {len(rows)}/{len(rows)}（维度：{','.join(dims)}）")

    if apply_idx is None:
        for dim, item_id, title, summary, content in rows:
            print(f"   [{dim}] {item_id[:8]} {title}｜{len(content)} 字｜摘要：{summary[:40]}")
        print("干跑结束（未写库）。加 --apply <db> 落地。")
        return

    db = sys.argv[apply_idx + 1]
    changed = apply(db, [(i, t, s, c) for _, i, t, s, c in rows])
    print(f"   {db}: 写入 {len(changed)} 条，回读一致 {len(rows)}/{len(rows)} ✅")


if __name__ == "__main__":
    main()
