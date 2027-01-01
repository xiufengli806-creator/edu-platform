"""
语音服务代理路由：TTS + ASR + 中译英

设计要点：
- 密钥只存服务端，前端一律经本代理调用
- ASR 优先百炼 Paraformer（DashScope，按量），NLS 一句话识别作降级
- 中译英优先 Qwen（复用 AI_API_KEY），阿里云机器翻译作降级
- TTS：NLS 优先，CosyVoice 备用；按 文本+音色 哈希落盘缓存
- TTS/ASR/翻译可用性独立降级
"""
import asyncio
import base64
import hashlib
import hmac
import importlib.util
import logging
import os
import tempfile
import time
import uuid
from http import HTTPStatus
from pathlib import Path
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.config import settings
from app.core.deps import get_current_user
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/speech", tags=["speech"])

TTS_CACHE_DIR = Path(__file__).resolve().parent.parent.parent.parent / "uploads" / "tts_cache"

# Token 内存缓存: {"token": str, "expire_time": epoch秒}
_token_cache: dict = {}

# 百炼短音频识别（本地文件同步调用，适合学生说一两句）
DASHSCOPE_ASR_MODEL = "paraformer-realtime-v2"

TRANSLATE_SYSTEM = (
    "You are a Chinese-to-English translation engine for K-12 English learners. "
    "Translate the user's Chinese into natural, everyday English. "
    "Output ONLY the English translation—no quotes, labels, pinyin, or explanations."
)


class TTSRequest(BaseModel):
    text: str
    voice_type: str = "zh_child"  # zh_child=中文童声讲解 / en_word=英文单词朗读
    voice: str = ""  # 自定义发声人，为空则用默认
    rate: float = 1.0  # 语速倍率：1.0=标准速，0.75=3/4速（慢速跟读）


def _dashscope_api_key() -> str:
    """DashScope WebSocket（ASR/CosyVoice）用标准 sk- 密钥；Token Plan(sk-sp-)不可用。"""
    if settings.DASHSCOPE_API_KEY:
        return settings.DASHSCOPE_API_KEY
    key = settings.AI_API_KEY or ""
    if key.startswith("sk-sp-"):
        return ""
    return key


def _llm_api_key() -> str:
    """兼容模式 Chat（Qwen 翻译）可用 AI_API_KEY，含 Token Plan。"""
    return settings.AI_API_KEY or settings.DASHSCOPE_API_KEY or ""


def _nls_configured() -> bool:
    return bool(settings.NLS_APP_KEY and settings.ALIYUN_ACCESS_KEY_ID and settings.ALIYUN_ACCESS_KEY_SECRET)


def _dashscope_asr_configured() -> bool:
    return bool(_dashscope_api_key() and importlib.util.find_spec("dashscope"))


def _asr_configured() -> bool:
    return _dashscope_asr_configured() or _nls_configured()


def _mt_configured() -> bool:
    return bool(settings.ALIYUN_ACCESS_KEY_ID and settings.ALIYUN_ACCESS_KEY_SECRET)


def _translate_configured() -> bool:
    return bool(_llm_api_key()) or _mt_configured()


def _tts_configured() -> bool:
    """TTS 可用性：NLS 智能语音交互（优先）或 CosyVoice（备用）"""
    if _nls_configured():
        return True
    api_key = _dashscope_api_key()
    if not api_key:
        return False
    return importlib.util.find_spec("dashscope") is not None


def _percent_encode(value: str) -> str:
    """阿里云 RPC 签名要求的百分号编码"""
    return quote(value, safe="~").replace("+", "%20").replace("*", "%2A")


async def _get_nls_token() -> str:
    """用 AccessKey 换取 NLS Token（RPC 签名），缓存到过期前5分钟"""
    now = int(time.time())
    if _token_cache.get("token") and _token_cache.get("expire_time", 0) - 300 > now:
        return _token_cache["token"]

    params = {
        "AccessKeyId": settings.ALIYUN_ACCESS_KEY_ID,
        "Action": "CreateToken",
        "Format": "JSON",
        "RegionId": "cn-shanghai",
        "SignatureMethod": "HMAC-SHA1",
        "SignatureNonce": str(uuid.uuid4()),
        "SignatureVersion": "1.0",
        "Timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "Version": "2019-02-28",
    }
    sorted_qs = "&".join(
        f"{_percent_encode(k)}={_percent_encode(v)}" for k, v in sorted(params.items())
    )
    string_to_sign = "GET&%2F&" + _percent_encode(sorted_qs)
    signature = base64.b64encode(
        hmac.new(
            (settings.ALIYUN_ACCESS_KEY_SECRET + "&").encode(),
            string_to_sign.encode(),
            hashlib.sha1,
        ).digest()
    ).decode()

    url = f"https://nls-meta.cn-shanghai.aliyuncs.com/?Signature={_percent_encode(signature)}&{sorted_qs}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(url)
    data = response.json()
    token_info = data.get("Token") or {}
    token = token_info.get("Id")
    if not token:
        raise HTTPException(status_code=502, detail=f"获取语音Token失败: {data.get('Message', response.text[:200])}")

    _token_cache["token"] = token
    _token_cache["expire_time"] = token_info.get("ExpireTime", now + 3600)
    return token


# 可用英文发声人列表（NLS 智能语音交互 + CosyVoice 双后端）
EN_VOICES = [
    {"id": "loongstella", "name": "Stella", "desc": "温柔女声（默认）"},
    {"id": "longxiaochun", "name": "小淳", "desc": "阳光男声"},
    {"id": "longyuan", "name": "龙媛", "desc": "知性女声"},
    {"id": "longhua", "name": "龙华", "desc": "沉稳男声"},
]

# NLS 英文发声人（智能语音交互，AccessKey 认证）
NLS_EN_VOICES = {
    "word": "Abby",       # 单词朗读：清晰女声
    "sentence": "Abby",   # 句子朗读：清晰女声
}

# NLS 中文发声人
NLS_ZH_VOICES = {
    "zh_child": "Aitong",   # 童声
    "zh_default": "Ailina",  # 默认女声
}

# 可用中文发声人列表
ZH_VOICES = [
    {"id": "longtong", "name": "龙彤", "desc": "童声讲解（默认）"},
    {"id": "longyuan", "name": "龙媛", "desc": "知性女声"},
    {"id": "longhua", "name": "龙华", "desc": "沉稳男声"},
]


def _voice_of(voice_type: str, custom_voice: str = "") -> str:
    if custom_voice:
        return custom_voice
    return settings.COSYVOICE_VOICE_EN if voice_type == "en_word" else settings.COSYVOICE_VOICE_ZH


def _cosyvoice_synthesize(text: str, voice: str, speech_rate: float = 1.0) -> bytes:
    """CosyVoice 合成（dashscope SDK，同步阻塞，在线程池中调用）"""
    import dashscope
    from dashscope.audio.tts_v2 import SpeechSynthesizer

    dashscope.api_key = settings.DASHSCOPE_API_KEY or settings.AI_API_KEY
    synthesizer = SpeechSynthesizer(
        model=settings.COSYVOICE_MODEL, voice=voice, speech_rate=_clamp_cosy_rate(speech_rate)
    )
    audio = synthesizer.call(text)
    if not audio:
        raise ValueError("CosyVoice 未返回音频")
    return audio


def _clamp_cosy_rate(rate: float) -> float:
    """CosyVoice speech_rate 取值范围约 0.5~2.0"""
    return max(0.5, min(2.0, rate or 1.0))


def _nls_speech_rate(rate: float) -> int:
    """NLS speech_rate 取值 -500~500（近似百分比变速），1.0 倍速对应 0"""
    return max(-500, min(500, round(((rate or 1.0) - 1.0) * 100)))


async def _nls_tts_synthesize(text: str, voice: str, format: str = "mp3", speech_rate: int = 0) -> bytes:
    """NLS 智能语音交互 TTS（REST API，复用 AccessKey 凭证）"""
    token = await _get_nls_token()
    # NLS TTS REST API: text 需要在 URL 参数中
    from urllib.parse import quote
    encoded_text = quote(text)
    url = (
        f"{settings.NLS_GATEWAY}/stream/v1/tts"
        f"?appkey={settings.NLS_APP_KEY}&format={format}&sample_rate=16000"
        f"&voice={voice}&volume=50&speech_rate={speech_rate}&pitch_rate=0"
        f"&text={encoded_text}"
    )
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            url,
            headers={"X-NLS-Token": token},
        )
    if response.status_code != 200:
        raise ValueError(f"NLS TTS 失败: HTTP {response.status_code}, {response.text[:100]}")
    content_type = response.headers.get("content-type", "")
    if "audio" not in content_type and "octet" not in content_type:
        raise ValueError(f"NLS TTS 返回非音频: {content_type}")
    return response.content


@router.post("/tts")
async def text_to_speech(
    request: TTSRequest,
    current_user: User = Depends(get_current_user),
):
    """文本转语音（优先 NLS 智能语音交互，备用 CosyVoice），返回音频（带磁盘缓存）"""
    if not _tts_configured():
        raise HTTPException(
            status_code=503,
            detail={"code": "speech_not_configured", "message": "语音合成未配置"},
        )
    text = (request.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="文本不能为空")
    if len(text) > 300:
        text = text[:300]

    # 确定发声人
    voice = _voice_of(request.voice_type, request.voice)
    # NLS 英文发声人映射
    nls_voice = NLS_EN_VOICES.get("word") if request.voice_type == "en_word" else NLS_ZH_VOICES.get("zh_child", "Ailina")
    if request.voice:
        nls_voice = request.voice

    rate = request.rate or 1.0
    cache_key = hashlib.md5(f"tts::{nls_voice}::{rate}::{text}".encode()).hexdigest()
    TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = TTS_CACHE_DIR / f"{cache_key}.mp3"

    if not cache_file.exists():
        audio = None
        # 方案1：NLS 智能语音交互（优先，AccessKey 认证）
        if _nls_configured():
            try:
                audio = await _nls_tts_synthesize(text, nls_voice, speech_rate=_nls_speech_rate(rate))
            except Exception as exc:
                logger.warning("NLS TTS 失败，尝试 CosyVoice: %s", exc)

        # 方案2：CosyVoice（备用，需要标准 DashScope 密钥）
        if audio is None:
            api_key = _dashscope_api_key()
            if api_key and importlib.util.find_spec("dashscope"):
                try:
                    audio = await asyncio.to_thread(_cosyvoice_synthesize, text, voice, rate)
                except Exception as exc:
                    raise HTTPException(status_code=502, detail=f"语音合成失败: {exc}")

        if audio is None:
            raise HTTPException(status_code=502, detail="语音合成服务不可用")
        cache_file.write_bytes(audio)

    return FileResponse(cache_file, media_type="audio/mpeg", filename="tts.mp3")


def _language_hints(language: str) -> list[str]:
    if language == "en-us":
        return ["en"]
    if language == "zh-cn-en":
        return ["zh", "en"]
    return ["zh"]


def _sentences_to_text(sentences) -> str:
    if not sentences:
        return ""
    if isinstance(sentences, dict):
        return (sentences.get("text") or "").strip()
    if isinstance(sentences, list):
        parts = []
        for item in sentences:
            if isinstance(item, dict):
                t = (item.get("text") or "").strip()
                if t:
                    parts.append(t)
            elif isinstance(item, str) and item.strip():
                parts.append(item.strip())
        return "".join(parts).strip()
    return str(sentences).strip()


def _dashscope_asr_sync(wav_bytes: bytes, language: str) -> str:
    """Paraformer 本地文件同步识别（阻塞，需放线程池）。"""
    import dashscope
    from dashscope.audio.asr import Recognition

    api_key = _dashscope_api_key()
    dashscope.api_key = api_key
    # 与 CosyVoice 一致：默认公网域名；未设 workspace 专属域名时走官方默认
    path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp.write(wav_bytes)
            path = tmp.name
        recognition = Recognition(
            model=DASHSCOPE_ASR_MODEL,
            format="wav",
            sample_rate=16000,
            language_hints=_language_hints(language),
            callback=None,
        )
        result = recognition.call(path)
        if getattr(result, "status_code", None) != HTTPStatus.OK:
            msg = getattr(result, "message", None) or getattr(result, "code", None) or "识别失败"
            raise RuntimeError(str(msg))
        return _sentences_to_text(result.get_sentence())
    finally:
        if path:
            try:
                os.unlink(path)
            except OSError:
                pass


async def _nls_asr(wav_bytes: bytes, language: str) -> dict:
    token = await _get_nls_token()
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{settings.NLS_GATEWAY}/stream/v1/asr"
            f"?appkey={settings.NLS_APP_KEY}&format=wav&sample_rate=16000"
            f"&language={language}"
            "&enable_punctuation_prediction=false&enable_inverse_text_normalization=true",
            headers={
                "X-NLS-Token": token,
                "Content-Type": "application/octet-stream",
            },
            content=wav_bytes,
        )
    try:
        result = response.json()
    except Exception:
        raise HTTPException(status_code=502, detail="语音识别服务响应异常")
    if result.get("status") != 20000000:
        return {"success": False, "text": "", "message": result.get("message", "识别失败")}
    return {"success": True, "text": (result.get("result") or "").strip()}


@router.post("/asr")
async def speech_to_text(
    audio: UploadFile = File(...),
    language: str = Form("zh-cn"),  # zh-cn=中文普通话 / en-us=英文（与前端场景严格对应，避免英文被音译为中文）
    current_user: User = Depends(get_current_user),
):
    """一句话识别：16k 单声道 WAV -> 文本。优先百炼 Paraformer，NLS 降级。"""
    if not _asr_configured():
        raise HTTPException(
            status_code=503,
            detail={
                "code": "speech_not_configured",
                "message": "语音识别未配置：请设置 DASHSCOPE_API_KEY（或可用的 AI_API_KEY）",
            },
        )
    if language not in ("zh-cn", "en-us", "zh-cn-en"):
        raise HTTPException(status_code=400, detail="不支持的识别语言")
    data = await audio.read()
    if not data:
        raise HTTPException(status_code=400, detail="音频为空")
    if len(data) > 2 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="音频过大，请控制在几秒内")

    # 1) DashScope Paraformer
    if _dashscope_asr_configured():
        try:
            text = await asyncio.to_thread(_dashscope_asr_sync, data, language)
            if text:
                return {"success": True, "text": text}
            # 空结果再试 NLS（若有）
            logger.info("DashScope ASR 返回空文本，尝试 NLS 降级")
        except Exception as exc:
            logger.warning("DashScope ASR 失败，尝试 NLS 降级: %s", exc)

    # 2) NLS 一句话识别
    if _nls_configured():
        return await _nls_asr(data, language)

    return {"success": False, "text": "", "message": "识别失败，请重试或改用打字"}


@router.get("/status")
async def speech_status(current_user: User = Depends(get_current_user)):
    """语音可用性（前端启动时探测）：合成 / 识别 / 翻译独立降级。"""
    tts = _tts_configured()
    asr = _asr_configured()
    translate = _translate_configured()

    reasons = []
    if not tts:
        if not _nls_configured() and not _dashscope_api_key():
            if settings.AI_API_KEY.startswith("sk-sp-") and not settings.DASHSCOPE_API_KEY:
                reasons.append(
                    "TTS: 当前 AI_API_KEY 是 Token Plan 密钥(sk-sp-)，CosyVoice 需要标准 DashScope 密钥(sk-)，请配置 DASHSCOPE_API_KEY"
                )
            else:
                reasons.append("TTS: 未配置 DASHSCOPE_API_KEY / AI_API_KEY，且无 NLS")
        elif importlib.util.find_spec("dashscope") is None and not _nls_configured():
            reasons.append("TTS: 未安装 dashscope 依赖（pip install dashscope）")
    if not asr:
        if not _dashscope_api_key() and not _nls_configured():
            if settings.AI_API_KEY.startswith("sk-sp-") and not settings.DASHSCOPE_API_KEY:
                reasons.append(
                    "ASR: Token Plan 密钥(sk-sp-)不能用于 Paraformer，请配置 DASHSCOPE_API_KEY"
                )
            else:
                reasons.append("ASR: 未配置 DASHSCOPE_API_KEY（或可用 AI_API_KEY）且无 NLS")
        elif not _dashscope_asr_configured() and not _nls_configured():
            reasons.append("ASR: 未安装 dashscope 依赖（pip install dashscope）")
    if not translate:
        reasons.append("Translate: 未配置 AI_API_KEY，且无阿里云机器翻译凭证")

    return {
        "configured": tts,
        "tts": tts,
        "asr": asr,
        "translate": translate,
        "reasons": reasons,
        "en_voices": EN_VOICES,
        "zh_voices": ZH_VOICES,
    }


class TranslateRequest(BaseModel):
    text: str


async def _qwen_translate(text: str) -> str:
    api_key = _llm_api_key()
    if not api_key:
        raise RuntimeError("未配置 AI_API_KEY")
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{settings.AI_API_URL.rstrip('/')}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_MODEL,
                "messages": [
                    {"role": "system", "content": TRANSLATE_SYSTEM},
                    {"role": "user", "content": text},
                ],
                "temperature": 0.2,
                "max_tokens": 800,
            },
        )
    if response.status_code != 200:
        raise RuntimeError(f"Qwen 翻译失败: HTTP {response.status_code} {response.text[:200]}")
    data = response.json()
    content = (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()
    if not content:
        raise RuntimeError("Qwen 翻译返回空结果")
    # 偶发带引号，剥一层
    if len(content) >= 2 and content[0] == content[-1] and content[0] in "\"'“”":
        content = content[1:-1].strip()
    return content


async def _aliyun_mt_translate(text: str) -> str:
    params = {
        "AccessKeyId": settings.ALIYUN_ACCESS_KEY_ID,
        "Action": "TranslateGeneral",
        "Version": "2018-10-12",
        "Format": "JSON",
        "SignatureMethod": "HMAC-SHA1",
        "SignatureVersion": "1.0",
        "SignatureNonce": str(uuid.uuid4()),
        "Timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "FormatType": "text",
        "SourceLanguage": "zh",
        "TargetLanguage": "en",
        "SourceText": text,
        "Scene": "general",
    }
    query = "&".join(f"{_percent_encode(k)}={_percent_encode(v)}" for k, v in sorted(params.items()))
    signature = base64.b64encode(
        hmac.new(
            (settings.ALIYUN_ACCESS_KEY_SECRET + "&").encode(),
            ("POST&%2F&" + _percent_encode(query)).encode(),
            hashlib.sha1,
        ).digest()
    ).decode()
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(
            "https://mt.cn-hangzhou.aliyuncs.com/",
            data={**params, "Signature": signature},
        )
    data = response.json()
    translated = (data.get("Data") or {}).get("Translated")
    if response.is_error or str(data.get("Code")) != "200" or not translated:
        code = str(data.get("Code", "unknown"))
        if code in ("NoPermission", "Forbidden", "Forbidden.RAM"):
            raise HTTPException(
                502,
                "阿里云机器翻译权限不足（"
                + code
                + "）：请为服务端 AccessKey 所属 RAM 用户授予 AliyunMTFullAccess 权限，开通服务不等于授权",
            )
        raise RuntimeError(f"阿里云翻译失败（{code}）")
    return translated


@router.post("/translate")
async def translate_chinese(body: TranslateRequest, user: User = Depends(get_current_user)):
    """中文 → 英文。优先 Qwen，阿里云机器翻译降级。"""
    text = body.text.strip()
    if not text or len(text) > 1000:
        raise HTTPException(422, "请输入 1 到 1000 字的中文")
    if not _translate_configured():
        raise HTTPException(503, "尚未配置翻译能力：请设置 AI_API_KEY")

    if _llm_api_key():
        try:
            return {"text": await _qwen_translate(text)}
        except HTTPException:
            raise
        except Exception as exc:
            if not _mt_configured():
                logger.warning("Qwen 翻译失败且无 MT 降级: %s", exc)
                raise HTTPException(502, f"翻译失败：{exc}")
            logger.warning("Qwen 翻译失败，尝试阿里云机器翻译: %s", exc)

    if _mt_configured():
        try:
            return {"text": await _aliyun_mt_translate(text)}
        except HTTPException:
            raise
        except (httpx.HTTPError, ValueError, RuntimeError) as exc:
            raise HTTPException(502, f"翻译服务暂时不可用：{exc}")

    raise HTTPException(503, "尚未配置翻译能力：请设置 AI_API_KEY")
