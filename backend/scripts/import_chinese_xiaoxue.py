"""
导入人教版小学语文知识点到系统
解析 rawdata/语文 下的 Markdown 文件，通过 API 批量导入

用法:
  python scripts/import_chinese_xiaoxue.py            # 直接导入
  python scripts/import_chinese_xiaoxue.py --dry-run  # 只解析统计，不导入
"""
import re
import json
import urllib.request
import os
import sys

# 配置
BASE_URL = "http://127.0.0.1:8000"
USERNAME = "admin"
PASSWORD = "admin123"
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "rawdata", "语文")

GRADE_MAP = {
    "一年级": 1, "二年级": 2, "三年级": 3,
    "四年级": 4, "五年级": 5, "六年级": 6
}
SEMESTER_MAP = {"上册": "上", "下册": "下"}

# 知识点分类（-> dimension）
def classify_kp(name: str) -> str:
    if "识字" in name or "写字" in name or "拼音" in name:
        return "识字写字"
    if "阅读" in name:
        return "阅读"
    if "习作" in name or "写话" in name or "写作" in name:
        return "习作"
    if "口语" in name or "交际" in name:
        return "口语交际"
    if "课文" in name or "《" in name or "古诗" in name or "园地" in name:
        return "课文"
    return "综合"


def login():
    data = f"username={USERNAME}&password={PASSWORD}".encode()
    req = urllib.request.Request(
        f"{BASE_URL}/api/v1/auth/login",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    with urllib.request.urlopen(req) as resp:
        result = json.loads(resp.read())
        return result["access_token"]


def parse_kp_blocks(kp_text: str, unit_name: str):
    """解析知识点区文本，返回知识点列表"""
    lines = kp_text.split("\n")

    # 找出所有块标记行: 
    #   A. **1. 识字写字**
    #   B. 1. **我是中国人**
    #   C. **典型课文**： / **语文园地一**：
    block_marks = []  # (line_idx, kp_name)
    for i, line in enumerate(lines):
        s = line.strip()
        m = re.match(r'^\*\*(\d+)[.、]\s*(.+?)\*\*\s*[：:]?\s*$', s)
        if m:
            block_marks.append((i, m.group(2).strip()))
            continue
        m = re.match(r'^(\d+)\.\s*\*\*(.+?)\*\*\s*[：:]?\s*$', s)
        if m:
            block_marks.append((i, m.group(2).strip()))
            continue
        m = re.match(r'^\*\*(典型课文|语文园地[^*]*|快乐读书吧[^*]*)\*\*\s*[：:]?\s*$', s)
        if m:
            block_marks.append((i, m.group(1).strip()))

    kps = []
    for bi, (start, name) in enumerate(block_marks):
        end = block_marks[bi + 1][0] if bi + 1 < len(block_marks) else len(lines)
        body_lines = lines[start + 1:end]
        body = "\n".join(body_lines)

        # "课文内容" 块：拆出每篇课文作为独立知识点
        lesson_marks = []
        for j, bl in enumerate(body_lines):
            bs = bl.strip()
            m = re.match(r'^\*\*(第?\d*课?\s*《.+?》.*?)\*\*\s*[：:]?\s*$', bs)
            if m:
                lesson_marks.append((j, m.group(1).strip()))
        if lesson_marks and ("课文" in name or len(lesson_marks) >= 2):
            for li, (ls, lname) in enumerate(lesson_marks):
                le = lesson_marks[li + 1][0] if li + 1 < len(lesson_marks) else len(body_lines)
                bullets = [re.sub(r'^\s*[-•]\s*', '', x).strip()
                           for x in body_lines[ls + 1:le] if re.match(r'^\s*[-•]\s+', x)]
                # 课文名作为知识点名（去掉"第N课"前缀保留书名号内容也可，这里保留全名）
                kps.append({
                    "name": f"课文{lname}" if not lname.startswith("课文") else lname,
                    "description": bullets[0] if bullets else lname,
                    "content_items": [{"text": b} for b in bullets[:12]] or None,
                    "category": "课文",
                })
            continue

        bullets = [re.sub(r'^\s*[-•]\s*', '', x).strip()
                   for x in body_lines if re.match(r'^\s*[-•]\s+', x)]
        kp_name = f"{unit_name}·{name}"
        kps.append({
            "name": kp_name,
            "description": "；".join(bullets[:3]) if bullets else name,
            "content_items": [{"text": b} for b in bullets[:12]] or None,
            "category": classify_kp(name),
        })
    return kps


def parse_markdown(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    filename = os.path.basename(filepath)
    grade = None
    semester = None
    for gname, gnum in GRADE_MAP.items():
        if gname in filename:
            grade = gnum
            break
    for sname, sval in SEMESTER_MAP.items():
        if sname in filename:
            semester = sval
            break
    if not grade or not semester:
        print(f"  无法解析年级/学期: {filename}")
        return None

    # 按 "### 一、" 切分单元
    parts = re.split(r'\n###\s+[一二三四五六七八九十]+、', content)
    header_titles = re.findall(r'\n###\s+[一二三四五六七八九十]+、\s*(.+)', content)

    chapters = []
    for i, section in enumerate(parts[1:]):
        title_raw = header_titles[i].strip() if i < len(header_titles) else f"单元{i+1}"
        # "第一单元：学校生活" -> 单元名取冒号后；无冒号取全部
        if "：" in title_raw:
            unit_name = title_raw.split("：", 1)[1].strip()
        elif ":" in title_raw:
            unit_name = title_raw.split(":", 1)[1].strip()
        else:
            unit_name = title_raw

        # 教学目标
        goal = ""
        gm = re.search(r'\*\*教学目标\*\*[：:]\s*(.+)', section)
        if gm:
            goal = gm.group(1).strip()

        # 知识点区：从 主要知识点/主要内容 到 学习建议/单元结束
        kp_zone = section
        zm = re.search(r'\*\*(主要知识点|主要内容)\*\*[：:]?\s*\n([\s\S]*)', section)
        if zm:
            kp_zone = zm.group(2)
        # 截断学习建议
        kp_zone = re.split(r'\*\*学习建议\*\*', kp_zone)[0]

        kps = parse_kp_blocks(kp_zone, unit_name)
        if not kps:
            continue

        chapters.append({
            "chapter_code": f"U{i+1:02d}",
            "title": unit_name,
            "level": 1,
            "order_index": i + 1,
            "knowledge_points": [
                {
                    "name": kp["name"],
                    "description": kp["description"][:500] if kp["description"] else kp["name"],
                    "content_items": kp["content_items"],
                    "category": kp["category"],
                    "difficulty": 3,
                }
                for kp in kps
            ]
        })

    return {
        "textbook": {
            "name": f"人教版小学语文{grade}年级{semester}册",
            "publisher": "人民教育出版社",
            "subject": "ZH",
            "grade": grade,
            "semester": semester
        },
        "chapters": chapters
    }


def import_to_system(token, import_data):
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
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        return {"success": False, "error": e.read().decode("utf-8")}


def main():
    dry_run = "--dry-run" in sys.argv
    print("=" * 60)
    print("  人教版小学语文知识点导入工具" + ("（DRY RUN）" if dry_run else ""))
    print("=" * 60)

    token = None
    if not dry_run:
        try:
            token = login()
            print("登录成功")
        except Exception as e:
            print(f"登录失败: {e}")
            sys.exit(1)

    md_files = sorted([
        f for f in os.listdir(DATA_DIR)
        if f.endswith(".md") and "全年级" not in f and "大全" not in f
    ])
    print(f"\n找到 {len(md_files)} 个教材文件")

    total_kp = 0
    success_count = 0
    fail_list = []
    for filename in md_files:
        filepath = os.path.join(DATA_DIR, filename)
        print(f"\n处理: {filename}")
        data = parse_markdown(filepath)
        if not data:
            fail_list.append(filename)
            continue
        ch_count = len(data["chapters"])
        kp_count = sum(len(c["knowledge_points"]) for c in data["chapters"])
        total_kp += kp_count
        print(f"  单元数: {ch_count}, 知识点数: {kp_count}")
        if dry_run:
            for ch in data["chapters"]:
                names = [kp["name"] for kp in ch["knowledge_points"]]
                print(f"    [{ch['chapter_code']}] {ch['title']}: {names[:4]}{'...' if len(names) > 4 else ''}")
            continue
        result = import_to_system(token, data)
        if result.get("success"):
            print(f"  导入成功: KP {result.get('knowledge_point_count')}")
            success_count += 1
        else:
            print(f"  导入失败: {result.get('message', result.get('error', '未知'))[:300]}")
            fail_list.append(filename)

    print("\n" + "=" * 60)
    print(f"  合计知识点: {total_kp}")
    if not dry_run:
        print(f"  成功教材: {success_count}, 失败: {len(fail_list)}")
        for f in fail_list:
            print(f"    - {f}")
    print("=" * 60)


if __name__ == "__main__":
    main()
