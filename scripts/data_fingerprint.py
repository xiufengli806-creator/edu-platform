#!/usr/bin/env python3
"""本地 ↔ 服务器 内容数据「按内容指纹」比对（check-data-sync.sh --deep 调用）

为什么需要：只比行数会漏掉三类真实风险
  1) ID 分叉：同一批题在两库以不同 UUID 存在，行数一样但集合完全不同
  2) 方向误判：线上比本地多时，行数对比显示 ✓，实际是本地落后
  3) 字段覆盖率：行数一致但内容字段（音标/短语/例句）一边倒，整库覆盖会打回线上

用法: python3 data_fingerprint.py --local A.db --remote B.db [--strict]
退出码: 0 正常；2 有差异；--strict 下「本地缺线上有」视为失败 3（禁止整库覆盖）
"""
import argparse
import hashlib
import json
import sqlite3
import sys

# 指纹口径：只用业务语义字段，剔除 id/created_at/updated_at 等易变列
def fp_questions(row):
    try:
        text = (json.loads(row['content'] or '{}').get('text') or '').strip()
    except Exception:
        text = ''
    return (row['question_type'], text, (row['answer'] or '').strip())


def fp_knowledge_points(row):
    return (row['subject'], row['dimension'], row['level'], row['unit'],
            (row['name'] or '').strip(), row['code'])


def fp_explanations(row):
    body = (row['content'] or '') if isinstance(row['content'], str) else json.dumps(row['content'], ensure_ascii=False)
    return ((row['title'] or '').strip(), hashlib.md5(body.encode()).hexdigest()[:12])


def fp_generic(*vals):
    return tuple((str(v or '').strip()[:120]) for v in vals)


TABLES = {
    'questions': {
        'cols': 'id, question_type, content, answer',
        'fp': fp_questions,
        'label': '题目(题型+题干+答案)',
    },
    'knowledge_points': {
        'cols': 'id, subject, dimension, level, unit, name, code',
        'fp': fp_knowledge_points,
        'label': '知识点(学科+维度+级别+单元+名称+编码)',
    },
    'knowledge_explanations': {
        'cols': 'id, title, content',
        'fp': fp_explanations,
        'label': '讲解(标题+正文hash)',
    },
    'grade_characters': {
        'cols': 'id, character, grade',
        'fp': lambda r: fp_generic(r['character'], r['grade']),
        'label': '生字(字+年级)',
    },
    'vocab_books': {
        'cols': 'id, name, topic, category, difficulty',
        'fp': lambda r: fp_generic(r['name'], r['topic'], r['category'], r['difficulty']),
        'label': '词书(名称+主题+分类+难度)',
    },
    # 词书系列词条：指纹故意不用 id / chapter_id —— 两库 catalog 的 id 各自生成
    # （primary / powerup / scene 已分叉），按 id 要比全绿或全红，按词形+释义比才有意义。
    'vocab_entries': {
        'cols': 'word, type, meaning',
        'fp': lambda r: fp_generic(r['word'], r['type'], r['meaning']),
        'label': '词书词条(词+词性+释义)',
    },
}

# 关键字段覆盖率：这些字段一旦「本地低于线上」，整库覆盖就是倒退
COVERAGE = [
    ('vocabulary.phonetic', "EN", "vocabulary", 'phonetic'),
    ('vocabulary.phrases', "EN", "vocabulary", 'phrases'),
    ('vocabulary.example', "EN", "vocabulary", 'example'),
]


def load_fps(db, table, spec):
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(f'select {spec["cols"]} from {table}').fetchall()
    except sqlite3.Error as e:
        con.close()
        print(f'   ! {table} 读取失败: {e}')
        return None
    con.close()
    out = {}
    for r in rows:
        k = spec['fp'](r)
        out[k] = out.get(k, 0) + 1
    return out


def only_remote_breakdown(db, table, spec, missing):
    """把「仅线上」的题目按状态拆开 —— 结论仍是「本地落后」，但要能一眼看出是
    active（学生会看到，必须处理）还是 disabled（历史留档，整库覆盖会断部署/答题链）。"""
    if table != 'questions' or not missing:
        return None
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    con.row_factory = sqlite3.Row
    by_status, by_reason = {}, {}
    try:
        for r in con.execute('select question_type, content, answer, status, disabled_reason from questions'):
            if spec['fp'](r) not in missing:
                continue
            st = r['status'] or 'unknown'
            by_status[st] = by_status.get(st, 0) + 1
            if st != 'active':
                key = (st, r['disabled_reason'] or '-')
                by_reason[key] = by_reason.get(key, 0) + 1
    finally:
        con.close()
    return by_status, by_reason


def vocab_coverage(db):
    """PU 词表 content_items 里三个扩展字段的覆盖率"""
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    res = {}
    for name, _, _, field in COVERAGE:
        tot = hit = 0
        for (ci,) in con.execute(
                "select content_items from knowledge_points where subject='EN' "
                "and dimension='vocabulary' and content_items is not null"):
            try:
                items = json.loads(ci) if isinstance(ci, str) else (ci or [])
            except Exception:
                continue
            for it in items:
                if isinstance(it, dict):
                    tot += 1
                    if it.get(field):
                        hit += 1
        res[name] = (hit, tot)
    con.close()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--local', required=True)
    ap.add_argument('--remote', required=True)
    ap.add_argument('--strict', action='store_true')
    args = ap.parse_args()

    print('   内容指纹比对（忽略 id/时间戳，只看业务内容）')
    print(f'   {"维度":<30s} {"本地":>7s} {"线上":>7s} {"相同":>7s} {"仅本地":>7s} {"仅线上":>7s}')
    total_only_srv = total_only_loc = 0
    bad = False
    for t, spec in TABLES.items():
        loc = load_fps(args.local, t, spec)
        srv = load_fps(args.remote, t, spec)
        if loc is None or srv is None:
            bad = True
            continue
        kl, ks = set(loc), set(srv)
        only_l = sum(loc[k] for k in kl - ks)
        only_s = sum(srv[k] for k in ks - kl)
        same = sum(min(loc[k], srv[k]) for k in kl & ks)
        total_only_srv += only_s
        total_only_loc += only_l
        if only_l == 0 and only_s == 0:
            flag = '✓'
        elif only_s == 0:
            flag = '⚠️ 本地多，需上传'
        elif only_l == 0:
            flag = '⚠️ 本地落后'
        else:
            flag = '⚠️ 双向分叉'
        # 本地/线上列用总条数（与行数对得上），same 为可配对条目数
        print(f'   {spec["label"]:<30s} {sum(loc.values()):>7d} {sum(srv.values()):>7d} {same:>7d} {only_l:>7d} {only_s:>7d}   {flag}')
        brk = only_remote_breakdown(args.remote, t, spec, ks - kl)
        if brk:
            by_status, by_reason = brk
            detail = '、'.join(f'{k} {v}' for k, v in sorted(by_status.items()))
            print(f'   {"":<30s} └ 仅线上按状态：{detail}')
            for (st, reason), n in sorted(by_reason.items(), key=lambda x: -x[1]):
                print(f'   {"":<30s}   {st} 原因「{reason}」{n} 条')
            if by_status.get('active'):
                print(f'   {"":<30s}   ⚠️ 其中 active {by_status["active"]} 条学生可见，必须补齐或确认')
            else:
                print(f'   {"":<30s}   全为 disabled：学生不可见，但整库覆盖会断部署/答题历史，只告警不清除')

    print('')
    print('   词表扩展字段覆盖率（本地低于线上＝禁止整库覆盖）')
    cl, cs = vocab_coverage(args.local), vocab_coverage(args.remote)
    regress = []
    for name in cl:
        lh, lt = cl[name]
        sh, st = cs[name]
        lp = lh * 100 // max(lt, 1)
        sp = sh * 100 // max(st, 1)
        mark = '✓' if lp >= sp else '⚠️ 本地落后'
        if lp < sp:
            regress.append((name, lp, sp))
        print(f'   {name:<26s} 本地 {lh}/{lt} ({lp}%)   线上 {sh}/{st} ({sp}%)   {mark}')

    print('')
    if total_only_loc:
        print(f'   → 本地有 {total_only_loc} 项内容线上没有：需要把内容同步上去')
    if total_only_srv:
        print(f'   → 线上有 {total_only_srv} 项内容本地没有：本地落后，切勿用整库覆盖上线')
    if regress:
        print('   → 字段覆盖率本地更低：' + '；'.join(f'{n} 本地{a}% < 线上{b}%' for n, a, b in regress))
    if not total_only_loc and not total_only_srv and not regress:
        print('   ✅ 内容层面两端一致')
        return 0

    if args.strict and (total_only_srv or regress):
        print('   (--strict) 本地落后于线上，判定为失败')
        return 3
    return 1 if bad else 2


if __name__ == '__main__':
    sys.exit(main())
