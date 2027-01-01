"""
对话叶子「单挂 PU、不进语法树」打样入库脚本 · 非语法域关联示范

背景：验证《设计规范》§六 双关联架构里**非语法域**那条路径——
  对话/词法/短语题只挂主关联 question_knowledge_points → knowledge_points(PU pattern)，
  content.grammar_topic_codes 故意留空（语法树里根本没有对话类节点，不能污染它）。

选用 PU pattern 知识点：EN-D34B9CD4（PU2·U2·Happy birthday! 生日快乐！）
本批 5 题覆盖对话域模板 D1/D2/D3/D4 + 1 道听力 F2（带 audio_text）：
  - 4 道普通 choice → 随手练可抽
  - 1 道听力 choice（audio_text 非空）→ 验证 practice.py 新加的听力排除逻辑端到端生效
  - grammar_topic_codes 全空 → 语法闯关 grammar.py 命中 0（非语法域本就不进语法树）

- source='template_generate'（与 sample_v2 区分）
- 幂等：apply 前按 knowledge_point_code 精确清除本批（含其 qkp 链），可反复重跑
- 只影响本批题，绝不动 sample_v2 / noun_02 打样 / 其它科目
- 备份：正式 apply 前请手动备份 ai_learning.db

运行:
  cd backend
  python scripts/seed_dialogue_demo.py            # dry-run 预览
  python scripts/seed_dialogue_demo.py --apply    # 写库
"""
import argparse
import json
import re
import sqlite3
import sys
import uuid
from datetime import datetime

DB_PATH = "ai_learning.db"
SUBJECT = "EN"
SOURCE = "template_generate"
GRAMMAR_CODE = None                    # 非语法域：不挂 grammar_topics
KP_CODE = "EN-D34B9CD4"                # 主关联：PU pattern 知识点 code
KP_MARK = "Happy birthday"             # 用于幂等清除时识别本批


def _opts(arr):
    obj = {}
    for item in arr or []:
        m = re.match(r"^([A-Z])[.、)\s]\s*(.*)$", item, re.S)
        if m:
            obj[m.group(1)] = m.group(2).strip()
        else:
            obj[item] = item
    return obj


# ── 5 道对话域打样题（源自 EN-D34B9CD4 的单元核心句型）──
QUESTIONS = [
    # D1 situation_response 情景应答
    {"sub_type": "situation_response", "domain": "dialogue", "grade": 3, "difficulty": 1,
     "question_type": "choice",
     "content": {"text": "Choose the best answer.（选出最恰当的一句）\nYour friend has a birthday party. What do you say to her?",
                 "options": ["A. Good morning!", "B. Happy birthday!", "C. See you later!", "D. How are you?"]},
     "answer": {"correct": "B", "explanation": "朋友过生日应说祝福语 Happy birthday!（生日快乐）。A 是早上问候，C 是道别，D 是问候近况，都不合生日场景。"}},
    # D2 dialogue_completion 补全对话
    {"sub_type": "dialogue_completion", "domain": "dialogue", "grade": 3, "difficulty": 2,
     "question_type": "choice",
     "content": {"text": "Choose the best answer to complete the dialogue.（补全对话）\n— Happy birthday! Here's a present for you.\n— ______",
                 "options": ["A. You're welcome.", "B. Thank you!", "C. I'm sorry.", "D. Goodbye."]},
     "answer": {"correct": "B", "explanation": "收到别人的祝福和礼物，应说 Thank you!（谢谢）。A「You're welcome」是用来回应感谢的，不能主动说。"}},
    # D3 qa_match 问答配对
    {"sub_type": "qa_match", "domain": "dialogue", "grade": 3, "difficulty": 2,
     "question_type": "choice",
     "content": {"text": "Choose the best response.（选出最佳应答）\nWhat do you do before you blow out the candles?",
                 "options": ["A. Make a wish.", "B. Open the door.", "C. Sing a goodbye song.", "D. Turn off the lights."]},
     "answer": {"correct": "A", "explanation": "吹蜡烛（blow out the candles）之前要先许愿 Make a wish.，这是本单元核心句型的固定顺序。"}},
    # D4 next_sentence 上句选下句
    {"sub_type": "next_sentence", "domain": "dialogue", "grade": 4, "difficulty": 2,
     "question_type": "choice",
     "content": {"text": "Choose the best next sentence.（选出最合适的下一句）\nBlow out the candles! Now ______",
                 "options": ["A. make your wish.", "B. open your presents!", "C. say goodbye.", "D. fried the onions."]},
     "answer": {"correct": "B", "explanation": "许愿、吹蜡烛之后的自然顺序是拆礼物 Open your presents!（打开你的礼物）。许愿在吹蜡烛之前，A 顺序颠倒。"}},
    # F2 listen_response 听句选应答（带 audio_text，验证随手练听力排除）
    {"sub_type": "listen_response", "domain": "listening", "grade": 3, "difficulty": 2,
     "question_type": "choice",
     "content": {"text": "Listen and choose the best response.（听录音，选出最恰当的应答）",
                 "audio_text": "Happy birthday, Tom! Make a wish.", "audio_plays": 2},
     "answer": {"correct": "A", "explanation": "听到别人的生日祝福和「许愿」提示，应回应 Thank you!。本题需先听录音再作答。"}},
]


def _build_content(q):
    raw = q["content"]
    content = {
        "text": raw["text"],
        "answer": q["answer"]["correct"],
        "explanation": q["answer"]["explanation"],
        "sub_type": q["sub_type"],
        "domain": q["domain"],
        "grammar_topic_codes": GRAMMAR_CODE or [],   # 非语法域：留空
        "knowledge_point_code": KP_CODE,              # 主关联（PU code）
        "images": raw.get("images", []),
        "module": "dialogue",                          # 属于情景对话模块（含听力考察题，不入听力模块）
    }
    if raw.get("options"):
        content["options"] = _opts(raw["options"])
    if raw.get("audio_text"):
        content["audio_text"] = raw["audio_text"]
        content["audio_plays"] = raw.get("audio_plays", 2)
    return content


def _resolve(cur):
    row = cur.execute("SELECT id FROM users WHERE role IN ('teacher','admin','superadmin') LIMIT 1").fetchone()
    teacher_id = row[0] if row else None
    row = cur.execute("SELECT id FROM knowledge_points WHERE code=?", (KP_CODE,)).fetchone()
    kp_id = row[0] if row else None
    return teacher_id, kp_id


def _purge(cur):
    """幂等：删除本批（source=template_generate 且 content 记录 KP_CODE 且带 Happy birthday 素材）及 qkp 链"""
    ids = [r[0] for r in cur.execute(
        "SELECT id FROM questions WHERE source=? AND content LIKE ?", (SOURCE, f'%{KP_CODE}%')
    ).fetchall()]
    if not ids:
        return 0
    ph = ",".join("?" * len(ids))
    cur.execute(f"DELETE FROM question_knowledge_points WHERE question_id IN ({ph})", ids)
    cur.execute(f"DELETE FROM questions WHERE id IN ({ph})", ids)
    return len(ids)


def run(apply: bool):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    teacher_id, kp_id = _resolve(cur)
    if not teacher_id:
        print("❌ 未找到教师用户（created_by 非空约束）"); sys.exit(1)
    if not kp_id:
        print(f"❌ 未找到主关联知识点 code={KP_CODE}"); sys.exit(1)

    by_qt, n_audio = {}, 0
    for q in QUESTIONS:
        by_qt[q["question_type"]] = by_qt.get(q["question_type"], 0) + 1
        if q["content"].get("audio_text"):
            n_audio += 1
    print(f"本批 {len(QUESTIONS)} 题 | 按题型 {by_qt} | 含听力(audio_text) {n_audio} 道")
    print(f"主关联 knowledge_point: {KP_CODE} → id={kp_id}")
    print(f"辅关联 grammar_topic  : (空，非语法域)")

    if apply:
        old = _purge(cur)
        print(f"已清除历史 {KP_CODE} 本批记录: {old} 条")
    else:
        old = cur.execute("SELECT COUNT(*) FROM questions WHERE source=? AND content LIKE ?",
                          (SOURCE, f'%{KP_CODE}%')).fetchone()[0]
        print(f"将清除历史 {KP_CODE} 本批记录: {old} 条")
        print("\n[dry-run] 未写库。加 --apply 正式导入。")
        conn.close(); return

    now = datetime.utcnow().isoformat()
    n_q = n_link = 0
    for q in QUESTIONS:
        qid = str(uuid.uuid4())
        content = _build_content(q)
        answer_col = {"correct": q["answer"]["correct"], "explanation": q["answer"]["explanation"]}
        cur.execute("""
            INSERT INTO questions (id, subject, grade, question_type, difficulty, content, answer,
                                   created_by, created_at, updated_at, source, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
        """, (qid, SUBJECT, q["grade"], q["question_type"], q["difficulty"],
              json.dumps(content, ensure_ascii=False), json.dumps(answer_col, ensure_ascii=False),
              teacher_id, now, now, SOURCE))
        n_q += 1
        cur.execute("""
            INSERT INTO question_knowledge_points (id, question_id, knowledge_point_id, is_primary, weight, created_at)
            VALUES (?, ?, ?, 1, 5, ?)
        """, (str(uuid.uuid4()), qid, kp_id, now))
        n_link += 1

    conn.commit()
    conn.close()
    print(f"✅ 导入 {n_q} 题 + 建立 {n_link} 条 question_knowledge_points 主关联（source={SOURCE}）")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    args = parser.parse_args()
    run(apply=args.apply)
