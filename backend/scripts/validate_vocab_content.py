#!/usr/bin/env python3
"""
词书内容校验器（Gate 1~3 的自动项）

用法：
  # 校验一份或多份评审稿
  backend/.venv/bin/python backend/scripts/validate_vocab_content.py \
      docs/vocab-series/02-books/primary/03-content/primary-g1a-b01.md

  # 校验整本书的全部批次（含跨批次查重/排序检查；传目录时只认 03-content/*.md 与 04-import/*.json）
  ... validate_vocab_content.py docs/vocab-series/02-books/primary/03-content/

  # 校验待入库工件
  ... validate_vocab_content.py docs/vocab-series/02-books/primary/04-import/primary-g1a-b01.json

  同时传评审稿和它的抽取工件（如整本目录）时，同批次工件只按评审稿计一次，
  避免同一批词条被算两遍并报出重复的假问题。

  # 同时把报告写到 05-qa/
  ... validate_vocab_content.py <path> --report

退出码：0 = P0/P1 均为 0；1 = 存在阻断问题；2 = 用法/读取错误。
只做文件校验，绝不连接数据库。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vocab_series_common import (  # noqa: E402
    Findings,
    book_key_from_path,
    cross_file_findings,
    find_manifest,
    load_json_entries,
    manifest_batch,
    manifest_chapter,
    parse_review_doc,
    validate_entry,
)


def artifact_meta(js: Path) -> dict:
    """读 04-import 工件根节点的管理字段

    抽取器把 series_key/chapter_code/batch_id/content_version/content_hash 写在根上，
    entries 里只有 chapter_code 和 source_ref；按单条词条查管理字段会误报“缺字段”。
    """
    try:
        payload = json.loads(js.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return payload if isinstance(payload, dict) else {}


def collect_inputs(paths: list[str]) -> tuple[list[Path], list[Path]]:
    """目录只扫工作区：03-content/*.md 是评审稿、04-import/*.json 是待入库工件

    README、01-source 词表清单、05-qa 报告都不是机读稿件，整目录扫进来会报一堆
    “未找到 json 围栏”的假 P0，还会把刚写出的报告再读一遍。显式指定的单文件不受此限。
    """
    md_files: list[Path] = []
    json_files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            found = [
                f for f in sorted(p.rglob("*"))
                if f.is_file() and (
                    (f.suffix == ".md" and "03-content" in f.parts)
                    or (f.suffix == ".json" and "04-import" in f.parts)
                )
            ]
            if not found:
                print(f"[用法错误] 目录下没找到评审稿或待入库工件：{raw}", file=sys.stderr)
                print("  评审稿需位于 <book>/03-content/，待入库工件需位于 <book>/04-import/", file=sys.stderr)
                sys.exit(2)
            md_files.extend(f for f in found if f.suffix == ".md")
            json_files.extend(f for f in found if f.suffix == ".json")
        elif p.suffix == ".md":
            md_files.append(p)
        elif p.suffix == ".json":
            json_files.append(p)
        else:
            print(f"[用法错误] 不支持的输入：{raw}", file=sys.stderr)
            sys.exit(2)
    return md_files, json_files


def check_against_manifest(doc, manifest, findings: Findings) -> None:
    """Gate 1 对齐：词条数、source_ref 区间、顺序与 manifest 一致"""
    if manifest is None:
        findings.add("P3", f"{doc.path.name}：未找到 02-plan/series-manifest.json，跳过 manifest 对齐校验")
        return
    if doc.series_key and doc.series_key != manifest.get("series_key"):
        findings.add("P0", f"{doc.path.name}：文件头词书 {doc.series_key} 与 manifest {manifest.get('series_key')} 不一致")
    if doc.series_key and book_key_from_path(doc.path) and doc.series_key != book_key_from_path(doc.path):
        findings.add("P0", f"{doc.path.name}：文件头词书与所在目录 02-books/<book> 不一致")

    ch = manifest_chapter(manifest, doc.chapter_code)
    if ch is None:
        findings.add("P0", f"{doc.path.name}：分册 {doc.chapter_code!r} 不在 manifest 中")
        return
    batch = manifest_batch(manifest, doc.chapter_code, doc.batch_id)
    if batch is None:
        findings.add("P1", f"{doc.path.name}：批次 {doc.batch_id!r} 不在 manifest 的该分册批次列表中")
        return
    if batch.get("word_count") is not None and batch["word_count"] != len(doc.entries):
        findings.add("P0", f"{doc.path.name}：词条数 {len(doc.entries)} 与 manifest 声明 {batch['word_count']} 不一致")
    rng = batch.get("source_ref_range")
    if isinstance(rng, list) and len(rng) == 2:
        bounds = _parse_range(rng[0], rng[1])
        refs = [e.get("source_ref") for e in doc.entries if isinstance(e, dict)]
        bad = [r for r in refs if not _ref_in(r, bounds)]
        if bad:
            findings.add("P0", f"{doc.path.name}：source_ref 超出批次范围 {rng[0]}~{rng[1]}：{bad}")
    if ch.get("word_count") is not None and isinstance(batch.get("word_count"), int):
        total = sum(b.get("word_count") or 0 for b in ch.get("batches", []))
        if total > ch["word_count"]:
            findings.add("P1", f"分册 {ch['code']}：各批次词量合计 {total} 超过分册声明 {ch['word_count']}")


def _parse_range(lo: str, hi: str):
    """把 'AI01:g1a:001' / 'AI01:g1a:016' 解成 (前缀, 起, 止)"""
    def split(ref: str):
        head, _, num = ref.rpartition(":")
        return head, int(num) if num.isdigit() else -1
    head_a, n_a = split(lo)
    head_b, n_b = split(hi)
    return (head_a, n_a, n_b) if head_a == head_b else (None, 0, 0)


def _ref_in(ref, bounds) -> bool:
    if not isinstance(ref, str) or ":" not in ref:
        return False
    head, _, num = ref.rpartition(":")
    if not num.isdigit():
        return False
    prefix, lo, hi = bounds
    if prefix is None:
        return False
    return head == prefix and lo <= int(num) <= hi


def render_report(findings: Findings, docs, out_path: Path) -> None:
    lines = [
        f"# 自动校验报告 · {out_path.stem}",
        "",
        f"- 校验时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"- 文件：{', '.join(d.path.name for d in docs)}",
        f"- 词条总数：{sum(len(d.entries) for d in docs)}",
        f"- 结果：P0={len(findings.p0)} P1={len(findings.p1)} P2={len(findings.p2)} P3={len(findings.p3)}",
        f"- 结论：{'❌ 未通过（存在 P0/P1，不得进入确认与抽取环节）' if findings.blocking else '✅ 自动项通过（仍需人工复审）'}",
        "",
    ]
    for level, title in (("p0", "P0 事实/结构错误（禁止入库）"), ("p1", "P1 必须修正"), ("p2", "P2 原则上入库前关闭"), ("p3", "P3 可记入下一版本")):
        items = getattr(findings, level)
        lines.append(f"## {title}（{len(items)}）")
        lines.extend([f"- {m}" for m in items] or ["- 无"])
        lines.append("")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")


def _book_dir_of(path: Path):
    """从内容/工件路径定位 02-books/<book>/ 目录"""
    parts = list(path.parts)
    for i, p in enumerate(parts):
        if p in ("03-content", "04-import", "05-qa") and i > 0:
            return Path(*parts[:i])
    return None


def _merge(dst: Findings, src: Findings, prefix: str) -> None:
    """给单文件结论打上文件名后归并

    validate_entry 的文案只写“第 N 条 xxx”，不带文件名；整本书一起校时
    控制台和 QA 报告都对不上是谁的问题。
    """
    for level in ("p0", "p1", "p2", "p3"):
        for msg in getattr(src, level):
            dst.add(level.upper(), f"{prefix}{msg}")


def write_reports(findings: Findings, docs, quiet: bool = False) -> List[Path]:
    """按（词书、批次）分组写报告：整棵树跑一次不会只留下第一本书的报告

    报告里只放属于本批次文件的结论（另附不带任何文件名的跨文件结论），
    避免一本的词书把另一本的 P0 抄进自己的 QA 报告。
    """
    groups: Dict[Tuple[Path, str], list] = {}
    for d in docs:
        book_dir = _book_dir_of(d.path)
        if book_dir is None:
            continue
        batch_id = getattr(d, "batch_id", "") or d.path.stem
        groups.setdefault((book_dir, batch_id), []).append(d)
    if not groups:
        print("[warn] 未能定位词书目录（需处于 02-books/<book>/03-content|04-import 下），跳过报告写入")
        return []

    all_names = {d.path.name for d in docs}
    written: List[Path] = []
    for (book_dir, batch_id), group in groups.items():
        names = {d.path.name for d in group}
        own = Findings()
        for level in ("p0", "p1", "p2", "p3"):
            for msg in getattr(findings, level):
                if any(n in msg for n in names) or not any(n in msg for n in all_names):
                    own.add(level.upper(), msg)
        out = book_dir / "05-qa" / f"{batch_id}-validate.md"
        render_report(own, group, out)
        written.append(out)
        if not quiet:
            print(f"报告已写入 {out}")
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="词书内容校验器（只读，不落库）")
    parser.add_argument("paths", nargs="+", help="评审稿 .md / 目录 / 待入库 .json")
    parser.add_argument("--report", action="store_true", help="把报告写入同书 05-qa/<batch-id>-validate.md")
    parser.add_argument("--quiet", action="store_true", help="只输出结论行")
    args = parser.parse_args()

    md_files, json_files = collect_inputs(args.paths)
    findings = Findings()
    docs = []

    for md in md_files:
        doc, structural = parse_review_doc(md)
        if structural:
            for msg in structural:
                findings.add("P0", f"{md.name}：{msg}")
            continue
        if doc is None:
            continue
        docs.append(doc)
        own = Findings()
        for idx, entry in enumerate(doc.entries):
            validate_entry(entry, idx, doc, own)
        _merge(findings, own, f"{md.name}：")
        check_against_manifest(doc, find_manifest(md), findings)
        if doc.status not in ("draft", "review_pending", "approved"):
            findings.add("P1", f"{md.name}：文件头状态 {doc.status!r} 不是 draft/review_pending/approved")
        if doc.status == "approved":
            if not doc.approved_at:
                findings.add("P1", f"{md.name}：状态为 approved 但缺确认时间")

    # 04-import 的 json 是 03-content 评审稿抽出来的镜像，两个目录一起传时
    # 同一批内容会被算两遍，跨文件检查还会报出“词条身份重复/sort_order 重复”的假 P1。
    md_ids = {(d.series_key, d.chapter_code, d.batch_id) for d in docs}
    mirrored = 0

    for js in json_files:
        entries, errs = load_json_entries(js)
        for msg in errs:
            findings.add("P0", f"{js.name}：{msg}")
        if entries is None:
            continue

        head = artifact_meta(js)
        series_key = head.get("series_key") or (
            js.parts[js.parts.index("02-books") + 1] if "02-books" in js.parts else "")
        chapter_code = head.get("chapter_code") or (entries[0].get("chapter_code") if entries else "") or ""
        batch_id = head.get("batch_id") or js.stem
        if (series_key, chapter_code, batch_id) in md_ids:
            mirrored += 1
            continue

        class _JsonDoc:
            pass

        d = _JsonDoc()
        d.path, d.entries, d.status = js, entries, "approved"
        d.series_key, d.chapter_code, d.batch_id = series_key, chapter_code, batch_id
        docs.append(d)
        own = Findings()
        for idx, entry in enumerate(entries):
            validate_entry(entry, idx, d, own)
        _merge(findings, own, f"{js.name}：")
        for k in ("content_version", "source_name", "batch_id"):
            if not head.get(k):
                findings.add("P1", f"{js.name}：工件缺管理字段 {k}（应由抽取器写入）")
        if head.get("entry_count") not in (None, len(entries)):
            findings.add("P0", f"{js.name}：声明 entry_count={head.get('entry_count')} 但实际 {len(entries)} 条")

    if mirrored and not args.quiet:
        print(f"[note] 跳过 {mirrored} 份与评审稿同批次的待入库工件（内容已按评审稿计入）")

    if len(docs) > 1:
        cross_file_findings(docs, findings)

    total = sum(len(d.entries) for d in docs)
    c = findings.counts()
    if not args.quiet:
        for level in ("p0", "p1", "p2", "p3"):
            for m in getattr(findings, level):
                print(f"[{level.upper()}] {m}")
    print(f"文件 {len(docs)} 份 · 词条 {total} 条 · P0={c['P0']} P1={c['P1']} P2={c['P2']} P3={c['P3']} · "
          f"{'未通过' if findings.blocking else '通过'}")

    if args.report and docs:
        write_reports(findings, docs, args.quiet)

    if not docs and not json_files:
        return 2
    return 1 if findings.blocking else 0


if __name__ == "__main__":
    raise SystemExit(main())
