"""
AI 批量生成主题词库

用法：
  python scripts/generate_vocab_books.py              # 生成全部主题
  python scripts/generate_vocab_books.py animals      # 只生成指定主题
  python scripts/generate_vocab_books.py --dry-run    # 预览不执行
"""
import asyncio
import json
import sys
import os
import uuid
import re
from datetime import datetime

# 添加项目路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import openai
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

API_KEY = os.getenv("AI_API_KEY", "")
API_URL = os.getenv("AI_API_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
MODEL = os.getenv("AI_MODEL", "qwen-plus")

client = openai.AsyncOpenAI(api_key=API_KEY, base_url=API_URL)

# ============ 主题定义 ============

THEMES = [
    # ---- 生活场景 (life) ----
    {"topic": "my_home", "name": "我的家", "category": "life", "emoji": "🏠", "difficulty": 1,
     "desc": "房间、家具、家电、日常家务活动"},
    {"topic": "at_school", "name": "学校里", "category": "life", "emoji": "🏫", "difficulty": 1,
     "desc": "教室物品、课程名称、校园活动"},
    {"topic": "shopping", "name": "逛商场", "category": "life", "emoji": "🛒", "difficulty": 2,
     "desc": "购物、商品、价格、付款"},
    {"topic": "kitchen", "name": "厨房小帮手", "category": "life", "emoji": "🍳", "difficulty": 1,
     "desc": "厨具、烹饪动作、调味料"},
    {"topic": "doctor", "name": "看医生", "category": "life", "emoji": "🏥", "difficulty": 2,
     "desc": "身体部位、常见症状、医疗用语"},
    {"topic": "transport", "name": "出行交通", "category": "life", "emoji": "🚌", "difficulty": 1,
     "desc": "交通工具、方向指令、路况描述"},
    {"topic": "beach", "name": "去海边", "category": "life", "emoji": "🏖️", "difficulty": 2,
     "desc": "沙滩、海洋生物、度假活动"},
    {"topic": "amusement_park", "name": "游乐园", "category": "life", "emoji": "🎪", "difficulty": 1,
     "desc": "游乐设施、感受表达、排队用语"},

    # ---- 自然与科学 (nature) ----
    {"topic": "animals", "name": "动物王国", "category": "nature", "emoji": "🐾", "difficulty": 1,
     "desc": "常见动物、分类、习性、叫声"},
    {"topic": "plants", "name": "花草树木", "category": "nature", "emoji": "🌸", "difficulty": 2,
     "desc": "植物名称、花园、四季变化"},
    {"topic": "weather", "name": "天气与四季", "category": "nature", "emoji": "🌤️", "difficulty": 1,
     "desc": "天气现象、季节、穿衣建议"},
    {"topic": "earth_space", "name": "地球与太空", "category": "nature", "emoji": "🌍", "difficulty": 3,
     "desc": "地形、星球、自然现象"},
    {"topic": "minerals", "name": "石头与矿物", "category": "nature", "emoji": "💎", "difficulty": 3,
     "desc": "宝石、材料、质地描述"},

    # ---- 人文社会 (culture) ----
    {"topic": "family", "name": "家庭成员", "category": "culture", "emoji": "👨‍👩‍👧‍👦", "difficulty": 1,
     "desc": "亲属称谓、家庭活动、关系描述"},
    {"topic": "greetings", "name": "问候与礼貌", "category": "culture", "emoji": "👋", "difficulty": 1,
     "desc": "打招呼、道歉、感谢、告别"},
    {"topic": "jobs", "name": "职业大百科", "category": "culture", "emoji": "👩‍🍳", "difficulty": 2,
     "desc": "各种职业、工作场所、工具"},
    {"topic": "festivals", "name": "节日与庆典", "category": "culture", "emoji": "🎉", "difficulty": 2,
     "desc": "中外节日、习俗、祝福语"},
    {"topic": "friendship", "name": "交朋友", "category": "culture", "emoji": "🤝", "difficulty": 1,
     "desc": "性格品质、兴趣爱好、社交用语"},
    {"topic": "emotions", "name": "情绪与感受", "category": "culture", "emoji": "😊", "difficulty": 2,
     "desc": "开心、难过、害怕、骄傲等情绪"},

    # ---- 日常生活 (daily) ----
    {"topic": "fruits_vegs", "name": "水果蔬菜", "category": "daily", "emoji": "🍎", "difficulty": 1,
     "desc": "水果蔬菜名称、味道、营养"},
    {"topic": "food", "name": "美食天地", "category": "daily", "emoji": "🍔", "difficulty": 1,
     "desc": "菜系、口味、点餐用语"},
    {"topic": "clothing", "name": "穿衣打扮", "category": "daily", "emoji": "👕", "difficulty": 1,
     "desc": "衣物名称、颜色搭配、季节穿着"},
    {"topic": "sports", "name": "运动与游戏", "category": "daily", "emoji": "🏃", "difficulty": 1,
     "desc": "球类运动、规则、比赛用语"},
    {"topic": "music", "name": "音乐与舞蹈", "category": "daily", "emoji": "🎵", "difficulty": 2,
     "desc": "乐器、节奏、表演用语"},
    {"topic": "art_craft", "name": "画画与手工", "category": "daily", "emoji": "🎨", "difficulty": 2,
     "desc": "美术工具、动作、作品描述"},

    # ---- 基础知识 (basic) ----
    {"topic": "numbers", "name": "数字与计算", "category": "basic", "emoji": "🔢", "difficulty": 1,
     "desc": "基数、序数、简单运算"},
    {"topic": "time", "name": "时间与日历", "category": "basic", "emoji": "📅", "difficulty": 1,
     "desc": "年月日、星期、时刻表达"},
    {"topic": "shapes", "name": "形状与大小", "category": "basic", "emoji": "📐", "difficulty": 1,
     "desc": "几何形状、比较级、空间方位"},
    {"topic": "colors", "name": "颜色世界", "category": "basic", "emoji": "🎨", "difficulty": 1,
     "desc": "基础颜色、混合色、描述搭配"},
    {"topic": "measurement", "name": "度量与单位", "category": "basic", "emoji": "📏", "difficulty": 2,
     "desc": "长短、重量、容量单位"},

    # ---- 特色主题 (fun) ----
    {"topic": "superheroes", "name": "超级英雄", "category": "fun", "emoji": "🦸", "difficulty": 2,
     "desc": "超能力、正义、英雄故事用语"},
    {"topic": "magic", "name": "魔法世界", "category": "fun", "emoji": "🧙", "difficulty": 2,
     "desc": "魔咒、奇幻生物、魔法物品"},
    {"topic": "world_tour", "name": "环游世界", "category": "fun", "emoji": "🌏", "difficulty": 2,
     "desc": "国家、地标、文化习俗"},
    {"topic": "tech", "name": "科技与生活", "category": "fun", "emoji": "📱", "difficulty": 2,
     "desc": "电子设备、APP操作、网络用语"},
    {"topic": "pets", "name": "宠物乐园", "category": "fun", "emoji": "🐶", "difficulty": 1,
     "desc": "照顾宠物、习性、宠物用品"},
    {"topic": "camping", "name": "露营探险", "category": "fun", "emoji": "🏕️", "difficulty": 2,
     "desc": "户外装备、自然探索、露营活动"},
]


# ============ AI 生成 ============

SYSTEM_PROMPT = """你是一个儿童英语教育专家。请为指定主题生成一组适合小学生学习的英语内容。

要求：
1. 包含单词（word）、短语（phrase）和简单句子（sentence），混合编排
2. 每个条目必须有 IPA 音标（单词和短语都要有）
3. 中文释义要简洁准确
4. 例句要简单实用，适合小学生
5. 共生成 {count} 个条目（约60%单词、25%短语、15%句子）
6. 直接输出 JSON 数组，不要任何额外文字

输出格式：
[
  {{"text": "apple", "type": "word", "phonetic": "/ˈæpl/", "meaning": "苹果", "example": "I like to eat apples."}},
  {{"text": "pick up", "type": "phrase", "phonetic": "/pɪk ʌp/", "meaning": "捡起", "example": "Please pick up the book."}},
  {{"text": "Let's go!", "type": "sentence", "phonetic": "/lets ɡoʊ/", "meaning": "我们走吧！", "example": "Let's go to the park."}}
]"""


async def generate_theme(theme: dict, count: int = 40) -> list:
    """调用 AI 生成单个主题的词汇数据"""
    prompt = f"主题：{theme['name']}（{theme['topic']}）\n内容方向：{theme['desc']}\n请生成 {count} 个条目。"

    try:
        response = await client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT.format(count=count)},
                {"role": "user", "content": prompt},
            ],
            temperature=0.7,
            max_tokens=4000,
        )
        content = response.choices[0].message.content.strip()

        # 提取 JSON 数组（可能被 markdown 代码块包裹）
        json_match = re.search(r'\[.*\]', content, re.DOTALL)
        if json_match:
            items = json.loads(json_match.group())
        else:
            items = json.loads(content)

        # 验证和清洗
        valid_items = []
        for item in items:
            if not isinstance(item, dict):
                continue
            text = str(item.get("text", "")).strip()
            meaning = str(item.get("meaning", "")).strip()
            if not text or not meaning:
                continue
            valid_items.append({
                "text": text,
                "type": item.get("type", "word"),
                "phonetic": item.get("phonetic", ""),
                "meaning": meaning,
                "example": str(item.get("example", "")).strip() or None,
            })

        print(f"  ✓ {theme['name']}: 生成 {len(valid_items)} 个条目")
        return valid_items

    except Exception as e:
        print(f"  ✗ {theme['name']}: 生成失败 - {e}")
        return []


async def save_to_db(items: list, theme: dict, dry_run: bool = False):
    """保存到数据库"""
    if not items:
        return

    content_json = json.dumps(items, ensure_ascii=False)
    book_id = uuid.uuid4().hex[:36]

    if dry_run:
        print(f"  [DRY-RUN] 将写入: {theme['name']} ({len(items)} 词)")
        return

    # 使用 sqlite3 直接写入
    import sqlite3
    db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ai_learning.db")
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # 检查是否已存在
    cur.execute("SELECT id FROM vocab_books WHERE topic = ?", (theme["topic"],))
    existing = cur.fetchone()

    if existing:
        # 更新
        cur.execute("""
            UPDATE vocab_books 
            SET name=?, category=?, emoji=?, difficulty=?, description=?, 
                content_items=?, word_count=?, created_at=?
            WHERE topic=?
        """, (
            theme["name"], theme["category"], theme["emoji"], theme["difficulty"],
            theme["desc"], content_json, len(items), datetime.utcnow().isoformat(),
            theme["topic"]
        ))
        print(f"  → 已更新: {theme['name']}")
    else:
        # 插入
        cur.execute("""
            INSERT INTO vocab_books (id, name, topic, category, emoji, difficulty, description, content_items, word_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            book_id, theme["name"], theme["topic"], theme["category"], theme["emoji"],
            theme["difficulty"], theme["desc"], content_json, len(items),
            datetime.utcnow().isoformat()
        ))
        print(f"  → 已创建: {theme['name']} (id={book_id[:8]}...)")

    conn.commit()
    conn.close()


async def main():
    # 解析命令行参数
    dry_run = "--dry-run" in sys.argv
    specific_topics = [a for a in sys.argv[1:] if not a.startswith("--")]

    # 过滤主题
    if specific_topics:
        themes_to_gen = [t for t in THEMES if t["topic"] in specific_topics]
        if not themes_to_gen:
            print(f"未找到主题: {specific_topics}")
            print(f"可用主题: {', '.join(t['topic'] for t in THEMES)}")
            return
    else:
        themes_to_gen = THEMES

    print(f"=== 主题词库 AI 生成 ===")
    print(f"待生成: {len(themes_to_gen)} 个主题")
    if dry_run:
        print("[DRY-RUN 模式]")
    print()

    success_count = 0
    for i, theme in enumerate(themes_to_gen, 1):
        print(f"[{i}/{len(themes_to_gen)}] {theme['emoji']} {theme['name']} ({theme['topic']})")
        items = await generate_theme(theme)
        if items:
            await save_to_db(items, theme, dry_run)
            success_count += 1
        # 避免 API 限流
        if i < len(themes_to_gen):
            await asyncio.sleep(1)

    print(f"\n=== 完成 ===")
    print(f"成功: {success_count}/{len(themes_to_gen)}")

    # 统计
    if not dry_run:
        import sqlite3
        db_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ai_learning.db")
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*), SUM(word_count) FROM vocab_books")
        count, total_words = cur.fetchone()
        print(f"词书总数: {count}，总词条: {total_words}")
        conn.close()


if __name__ == "__main__":
    asyncio.run(main())
