"""P2验收：只读实库核对数量、证据指纹、判分、旧版、来源及备份。

不能以本脚本通过替代逐题语义复核；语义证据来自已有的非盲审清单。
"""
import gzip
import hashlib
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.grammar_questions import challenge_content, stem_key
from app.services.number_grading import grade_answer
from app.services.question_authoring import digest, review_fingerprint, quality_errors
from scripts.grammar_expansion_progress import collect, DEFAULT_DB, DEFAULT_PLAN
from scripts.import_grammar_bank import read_batch


def audit(db_path=DEFAULT_DB, plan_path=DEFAULT_PLAN):
    root = Path(plan_path).parent
    plan = json.loads(Path(plan_path).read_text())
    progress = collect(db_path, plan_path)
    assert progress['current_active'] == 1160
    assert progress['baseline_frozen'] == progress['baseline_active'] == 667
    assert len(progress['coverage']) == 116 and set(progress['coverage'].values()) == {10}
    assert progress['remaining_p2'] == 0
    for phase, count in [('P1', 24), ('P2', 469)]:
        p = progress['phases'][phase]
        assert p['authored'] == p['accepted'] == count
        assert not any(p[k] for k in ('pending', 'not_imported', 'disabled'))
    assert progress['phases']['P2']['types'] == {'choice':375, 'judgment':71, 'fill_blank':23}
    assert progress['phases']['P2']['tasks'] == {'recognition':127, 'context_application':191, 'error_correction':101, 'transformation':50}
    with sqlite3.connect(f'{Path(db_path).resolve().as_uri()}?mode=ro', uri=True) as conn:
        conn.row_factory = sqlite3.Row
        assert conn.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
        rows = {}
        for row in conn.execute('SELECT * FROM questions'):
            q = SimpleNamespace(**dict(row))
            q.content, q.answer = json.loads(q.content), json.loads(q.answer)
            rows[q.id] = q
        codes = set(progress['coverage'])
        active = {q.id for q in rows.values() if q.subject == 'EN' and q.status in (None, 'active') and codes.intersection(q.content.get('grammar_topic_codes', [])) and challenge_content(q)}
        frozen = {qid for t in plan['topics'] for qid in t['baseline_question_ids']}
        new = set()
        for source in progress['sources']:
            b = read_batch(root / source['file'])
            new.update(str(uuid.uuid5(uuid.NAMESPACE_URL, f"grammar-bank:{b['batch']}:{i['id']}")) for i in b['questions'])
        assert len(new) == 493 and active == frozen | new and not new & frozen
        duplicates = defaultdict(list)
        for qid in active:
            q = rows[qid]
            key = (q.question_type, stem_key(q.content['text']), tuple(sorted(stem_key(str(v)) for v in (q.content.get('options') or {}).values())))
            duplicates[key].append(qid)
        duplicate_groups = [ids for ids in duplicates.values() if len(ids) > 1]
        assert not duplicate_groups, duplicate_groups
        seen_new, seen_old = set(), set()
        option_checks = 0
        for pattern, expected_method, author_flag, seen in [('autonomous-review-*.json', 'assistant_semantic_self_review', True, seen_new), ('legacy-review-*.json', 'assistant_legacy_semantic_review', None, seen_old)]:
            for path in sorted(root.glob(pattern)):
                manifest = json.loads(path.read_text())
                assert manifest['method'] == expected_method
                for item in manifest['items']:
                    q = rows[item['id']]
                    assert q.id not in seen
                    seen.add(q.id)
                    fp = review_fingerprint(q)
                    review = q.content['quality_review']
                    assert q.status == 'active' and not q.disabled_reason
                    assert fp == item['fingerprint'] == review['fingerprint']
                    assert review['method'] == expected_method and review['reviewer_kind'] == 'assistant'
                    assert review['blind_attempt'] is False and review['same_author_and_reviewer'] is author_flag
                    assert not review.get('reviewer_id') and review['decision'] == 'approve'
                    assert all(item['checks'].values()) and review['checks'] == item['checks']
                    assert review['checked_answer'] == item['checked_answer']
                    assert grade_answer(q.question_type, q.content, q.answer, item['checked_answer']).is_correct
                    errors = quality_errors(q.question_type, q.content, q.answer, q.analysis or q.content.get('explanation') or q.answer.get('explanation'), strict=(author_flag is True))
                    assert not errors, (q.id, errors)
                    if q.question_type == 'choice':
                        assert set(item['option_reviews']) == set(q.content['options'])
                        assert review['option_reviews'] == item['option_reviews']
                        for key in q.content['options']:
                            assert len(item['option_reviews'][key].strip()) >= 8
                            assert grade_answer('choice', q.content, q.answer, key).is_correct == (key == q.answer['correct'])
                            option_checks += 1
        assert seen_new == new and len(seen_old) == 400 and seen_old <= frozen
        legacy = json.loads((root / 'legacy-source-impact-audit-2026-10-25.json').read_text())
        assert legacy['reviewed_count'] == legacy['candidate_count'] == 396 and legacy['remaining_count'] == 0
        extra = legacy['additional_duplicate_repairs']['items']
        assert {i['id'] for i in legacy['items'] + extra} == seen_old
        revised = 0
        for item in legacy['items'] + extra:
            q = rows[item['id']]
            assert item['status'] == 'reviewed_and_active' and review_fingerprint(q) == item['review_fingerprint']
            if item['original_fingerprint'] != item['review_fingerprint']:
                revised += 1
                row = conn.execute('SELECT previous_row_json FROM grammar_question_revisions WHERE question_id=? AND previous_fingerprint=?', (q.id, item['original_fingerprint'])).fetchone()
                assert row
                old = SimpleNamespace(**json.loads(row[0])); old.content, old.answer = json.loads(old.content), json.loads(old.answer)
                assert review_fingerprint(old) == item['original_fingerprint']
                for field in ('id','subject','grade','question_type','difficulty','source'):
                    assert getattr(q, field) == getattr(old, field)
                assert q.content.get('grammar_topic_codes') == old.content.get('grammar_topic_codes')
        assert revised == 221
        latest = {}
        for path in [root / 'source-revisions-2026-10-25.json', *sorted(root.glob('source-revisions-*-2026-10-25.json'))]:
            for change in json.loads(path.read_text())['changes']:
                latest[change['code']] = change['revised_sections']
                for section in change['expected_sections']:
                    row = conn.execute('SELECT section_json FROM grammar_section_versions WHERE topic_code=? AND section_digest=?', (change['code'],digest(section))).fetchone()
                    assert row and json.loads(row[0]) == section
        assert len(latest) == 73
        for code, sections in latest.items():
            assert json.loads(conn.execute('SELECT sections FROM grammar_topics WHERE code=?',(code,)).fetchone()[0]) == sections
        archived_sections = conn.execute('SELECT COUNT(*) FROM grammar_section_versions').fetchone()[0]
        assert archived_sections == 430
    compression = json.loads((root / 'backup-compression-2026-10-25.json').read_text())
    aliases = {i['previous']: i['compressed'] for i in compression}
    backups = set()
    def scan(value):
        if isinstance(value, dict):
            for v in value.values(): scan(v)
        elif isinstance(value, list):
            for v in value: scan(v)
        elif isinstance(value, str) and 'ai_learning.db.bak_' in value and '\n' not in value and len(value) < 250:
            p = Path(aliases.get(value, value))
            if not p.is_absolute(): p = DEFAULT_DB.parents[1] / p
            backups.add(p.resolve())
    for path in root.glob('*.json'):
        scan(json.loads(path.read_text()))
    inventory = json.loads((root / 'p2-backup-verification-2026-10-25.json').read_text())
    missing = sorted(str(p) for p in backups if not p.is_file())
    assert missing == inventory['missing_historical_backups']
    available = {p for p in backups if p.is_file()}
    assert Path(inventory['final_snapshot']) in available
    assert hashlib.sha256(Path(inventory['final_snapshot']).read_bytes()).hexdigest() == inventory['final_snapshot_sha256']
    for path in available:
        opener = gzip.open if path.suffix == '.gz' else open
        with opener(path, 'rb') as f:
            assert f.read(16) == b'SQLite format 3\x00', str(path)
            while f.read(1024*1024): pass  # full gzip CRC verification
    for item in compression:
        if not Path(item['compressed']).is_file():
            continue
        with gzip.open(item['compressed'], 'rb') as f:
            h = hashlib.sha256()
            for block in iter(lambda: f.read(1024*1024), b''): h.update(block)
        assert h.hexdigest() == item['sha256']
    return dict(status='content_checks_passed_with_disclosed_historical_backup_gaps', checked_at=datetime.now(timezone.utc).isoformat(), current_active=1160, baseline_preserved=667, p1_accepted=24, p2_accepted=469, topics=116, per_topic=10, duplicate_groups=0, duplicate_definition='题型+规范化完整题干+选项集合，忽略选项顺序；不等于自动证明语义不重复', new_review_fingerprints_verified=493, legacy_review_fingerprints_verified=400, legacy_source_impact_reviewed=396, legacy_extra_reviewed=4, legacy_revised=221, archived_source_topics=73, archived_source_sections=archived_sections, choice_option_grading_checks=option_checks, verified_backups=len(available), missing_historical_backups=missing, final_snapshot=inventory['final_snapshot'], restore_test=inventory['restore_test'], p2_actual_difficulty=progress['phases']['P2']['difficulty'], p2_planned_difficulty={'1':141,'2':234,'3':94}, review_limit='新增为同助手非盲审；旧题历史作者未核验；没有教师独立盲审证明。', p3_started=False, progress=progress)


if __name__ == '__main__':
    result = audit()
    target = DEFAULT_PLAN.parent / 'p2-final-completion-audit-2026-10-25.json'
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k:v for k,v in result.items() if k != 'progress'},ensure_ascii=False,indent=2))
