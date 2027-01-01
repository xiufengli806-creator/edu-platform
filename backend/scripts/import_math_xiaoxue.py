"""
导入人教版小学数学知识点到系统
解析 rawdata/math/xiaoxue 下的 Markdown 文件，通过 API 批量导入
"""
import re
import json
import urllib.request
import urllib.parse
import os
import sys

# 配置
BASE_URL = "http://127.0.0.1:8000"
USERNAME = "admin"
PASSWORD = "admin123"
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "rawdata", "math", "xiaoxue")

# 年级映射
GRADE_MAP = {
    "一年级": 1, "二年级": 2, "三年级": 3,
    "四年级": 4, "五年级": 5, "六年级": 6
}

SEMESTER_MAP = {"上册": "上", "下册": "下"}


def login():
    """登录获取 token"""
    data = f"username={USERNAME}&password={PASSWORD}".encode()
    req = urllib.request.Request(
        f"{BASE_URL}/api/v1/auth/login",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read())
        return result["access_token"]


def parse_markdown(filepath):
    """解析 Markdown 文件，提取单元和知识点"""
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    filename = os.path.basename(filepath)
    # 提取年级和学期
    grade = None
    semester = None
    for grade_name, grade_num in GRADE_MAP.items():
        if grade_name in filename:
            grade = grade_num
            break
    for sem_name, sem_val in SEMESTER_MAP.items():
        if sem_name in filename:
            semester = sem_val
            break

    if not grade or not semester:
        print(f"  ⚠️ 无法解析年级/学期: {filename}")
        return None

    # 提取单元概览表
    units = []
    table_match = re.search(r'\| 序号 \| 单元名称 \|.*?\n\|[-| :]+\|\n((?:\|.*?\n)+)', content)
    if table_match:
        table_lines = table_match.group(1).strip().split('\n')
        for line in table_lines:
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if len(cells) >= 2 and cells[0] not in ['序号', '---']:
                unit_name = cells[1]
                if unit_name and unit_name != '-':
                    units.append({
                        "order": cells[0],
                        "name": unit_name,
                        "kp_count": cells[2] if len(cells) > 2 else "0"
                    })

    # 提取各单元详细知识点
    chapters = []
    # 按 ### 分割单元
    unit_sections = re.split(r'###\s+[一二三四五六七八九十]+[、.]', content)
    
    for i, section in enumerate(unit_sections):
        if i == 0:
            continue  # 跳过概览部分
        
        # 获取单元名称
        unit_name = ""
        if i - 1 < len(units):
            unit_name = units[i - 1]["name"]
        
        if not unit_name:
            continue

        # 提取教学目标
        teaching_goal = ""
        goal_match = re.search(r'\*\*教学目标\*\*[：:]\s*(.+?)(?:\n\n|\n####)', section, re.DOTALL)
        if goal_match:
            teaching_goal = goal_match.group(1).strip()

        # 提取主要知识点
        knowledge_points = []
        
        # 查找 "#### 主要知识点" 部分
        kp_section_match = re.search(r'#### 主要知识点\s*\n(.*?)(?=####|---|$)', section, re.DOTALL)
        if kp_section_match:
            kp_text = kp_section_match.group(1)
            
            # 按编号提取知识点
            # 匹配格式: 1. **知识点名称**：描述 或 1. **知识点名称**: 描述
            kp_items = re.findall(r'\d+\.\s*\*\*(.+?)\*\*[：:]\s*(.*?)(?=\d+\.\s*\*\*|$)', kp_text, re.DOTALL)
            
            for kp_name, kp_desc in kp_items:
                kp_name = kp_name.strip()
                kp_desc = kp_desc.strip()
                
                # 清理描述中的子项（如 2可以分成1和1）
                sub_items = re.findall(r'\s*[-•]\s*(.+)', kp_desc)
                clean_desc = re.sub(r'\s*[-•]\s*.+', '', kp_desc).strip()
                
                content_items = []
                if sub_items:
                    content_items = [{"text": item.strip()} for item in sub_items[:10]]  # 限制子项数量
                
                if kp_name:
                    knowledge_points.append({
                        "name": kp_name,
                        "description": clean_desc if clean_desc else kp_name,
                        "content_items": content_items if content_items else None,
                        "is_core": "★★★" in (units[i-1].get("name", "") if i-1 < len(units) else "")
                    })

        # 提取典型例题
        example_section = re.search(r'#### 典型例题[^\n]*\n(.*?)(?=####|---|$)', section, re.DOTALL)
        examples = []
        if example_section:
            example_text = example_section.group(1).strip()
            # 提取例题
            example_items = re.findall(r'[-•]\s*例题?[：:]\s*(.+?)(?:\n\s*[-•]|\n\n|$)', example_text, re.DOTALL)
            for ex in example_items[:5]:  # 限制例题数量
                examples.append({"question": ex.strip()})

        chapter_code = f"U{i:02d}"
        
        chapters.append({
            "chapter_code": chapter_code,
            "title": unit_name,
            "level": 1,
            "order_index": i,
            "description": teaching_goal,
            "knowledge_points": [
                {
                    "name": kp["name"],
                    "description": kp["description"],
                    "content_items": kp["content_items"],
                    "is_core": kp["is_core"],
                    "difficulty": 3,
                    "category": "数学概念"
                }
                for kp in knowledge_points
            ]
        })

    return {
        "textbook": {
            "name": f"人教版小学数学{grade}年级{semester}册",
            "publisher": "人民教育出版社",
            "subject": "MA",
            "grade": grade,
            "semester": semester
        },
        "chapters": chapters
    }


def import_to_system(token, import_data):
    """调用 API 导入数据"""
    data_json = json.dumps(import_data).encode("utf-8")
    req = urllib.request.Request(
        f"{BASE_URL}/api/v1/knowledge-import/import",
        data=data_json,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {token}"
        },
        method="POST"
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            result = json.loads(resp.read())
            return result
    except urllib.error.HTTPError as e:
        error_body = e.read().decode("utf-8")
        return {"success": False, "error": error_body}


def main():
    print("=" * 60)
    print("  人教版小学数学知识点导入工具")
    print("=" * 60)
    
    # 登录
    print("\n 正在登录...")
    try:
        token = login()
        print("  ✅ 登录成功")
    except Exception as e:
        print(f"  ❌ 登录失败: {e}")
        sys.exit(1)

    # 查找所有 Markdown 文件
    md_files = sorted([
        f for f in os.listdir(DATA_DIR)
        if f.endswith(".md") and "全年级" not in f
    ])

    print(f"\n📚 找到 {len(md_files)} 个教材文件")
    
    results = []
    for filename in md_files:
        filepath = os.path.join(DATA_DIR, filename)
        print(f"\n📖 处理: {filename}")
        
        # 解析文件
        import_data = parse_markdown(filepath)
        if not import_data:
            print("  ⚠️ 解析失败，跳过")
            continue
        
        textbook_name = import_data["textbook"]["name"]
        chapter_count = len(import_data["chapters"])
        kp_count = sum(len(ch.get("knowledge_points", [])) for ch in import_data["chapters"])
        
        print(f"  教材: {textbook_name}")
        print(f"  单元数: {chapter_count}, 知识点数: {kp_count}")
        
        # 导入
        result = import_to_system(token, import_data)
        
        if result.get("success"):
            print(f"  ✅ 导入成功")
            results.append({"file": filename, "success": True, "result": result})
        else:
            print(f"  ❌ 导入失败: {result.get('message', result.get('error', '未知错误'))}")
            results.append({"file": filename, "success": False, "error": result})

    # 汇总
    print("\n" + "=" * 60)
    print("  导入汇总")
    print("=" * 60)
    
    success_count = sum(1 for r in results if r["success"])
    fail_count = len(results) - success_count
    
    print(f"\n  成功: {success_count} 个教材")
    print(f"  失败: {fail_count} 个教材")
    
    if fail_count > 0:
        print("\n  失败详情:")
        for r in results:
            if not r["success"]:
                print(f"    - {r['file']}: {r.get('error', '未知')}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
