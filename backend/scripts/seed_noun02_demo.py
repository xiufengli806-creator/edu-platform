"""
noun_02 单叶子「四维裂变」打样入库脚本 · 标准双关联示范

背景：验证《设计规范》§六 v0.3.1 定的双关联架构——
  主关联 question_knowledge_points → knowledge_points(PU)  驱动「随手练 practice.py 抽题 + 画像」
  辅关联 content.grammar_topic_codes → grammar_topics(113) 驱动「语法闯关 grammar.py」

本批 10 题（覆盖 8 模板：A1×2/A2/C1/B2/E1/A5×2/A6/填空），全部源自 grammar_topics.noun_02
的 6 个 section（4 rule + 1 tip + 1 mistake），语义主关联落点唯一且干净：
  knowledge_points.EN-5720CDB7（PU1·U4·可数与不可数名词）

- source='template_generate'（放量新标识，与校验用 sample_v2 区分）
- 幂等：apply 前按 grammar_topic_codes 含 noun_02 精确清除本批（含其 qkp 链），可反复重跑
- 只影响本批题，绝不动 sample_v2 / 其它科目
- 备份：正式 apply 前请手动备份 ai_learning.db

运行:
  cd backend
  python scripts/seed_noun02_demo.py            # dry-run 预览
  python scripts/seed_noun02_demo.py --apply    # 写库
"""
import argparse
import json
import re
import sqlite3
import sys
import uuid
from datetime import datetime

DB_PATH = "ai_learning.db"
SUBJECT = "EN"
SOURCE = "template_generate"
GRAMMAR_CODE = "noun_02"                 # 辅关联：语法树叶子
KP_CODE = "EN-5720CDB7"                  # 主关联：PU 知识点 code


def _opts(arr):
    """["A. many", "B. much"] → {"A": "many", "B": "much"}"""
    obj = {}
    for item in arr or []:
        m = re.match(r"^([A-Z])[.、)\s]\s*(.*)$", item, re.S)
        if m:
            obj[m.group(1)] = m.group(2).strip()
        else:
            obj[item] = item
    return obj


# ── 10 道打样题（源自 noun_02 六个 section，逐题标注取材）──
QUESTIONS = [
    # 打样 1 · A1 grammar_choice  ← rule[0] 区别 + mistake[5]
    {"sub_type": "grammar_choice", "domain": "grammar", "grade": 4, "difficulty": 2,
     "question_type": "choice",
     "content": {"text": "Choose the best answer.（选出最佳答案）\nWe don't have ______ rice left, so we can't make any porridge.",
                 "options": ["A. many", "B. much", "C. a few", "D. a number of"]},
     "answer": {"correct": "B", "explanation": "rice（米饭）是不可数名词，表“许多/多少”用 much 不用 many；much rice = 很多米饭。many / a few / a number of 都只能修饰可数名词。"}},
    # 打样 2 · A1 grammar_choice  ← rule[2] 量词
    {"sub_type": "grammar_choice", "domain": "grammar", "grade": 3, "difficulty": 2,
     "question_type": "choice",
     "content": {"text": "Choose the best answer.（选出最佳答案）\nI'm thirsty. Can I have ______ of water?",
                 "options": ["A. a piece", "B. a glass", "C. a slice", "D. a kilo"]},
     "answer": {"correct": "B", "explanation": "水用容器量词 a glass of water（一杯水）。a piece 配纸/面包/建议，a slice 配面包/蛋糕，a kilo 表重量。"}},
    # 打样 3 · A2 word_form  ← rule[1] 清单 + mistake[5]
    {"sub_type": "word_form", "domain": "grammar", "grade": 4, "difficulty": 2,
     "question_type": "choice",
     "content": {"text": "Choose the correct form.（选出正确的形式）\nMy grandma gave me a lot of useful ______ about studying.",
                 "options": ["A. advice", "B. advices", "C. an advice", "D. piece advices"]},
     "answer": {"correct": "A", "explanation": "advice（建议）是不可数名词，没有复数，不能加 -s 也不能直接加 a/an；a lot of advice 正确。"}},
    # 打样 4 · C1 collocation  ← rule[2] 量词（固定搭配）
    {"sub_type": "collocation", "domain": "phrase", "grade": 4, "difficulty": 2,
     "question_type": "choice",
     "content": {"text": "Choose the best answer.（选出最佳答案）\nIt's cold outside. Mom made ______ of hot tea for us.",
                 "options": ["A. a cup", "B. a piece", "C. a slice", "D. a loaf"]},
     "answer": {"correct": "A", "explanation": "一杯热茶用 a cup of tea。a piece 配建议/新闻，a slice 配面包/蛋糕，a loaf 配面包（a loaf of bread）。"}},
    # 打样 5 · B2 odd_one_out  ← rule[1] 不可数清单
    {"sub_type": "odd_one_out", "domain": "vocabulary", "grade": 3, "difficulty": 1,
     "question_type": "choice",
     "content": {"text": "Find the different one.（找出不同类的一项）\nA. rice　　B. water　　C. egg　　D. bread",
                 "options": ["A. rice", "B. water", "C. egg", "D. bread"]},
     "answer": {"correct": "C", "explanation": "egg（鸡蛋）是可数名词（an egg, two eggs），其余 rice/water/bread 都是不可数名词。"}},
    # 打样 6 · E1 reading_mini  ← rule[3] 既可数又不可数（chicken）
    {"sub_type": "reading_mini", "domain": "reading", "grade": 5, "difficulty": 3,
     "question_type": "choice",
     "content": {"text": "Read and choose.（读一读，选答案）\nAt Grandpa's farm there are ten chickens. They walk around all day. In the evening, Grandma cooks the chicken for dinner. It tastes delicious!\n\nThe first “chickens” (in “there are ten chickens”) means ______.",
                 "options": ["A. 鸡肉", "B. 小鸡（可数）", "C. 鸡这种肉（不可数）", "D. 鸡蛋"]},
     "answer": {"correct": "B", "explanation": "chicken 表“小鸡”时可数（ten chickens），表“鸡肉”时不可数（cooks the chicken）。第一句有 ten，故是“小鸡”。"}},
    # 打样 7 · A5 error_judgment（错句）  ← mistake[5]
    {"sub_type": "error_judgment", "domain": "grammar", "grade": 3, "difficulty": 2,
     "question_type": "judgment",
     "content": {"text": "True or False?（判断句子正误，正确选\"正确\"）\nThere are many furnitures in the living room."},
     "answer": {"correct": "错误", "explanation": "furniture（家具）是不可数名词，没有复数，不能用 many / 加 -s。正确：There is a lot of furniture in the living room."}},
    # 打样 8 · A5 error_judgment（正确句）  ← rule[0]
    {"sub_type": "error_judgment", "domain": "grammar", "grade": 3, "difficulty": 2,
     "question_type": "judgment",
     "content": {"text": "True or False?（判断句子正误，正确选\"正确\"）\nWater is very important to us."},
     "answer": {"correct": "正确", "explanation": "water 不可数，谓语用单数 is，句子正确。"}},
    # 打样 9 · A6 word_order  ← rule[0] 内嵌例句
    {"sub_type": "word_order", "domain": "grammar", "grade": 4, "difficulty": 3,
     "question_type": "choice",
     "content": {"text": "Put the words in order.（连词成句，选出正确的一项）\nimportant / Water / to / is / us",
                 "options": ["A. Water is important to us.", "B. Important Water is to us.", "C. Is Water important to us.", "D. Water important is to us."]},
     "answer": {"correct": "A", "explanation": "陈述句语序：主语 Water + 系动词 is + 表语 important + to us。C 是疑问句语序（be 提前），但本题无问号。"}},
    # 打样 10 · B3 spelling_fill（低频填空）  ← rule[2]
    {"sub_type": "spelling_fill", "domain": "vocabulary", "grade": 4, "difficulty": 2,
     "question_type": "fill_blank",
     "content": {"text": "Fill in the blank.（填空）\nI'd like a ______ of bread.（一片）"},
     "answer": {"correct": "piece", "explanation": "一片面包用 a piece of bread，piece 注意拼写 i-e-c-e。"}},
]


def _build_content(q):
    raw = q["content"]
    content = {
        "text": raw["text"],
        "answer": q["answer"]["correct"],
        "explanation": q["answer"]["explanation"],
        "sub_type": q["sub_type"],
        "domain": q["domain"],
        "grammar_topic_codes": [GRAMMAR_CODE],   # 辅关联
        "knowledge_point_code": KP_CODE,          # 主关联（PU code，运行时解析成 id）
        "images": raw.get("images", []),
    }
    if raw.get("options"):
        content["options"] = _opts(raw["options"])
    return content


def _resolve(cur):
    """解析 created_by 教师 + 主关联 knowledge_point.id"""
    row = cur.execute("SELECT id FROM users WHERE role IN ('teacher','admin','superadmin') LIMIT 1").fetchone()
    teacher_id = row[0] if row else None
    row = cur.execute("SELECT id FROM knowledge_points WHERE code=?", (KP_CODE,)).fetchone()
    kp_id = row[0] if row else None
    return teacher_id, kp_id


def _purge(cur):
    """幂等：删除本批（source=template_generate 且挂 noun_02）及其 qkp 链"""
    ids = [r[0] for r in cur.execute(
        "SELECT id FROM questions WHERE source=? AND content LIKE ?", (SOURCE, f'%"{GRAMMAR_CODE}"%')
    ).fetchall()]
    if not ids:
        return 0
    ph = ",".join("?" * len(ids))
    cur.execute(f"DELETE FROM question_knowledge_points WHERE question_id IN ({ph})", ids)
    cur.execute(f"DELETE FROM questions WHERE id IN ({ph})", ids)
    return len(ids)


def run(apply: bool):
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    teacher_id, kp_id = _resolve(cur)
    if not teacher_id:
        print("❌ 未找到教师用户（created_by 非空约束）"); sys.exit(1)
    if not kp_id:
        print(f"❌ 未找到主关联知识点 code={KP_CODE}"); sys.exit(1)

    by_type, by_qt = {}, {}
    for q in QUESTIONS:
        by_type[q["sub_type"]] = by_type.get(q["sub_type"], 0) + 1
        by_qt[q["question_type"]] = by_qt.get(q["question_type"], 0) + 1
    print(f"本批 {len(QUESTIONS)} 题 | 模板 {len(by_type)} 种 | 按题型 {by_qt}")
    print(f"主关联 knowledge_point: {KP_CODE} → id={kp_id}")
    print(f"辅关联 grammar_topic  : {GRAMMAR_CODE}")
    old = _purge(cur) if apply else cur.execute(
        "SELECT COUNT(*) FROM questions WHERE source=? AND content LIKE ?", (SOURCE, f'%"{GRAMMAR_CODE}"%')
    ).fetchone()[0]
    print(f"{'已清除' if apply else '将清除'}历史 {GRAMMAR_CODE} 本批记录: {old} 条")

    if not apply:
        print("\n[dry-run] 未写库。加 --apply 正式导入。")
        conn.close(); return

    now = datetime.utcnow().isoformat()
    n_q = n_link = 0
    for q in QUESTIONS:
        qid = str(uuid.uuid4())
        content = _build_content(q)
        answer_col = {"correct": q["answer"]["correct"], "explanation": q["answer"]["explanation"]}
        cur.execute("""
            INSERT INTO questions (id, subject, grade, question_type, difficulty, content, answer,
                                   created_by, created_at, updated_at, source, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
        """, (qid, SUBJECT, q["grade"], q["question_type"], q["difficulty"],
              json.dumps(content, ensure_ascii=False), json.dumps(answer_col, ensure_ascii=False),
              teacher_id, now, now, SOURCE))
        n_q += 1
        # 主关联：写入 question_knowledge_points（驱动随手练抽题 + 画像）
        cur.execute("""
            INSERT INTO question_knowledge_points (id, question_id, knowledge_point_id, is_primary, weight, created_at)
            VALUES (?, ?, ?, 1, 5, ?)
        """, (str(uuid.uuid4()), qid, kp_id, now))
        n_link += 1

    conn.commit()
    conn.close()
    print(f"✅ 导入 {n_q} 题 + 建立 {n_link} 条 question_knowledge_points 主关联（source={SOURCE}）")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    args = parser.parse_args()
    run(apply=args.apply)
