"""
英语听力模块 · 存量题目物理迁移打标 + 难度重算

做三件事（幂等，可反复重跑）：
1. content 增加 module 字段：
   - source='sample_v2' 且 domain='listening' 的题 → module='listening'（划入新听力模块）
   - source='template_generate'（情景对话考察题）→ module='dialogue'（显式留在对话模块）
2. 为 module='listening' 的题挂听力知识点辅关联（question_knowledge_points, is_primary=0）：
   - 题型轴：按 sub_type 映射 LST-QT-*
   - 能力轴：按 sub_type 映射 LST-SK-*；含标题/主旨关键词的追加「推断主旨」
   原有主关联（PU 语法/对话 KP）全部保留，溯源不破。
3. 用共享评分器 listening_difficulty 对全库 module='listening' 题重算难度：
   content.listening_level(1/2/3) + content.difficulty_score（四维加权，机器为主，difficulty_manual 可覆盖）。

前置：先运行 seed_listening_kp.py --apply 建立听力知识点树。

运行:
  cd backend
  python scripts/migrate_listening_module.py            # dry-run
  python scripts/migrate_listening_module.py --apply    # 写库（自动备份 db）
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import uuid
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from listening_difficulty import resolve_level  # noqa: E402  共享难度评分器

DB_PATH = "ai_learning.db"

# sub_type -> 题型节点 code
QT_MAP = {
    "listen_word": "LST-QT-word",
    "listen_response": "LST-QT-sentence",
    "listen_judge": "LST-QT-sentence",
    "listen_passage": "LST-QT-passage",
    "listen_passage_multi": "LST-QT-passage",
    "listen_dialogue": "LST-QT-dialogue",
}
# sub_type -> 能力节点 code
SK_MAP = {
    "listen_word": "LST-SK-phonetics",
    "listen_response": "LST-SK-response",
    "listen_judge": "LST-SK-detail",
    "listen_passage": "LST-SK-detail",
    "listen_passage_multi": "LST-SK-detail",
    "listen_dialogue": "LST-SK-detail",
}
MAIN_IDEA_HINTS = ("title", "mainly", "main idea", "best title", "最好的标题", "主旨", "标题")


def _link_codes(sub_type, text):
    """返回一道听力题应挂的 KP code 列表（题型 + 能力 [+ 主旨]）"""
    codes = []
    qt = QT_MAP.get(sub_type)
    if qt:
        codes.append(qt)
    sk = SK_MAP.get(sub_type)
    if sk:
        codes.append(sk)
    low = (text or "").lower()
    if any(h in low for h in MAIN_IDEA_HINTS) and "LST-SK-infer" not in codes:
        codes.append("LST-SK-infer")
    return codes


def recompute_levels(cur, now, apply=False):
    """对全库 module='listening' 的题按四维评分器重算难度，返回 (before, after, changed)。"""
    rows = cur.execute(
        "SELECT id, content FROM questions "
        "WHERE json_extract(content,'$.module')='listening' "
        "AND json_extract(content,'$.audio_text') IS NOT NULL"
    ).fetchall()
    parsed = {}
    gsize = Counter()
    for qid, cs in rows:
        try:
            d = json.loads(cs)
        except Exception:
            continue
        parsed[qid] = d
        gid = d.get("group_id")
        if gid:
            gsize[gid] += 1

    before = Counter(d.get("listening_level") for d in parsed.values())
    updates = []
    for qid, d in parsed.items():
        ability = [x for x in _link_codes(d.get("sub_type", ""), d.get("text", "")) if x.startswith("LST-SK")]
        qn = gsize.get(d.get("group_id"), 1) if d.get("group_id") else 1
        level, score = resolve_level(d, group_question_count=qn, ability_codes=ability)
        if d.get("listening_level") != level or d.get("difficulty_score") != score:
            d["listening_level"] = level
            d["difficulty_score"] = score
            updates.append((json.dumps(d, ensure_ascii=False), now, qid))
    after = Counter(d.get("listening_level") for d in parsed.values())

    if apply and updates:
        cur.executemany("UPDATE questions SET content=?, updated_at=? WHERE id=?", updates)
        cur.connection.commit()
    return before, after, len(updates)


def run(apply: bool):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    now = datetime.utcnow().isoformat()

    # code -> kp_id（听力树须已建）
    cur.execute("SELECT code, id FROM knowledge_points WHERE dimension='listening'")
    kp_by_code = dict(cur.fetchall())
    if not kp_by_code:
        print("❌ 未找到听力知识点树，请先运行 seed_listening_kp.py --apply")
        sys.exit(1)

    # ---------- 1. 标记 listening 模块（sample_v2 且 domain=listening） ----------
    cur.execute("""
        SELECT id, content FROM questions
        WHERE source='sample_v2' AND json_extract(content,'$.domain')='listening'
    """)
    listening_rows = cur.fetchall()

    # ---------- 2. 标记 dialogue 模块（仅带音频的情景对话考察题，不含纯语法题） ----------
    cur.execute("""
        SELECT id, content FROM questions
        WHERE source='template_generate' AND json_extract(content,'$.audio_text') IS NOT NULL
    """)
    dialogue_rows = cur.fetchall()

    n_link_new = 0
    n_link_skip = 0
    listen_updates = []
    link_inserts = []
    for qid, content_str in listening_rows:
        try:
            content = json.loads(content_str)
        except Exception:
            continue
        content["module"] = "listening"
        listen_updates.append((json.dumps(content, ensure_ascii=False), now, qid))
        sub = content.get("sub_type", "")
        for code in _link_codes(sub, content.get("text", "")):
            kp_id = kp_by_code.get(code)
            if not kp_id:
                continue
            cur.execute(
                "SELECT 1 FROM question_knowledge_points WHERE question_id=? AND knowledge_point_id=?",
                (qid, kp_id),
            )
            if cur.fetchone():
                n_link_skip += 1
                continue
            link_inserts.append((str(uuid.uuid4()), qid, kp_id, 0, 3, now))
            n_link_new += 1

    dialogue_updates = []
    for qid, content_str in dialogue_rows:
        try:
            content = json.loads(content_str)
        except Exception:
            continue
        if content.get("module") == "dialogue":
            continue
        content["module"] = "dialogue"
        dialogue_updates.append((json.dumps(content, ensure_ascii=False), now, qid))

    print(f"listening 标记: {len(listen_updates)} 题（新增辅关联 {n_link_new}，已存在跳过 {n_link_skip}）")
    print(f"dialogue  标记: {len(dialogue_updates)} 题")

    if not apply:
        b, a, chg = recompute_levels(cur, now, apply=False)
        print(f"难度重算(dry-run): 将变更 {chg} 题 | 现 {dict(sorted(b.items(), key=lambda kv:(kv[0] is None, kv[0])))} → 新 {dict(sorted(a.items(), key=lambda kv:(kv[0] is None, kv[0])))}")
        print("\n[dry-run] 未写库。加 --apply 正式迁移。")
        conn.close()
        return

    # 备份
    bak = f"{DB_PATH}.bak_listening_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
    conn.close()
    shutil.copy2(DB_PATH, bak)
    print(f"已备份数据库 → {bak}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.executemany("UPDATE questions SET content=?, updated_at=? WHERE id=?", listen_updates)
    cur.executemany("UPDATE questions SET content=?, updated_at=? WHERE id=?", dialogue_updates)
    cur.executemany(
        "INSERT INTO question_knowledge_points (id, question_id, knowledge_point_id, is_primary, weight, created_at) "
        "VALUES (?,?,?,?,?,?)",
        link_inserts,
    )
    conn.commit()

    # ---------- 3. 全库听力题难度重算（四维，机器为主） ----------
    b, a, chg = recompute_levels(cur, now, apply=True)
    print(f"难度重算: 变更 {chg} 题 | 旧档 {dict(sorted(b.items(), key=lambda kv:(kv[0] is None, kv[0])))} → 新档 {dict(sorted(a.items(), key=lambda kv:(kv[0] is None, kv[0])))}")

    # ---------- 断言校验 ----------
    n_listen = cur.execute(
        "SELECT COUNT(*) FROM questions WHERE json_extract(content,'$.module')='listening'"
    ).fetchone()[0]
    n_dlg = cur.execute(
        "SELECT COUNT(*) FROM questions WHERE json_extract(content,'$.module')='dialogue'"
    ).fetchone()[0]
    n_null = cur.execute(
        "SELECT COUNT(*) FROM questions WHERE subject='EN' AND json_extract(content,'$.audio_text') IS NOT NULL "
        "AND json_extract(content,'$.module') IS NULL"
    ).fetchone()[0]
    n_nolevel = cur.execute(
        "SELECT COUNT(*) FROM questions WHERE json_extract(content,'$.module')='listening' "
        "AND json_extract(content,'$.audio_text') IS NOT NULL "
        "AND json_extract(content,'$.listening_level') IS NULL"
    ).fetchone()[0]
    conn.close()

    print(f"✅ 迁移完成 | module=listening {n_listen} | module=dialogue {n_dlg} | 漏标(audio非空且module空) {n_null} | 缺难度 {n_nolevel}")
    if n_null:
        print("⚠️  存在漏标题，请核查上表 source")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    args = parser.parse_args()
    run(apply=args.apply)
