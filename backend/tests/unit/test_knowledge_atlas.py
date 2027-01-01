"""Atlas tests use an isolated database; no real users or learning records."""
import asyncio
import hashlib
from unittest.mock import patch

import httpx
from fastapi import FastAPI
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from app.models import Base, KnowledgePoint, KnowledgeExplanation, Question, QuestionKnowledgePoint, Student, KnowledgePointMastery
from app.services.knowledge_atlas_service import get_atlas
from app.api.routers.knowledge_graph import router
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User


def test_live_catalog_and_own_mastery_and_practice():
    async def run():
        engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(engine, expire_on_commit=False)() as db:
            db.add_all([
                KnowledgePoint(id='live-a',code='CODE-A',name='加法',subject='MA',level='一年上',unit='U01'),
                KnowledgePoint(id='live-b',code='CODE-B',name='加法的后续',subject='MA',level='二年上',unit='U02'),
                KnowledgePoint(id='other-subject',name='识字',subject='ZH',level='一年上',unit='U01'),
                KnowledgeExplanation(id='exp-a',knowledge_point_id='live-a',content='讲解正文'),
                KnowledgeExplanation(id='exp-b',knowledge_point_id='live-b',content='  '),
                Student(id='student-own',user_id='user-own'), Student(id='student-other',user_id='user-other'),
                KnowledgePointMastery(student_id='student-own',knowledge_point_id='live-a',status='mastered',total_count=2),
                KnowledgePointMastery(student_id='student-other',knowledge_point_id='live-b',status='false_mastery',total_count=3),
            ])
            for i,(status,kind) in enumerate([('active','choice'),('disabled','choice'),('active','essay'),(None,'judgment')]):
                db.add(Question(id=f'q{i}',subject='MA',question_type=kind,status=status,content={'text':'题'},answer={'correct':'A'},created_by='author'))
                db.add(QuestionKnowledgePoint(question_id=f'q{i}',knowledge_point_id='live-a'))
            await db.flush()
            meta={'entries':[
                dict(subject='MA',code='CODE-A',id='snapshot-a',name='加法',level='一年上',unit='U01',grade=1,term='上',strand='number'),
                dict(subject='MA',code='CODE-B',id='snapshot-b',name='OLD TITLE',level='二年上',unit='U02',grade=2,term='上',strand='number'),
            ],'node_reviews': {
                'CODE-A': {'fingerprint': {'name': '加法', 'level': '一年上', 'unit': 'U01'}, 'curriculum_review': 'conflict', 'reason': '来源年级待核对', 'content_review': 'partial_verified', 'content_sha256': hashlib.sha256('讲解正文'.encode()).hexdigest(), 'content_warning': '只覆盖核对过的板块', 'content_source': {'url': 'https://example.org/source.pdf', 'pages':'1'}},
                'CODE-B': {'fingerprint': {'name': 'OLD TITLE', 'level': '二年上', 'unit': 'U02'}, 'curriculum_review': 'conflict', 'reason': '过期结论'},
            },'reviewed_relations':[
                dict(source_code='CODE-A',target_code='CODE-B',type='prerequisite',review_status='approved',evidence='source'),
                dict(source_code='CODE-A',target_code='CODE-A',type='prerequisite',review_status='pending',evidence='source'),
            ]}
            meta['editions'] = [{
                'id': 'test-edition', 'subject': 'MA', 'grade': 1,
                'entries': [
                    {'id': 'bound-entry', 'title': '加法', 'binding': {'code': 'CODE-A', 'name': '加法', 'level': '一年上', 'unit': 'U01'}},
                    {'id': 'stale-entry', 'title': '旧标题', 'binding': {'code': 'CODE-B', 'name': 'OLD TITLE', 'level': '二年上', 'unit': 'U02'}},
                    {'id': 'missing-entry', 'title': '待补条目', 'binding': None, 'resource_candidates': [
                        {'binding': {'code': 'CODE-A', 'name': '加法', 'level': '一年上', 'unit': 'U01'},
                         'review_status': 'candidate_pending_body_review', 'scope_note': '只覆盖部分概念'},
                        {'binding': {'code': 'CODE-B', 'name': 'OLD TITLE', 'level': '二年上', 'unit': 'U02'},
                         'review_status': 'candidate_pending_body_review', 'scope_note': 'stale'},
                        {'binding': {'code': 'MISSING', 'name': 'missing', 'level': '一年上', 'unit': 'U01'},
                         'review_status': 'candidate_pending_body_review', 'scope_note': 'missing'},
                    ]},
                ],
            }]
            meta['standard_bridges'] = {'MA': {'id': 'ma-stage', 'grade_range': [7, 9], 'topics': [{'id': 'stage-topic'}]}}
            tax={'subjects':{'MA':{'name':'数学','strands':[]}}}
            with patch('app.services.knowledge_atlas_service.load_metadata',return_value=(tax,meta)):
                public=await get_atlas(db,'MA','user-own')
                assert len(public['nodes'])==2
                assert public['standard_bridge']['id'] == 'ma-stage'
                assert public['standard_bridge']['grade_range'] == [7, 9]
                assert all('mastery_status' not in n for n in public['nodes'])
                assert public['nodes'][0]['id']=='live-a'  # Never snapshot UUID
                assert public['nodes'][0]['practice_count']==2
                assert public['nodes'][1]['strand']=='unclassified'  # changed metadata rejected
                assert public['nodes'][1]['explanation_id'] is None
                assert public['nodes'][0]['curriculum_warning'] == '来源年级待核对'
                assert public['nodes'][0]['content_review'] == 'partial_verified'
                assert public['nodes'][0]['content_warning'] == '只覆盖核对过的板块'
                assert public['nodes'][0]['content_source']['pages']=='1'
                assert public['nodes'][1]['curriculum_warning'] is None
                assert public['edges']==[]  # stale target and pending candidate rejected
                edition_entries = public['editions'][0]['entries']
                assert edition_entries[0]['knowledge_point_id'] == 'live-a'
                assert edition_entries[1]['knowledge_point_id'] is None
                assert edition_entries[2]['knowledge_point_id'] is None
                assert all('binding' not in entry for entry in edition_entries)
                assert edition_entries[2]['binding_status'] == 'unbound'
                assert edition_entries[2]['resource_candidates'] == [{
                    'knowledge_point_id': 'live-a', 'review_status': 'candidate_pending_body_review',
                    'scope_note': '只覆盖部分概念'}]  # current ID; stale and missing candidates excluded
                assert all('mastery_status' not in entry for entry in edition_entries)
                own=await get_atlas(db,'MA','user-own',include_mastery=True)
                assert own['mastery_available']
                assert [n['mastery_status'] for n in own['nodes']]==['mastered','untested']
                filtered=await get_atlas(db,'MA','user-own',grade=1)
                assert len(filtered['nodes'])==1
                assert (await get_atlas(db,'MA','user-own',grade=2))['editions'] == []
                no_student=await get_atlas(db,'MA','teacher',include_mastery=True)
                assert not no_student['mastery_available']
                assert all('mastery_status' not in n for n in no_student['nodes'])
                explanation=(await db.execute(select(KnowledgeExplanation).where(KnowledgeExplanation.id=='exp-a'))).scalar_one()
                explanation.content='changed after review'
                await db.flush()
                stale_review=await get_atlas(db,'MA','user-own')
                assert stale_review['nodes'][0]['content_review']=='pending'
                assert stale_review['nodes'][0]['content_warning'] is None
                assert stale_review['nodes'][0]['content_source'] is None
        await engine.dispose()
    asyncio.run(run())


def test_atlas_http_auth_and_parameter_validation():
    async def run():
        app=FastAPI()
        app.include_router(router)
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
            denied=await client.get('/knowledge-graph/atlas',params={'subject':'MA'})
            assert denied.status_code in (401,403)
            async def user(): return User(id='test',username='test',hashed_password='x')
            async def db(): yield None
            app.dependency_overrides[get_current_user]=user
            app.dependency_overrides[get_db]=db
            assert (await client.get('/knowledge-graph/atlas',params={'subject':'EN'})).status_code==422
            assert (await client.get('/knowledge-graph/atlas',params={'subject':'MA','grade':13})).status_code==422
    asyncio.run(run())


def test_atlas_practice_roundtrip_rejects_invalid_batches_without_false_learning():
    """Exercise real explanation grading and atlas projection in an isolated DB."""
    async def run():
        from app.api.routers.explanations import router as explanation_router
        from app.models.explanation import ExplanationLearningRecord
        from app.models.mistake_record import MistakeRecord
        from sqlalchemy import select, func
        engine=create_async_engine('sqlite+aiosqlite:///:memory:')
        async with engine.begin() as conn: await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(engine,expire_on_commit=False)() as session:
            user=User(id='roundtrip-user',username='roundtrip',hashed_password='test',role='student')
            session.add_all([user,Student(id='roundtrip-student',user_id=user.id),
                KnowledgePoint(id='roundtrip-kp',code='ROUNDTRIP',name='加法的含义',subject='MA',level='一年上',unit='U02'),
                KnowledgeExplanation(id='roundtrip-exp',knowledge_point_id='roundtrip-kp',content='把两部分合起来求总数。'),
            ])
            for i,answer in enumerate(('A','B')):
                session.add(Question(id=f'roundtrip-q{i}',subject='MA',grade=1,question_type='choice',status='active',
                    content={'text':'选择正确算式','options':['2 + 3','5 - 2']},answer={'correct':answer},analysis='根据数量关系判断',created_by=user.id))
                session.add(QuestionKnowledgePoint(question_id=f'roundtrip-q{i}',knowledge_point_id='roundtrip-kp'))
            await session.commit()
            app=FastAPI();app.include_router(router);app.include_router(explanation_router)
            async def db(): yield session
            async def current(): return user
            app.dependency_overrides[get_db]=db;app.dependency_overrides[get_current_user]=current
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
                path='/explanations/roundtrip-exp/practice'
                fetched=(await client.get(path)).json()
                assert fetched['total']==2
                assert all('answer' not in q and 'correct' not in q['content'] for q in fetched['questions'])
                for batch in ([{'question_id':'foreign-question','answer':'A','confidence':'sure'}],
                              [{'question_id':'roundtrip-q0','answer':'A','confidence':'sure'}]*2):
                    rejected=await client.post(path+'/submit',json={'answers':batch})
                    assert rejected.status_code==400
                    assert (await session.execute(select(func.count()).select_from(ExplanationLearningRecord))).scalar()==0
                    assert (await session.execute(select(func.count()).select_from(KnowledgePointMastery))).scalar()==0
                submitted=await client.post(path+'/submit',json={'answers':[
                    {'question_id':'roundtrip-q0','answer':'A','confidence':'sure'},
                    {'question_id':'roundtrip-q1','answer':'A','confidence':'sure'},
                ]})
                assert submitted.status_code==200,submitted.text
                result=submitted.json()
                assert result['total']==2 and result['correct_count']==1
                assert result['learning_status']=='completed' and result['learning_progress']>=90
                assert (await session.execute(select(func.count()).select_from(MistakeRecord))).scalar()==1
                projected=await get_atlas(session,'MA',user.id,include_mastery=True)
                node=next(n for n in projected['nodes'] if n['id']=='roundtrip-kp')
                assert node['mastery_status']==result['mastery_status'] and node['mastery_status']!='untested'
                assert node['practice_count']==2
                mastery=(await session.execute(select(KnowledgePointMastery))).scalar_one()
                assert mastery.total_count==2

                atlas_path = '/explanations/by-knowledge-point/roundtrip-kp/atlas-questions'
                response = await client.get(atlas_path, params={'limit': 1})
                assert response.status_code == 200
                bank = response.json()
                assert bank['total'] == 1
                assert bank['example']['analysis']
                practice, = bank['questions']
                assert practice['id'] != bank['example']['id']
                assert set(practice) == {'id', 'difficulty', 'question_type', 'content'}
                assert set(practice['content']) == {'text', 'options'}
                rejected = await client.post(atlas_path + '/submit', json={
                    'question_id': bank['example']['id'], 'answer': 'A',
                })
                assert rejected.status_code == 400
                submitted = await client.post(atlas_path + '/submit', json={
                    'question_id': practice['id'], 'answer': 'B', 'confidence': 'sure',
                })
                assert submitted.status_code == 200, submitted.text
                assert submitted.json()['results'][0]['question_id'] == practice['id']
                assert mastery.total_count == 3
        await engine.dispose()
    asyncio.run(run())


def test_reviewed_relations_are_invalidated_when_evidence_changes(tmp_path):
    import hashlib
    import json
    from app.services.knowledge_atlas_service import load_metadata
    folder=tmp_path/'backend/data/knowledge-atlas'
    folder.mkdir(parents=True)
    source=tmp_path/'docs/evidence.md';source.parent.mkdir();source.write_text('两部分合起来求总数')
    (folder/'taxonomy.json').write_text('{}')
    (folder/'catalog.json').write_text(json.dumps({'entries':[]}))
    relation={'source_code':'A','target_code':'B','type':'supports','review_status':'approved','evidence':'reviewed source',
        'evidence_files':[{'path':'docs/evidence.md','sha256':hashlib.sha256(source.read_bytes()).hexdigest()}]}
    (folder/'reviews.json').write_text(json.dumps({'relations':[relation]}))
    with patch('app.services.knowledge_atlas_service.DATA',folder):
        assert len(load_metadata()[1]['reviewed_relations'])==1
        source.write_text('changed content')
        assert load_metadata()[1]['reviewed_relations']==[]


def test_nanjing_profile_separates_sujiao_target_from_pep_legacy():
    from app.services.knowledge_atlas_service import load_metadata
    _,catalog=load_metadata()
    region=catalog['regional_profile']
    assert region['region_id']=='jiangsu-nanjing' and region['scope']=='primary'
    assert region['subjects']['ZH']['textbook_family']=='pep-unified-chinese'
    assert region['subjects']['MA']['textbook_family']=='sujiao-mathematics'
    assert '人教' in region['subjects']['MA']['legacy_label']
    junior = region['other_stages']['junior']['subjects']
    senior = region['other_stages']['senior']['subjects']
    assert junior['ZH']['status'] == 'family_confirmed_directory_pending'
    assert junior['ZH']['textbook_family'] == 'pep-unified-chinese'
    assert junior['MA']['status'] == 'candidate_provisional'
    assert junior['MA']['textbook_family'] == 'sujiao-science-mathematics'
    assert junior['MA']['candidate_family'] == 'sujiao-science-mathematics'
    assert '南京候选，待市教育局选用公示' in junior['MA']['note']
    assert senior['ZH']['textbook_family'] == 'pep-unified-chinese'
    assert senior['ZH']['module_list_status'] == 'modules_directory_available'
    assert senior['MA']['status'] == 'candidate_provisional'
    assert senior['MA']['textbook_family'] == 'sujiao-senior-mathematics'
    assert '南京候选，待市教育局选用公示' in senior['MA']['note']
    junior_editions = [e for e in catalog['editions'] if e.get('stage') == 'junior']
    senior_editions = [e for e in catalog['editions'] if e.get('stage') == 'senior']
    assert {e['id'] for e in junior_editions} >= {
        'pep-zh-2024-7a', 'pep-zh-2024-7b', 'pep-zh-2024-8a', 'pep-zh-2024-8b',
        'pep-zh-2024-9a', 'pep-zh-2024-9b',
    }
    bound_stage_editions = {
        'pep-zh-2024-7a', 'pep-zh-2024-7b', 'pep-zh-2024-8a', 'pep-zh-2024-8b',
        'pep-zh-senior-required-upper', 'pep-zh-senior-required-lower',
        'pep-zh-senior-selective-upper', 'pep-zh-senior-selective-middle',
        'pep-zh-senior-selective-lower',
    }
    for edition in junior_editions + senior_editions:
        for entry in edition.get('entries') or []:
            if (edition['id'] == 'pep-zh-2024-9a' and entry['kind'] == 'text'
                    or edition['id'] == 'pep-zh-2024-9b' and entry.get('lesson_number') in (1, 5, 20)):
                assert entry['binding'] == {
                    'code': f"ZH-J-{edition['id'][-2:].upper()}-L{entry['lesson_number']:02d}",
                    'name': entry['title'], 'level': '九年' + edition['term'], 'unit': entry['unit'],
                }
            elif edition['id'] in bound_stage_editions and entry.get('kind') == 'text' and entry.get('lesson_number'):
                binding = entry.get('binding') or {}
                assert binding.get('name') == entry['title']
                assert binding.get('level') and binding.get('unit') == entry.get('unit')
                assert binding.get('code', '').startswith(('ZH-J-', 'ZH-S-'))
                assert entry.get('content_review') == 'reviewed'
            elif edition.get('subject') == 'MA':
                # Math bindings land in later waves; until then entries may be unbound.
                continue
            else:
                assert entry.get('binding') is None
    assert all(e.get('grade') is None for e in senior_editions)
    for edition in junior_editions + senior_editions:
        if edition.get('subject') == 'MA':
            blob = str(edition)
            assert 'candidate' in blob.lower() or '候选' in blob or 'provisional' in blob.lower()
    assert junior['ZH']['directory_status'] == '5_volumes_in_junior_map_9b_partial'
    assert len(junior['ZH']['volumes_crosschecked']) == 6
    target=next(e for e in catalog['editions'] if e['id']=='sujiao-ma-2022-revised')
    assert target['subject']=='MA' and target['status']=='researching'
    assert target['entries']==[]  # Never relabel old PEP entries as completed Sujiao content.


def test_junior_chinese_grade7_upper_catalog_is_unbound_in_junior_editions():
    import json
    from pathlib import Path
    from app.services.knowledge_atlas_service import load_metadata
    source = json.loads((Path(__file__).resolve().parents[3] / 'docs/knowledge-atlas/sources/pep-zh-2024-7a-directory.json').read_text())
    texts = [e for e in source['entries'] if e['kind'] == 'text']
    assert source['student_map'] == 'junior_stage'
    assert source['whole_lesson_bindings'] == 0
    assert [e['lesson_number'] for e in texts] == list(range(1, 25))
    titles = {e['lesson_number']: e['title'] for e in texts}
    assert titles[10] == '往事依依' and titles[18] == '我的白鸽'
    assert titles[14] == '回忆我的母亲' and titles[15] == '梅岭三章'
    assert [e['lesson_number'] for e in texts if e['reading_type'] == 'independent'] == [3, 7, 11, 15, 23]
    books = [e['title'] for e in source['entries'] if e['kind'] == 'whole_book']
    assert books == ['朝花夕拾', '西游记']
    assert len({e['id'] for e in source['entries']}) == len(source['entries'])
    _, catalog = load_metadata()
    edition = next(e for e in catalog['editions'] if e.get('id') == 'pep-zh-2024-7a')
    assert edition['stage'] == 'junior' and edition['directory_scope'] == 'lesson_catalog'
    for entry in edition['entries']:
        if entry['kind'] == 'text' and entry.get('lesson_number'):
            binding = entry['binding']
            assert binding['code'] == f"ZH-J-7A-L{entry['lesson_number']:02d}"
            assert binding['name'] == entry['title']
            assert binding['level'] == '七年上' and binding['unit'] == entry['unit']
            assert entry['content_review'] == 'reviewed'
            assert entry['mapping_status'] == 'bound_content_reviewed'
        else:
            assert entry.get('binding') is None and entry['content_review'] == 'pending'


def test_junior_chinese_grade7_lower_catalog_is_unbound_in_junior_editions():
    import json
    from pathlib import Path
    from app.services.knowledge_atlas_service import load_metadata
    source = json.loads((Path(__file__).resolve().parents[3] / 'docs/knowledge-atlas/sources/pep-zh-2024-7b-directory.json').read_text())
    texts = [e for e in source['entries'] if e['kind'] == 'text']
    assert source['student_map'] == 'junior_stage'
    assert [e['lesson_number'] for e in texts] == list(range(1, 26))
    titles = {e['lesson_number']: e['title'] for e in texts}
    assert titles[3] == '列夫·托尔斯泰' and titles[11] == '山地回忆'
    assert titles[15] == '青春之光' and titles[18] == '井冈翠竹'
    assert titles[23] == '“蛟龙”探海'
    assert [e['lesson_number'] for e in texts if e['reading_type'] == 'independent'] == [3, 8, 12, 16, 20]
    books = {e['title']: e['reading_role'] for e in source['entries'] if e['kind'] == 'whole_book'}
    assert books == {'骆驼祥子': 'guided', '钢铁是怎样炼成的': 'independent_application'}
    topics = [e['title'] for e in source['entries'] if e['kind'] == 'topic_activity']
    assert topics == ['我的语文生活', '孝亲敬老，传承家风']
    _, catalog = load_metadata()
    edition = next(e for e in catalog['editions'] if e.get('id') == 'pep-zh-2024-7b')
    assert edition['stage'] == 'junior'
    for entry in edition['entries']:
        if entry['kind'] == 'text' and entry.get('lesson_number'):
            binding = entry['binding']
            assert binding['code'] == f"ZH-J-7B-L{entry['lesson_number']:02d}"
            assert binding['name'] == entry['title']
            assert binding['level'] == '七年下' and binding['unit'] == entry['unit']
            assert entry['content_review'] == 'reviewed'
            assert entry['mapping_status'] == 'bound_content_reviewed'
        else:
            assert entry.get('binding') is None and entry['content_review'] == 'pending'


def test_stage_split_hides_junior_catalogs_from_primary_and_keeps_bindings_empty():
    import json
    from pathlib import Path
    async def run():
        engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(engine, expire_on_commit=False)() as db:
            root = Path(__file__).resolve().parents[3] / 'docs/knowledge-atlas/kp'
            ledgers = [
                'pep-zh-2024-7a-points.json', 'pep-zh-2024-7b-points.json',
                'pep-zh-2024-8a-points.json', 'pep-zh-2024-8b-points.json',
                'pep-zh-senior-required-upper-points.json', 'pep-zh-senior-required-lower-points.json',
                'pep-zh-senior-selective-upper-points.json', 'pep-zh-senior-selective-middle-points.json',
            ]
            seeded = []
            for name in ledgers:
                for point in json.loads((root / name).read_text())['points']:
                    seeded.append(point)
                    db.add(KnowledgePoint(
                        id=point['code'], code=point['code'], name=point['name'], subject='ZH',
                        grade=point.get('grade'), level=point['level'], unit=point['unit'],
                        curriculum=point.get('curriculum'),
                    ))
            db.add(Student(id='student-stage', user_id='user-stage'))
            db.add(KnowledgePointMastery(
                student_id='student-stage', knowledge_point_id='ZH-J-7A-L01',
                status='mastered', total_count=2,
            ))
            await db.flush()
            primary = await get_atlas(db, 'ZH', 'user-stage', stage='primary', include_mastery=True)
            junior = await get_atlas(db, 'ZH', 'user-stage', stage='junior', include_mastery=True)
            senior = await get_atlas(db, 'ZH', 'user-stage', stage='senior', include_mastery=True)
            assert all((e.get('grade') or 0) < 7 for e in primary['editions'])
            assert all(e.get('id') not in {'pep-zh-2024-7a', 'pep-zh-2024-7b', 'pep-zh-2024-8a', 'pep-zh-2024-8b'} for e in primary['editions'])
            assert primary['nodes'] == []
            assert all((n.get('grade') or 0) < 7 for n in primary['nodes'])
            assert all(not (n.get('code') or '').startswith(('ZH-J-', 'ZH-S-')) for n in primary['nodes'])
            junior_codes = {n['code'] for n in junior['nodes']}
            senior_codes = {n['code'] for n in senior['nodes']}
            assert junior_codes == {p['code'] for p in seeded if p['code'].startswith('ZH-J-')}
            assert senior_codes == {p['code'] for p in seeded if p['code'].startswith('ZH-S-')}
            assert all(n['grade'] in (7, 8) for n in junior['nodes'])
            assert all(n['grade'] is None and n['level'] in {'必修上', '必修下', '选择性必修上', '选择性必修中'} for n in senior['nodes'])
            assert all('高一' not in (n['level'] or '') and '高二' not in (n['level'] or '') and '高三' not in (n['level'] or '') for n in senior['nodes'])
            for response in (junior, senior):
                assert response['mastery_available'] is False
                assert all('mastery_status' not in n for n in response['nodes'])
                assert all(n['explanation_id'] is None and n['content_status'] == 'missing' for n in response['nodes'])
                assert all(n['practice_count'] == 0 for n in response['nodes'])
            bridge = junior['standard_bridge']
            assert bridge['id'] == 'zh-compulsory-2022-junior-bridge'
            assert len(bridge['topics']) == 4
            assert all('knowledge_point_id' not in topic and 'mastery_status' not in topic and 'grade' not in topic for topic in bridge['topics'])
            topic_ids = {topic['id'] for topic in bridge['topics']}
            assert senior['standard_bridge']['status'] == 'selected_standard_themes'
            assert len(senior['standard_bridge']['topics']) >= 1
            assert all(
                topic.get('pdf_page') or topic.get('printed_page')
                for topic in senior['standard_bridge']['topics']
            )
            assert all(
                'knowledge_point_id' not in topic and 'mastery_status' not in topic and 'grade' not in topic
                for topic in senior['standard_bridge']['topics']
            )
            ingested = {'pep-zh-2024-7a', 'pep-zh-2024-7b', 'pep-zh-2024-8a', 'pep-zh-2024-8b'}
            for edition_id in ingested:
                edition = next(e for e in junior['editions'] if e['id'] == edition_id)
                assert edition['directory_scope'] == 'lesson_catalog'
                assert edition['entries']
                assert all(entry['id'] not in topic_ids for entry in edition['entries'])
                for entry in edition['entries']:
                    assert 'mastery_status' not in entry
                    if entry['kind'] == 'text' and entry.get('lesson_number'):
                        assert entry['knowledge_point_id'] and entry['binding_status'] == 'bound_pending_content_review'
                    else:
                        assert entry['knowledge_point_id'] is None and entry['binding_status'] == 'unbound'
            ninth_upper = next(e for e in junior['editions'] if e['id'] == 'pep-zh-2024-9a')
            assert ninth_upper['status'] == 'directory_available'
            assert ninth_upper['directory_scope'] == 'lesson_catalog'
            assert len(ninth_upper['entries']) == 46
            assert all(e['knowledge_point_id'] is None for e in ninth_upper['entries'])
            lessons = {e['lesson_number']: e for e in ninth_upper['entries'] if e['kind'] == 'text'}
            assert set(lessons) == set(range(1, 28))
            assert lessons[7]['page'] == 22 and lessons[7]['title'].startswith('培养德智体美劳')
            assert lessons[19]['page'] == 112 and lessons[19]['title'] == '想和做'
            ninth_lower = next(e for e in junior['editions'] if e['id'] == 'pep-zh-2024-9b')
            assert ninth_lower['status'] == 'directory_available'
            assert ninth_lower['directory_scope'] == 'partial_lesson_catalog'
            assert len(ninth_lower['entries']) == 12
            lessons = {e['lesson_number']: e for e in ninth_lower['entries'] if e['kind'] == 'text'}
            assert set(lessons) == {*range(1, 9), 20}
            assert lessons[7]['title'] == '我是青年' and lessons[7]['page'] == 31
            assert lessons[20]['page'] == 132
            senior_ready = {'pep-zh-senior-required-upper', 'pep-zh-senior-required-lower', 'pep-zh-senior-selective-upper', 'pep-zh-senior-selective-middle'}
            assert {e['module'] for e in senior['editions']} == {'必修上', '必修下', '选择性必修上', '选择性必修中', '选择性必修下'}
            assert all(e.get('grade') is None for e in senior['editions'])
            assert all('高一' not in (e.get('label') or '') and '高二' not in (e.get('label') or '') for e in senior['editions'])
            for edition in senior['editions']:
                if edition['id'] not in senior_ready:
                    continue
                texts = [entry for entry in edition['entries'] if entry['kind'] == 'text' and entry.get('lesson_number')]
                assert texts
                assert all(entry['binding_status'] == 'bound_pending_content_review' and entry['knowledge_point_id'] for entry in texts)
                assert all(entry['binding_status'] == 'unbound' and entry['knowledge_point_id'] is None for entry in edition['entries'] if entry not in texts)
                assert len({entry['knowledge_point_id'] for entry in texts}) == len(texts)
            poems = [entry for entry in next(e for e in senior['editions'] if e['module'] == '必修上')['entries'] if entry['title'] == '古诗二首']
            assert len(poems) == 2 and poems[0]['knowledge_point_id'] != poems[1]['knowledge_point_id']
            lower = next(e for e in senior['editions'] if e['module'] == '选择性必修下')
            assert lower['status'] == 'directory_available'
            assert len(lower['entries']) == 19
            assert all(entry['binding_status'] == 'unbound' for entry in lower['entries'])
            eight_b = next(e for e in junior['editions'] if e['id'] == 'pep-zh-2024-8b')
            assert all('回忆鲁迅先生' not in entry['title'] for entry in eight_b['entries'])
    asyncio.run(run())


def test_m6_three_stage_atlas_contract_primary_junior_senior():
    """M6 S2: stage filter + binding honesty + math empty + approved edges only."""
    import json
    from pathlib import Path
    async def run():
        engine = create_async_engine('sqlite+aiosqlite:///:memory:')
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        async with async_sessionmaker(engine, expire_on_commit=False)() as db:
            root = Path(__file__).resolve().parents[3]
            # Primary fixture (must not appear under junior/senior).
            db.add(KnowledgePoint(
                id='primary-zh-1', code='ZH-PRIMARY-M6', name='树和喜鹊',
                subject='ZH', grade=1, level='一年上', unit='U03',
            ))
            db.add(KnowledgeExplanation(
                id='exp-primary', knowledge_point_id='primary-zh-1', content='小学讲解',
            ))
            # Seed junior 7a–8b + senior modules from ledgers (bindings rely on fingerprint match).
            kp_dir = root / 'docs/knowledge-atlas/kp'
            ledgers = [
                'pep-zh-2024-7a-points.json', 'pep-zh-2024-7b-points.json',
                'pep-zh-2024-8a-points.json', 'pep-zh-2024-8b-points.json',
                'pep-zh-senior-required-upper-points.json',
            ]
            for name in ledgers:
                for point in json.loads((kp_dir / name).read_text())['points']:
                    db.add(KnowledgePoint(
                        id=point['code'], code=point['code'], name=point['name'], subject='ZH',
                        grade=point.get('grade'), level=point['level'], unit=point['unit'],
                        curriculum=point.get('curriculum'),
                    ))
                    if point['code'] in ('ZH-J-7A-L01', 'ZH-S-RU-L01'):
                        db.add(KnowledgeExplanation(
                            id=f"exp-{point['code']}", knowledge_point_id=point['code'],
                            content=f"讲解 {point['name']}",
                        ))
            db.add(Student(id='stu-m6', user_id='user-m6'))
            db.add(Student(id='stu-other', user_id='user-other'))
            db.add(KnowledgePointMastery(
                student_id='stu-m6', knowledge_point_id='ZH-J-7A-L01',
                status='mastered', total_count=2,
            ))
            db.add(KnowledgePointMastery(
                student_id='stu-other', knowledge_point_id='ZH-J-7A-L01',
                status='false_mastery', total_count=9,
            ))
            await db.flush()

            primary = await get_atlas(db, 'ZH', 'user-m6', stage='primary', include_mastery=True)
            junior = await get_atlas(db, 'ZH', 'user-m6', stage='junior', include_mastery=True)
            senior = await get_atlas(db, 'ZH', 'user-m6', stage='senior', include_mastery=True)

            # Primary: no junior/senior catalogs; no grade>=7 nodes.
            primary_edition_ids = {e['id'] for e in primary['editions']}
            assert 'pep-zh-2024-7a' not in primary_edition_ids
            assert 'pep-zh-senior-required-upper' not in primary_edition_ids
            assert all((e.get('grade') or 0) < 7 for e in primary['editions'] if e.get('grade') is not None)
            assert all((n.get('grade') or 0) < 7 for n in primary['nodes'])
            assert all(not (n.get('code') or '').startswith(('ZH-J-', 'ZH-S-')) for n in primary['nodes'])
            assert any(n['code'] == 'ZH-PRIMARY-M6' for n in primary['nodes'])

            # Junior: 七上–八下 learnable bindings; 九上目录，九下待核; mastery forced off.
            for eid in ('pep-zh-2024-7a', 'pep-zh-2024-7b', 'pep-zh-2024-8a', 'pep-zh-2024-8b'):
                edition = next(e for e in junior['editions'] if e['id'] == eid)
                texts = [x for x in edition['entries'] if x.get('kind') == 'text' and x.get('lesson_number')]
                assert texts and all(x['binding_status'] == 'bound_pending_content_review' and x['knowledge_point_id'] for x in texts)
            ninth_upper = next(e for e in junior['editions'] if e['id'] == 'pep-zh-2024-9a')
            assert ninth_upper['entries'] and all(e['binding_status'] == 'unbound' for e in ninth_upper['entries'])
            ninth_lower = next(e for e in junior['editions'] if e['id'] == 'pep-zh-2024-9b')
            assert ninth_lower['directory_scope'] == 'partial_lesson_catalog'
            assert all(e['knowledge_point_id'] is None for e in ninth_lower['entries'])
            assert junior['mastery_available'] is False
            assert all('mastery_status' not in n for n in junior['nodes'])
            spring = next(n for n in junior['nodes'] if n['code'] == 'ZH-J-7A-L01')
            assert spring['explanation_id'] and spring['content_status'] == 'available_pending_review'
            assert 'ZH-PRIMARY-M6' not in {n['code'] for n in junior['nodes']}
            assert 'ZH-S-RU-L01' not in {n['code'] for n in junior['nodes']}

            # Senior ZH: five modules; 选必下 researching; no 高一上/高一下 labels; mastery off.
            assert {e.get('module') for e in senior['editions']} == {
                '必修上', '必修下', '选择性必修上', '选择性必修中', '选择性必修下',
            }
            assert all(e.get('grade') is None for e in senior['editions'])
            assert all('高一' not in (e.get('label') or '') and '高一下' not in (e.get('label') or '') for e in senior['editions'])
            lower = next(e for e in senior['editions'] if e['module'] == '选择性必修下')
            assert lower['directory_scope'] == 'lesson_catalog'
            lesson_entries = {entry['lesson_number']: entry for entry in lower['entries'] if entry['kind'] == 'text'}
            assert set(lesson_entries) == set(range(1, 15))
            assert lesson_entries[7]['part_pages'] == {'风景谈': 47, '秦腔': 51}
            assert lesson_entries[14]['part_pages'] == {'天文学上的旷世之争': 105}
            assert all(entry['knowledge_point_id'] is None for entry in lower['entries'])
            ru = next(e for e in senior['editions'] if e['id'] == 'pep-zh-senior-required-upper')
            texts = [x for x in ru['entries'] if x.get('kind') == 'text' and x.get('lesson_number')]
            assert texts and all(x['knowledge_point_id'] and x['binding_status'] == 'bound_pending_content_review' for x in texts)
            assert senior['mastery_available'] is False
            assert senior['standard_bridge']['status'] == 'selected_standard_themes'
            assert len(senior['standard_bridge']['topics']) >= 1
            assert all(
                topic.get('pdf_page') or topic.get('printed_page')
                for topic in senior['standard_bridge']['topics']
            )
            assert all('高一' not in (n.get('level') or '') for n in senior['nodes'])

            # Math: candidate_provisional editions listed; primary still excludes grade>=7.
            for stage in ('junior', 'senior'):
                ma = await get_atlas(db, 'MA', 'user-m6', stage=stage)
                assert ma['editions'], f'{stage} MA editions should be listed as candidate'
                assert all(
                    e.get('adoption_status') == 'candidate_provisional'
                    or '候选' in str(e.get('version_note') or '')
                    or 'candidate' in str(e).lower()
                    for e in ma['editions']
                )
                assert all(e.get('grade') is None for e in ma['editions'] if stage == 'senior')
                profile = ma.get('curriculum_profile') or {}
                assert profile.get('status') == 'candidate_provisional'
                assert '南京候选，待市教育局选用公示' in (profile.get('note') or '')
            primary_ma = await get_atlas(db, 'MA', 'user-m6', stage='primary')
            assert all((e.get('grade') or 0) < 7 for e in primary_ma['editions'] if e.get('grade') is not None)
            assert all(not (n.get('code') or '').startswith(('MA-J-', 'MA-S-')) for n in primary_ma['nodes'])

            # Approved edges only: junior KP codes live in edition bindings, not catalog.entries;
            # inject matching catalog fingerprints so valid_codes can include them.
            from app.services import knowledge_atlas_service as kas
            tax, meta = kas.load_metadata()
            meta = dict(meta)
            ledger7a = {
                p['code']: p
                for p in json.loads((kp_dir / 'pep-zh-2024-7a-points.json').read_text())['points']
            }
            extra_entries = []
            for code in ('ZH-J-7A-L01', 'ZH-J-7A-L02', 'ZH-J-7A-L03'):
                p = ledger7a[code]
                extra_entries.append({
                    'subject': 'ZH', 'code': p['code'], 'name': p['name'],
                    'level': p['level'], 'unit': p['unit'], 'grade': p.get('grade', 7),
                })
            meta['entries'] = list(meta.get('entries') or []) + extra_entries
            meta['reviewed_relations'] = list(meta.get('reviewed_relations') or []) + [
                dict(source_code='ZH-J-7A-L01', target_code='ZH-J-7A-L02', type='progression',
                     review_status='approved', evidence='m6-contract'),
                dict(source_code='ZH-J-7A-L01', target_code='ZH-J-7A-L03', type='progression',
                     review_status='candidate', evidence='should-not-appear'),
            ]
            with patch('app.services.knowledge_atlas_service.load_metadata', return_value=(tax, meta)):
                junior2 = await get_atlas(db, 'ZH', 'user-m6', stage='junior')
            id_l01 = next(n['id'] for n in junior2['nodes'] if n['code'] == 'ZH-J-7A-L01')
            id_l02 = next(n['id'] for n in junior2['nodes'] if n['code'] == 'ZH-J-7A-L02')
            id_l03 = next(n['id'] for n in junior2['nodes'] if n['code'] == 'ZH-J-7A-L03')
            assert any(e['source'] == id_l01 and e['target'] == id_l02 for e in junior2['edges'])
            assert not any(e['source'] == id_l01 and e['target'] == id_l03 for e in junior2['edges'])
    asyncio.run(run())


def test_sujiao_outline_has_explicit_scope_and_preserves_legacy_fingerprints():
    from app.services.knowledge_atlas_service import load_metadata
    _, catalog = load_metadata()
    edition = next(e for e in catalog['editions'] if e['id'] == 'sujiao-ma-2024-1a-outline')
    assert edition['directory_scope'] == 'unit_outline'
    assert edition['grade'] == 1 and edition['term'] == '上'
    entries = edition['entries']
    assert [e['unit'] for e in entries] == ['A01','U01','A02','U02','U03','U04','A03','U05','R01']
    assert sum(e['kind'] == 'unit' for e in entries) == 5
    assert sum(e['kind'] == 'activity' for e in entries) == 3
    assert all(e['binding'] is None and e['content_review'] == 'pending' for e in entries)
    assert len({e['id'] for e in entries}) == len(entries)
    originals = {e['code']: e for e in catalog['entries']}
    for entry in entries:
        for candidate in entry['resource_candidates']:
            assert candidate['review_status'] == ('authored_scope_reviewed' if candidate['binding']['code'].startswith('MA-SJ2024-1A-') else 'candidate_pending_body_review')
            fingerprint = candidate['binding']
            assert all(originals[fingerprint['code']][k] == fingerprint[k] for k in ('code','name','level','unit'))
    # Wider historical 6–10/11–20 content must not silently become exact 6–9/11–19 content.
    for index in (3,5,7):
        candidates=entries[index]['resource_candidates']
        assert len(candidates)==2
        assert all(c['binding']['code'].startswith('MA-SJ2024-1A-') for c in candidates)
        assert all('不代表完整单元' in c['scope_note'] for c in candidates)


def test_standard_bridge_has_source_pages_and_no_fake_per_grade_mapping():
    from app.services.knowledge_atlas_service import load_metadata
    _, catalog = load_metadata()
    for subject, count in [('MA', 3), ('ZH', 4)]:
        bridge = catalog['standard_bridges'][subject]
        assert bridge['stage'] == 'junior' and bridge['grade_range'] == [7, 9]
        assert bridge['scope'] == 'selected_standard_themes'
        assert bridge['source_url'].startswith('https://www.ictr.edu.cn/')
        assert len(bridge['source_sha256']) == 64
        assert len(bridge['topics']) == count
        assert len({t['id'] for t in bridge['topics']}) == count
        for topic in bridge['topics']:
            assert topic['pdf_page'] > 0 and topic['printed_page']
            assert 'knowledge_point_id' not in topic and 'mastery_status' not in topic and 'grade' not in topic


def test_sujiao_spring_transition_directories_preserve_year_and_pages():
    from app.services.knowledge_atlas_service import load_metadata
    _, catalog = load_metadata()
    expected = {
        4: ([1,18,20,33,38,40,47,67,88,90,108,115], '小数的意义和性质', 90),
        5: ([1,21,28,30,50,76,81,106,108,120], '分数乘法', 108),
    }
    originals = {e['code']: e for e in catalog['entries']}
    for grade, (pages, title, page) in expected.items():
        edition = next(e for e in catalog['editions'] if e['id'] == f'sujiao-ma-2026-spring-{grade}b-transition')
        assert edition['grade'] == grade and edition['term'] == '下'
        assert edition['directory_scope'] == 'unit_directory'
        assert '2026春过渡调整' in edition['label']
        assert '不是2026秋' in edition['version_note']
        assert edition['source_image_url'].startswith('https://www.suzhou.gov.cn/')
        assert len(edition['source_image_sha256']) == 64
        entries = edition['entries']
        assert [e['page'] for e in entries] == pages
        assert next(e for e in entries if e['title'] == title)['page'] == page
        assert all(e['binding'] is None and e['content_review'] == 'pending' for e in entries)
        assert len({e['id'] for e in entries}) == len(entries)
        for entry in entries:
            for candidate in entry['resource_candidates']:
                binding = candidate['binding']
                assert all(originals[binding['code']][k] == binding[k] for k in ('code','name','level','unit'))
                assert candidate['review_status'] == 'candidate_pending_body_review'
    fifth = next(e for e in catalog['editions'] if e['id'] == 'sujiao-ma-2026-spring-5b-transition')
    multiplication = next(e for e in fifth['entries'] if e['title'] == '分数乘法')
    assert all(c['binding']['level'] == '六年上' for c in multiplication['resource_candidates'])


def test_historical_chinese_method_supplements_do_not_bind_whole_lessons():
    from app.services.knowledge_atlas_service import load_metadata
    _, catalog=load_metadata()
    edition=next(e for e in catalog['editions'] if e['id']=='pep-zh-2011-1b')
    supplemented=[e for e in edition['entries'] if e.get('mapping_status')=='partial_method_supplement_available']
    assert len(supplemented)==9
    metadata={e['code']:e for e in catalog['entries']}
    codes=set()
    for entry in supplemented:
        assert entry['binding'] is None
        assert len(entry['resource_candidates'])==1
        candidate=entry['resource_candidates'][0]
        assert candidate['review_status']=='authored_scope_reviewed'
        fingerprint=candidate['binding'];codes.add(fingerprint['code'])
        node=metadata[fingerprint['code']]
        assert all(node[k]==fingerprint[k] for k in ('name','level','unit'))
        assert node['curriculum']=='人教统编历史版配套自编'
        assert node['content_review']=='pending'
        review=catalog['node_reviews'][fingerprint['code']]
        assert review['content_review']=='partial_verified' and review['content_source']['pages']
        assert '实际反馈' in review['content_warning']
    assert len(codes)==9


def test_pep_zh_2024_1a_lesson_catalog_preserves_legacy_fingerprints():
    from app.services.knowledge_atlas_service import load_metadata
    _, catalog = load_metadata()
    edition = next(e for e in catalog['editions'] if e['id'] == 'pep-zh-2024-1a')
    assert edition['subject'] == 'ZH' and edition['grade'] == 1 and edition['term'] == '上'
    assert edition['status'] == 'directory_available'
    assert edition['directory_scope'] == 'lesson_catalog'
    assert edition['source_sha256'] == 'f0ebde1d387d587fe752ca56735e5e712577b41a1694dd4dadad5079e433e790'
    assert '不代表逐课正文已校审' in edition['version_note']
    entries = edition['entries']
    assert len(entries) == 45
    assert len({e['id'] for e in entries}) == 45
    assert sum(e['kind'] == 'literacy' for e in entries) == 8
    assert sum(e['kind'] == 'text' for e in entries) == 10
    assert sum(e['kind'] == 'pinyin' for e in entries) == 14
    assert sum(e['kind'] == 'park' for e in entries) == 8
    assert [e['title'] for e in entries if e['unit'] == 'ENR'] == [
        '我是中国人', '我爱我们的祖国', '我是小学生', '我爱学语文'
    ]
    assert next(e for e in entries if e['title'] == '两件宝')['mapping_status'] == 'new_title_unbound'
    assert next(e for e in entries if e['title'] == 'i u ü')['unit'] == 'U02'
    assert next(e for e in entries if e['title'] == 'y w')['unit'] == 'U03'
    assert all(e['binding'] is None and e['content_review'] == 'pending' for e in entries)
    originals = {e['code']: e for e in catalog['entries']}
    candidate_count = 0
    for entry in entries:
        for candidate in entry['resource_candidates']:
            candidate_count += 1
            assert candidate['review_status'] == 'candidate_pending_body_review'
            fingerprint = candidate['binding']
            assert all(originals[fingerprint['code']][k] == fingerprint[k] for k in ('code', 'name', 'level', 'unit'))
            assert fingerprint['level'] == '一年上'
            assert '未完成本版' in candidate['scope_note']
    assert candidate_count == 34
    # Removed or relocated old lessons must not be silently rebound as 2024 lessons.
    bound_titles = {e['title'] for e in entries}
    assert '画' not in bound_titles and '大小多少' not in bound_titles and '青蛙写诗' not in bound_titles
    umbrella = next(e for e in catalog['editions'] if e['id'] == 'pep-2022-revised')
    assert umbrella['status'] == 'researching' and umbrella['entries'] == []


def test_pep_zh_2024_1b_lesson_catalog_keeps_historical_1b_and_fingerprints():
    from app.services.knowledge_atlas_service import load_metadata
    _, catalog = load_metadata()
    historical = next(e for e in catalog['editions'] if e['id'] == 'pep-zh-2011-1b')
    assert historical['grade'] == 1 and historical['term'] == '下' and len(historical['entries']) == 42
    edition = next(e for e in catalog['editions'] if e['id'] == 'pep-zh-2024-1b')
    assert edition['subject'] == 'ZH' and edition['grade'] == 1 and edition['term'] == '下'
    assert edition['status'] == 'directory_available'
    assert edition['directory_scope'] == 'lesson_catalog'
    assert '不代表逐课正文已校审' in edition['version_note']
    entries = edition['entries']
    assert len(entries) == 37
    assert len({e['id'] for e in entries}) == 37
    assert sum(e['kind'] == 'literacy' for e in entries) == 8
    assert sum(e['kind'] == 'text' for e in entries) == 20
    assert sum(e['kind'] == 'park' for e in entries) == 8
    assert sum(e['kind'] == 'reading_bar' for e in entries) == 1
    assert next(e for e in entries if e['title'] == '热爱中国共产党')['mapping_status'] == 'new_title_unbound'
    assert next(e for e in entries if e['title'] == '浪花')['mapping_status'] == 'new_title_unbound'
    titles = {e['title'] for e in entries}
    assert '一个接一个' not in titles and '四个太阳' not in titles and '彩虹' not in titles
    assert all(e['binding'] is None and e['content_review'] == 'pending' for e in entries)
    originals = {e['code']: e for e in catalog['entries']}
    candidate_count = 0
    for entry in entries:
        for candidate in entry['resource_candidates']:
            candidate_count += 1
            assert candidate['review_status'] == 'candidate_pending_body_review'
            fingerprint = candidate['binding']
            assert all(originals[fingerprint['code']][k] == fingerprint[k] for k in ('code', 'name', 'level', 'unit'))
            assert fingerprint['level'] == '一年下'
            assert '未完成本版' in candidate['scope_note']
    assert candidate_count == 31


def test_sujiao_grade1_outlines_and_merged_nanjing_batches():
    from app.services.knowledge_atlas_service import load_metadata
    _, catalog = load_metadata()
    upper = next(e for e in catalog['editions'] if e['id'] == 'sujiao-ma-2024-1a-outline')
    assert upper['directory_scope'] == 'unit_outline'
    assert upper.get('gap_to_lesson_catalog')
    assert '不升' in upper['source_scope'] or '保持 unit_outline' in upper['source_scope']
    lower = next(e for e in catalog['editions'] if e['id'] == 'sujiao-ma-2024-1b-outline')
    assert lower['grade'] == 1 and lower['term'] == '下'
    assert lower['directory_scope'] == 'unit_outline'
    assert [e['unit'] for e in lower['entries']] == [
        'U01', 'U02', 'A01', 'U03', 'U04', 'A02', 'U05', 'U06', 'U07', 'A03', 'R01'
    ]
    assert all(e['binding'] is None and e['content_review'] == 'pending' for e in lower['entries'])
    originals = {e['code']: e for e in catalog['entries']}
    for entry in lower['entries']:
        for candidate in entry['resource_candidates']:
            fingerprint = candidate['binding']
            assert all(originals[fingerprint['code']][k] == fingerprint[k] for k in ('code', 'name', 'level', 'unit'))
            assert fingerprint['level'] == '一年下'
            assert candidate['review_status'] == 'candidate_pending_body_review'
    # Merged ZH 2–6 + MA drafts present; spring transition kept; autumn not relabeled as current.
    ids = {e['id'] for e in catalog['editions']}
    assert 'pep-zh-2024-2a' in ids and 'pep-zh-2024-6a' in ids
    assert 'sujiao-ma-2024-2a-outline' in ids and 'sujiao-ma-2024-6b-outline' in ids
    spring4 = next(e for e in catalog['editions'] if e['id'] == 'sujiao-ma-2026-spring-4b-transition')
    assert spring4['directory_scope'] == 'unit_directory' and '不是2026秋' in spring4['version_note']
    autumn4 = next(e for e in catalog['editions'] if e['id'] == 'sujiao-ma-2026-autumn-4b-researching')
    assert autumn4['status'] == 'researching' and autumn4['entries'] == []
    for eid in ('pep-zh-2024-4b', 'pep-zh-2024-5b', 'pep-zh-2024-6b'):
        blocked = next(e for e in catalog['editions'] if e['id'] == eid)
        assert blocked['status'] == 'researching' and blocked['entries'] == []
    # Non-historical Nanjing editions stay unbound, except new junior/senior text/lesson points.
    stage_text_editions = {
        'pep-zh-2024-7a', 'pep-zh-2024-7b', 'pep-zh-2024-8a', 'pep-zh-2024-8b',
        'pep-zh-senior-required-upper', 'pep-zh-senior-required-lower',
        'pep-zh-senior-selective-upper', 'pep-zh-senior-selective-middle',
        'pep-zh-senior-selective-lower',
    }
    stage_math_lesson_editions = {
        'sujiao-science-ma-2024-7a', 'sujiao-science-ma-2024-7b',
        'sujiao-science-ma-2024-8a', 'sujiao-science-ma-2024-8b',
        'sujiao-senior-ma-required-first', 'sujiao-senior-ma-required-second',
        'sujiao-senior-ma-selective-first', 'sujiao-senior-ma-selective-second',
    }
    for edition in catalog['editions']:
        if edition['id'] == 'pep-zh-2011-1b':
            continue
        for entry in edition.get('entries') or []:
            if (edition['id'] == 'pep-zh-2024-9a' and entry['kind'] == 'text'
                    or edition['id'] == 'pep-zh-2024-9b' and entry.get('lesson_number') in (1, 5, 20)):
                assert entry['binding'] == {
                    'code': f"ZH-J-{edition['id'][-2:].upper()}-L{entry['lesson_number']:02d}",
                    'name': entry['title'], 'level': '九年' + edition['term'], 'unit': entry['unit'],
                }
            elif edition['id'] in stage_text_editions and entry.get('kind') == 'text' and entry.get('lesson_number'):
                binding = entry.get('binding') or {}
                assert binding.get('code', '').startswith(('ZH-J-', 'ZH-S-'))
                assert binding.get('name') == entry['title']
                assert entry.get('content_review') == 'reviewed'
            elif edition['id'] in stage_math_lesson_editions and entry.get('kind') == 'lesson' and entry.get('lesson_number'):
                binding = entry.get('binding') or {}
                assert binding.get('code', '').startswith(('MA-J-', 'MA-S-'))
                assert binding.get('name') == entry['title']
                assert entry.get('content_review') == 'reviewed'
            else:
                assert entry.get('binding') is None


def test_edition_tiers_researching_remain_listed_and_c_is_unit_outline():
    """S1 contract: D/researching stay in the list; selectable C keeps unit_outline."""
    from app.services.knowledge_atlas_service import load_metadata
    _, catalog = load_metadata()
    editions = catalog['editions']
    researching = [e for e in editions if e['status'] == 'researching']
    assert researching, 'researching editions must remain listed for disabled picker rows'
    assert {e['id'] for e in researching} >= {
        'pep-zh-2024-4b',
        'pep-zh-2024-5b',
        'pep-zh-2024-6b',
        'sujiao-ma-2026-autumn-4b-researching',
    }
    for blocked in researching:
        assert blocked.get('entries') in (None, [])
    c = next(e for e in editions if e['id'] == 'sujiao-ma-2024-1a-outline')
    assert c['status'] == 'directory_available'
    assert c['directory_scope'] == 'unit_outline'
    assert c.get('entries'), 'C outline must keep framework entries for the student picker'
