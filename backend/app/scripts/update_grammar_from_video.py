"""
将B站视频（雪梨老师小学英语知识点总结）的语法内容
写入 grammar_topics 表的 sections 字段

流程：
1. 写入视频蒸馏的核心内容作为基础
2. 调用 AI 基于视频内容进行扩充（更多例句、用法、易错点）

运行: python -m app.scripts.update_grammar_from_video
"""
import asyncio
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import httpx
from sqlalchemy import select
from app.core.database import AsyncSessionLocal, engine
from app.models.base import Base
from app.models.grammar import GrammarTopic
from app.core.config import settings

# ============ 视频提取的语法知识点内容 ============

VIDEO_SECTIONS = {
    # ============================================================
    #  词性篇
    # ============================================================

    # --- 冠词 ---
    "article_indefinite": [
        {"type": "rule", "title": "用法", "content": "a 用于辅音发音开头的单词前\nan 用于元音发音开头的单词前"},
        {"type": "example", "title": "例句", "content": "a book（book 辅音 /b/ 开头）\nan apple（apple 元音 /æ/ 开头）"},
        {"type": "tip", "title": "记忆口诀", "content": "元音 an，辅音 a\n不看字母看发音！"},
        {"type": "mistake", "title": "常见错误", "content": "✗ an hour → ✓ an hour（h 不发音，实际是元音 /aʊ/ 开头）\n✗ a university → ✓ a university（u 发 /juː/，辅音开头）\n\n⚠️ 元音辅音指的是开头的发音，不是字母！"},
    ],
    "article_definite": [
        {"type": "rule", "title": "用法", "content": "the 用于特指、独一无二的事物\n表示世界上唯一的事物"},
        {"type": "example", "title": "例句", "content": "the sun（太阳，独一无二）\nthe book on the desk（桌上的那本书，特指）"},
        {"type": "tip", "title": "记忆口诀", "content": "唯一就用 the"},
    ],

    # --- 数词 ---
    "numeral_ordinal": [
        {"type": "rule", "title": "序数词变化规则", "content": "① 一般情况加 -th：seven→seventh, ten→tenth\n② 1,2,3 特殊记：first, second, third\n③ 八去 t：eight→eighth\n④ 九去 e：nine→ninth\n⑤ ve 要用 f 替：five→fifth, twelve→twelfth\n⑥ 整十位数变 y 为 ie 加 th：twenty→twentieth\n⑦ 几十几只变个位：32→thirty-second"},
        {"type": "tip", "title": "记忆口诀", "content": "基变序，有规律，词尾加上 th\n一二三，特殊记，词尾分别 t, d, d\n八去 t，九去 e，ve 要用 f 替\ny 变成 ie 再加 th，几十几只变个位"},
        {"type": "example", "title": "用法场景", "content": "日期、排名要用序数词：\nMay the first（5月1号）\nthe first day（第一天）"},
    ],

    # --- 介词 ---
    "prep_time": [
        {"type": "rule", "title": "时间介词 in / on / at", "content": "时间 > 一天 → in：in summer, in March\n时间 = 一天 → on：on Sunday, on Friday\n时间 < 一天 → at：at seven o'clock, at night"},
        {"type": "tip", "title": "记忆口诀", "content": "时间大于一天用 in\n时间等于一天用 on\n时间小于一天用 at"},
        {"type": "example", "title": "特殊短语（死记）", "content": "in the morning\nin the afternoon\nin the evening"},
        {"type": "mistake", "title": "易混点", "content": "in + 月/年/季节（范围大）\non + 具体某天（如 on Monday）\nat + 具体时刻（如 at 8:00）"},
    ],
    "prep_place": [
        {"type": "rule", "title": "常用方位介词", "content": "on — 在上面\nin — 在里面\nunder — 在下面\nnear — 在旁边\nbetween — 在中间\nin front of — 在前面\nbehind — 在后面"},
        {"type": "example", "title": "其他方位介词", "content": "into — 进到里面\nout of — 去外面\nacross — 表面穿过\nthrough — 内部穿过\naround — 绕着圈"},
    ],

    # --- 连词 ---
    "conj_coordinating": [
        {"type": "rule", "title": "常用并列连词", "content": "and — 和，并且（并列）\nbut — 但是（转折）\nor — 或者（选择）\nso — 所以（结果）"},
        {"type": "tip", "title": "做题技巧", "content": "看逻辑选连词：\n转折 → but\n因果 → because / so\n并列 → and\n选择 → or"},
        {"type": "example", "title": "例句", "content": "I like apples and oranges.（并列）\nI like apples, but I don't like bananas.（转折）"},
    ],
    "conj_subordinating": [
        {"type": "rule", "title": "常用从属连词", "content": "because — 因为（原因）\nwhen — 当……时候（时间）\nif — 如果（条件）\nafter — 在……之后（顺序）"},
        {"type": "example", "title": "例句", "content": "I stay at home because it's raining.（原因）\nWhen I get home, I do my homework.（时间）"},
    ],

    # --- 名词 ---
    "noun_plural_regular": [
        {"type": "rule", "title": "名词复数规则变化", "content": "① 一般词尾加 -s：cat→cats, book→books\n② s, x, ch, sh 结尾加 -es：bus→buses, watch→watches, box→boxes, dish→dishes\n③ 辅音字母+y 结尾，变 y 为 i 加 -es：baby→babies, city→cities\n④ f/fe 结尾，变 f 为 v 加 -es：knife→knives, leaf→leaves\n⑤ 字母 o 结尾的特殊词加 -es：hero→heroes, potato→potatoes, tomato→tomatoes"},
        {"type": "tip", "title": "记忆口诀", "content": "名词复数有规律，一般词尾加 -s\n四尺西施加 -es（s, x, ch, sh）\n辅音加 y 尾，把 y 变 ies\nf/fe 要用 v 替 -es 在后\n英雄土豆西红柿加 -es"},
        {"type": "mistake", "title": "常见错误", "content": "✗ three box → ✓ three boxes（x 结尾要加 es）\n✗ baby→babys → ✓ baby→babies（辅音+y 要变 ies）"},
    ],
    "noun_plural_irregular": [
        {"type": "rule", "title": "不规则复数变化", "content": "① 单复数同型：sheep→sheep, deer→deer, fish→fish\n② 中间变化：man→men, foot→feet, tooth→teeth\n③ 特殊变化：child→children, mouse→mice"},
        {"type": "rule", "title": "不可数名词", "content": "不可数名词没有复数形式：\nwater, milk, bread\n✗ waters ✗ milks ✗ breads"},
        {"type": "example", "title": "考试题型", "content": "There are three ___ (box).\n→ boxes（three 后面要复数，x 结尾加 es）"},
    ],

    # --- 代词 ---
    "pron_personal_subj": [
        {"type": "rule", "title": "人称代词主格", "content": "主格：I, you, he, she, it, we, they\n用法：放在句首作主语"},
        {"type": "example", "title": "例句", "content": "I love English.\nShe is a teacher.\nThey are happy."},
    ],
    "pron_personal_obj": [
        {"type": "rule", "title": "人称代词宾格", "content": "宾格：me, you, him, her, it, us, them\n用法：放在动词或介词后面"},
        {"type": "example", "title": "例句", "content": "Help me!（动词后）\nGive it to him.（介词后）"},
    ],
    "pron_possessive": [
        {"type": "rule", "title": "物主代词", "content": "形容词性物主代词：my, your, his, her, its, our, their\n→ 后面必须加名词\n\n名词性物主代词：mine, yours, his, hers, its, ours, theirs\n→ 后面不能加名词，单独使用"},
        {"type": "tip", "title": "记忆口诀", "content": "形物代加名词，名物代单独占"},
        {"type": "example", "title": "例句", "content": "This is my book.（形物代 + 名词）\nThis book is mine.（名物代，单独用）\nIt's mine. = It's my book."},
        {"type": "mistake", "title": "常见错误", "content": "✗ This is mine book. → ✓ This is my book.\n✗ This book is my. → ✓ This book is mine.\n\n⚠️ 形容词性物主代词后面必须有名词\n⚠️ 名词性物主代词后面一定不能有名词"},
    ],

    # --- 形容词/副词 ---
    "adj_comparative": [
        {"type": "rule", "title": "比较级用法", "content": "两者比较时用比较级\n标志词：than\n结构：A + be + 比较级 + than + B"},
        {"type": "rule", "title": "变化规则", "content": "① 一般加 -er：tall→taller\n② 不发音 e 结尾加 -r：nice→nicer\n③ 辅元辅双写加 -er：big→bigger\n④ 辅音+y 变 i 加 -er：happy→happier\n⑤ 多音节词前加 more：interesting→more interesting"},
        {"type": "tip", "title": "标志词", "content": "看到 than → 用比较级"},
        {"type": "example", "title": "例句", "content": "Tom is taller than Jim.\n（有 than，用比较级 taller）"},
    ],
    "adj_superlative": [
        {"type": "rule", "title": "最高级用法", "content": "三者及以上比较用最高级\n标志：the + 最高级 + in/of（一个范围内）\n结构：A + be + the + 最高级 + in/of..."},
        {"type": "rule", "title": "变化规则", "content": "① 一般加 -est：tall→tallest\n② 不发音 e 结尾加 -st：nice→nicest\n③ 辅元辅双写加 -est：big→biggest\n④ 辅音+y 变 i 加 -est：happy→happiest\n⑤ 多音节词前加 most：interesting→most interesting"},
        {"type": "tip", "title": "标志词", "content": "看到 the + in/of 范围 → 用最高级"},
        {"type": "example", "title": "例句", "content": "She is the youngest of the three.\n（有 the + of the three，用最高级 youngest）"},
    ],

    # --- 动词 ---
    "verb_be": [
        {"type": "rule", "title": "be 动词变化", "content": "am — 用于 I\nis — 用于 he/she/it/单数名词\nare — 用于 you/we/they/复数名词"},
        {"type": "tip", "title": "记忆口诀", "content": "be 动词，是个妈，她生了三个娃\n我用 am，你用 are\nis 连着他他他\n单数名词用 is，复数名词都用 are"},
        {"type": "example", "title": "例句", "content": "She is a teacher.（她 → is）\nThe books are on the desk.（books 复数 → are）"},
        {"type": "mistake", "title": "常见错误", "content": "注意单数名词也要用 is：\nMy father is a doctor. ✓\nLily is my friend. ✓\nThe box is big. ✓\n\n⚠️ 不只是 he/she/it 用 is，所有单数名词都用 is"},
    ],

    # ============================================================
    #  句子篇
    # ============================================================

    # --- 疑问句 ---
    "interrogative_general": [
        {"type": "rule", "title": "一般疑问句构成", "content": "把 be 动词提前 或 把助动词提前到句首\n结尾加问号\n用 Yes/No 回答"},
        {"type": "example", "title": "例句", "content": "He is a student. → Is he a student?\n（be 动词 is 提前）\n\nDo you like apples?\n（助动词 do 提前）"},
    ],
    "interrogative_wh1": [
        {"type": "rule", "title": "特殊疑问词", "content": "what — 什么\nwhy — 为什么\nwhere — 哪里\nwhich — 哪个\nwho — 是谁\nwhose — 谁的\nwhen — 什么时候\nhow — 怎样"},
        {"type": "example", "title": "例句", "content": "What is this?\nHow old are you?（问年龄）\nHow are you?（问近况）"},
    ],
    "interrogative_wh2": [
        {"type": "rule", "title": "更多疑问词", "content": "what color — 问颜色\nwhat day — 问星期\nhow old — 问年龄\nhow much — 问价格\nhow many — 问数量（+ 可数名词复数）"},
        {"type": "mistake", "title": "易混点", "content": "how much — 多少钱（问价格）\nhow many — 多少个（问数量，后加可数名词复数）\n\nwhat time — 问几点钟\nwhat day — 问星期\nwhat's the date — 问日期"},
    ],

    # --- 祈使句 ---
    "imperative_positive": [
        {"type": "rule", "title": "肯定祈使句", "content": "动词原形开头\n表示命令、请求"},
        {"type": "example", "title": "例句", "content": "Open the door.\nPlease sit down."},
    ],
    "imperative_negative": [
        {"type": "rule", "title": "否定祈使句", "content": "Don't + 动词原形开头"},
        {"type": "example", "title": "例句", "content": "Don't open the door.\nDon't run in the classroom."},
    ],

    # --- 感叹句 ---
    "exclamatory_what": [
        {"type": "rule", "title": "What 感叹句", "content": "结构：What + (a/an) + 形容词 + 名词 + 主语 + 谓语!"},
        {"type": "example", "title": "例句", "content": "What a nice day!\nWhat beautiful flowers!"},
    ],
    "exclamatory_how": [
        {"type": "rule", "title": "How 感叹句", "content": "结构：How + 形容词/副词 + 主语 + 谓语!"},
        {"type": "example", "title": "例句", "content": "How beautiful!\nHow great!"},
    ],

    # --- There be ---
    "pattern_there_be": [
        {"type": "rule", "title": "There be 句型", "content": "表示某地有某物\nThere is + 单数名词/不可数名词\nThere are + 复数名词"},
        {"type": "rule", "title": "就近原则", "content": "后面有多个名词时，看离 be 最近的名词\n单数名词 → is\n复数名词 → are"},
        {"type": "tip", "title": "记忆口诀", "content": "单数名词用 is，复数名词用 are\n谁离得近，就参考谁（就近原则）"},
        {"type": "example", "title": "例句", "content": "There is a book and two pens on the desk.\n（a book 离得近 → 用 is）\n\nIs there any milk?\n（milk 不可数 → 用 is）"},
        {"type": "mistake", "title": "常见错误", "content": "✗ There are a book and two pens.\n→ ✓ There is a book and two pens.\n\n⚠️ 就近原则：看离 be 最近的名词，a book 是单数 → 用 is"},
    ],

    # ============================================================
    #  时态篇
    # ============================================================

    # --- 一般现在时 ---
    "present_simple_positive": [
        {"type": "rule", "title": "一般现在时", "content": "表示经常、习惯的动作\n标志词：everyday, usually, always\n\n动词变化：\n主语是 he/she/it（三单）→ 动词加 s/es\n其他 → 动词原形"},
        {"type": "tip", "title": "记忆口诀", "content": "表习惯，用一般现在时\n他他他（三单），动词加 s/es"},
        {"type": "example", "title": "例句", "content": "He likes apples.\n（he 是三单，动词加 s）"},
    ],
    "present_simple_negative": [
        {"type": "rule", "title": "否定句", "content": "变否定用 does not (doesn't)\n主语是 he/she/it 时用 doesn't\n其他用 don't"},
        {"type": "tip", "title": "记忆口诀", "content": "does 是个照妖镜，动词见它现原形"},
        {"type": "example", "title": "例句", "content": "He doesn't like apples.\n（doesn't 后动词 like 用原形）"},
    ],
    "present_simple_question": [
        {"type": "rule", "title": "疑问句", "content": "变疑问把 does/do 提前\nDoes + 主语 + 动词原形?\nDo + 主语 + 动词原形?"},
        {"type": "tip", "title": "记忆口诀", "content": "does 是个照妖镜，动词见它现原形"},
        {"type": "example", "title": "例句", "content": "Does he like apples? — Yes, he does.\n（does 提前，like 用原形）"},
    ],

    # --- 一般过去时 ---
    "past_simple_regular": [
        {"type": "rule", "title": "一般过去时", "content": "表示过去发生的动作\n标志词：yesterday, last week, ago\n\n规则变化：动词加 -ed\nplay → played"},
        {"type": "example", "title": "例句", "content": "I went to school yesterday.\n（有 yesterday → 用过去式）"},
    ],
    "past_simple_irregular": [
        {"type": "rule", "title": "不规则动词过去式", "content": "常用不规则变化：\ngo → went\nsee → saw\neat → ate\nhave → had\nis → was\nare → were\ndo → did\nget → got\nmake → made\ntake → took\ncome → came\ngive → gave"},
        {"type": "mistake", "title": "易错点", "content": "过去式写错就扣分！\n不规则动词表要背熟"},
    ],

    # --- 一般将来时 ---
    "future_will": [
        {"type": "rule", "title": "will + 动词原形", "content": "表示将要发生的动作\n标志词：tomorrow, next week/month/year\n\n结构：主语 + will + 动词原形"},
        {"type": "example", "title": "例句", "content": "I will visit my friend tomorrow.\n（有 tomorrow → 用一般将来时）"},
    ],
    "future_going_to": [
        {"type": "rule", "title": "be going to + 动词原形", "content": "表示计划、打算\n结构：主语 + am/is/are + going to + 动词原形"},
        {"type": "example", "title": "例句", "content": "I am going to visit my friend tomorrow.\nWe are going to play football."},
    ],

    # --- 现在进行时 ---
    "present_continuous_form": [
        {"type": "rule", "title": "现在进行时构成", "content": "结构：be 动词 (am/is/are) + 动词-ing 形式\n\n动词 -ing 变化规则：\n① 一般直接加 -ing：play→playing\n② 不发音 e 结尾，去 e 加 -ing：make→making\n③ 辅元辅双写加 -ing：run→running, sit→sitting"},
        {"type": "example", "title": "例句", "content": "I am reading a book.\nShe is singing a song.\nThey are playing football."},
    ],
    "present_continuous_usage": [
        {"type": "rule", "title": "用法与标志词", "content": "表示现在正在做的动作\n标志词：now, look!, listen!"},
        {"type": "example", "title": "例句", "content": "Look! They are playing football.\n（有 look! → 现在进行时）\n\nListen! She is singing.\n（有 listen! → 现在进行时）"},
    ],

    # --- 现在完成时 ---
    "present_perfect_form": [
        {"type": "rule", "title": "现在完成时构成", "content": "表示过去发生的动作对现在有影响\n标志词：already, yet, just, ever, never\n\n结构：主语 + have/has + 过去分词\n三单用 has，其他用 have"},
        {"type": "example", "title": "例句", "content": "I have finished my homework already.\n（有 already → 用现在完成时）\n\nShe has already left."},
        {"type": "mistake", "title": "易错点", "content": "⚠️ 三单主语要用 has（不是 have）\n⚠️ have/has 后面要用过去分词（不是过去式）"},
    ],
}


# ============ 板块标签映射 ============

BOARD_LABELS = {
    "part_of_speech": "词性篇",
    "sentence": "句子篇",
    "tense": "时态篇",
}


# ============ AI 扩充提示词 ============

EXPAND_PROMPT = """你是小学英语语法教学专家，正在基于教学视频内容为学生编写语法讲解。

以下是从教学视频中提取的核心内容（这是最重要的基础，必须保留）：
{video_content}

知识点信息：
- 名称：{topic_name}（{topic_name_en}）
- 板块：{board_label}
- 描述：{description}

请基于视频内容进行扩充，要求：
1. **必须完整保留视频中的所有内容**（规则、口诀、例句、常见错误），可以润色但不能删减
2. 在视频内容基础上，补充更多实用例句（至少再补 2-3 个）
3. 补充视频中可能遗漏的常见错误或易混点
4. 可以添加实用的做题技巧或记忆方法
5. 语言要简洁生动，适合小学生理解

请严格按以下 JSON 格式输出（type 只能是 rule/example/tip/mistake 之一）：
```json
[
  {{"type": "rule", "title": "标题", "content": "内容"}},
  {{"type": "example", "title": "标题", "content": "内容"}},
  {{"type": "tip", "title": "标题", "content": "内容"}},
  {{"type": "mistake", "title": "标题", "content": "内容"}}
]
```

注意：输出内容应比原始视频更丰富，总 section 数量建议在 4-8 个。只输出 JSON，不要其他内容。"""


async def ai_expand_content(topic: GrammarTopic, video_sections: list) -> list:
    """调用 AI 基于视频内容进行扩充"""
    if not settings.AI_API_KEY:
        print(f"  ⚠️  AI_API_KEY 未配置，仅使用视频原始内容")
        return video_sections

    # 将视频内容格式化为文本
    video_text = ""
    for s in video_sections:
        type_label = {"rule": "规则", "example": "例句", "tip": "口诀/技巧", "mistake": "易错点"}.get(s.get("type", ""), s.get("type", ""))
        video_text += f"【{type_label}】{s.get('title', '')}\n{s.get('content', '')}\n\n"

    board_label = BOARD_LABELS.get(topic.board, topic.board)
    prompt = EXPAND_PROMPT.format(
        video_content=video_text.strip(),
        topic_name=topic.name,
        topic_name_en=topic.name_en or "",
        board_label=board_label,
        description=topic.description or "",
    )

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{settings.AI_API_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.AI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.AI_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.5,
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]

            # 提取 JSON
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]

            expanded = json.loads(content.strip())
            if isinstance(expanded, list) and len(expanded) > 0:
                return expanded
            else:
                print(f"  ⚠️  AI 返回格式异常，使用视频原始内容")
                return video_sections
    except Exception as e:
        print(f"  ⚠️  AI 扩充失败: {e}，使用视频原始内容")
        return video_sections


async def update_grammar_sections():
    """以视频蒸馏内容为基础，AI 扩充后写入数据库"""
    async with AsyncSessionLocal() as session:
        updated = 0
        skipped = 0
        ai_expanded = 0

        for code, video_sections in VIDEO_SECTIONS.items():
            result = await session.execute(
                select(GrammarTopic).where(GrammarTopic.code == code)
            )
            topic = result.scalar_one_or_none()

            if not topic:
                print(f"⚠️  未找到知识点: {code}，跳过")
                skipped += 1
                continue

            print(f"\n📝 {code} — {topic.name}")
            print(f"   视频内容: {len(video_sections)} 个 section")

            # 调用 AI 基于视频内容扩充
            expanded_sections = await ai_expand_content(topic, video_sections)

            if len(expanded_sections) > len(video_sections):
                ai_expanded += 1
                print(f"   AI 扩充后: {len(expanded_sections)} 个 section (+{len(expanded_sections) - len(video_sections)})")
            else:
                print(f"   最终: {len(expanded_sections)} 个 section（视频原始内容）")

            topic.sections = expanded_sections
            topic.explanation_generated = True
            updated += 1

        await session.commit()
        print(f"\n{'='*50}")
        print(f"✅ 完成！写入 {updated} 个知识点，跳过 {skipped} 个")
        print(f"🤖 AI 扩充: {ai_expanded} 个知识点成功扩充")

        # 统计
        total_result = await session.execute(
            select(GrammarTopic).where(GrammarTopic.sections.isnot(None))
        )
        total_with_sections = len(total_result.scalars().all())
        print(f"📊 数据库中共 {total_with_sections} 个知识点有 sections 内容")


if __name__ == "__main__":
    asyncio.run(update_grammar_sections())
