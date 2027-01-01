"""
英语听力题 · 难度评分器（单一事实源，供 seed / migrate 脚本共用）

难度不再只看音频词数，而由 4 个因子加权，机器自动分档：
  A 音频信息量 = min(10, 词数/6 + 句数 + max(0,行数-1) + (同组题数-1)*1.5)
  B 认知要求   = 能力轴映射  辨音1 / 应答2 / 细节3 / 推断5（取该题所有能力码的最大值）
  C 语音干扰度 = 仅听词题：选项间最高相似度(1-归一编辑距离)*6，封顶4；其它题型=0
  D 语法复杂度 = grammar 码映射 现在时/介词/词性1 · 过去/将来/进行/情态2 · 完成/被动/从句4
  S = A + B + C + D
  分档： S<=5 基础(1) | 6<=S<=11 进阶(2) | S>=12 挑战(3)
兜底： content.difficulty_manual 若人工填 1/2/3，则以人工为准。
"""
import re

# 能力轴 code -> 认知分值
COG_WEIGHT = {
    "LST-SK-phonetics": 1,   # 辨音（识别，认知低；其难度主要体现在 C 语音干扰度）
    "LST-SK-response": 2,    # 情景应答
    "LST-SK-detail": 3,      # 捕捉细节
    "LST-SK-infer": 5,       # 推断主旨/意图
}

_GRAM_HARD = ("perfect", "conditional", "passive", "relative", "infinitive", "gerund")
_GRAM_MID = ("past_continuous", "past_simple", "future", "present_continuous", "modal", "comparative")


def grammar_weight(codes):
    w = 0
    for x in codes or []:
        s = str(x).lower()
        if any(h in s for h in _GRAM_HARD):
            w = max(w, 4)
        elif any(m in s for m in _GRAM_MID):
            w = max(w, 2)
        else:
            w = max(w, 1)
    return w


def _ned(a, b):
    a, b = list(a), list(b)
    m, n = len(a), len(b)
    d = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        d[i][0] = i
    for j in range(n + 1):
        d[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            d[i][j] = min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] != b[j - 1]))
    return d[m][n]


def _voice_interference(sub_type, options):
    """听词题：选项两两相似度(1-归一编辑距离)的最大值，作为辨音干扰强度。"""
    if sub_type != "listen_word" or not options:
        return 0.0
    vals = list(options.values()) if isinstance(options, dict) else list(options)
    vals = [str(v).lower().strip() for v in vals if str(v).strip()]
    sims = []
    for i in range(len(vals)):
        for j in range(i + 1, len(vals)):
            mx = max(len(vals[i]), len(vals[j])) or 1
            sims.append(1 - _ned(vals[i], vals[j]) / mx)
    return min(4.0, max(sims) * 6) if sims else 0.0


def listening_difficulty(audio_text, sub_type="", options=None, grammar_codes=None,
                         group_question_count=1, ability_codes=None):
    """返回 (level:int, score:float)。level 1 基础 / 2 进阶 / 3 挑战。"""
    a = (audio_text or "").strip()
    words = len(a.split())
    sents = len([x for x in re.split(r"[.!?]+", a) if x.strip()])
    lines = len([l for l in a.splitlines() if l.strip()])

    A = min(10.0, words / 6 + sents + max(0, lines - 1) + (max(1, group_question_count) - 1) * 1.5)
    B = max([COG_WEIGHT.get(x, 0) for x in (ability_codes or [])] + [0])
    C = _voice_interference(sub_type, options)
    D = grammar_weight(grammar_codes)

    score = round(A + B + C + D, 1)
    if score <= 5:
        level = 1
    elif score <= 11:
        level = 2
    else:
        level = 3
    return level, score


def resolve_level(content, group_question_count=1, ability_codes=None, manual=None):
    """从 content dict 直接算 (level, score)，并处理人工覆盖 difficulty_manual。"""
    level, score = listening_difficulty(
        content.get("audio_text", ""),
        sub_type=content.get("sub_type", ""),
        options=content.get("options"),
        grammar_codes=content.get("grammar_topic_codes"),
        group_question_count=group_question_count,
        ability_codes=ability_codes,
    )
    m = manual if manual is not None else content.get("difficulty_manual")
    if str(m) in ("1", "2", "3"):
        level = int(m)
    return level, score
