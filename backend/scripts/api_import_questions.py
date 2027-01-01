#!/usr/bin/env python3
"""
通过API批量导入PU0英语试题
"""
import requests
import json

BASE_URL = "http://localhost:8000/api/v1"

def login():
    """登录获取token"""
    response = requests.post(f"{BASE_URL}/auth/login", data={
        "username": "teacher1",
        "password": "teacher123"
    })
    if response.status_code == 200:
        data = response.json()
        return data.get("access_token")
    else:
        print(f"登录失败: {response.text}")
        return None

def get_knowledge_points(token):
    """获取知识点列表"""
    headers = {"Authorization": f"Bearer {token}"}
    response = requests.get(f"{BASE_URL}/knowledge-points?code_prefix=EN-PU0", headers=headers)
    if response.status_code == 200:
        data = response.json()
        return {kp["code"]: kp["id"] for kp in data.get("items", [])}
    else:
        print(f"获取知识点失败: {response.text}")
        return {}

def create_question(token, question_data, kp_ids):
    """创建试题"""
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    
    # 映射知识点编码到ID
    knowledge_point_ids = []
    for code in question_data.get("knowledge_points", []):
        if code in kp_ids:
            knowledge_point_ids.append(kp_ids[code])
    
    payload = {
        "subject": question_data["subject"],
        "grade": question_data.get("grade"),
        "question_type": question_data["question_type"],
        "difficulty": question_data.get("difficulty", 2),
        "content": question_data["content"],
        "answer": question_data["answer"],
        "analysis": question_data.get("analysis"),
        "knowledge_point_ids": knowledge_point_ids
    }
    
    response = requests.post(f"{BASE_URL}/questions", headers=headers, json=payload)
    return response

# PU0英语试题数据
QUESTIONS_DATA = [
    # ===== be动词 is/am/are 选择题 =====
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "I ___ a student.",
            "options": ["is", "am", "are", "be"]
        },
        "answer": {
            "correct": "B",
            "explanation": "I后面用am，这是be动词的基本用法。I am = 我是。"
        },
        "analysis": "考查be动词am的用法。主语I（我）后面接am。",
        "knowledge_points": ["EN-PU0-G-BE-AM", "EN-PU0-G-BE"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "She ___ my sister.",
            "options": ["is", "am", "are", "be"]
        },
        "answer": {
            "correct": "A",
            "explanation": "She（她）是第三人称单数，后面用is。"
        },
        "analysis": "考查be动词is的用法。第三人称单数（he/she/it/单数名词）后面接is。",
        "knowledge_points": ["EN-PU0-G-BE-IS", "EN-PU0-G-BE"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "They ___ happy.",
            "options": ["is", "am", "are", "be"]
        },
        "answer": {
            "correct": "C",
            "explanation": "They（他们）是复数，后面用are。"
        },
        "analysis": "考查be动词are的用法。复数主语后面接are。",
        "knowledge_points": ["EN-PU0-G-BE-ARE", "EN-PU0-G-BE"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "The cat ___ small.",
            "options": ["is", "am", "are", "be"]
        },
        "answer": {
            "correct": "A",
            "explanation": "The cat（这只猫）是单数名词，后面用is。"
        },
        "analysis": "考查be动词is与单数名词的搭配。",
        "knowledge_points": ["EN-PU0-G-BE-IS", "EN-PU0-G-BE"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 2,
        "content": {
            "text": "My brothers ___ tall.",
            "options": ["is", "am", "are", "be"]
        },
        "answer": {
            "correct": "C",
            "explanation": "My brothers（我的兄弟们）是复数名词，后面用are。"
        },
        "analysis": "考查be动词are与复数名词的搭配。",
        "knowledge_points": ["EN-PU0-G-BE-ARE", "EN-PU0-G-NOUN-PLUR"]
    },
    # ===== 人称代词选择题 =====
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "___ am a teacher.",
            "options": ["I", "You", "He", "She"]
        },
        "answer": {
            "correct": "A",
            "explanation": "am只能与I搭配使用，I am = 我是。"
        },
        "analysis": "考查人称代词主格I的用法。",
        "knowledge_points": ["EN-PU0-G-PRON-PERS", "EN-PU0-G-PRON"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "___ is my friend. He is Tom.",
            "options": ["I", "You", "He", "They"]
        },
        "answer": {
            "correct": "C",
            "explanation": "根据后面He is Tom可知，前面应该用He。"
        },
        "analysis": "考查人称代词主格He的用法。",
        "knowledge_points": ["EN-PU0-G-PRON-PERS", "EN-PU0-G-PRON"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "This is my mother. ___ is a doctor.",
            "options": ["I", "He", "She", "They"]
        },
        "answer": {
            "correct": "C",
            "explanation": "mother（妈妈）是女性，用She指代。"
        },
        "analysis": "考查人称代词主格She的用法。",
        "knowledge_points": ["EN-PU0-G-PRON-PERS", "EN-PU0-G-PRON", "EN-PU0-T-FAMILY"]
    },
    # ===== 指示代词选择题 =====
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "___ is a book. (近处)",
            "options": ["This", "That", "These", "Those"]
        },
        "answer": {
            "correct": "A",
            "explanation": "This用于指代近处的单数物品。"
        },
        "analysis": "考查指示代词This的用法，表示这个（近处单数）。",
        "knowledge_points": ["EN-PU0-G-PRON-DEMO", "EN-PU0-G-PRON"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "___ is a tree. (远处)",
            "options": ["This", "That", "These", "Those"]
        },
        "answer": {
            "correct": "B",
            "explanation": "That用于指代远处的单数物品。"
        },
        "analysis": "考查指示代词That的用法，表示那个（远处单数）。",
        "knowledge_points": ["EN-PU0-G-PRON-DEMO", "EN-PU0-G-PRON"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 2,
        "content": {
            "text": "___ are my books. (近处)",
            "options": ["This", "That", "These", "Those"]
        },
        "answer": {
            "correct": "C",
            "explanation": "These用于指代近处的复数物品。books是复数。"
        },
        "analysis": "考查指示代词These的用法，表示这些（近处复数）。",
        "knowledge_points": ["EN-PU0-G-PRON-DEMO", "EN-PU0-G-PRON", "EN-PU0-G-NOUN-PLUR"]
    },
    # ===== 疑问词选择题 =====
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "___ is your name? - My name is Tom.",
            "options": ["What", "Who", "Where", "How"]
        },
        "answer": {
            "correct": "A",
            "explanation": "询问名字用What。What is your name? = 你叫什么名字？"
        },
        "analysis": "考查疑问词What的用法，用于询问事物或名称。",
        "knowledge_points": ["EN-PU0-G-WH-WHAT", "EN-PU0-G-WH"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "___ is that? - That is my father.",
            "options": ["What", "Who", "Where", "How"]
        },
        "answer": {
            "correct": "B",
            "explanation": "询问人用Who。Who is that? = 那个人是谁？"
        },
        "analysis": "考查疑问词Who的用法，用于询问人。",
        "knowledge_points": ["EN-PU0-G-WH-WHO", "EN-PU0-G-WH", "EN-PU0-T-FAMILY"]
    },
    # ===== 名词复数选择题 =====
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "One cat, two ___.",
            "options": ["cat", "cats", "cates", "cat's"]
        },
        "answer": {
            "correct": "B",
            "explanation": "名词复数规则变化，一般加-s。cat -> cats"
        },
        "analysis": "考查名词复数规则变化，一般情况加-s。",
        "knowledge_points": ["EN-PU0-G-NOUN-PLUR-S", "EN-PU0-G-NOUN-PLUR", "EN-PU0-T-ANIMALS"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 2,
        "content": {
            "text": "One box, two ___.",
            "options": ["boxs", "box", "boxes", "box's"]
        },
        "answer": {
            "correct": "C",
            "explanation": "以x结尾的名词，复数加-es。box -> boxes"
        },
        "analysis": "考查名词复数规则变化，以s, x, ch, sh结尾的词加-es。",
        "knowledge_points": ["EN-PU0-G-NOUN-PLUR-ES", "EN-PU0-G-NOUN-PLUR"]
    },
    # ===== 颜色形容词选择题 =====
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "The sky is ___.",
            "options": ["red", "blue", "green", "yellow"]
        },
        "answer": {
            "correct": "B",
            "explanation": "天空是蓝色的。blue = 蓝色"
        },
        "analysis": "考查颜色形容词blue的用法。",
        "knowledge_points": ["EN-PU0-G-ADJ-COLOR", "EN-PU0-G-ADJ"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "Grass is ___.",
            "options": ["red", "blue", "green", "yellow"]
        },
        "answer": {
            "correct": "C",
            "explanation": "草是绿色的。green = 绿色"
        },
        "analysis": "考查颜色形容词green的用法。",
        "knowledge_points": ["EN-PU0-G-ADJ-COLOR", "EN-PU0-G-ADJ"]
    },
    # ===== 话题相关选择题 =====
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "My father's mother is my ___.",
            "options": ["mother", "sister", "grandmother", "aunt"]
        },
        "answer": {
            "correct": "C",
            "explanation": "father's mother = 爸爸的妈妈 = 奶奶 = grandmother"
        },
        "analysis": "考查家庭成员词汇grandmother。",
        "knowledge_points": ["EN-PU0-T-FAMILY"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "I eat ___ for breakfast.",
            "options": ["book", "bread", "pen", "table"]
        },
        "answer": {
            "correct": "B",
            "explanation": "breakfast = 早餐，应该吃食物。bread = 面包"
        },
        "analysis": "考查食物词汇bread。",
        "knowledge_points": ["EN-PU0-T-FOOD"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "A dog can ___.",
            "options": ["fly", "swim", "run", "read"]
        },
        "answer": {
            "correct": "C",
            "explanation": "狗会跑。run = 跑"
        },
        "analysis": "考查动物相关动词run。",
        "knowledge_points": ["EN-PU0-T-ANIMALS"]
    },
    # ===== 方位介词选择题 =====
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "The book is ___ the table.",
            "options": ["in", "on", "under", "at"]
        },
        "answer": {
            "correct": "B",
            "explanation": "on = 在...上面。书在桌子上。"
        },
        "analysis": "考查方位介词on的用法。",
        "knowledge_points": ["EN-PU0-G-PREP-LOC", "EN-PU0-G-PREP"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "The cat is ___ the box.",
            "options": ["in", "on", "at", "to"]
        },
        "answer": {
            "correct": "A",
            "explanation": "in = 在...里面。猫在盒子里。"
        },
        "analysis": "考查方位介词in的用法。",
        "knowledge_points": ["EN-PU0-G-PREP-LOC", "EN-PU0-G-PREP"]
    },
    # ===== 填空题 =====
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "I ___ a boy. (be动词)"
        },
        "answer": {
            "correct": "am",
            "explanation": "I后面用am。I am a boy. = 我是一个男孩。"
        },
        "analysis": "考查be动词am与I的搭配。",
        "knowledge_points": ["EN-PU0-G-BE-AM", "EN-PU0-G-BE"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "She ___ a girl. (be动词)"
        },
        "answer": {
            "correct": "is",
            "explanation": "She是第三人称单数，后面用is。"
        },
        "analysis": "考查be动词is与第三人称单数的搭配。",
        "knowledge_points": ["EN-PU0-G-BE-IS", "EN-PU0-G-BE"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "They ___ students. (be动词)"
        },
        "answer": {
            "correct": "are",
            "explanation": "They是复数，后面用are。"
        },
        "analysis": "考查be动词are与复数主语的搭配。",
        "knowledge_points": ["EN-PU0-G-BE-ARE", "EN-PU0-G-BE"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "___ is your name? (疑问词)"
        },
        "answer": {
            "correct": "What",
            "explanation": "询问名字用What。What is your name?"
        },
        "analysis": "考查疑问词What的用法。",
        "knowledge_points": ["EN-PU0-G-WH-WHAT", "EN-PU0-G-WH"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "___ is that man? (疑问词) - He is my father."
        },
        "answer": {
            "correct": "Who",
            "explanation": "询问人用Who。Who is that man?"
        },
        "analysis": "考查疑问词Who的用法。",
        "knowledge_points": ["EN-PU0-G-WH-WHO", "EN-PU0-G-WH"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "One apple, two ___. (复数)"
        },
        "answer": {
            "correct": "apples",
            "explanation": "apple的复数是apples，一般名词复数加-s。"
        },
        "analysis": "考查名词复数规则变化。",
        "knowledge_points": ["EN-PU0-G-NOUN-PLUR-S", "EN-PU0-G-NOUN-PLUR", "EN-PU0-T-FOOD"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 2,
        "content": {
            "text": "One bus, two ___. (复数)"
        },
        "answer": {
            "correct": "buses",
            "explanation": "以s结尾的名词，复数加-es。bus -> buses"
        },
        "analysis": "考查名词复数规则变化，以s结尾加-es。",
        "knowledge_points": ["EN-PU0-G-NOUN-PLUR-ES", "EN-PU0-G-NOUN-PLUR"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "The book is ___ the desk. (方位介词：在...上面)"
        },
        "answer": {
            "correct": "on",
            "explanation": "on = 在...上面。"
        },
        "analysis": "考查方位介词on。",
        "knowledge_points": ["EN-PU0-G-PREP-LOC", "EN-PU0-G-PREP"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "The pen is ___ the pencil case. (方位介词：在...里面)"
        },
        "answer": {
            "correct": "in",
            "explanation": "in = 在...里面。"
        },
        "analysis": "考查方位介词in。",
        "knowledge_points": ["EN-PU0-G-PREP-LOC", "EN-PU0-G-PREP"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "___ is my book. (指示代词：这个)"
        },
        "answer": {
            "correct": "This",
            "explanation": "This = 这个，用于近处单数物品。"
        },
        "analysis": "考查指示代词This。",
        "knowledge_points": ["EN-PU0-G-PRON-DEMO", "EN-PU0-G-PRON"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "___ is a bird. (指示代词：那个，远处)"
        },
        "answer": {
            "correct": "That",
            "explanation": "That = 那个，用于远处单数物品。"
        },
        "analysis": "考查指示代词That。",
        "knowledge_points": ["EN-PU0-G-PRON-DEMO", "EN-PU0-G-PRON", "EN-PU0-T-ANIMALS"]
    },
    # ===== 更多选择题 =====
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "What color is a banana?",
            "options": ["Red", "Blue", "Yellow", "Green"]
        },
        "answer": {
            "correct": "C",
            "explanation": "香蕉是黄色的。yellow = 黄色"
        },
        "analysis": "考查颜色词汇和食物词汇的综合运用。",
        "knowledge_points": ["EN-PU0-G-ADJ-COLOR", "EN-PU0-T-FOOD"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "My mother's brother is my ___.",
            "options": ["father", "uncle", "cousin", "grandfather"]
        },
        "answer": {
            "correct": "B",
            "explanation": "mother's brother = 妈妈的兄弟 = 舅舅/叔叔 = uncle"
        },
        "analysis": "考查家庭成员词汇uncle。",
        "knowledge_points": ["EN-PU0-T-FAMILY"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "We use ___ to write.",
            "options": ["book", "pen", "table", "chair"]
        },
        "answer": {
            "correct": "B",
            "explanation": "我们用钢笔写字。pen = 钢笔"
        },
        "analysis": "考查学校用品词汇pen。",
        "knowledge_points": ["EN-PU0-T-SCHOOL"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "It is cold. Put on your ___.",
            "options": ["T-shirt", "coat", "shorts", "sunglasses"]
        },
        "answer": {
            "correct": "B",
            "explanation": "天气冷，穿上外套。coat = 外套"
        },
        "analysis": "考查服装词汇coat和天气场景。",
        "knowledge_points": ["EN-PU0-T-CLOTHES", "EN-PU0-T-WEATHER"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 2,
        "content": {
            "text": "___ you a student? - Yes, I ___.",
            "options": ["Are; am", "Is; am", "Are; is", "Is; are"]
        },
        "answer": {
            "correct": "A",
            "explanation": "you后面用are，回答时I用am。Are you...? Yes, I am."
        },
        "analysis": "考查be动词在不同人称中的变化。",
        "knowledge_points": ["EN-PU0-G-BE-ARE", "EN-PU0-G-BE-AM", "EN-PU0-G-BE"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "I have two ___.",
            "options": ["foot", "foots", "feet", "feets"]
        },
        "answer": {
            "correct": "C",
            "explanation": "foot的复数是不规则变化feet。"
        },
        "analysis": "考查名词不规则复数变化。",
        "knowledge_points": ["EN-PU0-G-NOUN-PLUR"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "The bird can ___.",
            "options": ["swim", "fly", "run", "jump"]
        },
        "answer": {
            "correct": "B",
            "explanation": "鸟会飞。fly = 飞"
        },
        "analysis": "考查动物能力和动词fly。",
        "knowledge_points": ["EN-PU0-T-ANIMALS"]
    },
]

def main():
    print("开始导入PU0英语试题...")
    
    # 登录
    token = login()
    if not token:
        print("登录失败，退出")
        return
    print("登录成功")
    
    # 获取知识点
    kp_ids = get_knowledge_points(token)
    print(f"获取到 {len(kp_ids)} 个知识点")
    
    # 创建试题
    success_count = 0
    fail_count = 0
    
    for i, q_data in enumerate(QUESTIONS_DATA, 1):
        response = create_question(token, q_data, kp_ids)
        if response.status_code == 200:
            success_count += 1
            print(f"[{i}/{len(QUESTIONS_DATA)}] 创建成功: {q_data['content']['text'][:30]}...")
        else:
            fail_count += 1
            print(f"[{i}/{len(QUESTIONS_DATA)}] 创建失败: {response.text[:100]}")
    
    print(f"\n导入完成！成功: {success_count}, 失败: {fail_count}")

if __name__ == "__main__":
    main()
