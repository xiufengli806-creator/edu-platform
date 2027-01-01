"""按显式逐题证据执行助手自主复核；不冒充教师盲审，默认只校验。

使用前须完成语义复核并写出答案和每个选项理由。本脚本只核验记录的完整性、
版本一致性和可判分性，不从结构校验推断语义正确。
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.number_grading import grade_answer
from app.services.question_authoring import quality_errors, review_fingerprint
from scripts.sqlite_backup import snapshot

DEFAULT_DB = Path(__file__).resolve().parents[1] / 'ai_learning.db'
CHECKS = ('context_sufficient', 'unique_answer', 'explanation_consistent', 'answer_supported')


def validate_reviews(conn, manifest):
    if (manifest.get('method') != 'assistant_semantic_self_review'
            or manifest.get('reviewer_kind') != 'assistant'
            or manifest.get('blind_attempt') is not False
            or manifest.get('same_author_and_reviewer') is not True
            or not manifest.get('authorization')):
        raise ValueError('须如实记录助手自审身份、非盲审和用户授权')
    updates, seen = [], set()
    items = manifest.get('items', [])
    if not items:
        raise ValueError('没有逐题复核记录')
    for item in items:
        qid = item['id']
        if qid in seen:
            raise ValueError('审核题目重复')
        seen.add(qid)
        row = conn.execute('SELECT * FROM questions WHERE id=?', (qid,)).fetchone()
        if not row:
            raise ValueError('题目不存在')
        q = SimpleNamespace(**dict(row))
        q.content, q.answer = json.loads(q.content), json.loads(q.answer)
        fingerprint = review_fingerprint(q)
        if item.get('fingerprint') != fingerprint:
            raise ValueError('题目版本变化，须重新复核')
        if q.status == 'active':
            review = q.content.get('quality_review') or {}
            if review.get('method') == manifest['method'] and review.get('fingerprint') == fingerprint:
                continue
            raise ValueError('不得覆盖其他审核记录或直接改审既有上架题')
        if (q.status != 'pending' or q.source != 'grammar_curated' or q.subject != 'EN'
                or q.content.get('authoring_version') != 2
                or q.content.get('gen_batch') not in manifest.get('batches', [])):
            raise ValueError('仅允许复核清单内的待审 v2 语法批次')
        errors = quality_errors(q.question_type, q.content, q.answer, q.analysis, strict=True)
        code = q.content.get('primary_grammar_topic_code')
        if (q.content.get('grammar_topic_codes') != [code] or q.content.get('anchor_scope') != 'grammar_only'
                or not conn.execute('SELECT 1 FROM grammar_topics WHERE code=? AND level=3 AND enabled=1', (code,)).fetchone()):
            errors.append('主考点无效或不一致')
        if not all(item.get('checks', {}).get(key) is True for key in CHECKS):
            errors.append('缺少语义复核确认项')
        if not grade_answer(q.question_type, q.content, q.answer, item.get('checked_answer', '')).is_correct:
            errors.append('复核答案与预设不一致，应修题而不是直接通过')
        if len(item.get('reason', '').strip()) < 15:
            errors.append('缺少实际复核理由')
        if q.question_type == 'choice':
            options = q.content.get('options', {})
            reviews = item.get('option_reviews', {})
            if set(reviews) != set(options) or any(len(str(v).strip()) < 8 for v in reviews.values()):
                errors.append('须逐项记录正确选项及全部干扰项的理由')
            for option in options:
                correct = grade_answer('choice', q.content, q.answer, option).is_correct
                if correct != (option == q.answer['correct']):
                    errors.append('选项判分不一致')
        if errors:
            raise ValueError(f'{qid}: {errors}')
        updates.append((q, item))
    return updates


def run(path, db_path=DEFAULT_DB, apply=False):
    manifest = json.loads(Path(path).read_text())
    db_path = Path(db_path).resolve()
    with sqlite3.connect(f"{db_path.as_uri()}?mode={'rw' if apply else 'ro'}", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        updates = validate_reviews(conn, manifest)
        if not apply or not updates:
            return dict(validated=len(manifest['items']), pending=len(updates), applied=0)
        backup = snapshot(conn, db_path, 'assistant_review', compressed=True)
        conn.execute('BEGIN IMMEDIATE')
        updates = validate_reviews(conn, manifest)
        now = datetime.now(timezone.utc).isoformat()
        for q, item in updates:
            q.content['quality_review'] = dict(method=manifest['method'], reviewer_kind='assistant',
                reviewer_name=manifest.get('reviewer_name', 'Codex'), blind_attempt=False,
                same_author_and_reviewer=True, authorization=manifest['authorization'],
                decision='approve', fingerprint=item['fingerprint'], checked_answer=item['checked_answer'],
                option_reviews=item.get('option_reviews', {}), checks=item['checks'],
                note=item['reason'], reviewed_at=now)
            conn.execute("UPDATE questions SET content=?,status='active',disabled_reason=NULL,updated_at=? WHERE id=? AND status='pending'",
                         (json.dumps(q.content, ensure_ascii=False), now, q.id))
        return dict(validated=len(manifest['items']), applied=len(updates), backup=str(backup), method=manifest['method'])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('review_json')
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.review_json, args.db, args.apply), ensure_ascii=False, indent=2))
