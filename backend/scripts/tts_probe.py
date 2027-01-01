"""
TTS 批量预生成 · 小样实测（听力原文行 + 英文单词）

目的：在决定全量排期前，先拿到四个真实数据
  1) 音色可用性（NLS 音色会随账号额度失效，历史踩过 418/502，必须实测不能引用旧结论）
  2) 单条合成耗时分布（p50/p90）与成功率
  3) 字节/字符 比 → 外推全量磁盘占用
  4) 缓存命中时的零成本验证（存在即跳过，不再计费）

key 规则与 backend/app/api/routers/speech.py 的 /tts 完全一致（tts::{voice}::{rate}::{text}），
因此本脚本产出的文件 rsync 到服务器后，现有接口直接命中，不需要任何改动。

用法（在 backend 目录下）：
  .venv/bin/python scripts/tts_probe.py --voices          # 只做音色探测
  .venv/bin/python scripts/tts_probe.py --sample           # 音色探测 + 100 条小样
  .venv/bin/python scripts/tts_probe.py --sample --limit 20
"""
import argparse
import asyncio
import hashlib
import json
import os
import random
import re
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.api.routers.speech import _nls_tts_synthesize, TTS_CACHE_DIR  # noqa: E402

# 待探测的 NLS 英文音色名（含历史上确认过的可用/不可用名单，本轮全部重测）
VOICE_CANDIDATES = [
    "Abby", "Beth", "Cally", "Cindy", "Eva",          # 女声
    "Eric", "Brian", "Tomoya",                         # 男声
    "Andra", "Grace", "Holly", "Julia", "Kathy", "Zoe",  # 历史报 502 的，本轮全部重测
]
if os.environ.get("TTS_VOICES"):
    VOICE_CANDIDATES = [v for v in os.environ["TTS_VOICES"].split(",") if v]
PROBE_TEXT = "This is a test sentence for voice availability."


def cache_path(text: str, voice: str, rate: float = 1.0) -> Path:
    """与 speech.py:217 保持逐字一致，否则预热文件命不中"""
    key = hashlib.md5(f"tts::{voice}::{rate}::{text}".encode()).hexdigest()
    return TTS_CACHE_DIR / f"{key}.mp3"


def strip_html(h: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", h or "")).strip()


SPEAKER_RE = re.compile(r"^\s*[A-Za-z][A-Za-z .]{0,14}?[：:]\s*(.*)$")


def collect_words(db_path: Path):
    """英文朗读条目：单词 / 短语 / 句子 三档，供分层抽样"""
    import sqlite3
    buckets = {"word": [], "phrase": [], "sentence": []}
    seen = set()
    db = sqlite3.connect(db_path)
    for sql in (
        "select content_items from knowledge_points where content_items is not null",
        "select content_items from vocab_books where content_items is not null",
    ):
        for (raw,) in db.execute(sql):
            try:
                arr = json.loads(raw or "[]")
            except Exception:
                continue
            if not isinstance(arr, list):
                continue
            for it in arr:
                t = strip_html(it.get("text") or it.get("word") or "")
                if not t or not re.match(r"^[A-Za-z]", t):
                    continue
                k = t.lower()
                if k in seen:
                    continue
                seen.add(k)
                n = len(t.split())
                buckets["word" if n == 1 else "phrase" if n <= 3 else "sentence"].append(t)
    return buckets


def collect_listening_lines(db_path: Path):
    """听力原文拆行、去说话人前缀后去重，按长度分短/长两档"""
    import sqlite3
    short, long_ = [], []
    seen = set()
    for (raw,) in sqlite3.connect(db_path).execute(
        "select content from questions where content like '%audio_text%'"
    ):
        try:
            text = json.loads(raw).get("audio_text") or ""
        except Exception:
            continue
        for ln in text.split("\n"):
            ln = ln.strip()
            if not ln:
                continue
            m = SPEAKER_RE.match(ln)
            body = strip_html(m.group(1) if m else ln)
            if not body or not re.search(r"[A-Za-z]", body):
                continue
            k = body.lower()
            if k in seen or len(body) > 300:  # 300 字以上 /tts 会静默截断，小样不采
                continue
            seen.add(k)
            (short if len(body) <= 40 else long_).append(body)
    return short, long_


async def probe_voices():
    print("\n=== 1) 音色可用性探测 ===")
    ok, bad = [], []
    for v in VOICE_CANDIDATES:
        t0 = time.perf_counter()
        try:
            audio = await _nls_tts_synthesize(PROBE_TEXT, v)
            ms = (time.perf_counter() - t0) * 1000
            ok.append((v, len(audio), round(ms)))
            print(f"  ✓ {v:8s} {len(audio):6d} B  {ms:6.0f} ms")
        except Exception as exc:
            ms = (time.perf_counter() - t0) * 1000
            detail = f"{type(exc).__name__}: {exc}"
            bad.append((v, detail[:120]))
            print(f"  ✗ {v:8s} {ms:6.0f} ms  {detail[:80]}")
        await asyncio.sleep(0.2)
    print(f"可用 {len(ok)} / 不可用 {len(bad)}")
    if bad:
        print("不可用清单:", ", ".join(v for v, _ in bad))
    return ok, bad


async def synthesize(text: str, voice: str, rate: float):
    """返回 (bytes, ms, from_cache)"""
    p = cache_path(text, voice, rate)
    if p.exists():
        return p.stat().st_size, 0.0, True
    t0 = time.perf_counter()
    audio = await _nls_tts_synthesize(text, voice, speech_rate=max(-500, min(500, round(((rate or 1.0) - 1.0) * 100))))
    ms = (time.perf_counter() - t0) * 1000
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(audio)
    return len(audio), ms, False


async def run_sample(voice: str, rate: float, limit: int):
    root = Path(__file__).resolve().parent.parent
    db_path = root / "ai_learning.db"
    words = collect_words(db_path)
    ls_short, ls_long = collect_listening_lines(db_path)
    print("\n=== 2) 样本池 ===")
    print(f"单词去重 {len(words['word'])} | 短语 {len(words['phrase'])} | 句子 {len(words['sentence'])} | 听力短句 {len(ls_short)} | 听力长句 {len(ls_long)}")

    rnd = random.Random(20261007)  # 固定种子，便于复现同一批样本
    n = max(5, limit // 2)
    picks = (
        [("word", t) for t in rnd.sample(words["word"], min(n, len(words["word"])))]
        + [("phrase/sentence", t) for t in rnd.sample(words["phrase"] + words["sentence"], min(n // 2, len(words["phrase"]) + len(words["sentence"])))]
        + [("listening_short", t) for t in rnd.sample(ls_short, min(n, len(ls_short)))]
        + [("listening_long", t) for t in rnd.sample(ls_long, min(n, len(ls_long)))]
    )
    print(f"本轮实测 {len(picks)} 条，音色={voice} 语速={rate}\n")

    TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    before = len(list(TTS_CACHE_DIR.glob("*.mp3")))
    rows = []
    for kind, text in picks:
        try:
            size, ms, cached = await synthesize(text, voice, rate)
            rows.append({"kind": kind, "text": text, "chars": len(text), "bytes": size, "ms": round(ms), "cache_hit": cached, "status": "ok"})
            flag = "cache" if cached else f"{ms:.0f}ms"
            print(f"  [{kind:17s}] {len(text):3d}字 {size:6d}B {flag:>9s}  {text[:46]}")
        except Exception as exc:
            rows.append({"kind": kind, "text": text, "chars": len(text), "status": "failed", "error": str(exc)[:120]})
            print(f"  ✗ {kind} 失败: {str(exc)[:70]}")
        await asyncio.sleep(0.2)

    ok = [r for r in rows if r["status"] == "ok"]
    gen = [r for r in ok if not r["cache_hit"]]
    hit = [r for r in ok if r["cache_hit"]]
    print("\n=== 3) 汇总 ===")
    print(f"成功 {len(ok)}/{len(rows)}  其中新合成 {len(gen)} 命中缓存 {len(hit)}  失败 {len(rows)-len(ok)}")
    if gen:
        ms_list = sorted(r["ms"] for r in gen)
        print(f"合成耗时: avg {statistics.mean(ms_list):.0f}ms  p50 {ms_list[len(ms_list)//2]:.0f}ms  p90 {ms_list[int(len(ms_list)*0.9)]:.0f}ms  max {ms_list[-1]:.0f}ms")
        chars = sum(r["chars"] for r in gen)
        bytez = sum(r["bytes"] for r in gen)
        if chars:
            bps = bytez / chars
            print(f"体积: 共 {bytez/1024:.0f} KB / {chars} 字符 → {bps:.0f} B/字符，平均 {bytez/len(gen)/1024:.1f} KB/条")
            for label, total in (("单词+短语+句 全量 6019", 6019), ("听力行全量 377", 377)):
                print(f"  外推 {label}: 按平均 {bytez/len(gen)/1024:.1f} KB/条 ≈ {total*bytez/len(gen)/1024/1024:.0f} MB")
    after = len(list(TTS_CACHE_DIR.glob("*.mp3")))
    print(f"缓存目录文件数: {before} → {after}")

    out = root.parent / "tmp" / "tts_probe_result.jsonl"
    out.parent.mkdir(exist_ok=True)
    out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    print(f"明细写入: {out}")

    # 命中验证：同一批再跑一遍，应该全部 cache 命中、零耗时、零计费
    if gen:
        print("\n=== 4) 二次运行（应全部命中，不再请求 NLS）===")
        t0 = time.perf_counter()
        hits = 0
        for r in gen[:10]:
            size, ms, cached = await synthesize(r["text"], voice, rate)
            hits += 1 if cached else 0
        print(f"抽 10 条复查: 命中 {hits}/10，总墙钟 {(time.perf_counter()-t0)*1000:.1f} ms（含本地读盘）")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--voices", action="store_true")
    ap.add_argument("--sample", action="store_true")
    ap.add_argument("--limit", type=int, default=100)
    ap.add_argument("--rate", type=float, default=1.0)
    args = ap.parse_args()

    ok, _ = await probe_voices()
    if not ok:
        print("\n没有任何可用音色，停止：不要开始批量生成。")
        return 1
    if args.sample or not args.voices:
        await run_sample(ok[0][0], args.rate, args.limit)
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
