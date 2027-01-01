"""
课文角色扮演 API 路由（Phase 3D）

课文列表/详情 -> 开始会话 -> 逐句录音评测(ASR+AI单词级比对) -> 完成会话(错词回流词卡) -> 复盘
"""
import json
import re
import uuid
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User, UserRole
from app.models.student import Student
from app.models.knowledge_point import KnowledgePoint
from app.models.roleplay import RoleplayRecord
from app.models.wordcard import WordCardRecord
from app.services.mastery_service import MasteryService

router = APIRouter(prefix="/roleplay", tags=["roleplay"])

UPLOAD_DIR = Path(__file__).resolve().parent.parent.parent.parent / "uploads" / "roleplay"


# ============ Schemas ============

class StartRequest(BaseModel):
    text_id: str  # knowledge_point id
    role_id: str  # 学生扮演的角色
    difficulty: str = "read"  # read / hint / blind


# ============ 内部工具 ============

async def _get_student(current_user: User, db: AsyncSession) -> Student:
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅学生可使用角色扮演")
    result = await db.execute(select(Student).where(Student.user_id == current_user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=400, detail="当前账号没有学生档案")
    return student


def _parse_dialogue(kp: KnowledgePoint) -> Optional[dict]:
    raw = kp.content_items
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return None
    if isinstance(raw, dict) and "lines" in raw:
        return raw
    return None


async def _get_own_session(session_id: str, student: Student, db: AsyncSession) -> RoleplayRecord:
    result = await db.execute(
        select(RoleplayRecord).where(
            RoleplayRecord.id == session_id,
            RoleplayRecord.student_id == student.id,
        )
    )
    record = result.scalar_one_or_none()
    if not record:
        raise HTTPException(status_code=404, detail="会话不存在")
    return record


# ============ 课文列表与详情 ============

@router.get("/texts")
async def list_texts(
    level: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """可用课文列表（按 level/unit 筛选）"""
    query = select(KnowledgePoint).where(
        KnowledgePoint.subject == "EN",
        KnowledgePoint.dimension == "text",
    )
    if level:
        query = query.where(KnowledgePoint.level == level)
    query = query.order_by(KnowledgePoint.unit, KnowledgePoint.name)

    result = await db.execute(query)
    kps = result.scalars().all()

    student = await _get_student(current_user, db)

    # 查最近成绩
    score_result = await db.execute(
        select(RoleplayRecord.knowledge_point_id, func.max(RoleplayRecord.total_score))
        .where(RoleplayRecord.student_id == student.id, RoleplayRecord.completed_at.isnot(None))
        .group_by(RoleplayRecord.knowledge_point_id)
    )
    score_map = {row[0]: row[1] for row in score_result.all()}

    texts = []
    for kp in kps:
        dialogue = _parse_dialogue(kp)
        if not dialogue:
            continue
        roles = [r for r in dialogue.get("roles", []) if not r.get("is_narrator")]
        texts.append({
            "id": kp.id,
            "title": dialogue.get("title", kp.name),
            "unit": kp.unit,
            "level": kp.level,
            "role_count": len(roles),
            "line_count": len(dialogue.get("lines", [])),
            "roles": roles,
            "last_score": score_map.get(kp.id),
        })

    return {"texts": texts}


@router.get("/texts/{text_id}")
async def get_text(
    text_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """课文详情（对话脚本 + 角色列表）"""
    result = await db.execute(select(KnowledgePoint).where(KnowledgePoint.id == text_id))
    kp = result.scalar_one_or_none()
    if not kp:
        raise HTTPException(status_code=404, detail="课文不存在")

    dialogue = _parse_dialogue(kp)
    if not dialogue:
        raise HTTPException(status_code=400, detail="课文数据异常")

    return {
        "id": kp.id,
        "title": dialogue.get("title", kp.name),
        "unit": kp.unit,
        "level": kp.level,
        "roles": dialogue.get("roles", []),
        "lines": dialogue.get("lines", []),
    }


# ============ 会话管理 ============

@router.post("/start")
async def start_session(
    request: StartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """开始角色扮演会话"""
    student = await _get_student(current_user, db)

    # 校验课文
    result = await db.execute(select(KnowledgePoint).where(KnowledgePoint.id == request.text_id))
    kp = result.scalar_one_or_none()
    if not kp:
        raise HTTPException(status_code=404, detail="课文不存在")

    dialogue = _parse_dialogue(kp)
    if not dialogue:
        raise HTTPException(status_code=400, detail="课文数据异常")

    # 校验角色
    role_ids = [r["id"] for r in dialogue.get("roles", []) if not r.get("is_narrator")]
    if request.role_id not in role_ids:
        raise HTTPException(status_code=400, detail="无效的角色选择")

    if request.difficulty not in ("read", "hint", "blind"):
        raise HTTPException(status_code=400, detail="无效的难度")

    session = RoleplayRecord(
        student_id=student.id,
        knowledge_point_id=request.text_id,
        role_id=request.role_id,
        difficulty=request.difficulty,
        sentence_results=[],
        recordings_dir=f"roleplay/{uuid.uuid4()}",
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    # 创建录音目录
    rec_dir = UPLOAD_DIR.parent / session.recordings_dir
    rec_dir.mkdir(parents=True, exist_ok=True)

    return {
        "session_id": session.id,
        "title": dialogue.get("title", kp.name),
        "roles": dialogue.get("roles", []),
        "lines": dialogue.get("lines", []),
        "role_id": request.role_id,
        "difficulty": request.difficulty,
    }


# ============ 逐句评测 ============

async def _evaluate_line(
    expected_en: str,
    target_words: List[str],
    asr_text: str,
) -> dict:
    """ASR + AI 单词级比对评测

    优先用 AI（通义千问）做语义宽松判定；AI 不可用时退化为简单字符串匹配。
    """
    if not target_words:
        return {"word_results": [], "score": 1.0}

    # ASR 没听到任何内容：直接判漏读，不交给 AI（从宽 prompt 会把空输入也判对）
    if not (asr_text or "").strip():
        return {
            "word_results": [{"word": w, "status": "missing"} for w in target_words],
            "score": 0.0,
        }

    # 尝试 AI 评测
    if settings.AI_API_KEY:
        try:
            return await _ai_evaluate(expected_en, target_words, asr_text)
        except Exception:
            pass

    # 降级：简单字符串匹配
    asr_lower = (asr_text or "").lower().strip()
    word_results = []
    for w in target_words:
        w_lower = w.lower()
        if w_lower in asr_lower:
            word_results.append({"word": w, "status": "correct"})
        else:
            word_results.append({"word": w, "status": "wrong", "recognized_as": ""})
    correct = sum(1 for wr in word_results if wr["status"] == "correct")
    score = correct / len(target_words) if target_words else 1.0
    return {"word_results": word_results, "score": score}


async def _ai_evaluate(expected_en: str, target_words: List[str], asr_text: str) -> dict:
    """通义千问单词级语义比对"""
    import httpx

    prompt = f"""一个小学低年级孩子在练习英语朗读。请比对标准台词和孩子实际说出的内容。

标准台词：{expected_en}
孩子说的（ASR识别，可能有误差）：{asr_text}
需要评测的单词：{json.dumps(target_words)}

判定原则（从宽，面向低年级儿童）：
1. 单词发音正确或近似即算 correct（ASR 识别可能有偏差）
2. 完全没说到或识别为完全不相关的词算 wrong
3. 单词被漏掉算 missing

严格按以下 JSON 输出，不要其他内容：
```json
{{"word_results": [{{"word": "xxx", "status": "correct或wrong或missing", "recognized_as": "ASR识别出的近似词（wrong时填）"}}]}}
```"""

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{settings.AI_API_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_MODEL,
                "messages": [
                    {"role": "system", "content": "你是耐心的英语发音评测老师，判定从宽，鼓励为主。只输出JSON。"},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.1,
                "max_tokens": 500,
            },
        )

    content = response.json()["choices"][0]["message"]["content"]
    match = re.search(r'\{[\s\S]*\}', content)
    data = json.loads(match.group(0)) if match else {}
    word_results = data.get("word_results", [])

    # 校验
    valid = {"correct", "wrong", "missing"}
    for wr in word_results:
        if wr.get("status") not in valid:
            wr["status"] = "wrong"

    correct = sum(1 for wr in word_results if wr["status"] == "correct")
    score = correct / len(target_words) if target_words else 1.0
    return {"word_results": word_results, "score": score}


@router.post("/session/{session_id}/line")
async def submit_line(
    session_id: str,
    line_index: int = Form(...),
    audio: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交一句录音 → ASR识别 → AI评测 → 返回结果"""
    student = await _get_student(current_user, db)
    session = await _get_own_session(session_id, student, db)

    if session.completed_at:
        raise HTTPException(status_code=400, detail="会话已完成")

    # 读对话数据
    result = await db.execute(select(KnowledgePoint).where(KnowledgePoint.id == session.knowledge_point_id))
    kp = result.scalar_one_or_none()
    if not kp:
        raise HTTPException(status_code=404, detail="课文不存在")
    dialogue = _parse_dialogue(kp)
    if not dialogue:
        raise HTTPException(status_code=400, detail="课文数据异常")

    lines = dialogue.get("lines", [])
    if line_index < 0 or line_index >= len(lines):
        raise HTTPException(status_code=400, detail="无效的句序")

    line = lines[line_index]
    if line["role"] != session.role_id:
        raise HTTPException(status_code=400, detail="这不是你的台词哦")

    # 保存录音
    rec_dir = UPLOAD_DIR.parent / (session.recordings_dir or f"roleplay/{session_id}")
    rec_dir.mkdir(parents=True, exist_ok=True)
    rec_file = rec_dir / f"line_{line_index}.wav"
    audio_data = await audio.read()
    rec_file.write_bytes(audio_data)

    # ASR 识别
    asr_text = ""
    if settings.NLS_APP_KEY and settings.ALIYUN_ACCESS_KEY_ID:
        try:
            asr_text = await _asr_recognize(audio_data)
        except Exception:
            asr_text = ""

    # AI 评测
    target_words = line.get("target_words", [])
    eval_result = await _evaluate_line(line["en"], target_words, asr_text)

    # 构造句子结果
    sentence_result = {
        "line_index": line_index,
        "role": session.role_id,
        "en": line["en"],
        "asr_text": asr_text,
        "word_results": eval_result["word_results"],
        "score": eval_result["score"],
        "recording_file": f"{session.recordings_dir}/line_{line_index}.wav",
        "attempts": 1,
    }

    # 检查是否需要重试
    retry = eval_result["score"] < 0.5

    # 更新会话
    from sqlalchemy.orm.attributes import flag_modified
    sentence_results = list(session.sentence_results or [])
    # 同一句覆盖之前的结果
    sentence_results = [sr for sr in sentence_results if sr.get("line_index") != line_index]
    sentence_results.append(sentence_result)
    session.sentence_results = sentence_results
    flag_modified(session, "sentence_results")
    await db.commit()

    return {
        "line_index": line_index,
        "asr_text": asr_text,
        "word_results": eval_result["word_results"],
        "score": eval_result["score"],
        "retry": retry,
        "feedback": "太棒了！" if eval_result["score"] >= 0.8 else (
            "不错哦！" if eval_result["score"] >= 0.5 else "再试一次，你可以的！"
        ),
    }


async def _asr_recognize(audio_data: bytes) -> str:
    """调用阿里云 NLS 一句话识别"""
    import base64
    import hashlib
    import hmac
    import time
    import httpx

    from app.api.routers.speech import _get_nls_token

    token = await _get_nls_token()
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            f"{settings.NLS_GATEWAY}/stream/v1/asr"
            f"?appkey={settings.NLS_APP_KEY}&format=wav&sample_rate=16000"
            "&language=en-us"  # 角色扮演朗读英文台词，必须用英文识别模型，否则英文会被音译为中文
            "&enable_punctuation_prediction=false&enable_inverse_text_normalization=true",
            headers={
                "X-NLS-Token": token,
                "Content-Type": "application/octet-stream",
            },
            content=audio_data,
        )
    result = response.json()
    if result.get("status") == 20000000:
        return (result.get("result") or "").strip()
    return ""


# ============ TTS（系统角色台词） ============

@router.get("/session/{session_id}/tts/{line_index}")
async def get_line_tts(
    session_id: str,
    line_index: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取某句标准发音（系统角色台词 TTS），返回 mp3"""
    student = await _get_student(current_user, db)
    session = await _get_own_session(session_id, student, db)

    result = await db.execute(select(KnowledgePoint).where(KnowledgePoint.id == session.knowledge_point_id))
    kp = result.scalar_one_or_none()
    if not kp:
        raise HTTPException(status_code=404, detail="课文不存在")
    dialogue = _parse_dialogue(kp)
    if not dialogue:
        raise HTTPException(status_code=400, detail="课文数据异常")

    lines = dialogue.get("lines", [])
    if line_index < 0 or line_index >= len(lines):
        raise HTTPException(status_code=400, detail="无效的句序")

    line = lines[line_index]
    text = line["en"]

    # TTS 合成（复用 speech.py 的缓存逻辑）
    from app.api.routers.speech import _tts_configured, _voice_of, _cosyvoice_synthesize, TTS_CACHE_DIR
    import asyncio
    import hashlib

    if not _tts_configured():
        raise HTTPException(status_code=503, detail="语音合成未配置")

    voice = _voice_of("en_word")
    cache_key = hashlib.md5(f"cosyvoice::{voice}::{text}".encode()).hexdigest()
    TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = TTS_CACHE_DIR / f"{cache_key}.mp3"

    if not cache_file.exists():
        try:
            audio = await asyncio.to_thread(_cosyvoice_synthesize, text, voice)
        except Exception as exc:
            raise HTTPException(status_code=502, detail=f"语音合成失败: {exc}")
        cache_file.write_bytes(audio)

    return FileResponse(cache_file, media_type="audio/mpeg", filename="tts.mp3")


# ============ 完成会话 ============

@router.post("/session/{session_id}/finish")
async def finish_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """完成会话 → 计算总分 + 错词回流词卡"""
    student = await _get_student(current_user, db)
    session = await _get_own_session(session_id, student, db)

    if session.completed_at:
        raise HTTPException(status_code=400, detail="会话已完成")

    sentence_results = list(session.sentence_results or [])

    # 总分
    scores = [sr.get("score", 0) for sr in sentence_results]
    total_score = sum(scores) / len(scores) if scores else 0.0

    # 错词汇总
    wrong_words = []
    seen = set()
    for sr in sentence_results:
        for wr in sr.get("word_results", []):
            if wr.get("status") != "correct":
                w = wr["word"].lower()
                if w not in seen:
                    seen.add(w)
                    wrong_words.append({"word": wr["word"], "line_index": sr.get("line_index")})

    session.total_score = total_score
    session.wrong_words = wrong_words
    session.completed_at = datetime.utcnow()

    # 课文完成度与句子表现写入课文知识点的掌握记录（统一走 MasteryService 通道）
    if total_score >= 0.8:
        is_correct, confidence = 1, "sure"
    elif total_score >= 0.5:
        is_correct, confidence = 1, "unsure"
    else:
        is_correct, confidence = 0, "unsure"
    await MasteryService.record_event(db, student.id, session.knowledge_point_id, is_correct, confidence)

    await db.commit()

    # 错词回流词卡：找到对应 vocabulary 知识点，创建/更新 unknown 级别记录
    if wrong_words:
        await _enqueue_wrong_words(db, student.id, session.knowledge_point_id, wrong_words)

    return {
        "total_score": round(total_score, 2),
        "wrong_words": wrong_words,
        "sentence_count": len(sentence_results),
    }


async def _enqueue_wrong_words(
    db: AsyncSession,
    student_id: str,
    text_kp_id: str,
    wrong_words: List[dict],
):
    """将错词写入词卡记录（unknown 级别，next_review_at=now 使其立即可复习）"""
    # 查找该 Unit 的 vocabulary 知识点
    result = await db.execute(
        select(KnowledgePoint).where(
            KnowledgePoint.id == text_kp_id,
        )
    )
    text_kp = result.scalar_one_or_none()
    if not text_kp:
        return

    # 找同 unit 的 vocabulary 知识点
    vocab_result = await db.execute(
        select(KnowledgePoint).where(
            KnowledgePoint.subject == "EN",
            KnowledgePoint.dimension == "vocabulary",
            KnowledgePoint.level == text_kp.level,
            KnowledgePoint.unit == text_kp.unit,
        )
    )
    vocab_kps = vocab_result.scalars().all()
    if not vocab_kps:
        return

    now = datetime.utcnow()
    wrong_set = {ww["word"].lower() for ww in wrong_words}

    for vocab_kp in vocab_kps:
        items = vocab_kp.content_items
        if isinstance(items, str):
            try:
                items = json.loads(items)
            except (ValueError, TypeError):
                continue
        if not isinstance(items, list):
            continue

        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            word = str(item.get("text", "")).strip().lower()
            if word in wrong_set:
                # 创建或更新词卡记录为 unknown
                existing = await db.execute(
                    select(WordCardRecord).where(
                        WordCardRecord.student_id == student_id,
                        WordCardRecord.knowledge_point_id == vocab_kp.id,
                        WordCardRecord.item_index == idx,
                    )
                )
                record = existing.scalar_one_or_none()
                if record:
                    if record.mastery_level in ("instant", "hint1"):
                        record.mastery_level = "unknown"
                        record.next_review_at = now
                        record.updated_at = now
                else:
                    record = WordCardRecord(
                        student_id=student_id,
                        knowledge_point_id=vocab_kp.id,
                        item_index=idx,
                        word=str(item.get("text", "")).strip(),
                        mastery_level="unknown",
                        next_review_at=now,
                        last_learned_at=now,
                    )
                    db.add(record)

    try:
        await db.commit()
    except Exception:
        await db.rollback()


# ============ 复盘 ============

@router.get("/session/{session_id}/review")
async def get_review(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """复盘数据（逐句结果 + 录音文件 URL）"""
    student = await _get_student(current_user, db)
    session = await _get_own_session(session_id, student, db)

    result = await db.execute(select(KnowledgePoint).where(KnowledgePoint.id == session.knowledge_point_id))
    kp = result.scalar_one_or_none()
    if not kp:
        raise HTTPException(status_code=404, detail="课文不存在")
    dialogue = _parse_dialogue(kp)
    if not dialogue:
        raise HTTPException(status_code=400, detail="课文数据异常")

    lines = dialogue.get("lines", [])
    sentence_results = list(session.sentence_results or [])

    # 合并对话脚本和评测结果
    sr_map = {sr["line_index"]: sr for sr in sentence_results}
    review_lines = []
    for i, line in enumerate(lines):
        sr = sr_map.get(i, {})
        review_lines.append({
            "line_index": i,
            "role": line["role"],
            "en": line["en"],
            "zh": line.get("zh", ""),
            "asr_text": sr.get("asr_text", ""),
            "word_results": sr.get("word_results", []),
            "score": sr.get("score"),
            "recording_file": sr.get("recording_file"),
            "attempts": sr.get("attempts", 0),
        })

    return {
        "session_id": session.id,
        "title": dialogue.get("title", kp.name),
        "role_id": session.role_id,
        "difficulty": session.difficulty,
        "total_score": session.total_score,
        "wrong_words": session.wrong_words or [],
        "completed_at": session.completed_at.isoformat() if session.completed_at else None,
        "lines": review_lines,
        "roles": dialogue.get("roles", []),
    }


# ============ 录音文件下载 ============

@router.get("/recordings/{file_path:path}")
async def get_recording(
    file_path: str,
    current_user: User = Depends(get_current_user),
):
    """录音文件下载"""
    safe_path = Path(file_path)
    # 安全检查：只允许 roleplay/ 下的文件
    if ".." in file_path or not file_path.startswith("roleplay/"):
        raise HTTPException(status_code=403, detail="禁止访问")

    full_path = UPLOAD_DIR.parent / safe_path
    if not full_path.exists():
        raise HTTPException(status_code=404, detail="录音文件不存在")

    return FileResponse(full_path, media_type="audio/wav", filename=safe_path.name)
