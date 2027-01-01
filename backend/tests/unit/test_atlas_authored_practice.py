"""Verify authored batch import and grading using an isolated SQLite file."""
import asyncio
import copy
import importlib.util
import json
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker

from app.models import Base,User,Student,KnowledgePoint,KnowledgeExplanation,KnowledgePointMastery
from app.core.database import get_db
from app.core.deps import get_current_user
from app.api.routers.explanations import router

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('atlas_import',ROOT/'scripts/knowledge-atlas/import_practice.py')
importer=importlib.util.module_from_spec(spec);spec.loader.exec_module(importer)


@pytest.mark.parametrize('batch_name,expected_count,expected_topics', [('zh-1b-method-entries-basic',18,9),('zh-1b-parks-textbook-basic',20,6),('sujiao-1a-scope-basic',12,6),('ma-1a-basic',78,39),('ma-1b-basic',88,44),('zh-1b-first-half-basic',28,14),('zh-1b-second-half-basic',20,10),('zh-1b-methods-basic',28,14),('zh-1b-parks-verified-basic',8,4)])
def test_authored_batch_import_and_real_grading(tmp_path,batch_name,expected_count,expected_topics):
    batch=json.loads((ROOT/'docs/knowledge-atlas/practice'/f'{batch_name}.json').read_text())
    assert importer.validate_batch(batch)==expected_count
    dbfile=tmp_path/'isolated.db'
    engine=create_engine('sqlite:///'+str(dbfile));Base.metadata.create_all(engine)
    topics={q['kp_code']:q for q in batch['questions']}
    with Session(engine) as db:
        db.add_all([User(id='author',username='author',hashed_password='x',role='admin'),
                    User(id='learner',username='learner',hashed_password='x',role='student'),
                    Student(id='isolated-student',user_id='learner')])
        for code,q in topics.items():
            db.add(KnowledgePoint(id='kp-'+code,code=code,name=q['kp_name'],subject=q['subject'],level=q['level'],unit=q['unit'],grade=1))
            db.add(KnowledgeExplanation(id='exp-'+code,knowledge_point_id='kp-'+code,content='隔离测试讲解'))
        db.commit()
    engine.dispose()
    dry=importer.import_batch(batch,dbfile)
    assert dry['new_questions']==expected_count
    applied=importer.import_batch(batch,dbfile,True)
    assert applied['new_questions']==expected_count and Path(applied['backup']).is_file()
    repeated=importer.import_batch(batch,dbfile,True)
    assert repeated['new_questions']==0 and repeated['skipped']==expected_count
    wrong=copy.deepcopy(batch);wrong['questions'][0]['kp_name']='unrelated topic'
    with pytest.raises(ValueError,match='knowledge mapping changed'):importer.import_batch(wrong,dbfile,True)
    changed=copy.deepcopy(batch);changed['questions'][0]['analysis']='different text'
    with pytest.raises(ValueError,match='refusing overwrite'):importer.import_batch(changed,dbfile,True)

    async def roundtrip():
        async_engine=create_async_engine('sqlite+aiosqlite:///'+str(dbfile))
        async with async_sessionmaker(async_engine,expire_on_commit=False)() as session:
            app=FastAPI();app.include_router(router)
            async def db():yield session
            async def user():return (await session.execute(select(User).where(User.id=='learner'))).scalar_one()
            app.dependency_overrides[get_db]=db;app.dependency_overrides[get_current_user]=user
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://test') as client:
                for code in topics:
                    path='/explanations/exp-'+code+'/practice'
                    fetched=await client.get(path);assert fetched.status_code==200,fetched.text
                    items=fetched.json()['questions'];expected_items=sum(q['kp_code']==code for q in batch['questions']);assert len(items)==expected_items
                    assert all('answer' not in q and 'correct' not in q['content'] for q in items)
                    bytext={q['content']['text']:q for q in batch['questions'] if q['kp_code']==code}
                    answers=[dict(question_id=q['id'],answer=bytext[q['content']['text']]['answer']['correct'],confidence='sure') for q in items]
                    result=await client.post(path+'/submit',json={'answers':answers})
                    assert result.status_code==200,result.text
                    assert result.json()['correct_count']==expected_items
                    assert result.json()['learning_status']=='completed'
                count=(await session.execute(select(func.count()).select_from(KnowledgePointMastery))).scalar()
                assert count==expected_topics
        await async_engine.dispose()
    asyncio.run(roundtrip())


def test_authored_batch_rejects_invalid_arithmetic():
    batch=json.loads((ROOT/'docs/knowledge-atlas/practice/ma-1a-basic.json').read_text())
    entry=next(q for q in batch['questions'] if q.get('verification'))
    entry['verification']['result']+=1
    with pytest.raises(ValueError,match='arithmetic error'):importer.validate_batch(batch)
