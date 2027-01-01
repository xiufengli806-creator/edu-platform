import copy
import json
import sqlite3
from types import SimpleNamespace

import pytest

from app.services.question_authoring import review_fingerprint
from scripts.audit_legacy_grammar import METHOD, run


@pytest.fixture
def legacy(tmp_path):
    db=tmp_path/'legacy.db';plan=tmp_path/'plan.json';manifest=tmp_path/'review.json'
    q=dict(id='old',subject='EN',grade=5,question_type='choice',difficulty=1,
           content=dict(text='Choose the ordinary past form: Yesterday she ___ home.',options={'A':'went','B':'goed','C':'go','D':'going'},answer='A',explanation='go的普通过去式为went，不能按普通规则写成goed。',grammar_topic_codes=['past_simple_04']),
           answer={'correct':'A','explanation':'go的普通过去式为went，不能按普通规则写成goed。'},analysis=None,source='sample_v2',status='active',disabled_reason=None,updated_at=None)
    fingerprint=review_fingerprint(SimpleNamespace(**q))
    with sqlite3.connect(db) as conn:
        conn.executescript('CREATE TABLE grammar_topics(code TEXT,level INTEGER,enabled INTEGER); INSERT INTO grammar_topics VALUES (\'past_simple_04\',3,1); CREATE TABLE questions(id TEXT PRIMARY KEY,subject TEXT,grade INTEGER,question_type TEXT,difficulty INTEGER,content TEXT,answer TEXT,analysis TEXT,source TEXT,status TEXT,disabled_reason TEXT,updated_at TEXT);')
        conn.execute('INSERT INTO questions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',tuple(json.dumps(v,ensure_ascii=False) if k in ('content','answer') else v for k,v in q.items()))
    plan.write_text(json.dumps(dict(plan_id='test-plan',topics=[dict(baseline_question_ids=['old'])])))
    payload=dict(plan_id='test-plan',authorization='用户授权助手复核历史题，保留原ID与版本。',method=METHOD,reviewer_kind='assistant',blind_attempt=False,same_author_and_reviewer=None,original_author_relationship='legacy_author_not_verified',items=[dict(id='old',fingerprint=fingerprint,checked_answer='A',reason='已逐项核对：went为过去式；goed错误，go为原形，going为分词，均不合普通事件过去要求。',option_reviews={k:'went为过去式，goed错误；原形go与分词going不合本题普通过去要求。' for k in 'ABCD'},checks=dict(context_sufficient=True,unique_answer=True,explanation_consistent=True,answer_supported=True))])
    manifest.write_text(json.dumps(payload));return db,plan,manifest,payload,q


def test_legacy_review_preserves_identity_and_reapplication_is_noop(legacy):
    db,plan,path,payload,q=legacy
    assert run(path,db,plan)['pending']==1
    assert run(path,db,plan,apply=True)['applied']==1
    assert run(path,db,plan,apply=True)['applied']==0
    with sqlite3.connect(db) as conn:
        row=conn.execute('SELECT id,source,status,content,answer,analysis FROM questions').fetchone()
    assert row[:3]==('old','sample_v2','active') and json.loads(row[4])==q['answer'] and row[5] is None
    content=json.loads(row[3]);review=content.pop('quality_review');assert content==q['content']
    assert review['reviewer_kind']=='assistant' and review['blind_attempt'] is False and review['same_author_and_reviewer'] is None


@pytest.mark.parametrize('invalid',['outside_scope','version','answer','missing_check','missing_option','fake_teacher'])
def test_legacy_review_rejects_invalid_evidence_without_writing(legacy,invalid):
    db,plan,path,payload,q=legacy
    if invalid=='outside_scope':plan.write_text(json.dumps(dict(plan_id='test-plan',topics=[])))
    elif invalid=='version':payload['items'][0]['fingerprint']='stale'
    elif invalid=='answer':payload['items'][0]['checked_answer']='B'
    elif invalid=='missing_check':payload['items'][0]['checks']['unique_answer']=False
    elif invalid=='missing_option':del payload['items'][0]['option_reviews']['D']
    else:payload['reviewer_kind']='teacher'
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError):run(path,db,plan,apply=True)
    with sqlite3.connect(db) as conn:assert 'quality_review' not in json.loads(conn.execute('SELECT content FROM questions').fetchone()[0])


def test_legacy_revision_archives_and_demands_fresh_review(legacy):
    db,plan,path,payload,q=legacy
    run(path,db,plan,apply=True)
    after=copy.deepcopy(q);after['content']['text']='Use the ordinary past form: Last night she ___ home.'
    after['analysis']=q['answer']['explanation']
    post=review_fingerprint(SimpleNamespace(**after))
    revision=dict(plan_id='test-plan',authorization=payload['authorization'],items=[dict(id='old',expected_fingerprint=payload['items'][0]['fingerprint'],post_fingerprint=post,patch={'text':after['content']['text']},reason='修订题干，明确要求普通事件的过去形式，避免时间词的误用。')])
    patch=path.with_name('patch.json');patch.write_text(json.dumps(revision))
    assert run(patch,db,plan,mode='revise',apply=True)['applied']==1
    assert run(patch,db,plan,mode='revise',apply=True)['applied']==0
    with sqlite3.connect(db) as conn:
        status,content=conn.execute('SELECT status,content FROM questions').fetchone()
        old=json.loads(conn.execute('SELECT previous_row_json FROM grammar_question_revisions').fetchone()[0])
    assert status=='pending' and 'quality_review' not in json.loads(content)
    assert json.loads(old['content'])['quality_review']['method']==METHOD
    with pytest.raises(ValueError,match='版本变化'):run(path,db,plan,apply=True)
    payload['items'][0]['fingerprint']=post;path.write_text(json.dumps(payload))
    assert run(path,db,plan,apply=True)['applied']==1


def test_legacy_revision_cannot_change_anchor(legacy):
    db,plan,path,payload,q=legacy
    payload=dict(plan_id='test-plan',authorization=payload['authorization'],items=[dict(id='old',expected_fingerprint=payload['items'][0]['fingerprint'],post_fingerprint='anything',patch={'grammar_topic_codes':['another']},reason='这份修订试图改动主考点，应拒绝而非改变历史归属。')])
    path.write_text(json.dumps(payload))
    with pytest.raises(ValueError):run(path,db,plan,mode='revise',apply=True)


def test_explanation_only_repair_allows_preexisting_shared_instruction_with_other_options(legacy):
    db,plan,path,payload,q=legacy
    with sqlite3.connect(db) as conn:
        row=list(conn.execute('SELECT * FROM questions').fetchone());row[0]='other'
        content=json.loads(row[5]);content['options']={'A':'ate','B':'eated','C':'eat','D':'eating'};row[5]=json.dumps(content)
        conn.execute('INSERT INTO questions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',row)
    after=copy.deepcopy(q);explanation='普通事件回顾用went，另外三个选项不满足指定的过去有限动词形式。'
    after['content']['explanation']=explanation;after['answer']['explanation']=explanation;after['analysis']=explanation
    revision=dict(plan_id='test-plan',authorization=payload['authorization'],items=[dict(id='old',expected_fingerprint=payload['items'][0]['fingerprint'],post_fingerprint=review_fingerprint(SimpleNamespace(**after)),patch={'explanation':explanation},reason='更新解析，原来共享通用指令但选项不同，不应阻止说明修复。')])
    path.write_text(json.dumps(revision))
    assert run(path,db,plan,mode='revise',apply=True)['applied']==1


def test_revision_cannot_introduce_new_duplicate_stem(legacy):
    db,plan,path,payload,q=legacy
    with sqlite3.connect(db) as conn:
        row=list(conn.execute('SELECT * FROM questions').fetchone());row[0]='other'
        content=json.loads(row[5]);content['text']='Existing target question';row[5]=json.dumps(content)
        conn.execute('INSERT INTO questions VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',row)
    after=copy.deepcopy(q);after['content']['text']='Existing target question';after['analysis']=q['answer']['explanation']
    revision=dict(plan_id='test-plan',authorization=payload['authorization'],items=[dict(id='old',expected_fingerprint=payload['items'][0]['fingerprint'],post_fingerprint=review_fingerprint(SimpleNamespace(**after)),patch={'text':after['content']['text']},reason='本测试刻意引入与另一题相同的新题干，应拒绝而不覆盖。')])
    path.write_text(json.dumps(revision))
    with pytest.raises(ValueError,match='重复'):run(path,db,plan,mode='revise',apply=True)
