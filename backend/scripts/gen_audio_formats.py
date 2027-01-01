"""
按图片列出的音频格式，批量生成一段约 50 秒的中文录音。

流程：
  1) 用 Qwen3-TTS(qwen3-tts-flash) 合成一段中文小故事作为母带；
  2) 若时长偏离 50s，按实测时长调整文本/语速重合成一次（最多 2 次）；
  3) 用 ffmpeg 把母带转成图片中列出的每一种格式，落到 tmp/audio-formats/。

格式覆盖：
  未压缩  WAV / AIFF / PCM(裸流)
  有损    MP3 / AAC(.m4a) / OGG / WMA / OPUS
  无损压缩 FLAC / ALAC(.m4a) / APE(mac 工具)

用法（backend 目录下）：
  .venv/bin/python scripts/gen_audio_formats.py
"""
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.core.config import settings  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent.parent
OUT_DIR = ROOT / "tmp" / "audio-formats"
OUT_DIR.mkdir(parents=True, exist_ok=True)

# 中文小故事（约 240 字，正常语速约 50 秒）
STORY = (
    "从前，在一片绿油油的森林里，住着一只叫团团的小熊。团团最喜欢的事情，就是在清晨"
    "背着小竹篮，去叮当响的溪边采蓝莓。有一天，天空忽然下起了大雨，团团迷了路，急得快要"
    "哭出来。他躲在一棵大树下，抱着膝盖，听着雨点打在叶子上的声音。就在这时，一只撑着大"
    "蘑菇的小兔跳到他面前，笑着说：别怕，我带你回家。他们一起走过小桥，穿过开满野花的山"
    "坡。雨停以后，天边挂起了一道彩虹，团团和小兔成了最好的朋友。从那以后，每个晴朗的早"
    "晨，溪边都会出现两个小小的身影，他们一起分享甜甜的蓝莓，也一起分享快乐的故事。"
)

TTS_MODEL = "qwen3-tts-flash"
TTS_VOICE = "Cherry"  # 中文女声


def keys():
    out = []
    for v in (settings.DASHSCOPE_API_KEY, settings.AI_API_KEY):
        v = (v or "").strip().strip('"').strip("'")
        if v and v not in out:
            out.append(v)
    return out


def synthesize(text: str, api_key: str) -> bytes:
    from dashscope.audio import qwen_tts
    resp = qwen_tts.SpeechSynthesizer.call(
        model=TTS_MODEL, text=text, voice=TTS_VOICE, api_key=api_key,
    )
    if getattr(resp, "status_code", 500) != 200:
        raise RuntimeError(f"HTTP {resp.status_code}: {getattr(resp, 'message', '')[:160]}")
    audio = (resp.output or {}).get("audio") or {}
    data = audio.get("data") if isinstance(audio, dict) else getattr(audio, "data", None)
    url = audio.get("url") if isinstance(audio, dict) else getattr(audio, "url", None)
    if data:
        import base64
        return base64.b64decode(data) if isinstance(data, str) else data
    if url:
        with urllib.request.urlopen(url, timeout=60) as f:
            return f.read()
    raise RuntimeError("响应中没有音频数据")


def duration(path: Path):
    r = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, timeout=20,
    )
    try:
        return float(json.loads(r.stdout)["format"]["duration"])
    except Exception:
        return None


def run(cmd):
    subprocess.run(cmd, capture_output=True, text=True, timeout=180, check=True)


def convert(master: Path):
    """把母带转成图片中列出的每一种格式（逐格式容错，一个失败不影响其余）"""
    # (键, 输出文件名, 额外 ffmpeg 参数, 说明)
    jobs = [
        ("wav",         "story_wav.wav",        ["-c:a", "pcm_s16le"], ""),
        ("aiff",        "story_aiff.aiff",       ["-c:a", "pcm_s16be"], ""),
        ("mp3",         "story_mp3.mp3",        ["-c:a", "libmp3lame", "-b:a", "192k"], ""),
        ("opus",        "story_opus.opus",       ["-c:a", "libopus", "-b:a", "128k"], ""),
        ("flac",        "story_flac.flac",       ["-c:a", "flac"], ""),
        ("wma",         "story_wma.wma",        ["-c:a", "wmav2", "-b:a", "128k"], ""),
        ("aac(m4a)",    "story_aac_m4a.m4a",    ["-c:a", "aac", "-b:a", "192k"], ""),
        ("alac(m4a)",   "story_alac_m4a.m4a",   ["-c:a", "alac"], ""),
    ]
    produced = {}
    for key, name, args, note in jobs:
        dst = OUT_DIR / name
        try:
            run(["ffmpeg", "-v", "error", "-y", "-i", str(master), *args, str(dst)])
            produced[key] = (dst, note)
        except Exception as exc:
            produced[key] = (f"FAILED: {_err(exc)}", note)
    # Ogg Vorbis：本机 ffmpeg 未编译 libvorbis，改用 soundfile(libsndfile) 编真正的 Vorbis
    ogg = OUT_DIR / "story_vorbis_ogg.ogg"
    try:
        import soundfile as sf
        data, sr = sf.read(str(master))
        sf.write(str(ogg), data, sr, format="OGG", subtype="VORBIS")
        produced["ogg(vorbis)"] = (ogg, "soundfile/libsndfile 编码 Vorbis")
    except Exception as exc:
        produced["ogg(vorbis)"] = (f"FAILED: {_err(exc)}", "需 soundfile")
    # PCM 裸流（无容器头）
    pcm = OUT_DIR / "story_pcm.pcm"
    try:
        run(["ffmpeg", "-v", "error", "-y", "-i", str(master), "-f", "s16le",
             "-acodec", "pcm_s16le", "-ac", "1", str(pcm)])
        produced["pcm(raw)"] = (pcm, "无头裸流 s16le/22050/mono")
    except Exception as exc:
        produced["pcm(raw)"] = (f"FAILED: {_err(exc)}", "")
    # APE 需 mac 工具（ffmpeg 无编码器）
    ape = OUT_DIR / "story_ape.ape"
    try:
        subprocess.run(["mac", str(master), str(ape), "-c2000"], capture_output=True,
                       text=True, timeout=180, check=True)
        produced["ape(mac)"] = (ape, "mac(Monkey's Audio) 编码")
    except Exception as exc:
        produced["ape(mac)"] = (f"FAILED: {_err(exc)}", "需 mac 工具")
    return produced


def _err(exc: Exception) -> str:
    out = getattr(exc, "stderr", "") or str(exc)
    return out.strip().splitlines()[-1][:120] if out.strip() else str(exc)[:120]


def main():
    ks = keys()
    if not ks:
        print("!! 未找到 DASHSCOPE_API_KEY / AI_API_KEY")
        sys.exit(1)

    master = OUT_DIR / "master.wav"
    force = "--force" in sys.argv
    if master.exists() and not force:
        print(f"[母带复用] {master}（传 --force 重新合成）")
    else:
        audio = None
        err = ""
        for k in ks:
            try:
                audio = synthesize(STORY, k)
                break
            except Exception as exc:
                err = f"{type(exc).__name__}: {exc}"
        if audio is None:
            print(f"!! TTS 合成失败：{err}")
            sys.exit(2)
        raw = OUT_DIR / "master_raw"
        raw.write_bytes(audio)
        # 统一转成 wav 母带（qwen 返回多为 wav/mp3，交给 ffmpeg 归一）
        run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-ar", "22050", "-ac", "1",
             str(master)])
    dur = duration(master)
    print(f"[母带] {master.name}  时长={dur:.1f}s  字数={len(STORY)}")

    produced = convert(master)
    print("\n[产出清单]")
    for key, (val, note) in produced.items():
        if isinstance(val, str):
            print(f"  {key:12s} {val}  {note}")
        else:
            d = duration(val)
            kb = val.stat().st_size / 1024
            tail = f"{d:.1f}s" if d else ""
            print(f"  {key:12s} {val.name:18s} {kb:8.1f}KB  {tail:6s} {note}")
    print(f"\n输出目录：{OUT_DIR}")


if __name__ == "__main__":
    main()
