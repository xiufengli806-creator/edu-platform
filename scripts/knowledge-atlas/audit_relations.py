#!/usr/bin/env python3
"""Read-only audit of approved relationship evidence against local live content."""
import asyncio
import importlib.util
import json
import sys
from collections import Counter
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'backend'))
from sqlalchemy.ext.asyncio import create_async_engine,async_sessionmaker
from app.services.knowledge_atlas_service import get_atlas,load_metadata

async def main():
    spec=importlib.util.spec_from_file_location('atlas_markdown',ROOT/'backend/scripts/import_knowledge_explanations.py')
    md=importlib.util.module_from_spec(spec);spec.loader.exec_module(md)
    from sqlalchemy import text
    engine=create_async_engine('sqlite+aiosqlite:///'+str(ROOT/'backend/ai_learning.db')+'?mode=ro',connect_args={'uri':True})
    registered=json.loads((ROOT/'backend/data/knowledge-atlas/reviews.json').read_text())['relations']
    _,catalog=load_metadata()
    evidence_valid={(r['source_code'],r['target_code'],r['type']) for r in catalog['reviewed_relations']}
    report={
        'scope':'local_read_only_no_mastery',
        'registered':len(registered),
        'valid_file_evidence':len(evidence_valid),
        'subjects':{},
        'junior_math_reviewed_edges':[],
        'issues':[],
        'candidate_awaiting_evidence':[],
        'held_pending_method_evidence':[],
        'graph_checks':{},
        'notes':[
            'approved 须证据文件存在且 sha 匹配才进学生 edges',
            'candidate 无证据属于待证，不计 blockers；禁止 bulk-approve',
        ],
    }
    approved = [r for r in registered if r['review_status'] == 'approved']
    keys = Counter((r['source_code'], r['target_code'], r['type']) for r in approved)
    for key, count in keys.items():
        if count > 1:
            report['issues'].append({'relation':key,'issue':'duplicate_approved_relation','count':count})
        if key[0] == key[1]:
            report['issues'].append({'relation':key,'issue':'self_relation'})

    for relation_type in ('prerequisite', 'progression'):
        graph = TopologicalSorter()
        edges = [(source, target) for source, target, kind in keys if kind == relation_type]
        for source, target in edges:
            graph.add(target, source)
        report['graph_checks'][relation_type] = {'edges':len(edges),'acyclic':True}
        try:
            tuple(graph.static_order())
        except CycleError as error:
            report['graph_checks'][relation_type]['acyclic'] = False
            report['issues'].append({'type':relation_type,'issue':'relation_cycle','path':error.args[1]})

    async with async_sessionmaker(engine)() as db:
        for relation in registered:
            key=tuple(relation[k] for k in ('source_code','target_code','type'))
            status=relation.get('review_status')
            if status=='held_pending_method_evidence':
                report['held_pending_method_evidence'].append({'relation':key,'reason':relation['review_note']})
                continue
            if key not in evidence_valid:
                if status=='candidate' and not relation.get('evidence_files'):
                    report['candidate_awaiting_evidence'].append({'relation':key,'issue':'candidate_without_evidence_files'})
                elif status=='candidate':
                    report['candidate_awaiting_evidence'].append({'relation':key,'issue':'candidate_evidence_invalid'})
                else:
                    report['issues'].append({'relation':key,'issue':'source_file_missing_or_changed','review_status':status})
                continue
            for ref in relation.get('evidence_files',[]):
                parsed=md.parse_md(ROOT/ref['path'])
                # Only judge explicitly coded body sources, never infer names.
                code=parsed.get('kp_code')
                if code not in key[:2]:
                    report['issues'].append({'relation':key,'issue':'evidence_code_not_endpoint','file':ref['path']})
                    continue
                row=(await db.execute(text('SELECT e.content FROM knowledge_points k JOIN knowledge_explanations e ON e.knowledge_point_id=k.id WHERE k.code=:code'),{'code':code})).first()
                if not row or (row[0] or '').strip() != parsed['_body'].strip():
                    report['issues'].append({'relation':key,'issue':'source_body_differs_from_live','file':ref['path']})
        for subject in ('MA','ZH'):
            atlas=await get_atlas(db,subject,'atlas-metadata-audit-no-student')
            nodes={n['id']:n for n in atlas['nodes']}
            assert all('mastery_status' not in n for n in nodes.values())
            report['subjects'][subject]={'live_edges':len(atlas['edges']),'by_type':dict(Counter(e['type'] for e in atlas['edges'])),
                'cross_grade':sum(nodes[e['source']]['grade']!=nodes[e['target']]['grade'] for e in atlas['edges']),
                'edges':[{'source_code':nodes[e['source']]['code'],'target_code':nodes[e['target']]['code'],'type':e['type']} for e in atlas['edges']]}
        for subject, label in (('MA', 'math'), ('ZH', 'chinese')):
            atlas=await get_atlas(db,subject,'atlas-metadata-audit-no-student',stage='junior')
            codes={node['id']:node['code'] for node in atlas['nodes']}
            report[f'junior_{label}_reviewed_edges']=[
                {'source_code':codes[edge['source']],'target_code':codes[edge['target']],'type':edge['type']}
                for edge in atlas['edges']
            ]
    await engine.dispose()
    out=ROOT/'docs/knowledge-atlas/relation-audit.json';out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='subjects'},ensure_ascii=False))
    if report['issues']:sys.exit(1)
if __name__=='__main__':asyncio.run(main())
