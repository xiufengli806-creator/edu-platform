"""从题稿与实库对账，区分已编写、待审、有效上架与冻结基线；不写数据库。"""
import argparse
from collections import Counter
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.grammar_questions import challenge_content
from app.services.question_authoring import review_fingerprint
from scripts.import_grammar_bank import read_batch, validate_batch

DEFAULT_DB = Path(__file__).resolve().parents[1] / 'ai_learning.db'
DEFAULT_PLAN = Path(__file__).resolve().parents[1] / 'data/grammar/expansion-plan-2026-10-24.json'


def collect(db_path=DEFAULT_DB, plan_path=DEFAULT_PLAN):
    plan_path = Path(plan_path)
    plan = json.loads(plan_path.read_text())
    with sqlite3.connect(f'{Path(db_path).resolve().as_uri()}?mode=ro', uri=True) as conn:
        conn.row_factory = sqlite3.Row
        rows = {}
        for row in conn.execute('SELECT * FROM questions'):
            q = SimpleNamespace(**dict(row))
            q.content, q.answer = json.loads(q.content), json.loads(q.answer)
            rows[q.id] = q
        codes = {t['code'] for t in plan['topics']}
        active, coverage = set(), Counter()
        for q in rows.values():
            links = codes.intersection(q.content.get('grammar_topic_codes', []))
            if q.subject == 'EN' and q.status in (None, 'active') and links and challenge_content(q):
                if len(links) != 1:
                    raise ValueError(f'{q.id}: 有效题存在多个主要语法考点')
                active.add(q.id)
                coverage[next(iter(links))] += 1
        frozen = {qid for t in plan['topics'] for qid in t['baseline_question_ids']}
        phases = {key: dict(authored=0, pending=0, accepted=0, not_imported=0, disabled=0,
                           topics=Counter(), types=Counter(), tasks=Counter(), difficulty=Counter()) for key in ('P1', 'P2')}
        sources, slots = [], set()
        for path in sorted(plan_path.parent.glob('2026-*-p[12]-*.md')):
            batch = read_batch(path)
            if batch.get('plan_id') != plan['plan_id']:
                continue
            validate_batch(conn, batch)  # 检查来源、蓝图、题稿与入库内容，未审题也须结构合格。
            phase = phases[batch['phase']]
            sources.append(dict(file=path.name, batch=batch['batch'], phase=batch['phase'], count=len(batch['questions'])))
            for item in batch['questions']:
                slot = (batch['phase'], item['id'])
                if slot in slots:
                    raise ValueError('同一阶段存在重复题位，不能跨文件重复占配额')
                slots.add(slot)
                qid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"grammar-bank:{batch['batch']}:{item['id']}"))
                if qid in frozen:
                    raise ValueError('新题ID与基线重复')
                phase['authored'] += 1
                for field, key in [('topics','primary_grammar_topic_code'),('types','question_type'),('tasks','task_type'),('difficulty','difficulty')]:
                    phase[field][item[key]] += 1
                q = rows.get(qid)
                if not q:
                    phase['not_imported'] += 1
                elif q.status == 'pending':
                    phase['pending'] += 1
                elif qid in active:
                    evidence = q.content.get('quality_review') or {}
                    if (evidence.get('method') != 'assistant_semantic_self_review'
                            or evidence.get('reviewer_kind') != 'assistant'
                            or evidence.get('fingerprint') != review_fingerprint(q)
                            or evidence.get('blind_attempt') is not False):
                        raise ValueError('上架候选缺少当前版本的真实助手自审记录')
                    phase['accepted'] += 1
                else:
                    phase['disabled'] += 1
        remaining = {}
        for t in plan['topics']:
            remaining[t['code']] = t['fill_to_ten'] - phases['P2']['topics'][t['code']]
            if remaining[t['code']] < 0:
                raise ValueError(f"{t['code']}: P2候选超过本阶段逐点配额")
        return dict(plan_id=plan['plan_id'], current_active=len(active), baseline_frozen=len(frozen),
                    baseline_active=len(frozen & active), phases=phases, sources=sources,
                    coverage=dict(coverage), topics_at_least_ten=sum(n >= 10 for n in coverage.values()),
                    remaining_p2_by_topic=remaining, remaining_p2=sum(remaining.values()))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', type=Path, default=DEFAULT_DB)
    parser.add_argument('--plan', type=Path, default=DEFAULT_PLAN)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = collect(args.db, args.plan)
    if args.output:
        args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('coverage','remaining_p2_by_topic')}, ensure_ascii=False, indent=2))
