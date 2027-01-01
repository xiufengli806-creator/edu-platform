#!/usr/bin/env python3
"""Validate an authored atlas batch; explicit --apply imports into LOCAL DB only."""
import argparse
import ast
import hashlib
import json
import sqlite3
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
NAMESPACE=uuid.UUID('94a68614-b6c6-461d-81b2-de4fc1d4fc79')

def calculate(expression):
    def walk(node):
        if isinstance(node,ast.Constant) and type(node.value) is int:return node.value
        if isinstance(node,ast.BinOp) and isinstance(node.op,(ast.Add,ast.Sub)):
            left,right=walk(node.left),walk(node.right)
            return left+right if isinstance(node.op,ast.Add) else left-right
        raise ValueError('only integer addition/subtraction allowed')
    return walk(ast.parse(expression,mode='eval').body)

def validate_batch(batch, root=ROOT):
    if batch.get('scope')!='local_only':raise ValueError('batch must be explicitly local_only')
    ids=set()
    for q in batch['questions']:
        if q['content_id'] in ids:raise ValueError('duplicate content id')
        ids.add(q['content_id'])
        if q['review_status']!='reviewed' or not q.get('reviewer') or not q.get('reviewed_on'):raise ValueError('question not reviewed')
        if q['question_type']=='essay' and batch['batch'] in ('zh-performance-review', 'zh-oral-performance-review'):
            if not q['content']['text'].strip() or q['answer'] != {} or q.get('verification'):
                raise ValueError('invalid manually reviewed performance task')
        elif q['question_type']=='choice':
            options=q['content']['options'];text=q['content']['text'];answer=q['answer']['correct']
            if not text.strip() or not 2<=len(options)<=4 or len(set(options))!=len(options):raise ValueError('invalid question or options')
            if any(not isinstance(x,str) or not x.strip() for x in options):raise ValueError('empty option')
            if answer not in 'ABCD'[:len(options)] or len(answer)!=1:raise ValueError('invalid answer')
        else:
            raise ValueError('unsupported authored question type')
        if not q['analysis'].strip():raise ValueError('missing analysis')
        if not q.get('source_refs'):raise ValueError('missing source')
        for source in q['source_refs']:
            path=(root/source).resolve()
            if not path.is_relative_to(root) or not path.is_file():raise ValueError('invalid source path')
        check=q.get('verification')
        if check and calculate(check['expression'])!=check['result']:raise ValueError('arithmetic error')
    return len(ids)

def import_batch(batch, db_path, apply=False, root=ROOT):
    validate_batch(batch,root)
    conn=sqlite3.connect(db_path.resolve().as_uri()+('?mode=rw' if apply else '?mode=ro'),uri=True)
    conn.row_factory=sqlite3.Row
    try:
        creator=conn.execute("SELECT id FROM users WHERE role IN ('admin','superadmin') AND is_active=1 ORDER BY role,username LIMIT 1").fetchone()
        if not creator:raise ValueError('no active content administrator in local DB')
        pending=[];skipped=0
        for q in batch['questions']:
            kp=conn.execute('SELECT id,subject,level,unit,name FROM knowledge_points WHERE code=?',(q['kp_code'],)).fetchone()
            if not kp or (kp['subject'],kp['level'],kp['unit'],kp['name'])!=(q['subject'],q['level'],q['unit'],q['kp_name']):raise ValueError('knowledge mapping changed: '+q['kp_code'])
            question_id=str(uuid.uuid5(NAMESPACE,q['content_id']))
            link_id=str(uuid.uuid5(NAMESPACE,q['content_id']+':link'))
            existing=conn.execute('SELECT * FROM questions WHERE id=?',(question_id,)).fetchone()
            if existing:
                same=(existing['subject']==q['subject'] and existing['grade']==q['grade'] and existing['status']=='active'
                    and existing['question_type']==q['question_type'] and existing['analysis']==q['analysis']
                    and json.loads(existing['content'])==q['content'] and json.loads(existing['answer'])==q['answer'])
                links=conn.execute('SELECT knowledge_point_id FROM question_knowledge_points WHERE question_id=?',(question_id,)).fetchall()
                if not same or [r[0] for r in links]!=[kp['id']]:raise ValueError('existing authored item changed; refusing overwrite')
                skipped+=1;continue
            pending.append((q,kp['id'],question_id,link_id))
        backup=None
        if apply and pending:
            backup=db_path.with_name(db_path.name+'.bak_atlas_practice_'+datetime.now().strftime('%m%d_%H%M%S'))
            with sqlite3.connect(backup) as target:conn.backup(target)
            conn.execute('BEGIN IMMEDIATE')
            now=datetime.now(timezone.utc).isoformat()
            try:
                for q,kp_id,qid,lid in pending:
                    current=conn.execute('SELECT code,name,subject,level,unit FROM knowledge_points WHERE id=?',(kp_id,)).fetchone()
                    if not current or tuple(current)!=(q['kp_code'],q['kp_name'],q['subject'],q['level'],q['unit']):raise ValueError('concurrent mapping change')
                    conn.execute('''INSERT INTO questions(id,subject,grade,question_type,difficulty,content,answer,analysis,source,created_by,created_at,updated_at,status)
                        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)''',(qid,q['subject'],q['grade'],q['question_type'],q['difficulty'],json.dumps(q['content'],ensure_ascii=False),json.dumps(q['answer'],ensure_ascii=False),q['analysis'],'atlas:'+batch['batch'],creator['id'],now,now,'active'))
                    conn.execute('''INSERT INTO question_knowledge_points(id,question_id,knowledge_point_id,is_primary,weight,cognitive_level,created_at)
                        VALUES(?,?,?,?,?,?,?)''',(lid,qid,kp_id,1,1,'create' if q['question_type']=='essay' else 'understand',now))
                conn.commit()
            except Exception:conn.rollback();raise
        return dict(mode='applied' if apply else 'dry_run',scope='local_only',batch=batch['batch'],new_questions=len(pending),skipped=skipped,
            covered_topics=len({q['kp_code'] for q in batch['questions']}),backup=str(backup) if backup else None,
            source_digest=hashlib.sha256(json.dumps(batch,ensure_ascii=False,sort_keys=True).encode()).hexdigest())
    finally:conn.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('batch',type=Path)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    batch=json.loads(args.batch.read_text())
    receipt=import_batch(batch,ROOT/'backend/ai_learning.db',args.apply)
    if args.apply and receipt['new_questions']:
        (ROOT/'docs/knowledge-atlas/practice'/f"{batch['batch']}-receipt.json").write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(receipt,ensure_ascii=False))
if __name__=='__main__':main()
