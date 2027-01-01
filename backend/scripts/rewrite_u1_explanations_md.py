#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 7 条 U1 旧 HTML 讲解重写为 10-24 markdown 体例（本地写入 + 线上上传共用）。
体例参照 860e29b7「用 in、on、under 说位置」：
  #### 标题  /  ##### 1..5 分段  /  **重点** 加粗  /  末尾"记住这几点"列表 + ---
用法（在仓库根目录执行，路径按 cwd 解析）：
  backend/.venv/bin/python backend/scripts/rewrite_u1_explanations_md.py            # 生成 SQL
  backend/.venv/bin/python backend/scripts/rewrite_u1_explanations_md.py --apply DB # 应用到指定库
"""
import sqlite3
import sys

LOCAL = "backend/ai_learning.db"
NOW = "2026-10-26T13:40:00+00:00"

# id 前缀 -> (新标题, summary, content)
ROWS = {
    "01564ebb": ("用 How old 问年龄",
                 "想知道别人几岁，英语用 How old 开头提问。问 you 用 are，问 he/she 用 is。",
                 """#### 用 How old 问年龄

##### 1. 什么时候用

想知道别人几岁，英语用 **How old** 开头提问。它比直接问"你多大"更礼貌，也是课本里最常用的问年龄句型。

问句的结构是：**How old + be 动词 + 人？**

##### 2. 记住两个问句

**How old are you?** 你多大了？

问"你"时用 are，因为 you 对应的 be 动词是 are。

**How old is he?** 他几岁了？

问"他、她、它"这样单个人，用 is。问多个人时要说 How old are they?

##### 3. 怎样回答

**I'm five.** 我5岁了。

**I'm five years old.** 我5岁了。

两种说法意思一样，后一句更完整。five years old 里 year 要加 s，因为五已经不止一年。

**He is five.** 他5岁了。

回答时把问句里的 are / is 挪到人后面：I'm / He is / She is。

##### 4. 容易出错的地方

数词后面不能丢掉 years old 里的 s，说 five year old 是错的。

句尾加 too 表示"也"：**I'm five, too.** 我也5岁了。

##### 5. 记住这几点

- 问年龄用 How old 开头。
- 问 you 用 are，问 he / she 用 is。
- 回答用 I'm ... / He is ... / She is ...。
- 完整说法是 ... years old，year 要加 s。

---"""),
    "4619b099": ("this 和 these 怎么说",
                 "指着一样东西说\"这个\"用 this，指着好几样说\"这些\"用 these。区别只有一个：一个还是一群。",
                 """#### this 和 these 怎么说

##### 1. 一个和许多

指着一样东西说"这个"，用 **this**；指着好几样东西说"这些"，用 **these**。区别只有一个：一个还是一群。

##### 2. 句子里的样子

**This is a boy.** 这是一个男孩。

只有一个男孩，用 this，后面的 be 动词用 is。

**These are boys.** 这些是男孩。

有好几个男孩，用 these，be 动词换成 are，boy 也要加 s 变复数。

##### 3. 换成自己的家人

**This is my sister.** 这是我的姐妹。

**These are my sisters.** 这些是我的姐妹们。

单数用 this is，复数用 these are。my 后面的名词同样要跟着变：sister → sisters。

##### 4. 容易混淆的地方

this 和 these 不能和 is / are 随便配：this 只配 is，these 只配 are，说 These is boys 是错的。

名词单复数也要一起改：this is a boy，但 these are boys，不能说 these are boy。

##### 5. 记住这几点

- 一个用 this，一群用 these。
- this 配 is，these 配 are。
- 名词跟着变：单数不加 s，复数加 s。
- 开口前先数一数：一样东西还是一群东西。

---"""),
    "a54e3b7a": ("打招呼和介绍自己",
                 "见面先说 Hello. / Hi!，再介绍自己：I'm ... 或 My name is ...；问别人名字用 What's your name?",
                 """#### 打招呼和介绍自己

##### 1. 见面先打招呼

和别人见面，最简单的说法是 **Hello.** 或 **Hi!** 意思都是"你好"，Hi 更随意一些。

##### 2. 说出自己的名字

**I'm Jenny.** 我叫 Jenny。

**My name is Jenny.** 我叫 Jenny。

这两句意思完全一样，可以随便选用。I'm 是 I am 的缩写，说的时候连成一个音。

##### 3. 问别人的名字

**What's your name?** 你的名字是什么？

回答用 **My name is Anna.** 我叫 Anna，也可以直接说 I'm Anna.

##### 4. 介绍身边的人

**This is my brother.** 这是我的哥哥/弟弟。

**Is this your sister?** 这是你的姐姐/妹妹吗？

问"是不是"时，把 is 提到句子最前面。回答用 **Yes, she is.** 或 **No, she isn't.**

**Who's the girl?** 这个女孩是谁？

**She's my friend.** 她是我的朋友。

用 Who's 问"是谁"，回答直接说这个人是谁。

##### 5. 记住这几点

- 打招呼：Hello. / Hi!
- 说自己：I'm ... 或 My name is ...
- 问名字：What's your name?
- 介绍别人：This is my ...
- 问是不是：Is this your ...? 答 Yes, he is. / No, he isn't.

---"""),
    "d880e3b7": ("用 with 说\"带着什么\"",
                 "with 的意思是\"带着、拿着、和……在一起\"，用它就能把人和随身的东西连起来说。",
                 """#### 用 with 说"带着什么"

##### 1. 一个词把两样东西连起来

**with** 的意思是"带着、拿着、和……在一起"。有了它，一个短语里就能同时说清一个人和他身边的东西。

##### 2. 人 + with + 东西

**a man with a book** 一个拿着书的男人

**a boy with a boat** 一个拿着船的男孩

**a girl with crayons** 一个拿着蜡笔的女孩

先说人，再说 with，最后说这个人带着的东西，顺序不能颠倒。

##### 3. 人 + with + 人

**a woman with a boy** 一个带男孩的女人

with 后面也可以是人，表示"和某人在一起"。

##### 4. 说"家"的两个短语

**family tree** 家庭树

把家里人按辈分画成树的样子，就是 family tree，常用来介绍家人关系。

**a happy family** 一个快乐的家庭

happy 放在 family 前面修饰它，英语里形容词放在名词前面。

##### 5. 记住这几点

- with 表示"带着、拿着、和……在一起"。
- 顺序是：人 + with + 东西或人。
- 修饰名词的形容词放名词前面：a happy family。
- family tree 是介绍家人的图，不是真的树。

---"""),
    "518997a0": ("字母 c、m、b 怎么读",
                 "这一课学 c、m、b 三个辅音字母的读音，认熟就能自己拼读新单词。",
                 """#### 字母 c、m、b 怎么读

##### 1. 先认三个音

这一课学三个辅音字母的读音：**c、m、b**。它们在单词里各有固定的发音，认熟了就能自己拼读新词。

##### 2. c 读 /k/

**cat** 猫

**cafe** 咖啡馆

这两个词开头的 c 都读 /k/，像汉语"克"的起始音，但不要拖长，也不要额外加"e"的音。

##### 3. m 读 /m/

**mum** 妈妈

**mother** 妈妈

**Matt** 男孩名

发 /m/ 时双唇闭住，声音从鼻子出来。汉语"妈"的开头就是这个音，可以借它找感觉。

##### 4. b 读 /b/

**brother** 哥哥；弟弟

**book** 书

**blue** 蓝色

/b/ 和 /p/ 容易混：发 /b/ 时声带要振动，发 /p/ 时只有一股气。

##### 5. 记住这几点

- c 常读 /k/：cat、cafe。
- m 是鼻音 /m/：mum、mother。
- b 是浊音 /b/：book、blue，声带要振。
- 拼读时先把单个音读准，再把音连成词。

---"""),
    "0910cd05": ("家庭成员的核心词",
                 "介绍家人最常用的五个词：family、boy、girl、man、woman。",
                 """#### 家庭成员的核心词

##### 1. 五个词说清一家人

介绍家人时最先用到五个词：**family、boy、girl、man、woman**。第一个是"家"，后面四个说的是家里的人。

##### 2. family 家庭

**This is my family.** 这是我的家庭。

family 既可以指一家人，也可以指"家庭"这个概念，说"我的家人"常用 my family。

##### 3. boy 和 girl

**a boy** 一个男孩

**a girl** 一个女孩

boy 指男孩，girl 指女孩，多用于小孩子和年轻人。

##### 4. man 和 woman

**a man** 一个男人

**a woman** 一个女人

man 是成年男子，woman 是成年女子，两个词都是单数。说多个时变成 men 和 women，这是不规则变化，要单独记。

##### 5. 记住这几点

- family 指家庭或一家人。
- boy / girl 指男孩、女孩。
- man / woman 指成年男人、女人。
- 复数特殊：man → men，woman → women。
- 说一个人时记得加 a：a boy、a woman。

---"""),
    "746062c6": ("家里人怎么称呼",
                 "家里人怎么称呼：mum、dad、brother、sister、pet，前四个是家人，最后一个是宠物。",
                 """#### 家里人怎么称呼

##### 1. 每天都要用的五个词

**mum、dad、brother、sister、pet** —— 前四个是家里人，最后一个是家里养的小动物。介绍家庭时，这几个词出现得最多。

##### 2. mum 和 dad

**This is my mum.** 这是我妈妈。

**This is my dad.** 这是我爸爸。

mum 和 dad 是口语里最常用的说法，比 mother、father 更亲切，说的时候一般不加 a。

##### 3. brother 和 sister

**my brother** 我的哥哥；我的弟弟

**my sister** 我的姐姐；我的妹妹

英语里 brother 不区分哥哥和弟弟，sister 也不区分姐姐和妹妹，具体指谁要看上下文。

##### 4. pet 宠物

**a pet** 一只宠物

**my pet** 我的宠物

cat、dog 都可能是家里的 pet。pet 是可数名词，说一只时要加 a。

##### 5. 记住这几点

- mum / dad 是最常用的"妈妈、爸爸"。
- brother、sister 不分长幼，靠上下文判断。
- pet 指家里养的宠物。
- 说多个人要加 s：brothers、sisters、pets。

---"""),
}


def q(v):
    if v is None:
        return "NULL"
    if isinstance(v, (int, float)):
        return str(v)
    return "'" + str(v).replace("'", "''") + "'"


def build_sql():
    con = sqlite3.connect(f"file:{LOCAL}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    lines = ["-- U1 7 条讲解按 10-24 markdown 体例重写（title/summary/content/updated_at）", "BEGIN;"]
    for pre, (title, summary, content) in ROWS.items():
        r = con.execute("select id from knowledge_explanations where id like ?", (pre + "%",)).fetchone()
        assert r is not None, f"本地缺 {pre}"
        assert content.count("#####") == 5, f"{pre} 分段数不是 5"
        assert "#### " in content.splitlines()[0], f"{pre} 首行不是标题"
        assert "---" in content.rstrip().splitlines()[-1], f"{pre} 结尾缺分隔线"
        lines.append("UPDATE knowledge_explanations SET title=%s, summary=%s, content=%s, updated_at=%s "
                     "WHERE id=%s;" % (q(title), q(summary), q(content), q(NOW), q(r["id"])))
    lines.append("COMMIT;")
    con.close()
    return "\n".join(lines) + "\n"


def apply(db, sql):
    con = sqlite3.connect(db)
    con.executescript(sql)
    con.commit()
    ok = 0
    for pre, (title, summary, content) in ROWS.items():
        got = con.execute("select title, summary, content from knowledge_explanations where id like ?",
                          (pre + "%",)).fetchone()
        assert got and got[0] == title and got[1] == summary and got[2] == content, f"{pre} 回读不一致"
        ok += 1
    con.close()
    print(f"   {db}: 逐条回读一致 {ok}/7")
    return ok


def main():
    sql = build_sql()
    if "--apply" in sys.argv:
        db = sys.argv[sys.argv.index("--apply") + 1]
        print("应用 ->", db)
        assert apply(db, sql) == 7
        print("   ✅ 校验通过")
    else:
        path = "tmp/u1_rewrite.sql"
        open(path, "w").write(sql)
        print(f"已生成 {path}：" + "、".join(f"{k}({v[0]})" for k, v in ROWS.items()))


if __name__ == "__main__":
    main()
