#!/usr/bin/env python3
"""Reproducible structural audit, not a pedagogical approval."""
import hashlib
import importlib.util
import json
import re
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('explanation_import',ROOT/'backend/scripts/import_knowledge_explanations.py')
module=importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

def main():
    conn=sqlite3.connect((ROOT/'backend/ai_learning.db').as_uri()+'?mode=ro',uri=True)
    conn.row_factory=sqlite3.Row
    points=[dict(r) for r in conn.execute("""SELECT k.id,k.code,k.subject,k.level,k.unit,k.name,e.id explanation_id,e.content
        FROM knowledge_points k LEFT JOIN knowledge_explanations e ON e.knowledge_point_id=k.id
        WHERE k.subject IN ('MA','ZH') AND k.level IN ('一年上','一年下') ORDER BY k.subject,k.level,k.unit,k.name""")]
    sources=defaultdict(list)
    source_errors=[]
    for subject in ('ma','zh'):
        for path in (ROOT/f'docs/knowledge-explanations/02-content/{subject}/一年级').rglob('*.md'):
            try:meta=module.parse_md(path)
            except ValueError as exc:
                source_errors.append({'file':str(path.relative_to(ROOT)),'error':str(exc)});continue
            sources[meta.get('kp_code')].append((path,meta))
    # Authored supplements retain independent source files and stable codes.
    for path in (ROOT/'docs/knowledge-atlas/authored').rglob('*.md'):
        meta=module.parse_md(path)
        meta['grade_or_level']=meta.get('level')
        sources[meta.get('kp_code')].append((path,meta))
    # Some existing text was maintained in the earlier batch workspace.
    # Use its explicit code manifest, never match duplicate titles alone.
    legacy_manifest=ROOT/'backend/data/explanations/md-rewrite/ma-coverage-batches.json'
    legacy=json.loads(legacy_manifest.read_text())
    for batch_index,batch in enumerate(legacy['batches'],1):
        folders=list((ROOT/'backend/data/explanations/md-rewrite/ma-coverage').glob('B%02d-*' % batch_index))
        if len(folders)!=1: continue
        for item_index,item in enumerate(batch['items'],1):
            if item.get('level') not in ('一年上','一年下') or sources.get(item.get('code')): continue
            files=list(folders[0].glob('%02d-*.md' % item_index))
            if len(files)!=1: continue
            path=files[0]
            sources[item['code']].append((path,dict(kp_code=item['code'],subject='MA',grade_or_level=item['level'],
                source_file=str(legacy_manifest.relative_to(ROOT)),
                source_path='legacy manifest %s / B%02d / item %02d; unit=%s; name=%s' % (legacy_manifest.name,batch_index,item_index,item['unit'],item['name']),
                content_status='legacy_pending_review',_body=module.parse_md(path)['_body'] if path.read_text().startswith('---') else path.read_text().strip())))
    rows=[]
    for p in points:
        linked=sources.get(p['code'],[])
        checks=[]
        if not linked:checks.append('no_explicit_markdown_source')
        if len(linked)>1:checks.append('multiple_markdown_sources')
        matched_files=[]
        for path,meta in linked:
            if meta.get('subject')!=p['subject'] or meta.get('grade_or_level')!=p['level']:
                checks.append('source_scope_mismatch')
            if (meta['_body'] or '').strip()!=(p['content'] or '').strip():checks.append('source_database_diff')
            matched_files.append({'file':str(path.relative_to(ROOT)),'source_file':meta.get('source_file'),
                'source_path':meta.get('source_path'),'body_sha256':hashlib.sha256(meta['_body'].encode()).hexdigest(),
                'declared_status':meta.get('content_status'),'scope':meta.get('scope')})
        if not (p['content'] or '').strip():checks.append('missing_markdown_body')
        practice=list(conn.execute("""SELECT DISTINCT q.id,q.question_type,q.content,q.answer FROM questions q
            JOIN question_knowledge_points l ON l.question_id=q.id WHERE l.knowledge_point_id=?
            AND (q.status='active' OR q.status IS NULL) AND q.question_type IN ('choice','judgment','fill_blank')""",(p['id'],)))
        q_issues=[]
        for q in practice:
            try: content=json.loads(q['content']);answer=json.loads(q['answer'])
            except (ValueError,TypeError):q_issues.append({'id':q['id'],'issue':'malformed_json'});continue
            if not content or not answer:q_issues.append({'id':q['id'],'issue':'empty_content_or_answer'})
        if not practice:checks.append('no_supported_active_practice')
        rows.append({k:p[k] for k in ('id','code','subject','level','unit','name')}|dict(
            explanation_id=p['explanation_id'],markdown_sources=matched_files,checks=sorted(set(checks)),
            supported_active_practice=len(practice),question_structure_issues=q_issues,
            content_quality='not_approved_by_structural_audit',mapping_review='explicit_code_scope_checked' if linked and 'source_scope_mismatch' not in checks else 'pending'))
    conn.close()
    report={'schema_version':1,'scope':'local_read_only_grade_one_four_volumes','note':'仅结构核验，不把code一致、正文存在或有效状态当作教材/语义/题目质量通过。',
        'totals':{'points':len(rows),'checks':dict(Counter(c for r in rows for c in r['checks']))},
        'volumes':[{ 'subject':subject,'level':level,'points':len(group),'with_supported_practice':sum(bool(r['supported_active_practice']) for r in group)}
            for subject in ('MA','ZH') for level in ('一年上','一年下')
            for group in [[r for r in rows if r['subject']==subject and r['level']==level]]],
        'source_parse_errors':source_errors,'entries':rows}
    out=ROOT/'docs/knowledge-atlas/grade-one-audit.json'
    out.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(report['totals'],ensure_ascii=False))
    print(json.dumps(report['volumes'],ensure_ascii=False))

if __name__=='__main__':main()
