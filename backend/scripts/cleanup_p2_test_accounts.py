"""清理 P2 验证用临时账号（p2_ / p2f_）及其全部学习记录

口径：users.username like 'p2[_]%' or 'p2f[_]%'
对所有含 user_id / student_id 列的表按该集合删除，最后删 users 本身。
默认 dry-run，加 --apply 才真正执行（执行前请确认已有备份）。
"""
import os
import sqlite3
import sys

DB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'ai_learning.db')
PREFIXES = ('p2_*', 'p2f_*')
APPLY = '--apply' in sys.argv

con = sqlite3.connect(DB)
cur = con.cursor()

ids = [r[0] for r in cur.execute(
    "select id from users where username glob ? or username glob ?", (*PREFIXES,))]
# students.id 可能与 user_id 不同源，一并纳入删除键
sids = [r[0] for r in cur.execute(
    "select id from students where user_id in (%s)" % ','.join('?' * len(ids)), ids)] \
    if ids else []
keys = sorted(set(ids) | set(sids))
print(f'测试账号: {len(ids)}  students行: {len(sids)}  删除键: {len(keys)}')
if not keys:
    print('无待清理数据')
    sys.exit(0)

ph = ','.join('?' * len(keys))
tables = [r[0] for r in cur.execute(
    "select name from sqlite_master where type='table' "
    "and (sql like '%user_id%' or sql like '%student_id%') order by name")]

total = 0
for t in tables:
    cols = [c[1] for c in cur.execute(f'pragma table_info({t})')]
    for c in ('user_id', 'student_id'):
        if c not in cols:
            continue
        n = cur.execute(f'select count(*) from {t} where {c} in ({ph})', keys).fetchone()[0]
        if not n:
            continue
        print(f'  {t:28s} {c:11s} {n}')
        total += n
        if APPLY:
            cur.execute(f'delete from {t} where {c} in ({ph})', keys)

print(f'{"已删除" if APPLY else "待删除"}合计行数: {total}')

if APPLY:
    cur.execute(f'delete from users where id in ({ph})', keys)
    con.commit()
    left = cur.execute(
        "select count(*) from users where username glob ? or username glob ?", (*PREFIXES,)).fetchone()[0]
    users = cur.execute('select count(*) from users').fetchone()[0]
    print(f'残留测试账号: {left}  当前用户总数: {users}')
else:
    print('(dry-run，加 --apply 执行)')
con.close()
