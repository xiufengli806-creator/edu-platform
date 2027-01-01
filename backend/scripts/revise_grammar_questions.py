"""带版本断言和旧记录归档的语法内容修订；任何内容改动均撤回待审。"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.grammar_questions import stem_key
from app.services.question_authoring import quality_errors, review_fingerprint
from scripts.sqlite_backup import snapshot

DEFAULT_DB = Path(__file__).resolve().parents[1] / 'ai_learning.db'
FIELDS = {'text', 'options', 'answer', 'explanation', 'distractor_diagnostics'}


def pending_revisions(conn, manifest):
    result, ids, stems = [], set(), set()
    for item in manifest['items']:
        qid = item['id']
        if qid in ids or not item.get('reason') or not item.get('patch') or set(item['patch']) - FIELDS:
            raise ValueError('修订重复、缺少理由或试图修改命题锚点')
        ids.add(qid)
        row = conn.execute('SELECT * FROM questions WHERE id=?', (qid,)).fetchone()
        if not row:
            raise ValueError('修订题目不存在')
        before = dict(row)
        q = SimpleNamespace(**before)
        q.content, q.answer = json.loads(q.content), json.loads(q.answer)
        current = review_fingerprint(q)
        if current == item.get('post_fingerprint'):
            continue
        if current != item['expected_fingerprint'] or q.source != 'grammar_curated':
            raise ValueError('修订版本已变化或不是语法批次，禁止覆盖')
        if q.status not in ('pending', 'active'):
            raise ValueError('下架题须显式处理退回原因，不能直接覆盖')
        q.content.update(item['patch'])
        q.content.pop('quality_review', None)
        q.answer = dict(correct=q.content['answer'], explanation=q.content['explanation'])
        q.analysis = q.content['explanation']
        if review_fingerprint(q) != item.get('post_fingerprint'):
            raise ValueError('修订后版本与定稿不一致')
        errors = quality_errors(q.question_type, q.content, q.answer, q.analysis, strict=True)
        stem = stem_key(q.content['text'])
        if stem in stems:
            errors.append('修订题干重复')
        stems.add(stem)
        for other in conn.execute('SELECT id,content FROM questions WHERE id<>?', (qid,)):
            if stem_key(json.loads(other['content']).get('text', '')) == stem:
                errors.append('修订后与其他题目重复')
                break
        if errors:
            raise ValueError(str(errors))
        result.append((q, before, item))
    return result


def run(path, db_path=DEFAULT_DB, apply=False):
    manifest = json.loads(Path(path).read_text())
    db_path = Path(db_path).resolve()
    with sqlite3.connect(f"{db_path.as_uri()}?mode={'rw' if apply else 'ro'}", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        changes = pending_revisions(conn, manifest)
        if not apply or not changes:
            return dict(validated=len(manifest['items']), pending=len(changes), applied=0)
        backup = snapshot(conn, db_path, 'question_revision', compressed=True)
        conn.execute('BEGIN IMMEDIATE')
        changes = pending_revisions(conn, manifest)
        conn.execute('''CREATE TABLE IF NOT EXISTS grammar_question_revisions (
            question_id TEXT, previous_fingerprint TEXT, previous_row_json TEXT NOT NULL,
            reason TEXT NOT NULL, revised_at TEXT NOT NULL,
            PRIMARY KEY(question_id,previous_fingerprint))''')
        now = datetime.now(timezone.utc).isoformat()
        for q, before, item in changes:
            conn.execute('INSERT OR IGNORE INTO grammar_question_revisions VALUES (?,?,?,?,?)',
                (q.id, item['expected_fingerprint'], json.dumps(before, ensure_ascii=False), item['reason'], now))
            conn.execute("UPDATE questions SET content=?,answer=?,analysis=?,status='pending',disabled_reason=NULL,updated_at=? WHERE id=?",
                (json.dumps(q.content, ensure_ascii=False), json.dumps(q.answer, ensure_ascii=False), q.analysis, now, q.id))
        return dict(validated=len(manifest['items']), applied=len(changes), backup=str(backup))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('revisions_json')
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.revisions_json, args.db, args.apply), ensure_ascii=False, indent=2))
