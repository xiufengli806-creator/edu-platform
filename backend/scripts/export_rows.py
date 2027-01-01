"""把指定行的内容数据导出为 INSERT OR REPLACE 语句，用于「本地 → 服务器」定点同步。

代码部署不携带数据（`*.db` 在 .gitignore 里），内容类表常需手工同步；
逐次手写 SQL 容易漏列/漏转义，这里按表结构生成完整语句。

用法（在 backend 目录）:
    python scripts/export_rows.py --table grammar_topics --match code \
        --keys pronoun_07,pronoun_08 > /tmp/topics.sql
    python scripts/export_rows.py --table park_units \
        --keys f2732c06-467a-49fe-912d-84e93db7b5f5 > /tmp/park.sql

同步到服务器:
    scp /tmp/topics.sql root@<ip>:/tmp/ && \\
    ssh root@<ip> 'cd /opt/edu-platform/backend && sqlite3 ai_learning.db < /tmp/topics.sql'

注意:
  - 默认导出 INSERT OR REPLACE（按主键覆盖），会连 created_at 一起覆盖；
  - 只用于内容生产类表（grammar_topics / park_units / knowledge_points ...）；
    用户行为表（答题记录、词卡记录）不要用，会被本地状态覆盖线上。
"""
import argparse
import sqlite3
import sys

DB_PATH = "ai_learning.db"


def sql_literal(value):
    if value is None:
        return "NULL"
    if isinstance(value, (int, float)):
        return str(value)
    if isinstance(value, bytes):
        return "X'" + value.hex() + "'"
    return "'" + str(value).replace("'", "''") + "'"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--table", required=True)
    ap.add_argument("--keys", required=True, help="逗号分隔的键值列表")
    ap.add_argument("--match", default="id", help="用于匹配的列，默认 id")
    ap.add_argument("--db", default=DB_PATH)
    args = ap.parse_args()

    keys = [k.strip() for k in args.keys.split(",") if k.strip()]
    if not keys:
        sys.exit("--keys 为空")

    con = sqlite3.connect(args.db)
    cols = [r[1] for r in con.execute("PRAGMA table_info(%s)" % args.table)]
    if not cols:
        sys.exit("表不存在: %s" % args.table)
    if args.match not in cols:
        sys.exit("列不存在: %s.%s" % (args.table, args.match))

    where = "%s IN (%s)" % (args.match, ",".join("?" * len(keys)))
    rows = list(con.execute("SELECT * FROM %s WHERE %s" % (args.table, where), keys))
    missing = len(keys) - len(rows)
    if missing:
        print("WARN 本地缺 %d 行: %s" % (missing, where), file=sys.stderr)

    print("BEGIN TRANSACTION;")
    for row in rows:
        values = ", ".join(sql_literal(v) for v in row)
        print("INSERT OR REPLACE INTO %s (%s) VALUES (%s);" % (args.table, ", ".join(cols), values))
    print("COMMIT;")
    print("-- %d 行" % len(rows), file=sys.stderr)


if __name__ == "__main__":
    main()
