"""从部编版语文教材 PDF 提取识字表/写字表，导入标准字表（幂等可重复执行）

数据源：人教社统编版教材原版 PDF（教材末尾的「识字表」「写字表」）
提取依据：PDF 字符属性精确定位——
  - 大标题字号 24（识字表/写字表/词语表/常用偏旁名称表/后记）用于分区
  - 生字为黑色 CMYK(0,0,0,1) 且字号 15~21；青/蓝色字是多音字，教材注明"不计入生字总数"，自动排除
  - 单元名（字号12）、注释（字号10.5）不在生字字号区间内，自然排除

用法:
    cd backend && python scripts/import_standard_chars_from_pdf.py --extract   # 仅提取并校验字数，不写库
    cd backend && python scripts/import_standard_chars_from_pdf.py             # 提取 + 导入数据库
    PDF_DIR=/path/to/pdf python scripts/import_standard_chars_from_pdf.py      # 指定 PDF 目录

PDF 获取（若本地不存在会给出下载地址提示）:
    https://lx-public.oss-cn-beijing.aliyuncs.com/www/lewen/pdf/小学语文课本/语文{X}年级{上|下}册.pdf
"""
import argparse
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import sqlite3

try:
    import pdfplumber
except ImportError:
    print("❌ 缺少依赖 pdfplumber，请先安装: pip install pdfplumber")
    sys.exit(1)

PDF_DIR = Path(os.environ.get("PDF_DIR") or Path(__file__).resolve().parent.parent.parent / "rawdata" / "语文")
DB_PATH = os.environ.get("DB_PATH") or str(Path(__file__).resolve().parent.parent / "ai_learning.db")

BLACK = (0, 0, 0, 1)
CHAR_SIZE_MIN, CHAR_SIZE_MAX = 15, 21   # 生字正文字号区间
TITLE_SIZE_MIN = 22                      # 大标题字号
SECTION_TITLES = ("识字表", "写字表")
END_TITLES = ("词语表", "常用偏旁名称表", "常用笔画名称表", "后记")

# 册次 -> (年级, 学期上/下, 课标识字量, 课标写字量)
# 字数以教材实际为准：2024 新版一上识字量由1上300调为280（降低起步难度），
# 写字量为 102（含双横线/田字格取舍差异）；为 0 时跳过字数校验
BOOKS = {
    "语文一年级上册": (1, "上", 280, 102),
    "语文一年级下册": (1, "下", 400, 200),
    "语文二年级上册": (2, "上", 450, 250),
    "语文二年级下册": (2, "下", 450, 250),
    "语文三年级上册": (3, "上", 250, 250),
    "语文三年级下册": (3, "下", 250, 250),
}


def extract_from_pdf(path: Path) -> dict:
    """按字符属性提取识字表/写字表汉字（保序去重）"""
    result = {"识字表": [], "写字表": []}
    with pdfplumber.open(str(path)) as pdf:
        n = len(pdf.pages)
        # 1. 用大标题定位各分区边界（只扫书末 30 页）
        markers = []
        for i in range(max(n - 30, 0), n):
            rows = {}
            for c in pdf.pages[i].chars:
                if c["size"] >= TITLE_SIZE_MIN and "\u4e00" <= c["text"] <= "\u9fff":
                    rows.setdefault(round(c["top"] / 8), []).append(c)
            for cs in rows.values():
                txt = "".join(x["text"] for x in sorted(cs, key=lambda x: x["x0"])).replace(" ", "")
                for name in SECTION_TITLES + END_TITLES:
                    if name in txt:
                        markers.append((i, min(x["top"] for x in cs), name))
                        break
        markers.sort()

        # 2. 逐分区收集生字
        for mi, (pi, top, name) in enumerate(markers):
            if name not in SECTION_TITLES:
                continue
            if mi + 1 < len(markers):
                end_page, end_top = markers[mi + 1][0], markers[mi + 1][1]
            else:
                end_page, end_top = n - 1, float("inf")
            for i in range(pi, end_page + 1):
                lo = top + 5 if i == pi else -1
                hi = end_top if i == end_page else float("inf")
                for c in pdf.pages[i].chars:
                    if (
                        "\u4e00" <= c["text"] <= "\u9fff"
                        and tuple(c.get("non_stroking_color") or ()) == BLACK
                        and CHAR_SIZE_MIN <= c["size"] <= CHAR_SIZE_MAX
                        and lo < c["top"] < hi
                    ):
                        result[name].append(c["text"])

    for key in result:
        seen = set()
        dedup = []
        for ch in result[key]:
            if ch not in seen:
                seen.add(ch)
                dedup.append(ch)
        result[key] = dedup
    return result


def import_to_db(conn, book: str, grade: int, semester: str, read_chars: list, write_chars: list) -> tuple:
    """导入标准字表：整册重建（先删该教材旧数据再插入），保证与教材一致

    存识字表与写字表的**并集**：部编版从一下开始，写字表含部分低年级已认、本册要求会写的字
    （实测一下/二上/二下 分别有 96/130/143 字不在本册识字表），若只存识字表会漏字。
    """
    cur = conn.cursor()
    cur.execute(
        "SELECT id, name FROM textbooks WHERE subject='ZH' AND grade=? AND semester=?",
        (grade, semester),
    )
    row = cur.fetchone()
    if not row:
        return None, f"未找到教材（ZH 年级{grade} 学期{semester}）"
    tb_id, tb_name = row

    write_set = set(write_chars)
    # 并集且保序：识字表在前，写字表中的"旧认新写"字补在后
    all_chars = list(read_chars) + [c for c in write_chars if c not in set(read_chars)]

    cur.execute("DELETE FROM textbook_standard_characters WHERE textbook_id=?", (tb_id,))
    deleted = cur.rowcount
    now = datetime.utcnow().isoformat()
    rows = [
        (
            str(uuid.uuid4()),
            tb_id,
            ch,
            f"第{idx // 50 + 1}组",           # 无单元信息时按 50 字一组，便于管理端分页查看
            idx,
            1 if ch in write_set else 0,
            now,
        )
        for idx, ch in enumerate(all_chars)
    ]
    cur.executemany(
        """INSERT INTO textbook_standard_characters
           (id, textbook_id, character, unit, order_index, is_required_write, created_at)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        rows,
    )
    return (tb_name, deleted, len(rows), sum(r[5] for r in rows)), None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract", action="store_true", help="仅提取校验字数，不写库")
    args = parser.parse_args()

    missing = [b for b in BOOKS if not (PDF_DIR / f"{b}.pdf").exists()]
    if missing:
        print(f"⚠️ 缺少 PDF（目录 {PDF_DIR}）: {', '.join(missing)}，已跳过")

    books = {b: v for b, v in BOOKS.items() if (PDF_DIR / f"{b}.pdf").exists()}
    if not books:
        print(f"❌ {PDF_DIR} 下没有任何可用教材 PDF")
        sys.exit(1)

    extracted = {}
    all_match = True
    print(f"提取教材字表（{PDF_DIR}）")
    for book, (grade, semester, exp_read, exp_write) in books.items():
        r = extract_from_pdf(PDF_DIR / f"{book}.pdf")
        read_chars, write_chars = r["识字表"], r["写字表"]
        ok_r = exp_read == 0 or len(read_chars) == exp_read
        ok_w = exp_write == 0 or len(write_chars) == exp_write
        all_match = all_match and ok_r and ok_w
        print(
            f"   {book}: 识字 {len(read_chars)}{'✓' if ok_r else f'✗(预期{exp_read})'}"
            f" | 写字 {len(write_chars)}{'✓' if ok_w else f'✗(预期{exp_write})'}"
        )
        extracted[book] = (grade, semester, read_chars, write_chars)

    if not all_match:
        print("\n⚠️ 有册次字数与课标不符，请核对提取规则后再导入")
        if not args.extract:
            sys.exit(1)

    # 提取结果落盘，便于人工抽查
    dump = {b: {"识字表": "".join(v[2]), "写字表": "".join(v[3])} for b, v in extracted.items()}
    out_file = Path(__file__).resolve().parent / "standard_chars_extracted.json"
    out_file.write_text(json.dumps(dump, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n提取结果已保存: {out_file}（供人工抽查）")

    if args.extract:
        print("（--extract 模式，未写库）")
        return

    print(f"\n导入数据库 {DB_PATH}")
    conn = sqlite3.connect(DB_PATH)
    for book, (grade, semester, read_chars, write_chars) in extracted.items():
        info, err = import_to_db(conn, book, grade, semester, read_chars, write_chars)
        if err:
            print(f"   ⚠️ {book}: {err}")
            continue
        tb_name, deleted, inserted, write_cnt = info
        print(f"   {tb_name}: 删除旧 {deleted} 条 → 写入 {inserted} 字（其中会写字 {write_cnt}）")
    conn.commit()

    cur = conn.cursor()
    cur.execute(
        """SELECT t.name, COUNT(*), SUM(sc.is_required_write)
           FROM textbook_standard_characters sc JOIN textbooks t ON t.id=sc.textbook_id
           GROUP BY t.name ORDER BY t.name"""
    )
    print("\n导入后标准字表全景:")
    for name, total, writes in cur.fetchall():
        print(f"   {name}: {total} 字（会写 {writes}）")
    conn.close()


if __name__ == "__main__":
    main()
