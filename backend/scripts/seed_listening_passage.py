"""
管道 C · 短文/长对话 → 多题组听力题（补「推断主旨」能力轴 + 进阶/挑战档）

现状痛点：辨音/应答/细节三轴题量大，唯独 LST-SK-infer(推断主旨) 几乎为空(仅1题)，
且「进阶/挑战」缺体系化短文。听词、对话派生两条管道都补不到 infer——因为评分器把
短听词判辨音、单句应答判应答、长对话判细节。唯有「一段材料 + 主旨/推断问」才挂 infer。

本管道以人工撰写的受控短文/长对话为事实源，每篇生成一个 group_id 多题组（组内共享
audio_text），组内含细节问 + 至少一道主旨/推断问：
  - 细节问  → LST-QT-passage + LST-SK-detail
  - 推断问  → 额外挂 LST-SK-infer（命中 MAIN_IDEA_HINTS 或显式 infer=True）
  - 难度    → 入库前一律过 resolve_level(group_question_count=组内题数) 自动打档

- 幂等来源：source='listening_passage'；重跑先删本来源再插。
- 年级/词汇受控：grade3-4 用短句微短文(→进阶)，grade5-6 用长对话/短文(→挑战)。

运行:
  cd backend
  python scripts/seed_listening_passage.py                 # dry-run，打印每题档位/能力
  python scripts/seed_listening_passage.py --apply         # 写库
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
SOURCE = "listening_passage"
QT_CODE = "LST-QT-passage"
SK_DETAIL = "LST-SK-detail"
SK_INFER = "LST-SK-infer"
# 与 migrate_listening_module.MAIN_IDEA_HINTS 保持一致：题干命中即视为推断/主旨题
MAIN_IDEA_HINTS = ("title", "mainly", "main idea", "best title", "probably",
                   "最好的标题", "主旨", "标题", "推断", "most likely")

# ===== 事实源：受控短文/长对话，每题 options 为文本列表、answer 为正确项下标 =====
# infer=True 显式标推断题；否则若题干含关键词也会自动判为推断。
PASSAGES = [
    # ---------- grade 3-4 微短文（细节题→进阶，推断题→挑战）----------
    {"grade": 3, "scene": "daily", "grammar": [],
     "audio": "Benny likes the park. On Sunday mornings, he flies his kite under the big tree.",
     "qs": [
         {"text": "When does Benny fly his kite?", "options": ["On Sunday mornings", "On Monday nights", "After school", "Before bed"], "answer": 0},
         {"text": "What is the passage mainly about?", "options": ["Benny's favourite place and time", "How to fly a kite", "Benny's sister", "A big tree"], "answer": 0},
     ]},
    {"grade": 3, "scene": "food", "grammar": ["present_simple"],
     "audio": "Mia wants a sandwich, but there is no bread at home. So she goes to the shop.",
     "qs": [
         {"text": "What does Mia want to eat?", "options": ["A sandwich", "An egg", "Some bread", "A hot dog"], "answer": 0},
         {"text": "Why does Mia go to the shop?", "options": ["Because there is no bread at home", "Because she likes the shop", "Because she is thirsty", "Because her mum asks her"], "answer": 0, "infer": True},
     ]},
    {"grade": 4, "scene": "school", "grammar": ["present_continuous"],
     "audio": "The students are having an English class. Tom is listening and Lucy is writing.",
     "qs": [
         {"text": "What are the students doing?", "options": ["Having an English class", "Playing football", "Reading books at home", "Drawing pictures"], "answer": 0},
         {"text": "What is Lucy probably doing?", "options": ["Writing something down", "Talking to Tom", "Listening to music", "Running outside"], "answer": 0, "infer": True},
     ]},
    {"grade": 4, "scene": "weather", "grammar": ["future"],
     "audio": "It will rain tomorrow. Sam hoped for a sunny day, so he feels a bit sad.",
     "qs": [
         {"text": "What will the weather be like tomorrow?", "options": ["Rainy", "Sunny", "Windy", "Snowy"], "answer": 0},
         {"text": "How does Sam probably feel about the weather?", "options": ["A little disappointed, because he wants sunny", "Very happy, because he likes rain", "Angry at his mum", "Scared of the rain"], "answer": 0},
     ]},
    {"grade": 4, "scene": "family", "grammar": ["present_simple"],
     "audio": "Grandpa waters his plants every evening. He talks to them like old friends.",
     "qs": [
         {"text": "When does Grandpa water his plants?", "options": ["Every evening", "Every morning", "At noon", "On Sunday"], "answer": 0},
         {"text": "What is the best title for this passage?", "options": ["Grandpa and his plants", "A busy balcony", "How to water flowers", "Grandma's garden"], "answer": 0},
     ]},
    {"grade": 3, "scene": "animals", "grammar": ["present_simple"],
     "audio": "Polly is a clever parrot. When Peter plays the piano, she sings along.",
     "qs": [
         {"text": "What is Polly?", "options": ["A parrot", "A cat", "A piano", "A singer"], "answer": 0},
         {"text": "What does Polly probably think of the piano music?", "options": ["She likes it and joins in", "She hates noise", "She wants to sleep", "She feels scared"], "answer": 0, "infer": True},
     ]},
    # ---------- grade 5-6 长对话/短文（挑战档 + 推断主旨）----------
    {"grade": 6, "scene": "weekend", "grammar": ["past_simple"],
     "audio": "Last weekend, Tim and his dad went camping by the lake. They put up the tent, then cooked noodles over a small fire. At night it rained hard, and water came into the tent. They did not sleep well, but Tim still says it was an exciting trip.",
     "qs": [
         {"text": "What did Tim and his dad do first at the camp?", "options": ["Put up the tent", "Went swimming", "Went to sleep", "Drove home"], "answer": 0},
         {"text": "What is Tim's feeling about the trip at last?", "options": ["He still thinks it was exciting", "He feels angry about the rain", "He never wants to camp again", "He is sad he lost his tent"], "answer": 0, "infer": True},
     ]},
    {"grade": 5, "scene": "shopping", "grammar": ["present_simple"],
     "audio": "Anna has twenty yuan. She sees a beautiful red skirt for thirty yuan, but she does not have enough money. The shopkeeper gives her a discount of eight yuan, and Anna takes the skirt home happily.",
     "qs": [
         {"text": "How much does Anna pay for the skirt?", "options": ["Twenty-two yuan", "Thirty yuan", "Eight yuan", "Twenty yuan"], "answer": 0},
         {"text": "Why is Anna happy at the end?", "options": ["She can buy the skirt with her money", "She found her lost money", "The skirt is free", "The shopkeeper gives her money"], "answer": 0, "infer": True},
     ]},
    {"grade": 6, "scene": "travel", "grammar": ["present_continuous"],
     "audio": "A: Where are you going for the holiday, Helen? B: I'm flying to Hainan with my parents. A: That sounds great! What will you do there? B: We're going to swim in the sea and eat fresh seafood every day.",
     "qs": [
         {"text": "How will Helen go to Hainan?", "options": ["By plane", "By train", "By ship", "By car"], "answer": 0},
         {"text": "What is the conversation mainly about?", "options": ["Helen's holiday plan", "Helen's family", "How to swim in the sea", "The food in Hainan"], "answer": 0},
     ]},
    {"grade": 6, "scene": "health", "grammar": ["modal"],
     "audio": "Tom has a toothache. The dentist looks at his teeth and says, \"You eat too much candy and never brush your teeth before bed. If you want to stop the pain, you must clean your teeth twice a day and stay away from sweet food.\"",
     "qs": [
         {"text": "What is the problem with Tom?", "options": ["A toothache", "A headache", "A stomachache", "A bad cold"], "answer": 0},
         {"text": "What will the dentist probably advise Tom to do?", "options": ["Brush teeth daily and avoid sweet food", "Eat more candy for energy", "See a doctor about his head", "Stop drinking water"], "answer": 0},
     ]},
    {"grade": 5, "scene": "pets", "grammar": ["past_simple"],
     "audio": "Last summer, Lisa found a little dog near her school. It had no collar and looked thin. She gave it some water and took it home. Now, a month later, the dog is strong, and Lisa's whole family loves it.",
     "qs": [
         {"text": "Where did Lisa first find the dog?", "options": ["Near her school", "In her garden", "At the pet shop", "By the river"], "answer": 0},
         {"text": "Which word best describes Lisa?", "options": ["Kind", "Lazy", "Funny", "Strict"], "answer": 0, "infer": True},
     ]},
    {"grade": 6, "scene": "hobbies", "grammar": ["present_simple"],
     "audio": "Some children spend every free minute on tablets. But Ben, twelve, prefers to build things with wood in his grandfather's old workshop. He has made a small boat and a birdhouse. He says the best part is turning plain wood into something useful.",
     "qs": [
         {"text": "What does Ben like to make in the workshop?", "options": ["Things with wood", "Paper models", "Tablet games", "Wooden food"], "answer": 0},
         {"text": "What is the passage mainly about?", "options": ["A boy who enjoys making things by hand", "How to use a tablet", "Grandpa's busy life", "A trip to the shop"], "answer": 0},
     ]},
    # ---------- 第二批：低段极短微短文（≤9词、现在时、≤2短句 → 细节/推断均落进阶，补 infer 轴且治头重）----------
    {"grade": 3, "scene": "sports", "grammar": ["present_simple"],
     "audio": "Leo plays football. He never gives up.",
     "qs": [
         {"text": "What does Leo play?", "options": ["Football", "Basketball", "The piano", "Chess"], "answer": 0, "explain": "原文说 Leo plays football。"},
         {"text": "Which word best describes Leo?", "options": ["Hard-working", "Lazy", "Shy", "Quiet"], "answer": 0, "infer": True, "explain": "他从不放弃，说明他很努力。"},
     ]},
    {"grade": 3, "scene": "birthday", "grammar": ["present_simple"],
     "audio": "It is Amy's birthday. Her friends sing happily.",
     "qs": [
         {"text": "Whose birthday is it?", "options": ["Amy's", "Tom's", "Kate's", "Mum's"], "answer": 0, "explain": "原文说 It is Amy's birthday。"},
         {"text": "How does Amy probably feel?", "options": ["Happy", "Angry", "Tired", "Scared"], "answer": 0, "infer": True, "explain": "朋友为她唱歌庆生，是开心的场景。"},
     ]},
    {"grade": 4, "scene": "season", "grammar": ["present_simple"],
     "audio": "Spring is warm. Trees turn green.",
     "qs": [
         {"text": "What season is it?", "options": ["Spring", "Summer", "Winter", "Autumn"], "answer": 0, "explain": "原文说 Spring is warm。"},
         {"text": "What is it mainly about?", "options": ["Signs of spring", "How birds fly", "Green leaves only", "A warm coat"], "answer": 0, "infer": True, "explain": "天变暖、树变绿，都在讲春天的迹象。"},
     ]},
    {"grade": 4, "scene": "clothes", "grammar": ["present_simple"],
     "audio": "Kate wears a yellow coat. She feels warm.",
     "qs": [
         {"text": "What colour is Kate's coat?", "options": ["Yellow", "Red", "Blue", "White"], "answer": 0, "explain": "原文说 a yellow coat。"},
         {"text": "What is the weather like outside?", "options": ["Cold", "Hot", "Rainy", "Windy"], "answer": 0, "infer": True, "explain": "她穿外套觉得暖，说明外面冷。"},
     ]},
    {"grade": 3, "scene": "routine", "grammar": ["present_simple"],
     "audio": "Ben gets up at seven. He eats breakfast first.",
     "qs": [
         {"text": "What does Ben do at seven?", "options": ["Gets up", "Brushes teeth", "Goes to bed", "Reads"], "answer": 0, "explain": "原文说 gets up at seven。"},
         {"text": "When does Ben eat breakfast?", "options": ["In the morning", "At night", "After dinner", "Before seven"], "answer": 0, "infer": True, "explain": "他七点起床后先吃早饭，所以在早上。"},
     ]},
    {"grade": 4, "scene": "home", "grammar": ["present_simple"],
     "audio": "Dad waters flowers. Mum folds clothes on the sofa.",
     "qs": [
         {"text": "What does Dad do?", "options": ["Waters flowers", "Folds clothes", "Reads", "Cooks"], "answer": 0, "explain": "原文说 Dad waters flowers。"},
         {"text": "Where is Mum?", "options": ["On the sofa", "In the garden", "In the kitchen", "At school"], "answer": 0, "infer": True, "explain": "妈妈在沙发上叠衣服。"},
     ]},
    {"grade": 4, "scene": "transport", "grammar": ["present_simple"],
     "audio": "We take a bus to the library. It is far.",
     "qs": [
         {"text": "Where are they going?", "options": ["The library", "The park", "The school", "The shop"], "answer": 0, "explain": "原文说 a bus to the library。"},
         {"text": "Why do they take the bus?", "options": ["Because it is far", "Because it is free", "Because they are early", "Because it is fun"], "answer": 0, "infer": True, "explain": "因为路远，不能走着去。"},
     ]},
    {"grade": 3, "scene": "feelings", "grammar": ["present_simple"],
     "audio": "Nina finds her cat. She jumps with joy.",
     "qs": [
         {"text": "What does Nina find?", "options": ["Her cat", "A new dog", "Her bag", "A coin"], "answer": 0, "explain": "原文说 Nina finds her cat。"},
         {"text": "How does Nina feel?", "options": ["Glad", "Sad", "Angry", "Bored"], "answer": 0, "infer": True, "explain": "找到猫、高兴得跳起来，说明她很开心。"},
     ]},
    {"grade": 4, "scene": "evening", "grammar": ["present_simple"],
     "audio": "The sun goes down. The sky turns orange.",
     "qs": [
         {"text": "What colour is the sky?", "options": ["Orange", "Blue", "Green", "White"], "answer": 0, "explain": "原文说 turns orange。"},
         {"text": "What time of day is it?", "options": ["Evening", "Morning", "Noon", "Midnight"], "answer": 0, "infer": True, "explain": "太阳下山、天空变橙色，是傍晚。"},
     ]},
    {"grade": 4, "scene": "library", "grammar": ["present_simple"],
     "audio": "Be quiet in the reading room. Tom reads slowly.",
     "qs": [
         {"text": "What is Tom doing?", "options": ["Reading", "Writing", "Running", "Sleeping"], "answer": 0, "explain": "原文说 Tom reads slowly。"},
         {"text": "What is the rule there?", "options": ["Keep quiet", "Keep clean", "Eat fast", "Run around"], "answer": 0, "infer": True, "explain": "原文说 Be quiet（保持安静）。"},
     ]},
    {"grade": 3, "scene": "festival", "grammar": ["present_simple"],
     "audio": "It is the Spring Festival. We watch lanterns.",
     "qs": [
         {"text": "What festival is it?", "options": ["The Spring Festival", "Christmas", "Halloween", "Easter"], "answer": 0, "explain": "原文说 It is the Spring Festival。"},
         {"text": "What do they watch?", "options": ["Lanterns", "Fireworks", "Snow", "The moon"], "answer": 0, "infer": True, "explain": "原文说 We watch lanterns（看花灯）。"},
     ]},
    {"grade": 4, "scene": "lost_found", "grammar": ["present_simple"],
     "audio": "A boy finds a schoolbag and gives it to his teacher.",
     "qs": [
         {"text": "What does the boy find?", "options": ["A schoolbag", "A cap", "A key", "A book"], "answer": 0, "explain": "原文说 finds a schoolbag。"},
         {"text": "What is the boy like?", "options": ["Honest", "Lazy", "Funny", "Careless"], "answer": 0, "infer": True, "explain": "捡到书包交给老师，说明他诚实。"},
     ]},
    {"grade": 3, "scene": "animals", "grammar": ["present_simple"],
     "audio": "Coco is a yellow duck. It likes the pond.",
     "qs": [
         {"text": "What is Coco?", "options": ["A duck", "A hen", "A fish", "A cat"], "answer": 0, "explain": "原文说 Coco is a yellow duck。"},
         {"text": "What does Coco probably like?", "options": ["Swimming", "Running", "Flying high", "Sleeping a lot"], "answer": 0, "infer": True, "explain": "它喜欢池塘，应该会喜欢游泳。"},
     ]},
    # ---------- 第二批：中高段（落挑战，含 3 问多题组，补场景多样性）----------
    {"grade": 5, "scene": "school_play", "grammar": ["future"],
     "audio": "The class will put on a short play on Friday night. Nora wants the lead role, but she is very shy. Her best friend Kim says, \"Just try, I will stand beside you.\" Nora takes a deep breath and raises her hand.",
     "qs": [
         {"text": "When will the class put on the play?", "options": ["On Friday night", "On Monday morning", "After lunch", "Tomorrow noon"], "answer": 0, "explain": "原文说 on Friday night。"},
         {"text": "What does Nora want to play?", "options": ["The lead role", "A tree", "The door", "Nothing"], "answer": 0, "explain": "原文说 Nora wants the lead role。"},
         {"text": "Why does Nora raise her hand at last?", "options": ["Kim's words give her courage", "The teacher asks her", "She likes Friday", "The play is short"], "answer": 0, "infer": True, "explain": "好朋友 Kim 的鼓励让她鼓起勇气举手。"},
     ]},
    {"grade": 6, "scene": "pen_pal", "grammar": ["present_simple"],
     "audio": "Sam has a new pen pal called Leo. They live in different cities and write letters every month. Leo often draws maps of his town, so Sam feels he knows it well.",
     "qs": [
         {"text": "How do Sam and Leo keep in touch?", "options": ["By writing letters", "By phoning", "By video chat", "By email"], "answer": 0, "explain": "原文说 write letters every month。"},
         {"text": "What does Sam think of the maps?", "options": ["They help him know Leo's town", "They are boring", "They are hard to read", "He never sees them"], "answer": 0, "infer": True, "explain": "看地图让 Sam 觉得熟悉了对方的城市。"},
     ]},
    {"grade": 5, "scene": "garden", "grammar": ["imperative"],
     "audio": "A: May I water the plants now, Dad? B: Not now. The sun is too strong. Wait until evening, or the leaves will get burnt. A: OK, I will do it after dinner.",
     "qs": [
         {"text": "Who is talking to Dad?", "options": ["His child", "His friend", "A neighbour", "A student"], "answer": 0, "explain": "对话里称呼 Dad，说明是他的孩子。"},
         {"text": "When will they water the plants?", "options": ["In the evening", "Right now", "In the morning", "At noon"], "answer": 0, "explain": "爸爸说 wait until evening（等到傍晚）。"},
         {"text": "What is the advice mainly about?", "options": ["The best time to water plants", "How to plant seeds", "Why leaves are green", "How strong the sun is"], "answer": 0, "infer": True, "explain": "整段话在讲什么时候浇水最好。"},
     ]},
    # ---------- 第三批：3 问短文套题（一段材料多问→挑战，强化“套题”形式）----------
    {"grade": 5, "scene": "zoo", "grammar": ["present_continuous"],
     "audio": "Look at the baby panda. It is sleeping on the tree, and its mother is eating bamboo nearby.",
     "qs": [
         {"text": "What is the baby panda doing?", "options": ["Sleeping on the tree", "Eating bamboo", "Climbing the tree", "Drinking water"], "answer": 0, "explain": "原文说 baby panda…is sleeping on the tree。"},
         {"text": "What is the mother panda eating?", "options": ["Bamboo", "Leaves", "Cake", "Fruit"], "answer": 0, "explain": "原文说 its mother is eating bamboo。"},
         {"text": "Where is this scene most probably?", "options": ["At the zoo", "At school", "In the forest home", "In a shop"], "answer": 0, "infer": True, "explain": "看熊猫一家、有游客视角，最可能在动物园。"},
     ]},
    {"grade": 5, "scene": "timetable", "grammar": ["present_simple"],
     "audio": "We have Music on Tuesday and Art on Friday. I like Friday best because I can draw pictures.",
     "qs": [
         {"text": "What class do they have on Tuesday?", "options": ["Music", "Art", "English", "PE"], "answer": 0, "explain": "原文说 Music on Tuesday。"},
         {"text": "Why does the speaker like Friday best?", "options": ["Because he can draw pictures", "Because there is no class", "Because it is Tuesday", "Because he likes music"], "answer": 0, "explain": "原文说 I like Friday best because I can draw pictures。"},
         {"text": "What is the passage mainly about?", "options": ["The speaker's favourite class and timetable", "How to draw pictures", "The school lunch", "Tuesday's homework"], "answer": 0, "infer": True, "explain": "整段在讲星期二的音乐、星期五的美术及最喜欢的课，是课程表与喜好。"},
     ]},
    {"grade": 6, "scene": "letter", "grammar": ["present_simple"],
     "audio": "Dear Grandma, thank you for the scarf. It is warm and I wear it every day. Next month I will visit you with my parents.",
     "qs": [
         {"text": "What did Grandma send?", "options": ["A scarf", "A hat", "A coat", "A glove"], "answer": 0, "explain": "原文说 thank you for the scarf。"},
         {"text": "When will the child visit Grandma?", "options": ["Next month", "Tomorrow", "Last week", "Every day"], "answer": 0, "explain": "原文说 Next month I will visit you。"},
         {"text": "Who is the letter written to?", "options": ["The grandma", "The teacher", "A friend", "The parents"], "answer": 0, "infer": True, "explain": "开头写 Dear Grandma，是给奶奶的信。"},
     ]},
    {"grade": 5, "scene": "notice", "grammar": ["present_simple"],
     "audio": "The reading room is open from Monday to Friday. Please return your books before five o'clock. No food or drinks are allowed.",
     "qs": [
         {"text": "Which days is the reading room open?", "options": ["Monday to Friday", "Every day", "Saturday and Sunday", "Only Friday"], "answer": 0, "explain": "原文说 open from Monday to Friday。"},
         {"text": "By when should books be returned?", "options": ["Before five o'clock", "At noon", "Before nine", "After dinner"], "answer": 0, "explain": "原文说 return your books before five o'clock。"},
         {"text": "What is this text most probably?", "options": ["A library rule board", "A birthday card", "A shopping list", "A weather report"], "answer": 0, "infer": True, "explain": "有阅览室时间、还书、禁止饮食等规定，最可能是阅览室规则牌。"},
     ]},
    {"grade": 6, "scene": "sports_day", "grammar": ["past_simple"],
     "audio": "Our class won the relay race yesterday. Kate ran the last part very fast. Everybody jumped and shouted, and even our strict teacher smiled.",
     "qs": [
         {"text": "What did the class win yesterday?", "options": ["The relay race", "A singing contest", "A math game", "A football match"], "answer": 0, "explain": "原文说 won the relay race yesterday。"},
         {"text": "Who ran the last part?", "options": ["Kate", "The teacher", "The writer", "Nobody"], "answer": 0, "explain": "原文说 Kate ran the last part very fast。"},
         {"text": "How did people feel about the result?", "options": ["Excited and happy", "Very sad", "Bored", "Angry"], "answer": 0, "infer": True, "explain": "大家又跳又喊、老师也笑了，说明很兴奋开心。"},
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
        "sub_type": "listen_passage_multi", "domain": "listening", "module": "listening",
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
    for g in PASSAGES:
        gsize = len(g["qs"])
        for q in g["qs"]:
            infer = is_infer(q["text"], q.get("infer", False))
            rows.append((_content(g, q, gsize, infer, pos=ordn % 4), g["grade"], infer))
            ordn += 1

    dist = Counter(c["listening_level"] for c, _, _ in rows)
    n_infer = sum(1 for _, _, inf in rows if inf)
    print(f"事实源 {len(PASSAGES)} 篇 → {len(rows)} 题 | 难度分布(1/2/3): {dict(sorted(dist.items()))} | 推断题 {n_infer} 道")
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

    # 清旧组（连 group_id 一起按 source 删）
    cur.execute(
        "DELETE FROM question_knowledge_points WHERE question_id IN (SELECT id FROM questions WHERE source=?)",
        (SOURCE,))
    cur.execute("DELETE FROM questions WHERE source=?", (SOURCE,))
    now = datetime.utcnow().isoformat()
    n_q = n_link = 0
    for idx, g in enumerate(PASSAGES, 1):
        gid = f"lstp_{idx:03d}"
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
    print(f"✅ 已导入 {n_q} 道短文听力题（{len(PASSAGES)} 组，挂知识点 {n_link} 条，source={SOURCE}）")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    a = p.parse_args()
    run(apply=a.apply)
