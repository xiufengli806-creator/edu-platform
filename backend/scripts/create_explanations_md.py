#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为「尚无讲解」的知识点新增 markdown 讲解行（INSERT），与 rewrite_explanations_md.py 互补。

区别：
  - rewrite_*：UPDATE 已有讲解行（按 explanation.id 覆盖 title/summary/content）。
  - create_* ：针对没有任何 knowledge_explanations 行的 KP，INSERT 一条并绑定 knowledge_point_id。

体例硬判据（与 rewrite 一致，不满足拒绝落库）：
  1. 首行 `#### <标题>` 且与 manifest.title 一致
  2. `##### ` 分段数 == 5
  3. 结尾 `---`
  4. 无残留 HTML 标签
  5. 落库后逐条按 knowledge_point_id 回读，title/summary/content 必须一致

幂等：该 KP 已有任一讲解行则跳过，不新增。

用法（仓库根目录）：
  backend/.venv/bin/python backend/scripts/create_explanations_md.py en-coverage/B01-vocabulary            # 干跑
  backend/.venv/bin/python backend/scripts/create_explanations_md.py en-coverage/B01-vocabulary --apply DB # 落库
"""
import json
import os
import re
import sqlite3
import sys
import uuid

DATA = "backend/data/explanations"
EXPECTED_SECTIONS = 5
STAMP = "2026-10-26T00:00:00+00:00"


def load_batch(dirname):
    """返回 [(kp_id, title, summary, content)]，按 manifest 顺序。"""
    root = os.path.join(DATA, "md-rewrite", dirname)
    manifest = json.load(open(os.path.join(root, "manifest.json"), encoding="utf-8"))
    out = []
    for m in manifest:
        path = os.path.join(root, m["file"])
        assert os.path.exists(path), f"缺少内容文件 {path}"
        content = open(path, encoding="utf-8").read().rstrip() + "\n"
        out.append((m["kp_id"], m["title"], m["summary"], content))
    return out


def check_format(title, content):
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
    if re.search(r"</?(div|p|h[1-6]|span|strong|br)\b", content):
        errs.append("正文残留 HTML 标签")
    return errs


def apply(db, rows):
    con = sqlite3.connect(db)
    c = con.cursor()
    created, skipped = [], []
    for kp_id, title, summary, content in rows:
        assert c.execute("select 1 from knowledge_points where id=?", (kp_id,)).fetchone(), f"{kp_id} KP 不存在"
        if c.execute("select id from knowledge_explanations where knowledge_point_id=?", (kp_id,)).fetchone():
            skipped.append(kp_id)
            continue
        c.execute(
            "insert into knowledge_explanations"
            "(id,knowledge_point_id,title,summary,content,difficulty_level,ai_generated,created_at,updated_at)"
            " values(?,?,?,?,?,?,?,?,?)",
            (str(uuid.uuid4()), kp_id, title, summary, content, "基础", 0, STAMP, STAMP),
        )
        created.append(kp_id)
    con.commit()
    bad = []
    for kp_id, title, summary, content in rows:
        got = c.execute("select title,summary,content from knowledge_explanations where knowledge_point_id=?", (kp_id,)).fetchone()
        if not got or (got[0], got[1], got[2]) != (title, summary, content):
            bad.append(kp_id)
    con.close()
    assert not bad, f"回读不一致: {bad}"
    return created, skipped


def main():
    apply_idx = sys.argv.index("--apply") if "--apply" in sys.argv else None
    dirs = []
    for i, a in enumerate(sys.argv[1:]):
        if a.startswith("--"):
            continue
        if apply_idx is not None and i == apply_idx:
            continue
        dirs.append(a)
    assert dirs, "请指定至少一个批次目录（如 en-coverage/B01-vocabulary）"

    rows = []
    for d in dirs:
        for kp_id, title, summary, content in load_batch(d):
            errs = check_format(title, content)
            if errs:
                print(f"   ✗ {kp_id[:8]} {title}: " + "；".join(errs))
            rows.append((d, kp_id, title, summary, content))
    bad = [r for r in rows if check_format(r[2], r[4])]
    assert not bad, f"{len(bad)} 条未通过体例断言，拒绝落库"
    print(f"体例校验通过 {len(rows)}/{len(rows)}（批次：{','.join(dirs)}）")

    if apply_idx is None:
        for d, kp_id, title, summary, content in rows:
            print(f"   [{d}] {kp_id[:8]} {title}｜{len(content)}字｜摘要：{summary[:36]}")
        print("干跑结束（未写库）。加 --apply <db> 落地。")
        return

    db = sys.argv[apply_idx + 1]
    created, skipped = apply(db, [(k, t, s, c) for _, k, t, s, c in rows])
    print(f"   {db}: 新建 {len(created)} 条，跳过(已存在) {len(skipped)} 条，回读一致 {len(rows)}/{len(rows)} ✅")


if __name__ == "__main__":
    main()
