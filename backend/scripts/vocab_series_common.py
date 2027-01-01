"""
词书内容资产公共解析工具

被 validate_vocab_content.py / extract_approved_vocab.py / import_vocab_series.py 共用。
职责：读评审稿（Markdown + 文末唯一 json 围栏）、读文件头元信息、算内容哈希、
      读 series-manifest.json。绝不写数据库。
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# 允许脚本被单独运行时引到 app 包
_BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(_BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(_BACKEND_DIR))

# normalize_word 的唯一实现在 app/core/word_text.py（写入与查询共用同一口径），
# 此处重导出，保证旧调用方 `from vocab_series_common import normalize_word` 不变。
from app.core.word_text import normalize_word  # noqa: E402,F401

JSON_FENCE_RE = re.compile(r"```json\s*\n(.*?)\n```", re.S)

# 文件头形如： > 状态: review_pending    > 词书: primary   分册: g1a   批次: primary-g1a-b01
HEADER_STATUS_RE = re.compile(r"^\s*>\s*状态\s*[:：]\s*(\S+)")
HEADER_KEYS = ("词书", "分册", "批次", "来源", "内容版本", "复审", "确认时间", "内容哈希")
# 同一行可能写多个键值（用多个空格分隔），因此用后视切段
HEADER_KV_RE = re.compile(
    r"(" + "|".join(HEADER_KEYS) + r")\s*[:：]\s*(.*?)(?=\s{2,}(?:" + "|".join(HEADER_KEYS) + r")\s*[:：]|$)",
    re.M,
)

ENTRY_REQUIRED = ("word", "type", "meaning", "phonetic", "chapter_code", "sort_order", "source_ref")
ENTRY_TYPES = ("word", "phrase", "sentence")
ENTRY_ALLOWED_KEYS = {
    "word", "type", "meaning", "phonetic", "chapter_code", "sort_order", "source_ref",
    "source_name", "source_version", "content_version", "batch_id", "approved_at", "content_hash",
    "phonics", "pos_info", "phrases", "sentences", "example", "word_family", "confusion_pairs",
    "word_parts", "memory_tip", "difficulty", "tags", "canonical_key", "review_note",
}

PLACEHOLDERS = ("TODO", "todo", "xxx", "XXX", "暂无", "待补", "占位", "...")

# 每本书的例句词数上限（内容档位口径，见 00-standards/content-contract.md §4）
SENTENCE_WORD_LIMIT = {
    "primary": 7,
    "junior": 12,
    "senior": 18,
    "ket": 16,
    "pet": 20,
}

# 常见真实词缀表：word_parts.parts 落在此表外且不是独立单词时给告警
KNOWN_AFFIXES = {
    "-er", "-or", "-ist", "-ness", "-ment", "-tion", "-sion", "-ful", "-less", "-y",
    "-ly", "-ing", "-ed", "-s", "-es", "-en", "un-", "re-", "dis-", "mis-", "pre-",
    "-able", "-ible", "-al", "-ive", "-ous", "-ity", "in-", "im-", "non-", "sub-",
    "super-", "inter-", "trans-", "mis", "over-", "-teen", "-ty",
}


def content_hash(payload: str) -> str:
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


@dataclass
class ReviewDoc:
    """一份评审稿（03-content/*.md）"""
    path: Path
    status: str = "draft"
    series_key: str = ""
    chapter_code: str = ""
    batch_id: str = ""
    source_name: str = ""
    source_version: str = ""
    content_version: str = ""
    approved_at: str = ""
    declared_hash: str = ""
    entries: List[Dict] = field(default_factory=list)
    json_block: str = ""
    body: str = ""

    @property
    def json_sha256(self) -> str:
        return content_hash(self.json_block)


def parse_review_doc(path: Path) -> Tuple[Optional[ReviewDoc], List[str]]:
    """解析评审稿。返回 (doc, 结构性错误列表)。

    结构性错误一律视为最高级问题，调用方按 P0 处理。
    """
    errors: List[str] = []
    doc = ReviewDoc(path=path)
    try:
        doc.body = path.read_text(encoding="utf-8")
    except OSError as exc:  # pragma: no cover
        return None, [f"读取失败：{exc}"]

    fences = JSON_FENCE_RE.findall(doc.body)
    if not fences:
        errors.append("未找到 ```json 围栏（文末必须有且仅有一个机读数据块）")
        return doc, errors
    if len(fences) > 1:
        errors.append(f"发现 {len(fences)} 个 ```json 围栏，只允许文末唯一机读块")
        return doc, errors
    doc.json_block = fences[0].strip()
    try:
        data = json.loads(doc.json_block)
    except json.JSONDecodeError as exc:
        errors.append(f"JSON 解析失败：{exc.msg}（行 {exc.lineno}）——常见原因是字符串内使用了半角双引号")
        return doc, errors
    if not isinstance(data, list) or not data:
        errors.append("JSON 根节点必须是非空数组")
        return doc, errors
    doc.entries = data

    head_lines = doc.body.splitlines()[:20]
    for line in head_lines:
        m = HEADER_STATUS_RE.match(line)
        if m:
            doc.status = m.group(1).strip().lower()
            break
    header_text = "\n".join(head_lines)
    for key, val_raw in HEADER_KV_RE.findall(header_text):
        val = val_raw.strip()
        if key == "词书":
            doc.series_key = _first_token(val)
        elif key == "分册":
            doc.chapter_code = _first_token(val)
        elif key == "批次":
            doc.batch_id = _first_token(val)
        elif key == "来源":
            # 来源名取到版本号为止（保留括号里的来源说明），尾部文件/区间定位不入库
            mv = re.search(r"v[\w.\-]+", val)
            doc.source_version = mv.group(0) if mv else ""
            doc.source_name = (val[: mv.start()] if mv else val).strip().rstrip("（(")
        elif key == "内容版本":
            doc.content_version = _first_token(val)
        elif key == "确认时间":
            mm = re.search(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2})?", val)
            doc.approved_at = mm.group(0) if mm else ""
        elif key == "内容哈希":
            mm = re.search(r"[0-9a-f]{64}", val)
            doc.declared_hash = mm.group(0) if mm else ""
    return doc, errors


def _first_token(val: str) -> str:
    # 允许点号：内容版本 v0.1 这类值不能在半路截断
    m = re.match(r"([\w.\-]+)", val.strip())
    return m.group(1) if m else ""


def find_manifest(doc_path: Path) -> Optional[Dict]:
    """从 03-content/<file>.md 反查同书 02-plan/series-manifest.json"""
    for parent in doc_path.parents:
        cand = parent / "02-plan" / "series-manifest.json"
        if cand.exists():
            try:
                return json.loads(cand.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return None
    return None


def manifest_chapter(manifest: Optional[Dict], chapter_code: str) -> Optional[Dict]:
    if not manifest:
        return None
    for ch in manifest.get("chapters", []):
        if ch.get("code") == chapter_code:
            return ch
    return None


def manifest_batch(manifest: Optional[Dict], chapter_code: str, batch_id: str) -> Optional[Dict]:
    ch = manifest_chapter(manifest, chapter_code)
    if not ch:
        return None
    for b in ch.get("batches", []):
        if b.get("id") == batch_id:
            return b
    return None


def load_json_entries(path: Path) -> Tuple[Optional[List[Dict]], List[str]]:
    """直接读 04-import/*.json 工件"""
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as exc:  # pragma: no cover
        return None, [f"读取失败：{exc}"]
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError as exc:
        return None, [f"JSON 解析失败：{exc.msg}"]
    if isinstance(payload, dict):
        entries = payload.get("entries")
        if not isinstance(entries, list):
            return None, ["工件根节点为对象时必须含 entries 数组"]
        return entries, []
    if isinstance(payload, list):
        return payload, []
    return None, ["根节点必须是数组或含 entries 的对象"]


def edit_distance(a: str, b: str) -> int:
    if a == b:
        return 0
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def looks_like_chinese_transliteration(text: str) -> bool:
    """检测中文谐音式助记：引号内是 2~6 个汉字，且句中带“音/读作/像…的音”提示"""
    if not text:
        return False
    for m in re.finditer(r"[“\"『「]([\u4e00-\u9fa5]{2,6})[”\"』」]", text):
        seg = text[max(0, m.start() - 12): m.end() + 12]
        if re.search(r"(谐音|读音像|听起来|近似音|读作|谐音记)", seg):
            return True
    return False


def suspicious_word_parts(word: str, parts: List[str]) -> Optional[str]:
    """返回可疑原因；None 表示看起来合理"""
    if not parts or len(parts) < 2:
        return "词缀拆分少于两段"
    base = normalize_word(word)
    joined = "".join(p.strip("-") for p in parts)
    if normalize_word(joined) != base and not any(p.startswith(("-", "un", "re", "dis")) for p in parts):
        return f"拆分片段拼不回原词（{joined} ≠ {word}）"
    for p in parts:
        pl = p.lower()
        if pl.strip("-") in ("a", "e", "i", "o", "u", "s", "es"):
            return f"片段 “{p}” 不像有意义的词根/词缀"
    return None


def is_base_short_word(word: str) -> bool:
    """基础短词：不应被拆词根"""
    w = normalize_word(word)
    return " " not in word and len(w) <= 5 and "/" not in w


IPA_CHARS = "æɑːɒʊəɪʌɔɜˈˌθðʃʒŋæ"


@dataclass
class Findings:
    p0: List[str] = field(default_factory=list)
    p1: List[str] = field(default_factory=list)
    p2: List[str] = field(default_factory=list)
    p3: List[str] = field(default_factory=list)

    def add(self, level: str, msg: str) -> None:
        {"P0": self.p0, "P1": self.p1, "P2": self.p2, "P3": self.p3}[level].append(msg)

    @property
    def blocking(self) -> bool:
        return bool(self.p0 or self.p1)

    def counts(self) -> Dict[str, int]:
        return {"P0": len(self.p0), "P1": len(self.p1), "P2": len(self.p2), "P3": len(self.p3)}


def validate_entry(entry: Dict, idx: int, doc: ReviewDoc, findings: Findings) -> None:
    """单条词条的结构与内容规则校验（等价于 vocab-entry.schema.json 的手写实现）"""
    label = f"第 {idx + 1} 条 {entry.get('word', '?')!r}"

    if not isinstance(entry, dict):
        findings.add("P0", f"{label}：不是对象")
        return

    for k in ENTRY_REQUIRED:
        if k not in entry or entry[k] in (None, ""):
            findings.add("P1" if k != "sort_order" else "P0", f"{label}：必填字段 {k} 缺失")

    extra = set(entry) - ENTRY_ALLOWED_KEYS
    if extra:
        findings.add("P1", f"{label}：出现契约外字段 {sorted(extra)}")

    word = entry.get("word", "")
    if isinstance(word, str):
        if word != word.strip():
            findings.add("P1", f"{label}：word 首尾有多余空格")
        if re.search(r"[\u0000-\u0008\u000b\u000c\u000e-\u001f]", word):
            findings.add("P0", f"{label}：word 含不可见控制字符")
    else:
        findings.add("P0", f"{label}：word 不是字符串")

    etype = entry.get("type")
    if etype not in ENTRY_TYPES:
        findings.add("P0", f"{label}：type={etype!r} 不在 word/phrase/sentence 内")

    ph = entry.get("phonetic")
    if isinstance(ph, str):
        if not (ph.startswith("/") or "/" in ph):
            findings.add("P1", f"{label}：音标未用 / / 包裹：{ph!r}")
        if ph.strip() in ("/", "//") or len(ph.strip("/ ")) < 2:
            findings.add("P1", f"{label}：音标内容过短或为空")
    elif ph is not None:
        findings.add("P1", f"{label}：phonetic 不是字符串")

    meaning = entry.get("meaning")
    if isinstance(meaning, str) and any(p in meaning for p in PLACEHOLDERS):
        findings.add("P1", f"{label}：释义疑似占位：{meaning!r}")

    so = entry.get("sort_order")
    if not isinstance(so, int) or isinstance(so, bool):
        findings.add("P0", f"{label}：sort_order 不是整数")
    elif so < 1:
        findings.add("P0", f"{label}：sort_order 必须从 1 开始")

    ch = entry.get("chapter_code")
    if ch and doc.chapter_code and ch != doc.chapter_code:
        findings.add("P0", f"{label}：chapter_code={ch} 与文件头分册={doc.chapter_code} 不一致")

    sr = entry.get("source_ref")
    if isinstance(sr, str) and sr.count(":") != 2:
        findings.add("P1", f"{label}：source_ref 格式应为 <来源缩写>:<册>:<序号>，当前 {sr!r}")

    # 富字段结构
    phonics = entry.get("phonics")
    if phonics is not None:
        if not isinstance(phonics, dict):
            findings.add("P1", f"{label}：phonics 应为对象或 null")
        else:
            for step_i, step in enumerate(phonics.get("decode_steps") or []):
                if not isinstance(step, dict) or "letters" not in step or "sound" not in step:
                    findings.add("P1", f"{label}：phonics.decode_steps[{step_i}] 缺 letters/sound")
            if phonics.get("syllable_type") is not None and not isinstance(phonics.get("syllable_type"), str):
                findings.add("P2", f"{label}：syllable_type 应为字符串或 null")

    for key in ("pos_info", "phrases", "sentences", "tags"):
        val = entry.get(key)
        if val is not None and not isinstance(val, list):
            findings.add("P1", f"{label}：{key} 应为数组（无内容用 []）")
    if entry.get("confusion_pairs") is not None and not isinstance(entry.get("confusion_pairs"), (list, type(None))):
        findings.add("P1", f"{label}：confusion_pairs 应为数组或 null")

    # 形态必须与契约一致（2026-10-23 词汇收口：pet 有 136 条把 word_family 写成
    # 位置数组 [core, members, note]，结构校验当时不查，validate 一路全绿，
    # 直到入库前核对前端口径才暴露——前端只认 {core, members, note}，形状不符
    # 就是整块空白，所以这里按 P1 拦死）
    fam = entry.get("word_family")
    if fam is not None and not isinstance(fam, dict):
        findings.add("P1", f"{label}：word_family 应为 {{core, members, note}} 对象或 null，现为 {type(fam).__name__}")
    elif isinstance(fam, dict) and not set(fam) <= {"core", "members", "note"}:
        findings.add("P1", f"{label}：word_family 字段越界：{sorted(fam)}（契约只允许 core/members/note）")
    elif isinstance(fam, dict) and fam.get("members") is not None and not isinstance(fam["members"], list):
        findings.add("P1", f"{label}：word_family.members 应为数组")

    for i, ph_item in enumerate(entry.get("phrases") or []):
        if isinstance(ph_item, dict) and not ph_item.get("phrase"):
            findings.add("P1", f"{label}：phrases[{i}] 缺 phrase")
    for i, s in enumerate(entry.get("sentences") or []):
        if isinstance(s, dict):
            if not s.get("en") or not s.get("zh"):
                findings.add("P1", f"{label}：sentences[{i}] 需同时有 en 与 zh")
            else:
                limit = SENTENCE_WORD_LIMIT.get(doc.series_key or book_key_from_path(doc.path))
                if limit and etype != "sentence":
                    n = len([w for w in re.split(r"\s+", s["en"].strip()) if w])
                    if n > limit:
                        findings.add("P2", f"{label}：例句 {n} 词，超出 {doc.series_key or ''} 档位建议上限 {limit} 词")
                if any(p in s["en"] for p in PLACEHOLDERS):
                    findings.add("P1", f"{label}：英文例句疑似占位")

    wp = entry.get("word_parts")
    if wp is not None and not isinstance(wp, dict):
        findings.add("P1", f"{label}：word_parts 应为 {{parts, explain}} 对象或 null，现为 {type(wp).__name__}")
    if isinstance(wp, dict):
        if not set(wp) <= {"parts", "explain"}:
            findings.add("P1", f"{label}：word_parts 字段越界：{sorted(wp)}（契约只允许 parts/explain）")
        reason = suspicious_word_parts(word or "", wp.get("parts") or [])
        if reason:
            findings.add("P2", f"{label}：word_parts 存疑（{reason}），需人工复审")
        elif is_base_short_word(word or ""):
            findings.add("P2", f"{label}：基础短词给了 word_parts，需人工确认是否真实词缀")

    tip = entry.get("memory_tip")
    if isinstance(tip, str) and looks_like_chinese_transliteration(tip):
        findings.add("P1", f"{label}：memory_tip 疑似中文谐音助记，契约禁止")

    for i, cp in enumerate(entry.get("confusion_pairs") or []):
        if not isinstance(cp, dict) or not cp.get("word"):
            findings.add("P1", f"{label}：confusion_pairs[{i}] 缺 word")
            continue
        cw = cp["word"]
        if edit_distance(normalize_word(word or ""), normalize_word(cw)) > 3:
            findings.add("P2", f"{label}：易混词 {cw!r} 与原词拼写/发音相似度不足，需人工确认")
        if not cp.get("difference"):
            findings.add("P2", f"{label}：confusion_pairs[{i}] 缺 difference 说明")


def book_key_from_path(path: Path) -> str:
    """从 02-books/<book>/... 反推词书 key"""
    parts = path.parts
    for i, p in enumerate(parts):
        if p == "02-books" and i + 1 < len(parts):
            return parts[i + 1]
    return ""


def cross_file_findings(docs: List[ReviewDoc], findings: Findings) -> None:
    """多文件一起校验时的跨批次问题：分册内身份重复、sort_order 重复/断号"""
    seen_identity: Dict[Tuple[str, str, str], List[str]] = {}
    orders: Dict[str, Dict[int, str]] = {}
    for doc in docs:
        for entry in doc.entries:
            if not isinstance(entry, dict):
                continue
            ch = entry.get("chapter_code") or doc.chapter_code
            ident = (ch, normalize_word(entry.get("word", "")), entry.get("type"))
            seen_identity.setdefault(ident, []).append(f"{doc.path.name}#{entry.get('sort_order')}")
            if isinstance(entry.get("sort_order"), int):
                bucket = orders.setdefault(ch, {})
                bucket.setdefault(entry["sort_order"], []).append(ident[1] if isinstance(ident[1], str) else "")
    for ident, where in seen_identity.items():
        if len(where) > 1:
            findings.add("P1", f"分册 {ident[0]} 内词条身份重复（word+type）：{ident[1]} → {where}")
    for ch, bucket in orders.items():
        dup = [n for n, v in bucket.items() if isinstance(v, list) and len(v) > 1]
        if dup:
            findings.add("P1", f"分册 {ch} 的 sort_order 重复：{sorted(dup)}")
