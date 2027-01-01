"""拼音课程默认目录。

目录会在首次访问时写入数据库；这里保留版本化种子，便于新环境初始化和内容升级。
"""

CATALOG_VERSION = 2


def _item(symbol: str, example: str, pinyin: str, cue: str, tip: str, kind: str = "syllable") -> dict:
    return {
        "symbol": symbol,
        "example": example,
        "examplePinyin": pinyin,
        "cue": cue,
        "tip": tip,
        "kind": kind,
    }


DEFAULT_LESSONS = [
    {
        "id": "simple-finals", "order": 1, "title": "单韵母", "kicker": "张开嘴巴读韵母",
        "description": "认识 a、o、e、i、u、ü", "preview": "a o e", "color": "#d04a3a",
        "items": [
            _item("a", "啊", "ā", "嘴巴张大 a a a", "发音响亮，舌头自然放平。", "final"),
            _item("o", "喔", "ō", "嘴巴圆圆 o o o", "嘴唇拢圆，声音从口中送出。", "final"),
            _item("e", "鹅", "é", "嘴巴扁扁 e e e", "嘴角向两边展开，舌根稍微抬起。", "final"),
            _item("i", "衣", "yī", "牙齿对齐 i i i", "嘴角微微展开，声音细而长。", "final"),
            _item("u", "乌", "wū", "嘴巴突出 u u u", "嘴唇拢成小圆孔，向前突出。", "final"),
            _item("ü", "鱼", "yú", "小鱼吐泡 ü ü ü", "先发 i，保持舌位，再把嘴唇拢圆。", "final"),
        ],
    },
    {
        "id": "initials-one", "order": 2, "title": "声母（一）", "kicker": "轻轻短短读声母",
        "description": "练习 b、p、m、f、d、t、n、l", "preview": "b p m", "color": "#d9852b",
        "items": [
            _item("b", "爸", "bà", "双唇闭紧，再轻轻放开", "声音轻而短，不要读成“波”。", "initial"),
            _item("p", "坡", "pō", "双唇送出一股气", "把手放在嘴前，能感觉到气流。", "initial"),
            _item("m", "妈", "mā", "双唇闭紧，声音从鼻子出", "摸摸鼻子，发音时能感觉到振动。", "initial"),
            _item("f", "佛", "fó", "上牙轻碰下嘴唇", "让气流从唇齿之间慢慢出来。", "initial"),
            _item("d", "大", "dà", "舌尖抵住上牙床", "舌尖快速放开，声音轻短。", "initial"),
            _item("t", "他", "tā", "舌尖放开时要送气", "与 d 比一比，t 的气流更明显。", "initial"),
            _item("n", "你", "nǐ", "舌尖顶住，声音走鼻子", "先让鼻子振动，再放开舌尖。", "initial"),
            _item("l", "乐", "lè", "舌尖顶住，气从两边走", "和 n 对比，气流不走鼻腔。", "initial"),
        ],
    },
    {
        "id": "initials-two", "order": 3, "title": "声母（二）", "kicker": "牙齿舌头来帮忙",
        "description": "学完 23 个声母", "preview": "g k h · zh ch sh", "color": "#ba6b3d",
        "items": [
            _item("g", "哥", "gē", "舌根抬起，不送气", "和 k 对比，手心几乎感觉不到气流。", "initial"),
            _item("k", "科", "kē", "舌根放开，要送气", "把手放嘴前，感受明显气流。", "initial"),
            _item("h", "喝", "hē", "舌根靠近软腭", "让气流摩擦着出来。", "initial"),
            _item("j", "鸡", "jī", "舌面贴近上腭", "轻而短，不要读成“鸡”。", "initial"),
            _item("q", "七", "qī", "舌面放开并送气", "和 j 对比，q 的气流更强。", "initial"),
            _item("x", "西", "xī", "舌面留一条细缝", "气流轻轻摩擦出来。", "initial"),
            _item("zh", "知", "zhī", "舌尖翘起来", "zh 不送气，读得短。", "initial"),
            _item("ch", "吃", "chī", "翘舌并送气", "用手心感受 ch 的气流。", "initial"),
            _item("sh", "狮", "shī", "翘舌留缝", "气流从舌尖后慢慢出来。", "initial"),
            _item("r", "日", "rì", "翘舌并让声带振动", "摸喉咙，能感觉到振动。", "initial"),
            _item("z", "字", "zì", "舌尖平放，不送气", "与 zh 对比，舌尖不要翘。", "initial"),
            _item("c", "词", "cí", "平舌并送气", "与 ch 对比，舌尖在前。", "initial"),
            _item("s", "丝", "sī", "平舌留细缝", "像小蛇一样送出 s 的气流。", "initial"),
            _item("y", "衣", "yī", "牙齿对齐，声音轻短", "y 是声母，站在音节最前面。", "initial"),
            _item("w", "屋", "wū", "双唇拢圆，声音轻短", "w 是声母，不要拖长。", "initial"),
        ],
    },
    {
        "id": "tones", "order": 4, "title": "四个声调", "kicker": "让声音坐上小滑梯",
        "description": "读准一声、二声、三声、四声", "preview": "ā á ǎ à", "color": "#4d8179",
        "items": [
            _item("ˉ 一声", "妈", "mā", "一声平平高高", "声音保持平稳，像走平路。", "tone"),
            _item("ˊ 二声", "麻", "má", "二声就像上山坡", "声音从中间向上扬。", "tone"),
            _item("ˇ 三声", "马", "mǎ", "三声下坡又上坡", "声音先降再升，拐一个弯。", "tone"),
            _item("ˋ 四声", "骂", "mà", "四声就像下山坡", "声音从高处快速降下，要干脆。", "tone"),
        ],
    },
    {
        "id": "compound-finals", "order": 5, "title": "复韵母", "kicker": "两个韵母手拉手",
        "description": "读准 8 个复韵母和 1 个特殊韵母", "preview": "ai ei ui", "color": "#576ca8",
        "items": [
            _item("ai", "爱", "ài", "先 a 后 i，快速滑动", "两个音连读，中间不停。", "final"),
            _item("ei", "黑", "hēi", "先 e 后 i", "嘴形从半开慢慢变扁。", "final"),
            _item("ui", "水", "shuǐ", "先圆嘴，再快速展平", "声调帽子戴在 i 上。", "final"),
            _item("ao", "袄", "ǎo", "先张嘴，再把嘴拢圆", "a 响亮，o 轻短。", "final"),
            _item("ou", "藕", "ǒu", "从 o 自然滑向 u", "圆嘴开始，最后略收。", "final"),
            _item("iu", "六", "liù", "先扁嘴，再快速拢圆", "声调帽子戴在 u 上。", "final"),
            _item("ie", "叶", "yè", "先 i 后 e", "嘴角从展平到半开。", "final"),
            _item("üe", "月", "yuè", "先 ü 后 e", "见到 y 时 ü 去掉两点。", "final"),
            _item("er", "耳", "ěr", "卷起舌头直接读", "er 不能和声母相拼。", "final"),
        ],
    },
    {
        "id": "nasal-finals", "order": 6, "title": "鼻韵母", "kicker": "让声音穿过小鼻子",
        "description": "学全前鼻音和后鼻音", "preview": "an ang", "color": "#8a5b82",
        "items": [
            _item("an", "安", "ān", "舌尖向前收音", "前鼻音，收音位置靠前。", "final"),
            _item("en", "恩", "ēn", "嘴巴自然，舌尖前收", "声音短一些，不要拖长。", "final"),
            _item("in", "音", "yīn", "先 i，再用鼻音收尾", "嘴角展开，舌尖向前。", "final"),
            _item("un", "温", "wēn", "圆嘴起音，舌尖前收", "un 实际由 uen 省写而来。", "final"),
            _item("ün", "云", "yún", "先 ü，再前鼻音收尾", "和 y 相拼时去掉两点。", "final"),
            _item("ang", "昂", "áng", "嘴巴张大，舌根抬起", "后鼻音，收音位置靠后。", "final"),
            _item("eng", "灯", "dēng", "舌根抬起，鼻音收尾", "和 en 比，声音更靠后。", "final"),
            _item("ing", "鹰", "yīng", "先 i，再从后鼻腔收音", "保持嘴角展开。", "final"),
            _item("ong", "钟", "zhōng", "拢圆嘴，舌根抬起", "后鼻音要读得饱满。", "final"),
        ],
    },
    {
        "id": "spelling-rules", "order": 7, "title": "拼读规则", "kicker": "声母韵母碰一碰",
        "description": "两拼、三拼、ü 的省写规则", "preview": "b—a—bā", "color": "#36766d",
        "items": [
            _item("两拼法", "爸", "bà", "前音轻短，后音重，两音相连猛一碰", "先读 b，再快速滑向 à。", "rule"),
            _item("三拼法", "家", "jiā", "声轻介快韵母响", "j—i—ā 连起来，中间不停。", "rule"),
            _item("ü 省点", "去", "qù", "小 ü 见到 j q x，擦掉眼泪笑嘻嘻", "ju、qu、xu 里的 u 其实读 ü。", "rule"),
            _item("标调歌", "六", "liù", "有 a 不放过，没 a 找 o e", "i、u 并列标在后。", "rule"),
        ],
    },
    {
        "id": "whole-syllables", "order": 8, "title": "整体认读", "kicker": "看到它们直接读",
        "description": "掌握 16 个整体认读音节", "preview": "zhi chi shi", "color": "#35758a",
        "items": [
            _item(symbol, example, pinyin, "整体认读，不用拆开拼", tip, "whole")
            for symbol, example, pinyin, tip in [
                ("zhi", "知", "zhī", "翘舌整体读。"), ("chi", "吃", "chī", "翘舌并送气。"),
                ("shi", "狮", "shī", "翘舌，气流缓缓送出。"), ("ri", "日", "rì", "翘舌，声带振动。"),
                ("zi", "字", "zì", "平舌整体读。"), ("ci", "词", "cí", "平舌并送气。"),
                ("si", "丝", "sī", "平舌留细缝。"), ("yi", "衣", "yī", "i 自成音节写成 yi。"),
                ("wu", "屋", "wū", "u 自成音节写成 wu。"), ("yu", "鱼", "yú", "ü 见 y 去掉两点。"),
                ("ye", "叶", "yè", "ie 自成音节写成 ye。"), ("yue", "月", "yuè", "üe 自成音节写成 yue。"),
                ("yuan", "圆", "yuán", "üan 自成音节写成 yuan。"), ("yin", "音", "yīn", "in 自成音节写成 yin。"),
                ("yun", "云", "yún", "ün 自成音节写成 yun。"), ("ying", "鹰", "yīng", "ing 自成音节写成 ying。"),
            ]
        ],
    },
]


CONFUSION_GROUPS = [
    {"id": "bp", "title": "送气小侦探", "symbols": ["b", "p"], "tip": "把手放在嘴前：p 有明显气流，b 没有。", "examples": [["爸", "bà"], ["怕", "pà"]]},
    {"id": "dt", "title": "舌尖送气赛", "symbols": ["d", "t"], "tip": "舌尖位置相同，t 要送气。", "examples": [["大", "dà"], ["他", "tā"]]},
    {"id": "nl", "title": "鼻音边音辨一辨", "symbols": ["n", "l"], "tip": "n 的声音走鼻子，l 的气流从舌头两边走。", "examples": [["你", "nǐ"], ["里", "lǐ"]]},
    {"id": "zcs-zhchsh", "title": "平舌翘舌对对碰", "symbols": ["z c s", "zh ch sh"], "tip": "读 zh、ch、sh 时舌尖要翘起。", "examples": [["四", "sì"], ["是", "shì"]]},
    {"id": "an-ang", "title": "前后鼻音定位", "symbols": ["an", "ang"], "tip": "an 舌尖前收；ang 舌根抬起、声音靠后。", "examples": [["安", "ān"], ["昂", "áng"]]},
    {"id": "en-eng", "title": "en eng 听清楚", "symbols": ["en", "eng"], "tip": "eng 收音更靠后，口腔空间更大。", "examples": [["真", "zhēn"], ["灯", "dēng"]]},
    {"id": "in-ing", "title": "in ing 找位置", "symbols": ["in", "ing"], "tip": "ing 结尾时舌根抬起。", "examples": [["音", "yīn"], ["鹰", "yīng"]]},
]
