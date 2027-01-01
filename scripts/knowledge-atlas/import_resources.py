#!/usr/bin/env python3
"""Create explicitly declared authored resources in the local database; never overwrite."""
import argparse
import hashlib
import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NS = uuid.UUID('f2daa418-b4f1-4934-b634-021efb8da865')


def prepare(manifest, root=ROOT):
    if manifest.get('scope') != 'local_only':
        raise ValueError('local_only required')
    resources = []
    seen = set()
    for r in manifest['resources']:
        scopes = {
            ('MA', '四年上', '苏教版配套自编'): {'MA-SJ2026-4A-P02', 'MA-SJ2026-4A-P04', 'MA-SJ2026-4A-P18', 'MA-SJ2026-4A-P20', 'MA-SJ2026-4A-P27'},
            ('MA', '五年上', '苏教版配套自编'): {'MA-SJ2026-5A-P02', 'MA-SJ2026-5A-P04', 'MA-SJ2026-5A-P09', 'MA-SJ2026-5A-P31', 'MA-SJ2026-5A-P40'} | {f'MA-SJ2026-5A-{unit}-EX{i:02}' for unit, count in (('U02', 2),) for i in range(1, count + 1)},
            ('MA', '六年上', '苏教版配套自编'): {'MA-SJ2026-6A-P02', 'MA-SJ2026-6A-P07'} | {f'MA-SJ2026-6A-{unit}-EX{i:02}' for unit, count in (('U02', 5), ('U03', 4)) for i in range(1, count + 1)},
            ('MA', '九年上', '苏科版配套自编'): {f'MA-J-9A-L{i:02}' for i in range(1, 23)},
            ('MA', '九年下', '苏科版配套自编'): {f'MA-J-9B-L{i:02}' for i in range(1, 15)},
            ('ZH', '九年下', '人教统编新版配套自编'): {'ZH-J-9B-L02'},
            ('ZH', '选择性必修下', '人教统编高中配套自编'): {'ZH-S-SL-U01-TASK'},
            ('MA', '一年上', '苏教版配套自编'): {'MA-SJ2024-1A-'+s for s in ('N69','A9','N10','A10','N1119','C1119')},
            ('ZH', '二年下', '人教统编新版配套自编'): {'ZH-ATLAS-2024-2B-L01', 'ZH-ATLAS-2024-2B-L22'},
            ('ZH', '一年下', '人教统编历史版配套自编'): {'ZH-ATLAS-2011-1B-'+s for s in ('L05','L06','L07','L08','O01','O02','O03','O04','R01')},
        }
        if r['code'] in seen or r['code'] not in scopes.get((r['subject'],r['level'],r['curriculum']), set()):
            raise ValueError('invalid or duplicate authored code')
        seen.add(r['code'])
        path = (root / r['source_file']).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError('invalid source file')
        text = path.read_text(encoding='utf-8')
        parts = text.split('---', 2)
        if len(parts) != 3 or parts[0].strip():
            raise ValueError('missing front matter')
        meta = dict(line.split(': ', 1) for line in parts[1].strip().splitlines())
        body = parts[2].strip()
        for key in ('subject', 'level', 'unit', 'curriculum'):
            value = meta.get('level', meta.get('grade_or_level')) if key == 'level' else meta.get(key)
            if value != r[key]:
                raise ValueError('source metadata drift')
        if meta.get('kp_code') != r['code'] or hashlib.sha256(body.encode()).hexdigest() != r['body_sha256']:
            raise ValueError('source body or code drift')
        expected_grade = None if r['level'] == '选择性必修下' else '一二三四五六七八九'.index(r['level'][0]) + 1
        if r['grade'] != expected_grade or not 0 < len(r['name']) <= 100 or len(r['code']) > 50:
            raise ValueError('unsupported authored scope')
        resources.append((r, body))
    if not resources:
        raise ValueError('empty manifest')
    return resources


def import_resources(manifest, db_path, apply=False, root=ROOT):
    resources = prepare(manifest, root)
    conn = sqlite3.connect(db_path.resolve().as_uri() + ('?mode=rw' if apply else '?mode=ro'), uri=True)
    conn.row_factory = sqlite3.Row
    backup = None
    try:
        if apply:
            # Acquire the write lock before checking collisions; no check/write race.
            conn.execute('BEGIN IMMEDIATE')
        author = conn.execute("SELECT id FROM users WHERE role IN ('admin','superadmin') AND is_active=1 ORDER BY role,username LIMIT 1").fetchone()
        if not author:
            raise ValueError('no active content administrator')
        pending = []
        for r, body in resources:
            kid = str(uuid.uuid5(NS, r['code']))
            eid = str(uuid.uuid5(NS, r['code'] + ':explanation'))
            kp = dict(id=kid,code=r['code'],name=r['name'],subject=r['subject'],grade=r['grade'],level=r['level'],unit=r['unit'],curriculum=r['curriculum'],stage=1)
            exp = dict(id=eid,knowledge_point_id=kid,title=r['name'],summary=r.get('summary',r['coverage']),content=body,ai_generated=1,difficulty_level='基础',estimated_time=5)
            old_kp = conn.execute('SELECT * FROM knowledge_points WHERE code=? OR id=?',(r['code'],kid)).fetchall()
            old_exp = conn.execute('SELECT * FROM knowledge_explanations WHERE id=? OR knowledge_point_id=?',(eid,kid)).fetchall()
            if old_kp or old_exp:
                if len(old_kp)!=1 or len(old_exp)!=1 or any(old_kp[0][k]!=v for k,v in kp.items()) or any(old_exp[0][k]!=v for k,v in exp.items()):
                    raise ValueError('existing resource changed; refusing overwrite: '+r['code'])
                continue
            pending.append((kp,exp))
        if apply and pending:
            backup = db_path.with_name(db_path.name + '.bak_atlas_resources_' + datetime.now().strftime('%m%d_%H%M%S_%f'))
            # A separate read connection avoids backing up from an open write transaction.
            with sqlite3.connect(db_path) as source, sqlite3.connect(backup) as target:
                source.backup(target)
            now = datetime.now(timezone.utc).isoformat()
            for kp,exp in pending:
                kp.update(created_at=now,updated_at=now)
                exp.update(created_by=author['id'],created_at=now,updated_at=now,view_count=0,question_count=0)
                for table,values in [('knowledge_points',kp),('knowledge_explanations',exp)]:
                    conn.execute(f"INSERT INTO {table} ({','.join(values)}) VALUES ({','.join('?' for _ in values)})",tuple(values.values()))
        if apply:
            conn.commit()
        return dict(mode='applied' if apply else 'dry_run',new_resources=len(pending),skipped=len(resources)-len(pending),backup=str(backup) if backup else None)
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--apply',action='store_true')
    args=parser.parse_args()
    result=import_resources(json.loads(args.manifest.read_text()),ROOT/'backend/ai_learning.db',args.apply)
    if args.apply and result['new_resources']:
        args.manifest.with_name('import-receipt.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False))
