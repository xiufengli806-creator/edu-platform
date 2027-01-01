#!/usr/bin/env python3
"""检查词书内跨分册重复词。

validator 的词条身份键是 (chapter_code, word, type)，跨分册同词不会报 P1；
扩章时同一个词可能在两个分册各产一份。本脚本在补源阶段拦截。

用法：
  python backend/scripts/check_vocab_duplicates.py --book pet
  python backend/scripts/check_vocab_duplicates.py --book junior --allow j-core
  python backend/scripts/check_vocab_duplicates.py --book ket --allow k-media:cloud
  python backend/scripts/check_vocab_duplicates.py --book pet --allow p-shop:checkout
  python backend/scripts/check_vocab_duplicates.py --book pet --candidate /tmp/p-home.md

--allow 接受两种粒度：`<分册>` 放行该分册全部重复；`<分册>:<词>` 只放行该词在该分册
（用于「判为合法多义、两侧各取一义」的已决策条目，如 ket 的 cloud、pet 的 checkout）。

检测分两层：
  1. norm 层（小写 + 压缩空白）——同词跨章；
  2. canonical 层（再去空格与斜杠，与入库 canonical_key 同口径）——word↔phrase 撞键，
     如 `checkout` 与 `check out`。第二层是 2026-10-22 归因发现的假阴性补丁。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROW_RE = re.compile(
    r"^\|\s*\d+\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*[^|]*\|\s*AI0\d:([a-z0-9\-]+):\d{3,4}\s*\|",
    re.M,
)
JSON_RE = re.compile(r"```json\n(.*?)\n```", re.S)


def norm(word: str) -> str:
    return re.sub(r"\s+", " ", word.strip().lower())


def canon(word: str) -> str:
    """与入库 canonical_key 同口径：去空格与斜杠。"""
    return norm(word).replace(" ", "").replace("/", "")


def allowed_chapters(chapters, word: str, allows) -> set:
    """按 `<分册>` 或 `<分册>:<词>` 粒度放行。"""
    c = canon(word)
    return {ch for ch in chapters if ch in allows or f"{ch}:{c}" in allows}


def content_records(book_dir: Path):
    for path in sorted((book_dir / "03-content").glob("*.md")):
        blocks = JSON_RE.findall(path.read_text(encoding="utf-8", errors="ignore"))
        if not blocks:
            continue
        try:
            entries = json.loads(blocks[0])
        except json.JSONDecodeError:
            continue
        for entry in entries:
            if isinstance(entry, dict) and entry.get("word"):
                yield norm(entry["word"]), entry.get("chapter_code", ""), f"content:{path.name}"


def source_records(book_dir: Path):
    for path in sorted((book_dir / "01-source").glob("*.md")):
        text = path.read_text(encoding="utf-8", errors="ignore")
        for match in ROW_RE.finditer(text):
            word, kind, chapter = match.group(1), match.group(2).strip(), match.group(3)
            if kind not in ("word", "phrase"):
                continue
            yield norm(word), chapter, f"source:{path.name}"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--book", required=True, help="词书 key，如 pet / junior")
    parser.add_argument("--root", default="docs/vocab-series/02-books")
    parser.add_argument("--allow", action="append", default=[],
                        help="允许重复：`<分册>`（如 j-core）或 `<分册>:<词>`（如 ket 的 k-media:cloud）")
    parser.add_argument("--candidate", help="待补源文件，额外检查其中词条与本书存量/源表是否重复")
    args = parser.parse_args()

    book_dir = Path(args.root) / args.book
    if not book_dir.exists():
        sys.exit(f"找不到词书目录：{book_dir}")

    content = list(content_records(book_dir))
    source = list(source_records(book_dir))

    # 同章的源表与内容互为镜像，先按分册聚合成一个词集，避免误报。
    chapter_words = defaultdict(set)
    word_chapters = defaultdict(set)
    origins = defaultdict(list)
    for word, chapter, where in content + source:
        chapter_words[chapter].add(word)
        word_chapters[word].add(chapter)
        origins[(chapter, word)].append(where)

    findings = []
    for word, chapters in sorted(word_chapters.items()):
        if len(chapters - allowed_chapters(chapters, word, args.allow)) > 1:
            details = [(chapter, origins[(chapter, word)][0]) for chapter in sorted(chapters)]
            findings.append(("跨章重复", word, details))

    # canonical 层：同一 canonical_key 但写法不同（word ↔ phrase）。
    canon_words = defaultdict(set)
    canon_chapters = defaultdict(set)
    for word, chapters in word_chapters.items():
        canon_words[canon(word)].add(word)
        canon_chapters[canon(word)] |= set(chapters)
    for key, variants in sorted(canon_words.items()):
        if len(variants) < 2:
            continue
        chapters = canon_chapters[key]
        if len(chapters - allowed_chapters(chapters, key, args.allow)) > 1:
            details = [(ch, origins[(ch, v)][0]) for v in sorted(variants) for ch in sorted(word_chapters[v])]
            seen, uniq = set(), []
            for ch, where in details:
                if (ch, where) not in seen:
                    seen.add((ch, where)); uniq.append((ch, where))
            findings.append(("canonical 撞键", " / ".join(sorted(variants)), uniq))

    # 同一分册的源表内重复行（内容重复由 validator 负责）。
    source_count = defaultdict(int)
    for word, chapter, _ in source:
        source_count[(chapter, word)] += 1
    for (chapter, word), count in sorted(source_count.items()):
        if count > 1:
            findings.append(("源表内重复", word, [(chapter, f"source×{count}")]))

    if args.candidate:
        candidate = Path(args.candidate)
        text = candidate.read_text(encoding="utf-8")
        for match in ROW_RE.finditer(text):
            word, kind, chapter = norm(match.group(1)), match.group(2).strip(), match.group(3)
            if kind not in ("word", "phrase"):
                continue
            if word in chapter_words.get(chapter, set()):
                findings.append(("候选章内重复", word, [(chapter, f"candidate:{candidate.name}")]))
            others = word_chapters.get(word, set()) - {chapter}
            if others - allowed_chapters(others, word, args.allow):
                details = [(ch, origins[(ch, word)][0]) for ch in sorted(others)]
                findings.append(("候选跨章撞词", word, details))

    for kind, word, hits in findings:
        where = ", ".join(f"{chapter}@{origin}" for chapter, origin in hits)
        print(f"[{kind}] {word}: {where}")

    print(
        f"\n{args.book}: 内容 {len(content)} 条 · 源表 {len(source)} 条 · 唯一词 {len(word_chapters)} · 重复 {len(findings)} 组"
        + (f" · 允许分册 {args.allow}" if args.allow else "")
    )
    sys.exit(1 if findings else 0)


if __name__ == "__main__":
    main()
