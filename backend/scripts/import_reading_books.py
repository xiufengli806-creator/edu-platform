"""
导入文档到阅读书库（支持 md/txt/epub/pdf）

用法（在 backend 目录下）：
    python scripts/import_reading_books.py                      # 默认导入 ../rawdata/history
    python scripts/import_reading_books.py --dir ../rawdata/语文 --category curriculum --subject ZH
"""
import argparse
import asyncio
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select

from app.core.database import AsyncSessionLocal, engine
from app.models.base import Base
from app.models.reading import ReadingBook
from app.api.routers.reading import parse_toc, count_words, _extract_epub_title, _extract_txt_title, FILES_DIR

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SUPPORTED_EXTS = {".md", ".txt", ".epub", ".pdf"}


async def ensure_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def import_dir(dir_path: str, category: str, subject: str):
    abs_dir = os.path.abspath(dir_path)
    if not os.path.isdir(abs_dir):
        print(f"目录不存在: {abs_dir}")
        return

    files = sorted(f for f in os.listdir(abs_dir) if os.path.splitext(f)[1].lower() in SUPPORTED_EXTS)
    if not files:
        print(f"目录中没有支持的文件: {abs_dir}")
        return

    await ensure_tables()

    created = updated = 0
    async with AsyncSessionLocal() as db:
        for fname in files:
            fpath = os.path.join(abs_dir, fname)
            rel_path = os.path.relpath(fpath, REPO_ROOT)
            ext = os.path.splitext(fname)[1].lower()
            book_format = ext.lstrip(".")

            # 读取内容
            if book_format == "md":
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        content_md = f.read()
                except UnicodeDecodeError:
                    with open(fpath, "r", encoding="gbk", errors="ignore") as f:
                        content_md = f.read()
                title_match = re.search(r"^#\s+(.+?)\s*$", content_md, re.MULTILINE)
                title = title_match.group(1).strip() if title_match else os.path.splitext(fname)[0]
                content_text = content_md
                file_path = None
            elif book_format == "txt":
                try:
                    with open(fpath, "r", encoding="utf-8") as f:
                        content_md = f.read()
                except UnicodeDecodeError:
                    with open(fpath, "r", encoding="gbk", errors="ignore") as f:
                        content_md = f.read()
                title = _extract_txt_title(content_md, os.path.splitext(fname)[0])
                content_text = content_md
                file_path = None
            elif book_format == "epub":
                with open(fpath, "rb") as f:
                    raw = f.read()
                title = _extract_epub_title(raw) or os.path.splitext(fname)[0]
                content_md = None
                content_text = ""
                # 存文件到 uploads/reading/files/
                os.makedirs(FILES_DIR, exist_ok=True)
                file_path = os.path.join(FILES_DIR, fname)
                with open(file_path, "wb") as f:
                    f.write(raw)
            else:  # pdf
                with open(fpath, "rb") as f:
                    raw = f.read()
                title = os.path.splitext(fname)[0]
                content_md = None
                content_text = ""
                os.makedirs(FILES_DIR, exist_ok=True)
                file_path = os.path.join(FILES_DIR, fname)
                with open(file_path, "wb") as f:
                    f.write(raw)

            toc = parse_toc(content_md) if content_md else None
            word_count = count_words(content_text) if content_text else 0

            book = (await db.execute(
                select(ReadingBook).where(ReadingBook.source_path == rel_path)
            )).scalar_one_or_none()

            if book:
                book.title = title
                book.category = category
                book.subject = subject
                book.book_format = book_format
                book.content_md = content_md
                book.file_path = file_path
                book.toc = toc
                book.word_count = word_count
                updated += 1
                action = "更新"
            else:
                book = ReadingBook(
                    title=title,
                    category=category,
                    subject=subject,
                    book_format=book_format,
                    source_path=rel_path,
                    content_md=content_md,
                    file_path=file_path,
                    toc=toc,
                    word_count=word_count,
                )
                db.add(book)
                created += 1
                action = "新增"
            print(f"[{action}] {title} ({book_format}, {word_count}字, {len(toc or [])}个章节)")
        await db.commit()

    print(f"\n完成：新增 {created} 本，更新 {updated} 本")


def main():
    parser = argparse.ArgumentParser(description="导入文档到阅读书库（支持 md/txt/epub/pdf）")
    parser.add_argument("--dir", default=os.path.join(REPO_ROOT, "rawdata", "history"), help="文件目录")
    parser.add_argument("--category", default="extra", choices=["curriculum", "extra"], help="课内/课外")
    parser.add_argument("--subject", default="ZH", help="学科标记")
    args = parser.parse_args()
    asyncio.run(import_dir(args.dir, args.category, args.subject))


if __name__ == "__main__":
    main()
