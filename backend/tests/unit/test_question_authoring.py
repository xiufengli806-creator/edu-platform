from types import SimpleNamespace
from collections import Counter
import pytest
from app.services.question_authoring import make_blueprint,resolve_point,normalize_candidate,quality_errors,review_fingerprint

def point(id='kp1',name='be动词'):
    return SimpleNamespace(id=id,code='code-'+id,name=name,description='be动词规则',content_items=[{'rule':'第三人称单数用is'}])

def test_blueprint_rotates_tasks_and_stable_families():
    configs=[SimpleNamespace(type='choice',count=8,difficulty=2)]
    slots=make_blueprint([point()],configs)
    assert Counter(s['task_type'] for s in slots)=={x:2 for x in ('recognition','context_application','error_correction','transformation')}
    assert len({s['family_id'] for s in slots})==4
    assert slots==make_blueprint([point()],configs)

def test_blueprint_balances_coverage():
    slots=make_blueprint([point(),point('kp2','过去时')],[SimpleNamespace(type='choice',count=7,difficulty=3)])
    assert Counter(s['knowledge_point_id'] for s in slots)=={'kp1':4,'kp2':3}
    assert all(s['source_rule']=='第三人称单数用is' for s in slots)


def test_small_batches_mix_tasks_even_with_many_source_rules():
    points=[point(),point('kp2','过去时')]
    for p in points:
        p.content_items=[{'rule': f'具体语法规则{i}'} for i in range(8)]
    slots=make_blueprint(points,[SimpleNamespace(type='choice',count=8,difficulty=2)])
    assert len({s['task_type'] for s in slots})==4
    assert len({s['source_rule'] for s in slots})==4

def test_mapping_never_defaults_to_all_or_ambiguous_name():
    points=[point(),point('kp2','过去时')]
    assert resolve_point({'knowledge_tags':['be动词']},points)=='kp1'
    assert resolve_point({'knowledge_tags':['code-kp2']},points)=='kp2'
    for data in ({},{'knowledge_tags':['unknown']},{'knowledge_tags':['kp1','kp2']}):
        with pytest.raises(ValueError):resolve_point(data,points)
    with pytest.raises(ValueError):resolve_point({'knowledge_tags':['be动词']},[point(),point('kp2')])

def test_labeled_duplicates_and_word_bank_are_checked():
    qt,c,a,ex=normalize_candidate(dict(question_type='choice',question_text='He ____ happy.',options=['A. is','B. IS','C. are','D. am'],correct_answer='A',explanation='第三人称单数使用is，其他形式不合主语。'))
    assert '归一化后选项重复' in quality_errors(qt,c,a,ex)
    assert '词库未包含标准答案' in quality_errors('fill_blank',{'text':'Yesterday he ____ (go).','word_bank':['go','goes']},{'correct':'went'},'昨天是明确过去时间，go 的过去式为 went。')

def test_fingerprint_ignores_review_but_detects_answer_edits():
    q=SimpleNamespace(subject='EN',grade=3,question_type='choice',difficulty=2,content={'text':'He ____ happy.'},answer={'correct':'A'},analysis='解析')
    first=review_fingerprint(q);q.content['quality_review']={'attempts':{'u':{'answer':'A'}}}
    assert review_fingerprint(q)==first
    q.answer={'correct':'B'}
    assert review_fingerprint(q)!=first
