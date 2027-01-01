"""
PU0 知识点种子数据脚本
Power Up 0 级别知识点数据导入

使用方法:
    cd backend
    source .venv/bin/activate
    python -m app.scripts.seed_knowledge_points
"""
import asyncio
import uuid
from datetime import datetime
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.models.knowledge_point import KnowledgePoint, KnowledgePointPrerequisite


def generate_id() -> str:
    return str(uuid.uuid4())


def now() -> str:
    return datetime.utcnow().isoformat()


# PU0 知识点数据
PU0_KNOWLEDGE_POINTS = [
    # ============ 话题维度 (topic) ============
    {
        "code": "EN-PU0-T-ALLABOUTME",
        "subject": "EN",
        "name": "All About Me 关于我",
        "dimension": "topic",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U1",
        "stage": 1,
        "description": "自我介绍、个人信息、身体部位"
    },
    {
        "code": "EN-PU0-T-SCHOOL",
        "subject": "EN",
        "name": "School 学校",
        "dimension": "topic",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U2",
        "stage": 1,
        "description": "学校物品、教室、课程"
    },
    {
        "code": "EN-PU0-T-FAMILY",
        "subject": "EN",
        "name": "Family 家庭",
        "dimension": "topic",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U3",
        "stage": 1,
        "description": "家庭成员、家庭关系"
    },
    {
        "code": "EN-PU0-T-FOOD",
        "subject": "EN",
        "name": "Food 食物",
        "dimension": "topic",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U4",
        "stage": 1,
        "description": "食物名称、喜好表达"
    },
    {
        "code": "EN-PU0-T-ANIMALS",
        "subject": "EN",
        "name": "Animals 动物",
        "dimension": "topic",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U5",
        "stage": 1,
        "description": "动物名称、特征描述"
    },
    {
        "code": "EN-PU0-T-TOYS",
        "subject": "EN",
        "name": "Toys 玩具",
        "dimension": "topic",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U6",
        "stage": 1,
        "description": "玩具名称、位置表达"
    },
    {
        "code": "EN-PU0-T-CLOTHES",
        "subject": "EN",
        "name": "Clothes 服装",
        "dimension": "topic",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U7",
        "stage": 1,
        "description": "服装名称、穿着表达"
    },
    {
        "code": "EN-PU0-T-WEATHER",
        "subject": "EN",
        "name": "Weather 天气",
        "dimension": "topic",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U8",
        "stage": 1,
        "description": "天气表达、季节"
    },
    {
        "code": "EN-PU0-T-HOUSE",
        "subject": "EN",
        "name": "House 房屋",
        "dimension": "topic",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U9",
        "stage": 1,
        "description": "房间名称、家居物品"
    },
    
    # ============ 语法维度 (grammar) ============
    # be动词
    {
        "code": "EN-PU0-G-BE",
        "subject": "EN",
        "name": "be动词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "be动词的基本用法"
    },
    {
        "code": "EN-PU0-G-BE-IS",
        "subject": "EN",
        "name": "be动词 is",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-BE",
        "description": "is用于单数第三人称"
    },
    {
        "code": "EN-PU0-G-BE-AM",
        "subject": "EN",
        "name": "be动词 am",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-BE",
        "description": "am用于第一人称单数"
    },
    {
        "code": "EN-PU0-G-BE-ARE",
        "subject": "EN",
        "name": "be动词 are",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-BE",
        "description": "are用于复数和第二人称"
    },
    # 代词
    {
        "code": "EN-PU0-G-PRON",
        "subject": "EN",
        "name": "代词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "代词的基本用法"
    },
    {
        "code": "EN-PU0-G-PRON-PERS",
        "subject": "EN",
        "name": "人称代词主格",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-PRON",
        "description": "I, you, he, she, it, we, they"
    },
    {
        "code": "EN-PU0-G-PRON-DEMO",
        "subject": "EN",
        "name": "指示代词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-PRON",
        "description": "this, that, these, those"
    },
    {
        "code": "EN-PU0-G-PRON-POSS",
        "subject": "EN",
        "name": "物主代词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-PRON",
        "description": "my, your, his, her, its, our, their"
    },
    # 名词
    {
        "code": "EN-PU0-G-NOUN",
        "subject": "EN",
        "name": "名词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "名词的基本用法"
    },
    {
        "code": "EN-PU0-G-NOUN-SING",
        "subject": "EN",
        "name": "名词单数",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-NOUN",
        "description": "单数名词的用法"
    },
    {
        "code": "EN-PU0-G-NOUN-PLUR",
        "subject": "EN",
        "name": "名词复数",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-NOUN",
        "description": "复数名词的构成和用法"
    },
    {
        "code": "EN-PU0-G-NOUN-PLUR-S",
        "subject": "EN",
        "name": "名词复数 -s",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-NOUN-PLUR",
        "description": "规则复数加-s"
    },
    {
        "code": "EN-PU0-G-NOUN-PLUR-ES",
        "subject": "EN",
        "name": "名词复数 -es",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-NOUN-PLUR",
        "description": "以s, x, ch, sh结尾加-es"
    },
    # 形容词
    {
        "code": "EN-PU0-G-ADJ",
        "subject": "EN",
        "name": "形容词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "形容词的基本用法"
    },
    {
        "code": "EN-PU0-G-ADJ-COLOR",
        "subject": "EN",
        "name": "颜色形容词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-ADJ",
        "description": "颜色词汇作为形容词"
    },
    {
        "code": "EN-PU0-G-ADJ-SIZE",
        "subject": "EN",
        "name": "大小形容词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-ADJ",
        "description": "big, small, long, short等"
    },
    # 介词
    {
        "code": "EN-PU0-G-PREP",
        "subject": "EN",
        "name": "介词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "介词的基本用法"
    },
    {
        "code": "EN-PU0-G-PREP-LOC",
        "subject": "EN",
        "name": "方位介词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-PREP",
        "description": "in, on, under, behind等"
    },
    # 疑问词
    {
        "code": "EN-PU0-G-WH",
        "subject": "EN",
        "name": "疑问词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "疑问词的基本用法"
    },
    {
        "code": "EN-PU0-G-WH-WHAT",
        "subject": "EN",
        "name": "疑问词 what",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-WH",
        "description": "what提问事物"
    },
    {
        "code": "EN-PU0-G-WH-WHO",
        "subject": "EN",
        "name": "疑问词 who",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-WH",
        "description": "who提问人物"
    },
    {
        "code": "EN-PU0-G-WH-WHERE",
        "subject": "EN",
        "name": "疑问词 where",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-WH",
        "description": "where提问地点"
    },
    {
        "code": "EN-PU0-G-WH-HOW",
        "subject": "EN",
        "name": "疑问词 how",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-WH",
        "description": "how提问方式"
    },
    # 冠词
    {
        "code": "EN-PU0-G-ART",
        "subject": "EN",
        "name": "冠词",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "冠词a/an的基本用法"
    },
    {
        "code": "EN-PU0-G-ART-A",
        "subject": "EN",
        "name": "不定冠词 a",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-ART",
        "description": "a用于辅音音素开头的词"
    },
    {
        "code": "EN-PU0-G-ART-AN",
        "subject": "EN",
        "name": "不定冠词 an",
        "dimension": "grammar",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "parent_code": "EN-PU0-G-ART",
        "description": "an用于元音音素开头的词"
    },
    
    # ============ 句型维度 (pattern) ============
    {
        "code": "EN-PU0-P-THISIS",
        "subject": "EN",
        "name": "This is... 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "介绍人物或物品"
    },
    {
        "code": "EN-PU0-P-THATIS",
        "subject": "EN",
        "name": "That is... 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "远指介绍"
    },
    {
        "code": "EN-PU0-P-ITIS",
        "subject": "EN",
        "name": "It is... 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "描述物品或动物"
    },
    {
        "code": "EN-PU0-P-IHAVE",
        "subject": "EN",
        "name": "I have... 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "表达拥有"
    },
    {
        "code": "EN-PU0-P-IAM",
        "subject": "EN",
        "name": "I am... 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "自我介绍、状态描述"
    },
    {
        "code": "EN-PU0-P-SHEHEIS",
        "subject": "EN",
        "name": "She/He is... 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "第三人称描述"
    },
    {
        "code": "EN-PU0-P-WHATISTHIS",
        "subject": "EN",
        "name": "What is this/that? 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "询问物品"
    },
    {
        "code": "EN-PU0-P-WHOISTHIS",
        "subject": "EN",
        "name": "Who is this? 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "询问人物"
    },
    {
        "code": "EN-PU0-P-WHEREIS",
        "subject": "EN",
        "name": "Where is...? 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "询问位置"
    },
    {
        "code": "EN-PU0-P-HOWMANY",
        "subject": "EN",
        "name": "How many...? 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "询问数量"
    },
    {
        "code": "EN-PU0-P-ISIT",
        "subject": "EN",
        "name": "Is it...? 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "一般疑问句"
    },
    {
        "code": "EN-PU0-P-YESNO",
        "subject": "EN",
        "name": "Yes/No 回答",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "肯定和否定回答"
    },
    {
        "code": "EN-PU0-P-ILIKE",
        "subject": "EN",
        "name": "I like... 句型",
        "dimension": "pattern",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "表达喜好"
    },
    
    # ============ 自然拼读维度 (phonics) ============
    {
        "code": "EN-PU0-PH-SHORTA",
        "subject": "EN",
        "name": "短元音 a",
        "dimension": "phonics",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "a在闭音节的发音 /æ/"
    },
    {
        "code": "EN-PU0-PH-SHORTE",
        "subject": "EN",
        "name": "短元音 e",
        "dimension": "phonics",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "e在闭音节的发音 /e/"
    },
    {
        "code": "EN-PU0-PH-SHORTI",
        "subject": "EN",
        "name": "短元音 i",
        "dimension": "phonics",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "i在闭音节的发音 /ɪ/"
    },
    {
        "code": "EN-PU0-PH-SHORTO",
        "subject": "EN",
        "name": "短元音 o",
        "dimension": "phonics",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "o在闭音节的发音 /ɒ/"
    },
    {
        "code": "EN-PU0-PH-SHORTU",
        "subject": "EN",
        "name": "短元音 u",
        "dimension": "phonics",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "u在闭音节的发音 /ʌ/"
    },
    {
        "code": "EN-PU0-PH-CVC",
        "subject": "EN",
        "name": "CVC拼读",
        "dimension": "phonics",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "辅音-元音-辅音拼读规则"
    },
    {
        "code": "EN-PU0-PH-BLEND",
        "subject": "EN",
        "name": "辅音组合",
        "dimension": "phonics",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "bl, cl, fl, pl, sl等辅音组合"
    },
    {
        "code": "EN-PU0-PH-DIGRAPH",
        "subject": "EN",
        "name": "辅音连字",
        "dimension": "phonics",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "ch, sh, th, ph等连字"
    },
    
    # ============ 词汇维度 (vocabulary) - 按话题分组 ============
    {
        "code": "EN-PU0-V-BODY",
        "subject": "EN",
        "name": "身体部位词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U1",
        "stage": 1,
        "description": "head, eyes, nose, mouth, ears, hands, feet, arms, legs"
    },
    {
        "code": "EN-PU0-V-SCHOOL",
        "subject": "EN",
        "name": "学校物品词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U2",
        "stage": 1,
        "description": "book, pen, pencil, ruler, eraser, bag, desk, chair"
    },
    {
        "code": "EN-PU0-V-FAMILY",
        "subject": "EN",
        "name": "家庭成员词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U3",
        "stage": 1,
        "description": "mother, father, sister, brother, grandmother, grandfather, family"
    },
    {
        "code": "EN-PU0-V-FOOD",
        "subject": "EN",
        "name": "食物词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U4",
        "stage": 1,
        "description": "apple, banana, orange, cake, milk, juice, bread, rice"
    },
    {
        "code": "EN-PU0-V-ANIMALS",
        "subject": "EN",
        "name": "动物词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U5",
        "stage": 1,
        "description": "cat, dog, bird, fish, rabbit, turtle, hamster, parrot"
    },
    {
        "code": "EN-PU0-V-TOYS",
        "subject": "EN",
        "name": "玩具词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U6",
        "stage": 1,
        "description": "ball, doll, car, train, plane, boat, teddy bear, robot"
    },
    {
        "code": "EN-PU0-V-CLOTHES",
        "subject": "EN",
        "name": "服装词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U7",
        "stage": 1,
        "description": "T-shirt, shirt, dress, skirt, pants, shoes, hat, jacket"
    },
    {
        "code": "EN-PU0-V-WEATHER",
        "subject": "EN",
        "name": "天气词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U8",
        "stage": 1,
        "description": "sunny, rainy, cloudy, windy, snowy, hot, cold, warm"
    },
    {
        "code": "EN-PU0-V-HOUSE",
        "subject": "EN",
        "name": "房屋词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "unit": "U9",
        "stage": 1,
        "description": "house, room, bedroom, bathroom, kitchen, living room, door, window"
    },
    {
        "code": "EN-PU0-V-COLORS",
        "subject": "EN",
        "name": "颜色词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "red, blue, green, yellow, orange, purple, pink, brown, black, white"
    },
    {
        "code": "EN-PU0-V-NUMBERS",
        "subject": "EN",
        "name": "数字词汇",
        "dimension": "vocabulary",
        "curriculum": "Power Up",
        "level": "PU0",
        "stage": 1,
        "description": "one, two, three, four, five, six, seven, eight, nine, ten"
    },
]

# 知识点前置关系
PU0_PREREQUISITES = [
    # be动词 is/am/are 需要先学 be动词
    {"kp_code": "EN-PU0-G-BE-IS", "prereq_code": "EN-PU0-G-BE"},
    {"kp_code": "EN-PU0-G-BE-AM", "prereq_code": "EN-PU0-G-BE"},
    {"kp_code": "EN-PU0-G-BE-ARE", "prereq_code": "EN-PU0-G-BE"},
    # 代词子类需要先学代词
    {"kp_code": "EN-PU0-G-PRON-PERS", "prereq_code": "EN-PU0-G-PRON"},
    {"kp_code": "EN-PU0-G-PRON-DEMO", "prereq_code": "EN-PU0-G-PRON"},
    {"kp_code": "EN-PU0-G-PRON-POSS", "prereq_code": "EN-PU0-G-PRON"},
    # 名词复数需要先学名词单数
    {"kp_code": "EN-PU0-G-NOUN-PLUR", "prereq_code": "EN-PU0-G-NOUN-SING"},
    {"kp_code": "EN-PU0-G-NOUN-PLUR-S", "prereq_code": "EN-PU0-G-NOUN-PLUR"},
    {"kp_code": "EN-PU0-G-NOUN-PLUR-ES", "prereq_code": "EN-PU0-G-NOUN-PLUR"},
    # CVC拼读需要先学短元音
    {"kp_code": "EN-PU0-PH-CVC", "prereq_code": "EN-PU0-PH-SHORTA"},
    {"kp_code": "EN-PU0-PH-CVC", "prereq_code": "EN-PU0-PH-SHORTI"},
]


async def seed_knowledge_points(db: AsyncSession) -> int:
    """导入PU0知识点数据"""
    created_count = 0
    
    # 创建code到id的映射
    code_to_id = {}
    
    # 先创建所有知识点
    for kp_data in PU0_KNOWLEDGE_POINTS:
        # 检查是否已存在
        existing = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.code == kp_data["code"])
        )
        if existing.scalar_one_or_none():
            print(f"知识点 {kp_data['code']} 已存在，跳过")
            continue
        
        kp = KnowledgePoint(
            id=generate_id(),
            subject=kp_data["subject"],
            name=kp_data["name"],
            code=kp_data["code"],
            dimension=kp_data["dimension"],
            curriculum=kp_data["curriculum"],
            level=kp_data["level"],
            stage=kp_data.get("stage", 1),
            unit=kp_data.get("unit"),
            description=kp_data.get("description"),
            created_at=now(),
        )
        db.add(kp)
        code_to_id[kp_data["code"]] = kp.id
        created_count += 1
        print(f"创建知识点: {kp_data['code']} - {kp_data['name']}")
    
    await db.flush()
    
    # 更新父级关系
    for kp_data in PU0_KNOWLEDGE_POINTS:
        if "parent_code" in kp_data:
            kp = await db.execute(
                select(KnowledgePoint).where(KnowledgePoint.code == kp_data["code"])
            )
            kp = kp.scalar_one_or_none()
            if kp and kp_data["parent_code"] in code_to_id:
                kp.parent_id = code_to_id[kp_data["parent_code"]]
    
    await db.flush()
    
    # 创建前置关系
    for prereq_data in PU0_PREREQUISITES:
        kp = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.code == prereq_data["kp_code"])
        )
        kp = kp.scalar_one_or_none()
        prereq = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.code == prereq_data["prereq_code"])
        )
        prereq = prereq.scalar_one_or_none()
        
        if kp and prereq:
            # 检查是否已存在
            existing = await db.execute(
                select(KnowledgePointPrerequisite).where(
                    KnowledgePointPrerequisite.kp_id == kp.id,
                    KnowledgePointPrerequisite.prerequisite_kp_id == prereq.id
                )
            )
            if not existing.scalar_one_or_none():
                prereq_rel = KnowledgePointPrerequisite(
                    id=generate_id(),
                    kp_id=kp.id,
                    prerequisite_kp_id=prereq.id,
                    created_at=now(),
                )
                db.add(prereq_rel)
                print(f"创建前置关系: {prereq_data['kp_code']} -> {prereq_data['prereq_code']}")
    
    await db.commit()
    return created_count


async def main():
    """主函数"""
    # 创建数据库引擎
    engine = create_async_engine(settings.DATABASE_URL, echo=True)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session() as db:
        count = await seed_knowledge_points(db)
        print(f"\n导入完成! 共创建 {count} 个知识点")


if __name__ == "__main__":
    asyncio.run(main())
