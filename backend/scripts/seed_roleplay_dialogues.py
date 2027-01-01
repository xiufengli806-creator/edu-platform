#!/usr/bin/env python3
"""
导入 PU0 课文角色扮演对话脚本（Phase 3D）
为 PU0 的 9 个 Unit 各创建一条 dimension='text' 的知识点，content_items 存对话脚本 JSON。
幂等：已存在同 code 的记录时更新内容，可重复执行。
用法：在 backend 目录下运行 python scripts/seed_roleplay_dialogues.py，或用 DB_PATH 环境变量指定库文件。
"""
import os
import sqlite3
import uuid
import json
from datetime import datetime
from pathlib import Path

# 默认取脚本所在仓库的 backend/ai_learning.db，可用环境变量 DB_PATH 覆盖（服务器部署用）
DB_PATH = os.environ.get("DB_PATH") or str(Path(__file__).resolve().parent.parent / "ai_learning.db")

# ============ 9 段对话脚本 ============
DIALOGUES = [
    {
        "unit": "U01",
        "name": "U1 Friends and Family - Meet My Family",
        "content": {
            "title": "Unit 1: Meet My Family",
            "roles": [
                {"id": "narrator", "name": "旁白", "is_narrator": True},
                {"id": "tom", "name": "Tom"},
                {"id": "amy", "name": "Amy"},
            ],
            "lines": [
                {"role": "narrator", "en": "Tom and Amy are in the park.", "zh": "汤姆和艾米在公园里。"},
                {"role": "tom", "en": "Hi Amy! This is my sister.", "zh": "嗨，艾米！这是我的姐姐。", "target_words": ["hi", "this", "sister"]},
                {"role": "amy", "en": "Hello! She is very young.", "zh": "你好！她很年轻。", "target_words": ["hello", "very", "young"]},
                {"role": "tom", "en": "Yes! She is six years old.", "zh": "是的！她六岁了。", "target_words": ["yes", "six", "years", "old"]},
                {"role": "amy", "en": "How old are you, Tom?", "zh": "你几岁了，汤姆？", "target_words": ["how", "old", "you"]},
                {"role": "tom", "en": "I am seven years old.", "zh": "我七岁了。", "target_words": ["seven", "years", "old"]},
                {"role": "amy", "en": "These are my brothers.", "zh": "这些是我的兄弟们。", "target_words": ["these", "my", "brothers"]},
                {"role": "tom", "en": "They are very happy!", "zh": "他们很快乐！", "target_words": ["they", "very", "happy"]},
            ],
        },
    },
    {
        "unit": "U02",
        "name": "U2 At School - What Is This?",
        "content": {
            "title": "Unit 2: At School",
            "roles": [
                {"id": "narrator", "name": "旁白", "is_narrator": True},
                {"id": "teacher", "name": "Miss Li"},
                {"id": "leo", "name": "Leo"},
            ],
            "lines": [
                {"role": "narrator", "en": "Leo is in the classroom.", "zh": "利奥在教室里。"},
                {"role": "teacher", "en": "Good morning, Leo!", "zh": "早上好，利奥！", "target_words": ["good", "morning"]},
                {"role": "leo", "en": "Good morning, Miss Li!", "zh": "早上好，李老师！", "target_words": ["good", "morning"]},
                {"role": "teacher", "en": "What are they?", "zh": "它们是什么？", "target_words": ["what", "they"]},
                {"role": "leo", "en": "They are pencils.", "zh": "它们是铅笔。", "target_words": ["they", "pencils"]},
                {"role": "teacher", "en": "Are they blue pencils?", "zh": "它们是蓝色的铅笔吗？", "target_words": ["they", "blue", "pencils"]},
                {"role": "leo", "en": "Yes, they are!", "zh": "是的，它们是！", "target_words": ["yes", "they"]},
                {"role": "teacher", "en": "Where are the books?", "zh": "书在哪里？", "target_words": ["where", "books"]},
                {"role": "leo", "en": "They are on the desk!", "zh": "它们在桌子上！", "target_words": ["they", "desk"]},
            ],
        },
    },
    {
        "unit": "U03",
        "name": "U3 Food and Drink - I Like Apples",
        "content": {
            "title": "Unit 3: I Like Apples",
            "roles": [
                {"id": "narrator", "name": "旁白", "is_narrator": True},
                {"id": "mum", "name": "Mum"},
                {"id": "lily", "name": "Lily"},
            ],
            "lines": [
                {"role": "narrator", "en": "Lily and Mum are in the kitchen.", "zh": "莉莉和妈妈在厨房里。"},
                {"role": "mum", "en": "Do you like apples?", "zh": "你喜欢苹果吗？", "target_words": ["you", "like", "apples"]},
                {"role": "lily", "en": "Yes, I like apples!", "zh": "是的，我喜欢苹果！", "target_words": ["yes", "like", "apples"]},
                {"role": "mum", "en": "Do you like bananas?", "zh": "你喜欢香蕉吗？", "target_words": ["you", "like", "bananas"]},
                {"role": "lily", "en": "No, I don't like bananas.", "zh": "不，我不喜欢香蕉。", "target_words": ["don't", "like", "bananas"]},
                {"role": "mum", "en": "There are some grapes.", "zh": "有一些葡萄。", "target_words": ["there", "some", "grapes"]},
                {"role": "lily", "en": "I like grapes! They are green.", "zh": "我喜欢葡萄！它们是绿色的。", "target_words": ["like", "grapes", "green"]},
                {"role": "mum", "en": "There is a big watermelon too.", "zh": "还有一个大西瓜。", "target_words": ["there", "big", "watermelon"]},
            ],
        },
    },
    {
        "unit": "U04",
        "name": "U4 My Room - This Is My Room",
        "content": {
            "title": "Unit 4: My Room",
            "roles": [
                {"id": "narrator", "name": "旁白", "is_narrator": True},
                {"id": "jack", "name": "Jack"},
                {"id": "emma", "name": "Emma"},
            ],
            "lines": [
                {"role": "narrator", "en": "Jack is showing his room to Emma.", "zh": "杰克在给艾玛看他的房间。"},
                {"role": "jack", "en": "This is my room.", "zh": "这是我的房间。", "target_words": ["this", "my", "room"]},
                {"role": "emma", "en": "It is very big!", "zh": "它很大！", "target_words": ["very", "big"]},
                {"role": "jack", "en": "I have got a new desk.", "zh": "我有一张新书桌。", "target_words": ["have", "got", "new", "desk"]},
                {"role": "emma", "en": "Where is your ball?", "zh": "你的球在哪里？", "target_words": ["where", "your", "ball"]},
                {"role": "jack", "en": "It is under the bed.", "zh": "它在床下面。", "target_words": ["under", "bed"]},
                {"role": "emma", "en": "These are nice toys!", "zh": "这些玩具真好看！", "target_words": ["these", "nice", "toys"]},
                {"role": "jack", "en": "I have got a lot of toys!", "zh": "我有很多玩具！", "target_words": ["have", "got", "lot", "toys"]},
            ],
        },
    },
    {
        "unit": "U05",
        "name": "U5 Let's Play - Can You Ride a Bike?",
        "content": {
            "title": "Unit 5: Let's Play",
            "roles": [
                {"id": "narrator", "name": "旁白", "is_narrator": True},
                {"id": "sam", "name": "Sam"},
                {"id": "mia", "name": "Mia"},
            ],
            "lines": [
                {"role": "narrator", "en": "Sam and Mia are in the park.", "zh": "山姆和米娅在公园里。"},
                {"role": "sam", "en": "Let's play! Can you ride a bike?", "zh": "我们玩吧！你会骑自行车吗？", "target_words": ["play", "ride", "bike"]},
                {"role": "mia", "en": "Yes, I can! I can ride fast.", "zh": "是的，我会！我能骑得很快。", "target_words": ["yes", "ride", "fast"]},
                {"role": "sam", "en": "Can you fly a kite?", "zh": "你会放风筝吗？", "target_words": ["fly", "kite"]},
                {"role": "mia", "en": "No, I can't fly a kite.", "zh": "不，我不会放风筝。", "target_words": ["fly", "kite"]},
                {"role": "sam", "en": "How many balls have you got?", "zh": "你有几个球？", "target_words": ["how", "many", "balls"]},
                {"role": "mia", "en": "I have got five balls!", "zh": "我有五个球！", "target_words": ["five", "balls"]},
                {"role": "sam", "en": "Let's play with the ball!", "zh": "我们一起玩球吧！", "target_words": ["play", "ball"]},
            ],
        },
    },
    {
        "unit": "U06",
        "name": "U6 My Toys - My Favourite Toy",
        "content": {
            "title": "Unit 6: My Favourite Toy",
            "roles": [
                {"id": "narrator", "name": "旁白", "is_narrator": True},
                {"id": "ben", "name": "Ben"},
                {"id": "kate", "name": "Kate"},
            ],
            "lines": [
                {"role": "narrator", "en": "Ben and Kate are talking about toys.", "zh": "本和凯特在聊玩具。"},
                {"role": "ben", "en": "I have got a new train.", "zh": "我有一辆新火车。", "target_words": ["have", "got", "new", "train"]},
                {"role": "kate", "en": "Is it long?", "zh": "它长吗？", "target_words": ["long"]},
                {"role": "ben", "en": "Yes, it is long and it has got four boxes.", "zh": "是的，它很长，有四个箱子。", "target_words": ["long", "four", "boxes"]},
                {"role": "kate", "en": "I have got a camera.", "zh": "我有一个照相机。", "target_words": ["have", "got", "camera"]},
                {"role": "ben", "en": "Is it your favourite toy?", "zh": "它是你最喜欢的玩具吗？", "target_words": ["your", "favourite", "toy"]},
                {"role": "kate", "en": "Yes! My camera is my favourite toy.", "zh": "是的！我的照相机是我最喜欢的玩具。", "target_words": ["camera", "favourite", "toy"]},
                {"role": "ben", "en": "My train is my favourite toy too!", "zh": "我的火车也是我最喜欢的玩具！", "target_words": ["train", "favourite", "toy"]},
            ],
        },
    },
    {
        "unit": "U07",
        "name": "U7 Sports Day - Sports Day",
        "content": {
            "title": "Unit 7: Sports Day",
            "roles": [
                {"id": "narrator", "name": "旁白", "is_narrator": True},
                {"id": "coach", "name": "Coach"},
                {"id": "max", "name": "Max"},
            ],
            "lines": [
                {"role": "narrator", "en": "It is sports day at school.", "zh": "今天是学校的运动日。"},
                {"role": "coach", "en": "Can you run fast, Max?", "zh": "你能跑得快吗，马克斯？", "target_words": ["run", "fast"]},
                {"role": "max", "en": "Yes, I can run very fast!", "zh": "是的，我能跑得很快！", "target_words": ["yes", "run", "very", "fast"]},
                {"role": "coach", "en": "Can you jump high?", "zh": "你能跳得高吗？", "target_words": ["jump", "high"]},
                {"role": "max", "en": "No, I can't jump high.", "zh": "不，我跳不高。", "target_words": ["jump", "high"]},
                {"role": "coach", "en": "Come on! Try again!", "zh": "加油！再试一次！", "target_words": ["come", "try", "again"]},
                {"role": "max", "en": "I can swim well too!", "zh": "我游泳也游得好！", "target_words": ["swim", "well"]},
                {"role": "coach", "en": "Well done! Good job!", "zh": "做得好！干得好！", "target_words": ["well", "done", "good", "job"]},
                {"role": "max", "en": "Let's play football!", "zh": "我们踢足球吧！", "target_words": ["play", "football"]},
            ],
        },
    },
    {
        "unit": "U08",
        "name": "U8 At Home - What Are They Doing?",
        "content": {
            "title": "Unit 8: At Home",
            "roles": [
                {"id": "narrator", "name": "旁白", "is_narrator": True},
                {"id": "dad", "name": "Dad"},
                {"id": "zoe", "name": "Zoe"},
            ],
            "lines": [
                {"role": "narrator", "en": "Zoe and Dad are at home.", "zh": "佐伊和爸爸在家里。"},
                {"role": "dad", "en": "What are you doing, Zoe?", "zh": "你在干什么，佐伊？", "target_words": ["what", "you", "doing"]},
                {"role": "zoe", "en": "I am reading a book.", "zh": "我在读书。", "target_words": ["reading", "book"]},
                {"role": "dad", "en": "What is Mum doing?", "zh": "妈妈在干什么？", "target_words": ["what", "doing"]},
                {"role": "zoe", "en": "She is eating in the living room.", "zh": "她在客厅吃东西。", "target_words": ["eating", "living", "room"]},
                {"role": "dad", "en": "Is she drinking juice?", "zh": "她在喝果汁吗？", "target_words": ["drinking", "juice"]},
                {"role": "zoe", "en": "No, she is drinking water.", "zh": "不，她在喝水。", "target_words": ["drinking", "water"]},
                {"role": "dad", "en": "They are playing in the garden.", "zh": "他们在花园里玩。", "target_words": ["playing", "garden"]},
            ],
        },
    },
    {
        "unit": "U09",
        "name": "U9 Happy Birthday - Happy Birthday!",
        "content": {
            "title": "Unit 9: Happy Birthday!",
            "roles": [
                {"id": "narrator", "name": "旁白", "is_narrator": True},
                {"id": "anna", "name": "Anna"},
                {"id": "peter", "name": "Peter"},
            ],
            "lines": [
                {"role": "narrator", "en": "It is Anna's birthday party.", "zh": "今天是安娜的生日派对。"},
                {"role": "peter", "en": "Happy Birthday, Anna!", "zh": "生日快乐，安娜！", "target_words": ["happy", "birthday"]},
                {"role": "anna", "en": "Thank you, Peter!", "zh": "谢谢你，彼得！", "target_words": ["thank", "you"]},
                {"role": "peter", "en": "This is for you.", "zh": "这是给你的。", "target_words": ["this", "you"]},
                {"role": "anna", "en": "How old are you, Peter?", "zh": "你几岁了，彼得？", "target_words": ["how", "old", "you"]},
                {"role": "peter", "en": "I am eight years old.", "zh": "我八岁了。", "target_words": ["eight", "years", "old"]},
                {"role": "anna", "en": "Let's sing the birthday song!", "zh": "我们唱生日歌吧！", "target_words": ["sing", "birthday", "song"]},
                {"role": "peter", "en": "Let's eat the cake!", "zh": "我们吃蛋糕吧！", "target_words": ["eat", "cake"]},
                {"role": "anna", "en": "Make a wish and blow out the candles!", "zh": "许个愿，吹灭蜡烛！", "target_words": ["make", "wish", "blow", "candles"]},
            ],
        },
    },
]


def main():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    now = datetime.utcnow().isoformat()
    count = 0

    for d in DIALOGUES:
        code = f"EN-PU0-T-{d['unit']}"
        # 检查是否已存在
        cursor.execute("SELECT id FROM knowledge_points WHERE code = ?", (code,))
        existing = cursor.fetchone()
        if existing:
            # 更新内容
            cursor.execute(
                "UPDATE knowledge_points SET name = ?, content_items = ?, updated_at = ? WHERE code = ?",
                (d["name"], json.dumps(d["content"], ensure_ascii=False), now, code),
            )
            print(f"  已更新: {code} ({d['name']})")
        else:
            kp_id = str(uuid.uuid4())
            cursor.execute(
                """INSERT INTO knowledge_points
                   (id, subject, name, code, dimension, curriculum, level, unit, stage, content_items, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    kp_id,
                    "EN",
                    d["name"],
                    code,
                    "text",
                    "Power Up",
                    "PU0",
                    d["unit"],
                    1,
                    json.dumps(d["content"], ensure_ascii=False),
                    now,
                    now,
                ),
            )
            count += 1
            print(f"  新增: {code} -> {kp_id}")

    conn.commit()
    conn.close()
    print(f"\n完成：新增 {count} 条，共 {len(DIALOGUES)} 个对话脚本。")


if __name__ == "__main__":
    main()
