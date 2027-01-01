"""
英语听力模块 · 低难度题库放量脚本（一年级友好）

背景：听力模块原有的整段/长对话理解题对低年级太难，「单词/单句」与「几句话」
      这类低难度题严重不足。本脚本新增一批基础(level=1)与进阶(level=2)听力题：
  - 基础：听词选词 / 听句选应答 / 听句判断（单词~单句，一年级常见词）
  - 进阶：2~3 句小对话 / 微短文（几句话，单问）

与样板题脚本解耦：独立 source='listening_seed'，幂等（重跑先删自己那批）。

约定：
  - content 写入 module='listening' + listening_level（按音频长度计算）+ 听力字段
  - 按 sub_type 挂听力知识点辅关联（LST-QT-* 题型 / LST-SK-* 能力），is_primary=0
  - created_by 取任一教师用户

前置：先运行 seed_listening_kp.py --apply 建好听力知识点树。

运行:
  cd backend
  python scripts/seed_listening_bank.py            # dry-run 预览
  python scripts/seed_listening_bank.py --apply    # 写库
"""
import argparse
import json
import os
import re
import sqlite3
import sys
import uuid
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from listening_difficulty import resolve_level  # noqa: E402  共享难度评分器

DB_PATH = "ai_learning.db"
SUBJECT = "EN"
SOURCE = "listening_seed"

# sub_type -> (题型 code, 能力 code)
KP_LINK = {
    "listen_word": ("LST-QT-word", "LST-SK-phonetics"),
    "listen_response": ("LST-QT-sentence", "LST-SK-response"),
    "listen_judge": ("LST-QT-sentence", "LST-SK-detail"),
    "listen_dialogue": ("LST-QT-dialogue", "LST-SK-detail"),
    "listen_passage": ("LST-QT-passage", "LST-SK-detail"),
}


def _opts(options):
    """["A. in", "B. on"] -> {"A": "in", "B": "on"}"""
    obj = {}
    for item in options or []:
        m = re.match(r"^([A-Z])[.、)\s]\s*(.*)$", item, re.S)
        if m:
            obj[m.group(1)] = m.group(2).strip()
        else:
            obj[item] = item
    return obj


def _build_content(q):
    content = {
        "text": q["text"],
        "answer": q["correct"],
        "explanation": q["explanation"],
        "sub_type": q["sub_type"],
        "domain": "listening",
        "module": "listening",
        "grammar_topic_codes": [],
        "images": [],
        "audio_text": q["audio"],
        "audio_plays": q.get("audio_plays", 2),
    }
    if q.get("options"):
        content["options"] = _opts(q["options"])
    # 难度：四维评分器（本脚本均为单题，同组题数=1；能力由 KP_LINK 推导）
    ability = [KP_LINK[q["sub_type"]][1]] if q["sub_type"] in KP_LINK else []
    level, score = resolve_level(content, group_question_count=1, ability_codes=ability)
    content["listening_level"] = level
    content["difficulty_score"] = score
    return content


# ==================== 题库 ====================
# 每项：sub_type / question_type / text / audio / options(choice) / correct / explanation
QUESTIONS = [
    # ---------- 基础 · listen_word 听词选词（一年级常见词，同类干扰）----------
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "red",
     "options": ["A. blue", "B. red", "C. green", "D. yellow"], "correct": "B",
     "explanation": "听到的是 red（红色）。其余都是颜色词，注意 e 的发音 /e/。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "cat",
     "options": ["A. cat", "B. cap", "C. cup", "D. kite"], "correct": "A",
     "explanation": "听到的是 cat（猫）。cap 是帽子，cup 是杯子，kite 是风筝，注意结尾音 /t/、/p/ 的区别。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "six",
     "options": ["A. seven", "B. eight", "C. six", "D. nine"], "correct": "C",
     "explanation": "听到的是 six（6）。seven 是 7，eight 是 8，nine 是 9。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "apple",
     "options": ["A. orange", "B. apple", "C. banana", "D. pear"], "correct": "B",
     "explanation": "听到的是 apple（苹果），其余都是水果词。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "hand",
     "options": ["A. head", "B. foot", "C. leg", "D. hand"], "correct": "D",
     "explanation": "听到的是 hand（手）。head 是头，foot 是脚，leg 是腿，都是身体部位。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "book",
     "options": ["A. bag", "B. book", "C. pen", "D. desk"], "correct": "B",
     "explanation": "听到的是 book（书）。bag 书包，pen 钢笔，desk 书桌，都是学习用品。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "mother",
     "options": ["A. father", "B. sister", "C. mother", "D. brother"], "correct": "C",
     "explanation": "听到的是 mother（妈妈），其余都是家庭成员称呼。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "fish",
     "options": ["A. fish", "B. bird", "C. dog", "D. pig"], "correct": "A",
     "explanation": "听到的是 fish（鱼）。bird 鸟，dog 狗，pig 猪，都是动物。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "three",
     "options": ["A. one", "B. two", "C. four", "D. three"], "correct": "D",
     "explanation": "听到的是 three（3）。注意 three /θ/ 与 free 的区别。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "milk",
     "options": ["A. juice", "B. milk", "C. water", "D. tea"], "correct": "B",
     "explanation": "听到的是 milk（牛奶），其余都是饮品类词。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "blue",
     "options": ["A. black", "B. brown", "C. blue", "D. white"], "correct": "C",
     "explanation": "听到的是 blue（蓝色）。black 黑，brown 棕，white 白。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "duck",
     "options": ["A. dog", "B. duck", "C. pig", "D. hen"], "correct": "B",
     "explanation": "听到的是 duck（鸭子）。dog 狗，pig 猪，hen 母鸡。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "face",
     "options": ["A. nose", "B. eye", "C. face", "D. ear"], "correct": "C",
     "explanation": "听到的是 face（脸）。nose 鼻子，eye 眼睛，ear 耳朵。"},
    {"sub_type": "listen_word", "question_type": "choice",
     "text": "Listen and choose.（听录音，选出你听到的单词）", "audio": "cake",
     "options": ["A. cake", "B. rice", "C. egg", "D. bread"], "correct": "A",
     "explanation": "听到的是 cake（蛋糕）。rice 米饭，egg 鸡蛋，bread 面包。"},

    # ---------- 基础 · listen_response 听句选应答（单句，一年级日常交际）----------
    {"sub_type": "listen_response", "question_type": "choice",
     "text": "Listen and choose the response.（听录音，选出正确的应答）", "audio": "Hello!",
     "options": ["A. Hello!", "B. Goodbye.", "C. Thank you.", "D. I'm sorry."], "correct": "A",
     "explanation": "别人打招呼 Hello!，回应也说 Hello!。"},
    {"sub_type": "listen_response", "question_type": "choice",
     "text": "Listen and choose the response.（听录音，选出正确的应答）", "audio": "How are you?",
     "options": ["A. My name is Amy.", "B. I'm fine, thank you.", "C. I'm six.", "D. It's red."], "correct": "B",
     "explanation": "How are you? 问候身体状况，回答 I'm fine, thank you.（我很好，谢谢）。"},
    {"sub_type": "listen_response", "question_type": "choice",
     "text": "Listen and choose the response.（听录音，选出正确的应答）", "audio": "What's your name?",
     "options": ["A. I'm fine.", "B. Thank you.", "C. My name is Tom.", "D. Good morning."], "correct": "C",
     "explanation": "What's your name? 问名字，回答 My name is Tom.（我叫汤姆）。"},
    {"sub_type": "listen_response", "question_type": "choice",
     "text": "Listen and choose the response.（听录音，选出正确的应答）", "audio": "Thank you!",
     "options": ["A. You're welcome.", "B. Hello!", "C. Good night.", "D. Yes, I do."], "correct": "A",
     "explanation": "对方说 Thank you!（谢谢），回应 You're welcome.（不客气）。"},
    {"sub_type": "listen_response", "question_type": "choice",
     "text": "Listen and choose the response.（听录音，选出正确的应答）", "audio": "Good morning!",
     "options": ["A. Good morning.", "B. Goodbye.", "C. Good night.", "D. OK."], "correct": "A",
     "explanation": "早上问候 Good morning!，回应同样说 Good morning.。"},
    {"sub_type": "listen_response", "question_type": "choice",
     "text": "Listen and choose the response.（听录音，选出正确的应答）", "audio": "What colour is it?",
     "options": ["A. It's a pen.", "B. It's blue.", "C. I'm six.", "D. Yes, it is."], "correct": "B",
     "explanation": "What colour...? 问颜色，回答用颜色词 It's blue.（是蓝色的）。"},
    {"sub_type": "listen_response", "question_type": "choice",
     "text": "Listen and choose the response.（听录音，选出正确的应答）", "audio": "How many books?",
     "options": ["A. Three.", "B. Red.", "C. Big.", "D. On the desk."], "correct": "A",
     "explanation": "How many...? 问数量，回答用数字 Three.（三本）。"},
    {"sub_type": "listen_response", "question_type": "choice",
     "text": "Listen and choose the response.（听录音，选出正确的应答）", "audio": "Is this your bag?",
     "options": ["A. I'm fine.", "B. Thank you.", "C. Yes, it is.", "D. It's a dog."], "correct": "C",
     "explanation": "Is this...? 一般疑问句，肯定回答 Yes, it is.，否定 No, it isn't.。"},
    {"sub_type": "listen_response", "question_type": "choice",
     "text": "Listen and choose the response.（听录音，选出正确的应答）", "audio": "What's this?",
     "options": ["A. I'm Amy.", "B. It's a dog.", "C. Yes, it is.", "D. Thank you."], "correct": "B",
     "explanation": "What's this? 问“这是什么”，回答 It's a dog.（是只狗）。"},
    {"sub_type": "listen_response", "question_type": "choice",
     "text": "Listen and choose the response.（听录音，选出正确的应答）", "audio": "Bye-bye!",
     "options": ["A. Bye-bye!", "B. Hello!", "C. Good morning.", "D. Sorry."], "correct": "A",
     "explanation": "道别 Bye-bye!，回应也说 Bye-bye!（再见）。"},

    # ---------- 基础 · listen_judge 听句判断（所听与屏幕句是否一致，单句）----------
    {"sub_type": "listen_judge", "question_type": "judgment",
     "text": "Listen and judge.（听录音，判断你听到的和屏幕上的是否一致）\nThe cat is black.",
     "audio": "The cat is black.", "correct": "正确",
     "explanation": "录音与屏幕句子完全一致，都是 The cat is black.（猫是黑色的）。"},
    {"sub_type": "listen_judge", "question_type": "judgment",
     "text": "Listen and judge.（听录音，判断你听到的和屏幕上的是否一致）\nI have a red bag.",
     "audio": "I have a blue bag.", "correct": "错误",
     "explanation": "屏幕是 red bag（红书包），录音是 blue bag（蓝书包），颜色不同。"},
    {"sub_type": "listen_judge", "question_type": "judgment",
     "text": "Listen and judge.（听录音，判断你听到的和屏幕上的是否一致）\nThis is my mother.",
     "audio": "This is my mother.", "correct": "正确",
     "explanation": "录音与屏幕一致，都是 This is my mother.（这是我妈妈）。"},
    {"sub_type": "listen_judge", "question_type": "judgment",
     "text": "Listen and judge.（听录音，判断你听到的和屏幕上的是否一致）\nThe dog can run.",
     "audio": "The dog can swim.", "correct": "错误",
     "explanation": "屏幕是 run（跑），录音是 swim（游泳），动作不同。"},
    {"sub_type": "listen_judge", "question_type": "judgment",
     "text": "Listen and judge.（听录音，判断你听到的和屏幕上的是否一致）\nI like apples.",
     "audio": "I like apples.", "correct": "正确",
     "explanation": "录音与屏幕一致，都是 I like apples.（我喜欢苹果）。"},
    {"sub_type": "listen_judge", "question_type": "judgment",
     "text": "Listen and judge.（听录音，判断你听到的和屏幕上的是否一致）\nShe is six years old.",
     "audio": "He is six years old.", "correct": "错误",
     "explanation": "屏幕是 She（她），录音是 He（他），人称不同，注意区分。"},
    {"sub_type": "listen_judge", "question_type": "judgment",
     "text": "Listen and judge.（听录音，判断你听到的和屏幕上的是否一致）\nThe pen is on the desk.",
     "audio": "The pen is on the desk.", "correct": "正确",
     "explanation": "录音与屏幕一致，都是 The pen is on the desk.（钢笔在书桌上）。"},
    {"sub_type": "listen_judge", "question_type": "judgment",
     "text": "Listen and judge.（听录音，判断你听到的和屏幕上的是否一致）\nLook at the yellow star.",
     "audio": "Look at the yellow bird.", "correct": "错误",
     "explanation": "屏幕是 star（星星），录音是 bird（鸟），对象不同。"},

    # ---------- 进阶 · listen_dialogue 两三句小对话（单问）----------
    {"sub_type": "listen_dialogue", "question_type": "choice",
     "text": "Listen and answer.（听小对话，回答问题）\nWhat's the girl's name?",
     "audio": "A: What's your name?\nB: My name is Lingling.",
     "options": ["A. Lingling", "B. Mingming", "C. Nana", "D. Dongdong"], "correct": "A",
     "explanation": "女孩回答 My name is Lingling.，所以她的名字是 Lingling。"},
    {"sub_type": "listen_dialogue", "question_type": "choice",
     "text": "Listen and answer.（听小对话，回答问题）\nHow old is the boy?",
     "audio": "A: How old are you?\nB: I'm seven.",
     "options": ["A. Six", "B. Seven", "C. Eight", "D. Nine"], "correct": "B",
     "explanation": "男孩回答 I'm seven.（我七岁）。"},
    {"sub_type": "listen_dialogue", "question_type": "choice",
     "text": "Listen and answer.（听小对话，回答问题）\nWhat colour does B like?",
     "audio": "A: What colour do you like?\nB: I like green.",
     "options": ["A. Red", "B. Blue", "C. Green", "D. Yellow"], "correct": "C",
     "explanation": "B 说 I like green.（我喜欢绿色）。"},
    {"sub_type": "listen_dialogue", "question_type": "choice",
     "text": "Listen and answer.（听小对话，回答问题）\nDoes B like pandas?",
     "audio": "A: Do you like pandas?\nB: Yes, I do.",
     "options": ["A. Yes, she does.", "B. No, she doesn't.", "C. She likes tigers.", "D. We don't know."], "correct": "A",
     "explanation": "B 回答 Yes, I do.（是的，我喜欢），所以肯定。"},
    {"sub_type": "listen_dialogue", "question_type": "choice",
     "text": "Listen and answer.（听小对话，回答问题）\nIs that ruler B's（B 的）?",
     "audio": "A: Is that your ruler?\nB: No, it's my brother's.",
     "options": ["A. Yes, it is.", "B. No, it's his brother's.", "C. It's a pen.", "D. We don't know."], "correct": "B",
     "explanation": "B 说 No, it's my brother's.，尺子是他哥哥的，不是 B 的。"},
    {"sub_type": "listen_dialogue", "question_type": "choice",
     "text": "Listen and answer.（听小对话，回答问题）\nHow many birds can B see?",
     "audio": "A: How many birds can you see?\nB: I can see four.",
     "options": ["A. Three", "B. Five", "C. Four", "D. Two"], "correct": "C",
     "explanation": "B 说 I can see four.（我能看到四只）。"},

    # ---------- 进阶 · listen_passage 两三句微短文（单问）----------
    {"sub_type": "listen_passage", "question_type": "choice",
     "text": "Listen and answer.（听小短文，回答问题）\nWhat colour is the bag?",
     "audio": "This is my room. I have a small bed and a red bag.",
     "options": ["A. Red", "B. Blue", "C. Black", "D. White"], "correct": "A",
     "explanation": "短文说 a red bag（一个红书包）。"},
    {"sub_type": "listen_passage", "question_type": "choice",
     "text": "Listen and answer.（听小短文，回答问题）\nHow old is Tim?",
     "audio": "Hi, I'm Tim. I'm eight years old. I like fish.",
     "options": ["A. Seven", "B. Eight", "C. Nine", "D. Ten"], "correct": "B",
     "explanation": "Tim 说 I'm eight years old.（我八岁）。"},
    {"sub_type": "listen_passage", "question_type": "choice",
     "text": "Listen and answer.（听小短文，回答问题）\nHow is the weather today?",
     "audio": "Look at the sky. It is blue and sunny today.",
     "options": ["A. Sunny", "B. Rainy", "C. Cloudy", "D. Windy"], "correct": "A",
     "explanation": "短文说 It is ... sunny today.（今天是晴朗的）。"},
    {"sub_type": "listen_passage", "question_type": "choice",
     "text": "Listen and answer.（听小短文，回答问题）\nHow many cats does the speaker have?",
     "audio": "I have two cats. They are white and black.",
     "options": ["A. One", "B. Two", "C. Three", "D. Four"], "correct": "B",
     "explanation": "短文说 I have two cats.（我有两只猫）。"},
    {"sub_type": "listen_passage", "question_type": "choice",
     "text": "Listen and answer.（听小短文，回答问题）\nWhat can the fish do?",
     "audio": "The monkey can climb. The fish can swim.",
     "options": ["A. Climb", "B. Fly", "C. Swim", "D. Run"], "correct": "C",
     "explanation": "短文说 The fish can swim.（鱼会游泳），climb 是猴子会做的。"},
    {"sub_type": "listen_passage", "question_type": "choice",
     "text": "Listen and answer.（听小短文，回答问题）\nWhere are the flowers?",
     "audio": "This is a park. You can see many flowers here.",
     "options": ["A. In the park", "B. At school", "C. At home", "D. In the zoo"], "correct": "A",
     "explanation": "短文说 This is a park ... many flowers here.，花在公园里。"},
]


def get_teacher_id(cur):
    cur.execute("SELECT id FROM users WHERE role='teacher' LIMIT 1")
    row = cur.fetchone()
    return row[0] if row else None


def validate():
    errs = []
    valid_types = {"choice", "judgment"}
    for i, q in enumerate(QUESTIONS, 1):
        if q["question_type"] not in valid_types:
            errs.append(f"#{i} question_type 非法: {q['question_type']}")
        if q["question_type"] == "choice" and not q.get("options"):
            errs.append(f"#{i} choice 题缺 options")
        if not q.get("audio"):
            errs.append(f"#{i} 听力题缺 audio")
        if q["sub_type"] not in KP_LINK:
            errs.append(f"#{i} 未知 sub_type: {q['sub_type']}")
        if not q.get("correct"):
            errs.append(f"#{i} 缺 correct")
        if not q.get("explanation"):
            errs.append(f"#{i} 缺 explanation")
        # choice 答案字母必须落在选项中
        if q["question_type"] == "choice":
            letters = {o.split(".")[0].strip() for o in q["options"]}
            if q["correct"] not in letters:
                errs.append(f"#{i} correct={q['correct']} 不在 options 中")
    return errs


def run(apply: bool):
    errs = validate()
    if errs:
        print("❌ 校验失败：")
        for e in errs:
            print("  " + e)
        sys.exit(1)

    from collections import Counter
    by_level, by_sub = Counter(), Counter()
    for q in QUESTIONS:
        by_level[_build_content(q)["listening_level"]] += 1
        by_sub[q["sub_type"]] += 1
    print(f"新增题目: {len(QUESTIONS)} | 按难度(1基础/2进阶/3挑战): {dict(by_level)}")
    print(f"  按题型: {dict(by_sub)}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    kp_by_code = dict(cur.execute(
        "SELECT code, id FROM knowledge_points WHERE dimension='listening'").fetchall())
    if not kp_by_code:
        print("❌ 未找到听力知识点树，请先运行 seed_listening_kp.py --apply")
        sys.exit(1)

    teacher_id = get_teacher_id(cur)
    if not teacher_id:
        print("❌ 未找到教师用户（created_by 非空约束）")
        sys.exit(1)

    cur.execute("SELECT COUNT(*) FROM questions WHERE source=?", (SOURCE,))
    old = cur.fetchone()[0]
    if old:
        if not apply:
            print(f"  [dry-run] 将清除历史 {SOURCE} 记录 {old} 条后重新导入")
        else:
            cur.execute(
                "DELETE FROM question_knowledge_points WHERE question_id IN "
                "(SELECT id FROM questions WHERE source=?)", (SOURCE,))
            cur.execute("DELETE FROM questions WHERE source=?", (SOURCE,))
            print(f"  已清除历史 {SOURCE} 记录 {old} 条")

    if not apply:
        print("\n[dry-run] 未写库。加 --apply 正式导入。")
        conn.close()
        return

    now = datetime.utcnow().isoformat()
    n_q = n_link = 0
    for q in QUESTIONS:
        qid = str(uuid.uuid4())
        content = _build_content(q)
        answer_col = {"correct": q["correct"], "explanation": q["explanation"]}
        cur.execute(
            "INSERT INTO questions (id, subject, grade, question_type, difficulty, content, answer,"
            " created_by, created_at, updated_at, source, status) VALUES (?,?,?,?,?,?,?,?,?,?,?,'active')",
            (qid, SUBJECT, q.get("grade", 1), q["question_type"],
             content["listening_level"], json.dumps(content, ensure_ascii=False),
             json.dumps(answer_col, ensure_ascii=False), teacher_id, now, now, SOURCE))
        n_q += 1
        qt_code, sk_code = KP_LINK[q["sub_type"]]
        for code in (qt_code, sk_code):
            kp_id = kp_by_code.get(code)
            if not kp_id:
                continue
            cur.execute(
                "INSERT INTO question_knowledge_points (id, question_id, knowledge_point_id, is_primary, weight, created_at)"
                " VALUES (?,?,?,0,3,?)", (str(uuid.uuid4()), qid, kp_id, now))
            n_link += 1
    conn.commit()
    conn.close()
    print(f"✅ 已导入 {n_q} 道低难度听力题（挂听力知识点辅关联 {n_link} 条，source={SOURCE}）")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    args = parser.parse_args()
    run(apply=args.apply)
