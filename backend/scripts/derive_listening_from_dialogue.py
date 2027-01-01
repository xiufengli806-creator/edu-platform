"""
管道 B1 · 复用派生：情景对话考察题 → 听力题

库里 93 道 module='dialogue' 的题本质就是听力（sub_type=listen_response/listen_dialogue，
带 audio_text，且多数挂 dialogue_topic_codes 场景码）。本脚本按场景打散挑选其中若干道，
**复制一份改标 module='listening'** 落入听力模块，保留 dialogue_topic_codes 作场景溯源；
原对话模块数据不动，互不影响。

- 幂等来源：source='listening_from_dialogue'；重跑先删本来源再插。
- 难度：复制后一律过 resolve_level() 重算（listen_response→应答2 / listen_dialogue→细节3）。
- 挂听力知识点：按 sub_type 映射 LST-QT-* + LST-SK-*。

运行:
  cd backend
  python scripts/derive_listening_from_dialogue.py                # dry-run（默认选 10 道，按场景打散）
  python scripts/derive_listening_from_dialogue.py --count 12
  python scripts/derive_listening_from_dialogue.py --count 12 --apply
"""
import argparse
import json
import os
import sqlite3
import sys
import uuid
from collections import defaultdict, Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from listening_difficulty import resolve_level  # noqa: E402

DB_PATH = "ai_learning.db"
SUBJECT = "EN"
SOURCE = "listening_from_dialogue"
KP_LINK = {
    "listen_response": ("LST-QT-sentence", "LST-SK-response"),
    "listen_dialogue": ("LST-QT-dialogue", "LST-SK-detail"),
}


def pick(cur, count):
    rows = cur.execute(
        "SELECT id, question_type, grade, content FROM questions "
        "WHERE subject='EN' AND json_extract(content,'$.module')='dialogue' "
        "AND json_extract(content,'$.audio_text') IS NOT NULL "
        "AND json_extract(content,'$.sub_type') IN ('listen_response','listen_dialogue') "
        "AND (status IS NULL OR status!='disabled')"
    ).fetchall()
    # 按 (场景 × 子类型) 分桶后 round-robin，保证 response(基础)/dialogue(挑战) 均衡，
    # 避免某一子类型因排在各桶首位而被整批抽走。
    by_bucket = defaultdict(list)
    for r in rows:
        d = json.loads(r[3])
        topic = (d.get("dialogue_topic_codes") or ["(无)"])[0]
        by_bucket[(topic, d.get("sub_type"))].append(r)
    buckets = sorted(by_bucket)
    chosen, idx = [], 0
    while len(chosen) < count and any(by_bucket[b] for b in buckets):
        b = buckets[idx % len(buckets)]
        if by_bucket[b]:
            chosen.append(by_bucket[b].pop(0))
        idx += 1
    return chosen[:count]


def build_content(old):
    c = dict(old)
    c["domain"] = "listening"
    c["module"] = "listening"
    c["derived_from"] = "dialogue"
    ability = [KP_LINK[old.get("sub_type", "")][1]] if old.get("sub_type") in KP_LINK else []
    level, score = resolve_level(c, group_question_count=1, ability_codes=ability)
    c["listening_level"] = level
    c["difficulty_score"] = score
    return c


def run(apply, count):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    kp_by_code = dict(cur.execute("SELECT code, id FROM knowledge_points WHERE dimension='listening'").fetchall())
    if not kp_by_code:
        print("❌ 未找到听力知识点树，请先运行 seed_listening_kp.py --apply")
        sys.exit(1)
    teacher_id = (cur.execute("SELECT id FROM users WHERE role='teacher' LIMIT 1").fetchone() or [None])[0]
    if not teacher_id:
        print("❌ 未找到教师用户")
        sys.exit(1)

    chosen = pick(cur, count)
    dist = Counter(build_content(json.loads(r[3]))["listening_level"] for r in chosen)
    print(f"选中 {len(chosen)} 道对话题派生 | 难度分布(1/2/3): {dict(sorted(dist.items()))}")
    for r in chosen[:8]:
        c = build_content(json.loads(r[3]))
        print(f"   [{c['listening_level']}档] {c.get('sub_type'):16} 场景={ (c.get('dialogue_topic_codes') or ['-'])[0]:12} {(c.get('audio_text') or '')[:34]!r}")

    old = cur.execute("SELECT COUNT(*) FROM questions WHERE source=?", (SOURCE,)).fetchone()[0]
    if old:
        print(f"\n历史 {SOURCE} 记录 {old} 条 → 将清除后重导")
    if not apply:
        print("\n[dry-run] 未写库。加 --apply 正式导入。")
        conn.close()
        return

    cur.execute(
        "DELETE FROM question_knowledge_points WHERE question_id IN (SELECT id FROM questions WHERE source=?)", (SOURCE,))
    cur.execute("DELETE FROM questions WHERE source=?", (SOURCE,))
    now = datetime.utcnow().isoformat()
    n_q = n_link = 0
    for _id, qt, grade, content_str in chosen:
        old = json.loads(content_str)
        content = build_content(old)
        qid = str(uuid.uuid4())
        answer_col = {"correct": content.get("answer"), "explanation": content.get("explanation")}
        cur.execute(
            "INSERT INTO questions (id, subject, grade, question_type, difficulty, content, answer,"
            " created_by, created_at, updated_at, source, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,'active')",
            (qid, SUBJECT, content.get("grade") or grade or 1, qt, content["listening_level"],
             json.dumps(content, ensure_ascii=False), json.dumps(answer_col, ensure_ascii=False),
             teacher_id, now, now, SOURCE))
        n_q += 1
        codes = KP_LINK.get(content.get("sub_type"))
        if codes:
            for code in codes:
                kp_id = kp_by_code.get(code)
                if not kp_id:
                    continue
                cur.execute(
                    "INSERT INTO question_knowledge_points (id, question_id, knowledge_point_id, is_primary, weight, created_at)"
                    " VALUES (?,?,?,0,3,?)", (str(uuid.uuid4()), qid, kp_id, now))
                n_link += 1
    conn.commit()
    conn.close()
    print(f"✅ 已派生导入 {n_q} 道听力题（挂知识点 {n_link} 条，source={SOURCE}）")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    p.add_argument("--count", type=int, default=10, help="派生题数（按场景打散）")
    a = p.parse_args()
    run(apply=a.apply, count=a.count)
