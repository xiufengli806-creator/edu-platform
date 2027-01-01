"""
管道 B2 · 缺口场景 → 中等小对话听力题（补「进阶」对话代表 + 场景覆盖）

背景：听力子类型难度双峰——listen_response 全落基础、listen_dialogue 几乎全落挑战，
进阶档(2)里对话题型极薄(仅 6 题)。四维评分器里 A 信息量随「行数」每行 +1，故只有
2 行、约 10 词、现在时的极短小对话才稳落进阶；3-4 行则直落挑战。本管道据此人工撰写
受控小对话，覆盖此前短文未及的日常缺口场景（打电话/餐厅点餐/问路/看病/问时间/商店购物…）：
  - 超短(2 行)小对话 + 2 细节问 → 落进阶(2)，挂 LST-QT-dialogue + LST-SK-detail
  - 稍长(3-4 行)对话 + 细节问(+1 推断问) → 落挑战(3)，推断问额外挂 LST-SK-infer
  - 同 group_id 共享音频，入库前一律过 resolve_level(group_question_count=组内题数) 自动打档

- 幂等来源：source='listening_dialogue_b2'；重跑先删本来源再插。
- 与管道 C(seed_listening_passage) 互补：C 补短文/主旨，B2 补对话/场景。

运行:
  cd backend
  python scripts/seed_listening_dialogue.py            # dry-run，打印每题档位/能力
  python scripts/seed_listening_dialogue.py --apply    # 写库
"""
import argparse
import json
import os
import sqlite3
import sys
import uuid
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from listening_difficulty import resolve_level  # noqa: E402

DB_PATH = "ai_learning.db"
SUBJECT = "EN"
SOURCE = "listening_dialogue_b2"
QT_CODE = "LST-QT-dialogue"
SK_DETAIL = "LST-SK-detail"
SK_INFER = "LST-SK-infer"
MAIN_IDEA_HINTS = ("mainly", "main idea", "about", "probably", "best title", "主旨", "关于", "推断", "most likely")

# ===== 事实源：受控小对话。audio 为多行 "A:…\nB:…"；每题 options 文本列表、answer 为正确项下标 =====
# infer=True 显式标推断题；否则题干含关键词也自动判推断。explain=答错解析。
DIALOGUES = [
    # ---------- 超短 2 行小对话（2 细节问 → 进阶；补缺口场景）----------
    {"grade": 4, "scene": "phone_call", "grammar": ["present_simple"],
     "audio": "Mum: Where is your schoolbag, Tom?\nTom: It's on the sofa, next to the chair.",
     "qs": [
         {"text": "Where is Tom's schoolbag?", "options": ["On the sofa", "Under the bed", "At school", "In the fridge"], "answer": 0, "explain": "Tom 说 It's on the sofa（在沙发上）。"},
         {"text": "Who is talking to Tom?", "options": ["His mum", "His dad", "His teacher", "His friend"], "answer": 0, "explain": "说话人标注是 Mum，即他妈妈。"},
     ]},
    {"grade": 4, "scene": "restaurant", "grammar": ["present_simple"],
     "audio": "Waiter: What do you want to eat?\nAnn: I want some noodles, please.",
     "qs": [
         {"text": "What does Ann want to eat?", "options": ["Some noodles", "A sandwich", "An egg", "Some rice"], "answer": 0, "explain": "Ann 说 I want some noodles。"},
         {"text": "Who is Ann talking to?", "options": ["A waiter", "A driver", "A teacher", "A doctor"], "answer": 0, "explain": "对方标注是 Waiter（服务员）。"},
     ]},
    {"grade": 5, "scene": "directions", "grammar": ["present_simple"],
     "audio": "Boy: Excuse me, where is the park?\nMan: It's next to the hospital.",
     "qs": [
         {"text": "Where is the park?", "options": ["Next to the hospital", "Behind the school", "Near the bus stop", "At home"], "answer": 0, "explain": "Man 说 It's next to the hospital（挨着医院）。"},
         {"text": "What is the boy looking for?", "options": ["The park", "A hospital", "A school", "A shop"], "answer": 0, "explain": "男孩问 where is the park，他在找公园。"},
     ]},
    {"grade": 4, "scene": "doctor", "grammar": ["present_simple"],
     "audio": "Doctor: What's wrong with you?\nBen: I have a headache.",
     "qs": [
         {"text": "What's the problem with Ben?", "options": ["A headache", "A toothache", "A stomachache", "A cold"], "answer": 0, "explain": "Ben 说 I have a headache（头疼）。"},
         {"text": "Who is Ben talking to?", "options": ["A doctor", "A teacher", "A driver", "A farmer"], "answer": 0, "explain": "对方标注是 Doctor（医生）。"},
     ]},
    {"grade": 4, "scene": "time", "grammar": ["present_simple"],
     "audio": "Amy: What time is it, Jim?\nJim: It's eight o'clock. Hurry!",
     "qs": [
         {"text": "What time is it?", "options": ["Eight o'clock", "Six o'clock", "Nine o'clock", "Twelve o'clock"], "answer": 0, "explain": "Jim 说 It's eight o'clock。"},
         {"text": "What does Jim tell Amy to do?", "options": ["Hurry up", "Sit down", "Eat something", "Go to sleep"], "answer": 0, "explain": "Jim 最后说 Hurry（快点）。"},
     ]},
    {"grade": 5, "scene": "shop", "grammar": ["present_simple"],
     "audio": "Worker: Can I help you?\nLily: Yes, I want a blue hat.",
     "qs": [
         {"text": "What does Lily want to buy?", "options": ["A blue hat", "A red coat", "Blue shoes", "A bag"], "answer": 0, "explain": "Lily 说 I want a blue hat。"},
         {"text": "Where does this talk happen?", "options": ["In a shop", "At school", "In a library", "At home"], "answer": 0, "explain": "售货员说 Can I help you，是商店购物场景。"},
     ]},
    # ---------- 稍长 3-4 行对话（细节 + 推断问 → 挑战，含 group 多题）----------
    {"grade": 5, "scene": "phone_plan", "grammar": ["present_simple"],
     "audio": "Lucy: Hello! This is Lucy.\nSue: Hi Lucy! This is Sue. Do you want to play tennis at four?\nLucy: Sure! See you at the park gate.",
     "qs": [
         {"text": "What do they want to do?", "options": ["Play tennis", "Play football", "Swim", "Read books"], "answer": 0, "explain": "Sue 邀请打网球 play tennis。"},
         {"text": "What is the conversation mainly about?", "options": ["Making a plan to play tennis", "Talking about homework", "Buying a racket", "Saying goodbye"], "answer": 0, "explain": "整段是在约好四点打网球的计划。"},
     ]},
    {"grade": 5, "scene": "restaurant_pay", "grammar": ["modal"],
     "audio": "Waiter: Here is your food. Anything else?\nBob: Yes, a glass of juice, please.\nWaiter: Twenty yuan in total.\nBob: Here you are. Thank you!",
     "qs": [
         {"text": "What does Bob order besides the food?", "options": ["A glass of juice", "A cake", "Some rice", "A sandwich"], "answer": 0, "explain": "Bob 又点了一杯果汁 a glass of juice。"},
         {"text": "Where is this talk most likely happening?", "options": ["At a restaurant", "At school", "In a park", "At home"], "answer": 0, "explain": "有服务员上菜、结账，是餐厅场景。"},
     ]},
    {"grade": 5, "scene": "weekend_picnic", "grammar": ["future"],
     "audio": "Dad: Are you free this Sunday, Ann?\nAnn: Yes, Dad. What's up?\nDad: It will be sunny. Let's have a picnic in the park.\nAnn: Great idea!",
     "qs": [
         {"text": "What will the weather be like on Sunday?", "options": ["Sunny", "Rainy", "Cloudy", "Windy"], "answer": 0, "explain": "Dad 说 It will be sunny。"},
         {"text": "What are they mainly talking about?", "options": ["A plan for Sunday", "Ann's homework", "The rainy weather", "Dad's work"], "answer": 0, "explain": "他们在商量周中去野餐的安排。"},
     ]},
]


def is_infer(qtext, explicit):
    if explicit:
        return True
    low = (qtext or "").lower()
    return any(h in low for h in MAIN_IDEA_HINTS)


def _content(group, q, gsize, infer, pos=0):
    opts = q["options"]
    letters = "ABCD"
    correct_text = opts[q["answer"]]
    distractors = [t for i, t in enumerate(opts) if i != q["answer"]]
    final = [None] * len(opts)
    final[pos] = correct_text
    k = 0
    for j in range(len(final)):
        if final[j] is None:
            final[j] = distractors[k]
            k += 1
    c = {
        "text": q["text"], "answer": letters[pos], "explanation": q.get("explain", ""),
        "sub_type": "listen_dialogue", "domain": "listening", "module": "listening",
        "grade": group["grade"], "grammar_topic_codes": group.get("grammar", []),
        "images": [], "audio_text": group["audio"], "audio_plays": 2,
        "listening_scene": group.get("scene", ""),
        "options": {letters[i]: final[i] for i in range(len(final))},
    }
    ability = [SK_INFER if infer else SK_DETAIL]
    level, score = resolve_level(c, group_question_count=gsize, ability_codes=ability)
    c["listening_level"] = level
    c["difficulty_score"] = score
    return c


def run(apply):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    kp_by_code = dict(cur.execute("SELECT code, id FROM knowledge_points WHERE dimension='listening'").fetchall())
    missing = [k for k in (QT_CODE, SK_DETAIL, SK_INFER) if k not in kp_by_code]
    if missing:
        print(f"❌ 缺少听力知识点节点：{missing}，请先建好听力知识点树")
        sys.exit(1)
    teacher_id = (cur.execute("SELECT id FROM users WHERE role='teacher' LIMIT 1").fetchone() or [None])[0]
    if not teacher_id:
        print("❌ 未找到教师用户")
        sys.exit(1)

    rows = []  # (content, grade, infer)
    ordn = 0
    for g in DIALOGUES:
        gsize = len(g["qs"])
        for q in g["qs"]:
            infer = is_infer(q["text"], q.get("infer", False))
            rows.append((_content(g, q, gsize, infer, pos=ordn % 4), g["grade"], infer))
            ordn += 1

    dist = Counter(c["listening_level"] for c, _, _ in rows)
    n_infer = sum(1 for _, _, inf in rows if inf)
    print(f"事实源 {len(DIALOGUES)} 组对话 → {len(rows)} 题 | 难度分布(1/2/3): {dict(sorted(dist.items()))} | 推断题 {n_infer} 道")
    for c, grade, inf in rows:
        tag = "推断" if inf else "细节"
        print(f"   [{c['listening_level']}档 S={c['difficulty_score']:>4}] g{grade} {tag:2} {c['text'][:46]}")

    old = cur.execute("SELECT COUNT(*) FROM questions WHERE source=?", (SOURCE,)).fetchone()[0]
    if old:
        print(f"\n历史 {SOURCE} 记录 {old} 条 → 将清除后重导")
    if not apply:
        print("\n[dry-run] 未写库。加 --apply 正式导入。")
        conn.close()
        return

    cur.execute(
        "DELETE FROM question_knowledge_points WHERE question_id IN (SELECT id FROM questions WHERE source=?)",
        (SOURCE,))
    cur.execute("DELETE FROM questions WHERE source=?", (SOURCE,))
    now = datetime.utcnow().isoformat()
    n_q = n_link = 0
    for idx, g in enumerate(DIALOGUES, 1):
        gid = f"lstd_{idx:03d}"
        gsize = len(g["qs"])
        for j, q in enumerate(g["qs"]):
            infer = is_infer(q["text"], q.get("infer", False))
            content = _content(g, q, gsize, infer, pos=(idx * 2 + j) % 4)
            content["group_id"] = gid
            qid = str(uuid.uuid4())
            answer_col = {"correct": content["answer"], "explanation": content.get("explanation", "")}
            cur.execute(
                "INSERT INTO questions (id, subject, grade, question_type, difficulty, content, answer,"
                " created_by, created_at, updated_at, source, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,'active')",
                (qid, SUBJECT, content["grade"], "choice", content["listening_level"],
                 json.dumps(content, ensure_ascii=False), json.dumps(answer_col, ensure_ascii=False),
                 teacher_id, now, now, SOURCE))
            n_q += 1
            codes = [QT_CODE, SK_DETAIL] + ([SK_INFER] if infer else [])
            for code in codes:
                cur.execute(
                    "INSERT INTO question_knowledge_points (id, question_id, knowledge_point_id, is_primary, weight, created_at)"
                    " VALUES (?,?,?,0,3,?)", (str(uuid.uuid4()), qid, kp_by_code[code], now))
                n_link += 1
    conn.commit()
    conn.close()
    print(f"✅ 已导入 {n_q} 道小对话听力题（{len(DIALOGUES)} 组，挂知识点 {n_link} 条，source={SOURCE}）")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    a = p.parse_args()
    run(apply=a.apply)
