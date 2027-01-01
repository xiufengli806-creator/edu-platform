#!/usr/bin/env python3
"""检查每个内容词条的 word 与其 source_ref 指向的源表词是否一致。

validate_vocab_content.py 只校验字段与结构，check_vocab_duplicates.py 只查跨章重词，
两者都不校验「这个词是否就是源表该序号的那个词」。因此整批错位（例如 069~080 整体
移位、集合不变）在现有脚本下完全静默。本脚本补这个洞。

用法：
  python backend/scripts/check_source_alignment.py --book pet
  python backend/scripts/check_source_alignment.py --book pet --scope p-media
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROW_RE = re.compile(
    r"^\|\s*\d+\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*[^|]*\|\s*(AI0\d:[a-z0-9\-]+:\d{3,4})\s*\|",
    re.M,
)
JSON_RE = re.compile(r"```json\n(.*?)\n```", re.S)


def keys(word: str) -> set[str]:
    """变体感知比对键：拆 / 变体、去 (doing) 类括注，忽略大小写与空格。

    源表常用 “bicycle/bike”“favourite/favorite”“be used to (doing)” 这类写法，
    内容只取主体属正常；只要两侧变体集有交集即视为对齐。
    """
    out: set[str] = set()
    for part in word.split("/"):
        part = re.sub(r"\([^)]*\)", "", part).strip().lower().replace(" ", "")
        if part:
            out.add(part)
    return out


def source_index(book_dir: Path) -> dict[str, str]:
    index: dict[str, str] = {}
    for path in sorted((book_dir / "01-source").glob("*.md")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for match in ROW_RE.finditer(text):
            word, kind, ref = match.group(1), match.group(2).strip(), match.group(3)
            if kind not in ("word", "phrase"):
                continue
            index[ref] = word
    return index


def content_records(book_dir: Path):
    for path in sorted((book_dir / "03-content").glob("*.md")):
        blocks = JSON_RE.findall(path.read_text(encoding="utf-8", errors="ignore"))
        if not blocks:
            continue
        try:
            entries = json.loads(blocks[0])
        except json.JSONDecodeError:
            print(f"[跳过] {path.name}: JSON 解析失败，先用 validate_vocab_content.py 修")
            continue
        for entry in entries:
            if isinstance(entry, dict) and entry.get("word") and entry.get("source_ref"):
                yield path.name, entry["source_ref"], entry["word"]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--book", required=True, help="词书 key，如 pet / junior")
    parser.add_argument("--root", default="docs/vocab-series/02-books")
    parser.add_argument("--scope", help="只看某个分册（如 p-media）")
    args = parser.parse_args()

    book_dir = Path(args.root) / args.book
    if not book_dir.exists():
        sys.exit(f"找不到词书目录：{book_dir}")

    index = source_index(book_dir)
    if not index:
        sys.exit(f"{args.book} 源表未解析到任何行，检查 01-source 下的表格格式")

    mismatched, orphan = [], []
    produced: set[str] = set()
    for filename, ref, word in content_records(book_dir):
        if args.scope and f"-{args.scope}-" not in filename:
            continue
        produced.add(ref)
        expected = index.get(ref)
        if expected is None:
            orphan.append((filename, ref, word))
        elif not (keys(expected) & keys(word)):
            mismatched.append((filename, ref, word, expected))

    for filename, ref, word, expected in mismatched:
        print(f"[错位] {filename} {ref}: 内容 {word!r} ≠ 源表 {expected!r}")
    for filename, ref, word in orphan:
        print(f"[无主] {filename} {ref}: 源表无此 source_ref，内容词 {word!r}")

    missing = sorted(set(index) - produced)
    print(
        f"\n{args.book}: 内容 {len(produced)} 条 · 源表 {len(index)} 条"
        f" · 错位 {len(mismatched)} 条 · 无主 {len(orphan)} 条 · 未产 {len(missing)} 条"
    )
    if missing:
        by_chapter: dict[str, list[str]] = {}
        for ref in missing:
            by_chapter.setdefault(ref.split(":")[1], []).append(ref.split(":")[2])
        detail = " · ".join(
            f"{ch} {len(segs)} 条 {min(int(s) for s in segs)}~{max(int(s) for s in segs)}"
            for ch, segs in sorted(by_chapter.items())
        )
        print(f"未产明细：{detail}")

    sys.exit(1 if mismatched or orphan else 0)


if __name__ == "__main__":
    main()
