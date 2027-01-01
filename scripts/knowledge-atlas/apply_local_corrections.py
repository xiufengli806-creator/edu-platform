#!/usr/bin/env python3
"""Apply explicitly listed reviewed text corrections to LOCAL DB, guarded by hashes."""
import argparse
import hashlib
import importlib.util
import json
import sqlite3
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
spec=importlib.util.spec_from_file_location('importer',ROOT/'backend/scripts/import_knowledge_explanations.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
def sha(text):return hashlib.sha256((text or '').encode()).hexdigest()
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply',action='store_true')
    parser.add_argument('--manifest',default='docs/knowledge-atlas/local-corrections.json')
    args=parser.parse_args()
    manifest_path=(ROOT/args.manifest).resolve()
    assert manifest_path.is_relative_to(ROOT/'docs/knowledge-atlas'),'Manifest must be in the atlas ledger'
    manifest=json.loads(manifest_path.read_text())
    assert manifest['scope']=='local_only'
    db=ROOT/'backend/ai_learning.db'
    conn=sqlite3.connect(db.as_uri()+('?mode=rw' if args.apply else '?mode=ro'),uri=True)
    conn.row_factory=sqlite3.Row
    changes=[]
    for item in manifest['entries']:
        meta=module.parse_md(ROOT/item['file'])
        assert (meta['kp_code'],meta['subject'],meta['grade_or_level'])==(item['kp_code'],item['subject'],item['level'])
        row=conn.execute('''SELECT k.id kp_id,k.subject,k.level,e.id,e.content FROM knowledge_points k
            JOIN knowledge_explanations e ON e.knowledge_point_id=k.id WHERE k.code=?''',(item['kp_code'],)).fetchone()
        assert row and (row['subject'],row['level'])==(item['subject'],item['level'])
        before=sha(row['content']);after=sha(meta['_body'])
        if before==after:continue
        assert before==item['expected_before_sha256'],'Database changed since reviewed manifest: '+item['kp_code']
        changes.append((item,row,meta,before,after))
    backup=None
    if args.apply and changes:
        backup=db.with_name('ai_learning.db.bak_atlas_'+datetime.now().strftime('%m%d_%H%M%S'))
        with sqlite3.connect(backup) as target:conn.backup(target)
        conn.execute('BEGIN IMMEDIATE')
        try:
            for item,row,meta,before,after in changes:
                current=conn.execute('SELECT content FROM knowledge_explanations WHERE id=?',(row['id'],)).fetchone()
                assert sha(current['content'])==before,'Concurrent edit detected'
                conn.execute('UPDATE knowledge_explanations SET content=?,summary=?,updated_at=? WHERE id=?',
                    (meta['_body'],module.derive_summary(meta,meta['_body']),module.now(),row['id']))
            conn.commit()
        except Exception:
            conn.rollback();raise
    receipt=dict(mode='applied' if args.apply else 'dry_run',scope='local_only',backup=str(backup.relative_to(ROOT)) if backup else None,
        count=len(changes),entries=[dict(code=i['kp_code'],explanation_id=r['id'],before_sha256=b,after_sha256=a) for i,r,m,b,a in changes])
    if args.apply and changes:
        manifest_path.with_name(manifest_path.stem+'-receipt.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n')
    conn.close()
    print(json.dumps(receipt,ensure_ascii=False))
if __name__=='__main__':main()
