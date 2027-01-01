"""
小学英语语法知识点种子数据

三大板块顺序：词性篇 → 句子篇 → 时态篇
- Level 1: 板块（3个）
- Level 2: 大类（21个）
- Level 3: 子知识点（~62个）

运行: python -m app.scripts.seed_grammar_topics
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sqlalchemy import select, delete
from app.core.database import AsyncSessionLocal, engine
from app.models.base import Base
from app.models.grammar import GrammarTopic

# ============ 种子数据 ============

GRAMMAR_SEEDS = [
    # ============================================================
    #  板块一：词性篇（十大词性）
    # ============================================================
    {"code": "part_of_speech", "board": "part_of_speech", "name": "词性篇", "name_en": "Parts of Speech",
     "level": 1, "sort_order": 1, "description": "认识十大词性，了解每种词的用法"},

    # --- 1. 名词 ---
    {"code": "noun", "parent_code": "part_of_speech", "board": "part_of_speech",
     "name": "名词", "name_en": "Noun", "level": 2, "sort_order": 1,
     "description": "表示人、事物、地点或抽象概念的名称"},
    {"code": "noun_countable", "parent_code": "noun", "board": "part_of_speech",
     "name": "可数名词与不可数名词", "name_en": "Countable & Uncountable Nouns", "level": 3, "sort_order": 1,
     "description": "区分可数名词和不可数名词，掌握用量词修饰不可数名词"},
    {"code": "noun_plural_regular", "parent_code": "noun", "board": "part_of_speech",
     "name": "名词复数（规则变化）", "name_en": "Regular Plural Nouns", "level": 3, "sort_order": 2,
     "description": "名词变复数的规则：加 -s / -es / 变y为i加es 等"},
    {"code": "noun_plural_irregular", "parent_code": "noun", "board": "part_of_speech",
     "name": "名词复数（不规则变化）", "name_en": "Irregular Plural Nouns", "level": 3, "sort_order": 3,
     "description": "不规则复数：man→men, child→children, foot→feet 等"},
    {"code": "noun_possessive", "parent_code": "noun", "board": "part_of_speech",
     "name": "名词所有格", "name_en": "Possessive Nouns", "level": 3, "sort_order": 4,
     "description": "名词所有格 's 和 of 结构的用法"},

    # --- 2. 动词 ---
    {"code": "verb", "parent_code": "part_of_speech", "board": "part_of_speech",
     "name": "动词", "name_en": "Verb", "level": 2, "sort_order": 2,
     "description": "表示动作或状态的词"},
    {"code": "verb_be", "parent_code": "verb", "board": "part_of_speech",
     "name": "be动词（am/is/are）", "name_en": "Be Verbs", "level": 3, "sort_order": 1,
     "description": "am/is/are 与不同人称的搭配用法"},
    {"code": "verb_action", "parent_code": "verb", "board": "part_of_speech",
     "name": "实义动词（行为动词）", "name_en": "Action Verbs", "level": 3, "sort_order": 2,
     "description": "表示具体动作的动词，如 run/eat/read"},
    {"code": "verb_auxiliary", "parent_code": "verb", "board": "part_of_speech",
     "name": "助动词（do/does/did）", "name_en": "Auxiliary Verbs", "level": 3, "sort_order": 3,
     "description": "助动词帮助构成否定句和疑问句"},
    {"code": "verb_modal", "parent_code": "verb", "board": "part_of_speech",
     "name": "情态动词", "name_en": "Modal Verbs", "level": 3, "sort_order": 4,
     "description": "can/could/may/must/should 表示能力、许可、义务等"},
    {"code": "verb_linking", "parent_code": "verb", "board": "part_of_speech",
     "name": "系动词", "name_en": "Linking Verbs", "level": 3, "sort_order": 5,
     "description": "look/sound/feel/taste/smell 等系动词 + 形容词"},

    # --- 3. 形容词 ---
    {"code": "adjective", "parent_code": "part_of_speech", "board": "part_of_speech",
     "name": "形容词", "name_en": "Adjective", "level": 2, "sort_order": 3,
     "description": "修饰名词，描述事物的特征"},
    {"code": "adj_basic", "parent_code": "adjective", "board": "part_of_speech",
     "name": "形容词基本用法", "name_en": "Basic Adjectives", "level": 3, "sort_order": 1,
     "description": "形容词放在名词前或系动词后修饰名词"},
    {"code": "adj_comparative", "parent_code": "adjective", "board": "part_of_speech",
     "name": "形容词比较级", "name_en": "Comparative Adjectives", "level": 3, "sort_order": 2,
     "description": "两者比较：-er / more...than"},
    {"code": "adj_superlative", "parent_code": "adjective", "board": "part_of_speech",
     "name": "形容词最高级", "name_en": "Superlative Adjectives", "level": 3, "sort_order": 3,
     "description": "三者及以上比较：-est / the most..."},

    # --- 4. 副词 ---
    {"code": "adverb", "parent_code": "part_of_speech", "board": "part_of_speech",
     "name": "副词", "name_en": "Adverb", "level": 2, "sort_order": 4,
     "description": "修饰动词、形容词或其他副词"},
    {"code": "adv_basic", "parent_code": "adverb", "board": "part_of_speech",
     "name": "副词基本用法", "name_en": "Basic Adverbs", "level": 3, "sort_order": 1,
     "description": "副词修饰动词（quickly）或形容词（very good）"},
    {"code": "adv_frequency", "parent_code": "adverb", "board": "part_of_speech",
     "name": "频率副词", "name_en": "Adverbs of Frequency", "level": 3, "sort_order": 2,
     "description": "always/often/sometimes/never 表示动作频率"},
    {"code": "adv_degree", "parent_code": "adverb", "board": "part_of_speech",
     "name": "程度副词", "name_en": "Adverbs of Degree", "level": 3, "sort_order": 3,
     "description": "very/quite/rather/extremely 表示程度"},

    # --- 5. 代词 ---
    {"code": "pronoun", "parent_code": "part_of_speech", "board": "part_of_speech",
     "name": "代词", "name_en": "Pronoun", "level": 2, "sort_order": 5,
     "description": "代替名词的词"},
    {"code": "pron_personal_subj", "parent_code": "pronoun", "board": "part_of_speech",
     "name": "人称代词（主格）", "name_en": "Personal Pronouns (Subject)", "level": 3, "sort_order": 1,
     "description": "I/you/he/she/it/we/they 作主语"},
    {"code": "pron_personal_obj", "parent_code": "pronoun", "board": "part_of_speech",
     "name": "人称代词（宾格）", "name_en": "Personal Pronouns (Object)", "level": 3, "sort_order": 2,
     "description": "me/you/him/her/us/them 作宾语"},
    {"code": "pron_possessive", "parent_code": "pronoun", "board": "part_of_speech",
     "name": "物主代词", "name_en": "Possessive Pronouns", "level": 3, "sort_order": 3,
     "description": "形容词性(my/your/his/her) 与 名词性(mine/yours/his/hers)"},
    {"code": "pron_demonstrative", "parent_code": "pronoun", "board": "part_of_speech",
     "name": "指示代词", "name_en": "Demonstrative Pronouns", "level": 3, "sort_order": 4,
     "description": "this/that/these/those 指代人或物"},
    {"code": "pron_indefinite", "parent_code": "pronoun", "board": "part_of_speech",
     "name": "不定代词", "name_en": "Indefinite Pronouns", "level": 3, "sort_order": 5,
     "description": "some/any/many/much/every/none 等"},

    # --- 6. 冠词 ---
    {"code": "article", "parent_code": "part_of_speech", "board": "part_of_speech",
     "name": "冠词", "name_en": "Article", "level": 2, "sort_order": 6,
     "description": "放在名词前面，帮助说明名词的词"},
    {"code": "article_indefinite", "parent_code": "article", "board": "part_of_speech",
     "name": "不定冠词 a/an", "name_en": "Indefinite Articles", "level": 3, "sort_order": 1,
     "description": "a 用于辅音开头，an 用于元音开头的单词前"},
    {"code": "article_definite", "parent_code": "article", "board": "part_of_speech",
     "name": "定冠词 the", "name_en": "Definite Article", "level": 3, "sort_order": 2,
     "description": "the 用于特指、独一无二的事物"},
    {"code": "article_zero", "parent_code": "article", "board": "part_of_speech",
     "name": "零冠词", "name_en": "Zero Article", "level": 3, "sort_order": 3,
     "description": "不用冠词的情况：复数泛指、专有名词、三餐等"},

    # --- 7. 介词 ---
    {"code": "preposition", "parent_code": "part_of_speech", "board": "part_of_speech",
     "name": "介词", "name_en": "Preposition", "level": 2, "sort_order": 7,
     "description": "表示名词、代词与句中其他词关系的词"},
    {"code": "prep_time", "parent_code": "preposition", "board": "part_of_speech",
     "name": "时间介词（in/on/at）", "name_en": "Prepositions of Time", "level": 3, "sort_order": 1,
     "description": "in+月/年/季节, on+具体某天, at+具体时刻"},
    {"code": "prep_place", "parent_code": "preposition", "board": "part_of_speech",
     "name": "方位介词", "name_en": "Prepositions of Place", "level": 3, "sort_order": 2,
     "description": "in/on/under/behind/next to/between 表示位置"},
    {"code": "prep_other", "parent_code": "preposition", "board": "part_of_speech",
     "name": "其他常用介词", "name_en": "Other Prepositions", "level": 3, "sort_order": 3,
     "description": "with/for/about/from/by 等常用介词"},

    # --- 8. 连词 ---
    {"code": "conjunction", "parent_code": "part_of_speech", "board": "part_of_speech",
     "name": "连词", "name_en": "Conjunction", "level": 2, "sort_order": 8,
     "description": "连接词、短语或句子的词"},
    {"code": "conj_coordinating", "parent_code": "conjunction", "board": "part_of_speech",
     "name": "并列连词（and/but/or/so）", "name_en": "Coordinating Conjunctions", "level": 3, "sort_order": 1,
     "description": "and 并列, but 转折, or 选择, so 结果"},
    {"code": "conj_subordinating", "parent_code": "conjunction", "board": "part_of_speech",
     "name": "从属连词（because/when/if）", "name_en": "Subordinating Conjunctions", "level": 3, "sort_order": 2,
     "description": "because 原因, when 时间, if 条件, after 顺序"},

    # --- 9. 数词 ---
    {"code": "numeral", "parent_code": "part_of_speech", "board": "part_of_speech",
     "name": "数词", "name_en": "Numeral", "level": 2, "sort_order": 9,
     "description": "表示数量或顺序的词"},
    {"code": "numeral_cardinal", "parent_code": "numeral", "board": "part_of_speech",
     "name": "基数词", "name_en": "Cardinal Numbers", "level": 3, "sort_order": 1,
     "description": "one, two, three... 表示数量"},
    {"code": "numeral_ordinal", "parent_code": "numeral", "board": "part_of_speech",
     "name": "序数词", "name_en": "Ordinal Numbers", "level": 3, "sort_order": 2,
     "description": "first, second, third... 表示顺序"},

    # --- 10. 感叹词 ---
    {"code": "interjection", "parent_code": "part_of_speech", "board": "part_of_speech",
     "name": "感叹词", "name_en": "Interjection", "level": 2, "sort_order": 10,
     "description": "表示感情或语气的词"},
    {"code": "interjection_common", "parent_code": "interjection", "board": "part_of_speech",
     "name": "常用感叹词", "name_en": "Common Interjections", "level": 3, "sort_order": 1,
     "description": "oh/ah/wow/hey/ouch 等表达情感的词"},

    # ============================================================
    #  板块二：句子篇（四大句型 + 特殊句型）
    # ============================================================
    {"code": "sentence", "board": "sentence", "name": "句子篇", "name_en": "Sentence Types",
     "level": 1, "sort_order": 2, "description": "学习各种句型，掌握英语句子的构成"},

    # --- 11. 陈述句 ---
    {"code": "declarative", "parent_code": "sentence", "board": "sentence",
     "name": "陈述句", "name_en": "Declarative Sentence", "level": 2, "sort_order": 1,
     "description": "叙述一件事或表达一个观点"},
    {"code": "declarative_positive", "parent_code": "declarative", "board": "sentence",
     "name": "肯定句语序", "name_en": "Affirmative Word Order", "level": 3, "sort_order": 1,
     "description": "主语 + 谓语 + 宾语 的基本语序"},
    {"code": "declarative_negative", "parent_code": "declarative", "board": "sentence",
     "name": "否定句构成", "name_en": "Negative Sentences", "level": 3, "sort_order": 2,
     "description": "加 not / don't / doesn't / didn't 构成否定"},

    # --- 12. 疑问句 ---
    {"code": "interrogative", "parent_code": "sentence", "board": "sentence",
     "name": "疑问句", "name_en": "Interrogative Sentence", "level": 2, "sort_order": 2,
     "description": "提出问题的句子"},
    {"code": "interrogative_general", "parent_code": "interrogative", "board": "sentence",
     "name": "一般疑问句", "name_en": "General Questions", "level": 3, "sort_order": 1,
     "description": "用 Yes/No 回答的疑问句"},
    {"code": "interrogative_wh1", "parent_code": "interrogative", "board": "sentence",
     "name": "特殊疑问句（What/Who/Where/When/How）", "name_en": "Wh-Questions (Set 1)", "level": 3, "sort_order": 2,
     "description": "用疑问词提问具体信息"},
    {"code": "interrogative_wh2", "parent_code": "interrogative", "board": "sentence",
     "name": "特殊疑问句（Why/Which/How many/How much）", "name_en": "Wh-Questions (Set 2)", "level": 3, "sort_order": 3,
     "description": "Why 问原因, Which 问哪个, How many/much 问数量"},
    {"code": "interrogative_choice", "parent_code": "interrogative", "board": "sentence",
     "name": "选择疑问句与反意疑问句", "name_en": "Alternative & Tag Questions", "level": 3, "sort_order": 4,
     "description": "选择疑问句用 or 连接, 反意疑问句附加问句"},

    # --- 13. 祈使句 ---
    {"code": "imperative", "parent_code": "sentence", "board": "sentence",
     "name": "祈使句", "name_en": "Imperative Sentence", "level": 2, "sort_order": 3,
     "description": "表示命令、请求或建议的句子"},
    {"code": "imperative_positive", "parent_code": "imperative", "board": "sentence",
     "name": "肯定祈使句", "name_en": "Affirmative Imperatives", "level": 3, "sort_order": 1,
     "description": "动词原形开头：Open the door. / Please sit down."},
    {"code": "imperative_negative", "parent_code": "imperative", "board": "sentence",
     "name": "否定祈使句", "name_en": "Negative Imperatives", "level": 3, "sort_order": 2,
     "description": "Don't + 动词原形：Don't run. / Don't be late."},

    # --- 14. 感叹句 ---
    {"code": "exclamatory", "parent_code": "sentence", "board": "sentence",
     "name": "感叹句", "name_en": "Exclamatory Sentence", "level": 2, "sort_order": 4,
     "description": "表达强烈感情的句子"},
    {"code": "exclamatory_what", "parent_code": "exclamatory", "board": "sentence",
     "name": "What 引导的感叹句", "name_en": "What-exclamations", "level": 3, "sort_order": 1,
     "description": "What + (a/an) + 形容词 + 名词 + 主语 + 谓语!"},
    {"code": "exclamatory_how", "parent_code": "exclamatory", "board": "sentence",
     "name": "How 引导的感叹句", "name_en": "How-exclamations", "level": 3, "sort_order": 2,
     "description": "How + 形容词/副词 + 主语 + 谓语!"},

    # --- 15. 特殊句型 ---
    {"code": "special_pattern", "parent_code": "sentence", "board": "sentence",
     "name": "特殊句型", "name_en": "Special Patterns", "level": 2, "sort_order": 5,
     "description": "英语中的特殊句子结构"},
    {"code": "pattern_there_be", "parent_code": "special_pattern", "board": "sentence",
     "name": "There be 句型", "name_en": "There be Structure", "level": 3, "sort_order": 1,
     "description": "There is/are... 表示'某处有某物'"},
    {"code": "pattern_it", "parent_code": "special_pattern", "board": "sentence",
     "name": "It 句型（时间/天气/距离）", "name_en": "It Patterns", "level": 3, "sort_order": 2,
     "description": "It's 8 o'clock. / It's sunny. / It's 5 km away."},
    {"code": "pattern_direct_speech", "parent_code": "special_pattern", "board": "sentence",
     "name": "直接引语", "name_en": "Direct Speech", "level": 3, "sort_order": 3,
     "description": "直接引用别人的原话，用引号括起来"},

    # ============================================================
    #  板块三：时态篇（六大时态）
    # ============================================================
    {"code": "tense", "board": "tense", "name": "时态篇", "name_en": "Tenses",
     "level": 1, "sort_order": 3, "description": "掌握六大时态，表达不同时间的动作"},

    # --- 16. 一般现在时 ---
    {"code": "present_simple", "parent_code": "tense", "board": "tense",
     "name": "一般现在时", "name_en": "Simple Present Tense", "level": 2, "sort_order": 1,
     "description": "表示经常发生的动作或客观事实"},
    {"code": "present_simple_positive", "parent_code": "present_simple", "board": "tense",
     "name": "肯定句（主语 + 动词原形/三单）", "name_en": "Affirmative", "level": 3, "sort_order": 1,
     "description": "I/We/You/They + do, He/She/It + does(三单)"},
    {"code": "present_simple_negative", "parent_code": "present_simple", "board": "tense",
     "name": "否定句（don't/doesn't）", "name_en": "Negative", "level": 3, "sort_order": 2,
     "description": "don't + 动词原形 / doesn't + 动词原形"},
    {"code": "present_simple_question", "parent_code": "present_simple", "board": "tense",
     "name": "疑问句与回答（Do/Does...?）", "name_en": "Questions", "level": 3, "sort_order": 3,
     "description": "Do you...? / Does he...? 用 Yes/No 回答"},

    # --- 17. 现在进行时 ---
    {"code": "present_continuous", "parent_code": "tense", "board": "tense",
     "name": "现在进行时", "name_en": "Present Continuous Tense", "level": 2, "sort_order": 2,
     "description": "表示正在进行的动作"},
    {"code": "present_continuous_form", "parent_code": "present_continuous", "board": "tense",
     "name": "构成（be + doing）", "name_en": "Formation", "level": 3, "sort_order": 1,
     "description": "am/is/are + 动词-ing 形式"},
    {"code": "present_continuous_ing", "parent_code": "present_continuous", "board": "tense",
     "name": "动词现在分词变化规则", "name_en": "-ing Rules", "level": 3, "sort_order": 2,
     "description": "直接加-ing / 去e加-ing / 双写末字母加-ing"},
    {"code": "present_continuous_usage", "parent_code": "present_continuous", "board": "tense",
     "name": "用法与标志词", "name_en": "Usage & Signal Words", "level": 3, "sort_order": 3,
     "description": "now/look!/listen! 等标志词提示用进行时"},

    # --- 18. 一般过去时 ---
    {"code": "past_simple", "parent_code": "tense", "board": "tense",
     "name": "一般过去时", "name_en": "Simple Past Tense", "level": 2, "sort_order": 3,
     "description": "表示过去发生的动作或状态"},
    {"code": "past_simple_regular", "parent_code": "past_simple", "board": "tense",
     "name": "规则动词过去式（-ed）", "name_en": "Regular Past Verbs", "level": 3, "sort_order": 1,
     "description": "直接加-ed / 以e加d / 辅音+y变i加ed / 双写加ed"},
    {"code": "past_simple_irregular", "parent_code": "past_simple", "board": "tense",
     "name": "不规则动词过去式", "name_en": "Irregular Past Verbs", "level": 3, "sort_order": 2,
     "description": "go→went, see→saw, eat→ate, have→had 等"},
    {"code": "past_simple_neg_q", "parent_code": "past_simple", "board": "tense",
     "name": "否定句与疑问句（didn't/Did...?）", "name_en": "Negative & Questions", "level": 3, "sort_order": 3,
     "description": "didn't + 动词原形 / Did + 主语 + 动词原形?"},
    {"code": "past_simple_usage", "parent_code": "past_simple", "board": "tense",
     "name": "用法与标志词", "name_en": "Usage & Signal Words", "level": 3, "sort_order": 4,
     "description": "yesterday/ago/last.../in 2020 等过去时间标志"},

    # --- 19. 一般将来时 ---
    {"code": "future_simple", "parent_code": "tense", "board": "tense",
     "name": "一般将来时", "name_en": "Simple Future Tense", "level": 2, "sort_order": 4,
     "description": "表示将要发生的动作或打算"},
    {"code": "future_will", "parent_code": "future_simple", "board": "tense",
     "name": "will + 动词原形", "name_en": "will + base form", "level": 3, "sort_order": 1,
     "description": "will 表示临时决定、预测或意愿"},
    {"code": "future_going_to", "parent_code": "future_simple", "board": "tense",
     "name": "be going to + 动词原形", "name_en": "be going to + base form", "level": 3, "sort_order": 2,
     "description": "be going to 表示计划、打算或有迹象的事"},
    {"code": "future_usage", "parent_code": "future_simple", "board": "tense",
     "name": "用法与标志词", "name_en": "Usage & Signal Words", "level": 3, "sort_order": 3,
     "description": "tomorrow/next.../in the future 等将来时间标志"},

    # --- 20. 过去进行时 ---
    {"code": "past_continuous", "parent_code": "tense", "board": "tense",
     "name": "过去进行时（初步）", "name_en": "Past Continuous Tense", "level": 2, "sort_order": 5,
     "description": "表示过去某一时刻正在进行的动作"},
    {"code": "past_continuous_form", "parent_code": "past_continuous", "board": "tense",
     "name": "构成与用法（was/were + doing）", "name_en": "Formation & Usage", "level": 3, "sort_order": 1,
     "description": "was/were + 动词-ing，常与 when/while 连用"},

    # --- 21. 现在完成时 ---
    {"code": "present_perfect", "parent_code": "tense", "board": "tense",
     "name": "现在完成时（初步）", "name_en": "Present Perfect Tense", "level": 2, "sort_order": 6,
     "description": "表示过去发生的动作对现在的影响"},
    {"code": "present_perfect_form", "parent_code": "present_perfect", "board": "tense",
     "name": "构成与用法（have/has + done）", "name_en": "Formation & Usage", "level": 3, "sort_order": 1,
     "description": "have/has + 过去分词，常与 already/never/ever 连用"},
]


async def seed_grammar_topics():
    """导入语法知识点种子数据"""
    # 确保表存在
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        # 检查是否已有数据
        result = await session.execute(select(GrammarTopic).limit(1))
        existing = result.scalar_one_or_none()
        if existing:
            print(f"已有 {len((await session.execute(select(GrammarTopic))).scalars().all())} 条语法知识点，先清除...")
            await session.execute(delete(GrammarTopic))

        # 批量插入
        count = 0
        for item in GRAMMAR_SEEDS:
            topic = GrammarTopic(
                code=item["code"],
                parent_code=item.get("parent_code"),
                board=item["board"],
                name=item["name"],
                name_en=item.get("name_en"),
                level=item["level"],
                sort_order=item.get("sort_order", 0),
                description=item.get("description"),
            )
            session.add(topic)
            count += 1

        await session.commit()
        print(f"✅ 成功导入 {count} 个语法知识点")

        # 打印统计
        for board_name, board_code in [("词性篇", "part_of_speech"), ("句子篇", "sentence"), ("时态篇", "tense")]:
            result = await session.execute(
                select(GrammarTopic).where(GrammarTopic.board == board_code)
            )
            topics = result.scalars().all()
            l1 = [t for t in topics if t.level == 1]
            l2 = [t for t in topics if t.level == 2]
            l3 = [t for t in topics if t.level == 3]
            print(f"  {board_name}: {len(l1)} 板块, {len(l2)} 大类, {len(l3)} 知识点")


if __name__ == "__main__":
    asyncio.run(seed_grammar_topics())
