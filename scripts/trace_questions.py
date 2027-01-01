#!/usr/bin/env python3
"""
试题溯源查询工具

用于查询入库试题的原始来源信息，支持：
1. 根据题目ID查询原始试卷和题号
2. 根据试卷名称查询所有题目
3. 列出所有有溯源信息的题目

使用示例：
    python3 scripts/trace_questions.py --id <question_id>
    python3 scripts/trace_questions.py --paper <试卷名称关键词>
    python3 scripts/trace_questions.py --list
    python3 scripts/trace_questions.py --grade 3
"""

import sqlite3
import json
import argparse
import os
import sys

# 数据库路径
DB_PATH = os.path.join(os.path.dirname(__file__), "..", "backend", "ai_learning.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def trace_by_id(question_id: str):
    """根据题目ID查询溯源信息"""
    conn = get_connection()
    
    cur = conn.execute("""
        SELECT id, subject, grade, question_type, difficulty, content, source, created_at
        FROM questions WHERE id = ?
    """, (question_id,))
    
    row = cur.fetchone()
    conn.close()
    
    if not row:
        print(f"❌ 未找到题目: {question_id}")
        return
    
    content = json.loads(row["content"]) if isinstance(row["content"], str) else row["content"]
    source_info = content.get("source_info", {})
    
    print("=" * 60)
    print(f"📋 题目溯源信息")
    print("=" * 60)
    print(f"题目ID: {row['id']}")
    print(f"学科: {row['subject']} | 年级: {row['grade']} | 题型: {row['question_type']}")
    print(f"难度: {row['difficulty']} | 来源: {row['source']}")
    print(f"入库时间: {row['created_at']}")
    print()
    print(f"📝 题干: {content.get('text', '')[:100]}...")
    print()
    
    if source_info:
        print("📂 原始来源:")
        print(f"  试卷名称: {source_info.get('paper_name', '未知')}")
        print(f"  原题号: 第 {source_info.get('original_question_num', '?')} 题")
        print(f"  解析索引: {source_info.get('parsed_index', '?')}")
        print(f"  入库时间: {source_info.get('import_time', '未知')}")
        print()
        print(f"📁 文件路径:")
        print(f"  试卷目录: {source_info.get('paper_dir', '未知')}")
        print(f"  原始文档: {source_info.get('docx_path', '未知')}")
    else:
        print("⚠️ 该题目没有溯源信息（可能是旧数据或其他来源）")
    
    # 显示关联的知识点
    conn = get_connection()
    cur = conn.execute("""
        SELECT kp.name, kp.code, qkp.is_primary
        FROM question_knowledge_points qkp
        JOIN knowledge_points kp ON qkp.knowledge_point_id = kp.id
        WHERE qkp.question_id = ?
    """, (question_id,))
    kps = cur.fetchall()
    conn.close()
    
    if kps:
        print()
        print("🏷️ 关联知识点:")
        for kp in kps:
            primary = "（主）" if kp["is_primary"] else ""
            print(f"  - {kp['name']} [{kp['code']}] {primary}")
    
    print("=" * 60)


def trace_by_paper(keyword: str):
    """根据试卷名称关键词查询"""
    conn = get_connection()
    
    cur = conn.execute("""
        SELECT id, subject, grade, question_type, content, created_at
        FROM questions WHERE source = 'llm_import'
        ORDER BY created_at DESC
    """)
    
    results = []
    for row in cur.fetchall():
        content = json.loads(row["content"]) if isinstance(row["content"], str) else row["content"]
        source_info = content.get("source_info", {})
        paper_name = source_info.get("paper_name", "")
        
        if keyword.lower() in paper_name.lower():
            results.append({
                "id": row["id"],
                "grade": row["grade"],
                "qtype": row["question_type"],
                "paper_name": paper_name,
                "original_num": source_info.get("original_question_num", "?"),
                "stem": content.get("text", "")[:50],
            })
    
    conn.close()
    
    if not results:
        print(f"❌ 未找到包含 '{keyword}' 的试卷题目")
        return
    
    print(f"\n📚 找到 {len(results)} 道题目，来自包含 '{keyword}' 的试卷:\n")
    print(f"{'序号':<4} {'年级':<4} {'题型':<12} {'原题号':<6} {'题干':<40} {'ID'}")
    print("-" * 90)
    
    for i, r in enumerate(results, 1):
        print(f"{i:<4} {r['grade']:<4} {r['qtype']:<12} {r['original_num']:<6} {r['stem']:<40} {r['id'][:8]}...")
    
    print()


def list_all_traced():
    """列出所有有溯源信息的题目"""
    conn = get_connection()
    
    cur = conn.execute("""
        SELECT id, subject, grade, question_type, content, created_at
        FROM questions WHERE source = 'llm_import'
        ORDER BY grade, created_at
    """)
    
    results = []
    papers = {}
    
    for row in cur.fetchall():
        content = json.loads(row["content"]) if isinstance(row["content"], str) else row["content"]
        source_info = content.get("source_info", {})
        
        if source_info:
            paper_name = source_info.get("paper_name", "未知试卷")
            if paper_name not in papers:
                papers[paper_name] = []
            
            papers[paper_name].append({
                "id": row["id"],
                "grade": row["grade"],
                "qtype": row["question_type"],
                "original_num": source_info.get("original_question_num", "?"),
                "stem": content.get("text", "")[:40],
            })
    
    conn.close()
    
    if not papers:
        print("❌ 没有找到有溯源信息的题目")
        return
    
    print(f"\n📚 共有 {len(papers)} 套试卷，{sum(len(v) for v in papers.values())} 道题目:\n")
    
    for paper_name, questions in sorted(papers.items()):
        print(f"📖 {paper_name} ({len(questions)} 题)")
        for q in questions:
            print(f"   [{q['grade']}年级 {q['qtype']}] 第{q['original_num']}题: {q['stem'][:30]}...")
        print()


def list_by_grade(grade: int):
    """按年级列出题目"""
    conn = get_connection()
    
    cur = conn.execute("""
        SELECT id, subject, question_type, content
        FROM questions WHERE source = 'llm_import' AND grade = ?
        ORDER BY created_at
    """, (grade,))
    
    results = []
    for row in cur.fetchall():
        content = json.loads(row["content"]) if isinstance(row["content"], str) else row["content"]
        source_info = content.get("source_info", {})
        
        results.append({
            "id": row["id"],
            "qtype": row["question_type"],
            "paper_name": source_info.get("paper_name", "未知"),
            "original_num": source_info.get("original_question_num", "?"),
            "stem": content.get("text", "")[:40],
        })
    
    conn.close()
    
    if not results:
        print(f"❌ 没有找到 {grade} 年级的题目")
        return
    
    print(f"\n📚 {grade} 年级共 {len(results)} 道题目:\n")
    print(f"{'序号':<4} {'题型':<12} {'原题号':<6} {'试卷':<30} {'题干'}")
    print("-" * 80)
    
    for i, r in enumerate(results, 1):
        print(f"{i:<4} {r['qtype']:<12} {r['original_num']:<6} {r['paper_name'][:28]:<30} {r['stem'][:30]}")
    
    print()


def main():
    parser = argparse.ArgumentParser(description="试题溯源查询工具")
    parser.add_argument("--id", type=str, help="根据题目ID查询")
    parser.add_argument("--paper", type=str, help="根据试卷名称关键词查询")
    parser.add_argument("--grade", type=int, help="按年级列出题目")
    parser.add_argument("--list", action="store_true", help="列出所有有溯源信息的题目")
    
    args = parser.parse_args()
    
    if args.id:
        trace_by_id(args.id)
    elif args.paper:
        trace_by_paper(args.paper)
    elif args.grade:
        list_by_grade(args.grade)
    elif args.list:
        list_all_traced()
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
