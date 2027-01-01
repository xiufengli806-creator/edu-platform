#!/usr/bin/env python3
"""
试题批量爬取工具 - 支持配置驱动、防重复、断点续爬

功能：
- 从 scrape_config.json 读取爬取任务配置
- 通过 scrape_tracker.json 记录已下载项，防止重复
- 支持断点续爬（中断后重新运行即可继续）
- 支持 dry-run 预览模式
- 输出按 学科/年级 组织

用法：
  python3 scraper.py                  # 按配置执行爬取
  python3 scraper.py --dry-run        # 预览模式，不实际下载
  python3 scraper.py --status         # 查看当前进度
  python3 scraper.py --reset          # 重置追踪记录
"""

import os
import re
import sys
import json
import time
import hashlib
import subprocess
import argparse
from datetime import datetime
from pathlib import Path

import requests
from bs4 import BeautifulSoup

# ── 路径配置 ──
SCRIPT_DIR = Path(__file__).parent
CONFIG_FILE = SCRIPT_DIR / "scrape_config.json"
TRACKER_FILE = SCRIPT_DIR / "scrape_tracker.json"
BASE_OUTPUT = SCRIPT_DIR / "output" / "papers"

BASE_URL = "https://www.shijuan1.com"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
}


# ══════════════════════════════════════════
#  Tracker（防重复追踪）
# ═══════════════════════════════════════════

class Tracker:
    """基于 JSON 的下载追踪器，防止重复爬取"""

    def __init__(self, path: Path):
        self.path = path
        self.data = self._load()

    def _load(self) -> dict:
        if self.path.exists():
            with open(self.path, "r", encoding="utf-8") as f:
                return json.load(f)
        return {"items": {}, "stats": {}}

    def save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.data, f, ensure_ascii=False, indent=2)

    def is_downloaded(self, detail_url: str) -> bool:
        """通过详情页 URL 的 hash 判断是否已下载"""
        key = self._url_key(detail_url)
        return key in self.data["items"]

    def record(self, detail_url: str, info: dict):
        key = self._url_key(detail_url)
        info["tracked_at"] = datetime.now().isoformat()
        self.data["items"][key] = info
        self.save()

    def get_stats(self) -> dict:
        stats = {}
        for key, item in self.data["items"].items():
            cat = item.get("category", "unknown")
            if cat not in stats:
                stats[cat] = {"total": 0, "success": 0, "failed": 0}
            stats[cat]["total"] += 1
            if item.get("status") == "success":
                stats[cat]["success"] += 1
            elif item.get("status") == "failed":
                stats[cat]["failed"] += 1
        return stats

    def count_by_category(self, category: str, status: str = "success") -> int:
        count = 0
        for item in self.data["items"].values():
            if item.get("category") == category and item.get("status") == status:
                count += 1
        return count

    def reset(self):
        self.data = {"items": {}, "stats": {}}
        self.save()

    @staticmethod
    def _url_key(url: str) -> str:
        return hashlib.md5(url.encode()).hexdigest()[:12]


# ═══════════════════════════════════════════
#  网络请求
# ═══════════════════════════════════════════

def fetch(url: str, retries: int = 3) -> requests.Response | None:
    for i in range(retries):
        try:
            resp = requests.get(url, headers=HEADERS, timeout=15)
            resp.encoding = resp.apparent_encoding
            if resp.status_code == 200:
                return resp
        except Exception as e:
            print(f"    [重试 {i+1}/{retries}] {e}")
            time.sleep(2)
    return None


# ═══════════════════════════════════════════
#  页面解析
# ═══════════════════════════════════════════

def parse_list_page(url: str) -> list[dict]:
    """解析列表页，返回试卷元信息列表"""
    resp = fetch(url)
    if not resp:
        return []

    soup = BeautifulSoup(resp.text, "html.parser")
    papers = []
    table = soup.find("table")
    if not table:
        return []

    for row in table.find_all("tr")[1:]:
        cells = row.find_all("td")
        if len(cells) < 6:
            continue
        link = cells[0].find("a")
        if not link:
            continue
        papers.append({
            "title": link.get_text(strip=True),
            "detail_url": BASE_URL + link.get("href", ""),
            "file_type": cells[1].get_text(strip=True),
            "category": cells[2].get_text(strip=True),
            "version": cells[3].get_text(strip=True),
            "size": cells[4].get_text(strip=True),
            "date": cells[5].get_text(strip=True),
        })
    return papers


def parse_detail_page(url: str) -> str | None:
    """解析详情页，返回下载链接"""
    resp = fetch(url)
    if not resp:
        return None

    soup = BeautifulSoup(resp.text, "html.parser")
    for a in soup.find_all("a", href=True):
        href = a["href"]
        if href.endswith((".rar", ".zip")):
            return href if href.startswith("http") else BASE_URL + href

    # 备用：正则匹配
    m = re.search(r'(https?://[^"\s]+\.(?:rar|zip))', resp.text)
    return m.group(1) if m else None


# ═══════════════════════════════════════════
#  文件操作
# ═══════════════════════════════════════════

def download_file(url: str, save_path: Path) -> bool:
    resp = fetch(url)
    if not resp:
        return False
    save_path.parent.mkdir(parents=True, exist_ok=True)
    with open(save_path, "wb") as f:
        f.write(resp.content)
    return save_path.exists() and save_path.stat().st_size > 0


def extract_archive(rar_path: Path, dest_dir: Path) -> bool:
    dest_dir.mkdir(parents=True, exist_ok=True)
    for cmd in [
        ["unar", "-f", "-o", str(dest_dir), str(rar_path)],
        ["unrar", "x", "-o+", str(rar_path), str(dest_dir) + "/"],
        ["7z", "x", str(rar_path), f"-o{dest_dir}", "-y"],
    ]:
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
            if result.returncode == 0:
                return True
        except (FileNotFoundError, subprocess.TimeoutExpired):
            continue
    return False


def parse_doc_to_text(doc_path: Path) -> str | None:
    """解析 .doc/.docx 为纯文本"""
    # .docx → python-docx
    if doc_path.suffix == ".docx":
        try:
            from docx import Document
            doc = Document(str(doc_path))
            text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
            if text.strip():
                return text
        except Exception:
            pass

    # 通用：textutil (macOS) / antiword / catdoc
    for cmd in [
        ["textutil", "-convert", "txt", "-stdout", str(doc_path)],
        ["antiword", str(doc_path)],
        ["catdoc", str(doc_path)],
    ]:
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
            if result.returncode == 0 and len(result.stdout.strip()) > 50:
                return result.stdout
        except FileNotFoundError:
            continue

    return None


# ═══════════════════════════════════════════
#  核心爬取逻辑
# ═══════════════════════════════════════════

def build_list_urls(subject_code: str, grade: int, list_id: int) -> list[str]:
    """构建列表页 URL 序列"""
    urls = [f"{BASE_URL}/a/{subject_code}{grade}/"]
    page = 2
    while True:
        url = f"{BASE_URL}/a/{subject_code}{grade}/list_{list_id}_{page}.html"
        urls.append(url)
        page += 1
        if page > 200:  # 安全上限
            break
    return urls


def collect_papers(subject: str, subject_code: str, grade: int,
                   list_id: int, count: int, tracker: Tracker) -> list[dict]:
    """
    收集指定数量的试卷元信息（跳过已下载的）。
    返回: [{title, detail_url, download_url, category, ...}]
    """
    category = f"{subject}{grade}年级"
    already = tracker.count_by_category(category, "success")
    need = max(0, count - already)

    if need <= 0:
        print(f"  ✅ {category}: 已完成 {already}/{count}，跳过")
        return []

    print(f"  📋 {category}: 已有 {already}，还需 {need} 套")

    collected = []
    list_urls = build_list_urls(subject_code, grade, list_id)

    for page_idx, page_url in enumerate(list_urls):
        if len(collected) >= need:
            break

        papers = parse_list_page(page_url)
        if not papers:
            break

        for paper in papers:
            if len(collected) >= need:
                break

            # 跳过已下载
            if tracker.is_downloaded(paper["detail_url"]):
                continue

            # 获取下载链接
            dl_url = parse_detail_page(paper["detail_url"])
            if not dl_url:
                tracker.record(paper["detail_url"], {
                    "title": paper["title"],
                    "category": category,
                    "status": "failed",
                    "reason": "no_download_link",
                })
                continue

            paper["download_url"] = dl_url
            paper["category"] = category
            collected.append(paper)

            # 礼貌延迟
            time.sleep(0.3)

        # 翻页延迟
        time.sleep(0.5)

    return collected


def download_paper(paper: dict, tracker: Tracker, dry_run: bool = False) -> bool:
    """下载单个试卷：rar → 解压 → 解析文本"""
    category = paper["category"]
    title = paper["title"]
    detail_url = paper["detail_url"]

    # 输出路径: output/papers/{subject}{grade}/{title}/
    cat_dir = BASE_OUTPUT / category
    paper_dir = cat_dir / re.sub(r'[^\w\s\u4e00-\u9fff]', '_', title)

    rar_path = paper_dir / "source.rar"
    doc_dir = paper_dir / "doc"
    text_path = paper_dir / "content.txt"

    if dry_run:
        print(f"    [DRY-RUN] {title}")
        print(f"      下载: {paper['download_url']}")
        print(f"      保存: {paper_dir}")
        return True

    # 1. 下载 .rar
    if not rar_path.exists():
        if not download_file(paper["download_url"], rar_path):
            tracker.record(detail_url, {
                "title": title, "category": category,
                "status": "failed", "reason": "download_failed",
            })
            return False

    # 2. 解压
    if not doc_dir.exists() or not list(doc_dir.iterdir()):
        if not extract_archive(rar_path, doc_dir):
            tracker.record(detail_url, {
                "title": title, "category": category,
                "status": "failed", "reason": "extract_failed",
            })
            return False

    # 3. 解析文本
    if not text_path.exists():
        doc_files = []
        for root, _, files in os.walk(doc_dir):
            for f in files:
                if f.endswith((".doc", ".docx")):
                    doc_files.append(Path(root) / f)

        if doc_files:
            text = parse_doc_to_text(doc_files[0])
            if text:
                text_path.write_text(text, encoding="utf-8")
            else:
                tracker.record(detail_url, {
                    "title": title, "category": category,
                    "status": "failed", "reason": "parse_failed",
                })
                return False

    # 4. 记录成功
    tracker.record(detail_url, {
        "title": title,
        "category": category,
        "status": "success",
        "source_url": detail_url,
        "download_url": paper["download_url"],
        "local_path": str(paper_dir),
        "text_size": text_path.stat().st_size if text_path.exists() else 0,
    })
    return True


# ═══════════════════════════════════════════
#  主流程
# ═══════════════════════════════════════════

def load_config() -> dict:
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def run(dry_run: bool = False, show_status: bool = False, reset: bool = False):
    config = load_config()
    tracker = Tracker(TRACKER_FILE)

    if reset:
        tracker.reset()
        print("✅ 追踪记录已重置")
        return

    if show_status:
        stats = tracker.get_stats()
        print("=== 当前爬取进度 ===")
        for cat, s in sorted(stats.items()):
            print(f"  {cat}: 总{s['total']} / 成功{s['success']} / 失败{s['failed']}")
        total = sum(s["total"] for s in stats.values())
        success = sum(s["success"] for s in stats.values())
        print(f"\n总计: {total} 条, 成功 {success} 条")
        return

    tasks = config["tasks"]
    list_ids = config["list_ids"]

    print("=" * 60)
    print("  试题批量爬取工具")
    print(f"  模式: {'DRY-RUN 预览' if dry_run else '实际下载'}")
    print("=" * 60)

    total_collected = 0
    total_success = 0
    total_failed = 0

    for task in tasks:
        subject = task["subject"]
        subject_code = task["subject_code"]
        count = task.get("count", config.get("default_count_per_category", 10))

        print(f"\n{'─' * 50}")
        print(f"📚 {subject} (共 {len(task['grades'])} 个年级, 每年级 {count} 套)")

        for grade in task["grades"]:
            key = f"{subject_code}{grade}"
            list_id = list_ids.get(key)
            if not list_id:
                print(f"  ⚠️ {subject}{grade}年级: 未找到 list_id，跳过")
                continue

            # 收集需要下载的试卷
            papers = collect_papers(subject, subject_code, grade, list_id, count, tracker)
            total_collected += len(papers)

            if not papers:
                continue

            # 逐个下载
            for i, paper in enumerate(papers):
                print(f"  [{i+1}/{len(papers)}] {paper['title']}")
                ok = download_paper(paper, tracker, dry_run)
                if ok:
                    total_success += 1
                    print(f"    ✅ {'[预览]' if dry_run else '完成'}")
                else:
                    total_failed += 1
                    print(f"     失败")
                time.sleep(0.5)

    # 汇总
    print(f"\n{'=' * 60}")
    print(f"  爬取完成!")
    print(f"  本次处理: {total_collected} 条")
    print(f"  成功: {total_success}  失败: {total_failed}")
    if not dry_run:
        stats = tracker.get_stats()
        grand_total = sum(s["total"] for s in stats.values())
        grand_success = sum(s["success"] for s in stats.values())
        print(f"  累计追踪: {grand_total} 条, 成功 {grand_success} 条")
    print(f"  输出目录: {BASE_OUTPUT}")
    print(f"{'=' * 60}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="试题批量爬取工具")
    parser.add_argument("--dry-run", action="store_true", help="预览模式，不实际下载")
    parser.add_argument("--status", action="store_true", help="查看当前进度")
    parser.add_argument("--reset", action="store_true", help="重置追踪记录")
    args = parser.parse_args()

    run(dry_run=args.dry_run, show_status=args.status, reset=args.reset)
