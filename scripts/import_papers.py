#!/usr/bin/env python3
"""
试题入库测试脚本
从已爬取的试题中选取，解析并导入到题库
"""
import os
import sys
import json
import sqlite3
import uuid
import re
from datetime import datetime

# 添加 backend 到 path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'backend'))
from app.services.question_import_service import QuestionImportService

PAPERS_DIR = os.path.join(os.path.dirname(__file__), 'output', 'papers')
DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'backend', 'ai_learning.db')
TEACHER_ID = '13ad9f2c-bad8-4aad-acf4-70c9a06e9592'

# 学科映射
SUBJECT_MAP = {
    '语文': 'ZH',
    '数学': 'MA',
    '英语': 'EN',
}

# 每年级选3套（语数外各1套）
# 手动选择内容质量好、编码正常的试卷
SELECTED_PAPERS = {
    1: [
        ('数学1年级', '2024年北师大版小学一年级数学下学期期末模拟测试卷'),
        ('英语1年级', '2015_2016学年度第二学期一攀登英语年级英语期末测试卷'),
        ('语文1年级', None),  # 编码有问题，需要找其他
    ],
    2: [
        ('数学2年级', '2025学年人教版二年级数学下册期中测试卷'),
        ('英语2年级', '2016_2017年度第一学期一起二年级英语期中试卷及答案有听力材料'),
        ('语文2年级', '2024统编版小学二年级语文上册期中提优测试卷'),
    ],
    3: [
        ('数学3年级', None),  # 编码有问题
        ('英语3年级', '2022_2023人教PEP小学英语三年级上册期末测试卷'),
        ('语文3年级', None),  # 编码有问题
    ],
    4: [
        ('数学4年级', '2025北师大版四年级数学上册期末综合复习卷'),
        ('英语4年级', '2021_2022学年人教PEP版四年级下册期末阶段质量预测卷'),
        ('语文4年级', '2024_2025统编版四年级语文下册期中模拟检测卷'),
    ],
    5: [
        ('数学5年级', None),
        ('英语5年级', '2022年五年级英语上册单元能力培优提升卷'),
        ('语文5年级', None),
    ],
    6: [
        ('数学6年级', '北师大版2025_2026学年小学六年级数学上册期末复习测试卷'),
        ('英语6年级', '2023年人教PEP版小学英语小升初_单选题精选精练_总复习'),
        ('语文6年级', None),
    ],
}


def find_available_papers():
    """找出每个分类下可用的试卷（content.txt > 1000 bytes）"""
    available = {}
    for subject_dir in sorted(os.listdir(PAPERS_DIR)):
        subject_path = os.path.join(PAPERS_DIR, subject_dir)
        if not os.path.isdir(subject_path):
            continue
        for paper_dir in sorted(os.listdir(subject_path)):
            content_file = os.path.join(subject_path, paper_dir, 'content.txt')
            if os.path.exists(content_file):
                size = os.path.getsize(content_file)
                if size > 1000:
                    available.setdefault(subject_dir, []).append((paper_dir, size))
    return available


def select_papers(available):
    """为每个年级选择3套可用的试卷"""
    selected = []
    grade_subjects = {1: [], 2: [], 3: [], 4: [], 5: [], 6: []}
    
    for subject_dir, papers in available.items():
        # 解析学科和年级
        for subject_name, subject_code in SUBJECT_MAP.items():
            if subject_name in subject_dir:
                grade_str = subject_dir.replace(subject_name, '')
                try:
                    grade = int(grade_str.replace('年级', ''))
                except:
                    continue
                # 选第一套可用的
                if grade in grade_subjects and len(grade_subjects[grade]) < 3:
                    paper_name, size = papers[0]
                    grade_subjects[grade].append({
                        'subject_dir': subject_dir,
                        'paper_name': paper_name,
                        'subject': subject_name,
                        'subject_code': subject_code,
                        'grade': grade,
                        'size': size,
                    })
                    # 移除已选的，下次选不同的
                    papers.pop(0)
                break
    
    for grade in sorted(grade_subjects.keys()):
        selected.extend(grade_subjects[grade])
    
    return selected


def parse_and_report(content_text, paper_name, subject, grade):
    """解析试题并报告结果"""
    parsed = QuestionImportService.parse_questions_from_text(content_text, 'auto')
    
    print(f"\n{'='*60}")
    print(f"📄 {paper_name}")
    print(f"   学科: {subject} | 年级: {grade} | 文本长度: {len(content_text)} 字符")
    print(f"   解析出 {len(parsed)} 道题目")
    
    type_counts = {}
    for q in parsed:
        t = q['question_type']
        type_counts[t] = type_counts.get(t, 0) + 1
    
    if type_counts:
        print(f"   题型分布: {type_counts}")
    
    for i, q in enumerate(parsed[:5]):
        text = q['content'].get('text', '')[:80]
        answer = q['answer'].get('correct', q['answer'].get('blanks', [''])[0] if q['answer'].get('blanks') else '')
        print(f"   [{i+1}] ({q['question_type']}) {text}...")
        print(f"       答案: {str(answer)[:60]}")
    
    if len(parsed) > 5:
        print(f"   ... 还有 {len(parsed) - 5} 道题")
    
    return parsed


def import_to_db(selected_papers, dry_run=False):
    """将解析的题目导入数据库"""
    conn = sqlite3.connect(DB_PATH)
    
    total_imported = 0
    total_parsed = 0
    
    for paper_info in selected_papers:
        content_file = os.path.join(
            PAPERS_DIR, paper_info['subject_dir'],
            paper_info['paper_name'], 'content.txt'
        )
        
        with open(content_file, 'r', encoding='utf-8') as f:
            content_text = f.read()
        
        parsed = parse_and_report(
            content_text, paper_info['paper_name'],
            paper_info['subject'], paper_info['grade']
        )
        total_parsed += len(parsed)
        
        if dry_run:
            continue
        
        # 导入到数据库
        for q in parsed:
            qid = str(uuid.uuid4())
            content_json = json.dumps(q['content'], ensure_ascii=False)
            answer_json = json.dumps(q['answer'], ensure_ascii=False)
            analysis = q.get('analysis') or ''
            
            try:
                conn.execute(
                    '''INSERT INTO questions 
                    (id, subject, grade, question_type, difficulty, content, answer, analysis, source, created_by, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (qid, paper_info['subject_code'], paper_info['grade'],
                     q['question_type'], 3, content_json, answer_json,
                     analysis, 'crawl_import', TEACHER_ID,
                     datetime.utcnow().isoformat(), datetime.utcnow().isoformat())
                )
                total_imported += 1
            except Exception as e:
                print(f"   ❌ 入库失败: {e}")
        
        conn.commit()
    
    conn.close()
    return total_parsed, total_imported


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true', help='只解析不入库')
    parser.add_argument('--list', action='store_true', help='列出可用试卷')
    args = parser.parse_args()
    
    print("📚 试题入库测试")
    print(f"   数据库: {DB_PATH}")
    print(f"   试卷目录: {PAPERS_DIR}")
    
    # 查找可用试卷
    available = find_available_papers()
    
    if args.list:
        print("\n📋 可用试卷列表:")
        for subject_dir, papers in sorted(available.items()):
            print(f"\n  {subject_dir}:")
            for name, size in papers:
                print(f"    - {name} ({size} bytes)")
        return
    
    # 选择试卷
    selected = select_papers(available)
    
    print(f"\n📝 已选择 {len(selected)} 套试卷:")
    for p in selected:
        print(f"  [{p['grade']}年级-{p['subject']}] {p['paper_name']} ({p['size']} bytes)")
    
    # 解析并入库
    if args.dry_run:
        print("\n🔍 DRY RUN 模式 - 只解析不入库\n")
        total_parsed, total_imported = import_to_db(selected, dry_run=True)
        print(f"\n{'='*60}")
        print(f"📊 解析统计: 共解析出 {total_parsed} 道题目")
    else:
        print(f"\n🚀 开始入库...\n")
        total_parsed, total_imported = import_to_db(selected, dry_run=False)
        print(f"\n{'='*60}")
        print(f"📊 入库统计: 解析 {total_parsed} 道，成功入库 {total_imported} 道")


if __name__ == '__main__':
    main()
