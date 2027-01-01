"""
词书导入器：把"人已确认"的导入工件写进通用词书四张表

三种模式（互斥，默认 --dry-run）：
  --validate-only   只校验工件与内容，完全不连数据库
  --dry-run         连库做只读比对，给出 新增/更新/跳过/冲突/删除 五类计数 + 05-qa/<batch-id>-dry-run.md，不写库
  --apply           真正写入；必须同时给 --batch-id --version --confirm <确认记录文件>

用法：
  # 1) 校验待入库工件
  backend/.venv/bin/python backend/scripts/import_vocab_series.py \
      ../docs/vocab-series/02-books/primary/04-import/ --validate-only

  # 2) 干跑（默认，只读）
  ... import_vocab_series.py ../docs/vocab-series/02-books/primary/04-import/

  # 3) 入库（三重门禁：批次号 + 内容版本 + 确认记录）
  ... import_vocab_series.py <工件目录> --apply \
      --batch-id primary-g1a-b01 --version v0.1 --confirm ../docs/vocab-series/02-books/primary/05-qa/primary-g1a-b01-confirm.md

规则（硬性）：
  - 幂等定位键 series_key + chapter_code + source_ref；同一 (分册, 词, 词性) 出现不同 source_ref → 记冲突，不写；
  - 内容哈希相同的已存在词条跳过，不同则更新；
  - 本批次工件里消失的旧词条只做 archived，绝不物理删除（学生记录外键还在）；
  - 目录/分册/词条入库一律 status='draft'，整书验收后用 --publish 显式发布；
  - 单事务写入，任一硬错误整体回滚。
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
sys.path.insert(0, str(SCRIPT_DIR.parent))

from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from vocab_series_common import (  # noqa: E402
    Findings,
    ReviewDoc,
    content_hash,
    find_manifest,
    manifest_chapter,
    normalize_word,
    parse_review_doc,
    validate_entry,
)
from app.models.vocab_catalog import (  # noqa: E402
    VocabEntry,
    VocabSeriesCatalog,
    VocabSeriesChapter,
)

DEFAULT_DB = SCRIPT_DIR.parent / "ai_learning.db"

ARTIFACT_REQUIRED = ("series_key", "chapter_code", "batch_id", "content_version",
                     "approved_at", "content_hash", "entries")
ENTRY_JSON_FIELDS = ("phonics", "pos_info", "phrases", "sentences",
                     "word_family", "confusion_pairs", "word_parts", "tags")
ENTRY_SCALAR_FIELDS = ("word", "type", "phonetic", "meaning",
                       "memory_tip", "difficulty", "sort_order", "source_ref")

MODE_VALIDATE_ONLY = "validate-only"
MODE_DRY_RUN = "dry-run"
MODE_APPLY = "apply"


# ---------------------------------------------------------------- 工件读取

def collect_artifacts(paths: List[str]) -> Tuple[List[Path], List[str]]:
    """入参可以是工件 .json、04-import 目录或词书目录"""
    found: List[Path] = []
    errors: List[str] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            cand = sorted(p.rglob("*.json"))
            hit = [f for f in cand if f.parent.name == "04-import"]
            found.extend(hit or [f for f in cand if f.parent.name != "02-plan"])
        elif p.suffix == ".json":
            found.append(p)
        else:
            errors.append(f"不支持的输入：{raw}")
    uniq: List[Path] = []
    for f in found:
        if f not in uniq:
            uniq.append(f)
    return uniq, errors


def read_artifact(path: Path) -> Tuple[Optional[Dict], List[str]]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:  # pragma: no cover
        return None, [f"读取失败：{exc}"]
    except json.JSONDecodeError as exc:
        return None, [f"JSON 解析失败：{exc.msg}"]
    if not isinstance(payload, dict):
        return None, ["工件根节点必须是对象（由 extract_approved_vocab.py 生成）"]
    missing = [k for k in ARTIFACT_REQUIRED if payload.get(k) in (None, "", [])]
    if missing:
        return None, [f"工件缺少 {', '.join(missing)}"]
    if not isinstance(payload["entries"], list):
        return None, ["entries 必须是数组"]
    return payload, []


def entry_hash(entry: Dict) -> str:
    return content_hash(json.dumps(entry, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def entry_fields(entry: Dict) -> Dict:
    f = {k: entry.get(k) for k in ENTRY_SCALAR_FIELDS}
    for k in ENTRY_JSON_FIELDS:
        f[k] = entry.get(k)
    f["normalized_word"] = normalize_word(entry.get("word") or "")
    return f


def locate_source_md(artifact: Path, payload: Dict) -> Optional[Path]:
    """工件所在 04-import 的同级 03-content/<source_file>"""
    name = payload.get("source_file")
    if not name:
        return None
    book_dir = artifact.parent.parent
    cand = book_dir / "03-content" / name
    return cand if cand.exists() else None


def verify_provenance(payload: Dict, source_md: Optional[Path], findings: Findings) -> Optional[ReviewDoc]:
    """抽取门禁复核：源稿仍在、状态 approved、哈希与工件一致"""
    if source_md is None:
        findings.add("P1", "找不到生成该工件的评审稿（03-content/*.md），无法复核确认状态与内容哈希")
        return None
    doc, errors = parse_review_doc(source_md)
    if errors or doc is None:  # pragma: no cover
        findings.add("P1", f"评审稿 {source_md.name} 解析失败：{'；'.join(errors)}")
        return None
    if doc.status != "approved":
        findings.add("P1", f"评审稿状态是 {doc.status!r}，工件对应的内容已不再是已确认稿")
    if doc.json_sha256 != payload["content_hash"]:
        findings.add("P1", f"内容哈希漂移（工件 {str(payload['content_hash'])[:12]}… ≠ 当前稿 {doc.json_sha256[:12]}…），"
                           f"说明确认后又改过内容，需重新确认并重新抽取")
    for key, val in (("词书", payload["series_key"]), ("分册", payload["chapter_code"]),
                     ("批次", payload["batch_id"]), ("内容版本", payload["content_version"])):
        got = getattr(doc, {"词书": "series_key", "分册": "chapter_code",
                            "批次": "batch_id", "内容版本": "content_version"}[key], "")
        if got and got != val:
            findings.add("P0", f"工件{key}={val} 与评审稿{key}={got} 不一致")
    return doc


# ---------------------------------------------------------------- 计划计算

@dataclass
class BatchPlan:
    payload: Dict
    artifact: Path
    source_md: Optional[Path]
    findings: Findings = field(default_factory=Findings)
    series: Optional[VocabSeriesCatalog] = None
    chapter: Optional[VocabSeriesChapter] = None
    series_created: bool = False
    chapter_created: bool = False
    series_updated: List[str] = field(default_factory=list)
    new: List[Dict] = field(default_factory=list)          # 待插入词条
    update: List[Tuple[VocabEntry, Dict, str]] = field(default_factory=list)  # (行, 词条, 哈希)
    # 更新行的原内容哈希快照：报告在 session 关闭后才渲染，不能再触碰 ORM 实例
    old_hash: Dict[str, str] = field(default_factory=dict)                     # source_ref -> 入库时的哈希
    skip: List[Tuple[str, str]] = field(default_factory=list)                 # (source_ref, word)
    conflict: List[Tuple[str, str, str]] = field(default_factory=list)        # (source_ref, word, 原因)
    archive: List[Tuple[str, str]] = field(default_factory=list)              # (source_ref, word)

    @property
    def counts(self) -> Dict[str, int]:
        return {"新增": len(self.new), "更新": len(self.update), "跳过": len(self.skip),
                "冲突": len(self.conflict), "删除": len(self.archive)}

    @property
    def blocked(self) -> bool:
        return self.findings.blocking or bool(self.conflict)


def _sync_catalog(session, payload: Dict, manifest: Optional[Dict], plan: BatchPlan,
                  write: bool, publish: bool) -> Optional[VocabSeriesCatalog]:
    key = payload["series_key"]
    cat = session.execute(select(VocabSeriesCatalog).where(VocabSeriesCatalog.key == key)).scalar_one_or_none()
    if cat is not None and cat.source_type != "normalized":
        plan.findings.add("P0", f"词书 {key} 已存在且来源是 {cat.source_type}，不接受 normalized 导入")
        return None

    meta = manifest or {}
    src = meta.get("source") or {}
    desired = {
        "name": meta.get("name") or key,
        "description": meta.get("description"),
        "icon": meta.get("icon") or "📗",
        "cover_theme": meta.get("cover_theme") or "slate",
        "source_type": "normalized",
        "sort_order": int(meta.get("sort_order") or 0),
        "source_name": src.get("name"),
        "source_version": src.get("version"),
    }

    if cat is None:
        plan.series_created = True
        if not write:
            return None
        cat = VocabSeriesCatalog(key=key, status="published" if publish else "draft",
                                 content_version=payload["content_version"], **desired)
        session.add(cat)
        session.flush()
        return cat

    for f_name, val in desired.items():
        cur = getattr(cat, f_name)
        if val not in (None, "") and cur != val and not (f_name == "sort_order" and cur):
            setattr(cat, f_name, val)
            plan.series_updated.append(f"{f_name}: {cur} → {val}")
    if cat.content_version != payload["content_version"]:
        plan.series_updated.append(f"content_version: {cat.content_version} → {payload['content_version']}")
        if write:
            cat.content_version = payload["content_version"]
    if write and publish and cat.status == "draft":
        cat.status = "published"
        plan.series_updated.append("status: draft → published")
    return cat


def _sync_chapter(session, cat: VocabSeriesCatalog, payload: Dict, manifest: Optional[Dict],
                  plan: BatchPlan, write: bool, publish: bool) -> Optional[VocabSeriesChapter]:
    code = payload["chapter_code"]
    ch = session.execute(
        select(VocabSeriesChapter).where(VocabSeriesChapter.series_id == cat.id,
                                         VocabSeriesChapter.code == code)
    ).scalar_one_or_none()
    meta = manifest_chapter(manifest, code) or {}
    desired = {
        "name": meta.get("name") or code,
        "description": meta.get("note") or meta.get("description"),
        "sort_order": int(meta.get("sort_order") or 0),
        "difficulty": meta.get("difficulty"),
    }
    if ch is None:
        plan.chapter_created = True
        if not write:
            return None
        ch = VocabSeriesChapter(series_id=cat.id, code=code,
                                status="published" if publish else "draft",
                                source_ref=f"{code}:{payload['batch_id']}", **desired)
        session.add(ch)
        session.flush()
        return ch

    for f_name, val in desired.items():
        cur = getattr(ch, f_name)
        if val not in (None, "") and cur != val:
            if write:
                setattr(ch, f_name, val)
            plan.series_updated.append(f"分册 {code}.{f_name}: {cur} → {val}")
    if write and publish and ch.status == "draft":
        ch.status = "published"
    return ch


def plan_batch(session, payload: Dict, artifact: Path, plan: BatchPlan, *,
               write: bool, publish: bool) -> BatchPlan:
    manifest = find_manifest(artifact)
    if manifest is None:
        plan.findings.add("P1", f"未找到 {payload['series_key']} 的 02-plan/series-manifest.json，无法建立目录/分册元数据")

    cat = _sync_catalog(session, payload, manifest, plan, write, publish)
    if cat is None:
        plan.series = None
        # 目录尚未落库（dry-run，或校验失败）：本批词条一律记为新增
        for entry in payload["entries"]:
            if entry.get("source_ref") not in {c[0] for c in plan.conflict}:
                plan.new.append(entry)
        return plan
    plan.series = cat

    ch = _sync_chapter(session, cat, payload, manifest, plan, write, publish)
    plan.chapter = ch
    if ch is None:
        for entry in payload["entries"]:
            plan.new.append(entry)
        return plan

    rows = session.execute(select(VocabEntry).where(VocabEntry.chapter_id == ch.id)).scalars().all()
    by_ref: Dict[str, VocabEntry] = {r.source_ref: r for r in rows if r.source_ref}
    by_ident: Dict[Tuple[str, str], VocabEntry] = {(r.normalized_word, r.type): r for r in rows}
    batch_refs = {e.get("source_ref") for e in payload["entries"]}

    for entry in payload["entries"]:
        ref = entry.get("source_ref")
        word = entry.get("word", "?")
        row = by_ref.get(ref)
        if row is not None:
            h = entry_hash(entry)
            if row.content_hash == h and row.status != "archived":
                plan.skip.append((ref, word))
            else:
                plan.update.append((row, entry, h))
                plan.old_hash[ref] = row.content_hash or ""
            continue
        twin = by_ident.get((normalize_word(word or ""), entry.get("type")))
        if twin is not None:
            plan.conflict.append((ref, word,
                                  f"同册已有 {word!r}/{entry.get('type')}（source_ref={twin.source_ref}），"
                                  f"身份键不同 → 需人工确认是否重复收录"))
            continue
        clash = next((r for r in rows if r.sort_order == entry.get("sort_order")
                      and r.source_ref not in batch_refs), None)
        if clash is not None:
            plan.conflict.append((ref, word,
                                  f"sort_order={entry.get('sort_order')} 已被 {clash.word!r}"
                                  f"（source_ref={clash.source_ref}）占用"))
            continue
        plan.new.append(entry)

    for r in rows:
        if r.batch_id == payload["batch_id"] and r.source_ref not in batch_refs and r.status != "archived":
            plan.archive.append((r.source_ref or "?", r.word))
    return plan


# ---------------------------------------------------------------- 写入

def apply_plan(session, plan: BatchPlan, publish: bool = False) -> None:
    """写入一个批次（处于调用方事务内）"""
    payload = plan.payload
    if plan.chapter is None:
        raise RuntimeError("分册未就绪，禁止写入词条")
    ch_ref = plan.chapter.id
    entry_status = "published" if publish else "draft"

    for entry in plan.new:
        session.add(VocabEntry(chapter_id=ch_ref, content_hash=entry_hash(entry),
                               content_version=payload["content_version"],
                               batch_id=payload["batch_id"], status=entry_status, **entry_fields(entry)))
    for row, entry, h in plan.update:
        for k, v in entry_fields(entry).items():
            setattr(row, k, v)
        row.content_hash = h
        row.content_version = payload["content_version"]
        row.batch_id = payload["batch_id"]
        row.status = entry_status
    # 跳过的词条内容未变、本来一个字段都不动，但 --publish 时仍要把它们提升为 published：
    # 否则「先 draft 入库、验收后重跑 --apply --publish」会只翻转目录与分册，
    # 留下「书架看得见、点进去 404」的半残状态。
    if publish:
        for ref, _word in plan.skip:
            skipped = session.execute(select(VocabEntry)
                                      .where(VocabEntry.chapter_id == ch_ref,
                                             VocabEntry.source_ref == ref,
                                             VocabEntry.status == "draft")
                                      ).scalar_one_or_none()
            if skipped is not None:
                skipped.status = "published"
    for ref, _word in plan.archive:
        row = session.execute(select(VocabEntry)
                              .where(VocabEntry.chapter_id == ch_ref, VocabEntry.source_ref == ref)
                              ).scalar_one_or_none()
        if row is not None:
            row.status = "archived"
    session.flush()


# ---------------------------------------------------------------- 门禁

def check_confirm(confirm_path: Optional[Path], payload: Dict, version: Optional[str],
                  batch_id: Optional[str]) -> Optional[str]:
    """返回拒绝原因；None 表示通过"""
    if batch_id != payload["batch_id"]:
        return f"--batch-id={batch_id!r} 与工件批次 {payload['batch_id']!r} 不一致"
    if version != payload["content_version"]:
        return (f"--version={version!r} 与工件内容版本 {payload['content_version']!r} 不一致，"
                f"内容变了就要重新确认")
    if confirm_path is None:
        return "--apply 必须给出 --confirm <确认记录文件>"
    if not confirm_path.exists():
        return f"确认记录文件不存在：{confirm_path}"
    text = confirm_path.read_text(encoding="utf-8")
    if payload["batch_id"] not in text:
        return f"确认记录里没有批次号 {payload['batch_id']}"
    if payload["content_hash"] not in text:
        return (f"确认记录里没有本批内容哈希 {payload['content_hash']}，"
                f"无法证明确认的就是这份内容")
    return None


# ---------------------------------------------------------------- 报告

def write_report(plan: BatchPlan, mode: str, db_path: Path, extra: List[str]) -> Path:
    payload = plan.payload
    book_dir = plan.artifact.parent.parent
    qa_dir = book_dir / "05-qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    out = qa_dir / f"{payload['batch_id']}-{mode}.md"
    c = plan.counts
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lines: List[str] = []
    lines.append(f"# {payload['batch_id']} · {mode} 报告")
    lines.append("")
    lines.append(f"- 生成时间：{now}")
    lines.append(f"- 模式：{mode}" + ("（只读，未写库）" if mode != MODE_APPLY else "（已写入）"))
    lines.append(f"- 数据库：{db_path}")
    lines.append(f"- 工件：{plan.artifact}")
    lines.append(f"- 来源评审稿：{plan.source_md if plan.source_md else '（缺失，见校验发现）'}")
    lines.append(f"- 词书 / 分册 / 批次：{payload['series_key']} / {payload['chapter_code']} / {payload['batch_id']}")
    lines.append(f"- 内容版本：{payload['content_version']}　确认时间：{payload['approved_at']}")
    lines.append(f"- 内容哈希：{payload['content_hash']}")
    lines.append(f"- 词表来源：{payload.get('source_name') or '-'} {payload.get('source_version') or ''}".rstrip())
    lines.append(f"- 词条总数：{payload['entry_count'] if 'entry_count' in payload else len(payload['entries'])}")
    lines.append("")
    lines.append("## 计数")
    lines.append("")
    lines.append("| 动作 | 条数 | 含义 |")
    lines.append("| --- | --- | --- |")
    lines.append(f"| 新增 | {c['新增']} | 库里没有该 source_ref，将插入 draft 词条 |")
    lines.append(f"| 更新 | {c['更新']} | source_ref 已存在但内容哈希变化 |")
    lines.append(f"| 跳过 | {c['跳过']} | source_ref 已存在且内容完全一致 |")
    lines.append(f"| 冲突 | {c['冲突']} | 同词同义/序号撞车，本次不写入，需人工裁决 |")
    lines.append(f"| 删除 | {c['删除']} | 本批工件里已消失的旧词条，只做 archived |")
    lines.append("")
    if mode == MODE_VALIDATE_ONLY:
        lines.append("> 本轮只校验工件与内容，未连库比对，五类计数不适用（均为 0）。")
        lines.append("")
    lines.append("## 目录与分册")
    lines.append("")
    lines.append(f"- 词书目录：{'新建（draft）' if plan.series_created else '已存在'}")
    lines.append(f"- 分册：{'新建（draft）' if plan.chapter_created else '已存在'}")
    for note in plan.series_updated:
        lines.append(f"- 变更：{note}")
    lines.append("")
    lines.append("## 明细")
    lines.append("")
    lines.append("| source_ref | word | type | 动作 | 说明 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for entry in plan.new:
        lines.append(f"| {entry.get('source_ref')} | {entry.get('word')} | {entry.get('type')} | 新增 | |")
    for _row, entry, _h in plan.update:
        old = plan.old_hash.get(entry.get("source_ref"), "")
        lines.append(f"| {entry.get('source_ref')} | {entry.get('word')} | {entry.get('type')} | 更新 | "
                     f"内容哈希变化（原 {old[:8] if old else '无'}） |")
    for ref, word in plan.skip:
        lines.append(f"| {ref} | {word} | | 跳过 | 内容一致 |")
    for ref, word, why in plan.conflict:
        lines.append(f"| {ref} | {word} | | 冲突 | {why} |")
    for ref, word in plan.archive:
        lines.append(f"| {ref} | {word} | | 删除 | 标 archived，不物理删除 |")
    lines.append("")
    lines.append("## 校验发现")
    lines.append("")
    counts = plan.findings.counts()
    lines.append(f"P0={counts['P0']} P1={counts['P1']} P2={counts['P2']} P3={counts['P3']}")
    lines.append("")
    for level in ("p0", "p1", "p2", "p3"):
        for msg in getattr(plan.findings, level):
            lines.append(f"- **{level.upper()}** {msg}")
    for msg in extra:
        lines.append(f"- {msg}")
    if not counts["P0"] and not counts["P1"] and not counts["P2"] and not counts["P3"] and not extra:
        lines.append("- 无")
    lines.append("")
    lines.append("## 下一步")
    lines.append("")
    if mode == MODE_APPLY:
        if extra:
            lines.append(f"本次未入库（已整体回滚）：{extra[0]}")
            lines.append("")
            lines.append("处理完阻断项后，用同一条命令重跑即可（已写入的内容不会重复）。")
        else:
            lines.append("已写入：目录与词条均为 draft；书架要看到它，需验收后把 `vocab_series_catalog.status` 翻成 published"
                         "（或用 `--publish` 重跑导入）。")
    else:
        blocked = plan.blocked or bool(plan.findings.blocking)
        if blocked:
            lines.append("存在 P0/P1 或冲突，先处理完再入库。")
        else:
            lines.append("确认本报告内容后，把批次号与内容哈希写进确认记录文件，再执行：")
            lines.append("")
            lines.append("```")
            lines.append(f"backend/.venv/bin/python backend/scripts/import_vocab_series.py {plan.artifact} --apply \\")
            lines.append(f"    --batch-id {payload['batch_id']} --version {payload['content_version']} \\")
            lines.append("    --confirm <确认记录文件>")
            lines.append("```")
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out


# ---------------------------------------------------------------- 主流程

def run(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="通用词书导入器（validate-only / dry-run / apply）")
    ap.add_argument("paths", nargs="+", help="04-import 工件 .json / 目录 / 词书目录")
    ap.add_argument("--db", default=str(DEFAULT_DB), help="SQLite 数据库路径")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--validate-only", action="store_true", help="只校验工件，不连数据库")
    mode.add_argument("--dry-run", action="store_true", help="只读比对并出报告（默认）")
    mode.add_argument("--apply", action="store_true", help="写入数据库")
    ap.add_argument("--batch-id", help="apply 必填：本批批次号")
    ap.add_argument("--version", help="apply 必填：本批内容版本")
    ap.add_argument("--confirm", help="apply 必填：人工确认记录文件（需含批次号与内容哈希）")
    ap.add_argument("--publish", action="store_true", help="写入后把目录/分册/词条置为 published")
    ap.add_argument("--no-report", action="store_true", help="不生成 05-qa 报告")
    args = ap.parse_args(argv)

    mode_name = MODE_APPLY if args.apply else (MODE_VALIDATE_ONLY if args.validate_only else MODE_DRY_RUN)

    artifacts, errors = collect_artifacts(args.paths)
    for e in errors:
        print(f"[用法错误] {e}")
    if errors:
        return 2
    if not artifacts:
        print("没有找到导入工件（04-import/*.json）；请先跑 extract_approved_vocab.py")
        return 2

    payloads: List[Tuple[Path, Dict]] = []
    for a in artifacts:
        payload, errs = read_artifact(a)
        if errs:
            print(f"✗ 工件不可用 {a.name}：{'；'.join(errs)}")
            return 1
        payloads.append((a, payload))

    db_path = Path(args.db)
    session = None
    if mode_name != MODE_VALIDATE_ONLY:
        if not db_path.exists():
            print(f"✗ 数据库不存在：{db_path}")
            return 2
        engine = create_engine(f"sqlite:///{db_path}", future=True)
        session = sessionmaker(engine, class_=Session, future=True)()

    plans: List[BatchPlan] = []
    aborted: Optional[str] = None
    try:
        for artifact, payload in payloads:
            plan = BatchPlan(payload=payload, artifact=artifact, source_md=locate_source_md(artifact, payload))
            doc = verify_provenance(payload, plan.source_md, plan.findings)
            if doc is None:
                doc = ReviewDoc(path=artifact, status="approved", series_key=payload["series_key"],
                                chapter_code=payload["chapter_code"], batch_id=payload["batch_id"],
                                content_version=payload["content_version"], entries=payload["entries"],
                                declared_hash=payload["content_hash"])
            for idx, entry in enumerate(payload["entries"]):
                validate_entry(entry, idx, doc, plan.findings)

            if session is not None:
                plan_batch(session, payload, artifact, plan,
                           write=(mode_name == MODE_APPLY), publish=args.publish)
            plans.append(plan)

            if mode_name != MODE_APPLY:
                continue

            reason = check_confirm(Path(args.confirm) if args.confirm else None, payload,
                                   args.version, args.batch_id)
            if reason is None and (plan.findings.blocking or plan.conflict):
                c = plan.findings.counts()
                reason = (f"P0={c['P0']} P1={c['P1']} 冲突={len(plan.conflict)}，"
                          f"阻断问题与冲突项清零前不得入库")
            if reason:
                aborted = f"拒绝写入 {payload['batch_id']}：{reason}"
                plan.findings.add("P0", aborted)
                session.rollback()
                break
            try:
                apply_plan(session, plan, publish=args.publish)
            except Exception as exc:  # 硬错误 → 整体回滚
                aborted = f"写入失败，已整体回滚：{exc}"
                plan.findings.add("P0", aborted)
                session.rollback()
                break
        else:
            if session is not None:
                session.commit()
    finally:
        if session is not None:
            session.close()

    return _report(plans, mode_name, args, db_path, aborted)


def _report(plans: List[BatchPlan], mode_name: str, args, db_path: Path,
            aborted: Optional[str] = None) -> int:
    exit_code = 0
    for plan in plans:
        payload = plan.payload
        c = plan.counts
        counts = plan.findings.counts()
        print(f"\n== {payload['batch_id']}  [{payload['series_key']} / {payload['chapter_code']}]")
        print(f"   新增 {c['新增']} · 更新 {c['更新']} · 跳过 {c['跳过']} · 冲突 {c['冲突']} · 删除 {c['删除']}")
        print(f"   P0={counts['P0']} P1={counts['P1']} P2={counts['P2']} P3={counts['P3']}")
        for level in ("p0", "p1"):
            for msg in getattr(plan.findings, level):
                print(f"   - {level.upper()} {msg}")
        for ref, word, why in plan.conflict:
            print(f"   - 冲突 {word}（{ref}）：{why}")
        if mode_name == MODE_APPLY:
            if aborted:
                print(f"   ✗ 本次未入库（已整体回滚）：{aborted}")
            else:
                print("   ✓ 已写入（status=draft）" if not args.publish
                      else "   ✓ 已写入并发布（status=published）")
        elif mode_name == MODE_DRY_RUN:
            print("   （只读比对，未写库）")
        if not args.no_report:
            out = write_report(plan, mode_name, db_path, [aborted] if aborted else [])
            print(f"   报告：{out}")
        if plan.findings.blocking or plan.conflict or aborted:
            exit_code = 1
    return exit_code


if __name__ == "__main__":
    raise SystemExit(run())
