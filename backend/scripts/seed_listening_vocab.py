"""
管道 A · 词书 → 听词听力题（listen_word）

从 vocab_books 的 type=word 词条，批量生成「听录音选单词」听力题。
干扰项刻意选同书内「编辑距离最近」的词（cat/cap/cup、ship/sheep 这类最小对立体），
以抬高难度评分器的“语音干扰度(C)”信号，让辨音更难的题自动落到更高难度档。

- 幂等来源：source='listening_vocab'；重跑先删本来源再插。
- 难度：入库前一律过 listening_difficulty.resolve_level() 自动打档。
- 挂听力知识点：listen_word → LST-QT-word + LST-SK-phonetics。

运行:
  cd backend
  python scripts/seed_listening_vocab.py                       # 默认 3 本词书，dry-run
  python scripts/seed_listening_vocab.py --books 颜色世界,动物王国,美食天地 --per-book 10
  python scripts/seed_listening_vocab.py --books ... --apply    # 写库
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import uuid
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from listening_difficulty import resolve_level  # noqa: E402

DB_PATH = "ai_learning.db"
SUBJECT = "EN"
SOURCE = "listening_vocab"
DEFAULT_BOOKS = "颜色世界,动物王国,美食天地"
KP_LINK = {"listen_word": ("LST-QT-word", "LST-SK-phonetics")}


def _ned(a, b):
    a, b = list(a), list(b)
    m, n = len(a), len(b)
    d = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        d[i][0] = i
    for j in range(n + 1):
        d[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    return d[m][n]


def load_book(cur, name):
    row = cur.execute(
        "SELECT id, name, difficulty, content_items FROM vocab_books WHERE name=?", (name,)
    ).fetchone()
    if not row:
        return None
    items = json.loads(row[3]) if isinstance(row[3], str) else (row[3] or [])
    words = []
    for it in items:
        if it.get("type") == "word" and it.get("text"):
            t = it["text"].strip()
            if re.fullmatch(r"[A-Za-z][A-Za-z'\-]*", t):  # 单字英文词，适合听词
                words.append({"text": t, "meaning": it.get("meaning", "")})
    return {"id": row[0], "name": row[1], "difficulty": row[2] or 1, "words": words}


def gen_listen_word(book, per_book):
    ws = book["words"]
    picked = ws[:per_book]
    out = []
    for i, w in enumerate(picked):
        target = w["text"]
        tl = target.lower()
        others = [x for x in ws if x["text"].lower() != tl]
        others.sort(key=lambda x: _ned(tl, x["text"].lower()))  # 最近邻优先 = 最小对立体干扰
        dis = [x["text"] for x in others[:3]]
        if len(dis) < 3:
            continue
        letters = "ABCD"
        pos = i % 4  # 正确项位置轮换，打散 A/B/C/D
        final = [None] * 4
        final[pos] = target
        k = 0
        for j in range(4):
            if final[j] is None:
                final[j] = dis[k]
                k += 1
        out.append({
            "sub_type": "listen_word",
            "question_type": "choice",
            "grade": min(book["difficulty"], 6),
            "text": "Listen and choose.（听录音，选出你听到的单词）",
            "audio": target,
            "options": {letters[j]: final[j] for j in range(4)},
            "correct": letters[pos],
            "explanation": f"“{target}”意为「{w['meaning'] or '—'}」。其余 {', '.join(dis)} 是本主题其它单词，注意辨音。",
            "_book": book,
        })
    return out


def _content(q):
    c = {
        "text": q["text"], "answer": q["correct"], "explanation": q["explanation"],
        "sub_type": q["sub_type"], "domain": "listening", "module": "listening",
        "grammar_topic_codes": [], "images": [], "audio_text": q["audio"], "audio_plays": 2,
        "vocab_book": q["_book"]["name"], "vocab_book_id": q["_book"]["id"],
    }
    if q.get("options"):
        c["options"] = q["options"]
    level, score = resolve_level(c, group_question_count=1, ability_codes=[KP_LINK[q["sub_type"]][1]])
    c["listening_level"] = level
    c["difficulty_score"] = score
    return c


def build(books, per_book):
    cur_books = []
    for b in books:
        bk = load_book(CUR, b)
        if not bk:
            print(f"⚠️  未找到词书：{b}")
            continue
        if len(bk["words"]) < 4:
            print(f"⚠️  词书《{b}》合格单词不足 4，跳过")
            continue
        print(f"  词书《{b}》难度{bk['difficulty']} 可用词 {len(bk['words'])}")
        cur_books.append(bk)
    items = []
    seen = set()
    for bk in cur_books:
        for q in gen_listen_word(bk, per_book):
            key = q["audio"].lower()
            if key in seen:
                continue
            seen.add(key)
            items.append(q)
    return items


def run(apply, books, per_book):
    global CUR
    conn = sqlite3.connect(DB_PATH)
    CUR = conn.cursor()
    kp_by_code = dict(CUR.execute("SELECT code, id FROM knowledge_points WHERE dimension='listening'").fetchall())
    if not kp_by_code:
        print("❌ 未找到听力知识点树，请先运行 seed_listening_kp.py --apply")
        sys.exit(1)
    teacher_id = (CUR.execute("SELECT id FROM users WHERE role='teacher' LIMIT 1").fetchone() or [None])[0]
    if not teacher_id:
        print("❌ 未找到教师用户")
        sys.exit(1)

    items = build(books, per_book)
    if not items:
        print("❌ 未生成任何题目，检查词书名")
        sys.exit(1)
    dist = Counter(_content(q)["listening_level"] for q in items)
    print(f"\n生成 {len(items)} 道听词题 | 难度分布(1/2/3): {dict(sorted(dist.items()))}")
    print("  样例(前 6)：")
    for q in items[:6]:
        c = _content(q)
        print(f"   [{c['listening_level']}档 S={c['difficulty_score']}] {q['audio']:>8} 答{q['correct']} {q['options']}")

    old = CUR.execute("SELECT COUNT(*) FROM questions WHERE source=?", (SOURCE,)).fetchone()[0]
    if old:
        print(f"\n历史 {SOURCE} 记录 {old} 条 → 将清除后重导")
    if not apply:
        print("\n[dry-run] 未写库。加 --apply 正式导入。")
        conn.close()
        return

    CUR.execute(
        "DELETE FROM question_knowledge_points WHERE question_id IN (SELECT id FROM questions WHERE source=?)",
        (SOURCE,))
    CUR.execute("DELETE FROM questions WHERE source=?", (SOURCE,))
    now = datetime.utcnow().isoformat()
    n_q = n_link = 0
    for q in items:
        qid = str(uuid.uuid4())
        content = _content(q)
        answer_col = {"correct": q["correct"], "explanation": q["explanation"]}
        CUR.execute(
            "INSERT INTO questions (id, subject, grade, question_type, difficulty, content, answer,"
            " created_by, created_at, updated_at, source, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,'active')",
            (qid, SUBJECT, q["grade"], q["question_type"], content["listening_level"],
             json.dumps(content, ensure_ascii=False), json.dumps(answer_col, ensure_ascii=False),
             teacher_id, now, now, SOURCE))
        n_q += 1
        for code in KP_LINK[q["sub_type"]]:
            kp_id = kp_by_code.get(code)
            if not kp_id:
                continue
            CUR.execute(
                "INSERT INTO question_knowledge_points (id, question_id, knowledge_point_id, is_primary, weight, created_at)"
                " VALUES (?,?,?,0,3,?)", (str(uuid.uuid4()), qid, kp_id, now))
            n_link += 1
    conn.commit()
    conn.close()
    print(f"✅ 已导入 {n_q} 道词书听词题（挂知识点 {n_link} 条，source={SOURCE}）")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    p.add_argument("--books", default=DEFAULT_BOOKS, help="逗号分隔的词书名")
    p.add_argument("--per-book", type=int, default=10, help="每本词书取多少词")
    a = p.parse_args()
    run(apply=a.apply, books=[x.strip() for x in a.books.split(",") if x.strip()], per_book=a.per_book)
