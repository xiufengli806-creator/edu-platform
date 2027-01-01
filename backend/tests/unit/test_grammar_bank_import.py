import copy
import json
from pathlib import Path
import sqlite3

import pytest

from scripts.import_grammar_bank import read_batch, run, validate_batch, pending_quarantines

BATCH_PATH = Path(__file__).resolve().parents[2] / "data/grammar/2026-10-24-gap-batch.md"


@pytest.fixture
def bank(tmp_path):
    path = tmp_path / "bank.db"
    batch = read_batch(BATCH_PATH)
    with sqlite3.connect(path) as db:
        db.executescript("""
            CREATE TABLE grammar_topics(code TEXT, level INTEGER, enabled INTEGER);
            CREATE TABLE users(id TEXT, role TEXT);
            CREATE TABLE questions(id TEXT PRIMARY KEY, subject TEXT, grade INTEGER,
                question_type TEXT, difficulty INTEGER, content TEXT, answer TEXT, analysis TEXT,
                source TEXT, status TEXT, created_by TEXT, created_at TEXT, updated_at TEXT, disabled_reason TEXT);
            INSERT INTO users VALUES ('teacher', 'teacher');
        """)
        db.executemany("INSERT INTO grammar_topics VALUES (?,3,1)",
                       [(c,) for c in {c for q in batch["questions"] for c in q["grammar_topic_codes"]}])
    return path


def test_complete_batch_is_valid_and_incremental_import_preserves_ids(bank):
    assert run(BATCH_PATH, bank)["new"] == 145
    first = run(BATCH_PATH, bank, True)
    assert first["applied"] == 145
    assert Path(first["backup"]).exists()
    with sqlite3.connect(first["backup"]) as backup:
        assert backup.execute("SELECT count(*) FROM questions").fetchone()[0] == 0
    with sqlite3.connect(bank) as db:
        before = db.execute("SELECT id FROM questions ORDER BY id").fetchall()
        assert db.execute("SELECT count(*) FROM questions WHERE status='pending'").fetchone()[0] == 145
    assert run(BATCH_PATH, bank, True)["applied"] == 0
    with sqlite3.connect(bank) as db:
        assert db.execute("SELECT id FROM questions ORDER BY id").fetchall() == before


@pytest.mark.parametrize("bad", ["answer", "duplicate", "topic", "explanation"])
def test_invalid_last_item_rejects_whole_batch(bank, bad):
    batch = copy.deepcopy(read_batch(BATCH_PATH))
    q = batch["questions"][-1]
    if bad == "answer":
        q["answer"] = "Z"
    elif bad == "duplicate":
        q["options"]["B"] = q["options"]["A"].upper()
    elif bad == "topic":
        q["grammar_topic_codes"] = ["not_a_topic"]
    else:
        q["explanation"] = ""
    with sqlite3.connect(bank) as db:
        with pytest.raises(ValueError):
            validate_batch(db, batch)
        assert db.execute("SELECT count(*) FROM questions").fetchone()[0] == 0


def test_existing_stem_cannot_be_duplicated_in_new_batch(bank):
    run(BATCH_PATH, bank, True)
    batch = read_batch(BATCH_PATH)
    batch["batch"] = "another_batch"
    with sqlite3.connect(bank) as db, pytest.raises(ValueError, match="题干重复"):
        validate_batch(db, batch)


def test_existing_question_cannot_be_silently_rewritten(bank):
    run(BATCH_PATH, bank, True)
    batch = read_batch(BATCH_PATH)
    batch["questions"][0]["explanation"] += " 修订内容。"
    with sqlite3.connect(bank) as db, pytest.raises(ValueError, match="不能覆盖历史题"):
        validate_batch(db, batch)


def test_quarantine_preserves_legacy_question_and_requires_unchanged_stem(bank):
    batch = read_batch(BATCH_PATH)
    item = batch["quarantine"][0]
    with sqlite3.connect(bank) as db:
        db.execute("INSERT INTO questions (id,subject,content,status) VALUES (?,'EN',?,'active')",
                   (item["id"], json.dumps({"text": item["expected_text"]})))
        assert pending_quarantines(db, batch) == [item]
    result = run(BATCH_PATH, bank, True)
    assert result["quarantined"] == 1
    with sqlite3.connect(bank) as db:
        assert db.execute("SELECT status FROM questions WHERE id=?", (item["id"],)).fetchone()[0] == "disabled"
        db.execute("UPDATE questions SET content=? WHERE id=?", (json.dumps({"text": "changed"}), item["id"]))
        with pytest.raises(ValueError, match="需重新复核"):
            pending_quarantines(db, batch)


def test_reimport_preserves_reviewed_status_and_review_evidence(bank):
    run(BATCH_PATH, bank, True)
    with sqlite3.connect(bank) as db:
        qid, raw = db.execute("SELECT id,content FROM questions LIMIT 1").fetchone()
        content = json.loads(raw)
        content["quality_review"] = {"decision": "approve", "reviewer_id": "teacher"}
        db.execute("UPDATE questions SET status='active',content=? WHERE id=?", (json.dumps(content, ensure_ascii=False), qid))
    assert run(BATCH_PATH, bank, True)["applied"] == 0
    with sqlite3.connect(bank) as db:
        status, raw = db.execute("SELECT status,content FROM questions WHERE id=?", (qid,)).fetchone()
        assert status == "active" and json.loads(raw)["quality_review"]["decision"] == "approve"


PILOT_PATH = BATCH_PATH.with_name('2026-10-24-p1-pilot.md')


@pytest.fixture
def pilot_bank(bank):
    # 来源快照来自固定稿件，不读取开发者的运行库，确保回归可独立运行。
    batch = read_batch(PILOT_PATH)
    source_path = PILOT_PATH.with_name('p1-source-snapshot-2026-10-24.json')
    sources = json.loads(source_path.read_text())
    with sqlite3.connect(bank) as db:
        db.execute('ALTER TABLE grammar_topics ADD COLUMN sections TEXT')
        for code, sections in sources.items():
            db.execute('DELETE FROM grammar_topics WHERE code=?', (code,))
            db.execute('INSERT INTO grammar_topics VALUES (?,3,1,?)', (code,json.dumps(sections)))
    return bank


def test_pilot_quota_and_v2_persistence(pilot_bank):
    from collections import Counter
    batch=read_batch(PILOT_PATH)
    qs=batch['questions']
    assert Counter(q['question_type'] for q in qs)==dict(choice=20,judgment=3,fill_blank=1)
    assert Counter(q['difficulty'] for q in qs)=={1:7,2:12,3:5}
    assert Counter(q['answer'] for q in qs if q['question_type']=='choice')==dict.fromkeys('ABCD',5)
    assert len({q['primary_grammar_topic_code'] for q in qs})==6
    for code in {q['primary_grammar_topic_code'] for q in qs}:
        assert {q['task_type'] for q in qs if q['primary_grammar_topic_code']==code}=={'recognition','context_application','error_correction','transformation'}
    assert run(PILOT_PATH,pilot_bank)['new']==24
    assert run(PILOT_PATH,pilot_bank,True)['applied']==24
    with sqlite3.connect(pilot_bank) as db:
        rows=db.execute('SELECT status,content FROM questions').fetchall()
        assert len(rows)==24 and all(r[0]=='pending' for r in rows)
        for _,raw in rows:
            content=json.loads(raw)
            assert content['authoring_version']==2 and content['source_section']['digest']
            assert content['grammar_topic_codes']==[content['primary_grammar_topic_code']]
            assert 'quality_review' not in content
        qid=db.execute('SELECT id FROM questions LIMIT 1').fetchone()[0]
        content=json.loads(db.execute('SELECT content FROM questions WHERE id=?',(qid,)).fetchone()[0])
        content['quality_review']={'reviewer_id':'isolated-test-teacher'}
        db.execute("UPDATE questions SET status='active',content=? WHERE id=?",(json.dumps(content),qid))
    assert run(PILOT_PATH,pilot_bank,True)['applied']==0
    with sqlite3.connect(pilot_bank) as db:
        assert json.loads(db.execute('SELECT content FROM questions WHERE id=?',(qid,)).fetchone()[0])['quality_review']


@pytest.mark.parametrize('bad',['blueprint','diagnosis','source','family','primary','review','downgrade'])
def test_v2_invalid_candidate_rejects_whole_batch(pilot_bank,bad):
    batch=read_batch(PILOT_PATH);q=batch['questions'][0]
    if bad=='blueprint':q['difficulty']=3
    elif bad=='diagnosis':q['distractor_diagnostics']={}
    elif bad=='source':q['source_section']['digest']='forged';batch['blueprint'][0]['source_section']['digest']='forged'
    elif bad=='family':q['family_id']='fake';batch['blueprint'][0]['family_id']='fake'
    elif bad=='primary':q['grammar_topic_codes'].append('article_02')
    elif bad=='review':q['quality_review']={'decision':'approve'}
    else:batch['authoring_version']=1
    with sqlite3.connect(pilot_bank) as db,pytest.raises(ValueError):validate_batch(db,batch)
    with sqlite3.connect(pilot_bank) as db:assert db.execute('SELECT count(*) FROM questions').fetchone()[0]==0


def test_primary_mapping_correction_preserves_content_answer_and_history(pilot_bank):
    batch=read_batch(PILOT_PATH);item=batch['primary_corrections'][0]
    old={'text':item['expected_text'],'grammar_topic_codes':item['expected_codes'],'options':{'A':'x'}}
    with sqlite3.connect(pilot_bank) as db:
        db.execute('INSERT INTO grammar_topics VALUES (?,3,1,?)',(item['primary'],'[]'))
        db.execute("INSERT INTO questions(id,subject,content,answer,status) VALUES (?,'EN',?,?,'active')",(item['id'],json.dumps(old),'{"correct":"C"}'))
    assert run(PILOT_PATH,pilot_bank)['pending_primary_corrections']==1
    assert run(PILOT_PATH,pilot_bank,True)['primary_corrected']==1
    with sqlite3.connect(pilot_bank) as db:
        status,raw,answer=db.execute('SELECT status,content,answer FROM questions WHERE id=?',(item['id'],)).fetchone()
        content=json.loads(raw)
        assert status=='active' and answer=='{"correct":"C"}'
        assert content['text']==old['text'] and content['options']==old['options']
        assert content['grammar_topic_codes']==[item['primary']]
        assert content['primary_mapping_review']['previous_codes']==item['expected_codes']
        assert 'quality_review' not in content
    assert run(PILOT_PATH,pilot_bank,True)['pending_primary_corrections']==0


def test_changed_legacy_question_blocks_all_writes(pilot_bank):
    item=read_batch(PILOT_PATH)['primary_corrections'][0]
    with sqlite3.connect(pilot_bank) as db:
        db.execute('INSERT INTO questions(id,content,answer) VALUES (?,?,?)',(item['id'],json.dumps({'text':'changed'}),'{}'))
    with pytest.raises(ValueError,match='旧题内容'):run(PILOT_PATH,pilot_bank,True)
    with sqlite3.connect(pilot_bank) as db:assert db.execute('SELECT count(*) FROM questions').fetchone()[0]==1


P2_PATH = BATCH_PATH.with_name('2026-10-25-p2-start.md')


@pytest.fixture
def p2_bank(bank):
    sources=json.loads(P2_PATH.with_name('p2-start-source-snapshot-2026-10-25.json').read_text())
    with sqlite3.connect(bank) as db:
        db.execute('ALTER TABLE grammar_topics ADD COLUMN sections TEXT')
        for code,sections in sources.items():
            db.execute('DELETE FROM grammar_topics WHERE code=?',(code,))
            db.execute('INSERT INTO grammar_topics VALUES (?,3,1,?)',(code,json.dumps(sections)))
    return bank


def test_p2_start_stays_within_plan_and_retains_review_data_on_reimport(p2_bank):
    from collections import Counter
    from scripts.import_grammar_bank import V2_FIELDS
    batch=read_batch(P2_PATH);qs=batch['questions']
    plan=json.loads(P2_PATH.with_name('expansion-plan-2026-10-24.json').read_text())
    allocations={t['code']:t['fill_to_ten'] for t in plan['topics']}
    counts=Counter(q['primary_grammar_topic_code'] for q in qs)
    assert len(qs)==64 and len(counts)==12
    assert all(count<=allocations[code] for code,count in counts.items())
    assert len(batch['micro_batches'])==8 and all(len(g['items'])==8 for g in batch['micro_batches'])
    assert Counter(q['question_type'] for q in qs)==dict(choice=51,judgment=10,fill_blank=3)
    assert Counter(q['answer'] for q in qs if q['question_type']=='choice')==dict(A=13,B=13,C=13,D=12)
    for code,count in counts.items():
        if count>=4:
            selected=[q for q in qs if q['primary_grammar_topic_code']==code]
            assert len({q['task_type'] for q in selected})>=3
            assert len({q['rule_id'] for q in selected})>=2
    assert run(P2_PATH,p2_bank)['new']==64
    assert run(P2_PATH,p2_bank,True)['applied']==64
    with sqlite3.connect(p2_bank) as db:
        rows=db.execute('SELECT id,content,status FROM questions').fetchall()
        expected={q['blueprint_id']:q for q in qs}
        for _,raw,status in rows:
            content=json.loads(raw);q=expected[content['blueprint_id']]
            assert status=='pending' and 'quality_review' not in content
            for key in V2_FIELDS:
                if key in q:assert content[key]==q[key]
        qid,raw,_=rows[0];content=json.loads(raw)
        content['quality_review']={'reviewer_id':'isolated-test-teacher','decision':'approve'}
        db.execute("UPDATE questions SET status='active',content=? WHERE id=?",(json.dumps(content),qid))
    assert run(P2_PATH,p2_bank,True)['applied']==0
    with sqlite3.connect(p2_bank) as db:
        row=db.execute('SELECT status,content FROM questions WHERE id=?',(qid,)).fetchone()
        assert row[0]=='active' and json.loads(row[1])['quality_review']['reviewer_id']=='isolated-test-teacher'


def test_p2_bad_final_item_does_not_write_partial_batch(p2_bank,tmp_path):
    batch=read_batch(P2_PATH);batch['questions'][-1]['explanation']='过短'
    draft=tmp_path/'bad.md';draft.write_text('```json\n'+json.dumps(batch,ensure_ascii=False)+'\n```')
    with pytest.raises(ValueError):run(draft,p2_bank,True)
    with sqlite3.connect(p2_bank) as db:assert db.execute('SELECT count(*) FROM questions').fetchone()[0]==0


def test_source_revision_archives_versions_only_for_existing_questions(pilot_bank,tmp_path):
    from scripts.revise_grammar_sources import run as revise
    revisions=json.loads(PILOT_PATH.with_name('source-revisions-2026-10-25.json').read_text())
    revisions['changes']=[item for item in revisions['changes'] if item['code']=='future_simple_04']
    path=tmp_path/'revision.json';path.write_text(json.dumps(revisions,ensure_ascii=False))
    # 与运行库一致，讲解模型有更新时间列。
    with sqlite3.connect(pilot_bank) as db:db.execute('ALTER TABLE grammar_topics ADD COLUMN updated_at TEXT')
    assert run(PILOT_PATH,pilot_bank,True)['applied']==24
    assert revise(path,pilot_bank)['pending']==1
    result=revise(path,pilot_bank,True)
    assert result['applied']==1 and Path(result['backup']).exists()
    assert run(PILOT_PATH,pilot_bank,True)['applied']==0
    assert revise(path,pilot_bank,True)['applied']==0
    with sqlite3.connect(pilot_bank) as db:
        assert db.execute('SELECT count(*) FROM grammar_section_versions').fetchone()[0]>0
        batch=read_batch(PILOT_PATH);batch['batch']='new-batch-cannot-use-obsolete-rules'
        with pytest.raises(ValueError,match='来源快照'):validate_batch(db,batch)
    revisions['changes'][0]['expected_sections'][0]['content']='unexpected concurrent edit'
    revisions['changes'][0]['revised_sections'][0]['content']='new attempt'
    path.write_text(json.dumps(revisions,ensure_ascii=False))
    with pytest.raises(ValueError,match='版本已变化'):revise(path,pilot_bank,True)


def test_compressed_backup_can_restore_database(p2_bank,tmp_path):
    import gzip
    result=run(P2_PATH,p2_bank,True,compressed_backup=True)
    backup=Path(result['backup']);assert backup.suffix=='.gz'
    restored=tmp_path/'restored.db'
    with gzip.open(backup,'rb') as source:restored.write_bytes(source.read())
    with sqlite3.connect(restored) as db:
        assert db.execute('PRAGMA quick_check').fetchone()[0]=='ok'
        assert db.execute('SELECT count(*) FROM questions').fetchone()[0]==0
    assert not backup.with_suffix('').exists()


def _review_item(db,qid):
    from types import SimpleNamespace
    from app.services.question_authoring import review_fingerprint
    db.row_factory=sqlite3.Row
    q=SimpleNamespace(**dict(db.execute('SELECT * FROM questions WHERE id=?',(qid,)).fetchone()))
    q.content=json.loads(q.content);q.answer=json.loads(q.answer)
    return dict(id=qid,fingerprint=review_fingerprint(q),checked_answer=q.answer['correct'],
        reason='隔离测试中的明确语法复核：已核对主语搭配和所有选项，并确认规则及解析一致。',
        checks=dict.fromkeys(('context_sufficient','unique_answer','explanation_consistent','answer_supported'),True),
        option_reviews={k:'隔离测试逐项核对：此选项已按具体主语与给定语境检查。' for k in q.content.get('options',{})})


def test_assistant_review_keeps_truthful_identity_and_requires_complete_evidence(pilot_bank,tmp_path):
    from scripts.review_grammar_batch import run as review
    run(PILOT_PATH,pilot_bank,True)
    with sqlite3.connect(pilot_bank) as db:
        qid=db.execute("SELECT id FROM questions WHERE question_type='choice' LIMIT 1").fetchone()[0]
        item=_review_item(db,qid)
    manifest=dict(method='assistant_semantic_self_review',reviewer_kind='assistant',reviewer_name='Codex',
        blind_attempt=False,same_author_and_reviewer=True,authorization='隔离测试明确授权助手自主复核',
        batches=[read_batch(PILOT_PATH)['batch']],items=[item])
    path=tmp_path/'review.json'
    bad=copy.deepcopy(manifest);bad['items'][0]['option_reviews']={}
    path.write_text(json.dumps(bad))
    with pytest.raises(ValueError,match='逐项记录'):review(path,pilot_bank,True)
    bad=copy.deepcopy(manifest);bad['items'][0]['fingerprint']='stale'
    path.write_text(json.dumps(bad))
    with pytest.raises(ValueError,match='版本变化'):review(path,pilot_bank,True)
    bad=copy.deepcopy(manifest);bad['blind_attempt']=True
    path.write_text(json.dumps(bad))
    with pytest.raises(ValueError,match='非盲审'):review(path,pilot_bank,True)
    path.write_text(json.dumps(manifest))
    assert review(path,pilot_bank,True)['applied']==1
    assert review(path,pilot_bank,True)['applied']==0
    with sqlite3.connect(pilot_bank) as db:
        status,raw=db.execute('SELECT status,content FROM questions WHERE id=?',(qid,)).fetchone()
        evidence=json.loads(raw)['quality_review']
        assert status=='active' and evidence['reviewer_kind']=='assistant'
        assert evidence['blind_attempt'] is False and evidence['same_author_and_reviewer'] is True
        assert 'reviewer_id' not in evidence


def test_candidate_revision_archives_previous_rows_and_clears_review(pilot_bank,tmp_path):
    from scripts.revise_grammar_questions import run as revise
    from app.services.question_authoring import review_fingerprint
    from types import SimpleNamespace
    run(PILOT_PATH,pilot_bank,True)
    with sqlite3.connect(pilot_bank) as db:
        db.row_factory=sqlite3.Row
        row=dict(db.execute('SELECT * FROM questions LIMIT 1').fetchone());qid=row['id']
        q=SimpleNamespace(**row);q.content=json.loads(q.content);q.answer=json.loads(q.answer)
        q.content['quality_review']={'method':'assistant_semantic_self_review'}
        db.execute("UPDATE questions SET content=?,status='active' WHERE id=?",(json.dumps(q.content),qid))
        fingerprint=review_fingerprint(q)
        patch={'text':'请根据明确的文字位置作答。'+q.content['text']}
        q.content.update(patch);q.content.pop('quality_review')
        item=dict(id=qid,expected_fingerprint=fingerprint,post_fingerprint=review_fingerprint(q),patch=patch,
                  reason='隔离测试修订：补充语境，保留题目ID和答案，强制撤回待审。')
    path=tmp_path/'revision.json';path.write_text(json.dumps(dict(items=[item])))
    assert revise(path,pilot_bank,True)['applied']==1
    assert revise(path,pilot_bank,True)['applied']==0
    with sqlite3.connect(pilot_bank) as db:
        status,raw=db.execute('SELECT status,content FROM questions WHERE id=?',(qid,)).fetchone()
        assert status=='pending' and 'quality_review' not in json.loads(raw)
        prior=json.loads(db.execute('SELECT previous_row_json FROM grammar_question_revisions WHERE question_id=?',(qid,)).fetchone()[0])
        assert prior['status']=='active' and json.loads(prior['answer'])==json.loads(row['answer'])
    bad=copy.deepcopy(item);bad['post_fingerprint']='wrong';bad['expected_fingerprint']='stale'
    path.write_text(json.dumps(dict(items=[bad])))
    with pytest.raises(ValueError,match='版本已变化'):revise(path,pilot_bank,True)


POS_PATH = BATCH_PATH.with_name('2026-10-25-p2-pos.md')


@pytest.fixture
def pos_bank(bank):
    sources=json.loads(POS_PATH.with_name('p2-pos-source-snapshot-2026-10-25.json').read_text())
    with sqlite3.connect(bank) as db:
        db.execute('ALTER TABLE grammar_topics ADD COLUMN sections TEXT')
        for code,sections in sources.items():
            db.execute('DELETE FROM grammar_topics WHERE code=?',(code,))
            db.execute('INSERT INTO grammar_topics VALUES (?,3,1,?)',(code,json.dumps(sections)))
    return bank


def test_p2_pos_batch_fills_its_topic_quota_and_reimport_preserves_release(pos_bank):
    from collections import Counter
    from scripts.import_grammar_bank import V2_FIELDS
    batch=read_batch(POS_PATH);qs=batch['questions']
    plan=json.loads(POS_PATH.with_name('expansion-plan-2026-10-24.json').read_text())
    counts=Counter(q['primary_grammar_topic_code'] for q in qs)
    planned={t['code']:t['fill_to_ten'] for t in plan['topics']}
    combined=counts+Counter(q['primary_grammar_topic_code'] for q in read_batch(P2_PATH)['questions'])
    assert sum(combined.values())==128 and all(count<=planned[code] for code,count in combined.items())
    assert len(qs)==64 and len(counts)==16
    assert all(count==planned[code] for code,count in counts.items())
    assert len(batch['micro_batches'])==8 and all(len(group['items'])==8 for group in batch['micro_batches'])
    assert {q['id'] for q in qs}=={f'P2-{n:03}' for n in range(65,129)}
    assert Counter(q['question_type'] for q in qs)==dict(choice=51,judgment=10,fill_blank=3)
    for code,count in counts.items():
        if count>=4:
            selected=[q for q in qs if q['primary_grammar_topic_code']==code]
            assert len({q['task_type'] for q in selected})>=3
            assert len({q['rule_id'] for q in selected})>=2
    assert run(POS_PATH,pos_bank)['new']==64
    assert run(POS_PATH,pos_bank,True,compressed_backup=True)['applied']==64
    with sqlite3.connect(pos_bank) as db:
        for raw,status in db.execute('SELECT content,status FROM questions'):
            content=json.loads(raw)
            assert status=='pending' and content['source_section']['digest']
            q=next(q for q in qs if q['id']==content['batch_item_id'])
            for key in V2_FIELDS:
                if key in q:assert content[key]==q[key]
        qid,raw=db.execute('SELECT id,content FROM questions LIMIT 1').fetchone();content=json.loads(raw)
        content['quality_review']={'method':'assistant_semantic_self_review','reviewer_kind':'assistant'}
        db.execute("UPDATE questions SET status='active',content=? WHERE id=?",(json.dumps(content),qid))
    assert run(POS_PATH,pos_bank,True)['applied']==0
    with sqlite3.connect(pos_bank) as db:
        status,raw=db.execute('SELECT status,content FROM questions WHERE id=?',(qid,)).fetchone()
        assert status=='active' and json.loads(raw)['quality_review']['reviewer_kind']=='assistant'


def test_pos_source_revisions_remove_false_absolute_rules():
    sources=json.loads(POS_PATH.with_name('p2-pos-source-snapshot-2026-10-25.json').read_text())
    assert '禁止' in sources['noun_05'][2]['content'] and '不能' in sources['noun_05'][2]['content']
    assert '❌ 错误：The **table' not in sources['noun_05'][7]['content']
    assert '首次' in sources['article_03'][4]['content']
    assert '不能' in sources['article_04'][3]['content']
    assert '固定精确百分比' in sources['adverb_04'][1]['content']


def test_pos_fill_items_accept_only_the_requested_word_forms():
    from app.services.number_grading import grade_answer
    qs={q['id']:q for q in read_batch(POS_PATH)['questions']}
    wrong={'P2-079':['fifty','fifteenth','15'], 'P2-093':['am','is','be'], 'P2-118':['child','childs','childrens']}
    for key,answers in wrong.items():
        q=qs[key];expected={'correct':q['answer']}
        assert grade_answer('fill_blank',q,expected,q['answer'].upper()).is_correct
        for value in answers:assert not grade_answer('fill_blank',q,expected,value).is_correct


def test_expansion_progress_counts_live_reviewed_rows_not_manifests(pos_bank,tmp_path):
    from scripts.grammar_expansion_progress import collect
    from scripts.review_grammar_batch import run as review
    run(POS_PATH,pos_bank,True)
    plan=tmp_path/'expansion-plan.json'
    plan.write_text(POS_PATH.with_name('expansion-plan-2026-10-24.json').read_text())
    (tmp_path/POS_PATH.name).write_text(POS_PATH.read_text())
    report=collect(pos_bank,plan)
    assert report['phases']['P2']['authored']==64
    assert report['phases']['P2']['pending']==64
    assert report['phases']['P2']['accepted']==0 and report['current_active']==0
    with sqlite3.connect(pos_bank) as db:
        qid=db.execute("SELECT id FROM questions WHERE question_type='choice' LIMIT 1").fetchone()[0]
        item=_review_item(db,qid)
    path=tmp_path/'review.json';path.write_text(json.dumps(dict(method='assistant_semantic_self_review',
        reviewer_kind='assistant',blind_attempt=False,same_author_and_reviewer=True,authorization='隔离测试：明确授权助手复核',
        batches=[read_batch(POS_PATH)['batch']],items=[item])))
    assert review(path,pos_bank,True)['applied']==1
    report=collect(pos_bank,plan)
    assert report['phases']['P2']['accepted']==1 and report['current_active']==1
    assert report['baseline_active']==0 and report['baseline_frozen']==667
    with sqlite3.connect(pos_bank) as db:db.execute('UPDATE questions SET analysis=? WHERE id=?',('新的解析改变了审核指纹，必须重新审题。',qid))
    with pytest.raises(ValueError,match='自审记录'):collect(pos_bank,plan)


WORDS_PATH = BATCH_PATH.with_name('2026-10-25-p2-words.md')


@pytest.fixture
def words_bank(bank):
    sources=json.loads(WORDS_PATH.with_name('p2-words-source-snapshot-2026-10-25.json').read_text())
    with sqlite3.connect(bank) as db:
        db.execute('ALTER TABLE grammar_topics ADD COLUMN sections TEXT')
        for code,sections in sources.items():
            db.execute('DELETE FROM grammar_topics WHERE code=?',(code,))
            db.execute('INSERT INTO grammar_topics VALUES (?,3,1,?)',(code,json.dumps(sections)))
    return bank


def test_p2_words_completes_word_allocations_and_preserves_pending_isolation(words_bank):
    from collections import Counter
    batch=read_batch(WORDS_PATH);qs=batch['questions']
    plan=json.loads(WORDS_PATH.with_name('expansion-plan-2026-10-24.json').read_text())
    topics={t['code']:t for t in plan['topics']}
    all_qs=[q for path in (P2_PATH,POS_PATH,WORDS_PATH) for q in read_batch(path)['questions']]
    counts=Counter(q['primary_grammar_topic_code'] for q in all_qs)
    assert len(all_qs)==192
    assert all(count<=topics[code]['fill_to_ten'] for code,count in counts.items())
    word_topics=[t for t in plan['topics'] if t['board']=='part_of_speech']
    assert sum(counts[t['code']] for t in word_topics)==127
    assert all(counts[t['code']]==t['fill_to_ten'] for t in word_topics)
    assert {q['id'] for q in qs}=={f'P2-{n:03}' for n in range(129,193)}
    assert Counter(q['question_type'] for q in qs)==dict(choice=51,judgment=10,fill_blank=3)
    assert len(batch['micro_batches'])==8 and all(len(b['items'])==8 for b in batch['micro_batches'])
    assert run(WORDS_PATH,words_bank)['new']==64
    assert run(WORDS_PATH,words_bank,True,compressed_backup=True)['applied']==64
    with sqlite3.connect(words_bank) as db:
        assert db.execute("SELECT count(*) FROM questions WHERE status='pending'").fetchone()[0]==64
        for raw, in db.execute('SELECT content FROM questions'):
            content=json.loads(raw)
            assert content['authoring_version']==2 and 'quality_review' not in content
            assert content['primary_grammar_topic_code'] in content['grammar_topic_codes']
    assert run(WORDS_PATH,words_bank,True)['applied']==0


def test_words_fill_items_enforce_case_number_and_selected_auxiliary():
    from app.services.number_grading import grade_answer
    qs={q['id']:q for q in read_batch(WORDS_PATH)['questions']}
    wrong={'P2-168':['we','our','ours'], 'P2-171':['this','that','these'], 'P2-189':['do','did','doesn\'t']}
    for key,answers in wrong.items():
        q=qs[key];expected={'correct':q['answer']}
        assert grade_answer('fill_blank',q,expected,q['answer'].lower()).is_correct
        for value in answers:assert not grade_answer('fill_blank',q,expected,value).is_correct


SENTENCE_PATH = BATCH_PATH.with_name('2026-10-25-p2-sentence.md')


@pytest.fixture
def sentence_bank(bank):
    sources=json.loads(SENTENCE_PATH.with_name('p2-sentence-source-snapshot-2026-10-25.json').read_text())
    with sqlite3.connect(bank) as db:
        db.execute('ALTER TABLE grammar_topics ADD COLUMN sections TEXT')
        for code,sections in sources.items():
            db.execute('DELETE FROM grammar_topics WHERE code=?',(code,))
            db.execute('INSERT INTO grammar_topics VALUES (?,3,1,?)',(code,json.dumps(sections)))
    return bank


def test_p2_sentence_fills_component_pattern_budgets_and_stays_pending(sentence_bank):
    from collections import Counter
    batch=read_batch(SENTENCE_PATH);qs=batch['questions']
    plan=json.loads(SENTENCE_PATH.with_name('expansion-plan-2026-10-24.json').read_text())
    topics={t['code']:t for t in plan['topics']}
    all_qs=[q for path in (P2_PATH,POS_PATH,WORDS_PATH,SENTENCE_PATH) for q in read_batch(path)['questions']]
    counts=Counter(q['primary_grammar_topic_code'] for q in all_qs)
    assert len(all_qs)==256
    assert all(count<=topics[code]['fill_to_ten'] for code,count in counts.items())
    completed=[f'sent_component_{n:02}' for n in range(1,9)]+[f'basic_pattern_{n:02}' for n in range(1,7)]+['sent_type_01']
    assert all(counts[code]==topics[code]['fill_to_ten'] for code in completed)
    assert {q['id'] for q in qs}=={f'P2-{n:03}' for n in range(193,257)}
    assert Counter(q['question_type'] for q in qs)==dict(choice=51,judgment=10,fill_blank=3)
    assert Counter(q['answer'] for q in qs if q['question_type']=='judgment')=={'正确':5,'错误':5}
    assert len(batch['micro_batches'])==8 and all(len(b['items'])==8 for b in batch['micro_batches'])
    assert run(SENTENCE_PATH,sentence_bank)['new']==64
    assert run(SENTENCE_PATH,sentence_bank,True,compressed_backup=True)['applied']==64
    with sqlite3.connect(sentence_bank) as db:
        assert db.execute("SELECT count(*) FROM questions WHERE status='pending'").fetchone()[0]==64
        assert all('quality_review' not in json.loads(raw) for raw, in db.execute('SELECT content FROM questions'))
    assert run(SENTENCE_PATH,sentence_bank,True)['applied']==0


def test_sentence_fill_preserves_gerund_passive_infinitive_and_past_negative():
    from app.services.number_grading import grade_answer
    qs={q['id']:q for q in read_batch(SENTENCE_PATH)['questions']}
    wrong={'P2-198':['learn','learned','To learn'], 'P2-228':['for','of',''], 'P2-243':['does','had','was']}
    for key,answers in wrong.items():
        q=qs[key];expected={'correct':q['answer']}
        assert grade_answer('fill_blank',q,expected,q['answer'].lower()).is_correct
        for value in answers:assert not grade_answer('fill_blank',q,expected,value).is_correct


COMPLEX_PATH = BATCH_PATH.with_name('2026-10-25-p2-complex.md')


@pytest.fixture
def complex_bank(bank):
    sources=json.loads(COMPLEX_PATH.with_name('p2-complex-source-snapshot-2026-10-25.json').read_text())
    with sqlite3.connect(bank) as db:
        db.execute('ALTER TABLE grammar_topics ADD COLUMN sections TEXT')
        for code,sections in sources.items():
            db.execute('DELETE FROM grammar_topics WHERE code=?',(code,))
            db.execute('INSERT INTO grammar_topics VALUES (?,3,1,?)',(code,json.dumps(sections)))
    return bank


def test_p2_complex_completes_sentence_allocations_and_preserves_pending_isolation(complex_bank):
    from collections import Counter
    batch=read_batch(COMPLEX_PATH);qs=batch['questions']
    plan=json.loads(COMPLEX_PATH.with_name('expansion-plan-2026-10-24.json').read_text())
    topics={t['code']:t for t in plan['topics']}
    all_qs=[q for path in (P2_PATH,POS_PATH,WORDS_PATH,SENTENCE_PATH,COMPLEX_PATH) for q in read_batch(path)['questions']]
    counts=Counter(q['primary_grammar_topic_code'] for q in all_qs)
    assert len(all_qs)==326
    assert all(count<=topics[code]['fill_to_ten'] for code,count in counts.items())
    completed=[t for t in plan['topics'] if t['board'] in ('part_of_speech','sentence')]
    assert all(counts[t['code']]==t['fill_to_ten'] for t in completed)
    assert {q['id'] for q in qs}=={f'P2-{n:03}' for n in range(257,327)}
    assert Counter(q['question_type'] for q in qs)==dict(choice=56,judgment=11,fill_blank=3)
    assert Counter(q['answer'] for q in qs if q['question_type']=='judgment')=={'正确':6,'错误':5}
    assert len(batch['micro_batches'])==9 and [len(b['items']) for b in batch['micro_batches']]==[8]*8+[6]
    assert run(COMPLEX_PATH,complex_bank)['new']==70
    assert run(COMPLEX_PATH,complex_bank,True,compressed_backup=True)['applied']==70
    with sqlite3.connect(complex_bank) as db:
        assert db.execute("SELECT count(*) FROM questions WHERE status='pending'").fetchone()[0]==70
        assert all('quality_review' not in json.loads(raw) for raw, in db.execute('SELECT content FROM questions'))
    assert run(COMPLEX_PATH,complex_bank,True)['applied']==0


def test_complex_fill_preserves_unless_polarity_so_quantity_and_future_existence():
    from app.services.number_grading import grade_answer
    qs={q['id']:q for q in read_batch(COMPLEX_PATH)['questions']}
    wrong={'P2-274':['if','because','although'], 'P2-296':['such','too','very'], 'P2-314':['is','are','have']}
    for key,answers in wrong.items():
        q=qs[key];expected={'correct':q['answer']}
        assert grade_answer('fill_blank',q,expected,q['answer'].lower()).is_correct
        for value in answers:assert not grade_answer('fill_blank',q,expected,value).is_correct


TENSE_PATH = BATCH_PATH.with_name('2026-10-25-p2-tense.md')


@pytest.fixture
def tense_bank(bank):
    sources=json.loads(TENSE_PATH.with_name('p2-tense-source-snapshot-2026-10-25.json').read_text())
    with sqlite3.connect(bank) as db:
        db.execute('ALTER TABLE grammar_topics ADD COLUMN sections TEXT')
        for code,sections in sources.items():
            db.execute('DELETE FROM grammar_topics WHERE code=?',(code,))
            db.execute('INSERT INTO grammar_topics VALUES (?,3,1,?)',(code,json.dumps(sections)))
    return bank


def test_p2_tense_completes_fifteen_budgets_without_overallocating(tense_bank):
    from collections import Counter
    batch=read_batch(TENSE_PATH);qs=batch['questions']
    plan=json.loads(TENSE_PATH.with_name('expansion-plan-2026-10-24.json').read_text())
    topics={t['code']:t for t in plan['topics']}
    paths=(P2_PATH,POS_PATH,WORDS_PATH,SENTENCE_PATH,COMPLEX_PATH,TENSE_PATH)
    all_qs=[q for path in paths for q in read_batch(path)['questions']]
    counts=Counter(q['primary_grammar_topic_code'] for q in all_qs)
    assert len(all_qs)==390
    assert all(count<=topics[code]['fill_to_ten'] for code,count in counts.items())
    completed={q['primary_grammar_topic_code'] for q in qs}-{'present_simple_04'}
    assert len(completed)==15
    assert all(counts[code]==topics[code]['fill_to_ten'] for code in completed)
    assert topics['present_simple_04']['fill_to_ten']-counts['present_simple_04']==2
    assert {q['id'] for q in qs}=={f'P2-{n:03}' for n in range(327,391)}
    assert Counter(q['question_type'] for q in qs)==dict(choice=52,judgment=9,fill_blank=3)
    assert Counter(q['answer'] for q in qs if q['question_type']=='judgment')=={'正确':5,'错误':4}
    assert len(batch['micro_batches'])==8 and all(len(b['items'])==8 for b in batch['micro_batches'])
    assert run(TENSE_PATH,tense_bank)['new']==64
    assert run(TENSE_PATH,tense_bank,True,compressed_backup=True)['applied']==64
    with sqlite3.connect(tense_bank) as db:
        assert db.execute("SELECT count(*) FROM questions WHERE status='pending'").fetchone()[0]==64
        content=[json.loads(raw) for raw, in db.execute('SELECT content FROM questions')]
        assert all('quality_review' not in raw for raw in content)
        assert any(raw.get('word_bank')==['in','ago','at'] for raw in content)
    assert run(TENSE_PATH,tense_bank,True)['applied']==0


def test_tense_fill_limits_future_preposition_irregular_past_and_third_person():
    from app.services.number_grading import grade_answer
    qs={q['id']:q for q in read_batch(TENSE_PATH)['questions']}
    assert qs['P2-336']['word_bank']==['in','ago','at']
    assert all(word in qs['P2-336']['text'] for word in qs['P2-336']['word_bank'])
    wrong={'P2-336':['ago','at','on'], 'P2-360':['wear','worn','weared'], 'P2-388':['carry','carrys','carried']}
    for key,answers in wrong.items():
        q=qs[key];expected={'correct':q['answer']}
        assert grade_answer('fill_blank',q,expected,q['answer'].lower()).is_correct
        for value in answers:assert not grade_answer('fill_blank',q,expected,value).is_correct


FINAL_PATH = BATCH_PATH.with_name('2026-10-25-p2-final.md')


@pytest.fixture
def final_bank(bank):
    sources=json.loads(FINAL_PATH.with_name('p2-final-source-snapshot-2026-10-25.json').read_text())
    with sqlite3.connect(bank) as db:
        db.execute('ALTER TABLE grammar_topics ADD COLUMN sections TEXT')
        for code,sections in sources.items():
            db.execute('DELETE FROM grammar_topics WHERE code=?',(code,))
            db.execute('INSERT INTO grammar_topics VALUES (?,3,1,?)',(code,json.dumps(sections)))
    return bank


def test_p2_final_completes_all_topic_type_and_task_budgets(final_bank):
    from collections import Counter
    batch=read_batch(FINAL_PATH);qs=batch['questions']
    plan=json.loads(FINAL_PATH.with_name('expansion-plan-2026-10-24.json').read_text())
    paths=(P2_PATH,POS_PATH,WORDS_PATH,SENTENCE_PATH,COMPLEX_PATH,TENSE_PATH,FINAL_PATH)
    all_qs=[q for path in paths for q in read_batch(path)['questions']]
    counts=Counter(q['primary_grammar_topic_code'] for q in all_qs)
    assert len(all_qs)==469
    assert all(counts[t['code']]==t['fill_to_ten'] for t in plan['topics'])
    assert Counter(q['question_type'] for q in all_qs)==dict(choice=375,judgment=71,fill_blank=23)
    assert Counter(q['task_type'] for q in all_qs)==dict(recognition=127,context_application=191,error_correction=101,transformation=50)
    assert {q['id'] for q in qs}=={f'P2-{n:03}' for n in range(391,470)}
    assert Counter(q['question_type'] for q in qs)==dict(choice=63,judgment=11,fill_blank=5)
    assert Counter(q['answer'] for q in qs if q['question_type']=='judgment')=={'正确':6,'错误':5}
    assert len(batch['micro_batches'])==10 and [len(b['items']) for b in batch['micro_batches']]==[8]*9+[7]
    assert run(FINAL_PATH,final_bank)['new']==79
    assert run(FINAL_PATH,final_bank,True,compressed_backup=True)['applied']==79
    with sqlite3.connect(final_bank) as db:
        assert db.execute("SELECT count(*) FROM questions WHERE status='pending'").fetchone()[0]==79
        content=[json.loads(raw) for raw, in db.execute('SELECT content FROM questions')]
        assert all('quality_review' not in raw for raw in content)
        assert any(raw.get('word_bank')==['for','since'] for raw in content)
    assert run(FINAL_PATH,final_bank,True)['applied']==0


def test_final_fill_constraints_match_participles_auxiliary_and_time_start():
    from app.services.number_grading import grade_answer
    qs={q['id']:q for q in read_batch(FINAL_PATH)['questions']}
    assert qs['P2-428']['word_bank']==['for','since']
    assert all(word in qs['P2-428']['text'] for word in qs['P2-428']['word_bank'])
    wrong={'P2-400':['write','wrote','writed'],'P2-418':['have','does','is'],'P2-428':['for','ago','at'],'P2-451':['do','did','done'],'P2-469':['take','took','taked']}
    for key,answers in wrong.items():
        q=qs[key];expected={'correct':q['answer']}
        assert grade_answer('fill_blank',q,expected,q['answer'].lower()).is_correct
        for value in answers:assert not grade_answer('fill_blank',q,expected,value).is_correct
