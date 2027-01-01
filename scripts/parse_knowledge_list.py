#!/usr/bin/env python3
"""
解析知识清单_PU0.docx，提取结构化数据，与数据库对比，生成迁移SQL
"""
import sqlite3
import json
import re
import uuid
from docx import Document
from docx.oxml.ns import qn

DB_PATH = 'backend/ai_learning.db'
DOCX_PATH = 'rawdata/PowerUP/PU指引单/PU0指引单/知识清单_PU0.docx'

def parse_docx():
    """解析知识清单docx，提取所有单元的结构化数据"""
    doc = Document(DOCX_PATH)
    body = doc.element.body
    
    all_texts = []
    for child in body:
        tag = child.tag.split('}')[-1] if '}' in child.tag else child.tag
        if tag == 'p':
            texts = []
            for t in child.iter(qn('w:t')):
                if t.text:
                    texts.append(t.text)
            full_text = ''.join(texts).strip()
            if full_text:
                all_texts.append(full_text)
    
    # 按单元分组
    units = {}
    current_unit = None
    current_section = None
    
    for text in all_texts:
        # 检测单元标题
        m = re.match(r'Unit (\d+)-(\d+)知识清单', text)
        if m:
            unit_num = f'U{int(m.group(1)):02d}'
            section_num = m.group(2)
            current_unit = unit_num
            current_section = f'{unit_num}-{section_num}'
            if unit_num not in units:
                units[unit_num] = {}
            units[unit_num][current_section] = {'raw': text}
            continue
        
        if current_section and current_unit:
            if current_section not in units[current_unit]:
                units[current_unit][current_section] = {'raw': ''}
            units[current_unit][current_section]['raw'] += '\n' + text
    
    return units


def extract_vocabulary(raw_text):
    """从原始文本中提取词汇（英文→中文对）"""
    words = []
    # 匹配 "英文 中文" 模式，常见于词汇表
    # 模式: word1 word2 word3 ... 中文1 中文2 中文3 ...
    # 也匹配单独的词对
    
    # 先找明确的词对模式：英文单词后跟中文释义
    # 常见格式: "family 家庭" 或 "bed 床"
    
    # 方法：找连续的英文单词行和对应的中文行
    lines = raw_text.split('\n')
    
    # 找词汇区域
    vocab_patterns = [
        # 模式1: "word1 word2 word3 ... 中文1 中文2 中文3 ..." 在同一行
        # 模式2: 单独的词对
    ]
    
    return words


def extract_sentences(raw_text):
    """从原始文本中提取句子（英文+中文）"""
    sentences = []
    # 匹配 "英文句子。中文翻译。" 模式
    pattern = r'([A-Z][^.!?]*[.!?])\s*([^\n]*?)(?=\d+\.|[A-Z]|\Z)'
    return sentences


def main():
    units = parse_docx()
    
    print("=" * 60)
    print("知识清单_PU0.docx 解析结果")
    print("=" * 60)
    
    for unit_num in sorted(units.keys()):
        print(f"\n{'='*40}")
        print(f"Unit {unit_num}")
        print(f"{'='*40}")
        for section in sorted(units[unit_num].keys()):
            raw = units[unit_num][section]['raw']
            print(f"\n  [{section}] ({len(raw)} chars)")
            # 去重显示
            half = len(raw) // 2
            if half > 20 and raw[:half] == raw[half:half*2]:
                display = raw[:half]
            else:
                display = raw[:300]
            print(f"  {display[:200]}...")
    
    # 数据库现有数据
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    print(f"\n{'='*60}")
    print("数据库现有 PU0 知识点统计")
    print(f"{'='*60}")
    
    cursor.execute("""
        SELECT unit, dimension, COUNT(*) 
        FROM knowledge_points 
        WHERE subject='EN' AND level='PU0' 
        GROUP BY unit, dimension 
        ORDER BY unit, dimension
    """)
    for row in cursor.fetchall():
        print(f"  {row[0]} | {row[1]:12s} | {row[2]} 条")
    
    cursor.execute("""
        SELECT COUNT(*) FROM knowledge_points 
        WHERE subject='EN' AND level='PU0'
    """)
    total = cursor.fetchone()[0]
    print(f"\n  总计: {total} 条")
    
    # 现有单元标题
    print(f"\n{'='*60}")
    print("现有单元标题 vs 知识清单单元标题")
    print(f"{'='*60}")
    
    # 知识清单中的单元标题
    kl_titles = {
        'U01': 'Friends and family',
        'U02': 'At school', 
        'U03': 'Food shopping',
        'U04': 'At home',
        'U05': 'My body',
        'U06': 'My toys',
        'U07': 'Free Time',
        'U08': 'We are having fun',
        'U09': 'Moving to the farm',
    }
    
    cursor.execute("""
        SELECT DISTINCT unit, name FROM knowledge_points 
        WHERE subject='EN' AND level='PU0' AND dimension='text'
        ORDER BY unit
    """)
    for row in cursor.fetchall():
        unit = row[0]
        db_title = row[1]
        kl_title = kl_titles.get(unit, '?')
        match = '✅' if kl_title.lower() in db_title.lower() else '❌'
        print(f"  {match} {unit}: DB='{db_title}' vs KL='{kl_title}'")
    
    conn.close()


if __name__ == '__main__':
    main()
