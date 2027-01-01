#!/usr/bin/env python3
"""
增强 PU0 知识讲解内容 —— 为每个知识点补充更详细的讲解、例句、要点和扩展内容
直接在服务器上运行，更新 knowledge_explanations 表
"""
import json
import sqlite3
import os

DB_PATH = "/opt/edu-platform/backend/ai_learning.db"

# PU0 各知识点的增强内容
ENHANCEMENTS = {
    # ============ U1 ============
    "U1·Vocabulary 1 核心词汇": {
        "content": """<div class="explanation">
<h3>🎯 核心词汇精讲</h3>
<table class="word-table">
<tr><th>单词</th><th>音标</th><th>中文</th><th>例句</th></tr>
<tr><td><strong>family</strong></td><td>/ˈfæməli/</td><td>家庭</td><td>I love my <em>family</em>.</td></tr>
<tr><td><strong>boy</strong></td><td>/bɔɪ/</td><td>男孩</td><td>The <em>boy</em> is my brother.</td></tr>
<tr><td><strong>girl</strong></td><td>/ɡɜːrl/</td><td>女孩</td><td>The <em>girl</em> is singing.</td></tr>
<tr><td><strong>man</strong></td><td>/mæn/</td><td>男人</td><td>The <em>man</em> is tall.</td></tr>
<tr><td><strong>woman</strong></td><td>/ˈwʊmən/</td><td>女人</td><td>The <em>woman</em> is a teacher.</td></tr>
</table>

<h3>📝 用法辨析</h3>
<p><strong>man / woman</strong>：man 的复数是 <strong>men</strong>，woman 的复数是 <strong>women</strong>（注意发音变化 /ˈwɪmɪn/）。</p>
<p><strong>boy / girl</strong>：指小孩，复数直接加 -s → boys / girls。</p>

<h3>💡 记忆技巧</h3>
<p>🏠 想象一个场景：一个 <strong>man</strong> 和一个 <strong>woman</strong> 带着他们的 <strong>boy</strong> 和 <strong>girl</strong>，组成了一个幸福的 <strong>family</strong>。</p>
</div>""",
        "key_points": json.dumps([
            {"title": "掌握5个核心人物词汇", "content": "family（家庭）、boy（男孩）、girl（女孩）、man（男人）、woman（女人），注意每个词的准确发音和拼写。", "importance": "高"},
            {"title": "注意不规则复数变化", "content": "man→men, woman→women 是不规则变化，不能直接加-s。这是考试常考点。", "importance": "高"},
            {"title": "能在句子中正确运用", "content": "学会用这些词造句，如 'The boy is my friend.' 'My family is big.'", "importance": "中"},
        ]),
        "examples": json.dumps([
            {"text": "I have a big family.", "note": "我有一个大家庭。"},
            {"text": "The boy and the girl are playing.", "note": "男孩和女孩在玩耍。"},
            {"text": "The man and the woman are parents.", "note": "这位男士和女士是父母。"},
        ]),
        "extensions": json.dumps([
            {"title": "🌍 文化拓展", "content": "在英语国家，family 不仅指核心家庭（父母+孩子），还可以指大家庭（grandparents, uncles, aunts, cousins）。"},
            {"title": "🔗 相关词汇", "content": "father, mother, brother, sister, son, daughter — 这些是家庭成员的具体称谓，下一单元会详细学习。"},
        ]),
    },
    "U1·Vocabulary 2 家庭成员": {
        "content": """<div class="explanation">
<h3>🎯 家庭成员词汇精讲</h3>
<table class="word-table">
<tr><th>单词</th><th>音标</th><th>中文</th><th>例句</th></tr>
<tr><td><strong>father</strong></td><td>/ˈfɑːðər/</td><td>父亲</td><td>My <em>father</em> is a doctor.</td></tr>
<tr><td><strong>mother</strong></td><td>/ˈmʌðər/</td><td>母亲</td><td>My <em>mother</em> cooks well.</td></tr>
<tr><td><strong>brother</strong></td><td>/ˈbrʌðər/</td><td>兄弟</td><td>I have one <em>brother</em>.</td></tr>
<tr><td><strong>sister</strong></td><td>/ˈsɪstər/</td><td>姐妹</td><td>My <em>sister</em> is cute.</td></tr>
<tr><td><strong>grandpa</strong></td><td>/ˈɡrænpɑː/</td><td>爷爷/外公</td><td><em>Grandpa</em> tells stories.</td></tr>
<tr><td><strong>grandma</strong></td><td>/ˈɡrænmɑː/</td><td>奶奶/外婆</td><td><em>Grandma</em> bakes cookies.</td></tr>
</table>

<h3>📝 用法要点</h3>
<p>1. <strong>口语缩略</strong>：father→dad/daddy, mother→mom/mommy，更亲切。</p>
<p>2. <strong>所有格</strong>：my father's car（我爸爸的车），注意 's 的用法。</p>
<p>3. <strong>称呼</strong>：英语中直接叫 Dad/Mom，不像中文说"爸爸""妈妈"。</p>

<h3>💡 记忆技巧</h3>
<p>🌳 画一棵家庭树（family tree），把每个成员写上去，边画边读。</p>
</div>""",
        "key_points": json.dumps([
            {"title": "掌握6个家庭成员词汇", "content": "father, mother, brother, sister, grandpa, grandma，注意发音和拼写。", "importance": "高"},
            {"title": "了解口语缩略形式", "content": "father=dad, mother=mom，日常对话中更常用缩略形式。", "importance": "中"},
            {"title": "能用 'I have...' 描述家庭", "content": "如 'I have a brother and a sister.' 学会用完整句子表达。", "importance": "高"},
        ]),
        "examples": json.dumps([
            {"text": "This is my father. He is tall.", "note": "这是我爸爸，他很高。"},
            {"text": "I love my grandma.", "note": "我爱我的奶奶。"},
            {"text": "My brother and I play together.", "note": "我和弟弟/哥哥一起玩。"},
        ]),
        "extensions": json.dumps([
            {"title": "🌍 文化拓展", "content": "英语中不区分父系和母系：grandpa 可以指爷爷也可以指外公，uncle 可以指叔叔也可以指舅舅。"},
            {"title": "🎵 儿歌推荐", "content": "学唱 'Finger Family' 儿歌：Daddy finger, daddy finger, where are you? 帮助记忆家庭成员词汇。"},
        ]),
    },
    "U1·How old 询问年龄": {
        "content": """<div class="explanation">
<h3>🎯 语法：询问年龄 How old...?</h3>

<h3>📖 核心句型</h3>
<p>🔹 <strong>How old are you?</strong> — 你多大了？</p>
<p>🔹 <strong>I'm (数字) years old.</strong> — 我…岁了。</p>
<p>🔹 <strong>How old is he/she?</strong> — 他/她多大了？</p>
<p>🔹 <strong>He's/She's (数字) years old.</strong> — 他/她…岁了。</p>

<h3>📝 数字 1-12 复习</h3>
<p>one, two, three, four, five, six, seven, eight, nine, ten, eleven, twelve</p>

<h3>⚠️ 易错点</h3>
<p>❌ How old <s>is</s> you? → ✅ How old <strong>are</strong> you?（you 搭配 are）</p>
<p>❌ I'm ten <s>year</s> old. → ✅ I'm ten <strong>years</strong> old.（大于1要加s）</p>
</div>""",
        "key_points": json.dumps([
            {"title": "掌握 How old 问句结构", "content": "How old + be + 主语? 注意 be 动词随主语变化：are you / is he / is she。", "importance": "高"},
            {"title": "正确回答年龄", "content": "I'm + 数字 + years old. 注意 years 要加 s。口语中可简说 I'm + 数字。", "importance": "高"},
            {"title": "区分 is 和 are 的用法", "content": "you 用 are，he/she/it 用 is。这是 be 动词的基本变化规则。", "importance": "中"},
        ]),
        "examples": json.dumps([
            {"text": "How old are you? — I'm eight years old.", "note": "你几岁了？— 我八岁。"},
            {"text": "How old is your sister? — She's five.", "note": "你姐姐多大了？— 她五岁。"},
            {"text": "I'm ten. How about you?", "note": "我十岁。你呢？（口语简略形式）"},
        ]),
        "extensions": json.dumps([
            {"title": "💬 实用对话", "content": "在英语国家，直接问别人年龄是常见的社交话题（尤其对小朋友），不像在中国有时会觉得不太礼貌。"},
        ]),
    },
    "U1·this/these 指示代词": {
        "content": """<div class="explanation">
<h3>🎯 指示代词 this / these</h3>

<h3>📖 核心规则</h3>
<p>🔹 <strong>this</strong> — 这个（指近处的<strong>单个</strong>事物）</p>
<p>🔹 <strong>these</strong> — 这些（指近处的<strong>多个</strong>事物）</p>
<p>🔹 <strong>that</strong> — 那个（指远处的<strong>单个</strong>事物）</p>
<p>🔹 <strong>those</strong> — 那些（指远处的<strong>多个</strong>事物）</p>

<h3>📝 句型练习</h3>
<p>✅ <strong>This is</strong> a book.（这是一本书。）</p>
<p>✅ <strong>These are</strong> my friends.（这些是我的朋友。）</p>
<p>✅ <strong>That is</strong> a bird.（那是一只鸟。）</p>
<p>✅ <strong>Those are</strong> her shoes.（那些是她的鞋子。）</p>

<h3>⚠️ 易错点</h3>
<p>❌ This are my books. → ✅ <strong>These are</strong> my books.（复数用 these）</p>
<p>❌ These is a cat. → ✅ <strong>This is</strong> a cat.（单数用 this）</p>
</div>""",
        "key_points": json.dumps([
            {"title": "this/these 的近指用法", "content": "this + 单数名词，these + 复数名词。都指近处的事物。", "importance": "高"},
            {"title": "be 动词的搭配", "content": "This is... / These are... 注意 is 和 are 与单复数的一致性。", "importance": "高"},
            {"title": "与 that/those 的区别", "content": "this/these 指近处，that/those 指远处。四个词构成完整的指示代词系统。", "importance": "中"},
        ]),
        "examples": json.dumps([
            {"text": "This is my pencil. (指着近处的铅笔)", "note": "这是我的铅笔。"},
            {"text": "These are my shoes. (指着近处的鞋子)", "note": "这些是我的鞋子。"},
            {"text": "Is this your bag? — Yes, it is. / No, it isn't.", "note": "这是你的包吗？"},
        ]),
        "extensions": json.dumps([
            {"title": "🔍 拓展：指示代词做主语", "content": "This is my friend Tom. 这里的 this 不仅是指代，还用于介绍某人。在电话中说 This is... 表示'我是...'。"},
        ]),
    },
    "U1·介绍与问候": {
        "content": """<div class="explanation">
<h3>🎯 交际用语：介绍与问候</h3>

<h3>📖 打招呼</h3>
<p>🔹 <strong>Hello! / Hi!</strong> — 你好！</p>
<p>🔹 <strong>Good morning!</strong> — 早上好！</p>
<p>🔹 <strong>Good afternoon!</strong> — 下午好！</p>
<p>🔹 <strong>How are you?</strong> — 你好吗？</p>
<p>🔹 <strong>I'm fine, thank you.</strong> — 我很好，谢谢。</p>

<h3>📖 介绍自己和他人</h3>
<p>🔹 <strong>My name is... / I'm...</strong> — 我叫……</p>
<p>🔹 <strong>This is my friend, ...</strong> — 这是我的朋友……</p>
<p>🔹 <strong>Nice to meet you!</strong> — 很高兴认识你！</p>
<p>🔹 <strong>Nice to meet you, too!</strong> — 我也很高兴认识你！</p>

<h3>💡 使用场景</h3>
<p>🏫 在学校遇到新同学 → Hello! My name is... Nice to meet you!</p>
<p>🏠 家里来了客人 → Good morning! This is my sister.</p>
</div>""",
        "key_points": json.dumps([
            {"title": "掌握基本问候语", "content": "Hello/Hi/Good morning/Good afternoon/How are you 等日常问候，注意使用场景。", "importance": "高"},
            {"title": "学会自我介绍", "content": "My name is... / I'm... / This is my friend... 三种介绍方式灵活运用。", "importance": "高"},
            {"title": "礼貌回应", "content": "I'm fine, thank you. / Nice to meet you, too. 注意 too 不能省略。", "importance": "中"},
        ]),
        "examples": json.dumps([
            {"text": "A: Hello! My name is Amy. B: Hi! I'm Tom. Nice to meet you!", "note": "打招呼 + 自我介绍的完整对话。"},
            {"text": "A: Good morning, Miss Li! B: Good morning! How are you? A: I'm fine, thank you.", "note": "师生间的礼貌问候。"},
            {"text": "This is my sister, Lily. She's eight years old.", "note": "向别人介绍家人。"},
        ]),
        "extensions": json.dumps([
            {"title": "🌍 文化拓展", "content": "英语国家的人见面打招呼很随意，小朋友之间常用 Hi/Hey，对老师说 Good morning。不像中文有'吃了吗'这样的问候。"},
            {"title": "🎭 角色扮演", "content": "练习场景：你是新转来的学生，在教室门口遇到同学，用英语打招呼和自我介绍。"},
        ]),
    },
    "U1·Phonics 语音 c/m/b": {
        "content": """<div class="explanation">
<h3>🎯 自然拼读：字母 c, m, b 的发音</h3>

<h3>📖 字母发音</h3>
<p>🔹 <strong>c</strong> → /k/ 如 <strong>c</strong>at, <strong>c</strong>up, <strong>c</strong>ake</p>
<p>🔹 <strong>m</strong> → /m/ 如 <strong>m</strong>om, <strong>m</strong>ilk, <strong>m</strong>ap</p>
<p>🔹 <strong>b</strong> → /b/ 如 <strong>b</strong>oy, <strong>b</strong>ook, <strong>b</strong>ag</p>

<h3>📝 拼读练习</h3>
<p>看词拼读：c-a-t → cat! m-o-m → mom! b-a-g → bag!</p>
<p>听音写词：/kæt/ → c__t → cat ✅</p>

<h3>⚠️ 易混音</h3>
<p><strong>b</strong> /b/ vs <strong>d</strong> /d/：b 的肚子朝左（|3），d 的肚子朝右（|◄）。可以记：b 先写竖再写圆，d 先写圆再写竖。</p>
</div>""",
        "key_points": json.dumps([
            {"title": "掌握 c/m/b 三个辅音音素", "content": "c→/k/, m→/m/, b→/b/，每个音素的口型要准确。", "importance": "高"},
            {"title": "能看词拼读", "content": "看到由这三个辅音开头的单词，能正确发出首音并拼出整个词。", "importance": "高"},
            {"title": "区分 b 和 d 的发音和书写", "content": "b 和 d 是最容易混淆的字母，通过口型和书写笔顺来区分。", "importance": "中"},
        ]),
        "examples": json.dumps([
            {"text": "The cat sat on the mat. (c-a-t, m-a-t)", "note": "包含 c 和 m 首音的短句。"},
            {"text": "Big boy, big bag. (b 首音反复出现)", "note": "练习 b 音的短句。"},
        ]),
        "extensions": json.dumps([
            {"title": "🎵 发音歌谣", "content": "C says /k/, /k/, /k/, cat, cat, cat! M says /m/, /m/, /m/, mom, mom, mom! B says /b/, /b/, /b/, boy, boy, boy!"},
        ]),
    },
    "U1·核心短语": {
        "content": """<div class="explanation">
<h3>🎯 U1 核心短语精讲</h3>

<h3>📖 短语列表</h3>
<p>🔹 <strong>my family</strong> — 我的家庭</p>
<p>🔹 <strong>a big family</strong> — 一个大家庭</p>
<p>🔹 <strong>my brother and sister</strong> — 我的兄弟姐妹</p>
<p>🔹 <strong>look at</strong> — 看……</p>
<p>🔹 <strong>come here</strong> — 过来</p>

<h3>📝 短语运用</h3>
<p>✅ <strong>Look at</strong> my family photo!</p>
<p>✅ <strong>Come here</strong>, everyone!</p>
<p>✅ This is <strong>a big family</strong>.</p>
</div>""",
        "key_points": json.dumps([
            {"title": "掌握5个核心短语", "content": "my family, a big family, my brother and sister, look at, come here，能听懂并正确运用。", "importance": "高"},
            {"title": "look at 的用法", "content": "look at + 名词/代词，表示'看……'。注意 at 不能省略。", "importance": "中"},
        ]),
        "examples": json.dumps([
            {"text": "Look at my family! This is my dad.", "note": "看我的全家福！这是我爸爸。"},
            {"text": "Come here and say hello!", "note": "过来打个招呼！"},
        ]),
        "extensions": json.dumps([
            {"title": "🔗 拓展短语", "content": "look at 的反义词是 look away（看别处）；come here 的反义词是 go there（去那里）。"},
        ]),
    },
}

def update_explanations():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    updated = 0
    for kp_name, data in ENHANCEMENTS.items():
        # 查找知识点 ID
        cursor.execute(
            "SELECT id FROM knowledge_points WHERE name = ? AND subject = 'EN' AND level = 'PU0'",
            (kp_name,)
        )
        row = cursor.fetchone()
        if not row:
            print(f"  ⚠️  未找到知识点: {kp_name}")
            continue
        kp_id = row[0]

        # 查找现有讲解
        cursor.execute(
            "SELECT id FROM knowledge_explanations WHERE knowledge_point_id = ?",
            (kp_id,)
        )
        expl_row = cursor.fetchone()
        if not expl_row:
            print(f"  ⚠️  未找到讲解记录: {kp_name}")
            continue
        expl_id = expl_row[0]

        # 构建更新字段
        updates = []
        params = []
        if "content" in data:
            updates.append("content = ?")
            params.append(data["content"])
        if "key_points" in data:
            updates.append("key_points = ?")
            params.append(data["key_points"])
        if "examples" in data:
            updates.append("examples = ?")
            params.append(data["examples"])
        if "extensions" in data:
            updates.append("extensions = ?")
            params.append(data["extensions"])

        if updates:
            params.append(expl_id)
            sql = f"UPDATE knowledge_explanations SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(sql, params)
            updated += 1
            print(f"  ✅ 已更新: {kp_name}")

    conn.commit()
    conn.close()
    print(f"\n🎉 共更新 {updated} 条讲解")

if __name__ == "__main__":
    print("🚀 开始增强 PU0 知识讲解内容...\n")
    update_explanations()
