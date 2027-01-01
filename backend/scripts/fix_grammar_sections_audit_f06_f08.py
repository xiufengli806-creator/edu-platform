"""语法知识内容校订 · 审计报告 F06 / F07 / F08（幂等，默认 dry-run）

背景：reports/mobile-comprehensive-audit-2026-10-23.md 指出 grammar_topics.sections
里存在知识性错误，学生从「语法 → 知识点详情」直接读到这些文字：

  F06 noun_02「常用不可数名词清单」把 noodles、beard 列为不可数；「抓一把/舀一勺」
      被当成判断依据。→ 移出错误词项，补「可数性取决于词义和用法」前提与
      a beard / some noodles / a rice 对照，food/fruit/time 限定义项。
  F07 noun_03 / noun_04「记忆口诀」写成「脚牙足鹅 mouse→mice」（词形张冠李戴），
      并把「o 结尾：有生命 -es / 无生命 -s」当成规则（推不出 heroes、photos、pianos）。
      → 不规则复数逐对写清，o 结尾按常见词列举 + 查词典。
  F08 verb_06 / noun_03 / numeral_03「常见错误」里同一句既标 ❌ 又标 ✅
      （Must I go now? / You mustn't smoke here. / We need five roofs. / fortyeth）。
      → 换成真正不同的一对错/对例句。

内容源 docs/grammar/*.md 已同步校订（该目录不入 git），本脚本负责把校订落到库。

运行：
  cd backend
  python scripts/fix_grammar_sections_audit_f06_f08.py           # 预览将改什么
  python scripts/fix_grammar_sections_audit_f06_f08.py --apply   # 写库
  python scripts/fix_grammar_sections_audit_f06_f08.py --check   # 只校验，有问题退出码 1
"""
import argparse
import json
import re
import sqlite3
import sys

DB_PATH = "ai_learning.db"

# ── 逐 (code, section title) 的定点替换：old 必须命中且只命中一次 ──
FIXES = [
    # ─ ─ ─ F06 ─ ─ ─
    {
        "code": "noun_02",
        "title": "常用不可数名词清单",
        "pairs": [
            (
                "**食物与饮料：**\n- rice（米饭）、bread（面包）、food（食物）、fruit（水果）",
                '**先看一条前提：** 英语里的可数性取决于**词义和用法**，不是看这个词译成中文像不像"一堆东西"。'
                '同一个词，这个义项不可数，另一个义项往往可数（见后面"既可数又不可数的词"）。'
                '下面的清单只列小学阶段最常用的那一个义项。\n\n'
                "**食物与饮料：**\n- rice（米饭）、bread（面包）、food（食物，总称）、fruit（水果，总称）",
            ),
            (
                "- soup（汤）、porridge（粥）、noodles（面条，注意：常以复数形式出现）",
                "- soup（汤）、porridge（粥）",
            ),
            (
                "- hair（头发，总称）、beard（胡子）、blood（血）",
                "- hair（头发，总称）、blood（血）",
            ),
            (
                "- garbage（垃圾）、rubbish（垃圾）、trash（垃圾）",
                "- garbage（垃圾）、rubbish（垃圾）、trash（垃圾）\n\n"
                "**容易误判的词（不在上面的清单里）：**\n\n"
                "这几个词常被当成不可数，其实是可数的，一定要按可数名词用：\n\n"
                "- **noodle** 一根面条可数，日常说\"面条\"通常用复数：some noodles、a bowl of noodles。"
                "❌ I like noodle. → ✅ I like noodles.\n"
                "- **beard** 胡子长在一个人的下巴上，也说 a beard：My father has a black beard. "
                "两位男士的胡子才是 two beards。\n"
                "- 判断办法不是\"中文像不像一堆\"，而是：**能不能加 a/an？能不能加 -s？** "
                "noodle → a noodle / two noodles，beard → a beard / beards，所以可数；"
                "rice 不能说 a rice，所以不可数。\n"
                "- food、fruit、time 这类词只在\"总称/不可数义项\"下才进清单："
                "foods 指多种食物、fruits 指多种水果、three times 指三次，那时它们是可数的。",
                "**容易误判的词（不在上面的清单里）：**",   # done_if：追加过的锚点
            ),
        ],
    },
    {
        "code": "noun_02",
        "title": "记忆技巧",
        "pairs": [
            (
                '判断方法：想一想——能用手"抓一把"还是"舀一勺"？\n- 抓得清（apple、pen）→ 可数\n- 舀得清（soup、juice）→ 不可数',
                '判断可数不可数，看**这个词在句子里是什么意思**，再问两句：\n\n'
                "1. 能不能直接放在 a/an 后面？a rice ✗ → rice 不可数；a beard ✓ → beard 可数。\n"
                "2. 能不能加 -s 变成多个？two waters ✗ → water 不可数；some noodles ✓ → noodle 可数。\n\n"
                '用手"抓一把"还是"舀一勺"只是帮助感受，**不是语法规则**：'
                "rice 舀得出来却不可数，noodles 也是舀出来吃的却是可数名词。"
                '最终以"能否 a/an、能否加 -s"和词典标注为准。',
            ),
        ],
    },

    # ─ ─ ─ F07 ─ ─ ─
    {
        "code": "noun_03",
        "title": "名词复数的变化规则",
        "pairs": [
            (
                "**5. 以 o 结尾：**\n\n**有生命的（通常加 -es）：**  ",
                "**5. 以 o 结尾：**\n\n"
                "o 结尾没有一条能套所有词的规则。小学阶段就是把下面这几组常见词记牢，"
                "遇到没列出的词查词典。\n\n**加 -es 的（小学常考就这几个）：**  ",
            ),
            (
                "**无生命的（通常加 -s）：**  ",
                "**直接加 -s 的（多是从外语借来的词）：**  ",
            ),
            (
                "**两者皆可：**  ",
                "**两种写法都接受：**  ",
            ),
        ],
    },
    {
        "code": "noun_03",
        "title": "例句",
        "pairs": [
            (
                "- Mom bought some **potatoes**.（有生命 o 结尾加 -es）\n- I took many **photos**.（无生命 o 结尾加 -s）",
                "- Mom bought some **potatoes**.（potato 属于加 -es 的那组）\n"
                "- I took many **photos**.（photo 属于直接加 -s 的那组）",
            ),
        ],
    },
    {
        "code": "noun_03",
        "title": "记忆口诀",
        "pairs": [
            (
                "o 结尾分两类，有生命 -es 无生命 -s。\n\n"
                "**不规则复数口诀：**  \n"
                "男人女人 man→men，  \n"
                "脚牙足鹅 mouse→mice，  \n"
                "孩子加 -ren，绵羊鹿鱼不变身。",
                "o 结尾别乱套，常见词记牢，拿不准就查词典。\n\n"
                "**不规则复数要一个个记，别把它们拼成一句：**  \n"
                "man → men（男人），woman → women（女人），  \n"
                "foot → feet（脚），tooth → teeth（牙齿），  \n"
                "goose → geese（鹅），mouse → mice（老鼠），  \n"
                "child → children（孩子），sheep/deer/fish 单复数同形。",
            ),
        ],
    },
    {
        "code": "noun_04",
        "title": "记忆口诀",
        "pairs": [
            (
                "**不规则复数口诀：**  \n"
                "男人女人 man→men，  \n"
                "脚牙足鹅 mouse→mice，  \n"
                "孩子加 -ren，  \n"
                "绵羊鹿鱼不变身。",
                "**不规则复数要一个个记，别把它们拼成一句：**  \n"
                "man → men（男人），woman → women（女人），  \n"
                "foot → feet（脚），tooth → teeth（牙齿），  \n"
                "goose → geese（鹅），mouse → mice（老鼠），  \n"
                "child → children（孩子），  \n"
                "sheep/deer/fish 单复数同形。",
            ),
        ],
    },

    # ─ ─ ─ F08 ─ ─ ─
    {
        "code": "noun_03",
        "title": "常见错误",
        "pairs": [
            (
                "❌ 错误：We need five **roofs**.（roof 是例外，直接加 -s）✅ 正确  \n"
                "但：We need five **lives**.（life 以 fe 结尾，变 fe 为 v 加 -es）",
                "❌ 错误：We need five **roofes**.（roof 是 f/fe 规则的例外，直接加 -s）  \n"
                "✅ 正确：We need five **roofs**.\n\n"
                "❌ 错误：Our **lifes** are important.（life 以 fe 结尾，变 fe 为 v 加 -es）  \n"
                "✅ 正确：Our **lives** are important.",
            ),
            (
                "❌ 错误：I like **potatos**.（potato 有生命，加 -es）",
                "❌ 错误：I like **potatos**.（potato 要加 -es）",
            ),
            (
                "❌ 错误：She has two **womans**.（woman 不规则，变 man→men）",
                "❌ 错误：She has two **womans**.（woman 不规则：woman→women）",
            ),
        ],
    },
    {
        "code": "noun_04",
        "title": "常见错误",
        "pairs": [
            (
                "❌ 错误：There are five **womans**.（woman 不规则，变 man→men）",
                "❌ 错误：There are five **womans**.（woman 不规则：woman→women）",
            ),
        ],
    },
    {
        "code": "verb_06",
        "title": "常见错误",
        "pairs": [
            (
                '❌ 错误：**Must** I go now? — Yes, you **must**.（must 提问，回答用 must 或 needn\'t）\n'
                "✅ 正确：**Must** I go now? — Yes, you must. / No, you needn't.",
                '❌ 错误：**Must** I go now? — No, you **mustn\'t**.（否定回答要说"不必"，不能用 mustn\'t）\n'
                "✅ 正确：**Must** I go now? — No, you needn't. / — Yes, you **must**.",
            ),
            (
                '❌ 错误：You **mustn\'t** smoke here.（mustn\'t 表示"禁止"）\n'
                '✅ 正确：You **mustn\'t** smoke here.（这里禁止吸烟。）',
                '❌ 错误：You **must not to smoke** here.（must not 后面仍接动词原形）\n'
                '✅ 正确：You **mustn\'t smoke** here.（mustn\'t 表示"禁止"，就是禁止吸烟标志上的说法）\n\n'
                "❌ 错误：He **musts** finish his homework.（情态动词没有人称变化）\n"
                "✅ 正确：He **must** finish his homework.\n\n"
                '**提醒：** mustn\'t 是"禁止"，don\'t have to / needn\'t 才是"不必"，'
                "两个意思不同，不要把同一句当成错句背。",
            ),
        ],
    },
    {
        "code": "numeral_03",
        "title": "常见错误",
        "pairs": [
            (
                "❌ 错误：**two thirds** of the students（分子大于1，分母加 -s）✅ 正确\n"
                "但：**one third** of the students（分子为1，分母不加 -s）✅ 正确",
                "❌ 错误：Two **third** of the students passed.（分子大于 1，分母要加 -s）\n"
                "✅ 正确：Two **thirds** of the students passed.（one third 分子为 1，分母不加 -s）",
            ),
            (
                "❌ 错误：**fortieth**（拼写错误）\n✅ 正确：**fortieth**（forty 变 y 为 i 加 eth）",
                "❌ 错误：It's his **fortyeth** birthday.\n"
                "✅ 正确：It's his **fortieth** birthday.（forty 变 y 为 i 加 eth）",
            ),
        ],
    },
]

# ── 题目讲解里沿用旧口诀的，一并校正（F07：o 结尾不作通用规则）──
EXPLANATION_FIXES = [
    {
        "id": "03845736-58ed-4106-95ff-6d147d36ab63",
        "old": "无生命 o 结尾加 -s（photo→photos）；有生命 o 结尾加 -es（potato→potatoes）。",
        "new": "o 结尾没有能套所有词的规则，按常见词记：photo→photos 直接加 -s，"
               "potato→potatoes 加 -es（拿不准就查词典）。",
    },
]

# ── --check 用的残留判据：命中即视为未修好 ──
BANNED = [
    ("noun_02", "noodles（面条，注意：常以复数形式出现）"),
    ("noun_02", "beard（胡子）"),
    ("noun_02", '判断方法：想一想——能用手"抓一把"'),
    ("noun_03", "有生命 -es 无生命 -s"),
    ("noun_03", "有生命 o 结尾加 -es"),
    ("noun_03", "脚牙足鹅"),
    ("noun_03", "We need five **roofs**.（roof 是例外"),
    ("noun_04", "脚牙足鹅"),
    ("verb_06", "Yes, you **must**.（must 提问"),
    ("numeral_03", "**fortieth**（拼写错误）"),
]


def _sections(cur, code):
    row = cur.execute("select sections from grammar_topics where code=?", (code,)).fetchone()
    if not row:
        sys.exit(f"❌ 库里没有 grammar_topics.code={code}")
    return json.loads(row[0])


def _norm(line: str) -> str:
    """比对错/对例句：去标记、去括号注释、去空白"""
    t = line.replace("❌", "").replace("✅", "")
    t = re.sub(r"\*", "", t)
    t = re.sub(r"^\s*(错误|正确)\s*[:：]?\s*", "", t)
    t = re.sub(r"（[^）]*）", "", t)
    return t.rstrip("。，.、 \n")


def _dup_mistakes(cur):
    """返回 mistake 段落里『同一句既标错又标对』的清单"""
    hits = []
    for code, raw in cur.execute("select code, sections from grammar_topics order by code").fetchall():
        try:
            secs = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            continue
        for idx, s in enumerate(secs or []):
            if s.get("type") != "mistake":
                continue
            wrong, right = set(), set()
            for line in (s.get("content") or "").split("\n"):
                l = line.strip()
                if l.startswith("❌"):
                    wrong.add(_norm(l))
                elif l.startswith("✅"):
                    right.add(_norm(l))
            same = sorted(x for x in wrong & right if len(x) > 8)
            if same:
                hits.append((code, idx, s.get("title"), same))
    return hits


def apply_explanation_fixes(cur, write: bool) -> int:
    """题目讲解的定点改写（只动 content.explanation / answer.explanation）"""
    changed = 0
    for fix in EXPLANATION_FIXES:
        row = cur.execute("select content, answer from questions where id=?", (fix["id"],)).fetchone()
        if not row:
            print(f"   · 题目 {fix['id'][:8]} 不存在，跳过讲解校正")
            continue
        new_id = fix["id"]
        cols = {}
        for name, raw in (("content", row[0]), ("answer", row[1])):
            obj = json.loads(raw or "{}")
            before = json.dumps(obj, ensure_ascii=False)
            after = before.replace(fix["old"], fix["new"])
            if after != before:
                obj = json.loads(after)
                cols[name] = json.dumps(obj, ensure_ascii=False)
        if not cols:
            if fix["new"] in (row[0] or ""):
                print(f"   · 题目 {new_id[:8]} 讲解已是校订后文本，跳过")
                continue
            sys.exit(f"❌ 题目 {new_id} 的讲解里找不到待替换原文：{fix['old'][:30]}…")
        changed += 1
        sets = ", ".join(f"{k}=?" for k in cols)
        print(f"✎ 题目 {new_id[:8]} 讲解已校正" + ("" if write else "（dry-run）"))
        if write:
            cur.execute(f"update questions set {sets} where id=?", [*cols.values(), new_id])
    return changed


def check(cur) -> int:
    bad = []
    for code, frag in BANNED:
        for s in _sections(cur, code):
            if frag in (s.get("content") or ""):
                bad.append(f"[{code}/{s['title']}] 仍有问题表述：{frag}")
    for code, idx, title, lines in _dup_mistakes(cur):
        for x in lines:
            bad.append(f"[{code}/section{idx}/{title}] 同一句既标错又标对：{x[:60]}")
    for fix in EXPLANATION_FIXES:
        raw = cur.execute("select content from questions where id=?", (fix["id"],)).fetchone()
        if raw and fix["old"] in (raw[0] or ""):
            bad.append(f"[题目 {fix['id'][:8]}] 讲解里仍有旧口诀：{fix['old'][:30]}")
    if bad:
        print("❌ 校验未通过：")
        for b in bad:
            print("  ", b)
        return 1
    dup = _dup_mistakes(cur)
    print(f"✅ 校验通过：{len(BANNED)} 条判据无残留，mistake 段落无错对同句（已扫描全部语法知识点）")
    return 0


def apply_fixes(cur, write: bool) -> int:
    changed = 0
    for fix in FIXES:
        code, title = fix["code"], fix["title"]
        secs = _sections(cur, code)
        matched = [i for i, s in enumerate(secs) if s.get("title") == title]
        if len(matched) != 1:
            sys.exit(f"❌ {code} 里标题为「{title}」的段落有 {len(matched)} 个，无法定位")
        i = matched[0]
        content = secs[i].get("content") or ""
        original = content
        for pair in fix["pairs"]:
            old, new = pair[0], pair[1]
            done_if = pair[2] if len(pair) > 2 else None
            # 幂等判据分两种：
            # 1) done_if——只有改完才存在的锚点（用于追加型改写，old 是 new 的子串）
            # 2) new in content——old 比 new 长时（删词型改写），old 已不在但 new 已在
            if done_if and done_if in content:
                print(f"   · [{code}/{title}] 已是校订后文本，跳过")
                continue
            n = content.count(old)
            if n == 0:
                if new in content:
                    print(f"   · [{code}/{title}] 已是校订后文本，跳过")
                    continue
                sys.exit(f"❌ [{code}/{title}] 未找到待替换原文：{old[:40]}…")
            if n > 1:
                sys.exit(f"❌ [{code}/{title}] 原文命中 {n} 次，为避免误改已中止：{old[:40]}…")
            content = content.replace(old, new)
        if content == original:
            print(f"＝ [{code}/{title}] 无需改动")
            continue
        secs[i]["content"] = content
        changed += 1
        print(f"✎ [{code}/{title}] 已校订（{len(original)} → {len(content)} 字）" + ("" if write else "（dry-run）"))
        if write:
            cur.execute(
                "update grammar_topics set sections=? where code=?",
                (json.dumps(secs, ensure_ascii=False), code),
            )
    return changed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="写库（默认只预览）")
    ap.add_argument("--check", action="store_true", help="只校验残留问题")
    args = ap.parse_args()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    if args.check:
        sys.exit(check(cur))

    print(f"目标库：{DB_PATH}｜语法知识点段落校订（F06 不可数清单 / F07 复数口诀 / F08 错对同句）")
    changed = apply_fixes(cur, args.apply) + apply_explanation_fixes(cur, args.apply)
    if args.apply:
        conn.commit()
        print(f"\n✅ 已写库：更新 {changed} 个段落")
        sys.exit(check(cur))
    print(f"\n[dry-run] 将更新 {changed} 个段落，加 --apply 正式写库（请先备份 ai_learning.db）")


if __name__ == "__main__":
    main()
