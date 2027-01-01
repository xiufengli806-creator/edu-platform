#!/usr/bin/env python3
"""
批量导入PU0英语试题 - 简化版
"""
import sqlite3
import uuid
import json
from datetime import datetime

# PU0试题数据
QUESTIONS_DATA = [
    # be动词 - is
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "This ___ my book.",
            "options": ["A. am", "B. is", "C. are", "D. be"]
        },
        "answer": {
            "correct": "B",
            "explanation": "This是单数，用is。"
        },
        "knowledge_points": ["EN-PU0-G-BE-IS"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "She ___ a student.",
            "options": ["A. am", "B. is", "C. are", "D. be"]
        },
        "answer": {
            "correct": "B",
            "explanation": "She是第三人称单数，用is。"
        },
        "knowledge_points": ["EN-PU0-G-BE-IS"]
    },
    # be动词 - am
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "I ___ happy.",
            "options": ["A. am", "B. is", "C. are", "D. be"]
        },
        "answer": {
            "correct": "A",
            "explanation": "I用am。"
        },
        "knowledge_points": ["EN-PU0-G-BE-AM"]
    },
    # be动词 - are
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "They ___ friends.",
            "options": ["A. am", "B. is", "C. are", "D. be"]
        },
        "answer": {
            "correct": "C",
            "explanation": "They是复数，用are。"
        },
        "knowledge_points": ["EN-PU0-G-BE-ARE"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "You ___ my friend.",
            "options": ["A. am", "B. is", "C. are", "D. be"]
        },
        "answer": {
            "correct": "C",
            "explanation": "You用are。"
        },
        "knowledge_points": ["EN-PU0-G-BE-ARE"]
    },
    # 代词 - 人称代词
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "___ am a student.",
            "options": ["A. I", "B. You", "C. He", "D. She"]
        },
        "answer": {
            "correct": "A",
            "explanation": "am与I搭配。"
        },
        "knowledge_points": ["EN-PU0-G-PRON-PERS"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "___ is my mother.",
            "options": ["A. I", "B. You", "C. She", "D. They"]
        },
        "answer": {
            "correct": "C",
            "explanation": "mother是女性单数，用She。"
        },
        "knowledge_points": ["EN-PU0-G-PRON-PERS"]
    },
    # 代词 - 指示代词
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 2,
        "content": {
            "text": "___ is my pen. (近处)",
            "options": ["A. This", "B. That", "C. These", "D. Those"]
        },
        "answer": {
            "correct": "A",
            "explanation": "This指近处单数。"
        },
        "knowledge_points": ["EN-PU0-G-PRON-DEMO"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 2,
        "content": {
            "text": "___ is a bird. (远处)",
            "options": ["A. This", "B. That", "C. These", "D. Those"]
        },
        "answer": {
            "correct": "B",
            "explanation": "That指远处单数。"
        },
        "knowledge_points": ["EN-PU0-G-PRON-DEMO"]
    },
    # 名词复数
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "One cat, two ___.",
            "options": ["A. cat", "B. cats", "C. cates", "D. caties"]
        },
        "answer": {
            "correct": "B",
            "explanation": "名词复数加s。"
        },
        "knowledge_points": ["EN-PU0-G-NOUN-PLUR-S"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 2,
        "content": {
            "text": "One box, two ___.",
            "options": ["A. boxs", "B. boxes", "C. boxies", "D. box"]
        },
        "answer": {
            "correct": "B",
            "explanation": "以x结尾加es。"
        },
        "knowledge_points": ["EN-PU0-G-NOUN-PLUR-ES"]
    },
    # 句型 - 自我介绍
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "What's ___ name? - My name is Tom.",
            "options": ["A. your", "B. you", "C. I", "D. my"]
        },
        "answer": {
            "correct": "A",
            "explanation": "询问对方名字用your。"
        },
        "knowledge_points": ["EN-PU0-P-INTRODUCE"]
    },
    # 句型 - 询问年龄
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "How old ___ you? - I'm seven.",
            "options": ["A. am", "B. is", "C. are", "D. be"]
        },
        "answer": {
            "correct": "C",
            "explanation": "You用are。"
        },
        "knowledge_points": ["EN-PU0-P-AGE", "EN-PU0-G-BE-ARE"]
    },
    # 句型 - 位置表达
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 2,
        "content": {
            "text": "Where is the cat? - It's ___ the box.",
            "options": ["A. in", "B. this", "C. that", "D. is"]
        },
        "answer": {
            "correct": "A",
            "explanation": "in表示在...里面。"
        },
        "knowledge_points": ["EN-PU0-P-WHERE"]
    },
    # 句型 - 喜好表达
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "choice",
        "difficulty": 1,
        "content": {
            "text": "___ you like apples? - Yes, I do.",
            "options": ["A. Do", "B. Are", "C. Is", "D. Does"]
        },
        "answer": {
            "correct": "A",
            "explanation": "you用Do提问。"
        },
        "knowledge_points": ["EN-PU0-P-LIKE"]
    },
    # 填空题 - be动词
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "He ___ (be) a teacher."
        },
        "answer": {
            "correct": "is",
            "explanation": "He是第三人称单数，be动词用is。"
        },
        "knowledge_points": ["EN-PU0-G-BE-IS"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "fill_blank",
        "difficulty": 1,
        "content": {
            "text": "We ___ (be) students."
        },
        "answer": {
            "correct": "are",
            "explanation": "We是复数，be动词用are。"
        },
        "knowledge_points": ["EN-PU0-G-BE-ARE"]
    },
    # 判断题
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "judgment",
        "difficulty": 1,
        "content": {
            "text": "I is a student. 这句话是正确的。"
        },
        "answer": {
            "correct": False,
            "explanation": "I应该用am，正确句子是I am a student."
        },
        "knowledge_points": ["EN-PU0-G-BE-AM"]
    },
    {
        "subject": "英语",
        "grade": 3,
        "question_type": "judgment",
        "difficulty": 1,
        "content": {
            "text": "They are friends. 这句话是正确的。"
        },
        "answer": {
            "correct": True,
            "explanation": "They是复数，用are，句子正确。"
        },
        "knowledge_points": ["EN-PU0-G-BE-ARE"]
    },
]

def get_knowledge_point_ids(cursor):
    cursor.execute("SELECT id, code FROM knowledge_points WHERE code LIKE 'EN-PU0-%'")
    return {row[1]: row[0] for row in cursor.fetchall()}

def get_teacher_id(cursor):
    cursor.execute("SELECT id FROM users WHERE role = 'teacher' LIMIT 1")
    result = cursor.fetchone()
    return result[0] if result else None

if __name__ == "__main__":
    conn = sqlite3.connect('ai_learning.db')
    cursor = conn.cursor()
    
    kp_map = get_knowledge_point_ids(cursor)
    print(f"已加载 {len(kp_map)} 个知识点")
    
    teacher_id = get_teacher_id(cursor)
    if not teacher_id:
        print("错误：未找到教师用户")
        exit(1)
    print(f"教师ID: {teacher_id}")
    
    now = datetime.utcnow().isoformat()
    question_count = 0
    relation_count = 0
    
    for q_data in QUESTIONS_DATA:
        question_id = str(uuid.uuid4())
        
        cursor.execute("""
            INSERT INTO questions (id, subject, grade, question_type, difficulty, content, answer, created_by, created_at, updated_at, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            question_id,
            q_data["subject"],
            q_data.get("grade"),
            q_data["question_type"],
            q_data.get("difficulty", 2),
            json.dumps(q_data["content"], ensure_ascii=False),
            json.dumps(q_data["answer"], ensure_ascii=False),
            teacher_id,
            now,
            now,
            "pu0_seed"
        ))
        question_count += 1
        
        for kp_code in q_data.get("knowledge_points", []):
            if kp_code in kp_map:
                relation_id = str(uuid.uuid4())
                kp_id = kp_map[kp_code]
                cursor.execute("""
                    INSERT INTO question_knowledge_points (id, question_id, knowledge_point_id, is_primary, weight, created_at)
                    VALUES (?, ?, ?, 1, 5, ?)
                """, (relation_id, question_id, kp_id, now))
                relation_count += 1
            else:
                print(f"警告：知识点 {kp_code} 不存在")
    
    conn.commit()
    conn.close()
    
    print(f"\n导入完成！")
    print(f"- 题目数量: {question_count}")
    print(f"- 知识点关联: {relation_count}")
