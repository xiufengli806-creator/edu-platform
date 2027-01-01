"""合并三本高频词书，保留词条 ID 与掌握记录。可重复执行。"""
import sqlite3
import uuid
import argparse
from pathlib import Path

KEY = 'ket-frequency'
SOURCES = [('frequency-start', '轻松起步'), ('frequency-daily', '日常表达'), ('frequency-reading', '阅读常用')]

def merge(path):
    db = sqlite3.connect(str(path))
    db.row_factory = sqlite3.Row
    if db.execute('select 1 from vocab_series_catalog where key=?', (KEY,)).fetchone():
        return
    backup = Path(str(path) + '.before-ket-frequency.bak')
    if not backup.exists():
        with sqlite3.connect(str(backup)) as target:
            db.backup(target)
    with db:
        rows = [db.execute('select * from vocab_series_catalog where key=?', (key,)).fetchone() for key, _ in SOURCES]
        assert all(rows), '缺少原高频词书'
        book = dict(rows[0]); book.update(id=str(uuid.uuid4()), key=KEY, name='KET高频词汇', description='轻松起步、日常表达、阅读常用三个主题，每天6个词。', sort_order=-100, content_version='v2.0')
        db.execute(f"insert into vocab_series_catalog ({','.join(book)}) values ({','.join('?' for _ in book)})", list(book.values()))
        total = 0
        students = {}
        prefixes = {}
        for index, ((key, name), source) in enumerate(zip(SOURCES, rows), 1):
            chapters = db.execute('select id from vocab_series_chapters where series_id=? order by sort_order,id', (source['id'],)).fetchall()
            entries = []
            for ch in chapters:
                entries += db.execute('select id from vocab_entries where chapter_id=? order by sort_order,id', (ch['id'],)).fetchall()
            ch = dict(db.execute('select * from vocab_series_chapters where id=?', (chapters[0]['id'],)).fetchone())
            ch.update(id=str(uuid.uuid4()), series_id=book['id'], code=key, name=name, sort_order=index, source_ref=key)
            db.execute(f"insert into vocab_series_chapters ({','.join(ch)}) values ({','.join('?' for _ in ch)})", list(ch.values()))
            for position, entry in enumerate(entries, 1):
                db.execute('update vocab_entries set chapter_id=?,sort_order=? where id=?', (ch['id'], position, entry['id']))
            for plan in db.execute('select * from vocab_series_plans where series_key=?', (key,)).fetchall():
                # 保留已完成的前缀；后续主题的独立学习记录仍按词条 ID 保留。
                sid = plan['student_id']
                if sid not in students:
                    students[sid] = (dict(plan), 0)
                if prefixes.get(sid, 0) == total:
                    prefixes[sid] = total + min(plan['completed_words'], len(entries))
            total += len(entries)
            db.execute("update vocab_series_catalog set status='archived' where id=?", (source['id'],))
        for sid, (plan, _) in students.items():
            completed = prefixes.get(sid, 0)
            plan.update(id=str(uuid.uuid4()), series_key=KEY, daily_words=6, total_words=total, completed_words=completed, last_chapter_id=None)
            db.execute(f"insert into vocab_series_plans ({','.join(plan)}) values ({','.join('?' for _ in plan)})", list(plan.values()))
    print(f'KET高频词汇：3个主题，{total}词，每天6词')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('--db', type=Path, default=Path(__file__).resolve().parents[1] / 'ai_learning.db')
    merge(parser.parse_args().db)
