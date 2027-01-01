"""备份并修订语法讲解，归档旧节用于已有题目来源追溯；默认只读校验。"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.question_authoring import digest
from scripts.sqlite_backup import snapshot

DEFAULT_DB = Path(__file__).resolve().parents[1] / 'ai_learning.db'


def pending_changes(conn, revision):
    changes = []
    seen = set()
    for item in revision['changes']:
        code = item['code']
        if code in seen:
            raise ValueError('修订知识点重复')
        seen.add(code)
        row = conn.execute('SELECT sections FROM grammar_topics WHERE code=? AND level=3 AND enabled=1', (code,)).fetchone()
        if not row:
            raise ValueError(f'{code}: 来源知识点不存在')
        old, new = item['expected_sections'], item['revised_sections']
        if (not new or len(new) != len(old) or not item.get('reason')
                or any(not isinstance(s, dict) or not s.get('content') or not s.get('title') for s in new)):
            raise ValueError(f'{code}: 修订来源结构不完整')
        current = json.loads(row[0])
        if current == new:
            continue
        if current != old:
            raise ValueError(f'{code}: 讲解版本已变化，禁止覆盖')
        changes.append(item)
    return changes


def run(path, db_path=DEFAULT_DB, apply=False, compressed_backup=False):
    revision = json.loads(Path(path).read_text())
    db_path = Path(db_path).resolve()
    with sqlite3.connect(f"{db_path.as_uri()}?mode={'rw' if apply else 'ro'}", uri=True) as conn:
        changes = pending_changes(conn, revision)
        if not apply or not changes:
            return dict(validated=len(revision['changes']), pending=len(changes), applied=0)
        backup = snapshot(conn, db_path, 'sources', compressed=compressed_backup)
        conn.execute('BEGIN IMMEDIATE')
        changes = pending_changes(conn, revision)
        conn.execute('''CREATE TABLE IF NOT EXISTS grammar_section_versions (
            topic_code TEXT NOT NULL, section_digest TEXT NOT NULL, section_json TEXT NOT NULL,
            archived_at TEXT NOT NULL, reason TEXT NOT NULL,
            PRIMARY KEY(topic_code,section_digest))''')
        now = datetime.now(timezone.utc).isoformat()
        for item in changes:
            for section in item['expected_sections']:
                conn.execute('INSERT OR IGNORE INTO grammar_section_versions VALUES (?,?,?,?,?)',
                    (item['code'], digest(section), json.dumps(section, ensure_ascii=False), now, item['reason']))
            conn.execute('UPDATE grammar_topics SET sections=?,updated_at=? WHERE code=?',
                (json.dumps(item['revised_sections'], ensure_ascii=False), now, item['code']))
        return dict(validated=len(revision['changes']), applied=len(changes), backup=str(backup),
                    method=revision['review_method'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revision_json')
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--compress-backup', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.revision_json, args.db, args.apply, args.compress_backup), ensure_ascii=False, indent=2))
