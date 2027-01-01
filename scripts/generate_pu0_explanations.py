#!/usr/bin/env python3
"""
为 PU0 的所有知识点生成基础讲解记录
基于 content_items 数据自动生成
"""
import sqlite3
import json
import uuid
from datetime import datetime

DB_PATH = 'backend/ai_learning.db'

def gen_id():
    return str(uuid.uuid4())

def now():
    return datetime.now().strftime('%Y-%m-%d %H:%M:%S')

def build_vocabulary_explanation(name, items):
    """生成词汇讲解"""
    words_html = ''
    for item in items:
        word = item.get('word', '')
        meaning = item.get('meaning', '')
        words_html += f'<div class="word-item"><strong>{word}</strong> <span class="meaning">{meaning}</span></div>\n'
    
    content = f'''<div class="explanation">
<h3>核心词汇</h3>
<div class="word-list">
{words_html}
</div>
<h3>学习建议</h3>
<p>1. 听读跟读每个单词，注意发音</p>
<p>2. 看图说话，用单词造句</p>
<p>3. 分组记忆，找规律</p>
</div>'''
    
    summary = f'学习{len(items)}个核心词汇：' + '、'.join([item.get('word', '') for item in items[:5]])
    
    key_points = json.dumps([f'掌握{len(items)}个核心词汇的音形义', '能听懂并正确运用这些词汇'], ensure_ascii=False)
    
    return content, summary, key_points


def build_grammar_explanation(name, items):
    """生成语法讲解"""
    rules_html = ''
    for item in items:
        text = item.get('text', '')
        meaning = item.get('meaning', '')
        rules_html += f'<div class="rule-item"><code>{text}</code><p>{meaning}</p></div>\n'
    
    content = f'''<div class="explanation">
<h3>语法规则</h3>
<div class="rules">
{rules_html}
</div>
<h3>学习建议</h3>
<p>1. 理解语法规则的含义</p>
<p>2. 模仿例句，造新句子</p>
<p>3. 注意中英文语序差异</p>
</div>'''
    
    summary = name
    key_points = json.dumps([f'理解{name}的用法', '能正确运用进行造句'], ensure_ascii=False)
    
    return content, summary, key_points


def build_pattern_explanation(name, items):
    """生成句型讲解"""
    patterns_html = ''
    for item in items:
        text = item.get('text', '')
        meaning = item.get('meaning', '')
        patterns_html += f'<div class="pattern-item"><strong>{text}</strong><br/><span>{meaning}</span></div>\n'
    
    content = f'''<div class="explanation">
<h3>核心句型</h3>
<div class="patterns">
{patterns_html}
</div>
<h3>学习建议</h3>
<p>1. 大声朗读每个句型</p>
<p>2. 替换关键词，练习对话</p>
<p>3. 创设情境，实际运用</p>
</div>'''
    
    summary = f'学习{name}，掌握{len(items)}个核心句型'
    key_points = json.dumps([f'熟练掌握{len(items)}个核心句型', '能在对话中正确运用'], ensure_ascii=False)
    
    return content, summary, key_points


def build_phonics_explanation(name, items):
    """生成语音讲解"""
    phonics_html = ''
    for item in items:
        text = item.get('text', '')
        meaning = item.get('meaning', '')
        phonics_html += f'<div class="phonics-item"><strong>{text}</strong><br/><span>{meaning}</span></div>\n'
    
    content = f'''<div class="explanation">
<h3>自然拼读</h3>
<div class="phonics">
{phonics_html}
</div>
<h3>学习建议</h3>
<p>1. 注意字母的发音规则</p>
<p>2. 听音辨词，练习拼读</p>
<p>3. 找同字母开头的词，扩展词汇</p>
</div>'''
    
    summary = name
    key_points = json.dumps(['掌握字母发音规则', '能根据发音拼读单词'], ensure_ascii=False)
    
    return content, summary, key_points


def build_text_explanation(name, items, description=''):
    """生成课文讲解"""
    content = f'''<div class="explanation">
<h3>课文内容</h3>
<p>{description or name}</p>
<h3>学习建议</h3>
<p>1. 听录音跟读课文</p>
<p>2. 理解对话含义</p>
<p>3. 角色扮演练习</p>
</div>'''
    
    summary = name
    key_points = json.dumps(['理解课文内容', '能流利朗读并角色扮演'], ensure_ascii=False)
    
    return content, summary, key_points


def build_literature_explanation(name, items):
    """生成文学讲解"""
    items_html = ''
    for item in items:
        text = item.get('text', '')
        meaning = item.get('meaning', '')
        items_html += f'<div class="lit-item"><strong>{text}</strong><br/><span>{meaning}</span></div>\n'
    
    content = f'''<div class="explanation">
<h3>文学素养</h3>
<div class="literature">
{items_html}
</div>
<h3>学习建议</h3>
<p>1. 阅读相关文学作品</p>
<p>2. 理解故事内容和人物关系</p>
<p>3. 培养阅读兴趣</p>
</div>'''
    
    summary = name
    key_points = json.dumps(['理解文学作品的基本内容', '培养英语阅读兴趣'], ensure_ascii=False)
    
    return content, summary, key_points


def build_cross_curricular_explanation(name, items):
    """生成跨学科讲解"""
    items_html = ''
    for item in items:
        text = item.get('text', '')
        meaning = item.get('meaning', '')
        items_html += f'<div class="cross-item"><strong>{text}</strong><br/><span>{meaning}</span></div>\n'
    
    content = f'''<div class="explanation">
<h3>跨学科知识</h3>
<div class="cross-curricular">
{items_html}
</div>
<h3>学习建议</h3>
<p>1. 用英语学习其他学科知识</p>
<p>2. 拓展视野，建立知识联系</p>
<p>3. 尝试用英语描述发现</p>
</div>'''
    
    summary = name
    key_points = json.dumps(['了解跨学科知识内容', '能用英语表达相关概念'], ensure_ascii=False)
    
    return content, summary, key_points


def main():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # 获取所有 PU0 知识点
    cursor.execute("""
        SELECT id, name, dimension, unit, content_items, description
        FROM knowledge_points 
        WHERE subject='EN' AND level='PU0'
        ORDER BY unit, dimension, name
    """)
    
    kps = cursor.fetchall()
    print(f"共 {len(kps)} 个 PU0 知识点")
    
    # 检查已存在的讲解
    cursor.execute("""
        SELECT knowledge_point_id FROM knowledge_explanations 
        WHERE knowledge_point_id IN (SELECT id FROM knowledge_points WHERE subject='EN' AND level='PU0')
    """)
    existing = set(row[0] for row in cursor.fetchall())
    print(f"已有 {len(existing)} 条讲解记录")
    
    created = 0
    skipped = 0
    
    for kp_id, name, dimension, unit, content_items_json, description in kps:
        if kp_id in existing:
            skipped += 1
            continue
        
        # 解析 content_items
        items = []
        if content_items_json:
            try:
                items = json.loads(content_items_json)
            except json.JSONDecodeError:
                items = []
        
        # 根据维度生成讲解
        builders = {
            'vocabulary': lambda: build_vocabulary_explanation(name, items),
            'grammar': lambda: build_grammar_explanation(name, items),
            'pattern': lambda: build_pattern_explanation(name, items),
            'phonics': lambda: build_phonics_explanation(name, items),
            'text': lambda: build_text_explanation(name, items, description),
            'literature': lambda: build_literature_explanation(name, items),
            'cross_curricular': lambda: build_cross_curricular_explanation(name, items),
        }
        
        builder = builders.get(dimension)
        if not builder:
            print(f"  跳过 {name} (未知维度: {dimension})")
            skipped += 1
            continue
        
        content, summary, key_points = builder()
        
        # 估算学习时间
        est_time = max(3, min(15, len(items) * 2))
        
        exp_id = gen_id()
        ts = now()
        
        cursor.execute("""
            INSERT INTO knowledge_explanations 
            (id, knowledge_point_id, title, summary, content, key_points, 
             estimated_time, view_count, ai_generated, created_at, updated_at, difficulty_level)
            VALUES (?, ?, ?, ?, ?, ?, ?, 0, 1, ?, ?, '基础')
        """, (exp_id, kp_id, name, summary, content, key_points, est_time, ts, ts))
        
        created += 1
    
    conn.commit()
    conn.close()
    
    print(f"\n完成！新建 {created} 条讲解，跳过 {skipped} 条（已存在）")


if __name__ == '__main__':
    main()
