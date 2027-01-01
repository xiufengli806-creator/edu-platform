"""
阿里云 TTS 候选模型 A/B 实测（选型用，不涉及任何业务改动）

对每个 模型×音色 组合，用同一批真实平台文案合成，记录：
  - 是否成功（顺带复核历史结论：CosyVoice 因密钥类型 401 不可用）
  - 墙钟耗时（本地→云端整段往返，即用户可感知的"点了等多久出声"）
  - 音频时长 → RTF（耗时/音频时长，>1 就意味着听一段要等更久）
  - 字节数（推算存储与流量）
样例音频输出到 tmp/tts_abtest/，并生成 abtest.html 供逐条试听。

用法（backend 目录下）：
  .venv/bin/python scripts/tts_abtest.py            # 全量
  .venv/bin/python scripts/tts_abtest.py --only cosyvoice-v2,qwen3-tts-flash
"""
import argparse
import asyncio
import base64
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.core.config import settings  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
OUT_DIR = ROOT / "tmp" / "tts_abtest"

# ---- 待测文本：覆盖平台真实五类场景 ----
TEXTS = [
    ("word", "comfortable"),
    ("short_sentence", "There is a library next to the post office."),
    ("dialogue_line", "Excuse me, could you tell me the way to the cinema?"),
    ("long_paragraph",
     "Hello, I'm Mike. Every Saturday morning I go to the school library with my "
     "sister. We read two stories and then walk home past the flower shop. "
     "Today I want to tell you about our class project: we are making a map of "
     "our town, and we need your help to check the names of the places."),
    ("mixed_zh_en",
     "一般现在时表示经常发生的动作或状态，比如 I go to school every day. 注意主语是第三人称单数时动词要加 s。"),
]

# ---- 候选：(标签, 引擎, 模型, 音色) ----
CANDIDATES = [
    ("NLS 现行女声", "nls", "nls", "Abby"),
    ("NLS 本轮唯一可用", "nls", "nls", "Cindy"),
    ("CosyVoice v1 当前配置", "cosy", "cosyvoice-v1", "loongstella"),
    ("CosyVoice v2 美式女", "cosy", "cosyvoice-v2", "loongabby_v2"),
    ("CosyVoice v2 美式男", "cosy", "cosyvoice-v2", "loongandy_v2"),
    ("CosyVoice v2 英式女", "cosy", "cosyvoice-v2", "loongeva_v2"),
    ("CosyVoice v3-flash 少年", "cosy", "cosyvoice-v3-flash", "longwangwang_v3"),
    ("CosyVoice v3-plus 标杆", "cosy", "cosyvoice-v3-plus", "longanhuan"),
    ("Qwen3-TTS 芊悦", "qwen", "qwen3-tts-flash", "Cherry"),
    ("Qwen3-TTS 晨煦", "qwen", "qwen3-tts-flash", "Ethan"),
    ("Qwen3-TTS Jennifer", "qwen", "qwen3-tts-flash", "Jennifer"),
    ("Sambert 英文男", "sambert", "sambert-brian-v1", "brian"),
    # 第二轮补测：官方当前首选的 Qwen-Audio-3.0 系列（含精品英文音色与儿童音色）
    ("Audio3.0-flash 英音女", "qwen", "qwen-audio-3.0-tts-flash", "loongmary"),
    ("Audio3.0-flash 美音男", "qwen", "qwen-audio-3.0-tts-flash", "loongjohn"),
    ("Audio3.0-flash 男童", "qwen", "qwen-audio-3.0-tts-flash", "longjielidou_v3.6"),
    ("Audio3.0-flash 女童", "qwen", "qwen-audio-3.0-tts-flash", "longpaopao_v3.6"),
    ("Audio3.0-plus 女声", "qwen", "qwen-audio-3.0-tts-plus", "longanlingxin"),
    ("v3-flash 英音女", "cosy", "cosyvoice-v3-flash", "loongmary"),
    ("v3-plus 中英男", "cosy", "cosyvoice-v3-plus", "longanyang"),
]


LONG_TXT = (
    "Good morning, everyone. Today we are going to talk about our weekend plan. "
    "On Saturday, I will go to the city library with my cousin by bus, and we will "
    "borrow three books about animals and one book about space. In the afternoon, "
    "we are going to visit the science museum near the post office, because there is "
    "a special show about robots. On Sunday, my parents will take us to the flower "
    "market. My mother likes roses, my father likes sunflowers, and I like tulips "
    "because they look like little cups. After lunch, we will water the plants on "
    "the balcony and feed the little fish in the glass bowl. It is a busy weekend, "
    "but we are all looking forward to it. What about you? Can you tell me what you "
    "will do this weekend? Please write three sentences and share them with us."
)


def load_key_candidates():
    """本地/服务器可能存在不同密钥口径，按可用性依次尝试"""
    keys = []
    for v in (settings.DASHSCOPE_API_KEY, settings.AI_API_KEY):
        v = (v or "").strip().strip('"').strip("'")
        if v and v not in keys:
            keys.append(v)
    return keys


def probe_ffprobe(path: Path):
    """用 ffprobe 拿音频时长；失败返回 None"""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "quiet", "-show_entries", "format=duration", "-of", "json", str(path)],
            capture_output=True, text=True, timeout=20,
        )
        return float(json.loads(r.stdout)["format"]["duration"])
    except Exception:
        return None


def to_mp3(src: Path) -> Path:
    """统一转 mp3，方便一个页面里逐个试听"""
    dst = src.with_suffix(".mp3")
    if src.suffix == ".mp3":
        return src
    try:
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-codec:a", "libmp3lame", "-b:a", "64k", str(dst)],
                       capture_output=True, timeout=60, check=True)
        src.unlink(missing_ok=True)
        return dst
    except Exception:
        return src


async def call_nls(text: str, voice: str) -> bytes:
    from app.api.routers.speech import _nls_tts_synthesize
    return await _nls_tts_synthesize(text, voice)


def call_cosy(text: str, model: str, voice: str, api_key: str, rate: float = 1.0) -> bytes:
    import dashscope
    from dashscope.audio.tts_v2 import AudioFormat, SpeechSynthesizer
    dashscope.api_key = api_key
    fmt = getattr(AudioFormat, "MP3_22050HZ_MONO_256KBPS", None) or AudioFormat.DEFAULT
    syn = SpeechSynthesizer(model=model, voice=voice, format=fmt, speech_rate=rate)
    audio = syn.call(text, timeout_millis=60000)
    if not audio:
        raise RuntimeError(f"未返回音频（last_request_id={syn.last_request_id}）")
    return audio


def call_qwen(text: str, model: str, voice: str, api_key: str) -> bytes:
    from dashscope.audio import qwen_tts
    resp = qwen_tts.SpeechSynthesizer.call(model=model, text=text, voice=voice, api_key=api_key)
    if getattr(resp, "status_code", 500) != 200:
        raise RuntimeError(f"HTTP {resp.status_code}: {getattr(resp, 'message', '')[:160]}")
    out = resp.output or {}
    audio = out.get("audio") or {}
    if isinstance(audio, dict):
        data, url = audio.get("data"), audio.get("url")
    else:
        data, url = getattr(audio, "data", None), getattr(audio, "url", None)
    if data:
        return base64.b64decode(data) if isinstance(data, str) else data
    if url:
        with urllib.request.urlopen(url, timeout=60) as f:
            return f.read()
    raise RuntimeError("响应中没有音频数据")


def call_sambert(text: str, model: str, api_key: str) -> bytes:
    from dashscope.audio import tts
    import dashscope
    dashscope.api_key = api_key
    res = tts.SpeechSynthesizer.call(model=model, text=text)
    audio = getattr(res, "audio_data", None) or getattr(res, "content", None)
    if not audio:
        raise RuntimeError(f"未返回音频: {str(res)[:160]}")
    return audio


async def run_one(label, engine, model, voice, texts, keys):
    recs = []
    for kind, text in texts:
        slug = hashlib.md5(f"{model}|{voice}|{kind}".encode()).hexdigest()[:8]
        out = OUT_DIR / f"{slug}.bin"
        t0 = time.perf_counter()
        last_err = ""
        ok = False
        for api_key in keys:
            try:
                if engine == "nls":
                    audio = await call_nls(text, voice)
                elif engine == "cosy":
                    audio = await asyncio.to_thread(call_cosy, text, model, voice, api_key)
                elif engine == "qwen":
                    audio = await asyncio.to_thread(call_qwen, text, model, voice, api_key)
                else:
                    audio = await asyncio.to_thread(call_sambert, text, model, api_key)
                out.write_bytes(audio)
                mp3 = to_mp3(out)
                if mp3.suffix != ".mp3":
                    mp3 = mp3.with_suffix(".mp3")
                dur = probe_ffprobe(mp3)
                ms = (time.perf_counter() - t0) * 1000
                recs.append({
                    "label": label, "engine": engine, "model": model, "voice": voice, "kind": kind,
                    "chars": len(text), "ms": round(ms), "bytes": mp3.stat().st_size,
                    "duration_s": round(dur, 2) if dur else None,
                    "rtf": round(ms / 1000 / dur, 2) if dur else None,
                    "file": str(mp3.relative_to(ROOT)), "status": "ok",
                })
                ok = True
                break
            except Exception as exc:
                last_err = f"{type(exc).__name__}: {exc}"[:200]
        if not ok:
            recs.append({"label": label, "engine": engine, "model": model, "voice": voice,
                         "kind": kind, "chars": len(text), "status": "failed", "error": last_err,
                         "ms": round((time.perf_counter() - t0) * 1000)})
        last = recs[-1]
        if last["status"] == "ok":
            detail = f"{last['bytes']/1024:5.1f}KB {last['duration_s']}s RTF{last['rtf']}"
        else:
            detail = last.get("error", "")[:90]
        print(f"  [{label:22s}][{kind:14s}] {last['status']:6s} {last.get('ms', 0):6d}ms {detail}")
    return recs


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="", help="逗号分隔的引擎过滤：nls,cosy,qwen,sambert")
    ap.add_argument("--labels", default="", help="逗号分隔的标签子串过滤（只跑匹配的组合）")
    ap.add_argument("--longtext", action="store_true", help="额外测超长文本（看单次输入上限）")
    args = ap.parse_args()
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    labels = [x.strip() for x in args.labels.split(",") if x.strip()]

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    keys = load_key_candidates()
    print(f"密钥候选 {len(keys)} 个（按前缀）: " + ", ".join(k[:6] + "…" for k in keys))
    print(f"NLS 凭证: appkey={'有' if settings.NLS_APP_KEY else '无'} accessKey={'有' if settings.ALIYUN_ACCESS_KEY_ID else '无'}\n")

    cands = [c for c in CANDIDATES if not only or c[1] in only]
    if labels:
        cands = [c for c in cands if any(l in c[0] for l in labels)]
    texts = list(TEXTS)
    if args.longtext:
        texts = [("xlong_%dchars" % len(LONG_TXT), LONG_TXT)]
    all_recs = []
    for label, engine, model, voice in cands:
        print(f"=== {label}  ({engine} / {model} / {voice}) ===")
        all_recs += await run_one(label, engine, model, voice, texts, keys if engine != "nls" else [""])
        print()

    ok = [r for r in all_recs if r["status"] == "ok"]
    print("=== 汇总（按引擎×文本类型）===")
    kinds = [k for k, _ in texts]
    print(f"{'组合':30s} " + " ".join(f"{k[:12]:>12s}" for k in kinds))
    combos = {}
    for r in ok:
        combos.setdefault((r["label"]), {}).setdefault(r["kind"], r)
    for label, d in combos.items():
        cells = []
        for k in kinds:
            rr = d.get(k)
            cells.append(f"{rr['ms']}ms/{rr['rtf']}" if rr else "-")
        print(f"{label:30s} " + " ".join(f"{c:>12s}" for c in cells))
    fails = [r for r in all_recs if r["status"] != "ok"]
    if fails:
        print(f"\n失败 {len(fails)} 条，去重后的错误：")
        seen = set()
        for r in fails:
            e = (r["model"] + "|" + r["voice"] + " → " + r.get("error", ""))[:170]
            if e not in seen:
                seen.add(e)
                print("  ✗", e)

    jsonl = ROOT / "tmp" / "tts_abtest.jsonl"
    merged = {}
    if jsonl.exists():
        for ln in jsonl.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(ln)
                merged[(r["model"], r["voice"], r["kind"])] = r
            except Exception:
                pass
    for r in all_recs:
        merged[(r["model"], r["voice"], r["kind"])] = r
    jsonl.write_text("\n".join(json.dumps(v, ensure_ascii=False) for v in merged.values()) + "\n", encoding="utf-8")
    all_recs = list(merged.values())

    # 试听页
    rows = []
    for r in sorted(all_recs, key=lambda x: (x["label"], x["kind"])):
        if r["status"] != "ok":
            continue
        rows.append(
            f"<tr><td>{r['label']}</td><td>{r['kind']}</td><td>{r['chars']}</td>"
            f"<td>{r['ms']}</td><td>{r['duration_s']}</td><td>{r['rtf']}</td>"
            f"<td>{r['bytes']/1024:.1f}</td><td><audio controls preload='none' src='{r['file']}'></audio></td></tr>")
    html = ("<!doctype html><meta charset='utf-8'><title>TTS 选型试听</title>"
            "<style>body{font-family:-apple-system;padding:24px;max-width:1200px;margin:auto}"
            "table{border-collapse:collapse;width:100%}td,th{border:1px solid #ddd;padding:6px 8px;font-size:13px}"
            "th{background:#f5f5f5}audio{width:260px}</style>"
            "<h2>阿里云 TTS 候选实测试听（ms=端到端耗时，RTF=耗时/音频时长）</h2>"
            "<table><tr><th>组合</th><th>文本类型</th><th>字符</th><th>ms</th><th>音频秒</th><th>RTF</th><th>KB</th><th>试听</th></tr>"
            + "".join(rows) + "</table>")
    (OUT_DIR / "abtest.html").write_text(html, encoding="utf-8")
    print(f"\n试听页: {OUT_DIR / 'abtest.html'}")


if __name__ == "__main__":
    asyncio.run(main())
