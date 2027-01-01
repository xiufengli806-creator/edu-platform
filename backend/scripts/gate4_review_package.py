"""Gate 4 人工集中复审包生成器（只读：不写库、不改稿、不落哈希）

为什么需要它：逐批 validate 守的是结构契约（字段齐、音标包裹、例句词数上限、
禁止中文谐音），查重/对齐守的是集合口径。但"内容是不是真的对"机器判不了——
音节拆分是否拼得回原词、例句里到底有没有出现目标词形、词族成员是否含词根，
这些只能给人看。本脚本把这类线索量化成分册清单，让 9160 词的复审收敛到
"抽检 + 定点核查"，而不是逐词通读。

用法：
  python3 backend/scripts/gate4_review_package.py --book junior
  python3 backend/scripts/gate4_review_package.py --book all --sample 3
产物：docs/vocab-series/01-master/gate4-<book>.md（含落章与入库命令，不自动执行）
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List

_BACKEND = Path(__file__).resolve().parent.parent
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))
if str(_BACKEND / "scripts") not in sys.path:
    sys.path.insert(0, str(_BACKEND / "scripts"))

from vocab_series_common import parse_review_doc  # noqa: E402

ROOT = _BACKEND.parent / "docs" / "vocab-series" / "02-books"
BOOKS = ["primary", "junior", "ket", "pet", "senior"]
STRESS = ("ˈ", "ˌ")
LETTERS = re.compile(r"[^a-z]")


def letters(text: str) -> str:
    return LETTERS.sub("", (text or "").lower())


def clean(text: str) -> str:
    """只留小写字母，先去中文括注再剥词缀标记：'ject（投）'→ject、'-ful'→ful"""
    return letters(re.sub(r"[（(].*?[)）]", "", text or ""))


def is_frame(word: str) -> bool:
    """框架/多词条目（so...that、as soon as、favourite/favorite）：没有单一目标词形，
    phonics 与 syllables 类检查对它不适用，硬判会产生假阳性。"""
    return bool(re.search(r"\.{2,}\s*\w", word or "")) or bool(re.search(r"[\s/]", (word or "").strip()))


def stems(word: str) -> List[str]:
    """目标词的可接受词形：原形 + 去 1~3 位屈折尾（>=4 位才截），短词只认原形整词相等"""
    w = clean(word)
    out = [w]
    for cut in (1, 2, 3):
        if len(w) - cut >= 4:
            out.append(w[: len(w) - cut])
    # 多词条目（check out / get up）按各成分分别看
    parts = [clean(x) for x in re.split(r"[\s\-/]+", word or "") if clean(x)]
    if len(parts) > 1:
        out = parts + out
    return [x for x in out if len(x) >= 2]


def used_in(word: str, sentence: str, extra: List[str] = ()) -> bool:
    """句子里是否真的用到目标词形。

    短词（if / as / so）必须整词相等，否则 would、also 这类词会白判命中；
    长词允许屈折前缀（task→tasks、prefer→preferred）；
    框架条目（so...that、not...until）要求每个成分都出现。
    """
    tokens = [clean(t) for t in re.split(r"[^A-Za-z']+", sentence or "") if clean(t)]
    frames = [clean(x) for x in re.split(r"\.{2,}|\s+", word or "") if clean(x)]
    if len(frames) > 1:
        return all(any(t == f or t.startswith(f[: max(3, len(f) - 2)]) for t in tokens) for f in frames)
    cand = stems(word) + [clean(x) for x in extra if clean(x)]
    return any((t == c if len(c) <= 3 else (t.startswith(c) or c in t))
               for t in tokens for c in cand if len(c) >= 2)


def inspect(entry: Dict) -> List[str]:
    """返回该条目"值得人看"的线索（是线索不是结论）"""
    leads: List[str] = []
    word = entry.get("word") or ""
    frame = is_frame(word)
    phonics = entry.get("phonics") or {}
    syl = [letters(s) for s in (phonics.get("syllables") or []) if letters(s)]
    fam = entry.get("word_family") or {}
    members = [m for m in (fam.get("members") or []) if m]
    core = fam.get("core") or ""
    extra = members + [p for p in (entry.get("word_parts") or {}).get("parts", []) if p]

    if not frame and syl and "".join(syl) != letters(word):
        leads.append("音节拆分拼不回原词")
    phon = entry.get("phonetic") or ""
    if not frame and len(syl) >= 2 and phon and not any(m in phon for m in STRESS):
        leads.append("多音节但音标缺重音标记")

    sens = entry.get("sentences") or []
    if sens and not any(used_in(word, s.get("en", ""), extra) for s in sens):
        leads.append("整句例句未出现目标词形")
    for pos in entry.get("pos_info") or []:
        ex = pos.get("example") or ""
        if ex and not used_in(word, ex, extra):
            leads.append("义项例句未出现目标词形")
            break
    phr = entry.get("phrases") or []
    if phr and not any(used_in(word, p.get("phrase", ""), extra) for p in phr):
        leads.append("搭配短语未含目标词形")

    cores = [clean(c) for c in re.split(r"[/、,]", core) if clean(c)]
    if cores and members and not any(c in letters(m) for c in cores for m in members):
        leads.append("词族 members 不含 core")
    wp = entry.get("word_parts") or {}
    parts = wp.get("parts") or []
    if parts:
        joined = letters("".join(p.strip("-_ ") for p in parts))
        # 拼写变形若在 explain 里写明（y 变 i、去 e 加 -ing 等）就不算隐患
        if joined and joined != letters(word) and not re.search(r"变|去|换|脱落|改|双写", wp.get("explain") or ""):
            leads.append("word_parts 拼不回原词")
    for cp in entry.get("confusion_pairs") or []:
        if letters(cp.get("word", "")) == letters(word):
            leads.append("confusion 对照词与自身同形")
            break
    return leads


def chapter_rows(book: str, sample: int) -> Dict:
    root = ROOT / book
    content = root / "03-content"
    qa = root / "05-qa"
    files = sorted(content.glob("*.md"))
    rows, lead_hits, status_cnt, parse_fail = [], Counter(), Counter(), []
    per_batch: List[Dict] = []
    for md in files:
        doc, errors = parse_review_doc(md)
        if not doc or not doc.entries:
            parse_fail.append(f"{md.name}（{'; '.join(errors) or '无词条'}）")
            continue
        leads_here = Counter()
        for e in doc.entries:
            for lead in inspect(e):
                leads_here[lead] += 1
                lead_hits[lead] += 1
        status_cnt[doc.status] += 1
        validate_md = qa / f"{doc.batch_id}-validate.md"
        per_batch.append({
            "batch_id": doc.batch_id, "chapter": doc.chapter_code, "n": len(doc.entries),
            "status": doc.status, "hash": (doc.declared_hash or "待补"),
            "validate": validate_md.exists(), "leads": leads_here,
            "lead_total": sum(leads_here.values()),
        })
        rows.append(doc.chapter_code)
    chapters: Dict[str, Dict] = defaultdict(lambda: {"batches": 0, "words": 0, "leads": 0})
    for b in per_batch:
        c = chapters[b["chapter"]]
        c["batches"] += 1
        c["words"] += b["n"]
        c["leads"] += b["lead_total"]
    return {"per_batch": per_batch, "chapters": dict(chapters),
            "lead_hits": lead_hits, "status": status_cnt, "parse_fail": parse_fail,
            "files": len(files),
            "words": sum(b["n"] for b in per_batch)}


def render(book: str, data: Dict, sample: int) -> str:
    L: List[str] = []
    total_entries = sum(c["words"] for c in data["chapters"].values())
    L.append(f"# Gate 4 集中复审包 · {book}")
    L.append("")
    L.append("> 生成脚本：`backend/scripts/gate4_review_package.py`（只读，不落哈希、不入库）")
    L.append("> 本包只解决一件事：把 238 批里**必须靠人判断**的部分收敛成可执行的抽检 + 定点核查清单。")
    L.append("")
    L.append("## 1 体量与状态")
    L.append("")
    L.append("| 指标 | 值 |")
    L.append("|---|---|")
    L.append(f"| 分册 / 批次 / 词条 | {len(data['chapters'])} / {len(data['per_batch'])} / {total_entries} |")
    if data["parse_fail"]:
        L.append(f"| ⚠ 解析失败（必须人工处理） | {len(data['parse_fail'])} 份：{'; '.join(data['parse_fail'])} |")
    st = "，".join(f"`{k}` {v} 批" for k, v in sorted(data["status"].items()))
    L.append(f"| 评审稿状态 | {st} |")
    miss_val = [b["batch_id"] for b in data["per_batch"] if not b["validate"]]
    L.append(f"| 逐批 validate 报告 | {'齐' if not miss_val else '缺 ' + str(len(miss_val)) + ' 份：' + ', '.join(miss_val)} |")
    L.append("")
    L.append("自动门禁已覆盖：结构契约、音标格式、例句词数上限、占位例句、中文谐音、"
             "词条身份与 sort_order 重复、manifest 词量与 source_ref 范围、全书查重、源表对齐。")
    L.append("")
    L.append("## 2 分册厚度与可疑线索")
    L.append("")
    L.append("| 分册 | 批次 | 词条 | 可疑线索合计 | 线索/百词 |")
    L.append("|---|---:|---:|---:|---:|")
    for code in sorted(data["chapters"]):
        c = data["chapters"][code]
        rate = c["leads"] * 100.0 / c["words"] if c["words"] else 0
        L.append(f"| {code} | {c['batches']} | {c['words']} | {c['leads']} | {rate:.1f} |")
    L.append("")
    L.append("## 3 机器给出的线索分类（命中数 · 需要人确认什么）")
    L.append("")
    why = {
        "音节拆分拼不回原词": "phonics.syllables 去掉分隔后应等于原词字母；不等说明拆分按音而非按字母，学生照着拼会拼错",
        "多音节但音标缺重音标记": "多音节词标了音标却没标重音，学生读错重音的代价高于不拆",
        "整句例句未出现目标词形": "例句可能写成了同义词或漏了目标词，词-句对应关系需人确认",
        "义项例句未出现目标词形": "该义项的示例句可能没支撑这个义项",
        "搭配短语未含目标词形": "短语库里的搭配可能挂的是别的词",
        "词族 members 不含 core": "词族列了成员却不含声明的词根，派生链可能写错",
        "word_parts 拼不回原词": "词缀拆分与拼写不一致，学生会记错拼写",
        "confusion 对照词与自身同形": "对照词与主词条同形，等于没对照",
    }
    if data["lead_hits"]:
        L.append("| 线索 | 命中 | 人要看什么 |")
        L.append("|---|---:|---|")
        for k, v in data["lead_hits"].most_common():
            L.append(f"| {k} | {v} | {why.get(k, '')} |")
    else:
        L.append("（本册无命中）")
    L.append("")
    L.append("## 4 建议核查清单（抽检 + 定点）")
    L.append("")
    ranked = sorted(data["per_batch"], key=lambda b: -b["lead_total"])
    worst = [b for b in ranked if b["lead_total"] > 0][: sample * 2]
    L.append(f"每分册固定抽首批 + 末批逐词过（共 {len(data['chapters']) * 2} 批），"
             f"再定点核查线索最集中的 {len(worst)} 批：")
    L.append("")
    L.append("| 批次 | 分册 | 词条 | 线索 | 主要是 |")
    L.append("|---|---|---:|---:|---|")
    for b in worst:
        top = "、".join(k for k, _ in b["leads"].most_common(2)) or "—"
        L.append(f"| {b['batch_id']} | {b['chapter']} | {b['n']} | {b['lead_total']} | {top} |")
    if not worst:
        L.append("| —（全册无线索命中，按固定抽检即可） | | | | |")
    L.append("")
    L.append("另外必须人判、机器完全查不出的三类，只能靠抽检覆盖，本包无法量化：")
    L.append("")
    L.append("1. **中文释义是否准确**（尤其多义词的义项切分与标注的词性）；")
    L.append("2. **释义/例句是否超纲**（本档词汇表之外用词，小学档最敏感）；")
    L.append("3. **知识点归属是否合理**（分册/主题 tag、confusion 是否真易混而非长得像）。")
    L.append("")
    L.append("## 5 用户确认后的落章与入库命令（本脚本不执行）")
    L.append("")
    L.append("```bash")
    L.append("# 1) 文件头 状态: review_pending → approved 并填确认时间（需逐册人工点头）")
    L.append("# 2) 落内容哈希")
    L.append(f"python3 backend/scripts/extract_approved_vocab.py \\")
    L.append(f"    docs/vocab-series/02-books/{book}/03-content --stamp-hash")
    L.append("# 3) 抽取入库工件到 04-import/")
    L.append(f"python3 backend/scripts/extract_approved_vocab.py \\")
    L.append(f"    docs/vocab-series/02-books/{book}/03-content")
    L.append("# 4) 只读预演（逐批出 05-qa/<batch>-dry-run.md，不写库）")
    L.append(f"python3 backend/scripts/import_vocab_series.py --batch-id {book}-<ch>-b01 \\")
    L.append(f"    --version v0.1 --confirm docs/vocab-series/02-books/{book}/05-qa/<batch>-confirm.md")
    L.append("# 5) 授权写入（draft），整册验收后再 --publish")
    L.append(f"python3 backend/scripts/import_vocab_series.py --apply --batch-id <batch> \\")
    L.append(f"    --version v0.1 --confirm <confirm.md> [--publish]")
    L.append("```")
    L.append("")
    L.append(f"> 唯一键核实：`vocab_entries` 上是 `UNIQUE (chapter_id, source_ref)`，"
             "normalized_word 只有普通索引 → 同归一键不同面形式（checkout / check out）"
             "分册不同时两条都能入库、不会被静默丢弃；查询侧串条已由 "
             "`app/core/word_text.pick_entry` 处理（面形式优先）。")
    return "\n".join(L) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Gate 4 集中复审包生成（只读）")
    ap.add_argument("--book", default="all", help="primary|junior|ket|pet|senior|all")
    ap.add_argument("--sample", type=int, default=3, help="定点核查批次数系数（默认 3）")
    args = ap.parse_args()
    books = BOOKS if args.book == "all" else [args.book]
    for book in books:
        data = chapter_rows(book, args.sample)
        out = ROOT.parent / "01-master" / f"gate4-{book}.md"
        out.write_text(render(book, data, args.sample), encoding="utf-8")
        leads = sum(data["lead_hits"].values())
        print(f"{book}: 批 {len(data['per_batch'])} · 词 {data['words']} · "
              f"线索 {leads} → {out.relative_to(ROOT.parent.parent)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
