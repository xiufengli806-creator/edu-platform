"""
导入 Power Up 英语知识点到系统
解析 rawdata/PowerUP 下的 PU0-PU4 综合知识汇总 Markdown，通过 API 批量导入

用法:
  python scripts/import_powerup_english.py            # 直接导入
  python scripts/import_powerup_english.py --dry-run  # 只解析统计，不导入
"""
import re
import json
import urllib.request
import os
import sys

BASE_URL = "http://127.0.0.1:8000"
USERNAME = "admin"
PASSWORD = "admin123"
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "rawdata", "PowerUP")


def login():
    data = f"username={USERNAME}&password={PASSWORD}".encode()
    req = urllib.request.Request(
        f"{BASE_URL}/api/v1/auth/login",
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())["access_token"]


def parse_table_rows(text: str):
    """解析 markdown 表格数据行，返回 cell 列表的列表"""
    rows = []
    for line in text.split("\n"):
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        # 跳过表头与分隔行
        if not cells or set(cells[0]) <= set("-: ") or cells[0] in ("单词", "短语", "句型"):
            continue
        rows.append(cells)
    return rows


def parse_unit(unit_num: int, unit_title: str, section: str):
    """解析一个 Unit，返回知识点列表"""
    kps = []
    prefix = f"U{unit_num}"

    # 按 ### 切大节
    big_parts = re.split(r'\n###\s+', section)
    for part in big_parts[1:]:
        header_line = part.split("\n", 1)[0].strip()
        body = part.split("\n", 1)[1] if "\n" in part else ""

        if "核心词汇" in header_line:
            # 按 #### 切词汇小节
            sub_parts = re.split(r'\n####\s+', body)
            for sp in sub_parts[1:]:
                sub_header = sp.split("\n", 1)[0].strip()
                sub_body = sp.split("\n", 1)[1] if "\n" in sp else ""
                # 去掉编号前缀 "1.1 家庭成员词汇" -> "家庭成员词汇"
                sub_name = re.sub(r'^[\d.]+\s*', '', sub_header)
                rows = parse_table_rows(sub_body)
                items = []
                for cells in rows:
                    item = {"text": cells[0]}
                    if len(cells) > 1:
                        item["phonetic"] = cells[1]
                    if len(cells) > 2:
                        item["meaning"] = cells[2]
                    if len(cells) > 3:
                        item["example"] = cells[3]
                    items.append(item)
                if not sub_name:
                    continue
                kps.append({
                    "name": f"{prefix}·{sub_name}",
                    "category": "vocabulary",
                    "description": f"{unit_title} 单元词汇：{sub_name}，共{len(items)}个单词",
                    "content_items": items or None,
                })

        elif "核心短语" in header_line:
            rows = parse_table_rows(body)
            items = []
            for cells in rows:
                item = {"text": cells[0]}
                if len(cells) > 1:
                    item["meaning"] = cells[1]
                if len(cells) > 2:
                    item["example"] = cells[2]
                items.append(item)
            if items:
                kps.append({
                    "name": f"{prefix}·核心短语",
                    "category": "vocabulary",
                    "description": f"{unit_title} 单元核心短语，共{len(items)}个",
                    "content_items": items,
                })

        elif "语法重点" in header_line:
            sub_parts = re.split(r'\n####\s+', body)
            for sp in sub_parts[1:]:
                sub_header = sp.split("\n", 1)[0].strip()
                sub_body = sp.split("\n", 1)[1] if "\n" in sp else ""
                gname = re.sub(r'^[\d.]+\s*', '', sub_header)
                if not gname:
                    continue
                # 用法说明作为描述
                desc = ""
                um = re.search(r'\*\*用法说明[：:]\*\*\s*(.+)', sub_body)
                if um:
                    desc = um.group(1).strip()
                # 例句 bullets
                bullets = [re.sub(r'^\s*[-•]\s*', '', x).strip()
                           for x in sub_body.split("\n") if re.match(r'^\s*[-•]\s+', x)]
                kps.append({
                    "name": f"{prefix}·{gname}",
                    "category": "grammar",
                    "description": desc or f"{unit_title} 语法点：{gname}",
                    "content_items": [{"text": b} for b in bullets[:12]] or None,
                })

        elif "核心句型" in header_line:
            bullets = [re.sub(r'^\s*[-•]\s*', '', x).strip()
                       for x in body.split("\n") if re.match(r'^\s*[-•]\s+', x)]
            if bullets:
                kps.append({
                    "name": f"{prefix}·核心句型",
                    "category": "pattern",
                    "description": f"{unit_title} 单元核心句型，共{len(bullets)}句",
                    "content_items": [{"text": b} for b in bullets[:20]],
                })
        # KET考试对接等其他节跳过

    return kps


def parse_markdown(filepath):
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    filename = os.path.basename(filepath)
    m = re.search(r'PU(\d)', filename)
    if not m:
        print(f"  无法识别级别: {filename}")
        return None
    pu_level = int(m.group(1))

    # 按 "## Unit N:" 切分
    unit_headers = re.findall(r'\n##\s+Unit\s+(\d+)[:：]\s*(.+)', content)
    unit_parts = re.split(r'\n##\s+Unit\s+\d+[:：][^\n]*', content)

    chapters = []
    for i, section in enumerate(unit_parts[1:]):
        if i >= len(unit_headers):
            break
        unit_num = int(unit_headers[i][0])
        unit_title = unit_headers[i][1].strip()

        kps = parse_unit(unit_num, unit_title, section)
        if not kps:
            continue
        chapters.append({
            "chapter_code": f"U{unit_num:02d}",
            "title": f"Unit {unit_num}: {unit_title}",
            "level": 1,
            "order_index": unit_num,
            "knowledge_points": [
                {
                    "name": kp["name"],
                    "description": (kp["description"] or kp["name"])[:500],
                    "content_items": kp["content_items"],
                    "category": kp["category"],
                    "difficulty": 3,
                }
                for kp in kps
            ]
        })

    return {
        "textbook": {
            "name": f"Power Up {pu_level} 英语综合",
            "publisher": "Cambridge",
            "subject": "EN",
            "grade": None,
            "semester": None,
            "level": f"PU{pu_level}"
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
    print("  Power Up 英语知识点导入工具" + ("（DRY RUN）" if dry_run else ""))
    print("=" * 60)

    token = None
    if not dry_run:
        try:
            token = login()
            print("登录成功")
        except Exception as e:
            print(f"登录失败: {e}")
            sys.exit(1)

    md_files = sorted([f for f in os.listdir(DATA_DIR) if f.endswith(".md")])
    print(f"\n找到 {len(md_files)} 个文件")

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
        print(f"  级别: {data['textbook']['level']}, 单元数: {ch_count}, 知识点数: {kp_count}")
        if dry_run:
            for ch in data["chapters"][:3]:
                names = [kp["name"] for kp in ch["knowledge_points"]]
                print(f"    [{ch['chapter_code']}] {ch['title']}: {names}")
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
        print(f"  成功: {success_count}, 失败: {len(fail_list)}")
        for f in fail_list:
            print(f"    - {f}")
    print("=" * 60)


if __name__ == "__main__":
    main()
