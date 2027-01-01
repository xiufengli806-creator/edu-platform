#!/usr/bin/env python3
"""Read-only atlas baseline. Exports curriculum metadata, never learner records."""
import argparse
import collections
import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]

def build(db_path):
    db = sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA query_only = ON')
    points = [dict(r) for r in db.execute("""
        SELECT k.id,k.code,k.subject,k.name,k.grade,k.level,k.unit,k.parent_id,
               k.curriculum,k.dimension,k.description,
               e.id AS explanation_id, length(trim(coalesce(e.content,''))) AS content_length,
               length(trim(coalesce(e.sections,''))) AS sections_length
        FROM knowledge_points k LEFT JOIN knowledge_explanations e ON e.knowledge_point_id=k.id
        WHERE k.subject IN ('MA','ZH') ORDER BY k.subject,k.grade,k.level,k.unit,k.name
    """)]
    practice = dict(db.execute("""SELECT qk.knowledge_point_id,count(distinct q.id)
        FROM question_knowledge_points qk JOIN questions q ON q.id=qk.question_id
        WHERE q.status='active' OR q.status IS NULL GROUP BY qk.knowledge_point_id"""))
    prereqs = [dict(r) for r in db.execute("""SELECT p.prerequisite_kp_id AS source,p.kp_id AS target,p.source AS origin
        FROM kp_prerequisites p JOIN knowledge_points a ON a.id=p.kp_id
        JOIN knowledge_points b ON b.id=p.prerequisite_kp_id
        WHERE a.subject IN ('MA','ZH') AND b.subject=a.subject""")]
    by_id = {p['id']: p for p in points}
    for p in points:
        p['active_question_count'] = practice.get(p['id'], 0)
        p['review_status'] = 'not_audited'
    summary = []
    for subject in ('ZH', 'MA'):
        for level in sorted({p['level'] for p in points if p['subject']==subject}, key=lambda x:x or ''):
            group = [p for p in points if p['subject']==subject and p['level']==level]
            summary.append(dict(subject=subject,level=level,points=len(group),
                explanation_records=sum(bool(p['explanation_id']) for p in group),
                nonempty_markdown=sum((p['content_length'] or 0)>0 for p in group),
                with_active_questions=sum(p['active_question_count']>0 for p in group),
                active_question_links=sum(p['active_question_count'] for p in group)))
    sources, candidates, issues = [], [], []
    for path in sorted((ROOT/'docs/knowledge-explanations/00-plan/fragments').glob('catalog-*.json')):
        fragment = json.loads(path.read_text())
        if fragment.get('subject') not in ('ZH','MA'): continue
        source = ROOT/fragment['source_file']
        sources.append(dict(subject=fragment['subject'],volume=fragment['volume'],
            path=fragment['source_file'],sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            candidates=len(fragment['entries'])))
        for e in fragment['entries']:
            candidates.append(e)
    mapping = json.loads((ROOT/'docs/knowledge-explanations/00-plan/mapping.json').read_text())
    for m in mapping['entries']:
        if m['subject'] not in ('MA','ZH') or m.get('classification')=='excluded': continue
        kp_id = m.get('matched_kp',{}).get('kp_id')
        if not kp_id or kp_id not in by_id:
            kind='unmapped_source'
        elif m.get('match_type')=='approx' or m.get('multi_match'):
            kind='mapping_needs_review'
        else: continue
        issues.append(dict(kind=kind,content_id=m['content_id'],subject=m['subject'],
            level=m['grade_or_level'],title=m['title'],candidate_kp_id=kp_id,
            status='open',note='历史候选映射，仅供复核，未自动确认为同一点'))
    for p in points:
        for kind, condition in [('missing_explanation',not p['explanation_id']),
                                ('no_active_questions',not p['active_question_count'])]:
            if condition: issues.append(dict(kind=kind,kp_id=p['id'],subject=p['subject'],level=p['level'],title=p['name'],status='open'))
    db.close()
    assert len({p['id'] for p in points}) == len(points), 'duplicate explanations or knowledge ids'
    assert len({e['content_id'] for e in candidates}) == len(candidates), 'duplicate source ids'
    assert len(sources)==24, f'expected 24 source volumes, got {len(sources)}'
    return dict(schema_version=1,generated_at=datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(),
        database_scope='local_read_only',database=str(db_path.relative_to(ROOT)) if db_path.is_relative_to(ROOT) else str(db_path),
        limitations=['讲解记录存在不等于内容已校审','题量来自有效题关联，不证明题目适用性和作答闭环','历史目录和近似映射需逐条核验','未读取生产状态或个人学习记录'],
        summary=summary,sources=sources,points=points,source_candidates=candidates,
        existing_prerequisites=prereqs,issues=issues,
        totals=dict(points=len(points),source_volumes=len(sources),source_candidates=len(candidates),
            prerequisites=len(prereqs),issues_by_kind=dict(collections.Counter(i['kind'] for i in issues))))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db',type=Path,default=ROOT/'backend/ai_learning.db')
    parser.add_argument('--output',type=Path,default=ROOT/'docs/knowledge-atlas/baseline.json')
    args=parser.parse_args()
    result=build(args.db)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result['totals'],ensure_ascii=False))

if __name__=='__main__': main()
