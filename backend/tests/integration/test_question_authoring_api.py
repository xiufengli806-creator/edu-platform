import copy
import uuid
import pytest
from httpx import ASGITransport,AsyncClient
from sqlalchemy import select
from app.main import app
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.knowledge_point import KnowledgePoint
from app.models.grammar import GrammarTopic
from app.models.question import Question,QuestionKnowledgePoint
from app.api.routers import question_generate as generation
from app.api.routers.grammar import _find_questions_for_topic
from app.api.routers.practice import _pick_bank_questions
from app.api.routers.explanations import _practice_questions
from app.services.question_authoring import make_blueprint
pytestmark=pytest.mark.anyio
BASE='/api/v1/question-generate'

@pytest.fixture
async def authoring(sess):
    teacher=User(id=str(uuid.uuid4()),username='authoring-teacher',hashed_password='x',role='teacher',is_active=True)
    points=[KnowledgePoint(id=f'kp-{i}',name=f'be动词规则{i}',code=f'EN-BE-{i}',subject='EN',description='单数主语与be动词保持一致',content_items=[{'rule':'第三人称单数使用is'}]) for i in (1,2)]
    async with sess() as db:
        db.add(teacher);db.add_all(points)
        db.add(GrammarTopic(code='be-test',name='be动词',board='part_of_speech',level=3,enabled=True));await db.commit()
    async def override_db():
        async with sess() as db:yield db
    app.dependency_overrides[get_db]=override_db
    app.dependency_overrides[get_current_user]=lambda:teacher
    async with AsyncClient(transport=ASGITransport(app=app),base_url='http://test') as client:yield client,teacher,points
    app.dependency_overrides.clear()

def candidate(slot):
    return dict(blueprint_id=slot['blueprint_id'],knowledge_point_id=slot['knowledge_point_id'],question_type='choice',question_text=f"{slot['blueprint_id']}: He ____ happy.",options=['A. is','B. are','C. am','D. be'],correct_answer='A',explanation='He 是第三人称单数，be 动词用 is；are、am 和原形 be 均不适用。',micro_skill='be-third-person-singular',tested_rule='第三人称单数的肯定句中be动词用is',family_id=slot['family_id'],task_type=slot['task_type'],difficulty=2,grammar_topic_codes=['be-test'],distractor_diagnostics={k:{'misconception_code':f'be-form-{k}','explanation':'此动词形式与第三人称单数主语不一致。'} for k in 'BCD'})

async def generate(authoring,monkeypatch,count=2,mutate=None):
    client,teacher,points=authoring
    slots=make_blueprint(points,[generation.QuestionTypeConfig(type='choice',count=count,difficulty=2)])
    candidates=[candidate(s) for s in slots]
    if mutate:mutate(candidates)
    calls=[]
    async def fake(prompt,total_count):
        start=sum(n for _,n in calls);calls.append((prompt,total_count));return copy.deepcopy(candidates[start:start+total_count])
    monkeypatch.setattr(generation,'_call_ai_for_questions',fake)
    response=await client.post(BASE+'/auto',json=dict(knowledge_point_ids=[p.id for p in points],subject='EN',grade=3,question_types=[dict(type='choice',count=count,difficulty=2)]))
    assert response.status_code==200,response.text
    return response.json(),calls

def decision(fingerprint):
    return dict(decision='approve',fingerprint=fingerprint,context_sufficient=True,unique_answer=True,explanation_consistent=True,answer_supported=True,option_reviews={k:'核对语境与主语，本选项的动词形式已逐项检查。' for k in 'ABCD'})

async def test_only_valid_pending_drafts_and_precise_single_point_links(authoring,monkeypatch,sess):
    result,_=await generate(authoring,monkeypatch)
    assert result['created_count']==2
    assert all(q['status']=='pending' and q['answer']=={} and q['analysis'] is None for q in result['questions'])
    async with sess() as db:
        rows=(await db.execute(select(Question))).scalars().all();assert all(q.status=='pending' for q in rows)
        links=(await db.execute(select(QuestionKnowledgePoint))).scalars().all()
        assert len(links)==2 and {l.knowledge_point_id for l in links}=={'kp-1','kp-2'}
        assert await _find_questions_for_topic(db,'be-test',10)==[]
        assert await _pick_bank_questions(db,['kp-1','kp-2'],set(),10)==[]
        assert await _practice_questions(db,'kp-1')==[]

async def test_blind_review_controls_release_and_preserves_evidence(authoring,monkeypatch,sess):
    result,_=await generate(authoring,monkeypatch);client,teacher,_=authoring;qid=result['questions'][0]['id']
    pending=(await client.get(BASE+'/review/pending')).json();assert pending['total']==2
    assert 'answer' not in pending['items'][0] and 'explanation' not in pending['items'][0]['content']
    assert (await client.post(f'{BASE}/review/{qid}/decision',json=decision('fake'))).status_code==409
    solved=await client.post(f'{BASE}/review/{qid}/attempt',json={'answer':'A'});assert solved.status_code==200,solved.text
    assert solved.json()['agrees'] is True
    body=decision(solved.json()['fingerprint'])
    assert (await client.post(f'{BASE}/review/{qid}/decision',json={**body,'option_reviews':{'A':'遗漏其他选项'}})).status_code==400
    approved=await client.post(f'{BASE}/review/{qid}/decision',json=body);assert approved.status_code==200,approved.text
    async with sess() as db:
        assert [q.id for q in await _find_questions_for_topic(db,'be-test',10)]==[qid]
        q=await db.get(Question,qid);assert q.content['quality_review']['reviewer_id']==teacher.id
    assert (await client.post(f'{BASE}/review/{qid}/decision',json=body)).status_code==409

async def test_first_blind_answer_cannot_be_changed_after_reveal(authoring,monkeypatch):
    result,_=await generate(authoring,monkeypatch);client,_,_=authoring;qid=result['questions'][0]['id']
    first=(await client.post(f'{BASE}/review/{qid}/attempt',json={'answer':'B'})).json()
    again=(await client.post(f'{BASE}/review/{qid}/attempt',json={'answer':'A'})).json()
    assert first['agrees'] is False and again['independent_answer']=='B'
    assert (await client.post(f'{BASE}/review/{qid}/decision',json=decision(first['fingerprint']))).status_code==400
    rejected=await client.post(f'{BASE}/review/{qid}/decision',json={'decision':'reject','note':'独立作答不一致，需要核实题干与答案。'})
    assert rejected.status_code==200 and rejected.json()['status']=='disabled'

async def test_edit_invalidates_attempt_and_active_question_returns_to_pending(authoring,monkeypatch,sess):
    result,_=await generate(authoring,monkeypatch);client,_,_=authoring;qid=result['questions'][0]['id']
    attempt=(await client.post(f'{BASE}/review/{qid}/attempt',json={'answer':'A'})).json()
    async with sess() as db:
        q=await db.get(Question,qid);q.analysis+=' 新增解释。';await db.commit()
    assert (await client.post(f'{BASE}/review/{qid}/decision',json=decision(attempt['fingerprint']))).status_code==409
    fresh=(await client.post(f'{BASE}/review/{qid}/attempt',json={'answer':'A'})).json()
    assert (await client.post(f'{BASE}/review/{qid}/decision',json=decision(fresh['fingerprint']))).status_code==200
    edited=await client.patch('/api/v1/questions/'+qid,json={'analysis':'第三人称单数使用 is，其余 be 动词形式在这里不正确。'})
    assert edited.status_code==200,edited.text
    async with sess() as db:
        q=await db.get(Question,qid);assert q.status=='pending' and 'quality_review' not in q.content
        assert q.answer['explanation']==q.analysis

async def test_invalid_drafts_not_counted_or_previewed(authoring,monkeypatch):
    result,_=await generate(authoring,monkeypatch,mutate=lambda qs:qs[0].update(knowledge_point_id='other-subject'))
    assert result['created_count']==1 and len(result['questions'])==1 and len(result['errors'])==1
    assert result['questions'][0]['knowledge_point_ids']==['kp-2']

async def test_generation_chunking_and_mandatory_contract(authoring,monkeypatch):
    result,calls=await generate(authoring,monkeypatch,count=10)
    assert [n for _,n in calls]==[8,2] and result['created_count']==10
    assert all('distractor_diagnostics' in prompt for prompt,_ in calls)

async def test_family_diagnoses_and_duplicate_validation(authoring,monkeypatch):
    def mutate(qs):qs[0]['family_id']='invented';qs[1]['distractor_diagnostics']={}
    result,_=await generate(authoring,monkeypatch,mutate=mutate)
    assert result['created_count']==0 and not result['questions'] and len(result['errors'])==2
    assert (await generate(authoring,monkeypatch))[0]['created_count']==2
    duplicate,_=await generate(authoring,monkeypatch);assert duplicate['created_count']==0 and not duplicate['questions']

async def test_student_cannot_review_or_access_pending(authoring,monkeypatch):
    result,_=await generate(authoring,monkeypatch);client,teacher,_=authoring;qid=result['questions'][0]['id'];teacher.role='student'
    assert (await client.get(BASE+'/review/pending')).status_code==403
    assert (await client.get('/api/v1/questions/'+qid)).status_code==404
    response=await client.get('/api/v1/questions');assert response.status_code==200 and response.json()['total']==0

async def test_external_json_uses_same_gate_and_pending_status(authoring,sess):
    client,_,points=authoring
    slots=make_blueprint(points,[generation.QuestionTypeConfig(type='choice',count=2,difficulty=2)]);qs=[candidate(s) for s in slots]
    response=await client.post('/api/v1/questions/import-json',json=dict(subject='EN',grade=3,questions=qs));assert response.status_code==200,response.text
    body=response.json();assert body['success']==2 and all(q['status']=='pending' for q in body['questions'])
    qs[0]['distractor_diagnostics']={}
    checked=await client.post('/api/v1/questions/import-json/validate',json=dict(subject='EN',questions=qs))
    assert checked.status_code==200 and checked.json()['valid_count']==1

async def test_custom_template_cannot_remove_authoring_contract(authoring,monkeypatch,sess):
    from app.models.textbook import PromptTemplate
    client,teacher,points=authoring
    async with sess() as db:
        db.add(PromptTemplate(id='custom-contract',name='旧自定义模板',category='question_generate',status='active',prompt_content='只按我的旧格式出题。'))
        await db.commit()
    slots=make_blueprint(points,[generation.QuestionTypeConfig(type='choice',count=2,difficulty=2)])
    prompts=[]
    async def fake(prompt,total):prompts.append(prompt);return [candidate(s) for s in slots]
    monkeypatch.setattr(generation,'_call_ai_for_questions',fake)
    response=await client.post(BASE+'/auto',json=dict(knowledge_point_ids=[p.id for p in points],subject='EN',template_id='custom-contract',question_types=[dict(type='choice',count=2,difficulty=2)]))
    assert response.status_code==200 and response.json()['created_count']==2,response.text
    assert '只按我的旧格式出题' in prompts[0] and '必须执行的命题与审核契约' in prompts[0]
    assert 'distractor_diagnostics' in prompts[0]


async def test_stale_reviewer_cannot_overwrite_newer_version(authoring,monkeypatch,sess):
    from fastapi import HTTPException
    result,_=await generate(authoring,monkeypatch);qid=result['questions'][0]['id']
    async with sess() as old_db:
        stale=await old_db.get(Question,qid)
        async with sess() as new_db:
            current=await new_db.get(Question,qid)
            current.analysis+=' 新版解析。';await new_db.commit()
        with pytest.raises(HTTPException) as error:
            await generation._persist_review(old_db,stale,dict(stale.content),'active')
        assert error.value.status_code==409
    async with sess() as db:
        assert (await db.get(Question,qid)).status=='pending'


async def test_cross_subject_and_invalid_ids_fail_before_model_call(authoring,monkeypatch):
    client,_,points=authoring
    async def forbidden(*args):raise AssertionError('不应调用模型')
    monkeypatch.setattr(generation,'_call_ai_for_questions',forbidden)
    for ids,subject in (([points[0].id],'MA'),([points[0].id,'unknown'],'EN')):
        result=await client.post(BASE+'/auto',json={'knowledge_point_ids':ids,'subject':subject})
        assert result.status_code==200 and result.json()['success'] is False

async def test_manual_create_also_requires_review_before_student_use(authoring,sess):
    client,_,_=authoring
    result=await client.post('/api/v1/questions',json=dict(subject='EN',question_type='choice',
        content={'text':'City 的复数形式是？','options':['citys','cities']},answer={'correct':'B'},analysis='辅音字母加y结尾的可数名词，变y为i再加es。'))
    assert result.status_code==201 and result.json()['status']=='pending',result.text
    pending=(await client.get(BASE+'/review/pending')).json()
    assert pending['total']==1

async def test_database_failure_rolls_back_all_prepared_candidates(authoring,monkeypatch,sess):
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy import func
    _,teacher,points=authoring
    slots=make_blueprint(points,[generation.QuestionTypeConfig(type='choice',count=2,difficulty=2)])
    async with sess() as db:
        original=db.flush;calls=0
        async def fail_later(*args,**kwargs):
            nonlocal calls
            calls+=1
            if calls==3:raise IntegrityError('simulated','',Exception('constraint'))
            return await original(*args,**kwargs)
        monkeypatch.setattr(db,'flush',fail_later)
        with pytest.raises(IntegrityError):
            await generation._save_questions_to_db(db,[candidate(s) for s in slots],'EN',3,[p.id for p in points],teacher.id,blueprint=slots)
        await db.rollback()
    async with sess() as db:
        assert await db.scalar(select(func.count(Question.id)))==0
        assert await db.scalar(select(func.count(QuestionKnowledgePoint.id)))==0

async def test_file_import_saves_valid_pending_and_rejects_missing_answer(authoring,monkeypatch,sess):
    from app.services.question_import_service import QuestionImportService
    client,_,_=authoring
    good=dict(question_type='choice',content={'text':'Choose the plural of city.','options':['citys','cities']},answer={'correct':'B'},analysis='辅音字母加y结尾的可数名词，变y为i再加es。')
    bad=copy.deepcopy(good);bad['answer']={'correct':''}
    monkeypatch.setattr(QuestionImportService,'extract_text_from_pdf',staticmethod(lambda raw:'mock parsed text'))
    monkeypatch.setattr(QuestionImportService,'parse_questions_from_text',staticmethod(lambda *args:[good,bad]))
    response=await client.post('/api/v1/questions/import',data={'subject':'英语'},files={'file':('mock.pdf',b'mock','application/pdf')})
    assert response.status_code==200,response.text
    body=response.json();assert body['success']==1 and body['failed']==1 and body['questions'][0]['status']=='pending'
    async with sess() as db:
        rows=(await db.execute(select(Question))).scalars().all()
        assert len(rows)==1 and rows[0].status=='pending' and rows[0].subject=='EN'


@pytest.mark.parametrize('batch_file,snapshot_file', [
    ('2026-10-24-p1-pilot.md', 'p1-source-snapshot-2026-10-24.json'),
    ('2026-10-25-p2-start.md', 'p2-start-source-snapshot-2026-10-25.json'),
    ('2026-10-25-p2-pos.md', 'p2-pos-source-snapshot-2026-10-25.json'),
    ('2026-10-25-p2-words.md', 'p2-words-source-snapshot-2026-10-25.json'),
    ('2026-10-25-p2-sentence.md', 'p2-sentence-source-snapshot-2026-10-25.json'),
    ('2026-10-25-p2-complex.md', 'p2-complex-source-snapshot-2026-10-25.json'),
    ('2026-10-25-p2-tense.md', 'p2-tense-source-snapshot-2026-10-25.json'),
    ('2026-10-25-p2-final.md', 'p2-final-source-snapshot-2026-10-25.json'),
])
async def test_grammar_batches_blind_review_and_grading(authoring,sess,batch_file,snapshot_file):
    """隔离测试库逐题验证 P1/P2：审前不可抽、独立作答、审核及三题型判分。"""
    import json
    from pathlib import Path
    from scripts.import_grammar_bank import read_batch,V2_FIELDS
    from app.services.number_grading import grade_answer
    root=Path(__file__).resolve().parents[2]/'data/grammar'
    batch=read_batch(root/batch_file)
    sources=json.loads((root/snapshot_file).read_text())
    from collections import Counter
    counts=Counter(item['primary_grammar_topic_code'] for item in batch['questions'])
    client,teacher,_=authoring
    async with sess() as db:
        for code,sections in sources.items():
            db.add(GrammarTopic(code=code,name=code,board='tense',level=3,enabled=True,sections=sections))
        for item in batch['questions']:
            content={k:item[k] for k in ('text','answer','explanation','tested_rule','grammar_topic_codes','options',*V2_FIELDS) if k in item}
            answer={'correct':item['answer'],'explanation':item['explanation']}
            db.add(Question(id=item['id'],subject='EN',grade=item['grade'],question_type=item['question_type'],difficulty=item['difficulty'],content=content,answer=answer,analysis=item['explanation'],source='grammar_curated',status='pending',created_by=teacher.id))
            assert grade_answer(item['question_type'],content,answer,item['answer']).is_correct
            if item['question_type']=='choice':
                for option in 'ABCD':assert grade_answer('choice',content,answer,option).is_correct==(option==item['answer'])
        await db.commit()
        for code in sources:assert await _find_questions_for_topic(db,code,20)==[]
    queue=(await client.get(BASE+'/review/pending')).json()
    assert queue['total']==len(batch['questions'])
    assert all('answer' not in item['content'] and 'source_rule' not in item['content'] for item in queue['items'])
    for item in batch['questions']:
        qid=item['id']
        result=await client.post(f'{BASE}/review/{qid}/attempt',json={'answer':item['answer']})
        assert result.status_code==200,result.text
        solved=result.json();assert solved['agrees'] is True
        assert solved['grammar_topics'][0]['code']==item['primary_grammar_topic_code']
        assert solved['source_rule']==item['source_rule'] and solved['knowledge_points']==[]
        body=decision(solved['fingerprint'])
        if item['question_type']!='choice':body['option_reviews']={}
        response=await client.post(f'{BASE}/review/{qid}/decision',json=body)
        assert response.status_code==200,response.text
    async with sess() as db:
        for code in sources:assert len(await _find_questions_for_topic(db,code,20))==counts[code]
        for item in batch['questions']:
            q=await db.get(Question,item['id']);assert q.content['authoring_version']==2
            assert q.content['quality_review']['reviewer_id']==teacher.id
    # 修改已审题会撤销审核，再次从学生抽题中移除。
    first=batch['questions'][0]
    edited=await client.patch('/api/v1/questions/'+first['id'],json={'analysis':first['explanation']+' 本次补充修订，须重新独立审核。'})
    assert edited.status_code==200,edited.text
    async with sess() as db:
        q=await db.get(Question,first['id']);assert q.status=='pending' and 'quality_review' not in q.content
        code=first['primary_grammar_topic_code']
        assert len(await _find_questions_for_topic(db,code,20))==counts[code]-1


async def test_grammar_curated_v2_cannot_skip_strict_review(authoring,sess):
    client,teacher,_=authoring
    content={'text':'Choose: He ___ happy.','options':dict(A='is',B='are',C='am',D='be'),'authoring_version':2,
             'grammar_topic_codes':['be-test'],'primary_grammar_topic_code':'be-test','anchor_scope':'grammar_only'}
    async with sess() as db:
        db.add(Question(id='bad-grammar-v2',subject='EN',grade=3,question_type='choice',difficulty=1,source='grammar_curated',status='pending',content=content,answer={'correct':'A'},analysis='He 是第三人称单数，这个句子中的 be 动词必须用 is。',created_by=teacher.id));await db.commit()
    solved=(await client.post(BASE+'/review/bad-grammar-v2/attempt',json={'answer':'A'})).json()
    response=await client.post(BASE+'/review/bad-grammar-v2/decision',json=decision(solved['fingerprint']))
    assert response.status_code==400 and 'micro_skill' in response.text
