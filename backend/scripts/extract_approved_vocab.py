"""
确认稿抽取器：只把"人已确认"的评审稿转成导入工件

用法：
  python scripts/extract_approved_vocab.py ../docs/vocab-series/02-books/primary/03-content/primary-g1a-b01.md
  python scripts/extract_approved_vocab.py ../docs/vocab-series/02-books/primary          # 整本书的 03-content
  python scripts/extract_approved_vocab.py <路径...> --stamp-hash      # 补写内容哈希（仅在状态已是 approved 时）

规则（硬性）：
  1. 文件头 状态 必须是 approved；
  2. 必须有可解析的 确认时间（approved_at）；
  3. 文件头声明的 内容哈希 必须与文末 json 块的 sha256 完全一致 —— 内容改一个字，哈希就变，抽取被拒；
  4. 通过后才写出 04-import/<batch-id>.json（导入器只认这个工件）。

--stamp-hash 用于"人工确认内容不再改动"后把哈希写回文件头，之后每次抽取都会复核。
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent))

from vocab_series_common import parse_review_doc  # noqa: E402


def _content_dir(path: Path) -> List[Path]:
    """入参可以是 .md 文件、词书目录或 02-books 根目录"""
    if path.is_file():
        return [path]
    direct = sorted((path / "03-content").glob("*.md"))
    if direct:
        return direct
    nested: List[Path] = []
    for child in sorted(p for p in path.iterdir() if p.is_dir()):
        nested.extend(sorted((child / "03-content").glob("*.md")))
    return nested or sorted(path.glob("*-b*.md"))


def _rewrite_hash(body: str, old_hash: str, new_hash: str) -> Optional[str]:
    if old_hash:
        if old_hash in body:
            return body.replace(old_hash, new_hash)
        return None
    for placeholder in ("待抽取器补", "待补", "无"):
        if f"内容哈希: {placeholder}" in body:
            return body.replace(f"内容哈希: {placeholder}", f"内容哈希: {new_hash}")
        if f"内容哈希：{placeholder}" in body:
            return body.replace(f"内容哈希：{placeholder}", f"内容哈希: {new_hash}")
    return None


def extract_one(md_path: Path, stamp_hash: bool = False) -> dict:
    """返回 {ok, batch_id, artifact, reason}，一次处理一份评审稿"""
    doc, errors = parse_review_doc(md_path)
    if errors or doc is None:
        return {"ok": False, "file": str(md_path), "reason": "；".join(errors)}

    actual = doc.json_sha256

    if stamp_hash:
        if doc.status != "approved":
            return {"ok": False, "file": str(md_path),
                    "reason": f"状态是 {doc.status!r}，未确认的稿子不补哈希"}
        new_body = _rewrite_hash(doc.body, doc.declared_hash, actual)
        if new_body is None:
            return {"ok": False, "file": str(md_path), "reason": "文件头没有可写入的 内容哈希 位置"}
        md_path.write_text(new_body, encoding="utf-8")
        doc.declared_hash = actual
        doc.body = new_body

    if doc.status != "approved":
        return {"ok": False, "file": str(md_path),
                "reason": f"状态是 {doc.status!r}，需要 approved（未确认的稿子不得进入 04-import）"}
    if not doc.approved_at:
        return {"ok": False, "file": str(md_path), "reason": "缺少确认时间（approved_at）"}
    if not doc.declared_hash:
        return {"ok": False, "file": str(md_path),
                "reason": f"文件头未声明内容哈希；确认内容不再改动后可用 --stamp-hash 补写 {actual}"}
    if doc.declared_hash != actual:
        return {"ok": False, "file": str(md_path),
                "reason": f"内容哈希不匹配（文件头 {doc.declared_hash[:12]}… ≠ 当前 {actual[:12]}…），"
                          f"说明确认后又改过内容，需重新人工确认"}

    missing_meta = [k for k, v in (("词书", doc.series_key), ("分册", doc.chapter_code),
                                   ("批次", doc.batch_id), ("内容版本", doc.content_version)) if not v]
    if missing_meta:
        return {"ok": False, "file": str(md_path), "reason": f"文件头缺少 {'、'.join(missing_meta)}"}

    payload = {
        "series_key": doc.series_key,
        "chapter_code": doc.chapter_code,
        "batch_id": doc.batch_id,
        "content_version": doc.content_version,
        "source_name": doc.source_name,
        "source_version": doc.source_version,
        "approved_at": doc.approved_at,
        "content_hash": actual,
        "source_file": str(md_path.name),
        "extracted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "entry_count": len(doc.entries),
        "entries": doc.entries,
    }
    out_dir = None
    for parent in md_path.parents:
        if (parent / "02-plan").is_dir():
            out_dir = parent / "04-import"
            break
    if out_dir is None:
        return {"ok": False, "file": str(md_path), "reason": "找不到词书目录（缺 02-plan），无法定位 04-import"}

    out_dir.mkdir(parents=True, exist_ok=True)
    artifact = out_dir / f"{doc.batch_id}.json"
    artifact.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"ok": True, "file": str(md_path), "artifact": artifact, "batch_id": doc.batch_id,
            "count": len(doc.entries), "content_hash": actual}


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="从已确认的评审稿抽取导入工件")
    ap.add_argument("paths", nargs="+", help="评审稿 .md 或词书目录")
    ap.add_argument("--stamp-hash", action="store_true",
                    help="把当前 json 块哈希写回文件头（仅对状态已是 approved 的稿子有效）")
    args = ap.parse_args(argv)

    files: List[Path] = []
    for raw in args.paths:
        p = Path(raw)
        if not p.exists():
            print(f"✗ 路径不存在：{p}")
            continue
        files.extend(_content_dir(p))

    if not files:
        print("没有待处理的评审稿")
        return 2

    ok = refused = 0
    for f in files:
        r = extract_one(f, stamp_hash=args.stamp_hash)
        if r["ok"]:
            ok += 1
            print(f"✓ {r['batch_id']}（{r['count']} 条）→ {r['artifact']}")
            print(f"    content_hash={r['content_hash']}")
        else:
            refused += 1
            print(f"✗ 拒绝 {f.name}：{r['reason']}")

    print(f"\n抽取完成：{ok} 份工件，{refused} 份被拒绝")
    return 0 if ok and not refused else (1 if refused else 2)


if __name__ == "__main__":
    raise SystemExit(main())
