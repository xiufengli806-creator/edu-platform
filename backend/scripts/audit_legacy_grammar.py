"""冻结基线旧题的显式修订与助手内容复核；结构检查不替代语义阅读。

仅限计划基线ID和旧格式题。内容修订归档并撤回待审；复核仅凭显式逐题证据，
不借用教师身份，不把历史作者未知写成独立盲审。默认只读校验。
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.grammar_questions import stem_key
from app.services.number_grading import grade_answer
from app.services.question_authoring import quality_errors, review_fingerprint
from scripts.sqlite_backup import snapshot

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DB = ROOT / 'ai_learning.db'
DEFAULT_PLAN = ROOT / 'data/grammar/expansion-plan-2026-10-24.json'
PATCH_FIELDS = {'text', 'options', 'answer', 'explanation', 'word_bank'}
CHECKS = ('context_sufficient', 'unique_answer', 'explanation_consistent', 'answer_supported')
METHOD = 'assistant_legacy_semantic_review'


def get_question(conn, qid, frozen):
    row = conn.execute('SELECT * FROM questions WHERE id=?', (qid,)).fetchone()
    if not row or qid not in frozen:
        raise ValueError('仅允许冻结基线ID，不得扩大旧题修订范围')
    q = SimpleNamespace(**dict(row))
    q.content, q.answer = json.loads(q.content), json.loads(q.answer)
    codes = q.content.get('grammar_topic_codes', [])
    if (q.subject != 'EN' or q.content.get('authoring_version', 1) != 1
            or q.source not in {'grammar_curated', 'sample_v2', 'template_generate'}
            or len(codes) != 1 or not conn.execute(
                'SELECT 1 FROM grammar_topics WHERE code=? AND level=3 AND enabled=1', (codes[0],)).fetchone()
            or q.status not in (None, 'active', 'pending')):
        raise ValueError('旧题范围、主考点、格式或状态不符合要求')
    return q, dict(row)


def validate(conn, manifest, plan, mode):
    if manifest.get('plan_id') != plan['plan_id'] or not manifest.get('authorization'):
        raise ValueError('须指定正确计划及用户授权')
    if mode == 'review' and (manifest.get('method') != METHOD
            or manifest.get('reviewer_kind') != 'assistant'
            or manifest.get('blind_attempt') is not False
            or manifest.get('same_author_and_reviewer') is not None
            or manifest.get('original_author_relationship') != 'legacy_author_not_verified'):
        raise ValueError('须如实记录助手复核、非盲审及历史作者未核验')
    frozen = {qid for topic in plan['topics'] for qid in topic['baseline_question_ids']}
    updates, seen, stems = [], set(), set()
    if not manifest.get('items'):
        raise ValueError('缺少逐题证据')
    for item in manifest['items']:
        qid = item['id']
        if qid in seen:
            raise ValueError('清单ID重复')
        seen.add(qid)
        q, before = get_question(conn, qid, frozen)
        current = review_fingerprint(q)
        if mode == 'revise':
            patch = item.get('patch', {})
            if not patch or set(patch) - PATCH_FIELDS or len(item.get('reason', '').strip()) < 15:
                raise ValueError('缺少修订理由或试图修改身份、锚点等字段')
            if current == item.get('post_fingerprint'):
                continue
            if current != item.get('expected_fingerprint'):
                raise ValueError('旧题版本已变化，禁止覆盖')
            q.content.update(patch)
            q.content.pop('quality_review', None)
            answer = patch.get('answer', q.answer['correct'])
            explanation = patch.get('explanation') or q.analysis or q.answer.get('explanation') or q.content.get('explanation')
            q.content['answer'], q.content['explanation'] = answer, explanation
            q.answer = {**q.answer, 'correct': answer, 'explanation': explanation}
            q.analysis = explanation
            if review_fingerprint(q) != item.get('post_fingerprint'):
                raise ValueError('修订后指纹与定稿不一致')
            stem = stem_key(q.content['text'])
            if stem in stems:
                raise ValueError('同批修订题干重复')
            stems.add(stem)
            # 历史题可共用“选不同类”等通用指令而选项完全不同。
            # 仅改解析不引入新题干，不能因此阻止修复既有记录。
            if stem != stem_key(json.loads(before['content']).get('text', '')):
                for other in conn.execute('SELECT id,content FROM questions WHERE id<>?', (qid,)):
                    if stem_key(json.loads(other['content']).get('text', '')) == stem:
                        raise ValueError('修订后与已有题干重复')
        else:
            if current != item.get('fingerprint'):
                raise ValueError('题目版本变化，须重新复核')
            if not all(item.get('checks', {}).get(k) is True for k in CHECKS):
                raise ValueError('缺少逐题语义确认')
            if len(item.get('reason', '').strip()) < 15:
                raise ValueError('缺少实际复核理由')
            if not grade_answer(q.question_type, q.content, q.answer, item.get('checked_answer', '')).is_correct:
                raise ValueError('复核答案不一致，须先修题')
            if q.question_type == 'choice':
                options, reviews = q.content.get('options', {}), item.get('option_reviews', {})
                if not isinstance(options, dict) or set(reviews) != set(options) or any(len(str(v).strip()) < 8 for v in reviews.values()):
                    raise ValueError('须记录全部选项的复核理由')
                for key in options:
                    if grade_answer('choice', q.content, q.answer, key).is_correct != (key == q.answer['correct']):
                        raise ValueError('选项判分不一致')
            previous = q.content.get('quality_review') or {}
            if previous:
                if previous.get('method') == METHOD and previous.get('fingerprint') == current:
                    continue
                raise ValueError('不得覆盖其他审核记录')
        explanation = q.analysis or q.answer.get('explanation') or q.content.get('explanation')
        errors = quality_errors(q.question_type, q.content, q.answer, explanation, strict=False)
        if errors:
            raise ValueError(f'{qid}: {errors}')
        updates.append((q, before, item))
    return updates


def run(path, db_path=DEFAULT_DB, plan_path=DEFAULT_PLAN, mode='review', apply=False):
    if mode not in ('review', 'revise'):
        raise ValueError('未知操作')
    manifest, plan = json.loads(Path(path).read_text()), json.loads(Path(plan_path).read_text())
    db_path = Path(db_path).resolve()
    with sqlite3.connect(f"{db_path.as_uri()}?mode={'rw' if apply else 'ro'}", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        updates = validate(conn, manifest, plan, mode)
        if not apply or not updates:
            return dict(validated=len(manifest['items']), pending=len(updates), applied=0)
        backup = snapshot(conn, db_path, 'legacy_'+mode, compressed=True)
        conn.execute('BEGIN IMMEDIATE')
        updates = validate(conn, manifest, plan, mode)
        now = datetime.now(timezone.utc).isoformat()
        if mode == 'revise':
            conn.execute('''CREATE TABLE IF NOT EXISTS grammar_question_revisions (
                question_id TEXT, previous_fingerprint TEXT, previous_row_json TEXT NOT NULL,
                reason TEXT NOT NULL, revised_at TEXT NOT NULL,
                PRIMARY KEY(question_id,previous_fingerprint))''')
        for q, before, item in updates:
            if mode == 'revise':
                conn.execute('INSERT OR IGNORE INTO grammar_question_revisions VALUES (?,?,?,?,?)',
                    (q.id, item['expected_fingerprint'], json.dumps(before, ensure_ascii=False), item['reason'], now))
                conn.execute("UPDATE questions SET content=?,answer=?,analysis=?,status='pending',disabled_reason=NULL,updated_at=? WHERE id=?",
                    (json.dumps(q.content, ensure_ascii=False), json.dumps(q.answer, ensure_ascii=False), q.analysis, now, q.id))
            else:
                q.content['quality_review'] = dict(method=METHOD, reviewer_kind='assistant', reviewer_name='Codex',
                    blind_attempt=False, same_author_and_reviewer=None, original_author_relationship='legacy_author_not_verified',
                    authorization=manifest['authorization'], decision='approve', fingerprint=item['fingerprint'],
                    checked_answer=item['checked_answer'], checks=item['checks'], option_reviews=item.get('option_reviews', {}),
                    note=item['reason'], reviewed_at=now)
                conn.execute("UPDATE questions SET content=?,status='active',disabled_reason=NULL,updated_at=? WHERE id=?",
                    (json.dumps(q.content, ensure_ascii=False), now, q.id))
        return dict(validated=len(manifest['items']), applied=len(updates), backup=str(backup), mode=mode)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest')
    parser.add_argument('--mode', choices=('review','revise'), default='review')
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--plan', type=Path, default=DEFAULT_PLAN)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    print(json.dumps(run(args.manifest, args.db, args.plan, args.mode, args.apply), ensure_ascii=False, indent=2))
