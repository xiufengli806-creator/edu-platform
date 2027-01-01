#!/usr/bin/env python3
"""把线上库领先的内容回拉到本地开发库（只补不覆盖，默认 dry-run）

背景：两库题目 ID 存在大面积分叉（同内容不同 UUID），按行数比对看不出真实差异，
必须按「内容指纹」找出线上独有的题；词表 content_items 则是本地覆盖率落后。

拉取范围（可在 --fields 调整）：
  questions                 线上有、本地按内容指纹没有的题（保留线上原 ID，便于双向对账）
  question_knowledge_points 上述题的知识点关联（知识点本地不存在则跳过该行）
  question_tags             上述题的题-知识点标签
  phrases                   词表 content_items 里本地缺失的短语（只补空，不覆盖已有值）

明确不拉：phonics / memory_tip / pos_info / word_family / confusion_pairs
  —— 线上这几个字段是旧 AI 批量流程产物（把音节切分套在短语条目上等级别的病灶），
  本地正在按「对话产出 → 人工确认 → 入库」的新流程重建，拉过来会污染开发库。

用法:
  python3 backend/scripts/pull_from_server_db.py --srv tmp/edu_pull.db
  python3 backend/scripts/pull_from_server_db.py --srv tmp/edu_pull.db --apply
"""
import argparse
import json
import os
import sqlite3
import sys
from datetime import datetime

DEFAULT_LOCAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'ai_learning.db')
QUESTION_COLS = ['id', 'subject', 'grade', 'question_type', 'difficulty', 'content', 'answer',
                 'analysis', 'source', 'created_by', 'created_at', 'updated_at', 'status', 'disabled_reason']
# 关联表必须带上 id（VARCHAR 主键 NOT NULL）与全部业各列，否则 INSERT OR IGNORE 会静默吞行
def cols_of(cur, schema, table):
    return [c[1] for c in cur.execute(f'pragma {schema}.table_info({table})')]
VOCAB_FIELDS = ('phrases', 'phonics', 'memory_tip', 'pos_info', 'example', 'phonetic',
                'word_family', 'confusion_pairs')


def fingerprint(qt, content, answer):
    """内容指纹：题型 + 题干 + 答案（与 scripts/data_fingerprint.py 同口径）"""
    try:
        text = (json.loads(content or '{}').get('text') or '').strip()
    except Exception:
        text = ''
    return (qt, text, (answer or '').strip())


def loads(raw):
    try:
        return json.loads(raw) if isinstance(raw, str) else (raw or [])
    except Exception:
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--local', default=DEFAULT_LOCAL)
    ap.add_argument('--srv', required=True, help='线上库快照路径（先 .backup + scp 取回）')
    ap.add_argument('--fields', default='phrases',
                    help=f'词表要补的字段，逗号分隔，可选 {",".join(VOCAB_FIELDS)}')
    ap.add_argument('--apply', action='store_true', help='真正写入，缺省只做 dry-run')
    args = ap.parse_args()

    fields = [f.strip() for f in args.fields.split(',') if f.strip()]
    bad = [f for f in fields if f not in VOCAB_FIELDS]
    if bad:
        sys.exit(f'不支持的词表字段: {bad}，可选 {VOCAB_FIELDS}')

    if not os.path.exists(args.srv):
        sys.exit(f'快照不存在: {args.srv}')

    # 两边都以只读方式打开快照，避免把 attach 的路径当新库文件创建
    loc = sqlite3.connect(f'file:{os.path.abspath(args.local)}?mode=rw', uri=True)
    loc.execute('attach database ? as srv', (f'file:{os.path.abspath(args.srv)}?mode=ro',))
    cur = loc.cursor()

    # ---------- 1) 找出线上独有的题（内容指纹） ----------
    local_fp_by_id = {r[0]: fingerprint(r[1], r[2], r[3]) for r in cur.execute(
        'select id, question_type, content, answer from main.questions')}
    local_fp = set(local_fp_by_id.values())
    local_qids = set(local_fp_by_id)
    srv_qs = cur.execute('select %s from srv.questions' % ','.join(QUESTION_COLS)).fetchall()
    new_qs = [r for r in srv_qs if fingerprint(r[3], r[5], r[6]) not in local_fp]
    collide = [r for r in new_qs if r[0] in local_qids]
    new_qs = [r for r in new_qs if r[0] not in {c[0] for c in collide}]
    print(f'[1] 线上独有题（内容指纹）候选 {len(new_qs) + len(collide)} 道，'
          f'其中 ID 撞本地已有题（跳过）{len(collide)} → 实际待插 {len(new_qs)} 道')

    # ---------- 2) 关联表 ----------
    local_kps = {r[0] for r in cur.execute('select id from main.knowledge_points')}
    linked = {r[0] for r in cur.execute('select distinct question_id from main.question_knowledge_points')}
    srv_linked = {r[0] for r in cur.execute('select distinct question_id from srv.question_knowledge_points')}
    srv_tagged = {r[0] for r in cur.execute('select distinct question_id from srv.question_tags')}
    # 目标题：本轮新插的题 + 题体已在本地、本地无关联但线上有关联的题（上次插入失败的补偿场景）
    target_ids = {r[0] for r in new_qs}
    retried = {r[0] for r in srv_qs
               if r[0] in local_qids and fingerprint(r[3], r[5], r[6]) == local_fp_by_id[r[0]]
               and r[0] not in linked and (r[0] in srv_linked or r[0] in srv_tagged)}
    target_ids |= retried
    ph = ','.join('?' * len(target_ids)) or "NULL"
    ids = list(target_ids)

    qkp_cols = cols_of(cur, 'main', 'question_knowledge_points')
    have_qkp_ids = {r[0] for r in cur.execute('select id from main.question_knowledge_points')}
    qkp_all = cur.execute(
        f'select {",".join(qkp_cols)} from srv.question_knowledge_points where question_id in ({ph})', ids).fetchall()
    drop_kp = len([r for r in qkp_all if r[qkp_cols.index('knowledge_point_id')] not in local_kps])
    drop_id = len([r for r in qkp_all
                   if r[qkp_cols.index('knowledge_point_id')] in local_kps
                   and r[0] in have_qkp_ids])
    qkp_rows = [r for r in qkp_all
                if r[qkp_cols.index('knowledge_point_id')] in local_kps and r[0] not in have_qkp_ids]

    tag_cols = cols_of(cur, 'main', 'question_tags')
    have_tag_ids = {r[0] for r in cur.execute('select id from main.question_tags')}
    tag_all = cur.execute(
        f'select {",".join(tag_cols)} from srv.question_tags where question_id in ({ph})', ids).fetchall()
    tag_rows = [r for r in tag_all
                if r[tag_cols.index('knowledge_point_id')] in local_kps and r[0] not in have_tag_ids]
    print(f'[2] 待处理题 {len(target_ids)} 道（其中补偿重关联 {len(retried - {r[0] for r in new_qs})} 道）')
    print(f'    question_knowledge_points 待插 {len(qkp_rows)} 行（知识点本地无 {drop_kp}，本地已有同 id {drop_id}）')
    print(f'    question_tags           待插 {len(tag_rows)} 行')

    # ---------- 3) 词表字段（只补空） ----------
    merge_plan = []      # (kp_id, 新 content_items json, 各字段补入数)
    stat = {f: 0 for f in fields}
    skipped_len = conflict = 0
    kp_rows = cur.execute(
        "select id from srv.knowledge_points where subject='EN' and dimension='vocabulary' "
        'and content_items is not null order by id').fetchall()
    for (kid,) in kp_rows:
        if kid not in local_kps:
            skipped_len += 1
            continue
        s_raw = cur.execute('select content_items from srv.knowledge_points where id=?', (kid,)).fetchone()[0]
        l_row = cur.execute('select content_items from main.knowledge_points where id=?', (kid,)).fetchone()
        l_raw = l_row[0]
        s_items, l_items = loads(s_raw), loads(l_raw)
        if not isinstance(s_items, list) or not isinstance(l_items, list):
            skipped_len += 1
            continue
        if len(s_items) != len(l_items):
            skipped_len += 1          # 条目数不同，按 index 对齐不安全，整体跳过
            continue
        changed = 0
        for i, sit in enumerate(s_items):
            if not isinstance(sit, dict) or not isinstance(l_items[i], dict):
                continue
            for f in fields:
                if sit.get(f) and not l_items[i].get(f):
                    l_items[i][f] = sit[f]
                    stat[f] += 1
                    changed += 1
                elif sit.get(f) and l_items[i].get(f) and sit[f] != l_items[i][f]:
                    conflict += 1     # 两端都有且不同 → 保留本地
        if changed:
            merge_plan.append((kid, json.dumps(l_items, ensure_ascii=False), changed))
    print(f'[3] 词表待补字段 {fields}：共 {sum(stat.values())} 处，分布在 {len(merge_plan)} 个知识点')
    for f in fields:
        print(f'      {f:10s} 补入 {stat[f]} 条')
    print(f'    两端都有但值不同（保留本地，不覆盖）: {conflict} 处 | 跳过（知识点本地无/条目数不一致）: {skipped_len} 个知识点')

    if not args.apply:
        print('\ndry-run 结束，未写入任何数据。确认无误后加 --apply')
        return

    # ---------- 4) 写入 ----------
    cols = ','.join(QUESTION_COLS)
    ph2 = ','.join('?' * len(QUESTION_COLS))
    cur.executemany(f'insert or ignore into main.questions ({cols}) values ({ph2})', new_qs)
    cur.executemany(f'insert into main.question_knowledge_points ({",".join(qkp_cols)}) '
                    f'values ({",".join("?" * len(qkp_cols))})', qkp_rows)
    cur.executemany(f'insert into main.question_tags ({",".join(tag_cols)}) '
                    f'values ({",".join("?" * len(tag_cols))})', tag_rows)
    now = datetime.now().isoformat()
    for kid, payload, _ in merge_plan:
        cur.execute('update main.knowledge_points set content_items = ?, updated_at = ? where id = ?',
                    (payload, now, kid))
    loc.commit()

    # ---------- 5) 写完回查（上一版就是靠这一步才发现关联表被静默丢弃） ----------
    got_qkp = cur.execute(f'select count(*) from main.question_knowledge_points where question_id in ({ph})',
                          ids).fetchone()[0]
    got_tag = cur.execute(f'select count(*) from main.question_tags where question_id in ({ph})', ids).fetchone()[0]
    print(f'\n已写入：questions +{len(new_qs)}，question_knowledge_points +{len(qkp_rows)}，'
          f'question_tags +{len(tag_rows)}，词表知识点更新 {len(merge_plan)} 个')
    print(f'回查：目标题在本地已有关联 {got_qkp} 行（期望 ≥{len(qkp_rows)}）| 标签 {got_tag} 行（期望 ≥{len(tag_rows)}）')
    if got_qkp < len(qkp_rows) or got_tag < len(tag_rows):
        print('❌ 回查不达期望，关联表可能被约束拒写，请检查上面两表列定义')
    print('本地题目总数:', cur.execute('select count(*) from main.questions').fetchone()[0])
    print('本地词表 phrases 覆盖:',
          cur.execute("select count(*) from main.knowledge_points where subject='EN' "
                      "and dimension='vocabulary' and content_items like '%\"phrases\"%'").fetchone()[0], '个知识点含该键')


if __name__ == '__main__':
    main()
