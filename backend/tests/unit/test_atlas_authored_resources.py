"""New resources are additive, reproducible and reject source/database drift."""
import copy
import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.models import Base, User, KnowledgePoint, KnowledgeExplanation

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('atlas_resources',ROOT/'scripts/knowledge-atlas/import_resources.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


@pytest.mark.parametrize('folder,expected', [('sujiao-1a',6),('pep-zh-1b-methods',9)])
def test_additive_resources_and_drift_guards(tmp_path,folder,expected):
    manifest=json.loads((ROOT/'docs/knowledge-atlas/authored'/folder/'resources.json').read_text())
    path=tmp_path/'resources.db'
    engine=create_engine('sqlite:///'+str(path));Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(User(id='author',username='author',role='admin',hashed_password='x'))
        db.add(KnowledgePoint(id='original',subject='MA',name='旧版内容',code='MA-ORIGINAL'))
        db.add(KnowledgeExplanation(id='original-exp',knowledge_point_id='original',content='原文'))
        db.commit()
    engine.dispose()
    assert module.import_resources(manifest,path)['new_resources']==expected
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT count(*) FROM knowledge_points').fetchone()[0]==1
    result=module.import_resources(manifest,path,True)
    assert result['new_resources']==expected and Path(result['backup']).is_file()
    assert module.import_resources(manifest,path,True)['skipped']==expected
    drift=copy.deepcopy(manifest);drift['resources'][0]['body_sha256']='invalid'
    with pytest.raises(ValueError,match='drift'):module.import_resources(drift,path,True)
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT content FROM knowledge_explanations WHERE id="original-exp"').fetchone()[0]=='原文'
        db.execute('UPDATE knowledge_explanations SET content="changed" WHERE title=?',(manifest['resources'][0]['name'],))
    with pytest.raises(ValueError,match='refusing overwrite'):module.import_resources(manifest,path,True)
