"""
将人工确认后的单词学习内容（md 抽取的 JSON）导入 knowledge_points.content_items。

策略：原地合并更新
- 按单词文本（word/text）匹配对应 item，保留其在 content_items 中的原始位置
  （item_index 不变，避免影响学生已有的 word_card_records 进度）
- 用新内容覆盖旧字段（{**old, **new}），旧的错误 word_parts/助记等被修正
- 只更新 JSON 中出现的单词，其余 item 原样保留

用法:
  python3 import_vocab_from_md.py --db <db路径> --json <words.json> [--level PU0] [--dry-run]
"""
import argparse
import json
import sqlite3
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", required=True, help="ai_learning.db 路径")
    ap.add_argument("--json", required=True, help="抽取后的单词 JSON 文件路径")
    ap.add_argument("--level", default="PU0", help="PU 级别，默认 PU0")
    ap.add_argument("--dry-run", action="store_true", help="只打印将变更的内容，不写库")
    args = ap.parse_args()

    with open(args.json, encoding="utf-8") as f:
        new_words = json.load(f)
    new_map = {}
    for w in new_words:
        key = (w.get("word") or w.get("text", "")).strip().lower()
        if not key:
            continue
        new_map[key] = w

    conn = sqlite3.connect(args.db)
    cur = conn.cursor()
    cur.execute(
        "SELECT id, unit, name, content_items FROM knowledge_points "
        "WHERE subject='EN' AND dimension='vocabulary' AND level=? "
        "AND content_items IS NOT NULL",
        (args.level,),
    )
    rows = cur.fetchall()

    matched = set()
    updated_kps = 0
    updated_items = 0

    for kid, unit, name, ci in rows:
        try:
            items = json.loads(ci) if isinstance(ci, str) else ci
        except Exception as e:
            print(f"  [跳过] {unit} {name}: content_items 解析失败 {e}")
            continue
        if not isinstance(items, list):
            continue

        changed = False
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            key = (item.get("word") or item.get("text", "")).strip().lower()
            if key in new_map:
                merged = dict(item)
                merged.update(new_map[key])
                # 统一用 word 字段（前端 text/word 都兼容）
                items[idx] = merged
                matched.add(key)
                changed = True
                updated_items += 1

        if changed:
            updated_kps += 1
            new_ci = json.dumps(items, ensure_ascii=False)
            print(f"  [{'DRY' if args.dry_run else 'UPDATE'}] {unit} {name}: 更新若干 item")
            if not args.dry_run:
                cur.execute(
                    "UPDATE knowledge_points SET content_items=? WHERE id=?",
                    (new_ci, kid),
                )

    if not args.dry_run:
        conn.commit()
    conn.close()

    unmatched = [w for w in new_map if w not in matched]
    print("=" * 50)
    print(f"级别: {args.level}  模式: {'DRY-RUN(未写库)' if args.dry_run else '已写库'}")
    print(f"命中并更新: {len(matched)} 词，涉及 {updated_kps} 个知识点，共 {updated_items} 个 item")
    if unmatched:
        print(f"⚠️ JSON 中未在库里找到的词({len(unmatched)}): {sorted(unmatched)}")
    else:
        print("✅ JSON 中所有单词均已匹配入库")


if __name__ == "__main__":
    sys.exit(main())
