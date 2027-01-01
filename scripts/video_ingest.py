#!/usr/bin/env python3
"""
视频跟读内容入库管线（本地开发工具）

三个阶段（批量跑请用 scripts/video_batch.py，它负责并发与排期）：
  阶段1 转写+校对稿：
    python scripts/video_ingest.py transcribe "<mp4路径>" [--series peppa] [--season 2] [--ep-offset -226]
      -> 选英文音轨（多音轨片源按 language=eng 选，--audio-index 可强制）
      -> 抽音频 -> scp 到服务器 uploads/tmp 得公网URL -> ASR 逐句时间戳
      -> LLM 逐句翻中文 -> 生成 tmp/video_review/<slug>.html(可编辑/合并/拆分/±0.5s) 与 <slug>.draft.json
      -> 人工在校对页编辑后点"导出JSON"，得到 <slug>.reviewed.json

  阶段2 入库：
    python scripts/video_ingest.py apply "<mp4路径>" "<reviewed.json>" [--quality 540p600k]
      -> 转码（默认 540p/600k，体积约为 720p1M 的 62%）+ faststart 到 backend/uploads/videos/<series>/
      -> 截第5秒帧作封面 -> 写 video_courses/episodes/sentences（含 season），ready=1

  阶段3 发布（可选，把本地成片推到服务器）：
    python scripts/video_ingest.py publish "<reviewed.json>"

季号规则：同一 series 下唯一键是 (course_id, season, episode_no)，第二季不会再覆盖第一季。
  季号来源优先级：--season > 文件名（S06E01 / S201 / 4-01）> 父目录“第N季” > 默认 1。

依赖：本机 ffmpeg/ffprobe、可免密 ssh root@60.205.216.41、backend/.venv 的 dashscope+httpx。
API Key 从 backend/.env 读取（AI_API_KEY / DASHSCOPE_API_KEY），不硬编码。
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BACKEND = REPO / "backend"
DB_PATH = BACKEND / "ai_learning.db"
UPLOADS = BACKEND / "uploads"
REVIEW_DIR = REPO / "tmp" / "video_review"

SERVER = "root@60.205.216.41"
PUBLIC_BASE = "http://60.205.216.41"
REMOTE_UPLOADS_TMP = "/opt/edu-platform/backend/uploads/tmp"

# 系列自动识别（按文件名/目录关键词，小写匹配）
SERIES_ALIASES = {
    "wow": ["wow"],
    "peppa": ["peppa", "佩奇"],
    "ghml": ["guess how much", "ghml", "love you"],
    "duggee": ["duggee", "道奇"],
    "penelope": ["penelope", "蓝色小考拉", "小考拉"],
    "junglebeat": ["jungle beat", "junglebeat", "动物王国"],
}
SERIES_DEFAULT_TITLE = {
    "wow": "Wow! English",
    "peppa": "小猪佩奇 Peppa Pig",
    "ghml": "Guess How Much I Love You",
    "duggee": "Hey Duggee 道奇",
    "penelope": "蓝色小考拉 Penelope",
    "junglebeat": "Jungle Beat 动物王国大冒险",
}

# ASR 候选模型（依次尝试）：千问3 文件转写 > paraformer-v2 > sensevoice-v1
ASR_MODELS = ["qwen3-asr-flash-filetrans", "paraformer-v2", "sensevoice-v1"]
# Demucs 人声/伴奏分离模型（首次运行会联网下载权重）
DEMUCS_MODEL = "htdemucs_ft"

# 转码画质档位。实测源（佩奇 S146，1080p 2.16Mbps、313s、89.5MB）90s 切片外推到 5 分钟成片体积：
#   720p1M→38MB(2.35x压缩) 720p600k→24MB(3.7x) 540p600k→24MB(3.7x) 480p400k→17MB(5.3x)
# 默认 540p600k：同码率下 540p 比 720p 更清晰，手机/学习机屏幕上看不出差别，体积再降 ~38%
QUALITY_PRESETS = {
    "720p1M":   {"height": 720, "v_bitrate": "1M",   "a_bitrate": "96k"},
    "720p600k": {"height": 720, "v_bitrate": "600k", "a_bitrate": "64k"},
    "540p600k": {"height": 540, "v_bitrate": "600k", "a_bitrate": "64k"},
    # 540p+400k：实测与 480p400k 体积相同（码率主导），但分辨率更高，批量放量首选
    "540p400k": {"height": 540, "v_bitrate": "400k", "a_bitrate": "64k"},
    "480p400k": {"height": 480, "v_bitrate": "400k", "a_bitrate": "64k"},
}
DEFAULT_QUALITY = "540p600k"
# 音轨优选语言：多音轨片源（如飞屋环游记首轨是上译国语）必须显式选英文轨，否则会拿国配去转写
PREFERRED_AUDIO_LANG = "eng"


# ============ 基础工具 ============

def run(cmd, check=True):
    print("  $", " ".join(str(c) for c in cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if check and r.returncode != 0:
        print(r.stdout)
        print(r.stderr, file=sys.stderr)
        raise SystemExit(f"命令失败: {' '.join(map(str, cmd))}")
    return r


def load_env():
    """从 backend/.env 读取密钥（不覆盖已存在的系统环境变量）"""
    envf = BACKEND / ".env"
    vals = {}
    if envf.exists():
        for line in envf.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"').strip("'")
    ai_key = os.environ.get("AI_API_KEY") or vals.get("AI_API_KEY", "")
    ds_key = os.environ.get("DASHSCOPE_API_KEY") or vals.get("DASHSCOPE_API_KEY") or ai_key
    ai_url = os.environ.get("AI_API_URL") or vals.get("AI_API_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1")
    ai_model = os.environ.get("AI_MODEL") or vals.get("AI_MODEL", "qwen-plus")
    return ai_key, ds_key, ai_url, ai_model


def ffprobe_duration_ms(path):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)])
    return int(float(r.stdout.strip()) * 1000)


def detect_series(mp4: Path):
    # 用完整路径匹配：很多系列名只在父目录里（如 Hey Duggee/第一季 第01集.mp4）
    hay = str(mp4).lower()
    for series, keys in SERIES_ALIASES.items():
        if any(k in hay for k in keys):
            return series
    return None


def probe_audio_streams(mp4: Path):
    """列出全部音频流：索引、语言、标题（用于多音轨片源选英文轨）"""
    r = run(["ffprobe", "-v", "error", "-select_streams", "a",
             "-show_entries", "stream=index:stream_tags=language,title",
             "-of", "json", str(mp4)])
    try:
        return json.loads(r.stdout or "{}").get("streams", [])
    except json.JSONDecodeError:
        return []


def pick_audio_stream(mp4: Path, prefer_lang=PREFERRED_AUDIO_LANG, audio_index=None):
    """选出用于 ASR/转码的音频流，返回 ffmpeg 选择符（如 "0:a:1"）；无音轨返回 None。

    选择顺序：--audio-index 显式指定 > 语言标签命中 prefer_lang > 第一条音频流。
    多音轨且无英文标签时会打印警告（无标签的国配/英语混合片源需人工确认）。
    """
    streams = probe_audio_streams(mp4)
    if not streams:
        return None
    if audio_index is not None:
        if not 0 <= audio_index < len(streams):
            raise SystemExit(f"--audio-index {audio_index} 越界：该文件只有 {len(streams)} 条音频流")
        return f"0:a:{audio_index}"
    for i, st in enumerate(streams):
        if (st.get("tags") or {}).get("language", "").lower().startswith(prefer_lang[:2]):
            print(f"  · 音轨: 命中 {prefer_lang} -> 0:a:{i}（共 {len(streams)} 条）")
            return f"0:a:{i}"
    if len(streams) > 1:
        desc = ", ".join(
            f"0:a:{i}={(s.get('tags') or {}).get('language', 'und')}/{(s.get('tags') or {}).get('title', '')}"
            for i, s in enumerate(streams)
        )
        print(f"  ! 多音轨但无 {prefer_lang} 标签，默认取第一条（{desc}）；确认可用 --audio-index 指定")
    return "0:a:0"


# 季号/集号解析：佩奇目录里存在 5 种命名，必须全部认下来，否则会覆盖已有集
_SEASON_EP_PATTERNS = [
    (re.compile(r"\bS(\d{1,2})[\s._-]*E(\d{1,3})\b", re.I), "se"),   # Peppa.Pig.S06E01
    (re.compile(r"\bS(\d{1,2})(\d{2})\b", re.I), "sxx"),             # S101 / S253
    (re.compile(r"^(\d{1,2})-(\d{1,3})[.\s_-]"), "n-m"),              # 4-01 / 5-01
]
_DIR_SEASON_RE = re.compile(r"第\s*([0-9一二三四五六七八九十]+)\s*季")
_ZH_EP_RE = re.compile(r"第\s*(\d+)\s*集")
# 片源统一带的系列名前缀（GHML 通篇是 “Guess How Much I Love You - xxx”），入库前剔掉
_TITLE_PREFIX_RE = re.compile(
    r"^(?:guess how much i love you|peppa pig|hey duggee|penelope)"
    r"\s*(?:,\s*season\s*\d+\s*)?[-–—:]\s*", re.I)
# 电影片源的“年份”前缀（2009 飞屋环游记），不能当集号
_YEAR_PREFIX_RE = re.compile(r"^(19|20)\d{2}[.\s_-]")
_CN_NUM = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9, "十": 10}


def _cn_to_int(s: str):
    """中文/阿拉伯数字转 int（只需支持 1-30：“十二”->12、“二”->2、“7”->7）"""
    if s.isdigit():
        return int(s)
    if s == "十":
        return 10
    if s.startswith("十"):
        return 10 + _CN_NUM.get(s[1:], 0)
    if s.endswith("十"):
        return _CN_NUM.get(s[0], 0) * 10
    if "十" in s:
        a, _, b = s.partition("十")
        return _CN_NUM.get(a, 0) * 10 + _CN_NUM.get(b, 0)
    return _CN_NUM.get(s, 0)


def detect_season(mp4: Path, season_override=None):
    """推断季号：命令行 > 文件名(S06E01/S201/4-01) > 目录名(第N季/第二季) > 默认 1。"""
    if season_override:
        return int(season_override)
    stem = re.sub(r"\[[^\]]*\]", " ", mp4.stem).strip()
    for pat, _kind in _SEASON_EP_PATTERNS:
        m = pat.search(stem)
        if m:
            return int(m.group(1))
    for part in reversed(mp4.parts[:-1]):        # 就近的父目录优先
        m = _DIR_SEASON_RE.search(part)
        if m:
            val = _cn_to_int(m.group(1))
            if 1 <= val <= 30:
                return val
    return 1


def parse_meta(mp4: Path, season_override=None, ep_offset=0):
    """从路径解析 (season, episode_no, title)，覆盖实际片源的 6 种命名：

      S101 Muddy Puddles[www.x]      -> (1, 1, 'Muddy Puddles')
      S201 Bubbles[www.x]            -> (2, 1, 'Bubbles')
      Peppa.Pig.S06E01.The.Panda...  -> (6, 1, 'The Panda Twins')
      4-01.Potato.City[www.x]        -> (4, 1, 'Potato City')
      第二季 第07集                   -> (2, 7, '第07集')
      第10集 营救兔小姐                -> (目录季 or 1, 10, '第10集 营救兔小姐')
      227.Masks[www.x]               -> (目录季 or 1, 227-ep_offset, 'Masks')

    season_override 指定时以它为准；ep_offset 用于“跨季连续集号”目录（如佩奇第7季从 227 起，offset=226）。
    """
    season = detect_season(mp4, season_override)
    stem = re.sub(r"\[[^\]]*\]", " ", mp4.stem).strip()  # 去 [www.19937.com] 站点标记
    # 剥掉前导“第N季 ”（道奇 S3/S4 是“第三季 01. xxx”，佩奇是“第二季 第01集”）
    stem = re.sub(r"^\s*第\s*[0-9一二三四五六七八九十]+\s*季\s*", "", stem).strip()

    # 1) 季集显式编码
    for pat, kind in _SEASON_EP_PATTERNS:
        m = pat.search(stem)
        if not m:
            continue
        if kind == "se":
            ep = int(m.group(2))
        elif kind == "sxx":
            ep = int(m.group(2))          # S201 -> 季2 集01
        else:
            ep = int(m.group(2))          # 4-01 -> 季4 集01
        title = re.sub(r"[.\s_]+", " ", stem[m.end():]).strip(" -_·、.")
        return season, ep + ep_offset, (title or f"第{ep:02d}集")

    # 2) 中文“第N季 第M集” / “第M集 标题”
    cm = _ZH_EP_RE.search(stem)
    if cm:
        ep = int(cm.group(1)) + ep_offset
        rest = re.sub(r"第\s*[0-9一二三四五六七八九十百]+\s*季\s*", " ", stem)
        # 标题里自己的集号前缀去掉（“第10集 营救兔小姐”->“营救兔小姐”；“第01集”->保留作标题）
        rest = re.sub(rf"^\s*第\s*{cm.group(1)}\s*集\s*", " ", rest)
        rest = re.sub(r"\s+", " ", rest).strip(" -_·、.")
        return season, ep, (rest or f"第{ep:02d}集")

    # 3) 纯数字前缀（含 CE001 这类字母+数字目录码）
    if _YEAR_PREFIX_RE.match(stem):          # 年份不是集号（电影片源）
        hinted_no = None
    else:
        code = re.match(r"^[A-Za-z]{1,4}(\d+)[.\s_-]+(.*)$", stem)
        hinted_no = None
        if code:
            hinted_no = int(code.group(1))
            stem = code.group(2).strip()
    m = None if _YEAR_PREFIX_RE.match(stem) else re.match(r"^\s*(\d+)[.\s_-]*(.*)$", stem)
    if m:
        no = int(m.group(1)) + ep_offset
        title = m.group(2).strip() or f"第{no}集"
    else:
        no, title = (hinted_no or 1) + ep_offset, stem
    # 去掉尾部噪声词：仅当下划线/点分隔（xxx_video_story），不能用空格分隔，
    # 否则 “BEDTIME STORY” 这类真实标题会被剥成 “BEDTIME”
    prev = None
    while prev != title:
        prev = title
        title = re.sub(r"[._]+(?:video|story|mp4|hd|sd)$", "", title, flags=re.I).strip(" _.")
    if title.lower() in ("video", "story", "mp4", "hd", "sd"):
        title = ""
    title = re.sub(r"[.\s]+", " ", title).strip(" -_")
    title = _TITLE_PREFIX_RE.sub("", title).strip()   # 剔系列名统一前缀
    return season, no, (title or f"第{no}集")


def slugify(text):
    s = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fa5]+", "_", text).strip("_")
    return (s[:40] or uuid.uuid4().hex[:8])


# ============ 阶段1：转写 + 翻译 + 校对稿 ============

def extract_audio(mp4: Path, out_mp3: Path, audio_selector=None):
    """抽 ASR 用音频：audio_selector 为空时取默认首轨，否则显式 map（多音轨片源选英文轨）"""
    cmd = ["ffmpeg", "-y", "-i", str(mp4)]
    if audio_selector:
        cmd += ["-map", audio_selector]
    else:
        cmd += ["-vn"]
    cmd += ["-ac", "1", "-ar", "16000", "-b:a", "64k", str(out_mp3)]
    run(cmd)


def extract_audio_wav(mp4: Path, out_wav: Path, audio_selector=None):
    """抽原始立体声 wav，供 Demucs 人声分离用。"""
    cmd = ["ffmpeg", "-y", "-i", str(mp4)]
    if audio_selector:
        cmd += ["-map", audio_selector]
    else:
        cmd += ["-vn"]
    cmd += ["-ac", "2", "-ar", "44100", str(out_wav)]
    run(cmd)


def separate_vocals(src_wav: Path, out_dir: Path) -> Path:
    """Demucs 人声/伴奏分离，返回 vocals.wav（首次会联网下权重）。"""
    run([sys.executable, "-m", "demucs.separate", "--two-stems=vocals",
         "-n", DEMUCS_MODEL, "-o", str(out_dir), str(src_wav)])
    vocal = out_dir / DEMUCS_MODEL / src_wav.stem / "vocals.wav"
    if not vocal.is_file():
        raise SystemExit(f"Demucs 未产出人声轨: {vocal}")
    return vocal


def to_mono_mp3(src: Path, out: Path):
    run(["ffmpeg", "-y", "-i", str(src), "-ac", "1", "-ar", "16000", "-b:a", "64k", str(out)])


def upload_for_public(mp3: Path):
    unique = f"{int(time.time())}_{uuid.uuid4().hex[:6]}_{mp3.name}"
    run(["ssh", SERVER, f"mkdir -p {REMOTE_UPLOADS_TMP}"])
    run(["scp", "-q", str(mp3), f"{SERVER}:{REMOTE_UPLOADS_TMP}/{unique}"])
    return f"{PUBLIC_BASE}/uploads/tmp/{unique}"


def _pick_detail_url(output):
    """从任务 output 稳健提取 transcription_url（兼容 results[] 与 result 两种形态）。"""
    def g(o, k):
        return o.get(k) if isinstance(o, dict) else getattr(o, k, None)
    res = g(output, "results")
    if isinstance(res, list) and res:
        u = g(res[0], "transcription_url")
        if u:
            return u
    single = g(output, "result")
    if single is not None:
        return g(single, "transcription_url")
    return None


def _asr_request(model, url):
    """根据模型族构造异步转写请求体。
    qwen3-asr-flash-filetrans 用 input.file_url（单数）+ enable_words；
    paraformer/sensevoice 用 input.file_urls（数组）+ language_hints。"""
    if model.startswith("qwen3"):
        return {"model": model, "input": {"file_url": url},
                "parameters": {"enable_words": False}}
    return {"model": model, "input": {"file_urls": [url]},
            "parameters": {"language_hints": ["en"]}}


def transcribe(url: str, ds_key: str, models=None):
    """按候选模型依次尝试文件转写（原始 HTTP，兼容不同入参形态），
    返回 [{start_ms,end_ms,en}]。默认优先 qwen3-asr-flash-filetrans。"""
    import httpx
    base = "https://dashscope.aliyuncs.com/api/v1"
    H = {"Authorization": f"Bearer {ds_key}", "Content-Type": "application/json",
         "X-DashScope-Async": "enable"}

    for model in (models or ASR_MODELS):
        print(f"  → 提交转写任务[{model}]: {url}")
        try:
            r = httpx.post(f"{base}/services/audio/asr/transcription",
                           headers=H, json=_asr_request(model, url), timeout=30)
            tid = r.json().get("output", {}).get("task_id")
            if r.status_code != 200 or not tid:
                print(f"  ! [{model}] 提交失败 {r.status_code}: {r.text[:200]}，尝试下一模型")
                continue
        except Exception as e:
            print(f"  ! [{model}] 提交异常: {e}，尝试下一模型")
            continue
        detail_url, failed = None, False
        for _ in range(180):
            try:
                g = httpx.get(f"{base}/tasks/{tid}",
                              headers={"Authorization": f"Bearer {ds_key}"}, timeout=30)
                o = g.json().get("output", {})
            except Exception as e:
                # ASR 侧偶发返回空串/HTML（限流、网关抖动），不能让它打断整集
                print(f"  · 轮询响应异常（{type(e).__name__}），稍后重试")
                time.sleep(4)
                continue
            status = o.get("task_status")
            if status == "SUCCEEDED":
                detail_url = _pick_detail_url(o)
                break
            if status == "FAILED":
                print(f"  ! [{model}] 任务失败: {o.get('code')} {o.get('message')}，尝试下一模型")
                failed = True
                break
            time.sleep(4)
        if failed:
            continue
        if not detail_url:
            print(f"  ! [{model}] 未取得 transcription_url，尝试下一模型")
            continue
        data = None
        for attempt in range(4):
            try:
                data = httpx.get(detail_url, timeout=60).json()
                break
            except Exception as e:
                print(f"  · 取转写结果失败（{type(e).__name__}），{attempt + 1}/4 重试")
                time.sleep(3)
        if data is None:
            print(f"  ! [{model}] 转写结果拉取失败，尝试下一模型")
            continue
        sentences = []
        for t in data.get("transcripts", []):
            for s in t.get("sentences", []):
                text = re.sub(r"<\|[^|]*\|>", "", s.get("text", "")).strip()
                if text:
                    sentences.append({
                        "start_ms": int(s.get("begin_time", 0)),
                        "end_ms": int(s.get("end_time", 0)),
                        "en": text,
                    })
        if sentences:
            print(f"  ✓ [{model}] 得到 {len(sentences)} 句")
            return sentences
        print(f"  ! [{model}] 结果为空，尝试下一模型")
    raise SystemExit("所有 ASR 模型均失败")


TRANSLATE_BATCH_SIZE = 40


def _translate_chunk(chunk, candidates):
    """翻一批，返回与 chunk 等长的中文列表；全失败返回空串列表。"""
    import httpx
    lines = [f"{i+1}. {s['en']}" for i, s in enumerate(chunk)]
    prompt = (
        "把下列英文儿童动画台词逐句翻译成简洁、口语化、适合小学生理解的中文。"
        "每一行是一句独立台词，必须逐行一一对应翻译，不要合并或拆分句子。"
        "只输出 JSON 数组，每个元素是对应序号的中文，不要编号或多余文字。\n\n"
        + "\n".join(lines)
    )
    content = ""
    for key, url, model in candidates:
        try:
            resp = httpx.post(
                f"{url}/chat/completions",
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json={"model": model, "messages": [{"role": "user", "content": prompt}],
                      "temperature": 0.3},
                timeout=90.0,
            )
            if resp.status_code == 200 and "choices" in resp.json():
                content = resp.json()["choices"][0]["message"]["content"]
                break
            print(f"  ! LLM({model}@{url.split('//')[1][:20]}) 返回 {resp.status_code}，尝试下一候选")
        except Exception as e:
            print(f"  ! LLM 调用异常: {e}，尝试下一候选")
    if not content:
        return [""] * len(chunk)
    m = re.search(r"\[[\s\S]*\]", content)
    try:
        arr = json.loads(m.group(0)) if m else []
    except json.JSONDecodeError:
        arr = []
    return [(arr[i] if i < len(arr) and isinstance(arr[i], str) else "") for i in range(len(chunk))]


def translate(sentences, ai_key, ai_url, ai_model, ds_key=None, batch_size=TRANSLATE_BATCH_SIZE):
    """逐句翻中文（分批请求）。按候选(密钥,端点,模型)依次尝试，失败留空不阻断。"""
    candidates = []
    if ai_key:
        candidates.append((ai_key, ai_url, ai_model))
    # 回退：DashScope 标准兼容端点（与 ASR 同一把 sk- 密钥，通常可用）
    if ds_key:
        candidates.append((ds_key, "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"))
    if not candidates:
        print("  ! 无可用 LLM 密钥，跳过翻译")
        for s in sentences:
            s["zh"] = ""
        return sentences

    ok = 0
    retried = 0
    for i in range(0, len(sentences), batch_size):
        chunk = sentences[i:i + batch_size]
        zhs = _translate_chunk(chunk, candidates)
        # LLM 偶尔返回的数组比输入短（尾部静默丢失），逐句补一次
        for s, z in zip(chunk, zhs):
            if not z.strip():
                z = _translate_chunk([s], candidates)[0]
                retried += 1
            s["zh"] = z
        ok += sum(1 for s in chunk if (s.get("zh") or "").strip())
        print(f"  翻译进度 {min(i + batch_size, len(sentences))}/{len(sentences)} 句")
    missing = [s for s in sentences if not (s.get("zh") or "").strip()]
    if retried:
        print(f"  补翻 {retried} 句（首次返回不足）")
    if missing:
        print(f"  ! 仍有 {len(missing)} 句未译出，例：{missing[0].get('en', '')[:40]}")
    if ok == 0:
        print("  ! 所有 LLM 候选均不可用，中文留空（可稍后在校对页补翻）")
    return sentences


def write_review_html(slug, meta, sentences, out_html: Path):
    payload = {"slug": slug, **meta, "sentences": sentences}
    html = REVIEW_TEMPLATE.replace("__DATA__", json.dumps(payload, ensure_ascii=False))
    out_html.write_text(html, encoding="utf-8")


REVIEW_TEMPLATE = r"""<!doctype html>
<html lang="zh"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>视频跟读校对 - __SLUG__</title>
<style>
body{font-family:-apple-system,PingFang SC,sans-serif;max-width:820px;margin:0 auto;padding:16px;background:#f6f7f9;color:#303133}
h1{font-size:18px}.bar{position:sticky;top:0;background:#f6f7f9;padding:10px 0;border-bottom:1px solid #ddd;z-index:9}
.card{background:#fff;border:1px solid #e6e6e6;border-radius:10px;padding:10px 12px;margin:8px 0}
.row{display:flex;gap:8px;align-items:center;margin:4px 0;flex-wrap:wrap}
.t{font-size:12px;color:#67c23a;background:#f0f9eb;border-radius:10px;padding:2px 8px}
input[type=text]{flex:1;min-width:200px;padding:6px;border:1px solid #ddd;border-radius:6px}
.zh{color:#909399}
button{cursor:pointer;border:1px solid #ccc;background:#fff;border-radius:6px;padding:4px 8px;font-size:12px}
button.pri{background:#67c23a;color:#fff;border-color:#67c23a}
.idx{font-weight:700;width:34px;color:#909399}
small{color:#c0c4cc}
</style></head><body>
<div class="bar">
  <h1 id="h">校对</h1>
  <div class="row">
    <button class="pri" onclick="exportJson()">导出 JSON</button>
    <button onclick="addBlank()">末尾加句</button>
    <span id="stat"></span>
  </div>
  <small>编辑文本 / ±0.5s 调整起止 / 与上句合并 / 拆分。核对时间戳是否与语音对齐（重点句首句尾）。</small>
</div>
<div id="list"></div>
<script>
const DATA = __DATA__;
let S = DATA.sentences.map((s,i)=>({...s, idx:i}));
document.getElementById('h').textContent = `校对 - ${DATA.course_title} 第${DATA.episode_no}集 ${DATA.episode_title}（${S.length}句）`;
function fmt(ms){return (ms/1000).toFixed(1)+'s'}
function render(){
  const el=document.getElementById('list');el.innerHTML='';
  S.forEach((s,i)=>{
    const d=document.createElement('div');d.className='card';
    d.innerHTML=`
      <div class="row"><span class="idx">${String(i+1).padStart(2,'0')}</span>
        <span class="t">${fmt(s.start_ms)} → ${fmt(s.end_ms)}</span>
        <button onclick="nudge(${i},-500,'start')">-0.5s起</button>
        <button onclick="nudge(${i},500,'start')">+0.5s起</button>
        <button onclick="nudge(${i},-500,'end')">-0.5s止</button>
        <button onclick="nudge(${i},500,'end')">+0.5s止</button>
      </div>
      <div class="row"><input type="text" value="${esc(s.en)}" onchange="setEn(${i},this.value)" placeholder="English"></div>
      <div class="row zh"><input type="text" value="${esc(s.zh||'')}" onchange="setZh(${i},this.value)" placeholder="中文"></div>
      <div class="row"><button onclick="mergeUp(${i})" ${i===0?'disabled':''}>与上句合并</button>
        <button onclick="split(${i})">在光标处拆分</button>
        <button onclick="del(${i})">删除</button></div>`;
    el.appendChild(d);
  });
  document.getElementById('stat').textContent = `共 ${S.length} 句`;
}
function esc(x){return (x||'').replace(/"/g,'&quot;')}
function setEn(i,v){S[i].en=v}
function setZh(i,v){S[i].zh=v}
function nudge(i,d,k){S[i][k]=Math.max(0,S[i][k]+d);render()}
function mergeUp(i){if(i===0)return;S[i-1].en=S[i-1].en+' '+S[i].en;S[i-1].zh=(S[i-1].zh||'')+(S[i].zh||'');S[i-1].end_ms=S[i].end_ms;S.splice(i,1);renum();render()}
function split(i){const v=prompt('前半句内容（后半句为剩余部分）：',S[i].en.slice(0,Math.floor(S[i].en.length/2)));if(v===null)return;const full=S[i].en;const cut=v.trim();let a=cut,b=full.slice(cut.length).trim();if(!b){alert('后半为空');return}const mid=Math.floor((S[i].start_ms+S[i].end_ms)/2);S.splice(i,1,{...S[i],en:a,end_ms:mid},{...S[i],en:b,start_ms:mid});renum();render()}
function del(i){S.splice(i,1);renum();render()}
function addBlank(){S.push({idx:S.length,start_ms:(S[S.length-1]?.end_ms||0),end_ms:(S[S.length-1]?.end_ms||0)+2000,en:'',zh:''});renum();render()}
function renum(){S.forEach((s,i)=>s.idx=i)}
function exportJson(){
  const out={slug:DATA.slug,course_title:DATA.course_title,series:DATA.series,season:DATA.season,episode_no:DATA.episode_no,episode_title:DATA.episode_title,sentences:S.map(s=>({idx:s.idx,start_ms:s.start_ms,end_ms:s.end_ms,en:s.en,zh:s.zh||''}))};
  const blob=new Blob([JSON.stringify(out,null,2)],{type:'application/json'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=DATA.slug+'.reviewed.json';a.click();
}
render();
</script></body></html>"""


def stage1(mp4: Path, series, course_title, episode_no=None, episode_title=None,
           separate=False, asr_model=None, season=None, ep_offset=0, audio_index=None):
    ai_key, ds_key, ai_url, ai_model = load_env()
    if not ds_key:
        raise SystemExit("缺少 DASHSCOPE_API_KEY / AI_API_KEY（backend/.env）")

    series = series or detect_series(mp4)
    if not series:
        raise SystemExit("无法识别系列，请用 --series 指定 (wow/peppa/ghml)")
    course_title = course_title or SERIES_DEFAULT_TITLE.get(series, series)
    season_no, det_no, det_title = parse_meta(mp4, season, ep_offset)
    ep_no = episode_no if episode_no is not None else det_no
    ep_title = (episode_title or det_title).strip() or det_title
    slug = f"{series}_s{season_no:02d}_{slugify(ep_title)}_{ep_no:03d}"
    audio_sel = pick_audio_stream(mp4, audio_index=audio_index)

    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    mp3 = REVIEW_DIR / f"{slug}.mp3"
    if separate:
        print(f"[1/5] 抽原始音频 + Demucs({DEMUCS_MODEL}) 人声分离")
        src = REVIEW_DIR / f"{slug}_src.wav"
        extract_audio_wav(mp4, src, audio_sel)
        vocals = separate_vocals(src, REVIEW_DIR / f"{slug}_sep")
        to_mono_mp3(vocals, mp3)
    else:
        print(f"[1/5] 抽音频 {mp4.name}")
        extract_audio(mp4, mp3, audio_sel)

    print("[2/5] 上传取公网URL")
    url = upload_for_public(mp3)

    print("[3/5] ASR 逐句转写")
    models = [asr_model] if asr_model else ASR_MODELS
    sentences = transcribe(url, ds_key, models)
    print(f"  得到 {len(sentences)} 句")
    # 先切分再翻译：中文才能与短句逐句对应（否则只能按字符占比硬切，会错位）
    sentences = split_sentences(sentences)
    print(f"  切分后 {len(sentences)} 句")

    print("[4/5] LLM 翻译")
    sentences = translate(sentences, ai_key, ai_url, ai_model, ds_key)

    print("[5/5] 生成校对稿")
    meta = {"series": series, "course_title": course_title, "season": season_no,
            "episode_no": ep_no, "episode_title": ep_title}
    draft = {"slug": slug, **meta, "mp4": str(mp4), "sentences": [
        {"idx": i, "start_ms": s["start_ms"], "end_ms": s["end_ms"], "en": s["en"], "zh": s.get("zh", "")}
        for i, s in enumerate(sentences)]}
    (REVIEW_DIR / f"{slug}.draft.json").write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    html = REVIEW_DIR / f"{slug}.html"
    write_review_html(slug, meta, draft["sentences"], html)

    print("\n完成。下一步：")
    print(f"  1) 浏览器打开校对: {html}")
    print(f"  2) 编辑后点『导出 JSON』得到 {slug}.reviewed.json")
    print(f"  3) 入库: python scripts/video_ingest.py apply \"{mp4}\" \"tmp/video_review/{slug}.reviewed.json\"")


# ============ 阶段2：转码 + 封面 + 入库 ============

def transcode(mp4: Path, series, slug, quality=DEFAULT_QUALITY, audio_selector=None):
    """转码落盘（默认 540p/600k），保留 faststart 供 <video> 边下边播。

    audio_selector：多音轨片源必传（否则 ffmpeg 默认取首轨，国配片源会存错音轨）。
    """
    q = QUALITY_PRESETS.get(quality)
    if not q:
        raise SystemExit(f"未知画质档位 {quality}，可选：{', '.join(QUALITY_PRESETS)}")
    out_dir = UPLOADS / "videos" / series
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{slug}.mp4"
    cmd = ["ffmpeg", "-y", "-i", str(mp4), "-map", "0:v:0"]
    if audio_selector:
        cmd += ["-map", audio_selector]
    cmd += ["-vf", f"scale=-2:{q['height']}", "-c:v", "libx264", "-b:v", q["v_bitrate"],
            "-preset", "veryfast", "-c:a", "aac", "-b:a", q["a_bitrate"], "-ac", "1",
            "-movflags", "+faststart", str(out)]
    run(cmd)
    return out


def make_cover(video: Path, series, slug):
    cov_dir = UPLOADS / "videos" / "covers"
    cov_dir.mkdir(parents=True, exist_ok=True)
    out = cov_dir / f"{slug}.jpg"
    run(["ffmpeg", "-y", "-ss", "5", "-i", str(video), "-frames:v", "1", "-q:v", "3", str(out)])
    return out


# ============ 后处理：噪声/幻觉句过滤 + 过度合并长句 smart-split ============

_SENT_SPLIT_RE = re.compile(r'(?<=[.!?])\s+(?=[A-Z"\'])')   # 英文句末标点+空格+大写=新句
_ZH_SPLIT_RE = re.compile(r'(?<=[。！？；])')                 # 中文句末标点（保留分隔符）
_ABBREV = ("Mr", "Mrs", "Ms", "Dr", "St", "Jr", "Sr")       # 需保护的称谓缩写，避免 "Mr. Scarecrow" 被误切


def _has_letters(s):
    return bool(re.search(r"[A-Za-z]", s or ""))


def _split_en(text):
    t = (text or "").strip()
    for a in _ABBREV:
        t = re.sub(rf"\b{a}\.", f"{a}\x00", t)
    parts = [p.replace("\x00", ".").strip() for p in _SENT_SPLIT_RE.split(t) if p.strip()]
    return parts


def _split_zh(text):
    t = (text or "").strip()
    return [p.strip() for p in _ZH_SPLIT_RE.split(t) if p.strip()] if t else []


def _align_zh(zh_full, en_parts):
    """把整段中文切分成与 en_parts 等长：标点分段数一致则直接配对，否则按英文字符占比就近切分。"""
    k = len(en_parts)
    if k <= 1:
        return [zh_full.strip()] if zh_full else [""]
    zh_parts = _split_zh(zh_full)
    if len(zh_parts) == k:
        return zh_parts
    total_en = sum(len(p) for p in en_parts) or 1
    zh_len = len(zh_full or "")
    out, acc = [], 0
    for i in range(k):
        if i == k - 1:
            out.append((zh_full[acc:] if zh_full else "").strip())
        else:
            frac = sum(len(x) for x in en_parts[:i + 1]) / total_en
            cut = max(acc, min(zh_len, int(round(frac * zh_len))))
            out.append((zh_full[acc:cut] if zh_full else "").strip())
            acc = cut
    return out


def _redistribute(parts, start, end):
    """把 [start,end] 按各段字符数占比分配给切分后的每段，返回 [(s,e), ...]。"""
    span = max(0, end - start)
    total = sum(len(p) for p in parts) or 1
    spans, cursor = [], start
    for i, _p in enumerate(parts):
        if i == len(parts) - 1:
            seg_end = end
        else:
            seg_end = start + int(span * sum(len(x) for x in parts[:i + 1]) / total)
        seg_end = max(cursor, min(seg_end, end))
        spans.append((cursor, seg_end))
        cursor = seg_end
    return spans


def split_sentences(sentences):
    """把 ASR 过度合并的长句按句末标点切开（zh 留空），供逐句翻译。

    必须先切分再翻译：若先翻整段再切分，中文只能按字符占比硬切，会出现
    “Aha! -> 啊”、“Not for me. -> ？不是给” 这类错位。
    """
    out = []
    for s in sentences:
        en = (s.get("en") or "").strip()
        if not en:
            continue
        start, end = int(s.get("start_ms", 0)), int(s.get("end_ms", 0))
        parts = _split_en(en)
        if len(parts) <= 1:
            out.append({"start_ms": start, "end_ms": end, "en": en, "zh": ""})
            continue
        for p, (a, b) in zip(parts, _redistribute(parts, start, end)):
            out.append({"start_ms": a, "end_ms": b, "en": p, "zh": ""})
    for i, r in enumerate(out):
        r["idx"] = i
    return out


def postprocess(sentences):
    """丢弃无英文字母的噪声/幻觉行（如 "嘿嘿。"/"哈哈哈。"）；对过度合并的长句按句号切分，
    中文同步对齐切分，时间戳按字符占比在 [start_ms,end_ms] 内重分配。幂等。"""
    result = []
    for s in sentences:
        en = (s.get("en") or "").strip()
        zh = (s.get("zh") or "").strip()
        if not _has_letters(en):
            continue
        start, end = int(s.get("start_ms", 0)), int(s.get("end_ms", 0))
        en_parts = _split_en(en)
        if len(en_parts) <= 1:
            result.append({"start_ms": start, "end_ms": end, "en": en, "zh": zh})
            continue
        zh_parts = _align_zh(zh, en_parts)
        span = max(0, end - start)
        total = sum(len(p) for p in en_parts) or 1
        cursor = start
        for i, p in enumerate(en_parts):
            if i == len(en_parts) - 1:
                seg_end = end
            else:
                seg_end = start + int(span * sum(len(x) for x in en_parts[:i + 1]) / total)
            seg_end = max(cursor, min(seg_end, end))
            result.append({"start_ms": cursor, "end_ms": seg_end,
                           "en": p, "zh": zh_parts[i] if i < len(zh_parts) else ""})
            cursor = seg_end
    for i, r in enumerate(result):
        r["idx"] = i
    return result


def stage2(mp4: Path, reviewed_json: Path, series_override, course_title_override,
           quality=DEFAULT_QUALITY, audio_index=None):
    import sqlite3
    data = json.loads(reviewed_json.read_text(encoding="utf-8"))
    series = series_override or data["series"]
    course_title = course_title_override or data["course_title"]
    season_no = int(data.get("season") or 1)  # 旧 reviewed.json 无 season 字段 -> 第 1 季
    slug = data["slug"]
    sentences = postprocess(data["sentences"])
    sentences = [s for s in sentences if (s.get("en") or "").strip()]
    if not sentences:
        raise SystemExit("无有效句子")
    # 落盘清洗后的 reviewed.json，供 publish 阶段复用（已去噪+切分，幂等）
    clean = {**data, "season": season_no, "sentences": sentences}
    (REVIEW_DIR / f"{slug}.reviewed.json").write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"[1/3] 转码 {quality}")
    audio_sel = pick_audio_stream(mp4, audio_index=audio_index)
    video = transcode(mp4, series, slug, quality, audio_sel)
    print("[2/3] 生成封面")
    cover = make_cover(video, series, slug)

    duration_ms = ffprobe_duration_ms(video)
    rel_video = f"videos/{series}/{slug}.mp4"
    rel_cover = f"videos/covers/{slug}.jpg"

    print("[3/3] 写库")
    conn = sqlite3.connect(str(DB_PATH))
    cur = conn.cursor()
    now = datetime.utcnow().isoformat(sep=" ", timespec="seconds")

    row = cur.execute("SELECT id FROM video_courses WHERE series=?", (series,)).fetchone()
    if row:
        course_id = row[0]
        cur.execute("UPDATE video_courses SET title=?, cover_path=?, updated_at=? WHERE id=?",
                    (course_title, rel_cover, now, course_id))
    else:
        course_id = str(uuid.uuid4())
        cur.execute("INSERT INTO video_courses (id,title,series,cover_path,description,category,status,sort_order,created_at,updated_at) "
                    "VALUES (?,?,?,?,?,?,?,?,?,?)",
                    (course_id, course_title, series, rel_cover, None, "hot", "updating", 0, now, now))

    # 同集重跑：删旧 episode 及其句子/进度（按 季+集 定位，不会误删其他季的同集号）
    ex = cur.execute("SELECT id FROM video_episodes WHERE course_id=? AND season=? AND episode_no=?",
                     (course_id, season_no, data["episode_no"])).fetchone()
    if ex:
        old_id = ex[0]
        cur.execute("DELETE FROM video_sentences WHERE episode_id=?", (old_id,))
        cur.execute("DELETE FROM video_progress WHERE episode_id=?", (old_id,))
        cur.execute("DELETE FROM video_episodes WHERE id=?", (old_id,))

    ep_id = str(uuid.uuid4())
    cur.execute("INSERT INTO video_episodes (id,course_id,season,episode_no,title,video_path,duration_ms,sentence_count,ready,created_at,updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (ep_id, course_id, season_no, data["episode_no"], data["episode_title"], rel_video, duration_ms, len(sentences), 1, now, now))

    for i, s in enumerate(sentences):
        cur.execute("INSERT INTO video_sentences (id,episode_id,idx,start_ms,end_ms,en,zh) VALUES (?,?,?,?,?,?,?)",
                    (str(uuid.uuid4()), ep_id, i, int(s["start_ms"]), int(s["end_ms"]), s["en"], s.get("zh", "")))

    conn.commit()
    conn.close()
    print(f"\n入库完成: course={course_title} S{season_no:02d}E{data['episode_no']:03d}, {len(sentences)} 句, {duration_ms/1000:.1f}s")
    print(f"  视频: backend/uploads/{rel_video}")
    print(f"  封面: backend/uploads/{rel_cover}")


def _sql_str(x):
    if x is None:
        return "NULL"
    return "'" + str(x).replace("'", "''") + "'"


def gen_publish_sql(reviewed_json: Path):
    """根据 reviewed.json 生成幂等的入库 SQL（供本地或服务器 sqlite3 执行）。
    要求已先本地 apply 生成转码视频与封面。"""
    data = json.loads(reviewed_json.read_text(encoding="utf-8"))
    series = data["series"]; course_title = data["course_title"]; slug = data["slug"]
    ep_no = int(data["episode_no"]); ep_title = data["episode_title"]
    season_no = int(data.get("season") or 1)
    sentences = [s for s in data["sentences"] if (s.get("en") or "").strip()]
    if not sentences:
        raise SystemExit("无有效句子")
    rel_video = f"videos/{series}/{slug}.mp4"
    rel_cover = f"videos/covers/{slug}.jpg"
    local_video = UPLOADS / rel_video
    local_cover = UPLOADS / rel_cover
    if not local_video.is_file():
        raise SystemExit(f"未找到已转码视频，请先运行 apply: {local_video}")
    duration_ms = ffprobe_duration_ms(local_video)
    now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    ep_id = str(uuid.uuid4())

    L = ["BEGIN;"]
    sub_ep = ("SELECT e.id FROM video_episodes e JOIN video_courses c ON e.course_id=c.id "
              f"WHERE c.series={_sql_str(series)} AND e.season={season_no} AND e.episode_no={ep_no}")
    L.append(f"DELETE FROM video_sentences WHERE episode_id IN ({sub_ep});")
    L.append(f"DELETE FROM video_progress WHERE episode_id IN ({sub_ep});")
    L.append("DELETE FROM video_episodes WHERE course_id IN (SELECT id FROM video_courses WHERE "
             f"series={_sql_str(series)}) AND season={season_no} AND episode_no={ep_no};")
    L.append("INSERT INTO video_courses (id,title,series,cover_path,description,category,status,sort_order,created_at,updated_at) "
             f"SELECT {_sql_str(str(uuid.uuid4()))},{_sql_str(course_title)},{_sql_str(series)},{_sql_str(rel_cover)},NULL,'hot','updating',0,{_sql_str(now)},{_sql_str(now)} "
             f"WHERE NOT EXISTS (SELECT 1 FROM video_courses WHERE series={_sql_str(series)});")
    L.append(f"UPDATE video_courses SET title={_sql_str(course_title)}, cover_path={_sql_str(rel_cover)}, updated_at={_sql_str(now)} WHERE series={_sql_str(series)};")
    L.append("INSERT INTO video_episodes (id,course_id,season,episode_no,title,video_path,duration_ms,sentence_count,ready,created_at,updated_at) VALUES ("
             f"{_sql_str(ep_id)},(SELECT id FROM video_courses WHERE series={_sql_str(series)}),{season_no},{ep_no},{_sql_str(ep_title)},{_sql_str(rel_video)},{duration_ms},{len(sentences)},1,{_sql_str(now)},{_sql_str(now)});")
    for i, s in enumerate(sentences):
        L.append("INSERT INTO video_sentences (id,episode_id,idx,start_ms,end_ms,en,zh) VALUES ("
                 f"{_sql_str(str(uuid.uuid4()))},{_sql_str(ep_id)},{i},{int(s['start_ms'])},{int(s['end_ms'])},{_sql_str(s['en'])},{_sql_str(s.get('zh',''))});")
    L.append("COMMIT;")
    return "\n".join(L), series, local_video, local_cover, len(sentences), data


def publish(reviewed_json: Path):
    """把已转码的视频+封面 scp 到服务器，并在服务器库上执行入库 SQL（服务器无需装 ffmpeg）。"""
    sql, series, local_video, local_cover, n, data = gen_publish_sql(reviewed_json)
    remote_uploads = REMOTE_UPLOADS_TMP.rsplit("/", 1)[0]  # .../backend/uploads
    print("[1/2] 上传视频与封面到服务器")
    run(["ssh", SERVER, f"mkdir -p {remote_uploads}/videos/{series} {remote_uploads}/videos/covers"])
    run(["scp", "-q", str(local_video), f"{SERVER}:{remote_uploads}/videos/{series}/{local_video.name}"])
    if local_cover.is_file():
        run(["scp", "-q", str(local_cover), f"{SERVER}:{remote_uploads}/videos/covers/{local_cover.name}"])
    print("[2/2] 服务器库写入")
    db_remote = "/opt/edu-platform/backend/ai_learning.db"
    print("  $ ssh " + SERVER + f" sqlite3 {db_remote}")
    r = subprocess.run(["ssh", SERVER, f"sqlite3 {db_remote}"], input=sql, text=True, capture_output=True)
    if r.returncode != 0:
        print(r.stderr, file=sys.stderr)
        raise SystemExit("服务器 SQL 执行失败（确认服务器已 alembic upgrade 到 017）")
    season_no = int(data.get("season") or 1)
    print(f"发布完成: {series} S{season_no:02d}E{int(data['episode_no']):03d}, {n} 句")


def main():
    ap = argparse.ArgumentParser(description="视频跟读内容入库管线")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p1 = sub.add_parser("transcribe", help="阶段1：转写+校对稿")
    p1.add_argument("mp4")
    p1.add_argument("--series")
    p1.add_argument("--course-title")
    p1.add_argument("--season", type=int, help="季号（默认从文件名 S06E01/S201/4-01 或目录名“第N季”推断）")
    p1.add_argument("--ep-offset", type=int, dest="ep_offset", default=0,
                    help="集号偏移（加到解析值上）：跨季连续编号目录用，"
                         "如佩奇第7季文件从 227 起、实际是季内第 1 集，传 --ep-offset -226")
    p1.add_argument("--audio-index", type=int, dest="audio_index",
                    help="指定音频轨序号（0 起，默认自动选英文轨 language=eng）")
    p1.add_argument("--episode-no", type=int, dest="episode_no")
    p1.add_argument("--episode-title", dest="episode_title")
    p1.add_argument("--model", dest="asr_model",
                    help="强制指定 ASR 模型（默认依次尝试 qwen3-asr-flash-filetrans/paraformer-v2/sensevoice-v1）")
    p1.add_argument("--separate", dest="separate", action="store_true",
                    help="额外做 Demucs 人声分离（需能下得动模型权重；国内网络常不可达）")
    p1.add_argument("--no-separate", dest="separate", action="store_false",
                    help="不做 Demucs 人声分离（默认）")
    p1.set_defaults(separate=False)

    p2 = sub.add_parser("apply", help="阶段2：转码+入库")
    p2.add_argument("mp4")
    p2.add_argument("reviewed_json")
    p2.add_argument("--series")
    p2.add_argument("--course-title")
    p2.add_argument("--quality", default=DEFAULT_QUALITY, choices=sorted(QUALITY_PRESETS),
                    help=f"画质档位（默认 {DEFAULT_QUALITY}；5 分钟成片约："
                         "720p1M≈38MB / 720p600k≈24MB / 540p600k≈24MB / 480p400k≈17MB）")
    p2.add_argument("--audio-index", type=int, dest="audio_index",
                    help="指定音频轨序号（0 起，默认自动选英文轨）")

    p3 = sub.add_parser("publish", help="阶段3：把已转码剧集发布到服务器（scp 视频+封面 + 服务器入库）")
    p3.add_argument("reviewed_json")

    args = ap.parse_args()

    if args.cmd == "publish":
        publish(Path(args.reviewed_json).expanduser().resolve())
        return

    mp4 = Path(args.mp4).expanduser().resolve()
    if not mp4.is_file():
        raise SystemExit(f"文件不存在: {mp4}")

    if args.cmd == "transcribe":
        stage1(mp4, args.series, args.course_title, args.episode_no, args.episode_title,
               separate=args.separate, asr_model=args.asr_model,
               season=args.season, ep_offset=args.ep_offset, audio_index=args.audio_index)
    else:
        stage2(mp4, Path(args.reviewed_json).expanduser().resolve(), args.series, args.course_title,
               quality=args.quality, audio_index=args.audio_index)


if __name__ == "__main__":
    main()
