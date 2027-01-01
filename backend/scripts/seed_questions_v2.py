"""
随手练样板题入库脚本（C2-1）· 校验批

将《随手练-样板题样例集.md》的 31 道样例写入 questions 表，供真机预览校验：
- subject='EN'，source='sample_v2'（独立标记，便于识别/回滚）
- content JSON 携带：text/options/images + 听力字段(audio_text/audio_plays/group_id)
  + sub_type(题型模板) + domain(领域) + grammar_topic_codes(关联 113 语法树)
- 幂等：apply 前先清除历史 source='sample_v2' 记录，可反复重跑
- 备份：正式 apply 前请手动备份 ai_learning.db

运行:
  cd backend
  python scripts/seed_questions_v2.py            # dry-run 预览
  python scripts/seed_questions_v2.py --apply    # 写库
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
SOURCE = "sample_v2"


def _options_array_to_obj(options):
    """["A. in", "B. on"] → {"A": "in", "B": "on"}（剥掉字母前缀，适配闯关前端 v-for 对象渲染）"""
    obj = {}
    for item in options or []:
        m = re.match(r"^([A-Z])[.、)\s]\s*(.*)$", item, re.S)
        if m:
            obj[m.group(1)] = m.group(2).strip()
        else:
            obj[item] = item
    return obj


def _build_content(q):
    """将样例数据归一化为闯关契约的 content（options 对象 + answer/explanation 内联）"""
    raw = q["content"]
    content = {
        "text": raw["text"],
        "answer": q["answer"]["correct"],          # 闯关判分读 content.answer
        "explanation": q["answer"]["explanation"],  # 闯关解析读 content.explanation
        "sub_type": q["sub_type"],
        "domain": q["domain"],
        "grammar_topic_codes": q["grammar_topic_codes"],
        "images": raw.get("images", []),
    }
    # 模块归属：听力域题显式标 listening，供独立听力模块条件抽题（新题落库即同步）
    if q["domain"] == "listening":
        content["module"] = "listening"
    if raw.get("options"):
        content["options"] = _options_array_to_obj(raw["options"])
    # 听力字段（前端 ListenPlayer 用）
    if raw.get("audio_text"):
        content["audio_text"] = raw["audio_text"]
        content["audio_plays"] = raw.get("audio_plays", 2)
        if raw.get("group_id"):
            content["group_id"] = raw["group_id"]
    return content


# 领域 → sub_type 归属见 docs/questions/随手练-样板题设计规范.md（24 模板）
# grammar_topic_codes 关联 grammar_topics.code（113 语法树），词法/短语/对话类可为空
SAMPLE_QUESTIONS = [
    # ==================== 领域 A · 语法 ====================
    # 样例 1 · A1 grammar_choice（方位介词）
    {"sub_type": "grammar_choice", "domain": "grammar", "grade": 3, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": ["preposition_03"],
     "content": {"text": "Choose the best answer.（选出最佳答案）\n— Where is my pencil?\n— Look! It's ______ the desk.",
                 "options": ["A. in", "B. on", "C. at", "D. of"], "images": []},
     "answer": {"correct": "B", "explanation": "铅笔在桌面上用方位介词 on（在……上面）。in 表示在里面，at 表示在某地点，of 表示所属关系，都不符合语境。"}},
    # 样例 2 · A1 grammar_choice（三单）
    {"sub_type": "grammar_choice", "domain": "grammar", "grade": 4, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": ["present_simple_03"],
     "content": {"text": "Choose the best answer.（选出最佳答案）\nMy father ______ TV every evening.",
                 "options": ["A. watch", "B. watches", "C. watching", "D. to watch"], "images": []},
     "answer": {"correct": "B", "explanation": "every evening 是一般现在时标志，主语 My father 是第三人称单数，动词用 watches（以 ch 结尾加 -es）。A 忘记三单变化；C 是进行时形式，缺 be 动词；D 是动词不定式，不能单独作谓语。"}},
    # 样例 3 · A2 word_form（不规则复数）
    {"sub_type": "word_form", "domain": "grammar", "grade": 4, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": ["noun_04"],
     "content": {"text": "Choose the correct form.（选出正确的形式）\nLook! Two ______ are swimming in the river.",
                 "options": ["A. fish", "B. fishs", "C. fishes", "D. fishies"], "images": []},
     "answer": {"correct": "A", "explanation": "fish 的复数通常不变，还是 fish。B、D 是错误拼法；C（fishes）只在表示\"多种鱼类\"时使用，本题是两条鱼，不是两种鱼。"}},
    # 样例 4 · A3 tense_fill（不规则过去式）
    {"sub_type": "tense_fill", "domain": "grammar", "grade": 5, "difficulty": 3,
     "question_type": "fill_blank", "grammar_topic_codes": ["past_simple_04"],
     "content": {"text": "Fill in the correct form.（用所给动词的正确形式填空）\nYesterday she ______ (go) to school on foot."},
     "answer": {"correct": "went", "explanation": "Yesterday 是一般过去时标志，go 的过去式是不规则的 went。填 goed 是常见错误——go 不是规则动词。"}},
    # 样例 5 · A4 sentence_pattern（There be 否定）
    {"sub_type": "sentence_pattern", "domain": "grammar", "grade": 5, "difficulty": 3,
     "question_type": "choice", "grammar_topic_codes": ["sent_type_06"],
     "content": {"text": "Choose the correct sentence.（选出转换正确的句子）\n把 \"There are some books on the desk.\" 变成否定句：",
                 "options": ["A. There aren't some books on the desk.", "B. There isn't any books on the desk.",
                             "C. There aren't any books on the desk.", "D. There are no any books on the desk."], "images": []},
     "answer": {"correct": "C", "explanation": "否定句中 some 要变 any，复数 books 配 aren't。A 错在没把 some 变 any；B 错在 isn't 与复数 books 不搭配；D 错在 no 和 any 不能同时用。"}},
    # 样例 6 · A5 error_judgment（三单否定）
    {"sub_type": "error_judgment", "domain": "grammar", "grade": 3, "difficulty": 2,
     "question_type": "judgment", "grammar_topic_codes": ["present_simple_04"],
     "content": {"text": "True or False?（判断句子正误，正确选\"正确\"）\nHe don't like apples."},
     "answer": {"correct": "错误", "explanation": "主语 He 是第三人称单数，否定要用 doesn't：He doesn't like apples。don't 只用于 I / you / we / they。"}},
    # 样例 7 · A6 word_order（疑问句语序）
    {"sub_type": "word_order", "domain": "grammar", "grade": 5, "difficulty": 3,
     "question_type": "choice", "grammar_topic_codes": ["sent_type_03", "basic_pattern_03"],
     "content": {"text": "Put the words in order.（连词成句，选出正确的一项）\nfather / does / what / your / do",
                 "options": ["A. What your father does do?", "B. Does what your father do?",
                             "C. What does your father do?", "D. Your father does what do?"], "images": []},
     "answer": {"correct": "C", "explanation": "特殊疑问句语序：疑问词 What + 助动词 does + 主语 your father + 动词原形 do，即 What does your father do?（你爸爸是做什么工作的？）A 漏了助动词提前；B 疑问词位置错；D 是中文语序直译。"}},

    # ==================== 领域 B · 词法 ====================
    # 样例 8 · B1 word_meaning 中→英
    {"sub_type": "word_meaning", "domain": "vocabulary", "grade": 3, "difficulty": 1,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "Choose the correct word.（选出正确的单词）\n\"雨伞\" 用英语怎么说？",
                 "options": ["A. uniform", "B. uncle", "C. umbrella", "D. under"], "images": []},
     "answer": {"correct": "C", "explanation": "umbrella 意为雨伞。uniform 是校服，uncle 是叔叔，under 是在……下面。这几个词都以 u 开头，注意区分拼写和含义。"}},
    # 样例 9 · B1 word_meaning 英→中
    {"sub_type": "word_meaning", "domain": "vocabulary", "grade": 5, "difficulty": 1,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "Choose the correct meaning.（选出单词的正确意思）\nWhat does \"delicious\" mean?",
                 "options": ["A. 困难的", "B. 美味的", "C. 不同的", "D. 危险的"], "images": []},
     "answer": {"correct": "B", "explanation": "delicious 意为\"美味的\"，如 The cake is delicious.（蛋糕很好吃。）A 是 difficult，C 是 different，D 是 dangerous——都以 d 开头，是常见形近混淆词。"}},
    # 样例 10 · B2 odd_one_out
    {"sub_type": "odd_one_out", "domain": "vocabulary", "grade": 4, "difficulty": 1,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "Which one is different?（选出不同类的一项）",
                 "options": ["A. Monday", "B. Friday", "C. Sunday", "D. January"], "images": []},
     "answer": {"correct": "D", "explanation": "Monday（周一）、Friday（周五）、Sunday（周日）都是星期，January（一月）是月份，所以 D 不同类。"}},
    # 样例 11 · B3 spelling_fill
    {"sub_type": "spelling_fill", "domain": "vocabulary", "grade": 4, "difficulty": 2,
     "question_type": "fill_blank", "grammar_topic_codes": [],
     "content": {"text": "Complete the word.（根据中文提示和首字母补全单词）\nI eat b______（早餐）at seven every morning."},
     "answer": {"correct": "breakfast", "explanation": "早餐 breakfast，注意中间是 ea。常见错误拼成 breafast（ea 颠倒）。"}},
    # 样例 12 · B4 translate_sentence（现在进行时）
    {"sub_type": "translate_sentence", "domain": "grammar", "grade": 4, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": ["present_continuous_04"],
     "content": {"text": "Choose the correct sentence.（选出正确的翻译）\n\"我弟弟正在看电视。\" 用英语怎么说？",
                 "options": ["A. My brother watches TV.", "B. My brother is watching TV.",
                             "C. My brother watch TV.", "D. My brother is watch TV."], "images": []},
     "answer": {"correct": "B", "explanation": "\"正在\"表示现在进行时，结构是 be + V-ing：is watching。A 是一般现在时，丢了\"正在\"；C 三单没加 es 且缺 be 动词；D 有 is 但漏了 -ing。"}},

    # ==================== 领域 C · 短语组合 ====================
    # 样例 13 · C1 collocation
    {"sub_type": "collocation", "domain": "phrase", "grade": 3, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "Choose the best answer.（选出最佳答案）\nI get ______ at six o'clock every morning.",
                 "options": ["A. on", "B. in", "C. up", "D. to"], "images": []},
     "answer": {"correct": "C", "explanation": "get up 是固定搭配，意为\"起床\"，与 every morning（每天早上）语境吻合。get on 是上车，get in 是进入，get to 是到达。"}},
    # 样例 14 · C2 phrase_meaning
    {"sub_type": "phrase_meaning", "domain": "phrase", "grade": 5, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "Choose the correct meaning.（选出短语的正确意思）\nWhat does \"look after\" mean?",
                 "options": ["A. 看后面", "B. 照顾", "C. 寻找", "D. 看起来"], "images": []},
     "answer": {"correct": "B", "explanation": "look after 是固定短语，意为\"照顾\"，如 Look after your little sister.（照顾好你的小妹妹。）A 是逐词直译陷阱；C 是 look for（寻找）；D 是 look 单独的\"看起来\"义。"}},
    # 样例 15 · C3 phrase_in_context
    {"sub_type": "phrase_in_context", "domain": "phrase", "grade": 4, "difficulty": 3,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "Choose the best answer.（选出最佳答案）\n— It's cold outside.（外面很冷。）\n— Please ______ your coat.",
                 "options": ["A. take off", "B. put off", "C. put on", "D. get on"], "images": []},
     "answer": {"correct": "C", "explanation": "外面冷，应该\"穿上\"外套，put on 意为穿上。A（take off 脱下）意思正好相反；B（put off 推迟）和 D（get on 上车）与穿衣语境不符。"}},

    # ==================== 领域 D · 日常对话 ====================
    # 样例 16 · D1 situation_response
    {"sub_type": "situation_response", "domain": "dialogue", "grade": 3, "difficulty": 1,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "What should you say?（这种情况下你应该说什么？）\n别人帮了你，你想表示感谢，你应该说：",
                 "options": ["A. Thank you.", "B. Sorry.", "C. Excuse me.", "D. Never mind."], "images": []},
     "answer": {"correct": "A", "explanation": "表示感谢用 Thank you.（谢谢你）。Sorry 是道歉；Excuse me 是打扰一下/借过；Never mind 是回应别人道歉时说的\"没关系\"。"}},
    # 样例 17 · D2 dialogue_completion
    {"sub_type": "dialogue_completion", "domain": "dialogue", "grade": 3, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "Complete the dialogue.（选择正确的句子补全对话）\nA: Can I have some water?\nB: ______\nA: Thanks.",
                 "options": ["A. You're welcome.", "B. Here you are.", "C. No, you can't.", "D. I'm fine."], "images": []},
     "answer": {"correct": "B", "explanation": "A 请求喝水，B 递水时说 Here you are.（给你），A 才会道谢。A 选项 You're welcome 是回应感谢的，位置反了；C 拒绝的话 A 不会说 Thanks；D 是回答 How are you 的。"}},
    # 样例 18 · D2 dialogue_completion（天气）
    {"sub_type": "dialogue_completion", "domain": "dialogue", "grade": 4, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "Complete the dialogue.（选择正确的句子补全对话）\nA: ______\nB: It's sunny and warm.",
                 "options": ["A. What day is it today?", "B. What's the time?",
                             "C. What's the weather like today?", "D. Where are you going?"], "images": []},
     "answer": {"correct": "C", "explanation": "答语 It's sunny and warm.（晴朗温暖）描述天气，所以问句是 What's the weather like today?（今天天气怎么样？）A 问星期，B 问时间，D 问去向，都与答语不匹配。"}},
    # 样例 19 · D3 qa_match
    {"sub_type": "qa_match", "domain": "grammar", "grade": 4, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": ["sent_type_03"],
     "content": {"text": "Choose the best answer.（选出最佳答案）\n— ______ do you go to school?\n— By bike.",
                 "options": ["A. What", "B. Where", "C. How", "D. When"], "images": []},
     "answer": {"correct": "C", "explanation": "答语 By bike（骑自行车）表示交通方式，用 How 提问。What 问事物，Where 问地点，When 问时间，都与答语不匹配。"}},
    # 样例 20 · D4 next_sentence
    {"sub_type": "next_sentence", "domain": "dialogue", "grade": 3, "difficulty": 1,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "What should you say?（别人这样说，你应该怎么回应？）\n别人对你说：\"Nice to meet you.\"",
                 "options": ["A. I'm fine.", "B. Nice to meet you, too.", "C. Goodbye.", "D. Sorry."], "images": []},
     "answer": {"correct": "B", "explanation": "初次见面对方说\"很高兴认识你\"，回应要说 Nice to meet you, too.（我也很高兴认识你。）A 是回答 How are you 的；C 是道别；D 是道歉。"}},

    # ==================== 领域 E · 综合 ====================
    # 样例 21 · E1 reading_mini
    {"sub_type": "reading_mini", "domain": "reading", "grade": 4, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": ["present_simple_02"],
     "content": {"text": "Read and answer.（阅读短文，回答问题）\nTom is 9 years old. He likes playing football. He often plays football with his friends after school.\n\nWhat does Tom often do after school?",
                 "options": ["A. He watches TV.", "B. He does homework.", "C. He plays basketball.", "D. He plays football."], "images": []},
     "answer": {"correct": "D", "explanation": "短文第三句说 He often plays football with his friends after school.（放学后他常和朋友踢足球），所以选 D。A、B 文中未提到；C 是球类同类词干扰（basketball ≠ football）。"}},

    # ==================== 领域 F · 听力（TTS 合成）====================
    # 样例 22 · F1 listen_word
    {"sub_type": "listen_word", "domain": "listening", "grade": 4, "difficulty": 1,
     "question_type": "choice", "grammar_topic_codes": [],
     "content": {"text": "Listen and choose.（听录音，选出你听到的单词）",
                 "audio_text": "She has a new sheep.", "audio_plays": 2,
                 "options": ["A. ship", "B. shop", "C. sheep", "D. shape"], "images": []},
     "answer": {"correct": "C", "explanation": "录音中是 sheep（绵羊，长音 /iː/）。ship 是轮船（短音 /ɪ/），shop 是商店，shape 是形状。注意长短元音的区分。"}},
    # 样例 23 · F2 listen_response
    {"sub_type": "listen_response", "domain": "listening", "grade": 3, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": ["sent_type_03"],
     "content": {"text": "Listen and choose the response.（听录音，选出正确的应答）",
                 "audio_text": "How old are you?", "audio_plays": 2,
                 "options": ["A. I'm fine, thank you.", "B. I'm ten years old.", "C. I'm a student.", "D. Yes, I am."], "images": []},
     "answer": {"correct": "B", "explanation": "How old are you? 问年龄，回答用 I'm ten years old.。A 是回答 How are you 的；C 是回答 What do you do 的；D 是回答 Are you... 一般疑问句的。"}},
    # 样例 24 · F2 listen_response（would like）
    {"sub_type": "listen_response", "domain": "listening", "grade": 5, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": ["verb_06"],
     "content": {"text": "Listen and choose the response.（听录音，选出正确的应答）",
                 "audio_text": "What would you like for lunch?", "audio_plays": 2,
                 "options": ["A. Yes, please.", "B. It's twelve o'clock.", "C. I'd like some noodles.", "D. I like rice."], "images": []},
     "answer": {"correct": "C", "explanation": "What would you like for lunch?（午饭你想吃什么？）用 I'd like some noodles.（我想吃面条。）回答。A 是接受提议的应答；B 答时间；D 是一般现在时的喜好陈述，与 would like 的即时询问不匹配。"}},
    # 样例 25 · F3 listen_judge
    {"sub_type": "listen_judge", "domain": "listening", "grade": 3, "difficulty": 2,
     "question_type": "judgment", "grammar_topic_codes": ["preposition_03"],
     "content": {"text": "Listen and judge.（听录音，判断所听内容与屏幕上的句子是否一致）\nThe cat is under the chair.",
                 "audio_text": "The cat is on the chair.", "audio_plays": 2},
     "answer": {"correct": "错误", "explanation": "录音说的是 on the chair（在椅子上），屏幕句子是 under the chair（在椅子下），方位介词不同，所以不一致。"}},
    # 样例 26 · F4 listen_passage
    {"sub_type": "listen_passage", "domain": "listening", "grade": 4, "difficulty": 2,
     "question_type": "choice", "grammar_topic_codes": ["present_simple_02"],
     "content": {"text": "Listen to the passage and answer.（听短文，回答问题）\nQuestion: What color is Tom's new bag?",
                 "audio_text": "Tom is my good friend. He is nine years old. He has a new schoolbag. The bag is blue and white. He likes it very much.",
                 "audio_plays": 2,
                 "options": ["A. It's blue and white.", "B. It's red and white.", "C. It's blue and black.", "D. It's green."], "images": []},
     "answer": {"correct": "A", "explanation": "短文中说 The bag is blue and white.（书包是蓝白相间的），所以选 A。B、C 是颜色词部分替换的干扰项，听时要抓住完整搭配。"}},
    # 样例 27~28 · F5 listen_dialogue（group_id 共享音频，一组两问）
    {"sub_type": "listen_dialogue", "domain": "listening", "grade": 5, "difficulty": 3,
     "question_type": "choice", "grammar_topic_codes": ["future_simple_03"],
     "content": {"text": "Listen to the dialogue and answer.（听对话，回答问题）\nQuestion: What is Amy going to do on Saturday morning?",
                 "audio_text": "Mike: Hi, Amy. What are you going to do this weekend?\nAmy: I'm going to visit my grandma on Saturday morning.\nMike: Great! What about Saturday afternoon?\nAmy: I'm going to the bookstore. I want to buy some storybooks.\nMike: Can I go with you?\nAmy: Sure! Let's meet at 2 o'clock at the school gate.",
                 "audio_plays": 2, "group_id": "listen_g001",
                 "options": ["A. She's going to the bookstore.", "B. She's going to visit her grandma.",
                             "C. She's going to buy storybooks.", "D. She's going to meet Mike."], "images": []},
     "answer": {"correct": "B", "explanation": "对话第二句 Amy 说 I'm going to visit my grandma on Saturday morning.（周六上午去看奶奶）。A、C 都是周六下午的计划（时间错位陷阱）；D 是 Mike 的请求，不是 Amy 上午的安排。"}},
    {"sub_type": "listen_dialogue", "domain": "listening", "grade": 5, "difficulty": 3,
     "question_type": "choice", "grammar_topic_codes": ["future_simple_03"],
     "content": {"text": "Listen to the dialogue and answer.（听对话，回答问题）\nQuestion: Where will Mike and Amy meet?",
                 "audio_text": "Mike: Hi, Amy. What are you going to do this weekend?\nAmy: I'm going to visit my grandma on Saturday morning.\nMike: Great! What about Saturday afternoon?\nAmy: I'm going to the bookstore. I want to buy some storybooks.\nMike: Can I go with you?\nAmy: Sure! Let's meet at 2 o'clock at the school gate.",
                 "audio_plays": 2, "group_id": "listen_g001",
                 "options": ["A. At the bookstore.", "B. At Amy's grandma's home.", "C. At the school gate.", "D. At two o'clock."], "images": []},
     "answer": {"correct": "C", "explanation": "最后一句 Amy 说 Let's meet at 2 o'clock at the school gate.（两点在校门口见），问地点所以选 C。D 是时间不是地点（陷阱项）；A 是下午的目的地不是集合点；B 是上午要去的地方。"}},
    # 样例 29~31 · F6 listen_passage_multi（group_id 共享音频，一组三问：细节→归属→主旨）
    {"sub_type": "listen_passage_multi", "domain": "listening", "grade": 6, "difficulty": 3,
     "question_type": "choice", "grammar_topic_codes": ["past_simple_02"],
     "content": {"text": "Listen to the passage and answer.（听短文，回答问题）\nQuestion: How was the weather last Sunday?",
                 "audio_text": "Last Sunday, the weather was sunny. Lily got up at seven in the morning. After breakfast, she went to the park with her parents. There were many people in the park. Some children were flying kites near the lake. Lily's father sat under a big tree and read a newspaper. Her mother took many photos of the beautiful flowers. Lily played with a little dog for a long time. They went home at about four in the afternoon. Everyone was tired but happy.",
                 "audio_plays": 2, "group_id": "listen_g002",
                 "options": ["A. It was rainy.", "B. It was sunny.", "C. It was cloudy.", "D. It was windy."], "images": []},
     "answer": {"correct": "B", "explanation": "短文第一句就说 the weather was sunny（天气晴朗）。A、C、D 都是天气词干扰，听开头就要抓住关键信息。"}},
    {"sub_type": "listen_passage_multi", "domain": "listening", "grade": 6, "difficulty": 3,
     "question_type": "choice", "grammar_topic_codes": ["past_simple_02"],
     "content": {"text": "Listen to the passage and answer.（听短文，回答问题）\nQuestion: What did Lily's mother do in the park?",
                 "audio_text": "Last Sunday, the weather was sunny. Lily got up at seven in the morning. After breakfast, she went to the park with her parents. There were many people in the park. Some children were flying kites near the lake. Lily's father sat under a big tree and read a newspaper. Her mother took many photos of the beautiful flowers. Lily played with a little dog for a long time. They went home at about four in the afternoon. Everyone was tired but happy.",
                 "audio_plays": 2, "group_id": "listen_g002",
                 "options": ["A. She flew kites near the lake.", "B. She read a newspaper.",
                             "C. She took photos of the flowers.", "D. She played with a little dog."], "images": []},
     "answer": {"correct": "C", "explanation": "短文中说 Her mother took many photos of the beautiful flowers.（妈妈拍了很多漂亮花的照片）。B 是爸爸做的事；D 是 Lily 做的事；A 是公园里其他孩子做的事——每个人物的行动都不能张冠李戴。"}},
    {"sub_type": "listen_passage_multi", "domain": "listening", "grade": 6, "difficulty": 3,
     "question_type": "choice", "grammar_topic_codes": ["past_simple_02"],
     "content": {"text": "Listen to the passage and answer.（听短文，回答问题）\nQuestion: What is the best title for the passage?（给短文选最好的标题）",
                 "audio_text": "Last Sunday, the weather was sunny. Lily got up at seven in the morning. After breakfast, she went to the park with her parents. There were many people in the park. Some children were flying kites near the lake. Lily's father sat under a big tree and read a newspaper. Her mother took many photos of the beautiful flowers. Lily played with a little dog for a long time. They went home at about four in the afternoon. Everyone was tired but happy.",
                 "audio_plays": 2, "group_id": "listen_g002",
                 "options": ["A. A Busy School Day", "B. Lily's Little Dog", "C. A Sunny Morning at School", "D. A Happy Day in the Park"], "images": []},
     "answer": {"correct": "D", "explanation": "短文讲的是 Lily 上周日和家人在公园度过的快乐一天（结尾 Everyone was tired but happy），所以最佳标题是 A Happy Day in the Park。B 只是其中一个细节，不能概括全文；A、C 把地点说成学校，与短文不符。"}},
]


def get_teacher_id(cur):
    cur.execute("SELECT id FROM users WHERE role='teacher' LIMIT 1")
    row = cur.fetchone()
    return row[0] if row else None


def validate():
    """入库前结构校验"""
    errors = []
    valid_types = {"choice", "fill_blank", "judgment"}
    listening_subs = {"listen_word", "listen_response", "listen_judge", "listen_passage",
                      "listen_dialogue", "listen_passage_multi"}
    for i, q in enumerate(SAMPLE_QUESTIONS, 1):
        if q["question_type"] not in valid_types:
            errors.append(f"#{i} question_type 非法: {q['question_type']}")
        if q["question_type"] == "choice" and not q["content"].get("options"):
            errors.append(f"#{i} choice 题缺 options")
        if q["sub_type"] in listening_subs and not q["content"].get("audio_text"):
            errors.append(f"#{i} 听力题缺 audio_text")
        if not q["answer"].get("correct"):
            errors.append(f"#{i} 缺 answer.correct")
        if not q["answer"].get("explanation"):
            errors.append(f"#{i} 缺 answer.explanation")
    return errors


def run(apply: bool):
    errs = validate()
    if errs:
        print("❌ 校验失败：")
        for e in errs:
            print("  " + e)
        sys.exit(1)

    # 统计
    by_type = {}
    by_domain = {}
    groups = set()
    for q in SAMPLE_QUESTIONS:
        by_type[q["sub_type"]] = by_type.get(q["sub_type"], 0) + 1
        by_domain[q["domain"]] = by_domain.get(q["domain"], 0) + 1
        if q["content"].get("group_id"):
            groups.add(q["content"]["group_id"])
    print(f"样例总数: {len(SAMPLE_QUESTIONS)} | 题型模板: {len(by_type)} | 听力组: {len(groups)}")
    print(f"  按领域: {by_domain}")
    print(f"  按题型: {by_type}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    teacher_id = get_teacher_id(cur)
    if not teacher_id:
        print("❌ 未找到教师用户（created_by 非空约束）")
        sys.exit(1)

    # 幂等：清除历史 sample_v2
    cur.execute("SELECT COUNT(*) FROM questions WHERE source=?", (SOURCE,))
    old = cur.fetchone()[0]
    if old:
        if not apply:
            print(f"  [dry-run] 将清除历史 {SOURCE} 记录 {old} 条后重新导入")
        else:
            cur.execute("DELETE FROM questions WHERE source=?", (SOURCE,))
            print(f"  已清除历史 {SOURCE} 记录 {old} 条")

    if not apply:
        print("\n[dry-run] 未写库。加 --apply 正式导入。")
        conn.close()
        return

    now = datetime.utcnow().isoformat()
    n = 0
    for q in SAMPLE_QUESTIONS:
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
        n += 1
    conn.commit()
    conn.close()
    print(f"✅ 已导入 {n} 道样例题（source={SOURCE}）")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    args = parser.parse_args()
    run(apply=args.apply)
