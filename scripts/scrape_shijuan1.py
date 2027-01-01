#!/usr/bin/env python3
"""
爬取 shijuan1.com 小学英语试题
- 爬取列表页获取试卷元信息
- 访问详情页获取下载链接
- 下载 .rar 文件并解压 .doc
- 解析 .doc 文件提取试题文本
"""

import os
import re
import time
import json
import subprocess
import requests
from bs4 import BeautifulSoup

# ── 配置 ──
BASE_URL = "https://www.shijuan1.com"
GRADE = 1  # 一年级
CATEGORY = f"sjyy{GRADE}"  # 英语一年级
LIST_URL = f"{BASE_URL}/a/{CATEGORY}/"
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "output", f"grade{GRADE}_english")
RAR_DIR = os.path.join(OUTPUT_DIR, "rar")
DOC_DIR = os.path.join(OUTPUT_DIR, "doc")
TEXT_DIR = os.path.join(OUTPUT_DIR, "text")
METADATA_FILE = os.path.join(OUTPUT_DIR, "metadata.json")

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}

# ─ 工具函数 ──

def ensure_dirs():
    for d in [RAR_DIR, DOC_DIR, TEXT_DIR]:
        os.makedirs(d, exist_ok=True)


def fetch(url, retries=3):
    """带重试的 GET 请求"""
    for i in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            resp.encoding = resp.apparent_encoding  # 自动检测编码
            if resp.status_code == 200:
                return resp
            print(f"  [WARN] HTTP {resp.status_code} for {url}")
        except Exception as e:
            print(f"  [WARN] Retry {i+1}/{retries} for {url}: {e}")
            time.sleep(2)
    return None


def parse_list_page(url):
    """解析列表页，返回试卷列表 [{title, url, file_type, version, size, date}]"""
    resp = fetch(url)
    if not resp:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    papers = []

    # 查找表格行
    table = soup.find("table")
    if not table:
        print(f"  [WARN] No table found on {url}")
        return []

    rows = table.find_all("tr")
    for row in rows[1:]:  # 跳过表头
        cells = row.find_all("td")
        if len(cells) < 6:
            continue

        title_cell = cells[0]
        link = title_cell.find("a")
        if not link:
            continue

        title = link.get_text(strip=True)
        detail_url = BASE_URL + link.get("href", "")

        papers.append({
            "title": title,
            "url": detail_url,
            "file_type": cells[1].get_text(strip=True),
            "version": cells[3].get_text(strip=True),
            "size": cells[4].get_text(strip=True),
            "date": cells[5].get_text(strip=True),
        })

    return papers


def parse_detail_page(url):
    """解析详情页，获取下载链接"""
    resp = fetch(url)
    if not resp:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")

    # 查找下载链接 - 通常是 .rar 文件
    download_link = None
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.endswith(".rar") or href.endswith(".zip"):
            if href.startswith("http"):
                download_link = href
            else:
                download_link = BASE_URL + href
            break

    # 如果没找到，尝试从页面文本中提取
    if not download_link:
        text = resp.text
        match = re.search(r'(https?://[^"\s]+\.(?:rar|zip))', text)
        if match:
            download_link = match.group(1)

    return download_link


def download_file(url, save_path):
    """下载文件"""
    resp = fetch(url)
    if not resp:
        return False

    with open(save_path, "wb") as f:
        f.write(resp.content)
    return True


def extract_rar(rar_path, dest_dir):
    """解压 rar/zip 文件"""
    import subprocess

    # 优先使用 unar (macOS/Linux)
    try:
        result = subprocess.run(
            ["unar", "-f", "-o", dest_dir, rar_path],
            capture_output=True, text=True, timeout=60
        )
        if result.returncode == 0:
            return True
        print(f"  [WARN] unar failed: {result.stderr}")
    except FileNotFoundError:
        pass

    # 尝试 unrar
    try:
        result = subprocess.run(
            ["unrar", "x", "-o+", rar_path, dest_dir + "/"],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0:
            return True
        print(f"  [WARN] unrar failed: {result.stderr}")
    except FileNotFoundError:
        pass

    # 尝试 7z
    try:
        result = subprocess.run(
            ["7z", "x", rar_path, f"-o{dest_dir}", "-y"],
            capture_output=True, text=True, timeout=30
        )
        if result.returncode == 0:
            return True
        print(f"  [WARN] 7z failed: {result.stderr}")
    except FileNotFoundError:
        print("  [WARN] 没有可用的解压工具 (unar/unrar/7z)")

    return False


def parse_doc_to_text(doc_path):
    """尝试解析 .doc 文件为文本"""
    # 方法1: 用 python-docx (仅支持 .docx)
    if doc_path.endswith(".docx"):
        try:
            from docx import Document
            doc = Document(doc_path)
            return "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
        except Exception as e:
            print(f"  [WARN] python-docx failed: {e}")

    # 方法2: 用 textutil (macOS 自带)
    try:
        result = subprocess.run(
            ["textutil", "-convert", "txt", "-stdout", doc_path],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0:
            return result.stdout
    except FileNotFoundError:
        pass

    # 方法3: 用 antiword
    try:
        result = subprocess.run(
            ["antiword", doc_path],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0:
            return result.stdout
    except FileNotFoundError:
        pass

    # 方法4: 用 catdoc
    try:
        result = subprocess.run(
            ["catdoc", doc_path],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0:
            return result.stdout
    except FileNotFoundError:
        pass

    # 方法5: 尝试用 strings 提取可读文本（最后手段）
    try:
        result = subprocess.run(
            ["strings", "-e", "l", doc_path],
            capture_output=True, text=True, timeout=15
        )
        if result.returncode == 0 and len(result.stdout) > 100:
            # 过滤掉乱码
            lines = [l for l in result.stdout.split("\n") if re.search(r'[\u4e00-\u9fff]', l)]
            if lines:
                return "\n".join(lines)
    except FileNotFoundError:
        pass

    return None


def main():
    ensure_dirs()
    print(f"=== 开始爬取 shijuan1.com 小学{GRADE}年级英语试题 ===\n")

    all_papers = []

    # 1. 爬取所有列表页
    list_urls = [LIST_URL]  # 第1页
    for page in range(2, 8):  # 第2-7页
        list_urls.append(f"{BASE_URL}/a/{CATEGORY}/list_604_{page}.html")

    for i, url in enumerate(list_urls):
        print(f"[{i+1}/{len(list_urls)}] 爬取列表页: {url}")
        papers = parse_list_page(url)
        print(f"  找到 {len(papers)} 条试卷")
        all_papers.extend(papers)
        time.sleep(1)  # 礼貌性延迟

    print(f"\n共获取 {len(all_papers)} 条试卷记录\n")

    # 2. 访问详情页获取下载链接
    print("=== 获取下载链接 ===")
    for i, paper in enumerate(all_papers):
        print(f"[{i+1}/{len(all_papers)}] {paper['title']}")
        download_url = parse_detail_page(paper["url"])
        paper["download_url"] = download_url
        if download_url:
            print(f"  下载链接: {download_url}")
        else:
            print(f"  [WARN] 未找到下载链接")
        time.sleep(0.5)

    # 3. 下载 .rar 文件
    print("\n=== 下载 .rar 文件 ===")
    for i, paper in enumerate(all_papers):
        if not paper.get("download_url"):
            continue

        filename = os.path.basename(paper["download_url"])
        save_path = os.path.join(RAR_DIR, f"{paper['title']}.rar")

        print(f"[{i+1}/{len(all_papers)}] 下载: {filename}")
        if download_file(paper["download_url"], save_path):
            size = os.path.getsize(save_path)
            print(f"  下载完成: {size / 1024:.1f} KB")
            paper["local_rar"] = save_path
        else:
            print(f"  [FAIL] 下载失败")
        time.sleep(1)

    # 4. 解压 .rar 文件（每个试卷解压到独立子目录）
    print("\n=== 解压 .rar 文件 ===")
    for i, paper in enumerate(all_papers):
        rar_path = paper.get("local_rar")
        if not rar_path or not os.path.exists(rar_path):
            continue

        # 为每个试卷创建独立子目录
        paper_id = f"{i+1:03d}"
        paper_doc_dir = os.path.join(DOC_DIR, paper_id)
        os.makedirs(paper_doc_dir, exist_ok=True)

        print(f"[{i+1}/{len(all_papers)}] 解压: {paper['title']}")
        if extract_rar(rar_path, paper_doc_dir):
            print(f"  解压成功")
            paper["extracted"] = True
            paper["doc_dir"] = paper_doc_dir
        else:
            print(f"  [FAIL] 解压失败")
        time.sleep(0.3)

    # 5. 解析 .doc 文件
    print("\n=== 解析 .doc 文件 ===")
    for i, paper in enumerate(all_papers):
        if not paper.get("extracted"):
            continue

        paper_doc_dir = paper.get("doc_dir", DOC_DIR)

        # 在该试卷的子目录中查找 .doc/.docx 文件
        doc_files = []
        for root, dirs, files in os.walk(paper_doc_dir):
            for f in files:
                if f.endswith((".doc", ".docx")):
                    doc_files.append(os.path.join(root, f))

        if not doc_files:
            print(f"[{i+1}/{len(all_papers)}] {paper['title']}: 未找到 .doc 文件")
            continue

        # 取第一个 .doc 文件
        doc_path = doc_files[0]
        print(f"[{i+1}/{len(all_papers)}] 解析: {paper['title']}")
        text = parse_doc_to_text(doc_path)
        if text:
            text_path = os.path.join(TEXT_DIR, f"{paper['title']}.txt")
            with open(text_path, "w", encoding="utf-8") as f:
                f.write(text)
            print(f"  解析成功: {len(text)} 字符")
            paper["text_file"] = text_path
        else:
            print(f"  [WARN] 解析失败，无法提取文本")

    # 6. 保存元数据
    print("\n=== 保存元数据 ===")
    with open(METADATA_FILE, "w", encoding="utf-8") as f:
        json.dump(all_papers, f, ensure_ascii=False, indent=2)
    print(f"元数据已保存到: {METADATA_FILE}")

    # 7. 统计
    downloaded = sum(1 for p in all_papers if p.get("local_rar"))
    extracted = sum(1 for p in all_papers if p.get("extracted"))
    parsed = sum(1 for p in all_papers if p.get("text_file"))

    print(f"\n=== 爬取完成 ===")
    print(f"总试卷数: {len(all_papers)}")
    print(f"成功下载: {downloaded}")
    print(f"成功解压: {extracted}")
    print(f"成功解析: {parsed}")
    print(f"输出目录: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
