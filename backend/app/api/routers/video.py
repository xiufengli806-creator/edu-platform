"""
视频跟读 API 路由

课程列表 -> 剧集列表(带学习状态) -> 逐句播放页(句子+进度)
- /file 支持 HTTP Range(206)，供 <video> 拖动 seek
- /progress 保存句级进度(listened + last_sentence_idx)
- /readalong 录音 -> ASR -> 单词级评测 -> 回写 best_score(复用 roleplay 评测逻辑)
"""
import os
import re
import mimetypes
from pathlib import Path
from typing import Optional, List

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, Request
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User, UserRole
from app.models.student import Student
from app.models.video import VideoCourse, VideoEpisode, VideoSentence, VideoProgress
# 复用课文角色扮演的 ASR + AI 单词级评测，保持单一事实源
from app.api.routers.roleplay import _evaluate_line, _asr_recognize

router = APIRouter(prefix="/video", tags=["视频跟读"])

UPLOADS_ROOT = Path(__file__).resolve().parent.parent.parent.parent / "uploads"

# 「已学完」判定阈值：每句都听过且每句跟读最高分 >= 该值
DONE_SCORE_THRESHOLD = 60


def _episode_thumb(video_path: Optional[str]) -> Optional[str]:
    """由剧集视频路径推导同名封面：videos/{series}/{stem}.mp4 -> /uploads/videos/covers/{stem}.jpg。

    封面文件已在入库阶段批量生成并放入 covers/ 目录，这里仅做存在性校验；
    缺失时返回 None，前端回退到集序占位。
    """
    if not video_path:
        return None
    stem = os.path.splitext(os.path.basename(video_path))[0]
    cover_rel = f"videos/covers/{stem}.jpg"
    if (UPLOADS_ROOT / cover_rel).exists():
        return f"/uploads/{cover_rel}"
    return None


# ============ 内部工具 ============

async def _get_student(current_user: User, db: AsyncSession) -> Student:
    if current_user.role not in (UserRole.STUDENT.value, UserRole.SUPERADMIN.value):
        raise HTTPException(status_code=403, detail="仅学生可使用视频跟读")
    student = (await db.execute(
        select(Student).where(Student.user_id == current_user.id)
    )).scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=400, detail="当前账号没有学生档案")
    return student


def _derive_status(sentence_count: int, states: Optional[dict]) -> str:
    """由句级进度推导学习状态：new / learning / done"""
    if not states or sentence_count <= 0:
        return "new"
    listened_all = True
    scored_all = True
    for i in range(sentence_count):
        st = states.get(str(i)) or {}
        if not st.get("listened"):
            listened_all = False
        if (st.get("best_score") or 0) < DONE_SCORE_THRESHOLD:
            scored_all = False
    if listened_all and scored_all:
        return "done"
    return "learning"


def _resolve_video_path(video_path: str) -> Path:
    """把相对 uploads 的视频路径解析为绝对路径，并做越权校验"""
    candidate = (UPLOADS_ROOT / video_path).resolve()
    if not str(candidate).startswith(str(UPLOADS_ROOT.resolve())):
        raise HTTPException(status_code=403, detail="非法路径")
    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="视频文件不存在")
    return candidate


def _parse_range(range_header: str, file_size: int):
    """解析 Range 头，返回 (start, end) 闭区间；无法解析返回 None"""
    if not range_header:
        return None
    m = re.match(r"bytes=(\d*)-(\d*)", range_header.strip())
    if not m:
        return None
    start_s, end_s = m.group(1), m.group(2)
    if start_s == "" and end_s == "":
        return None
    if start_s == "":  # 后缀范围 bytes=-N -> 最后 N 字节
        suffix = int(end_s)
        start = max(0, file_size - suffix)
        end = file_size - 1
    else:
        start = int(start_s)
        end = int(end_s) if end_s else file_size - 1
        end = min(end, file_size - 1)
    if start > end:
        return None
    return start, end


# ============ Schemas ============

class ProgressUpdate(BaseModel):
    last_sentence_idx: int = Field(0, ge=0)
    listened_indices: List[int] = Field(default_factory=list)  # 本次已完整播放过的句序号


# ============ 课程与剧集列表 ============

@router.get("/courses")
async def list_courses(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """课程列表（含该生各集状态汇总：total / done / learning）"""
    student = await _get_student(current_user, db)

    courses = (await db.execute(
        select(VideoCourse).order_by(VideoCourse.sort_order, VideoCourse.created_at)
    )).scalars().all()

    # 该生全部进度，按 episode 建索引
    progresses = (await db.execute(
        select(VideoProgress).where(VideoProgress.student_id == student.id)
    )).scalars().all()
    prog_map = {p.episode_id: p for p in progresses}

    result = []
    for c in courses:
        eps = (await db.execute(
            select(VideoEpisode).where(
                VideoEpisode.course_id == c.id, VideoEpisode.ready.is_(True)
            ).order_by(VideoEpisode.season, VideoEpisode.episode_no)
        )).scalars().all()
        done = learning = 0
        for ep in eps:
            st = _derive_status(ep.sentence_count or 0, prog_map.get(ep.id).sentence_states if ep.id in prog_map else None)
            if st == "done":
                done += 1
            elif st == "learning":
                learning += 1
        cover_url = f"/uploads/{c.cover_path}" if c.cover_path else None
        result.append({
            "id": c.id,
            "title": c.title,
            "series": c.series,
            "category": c.category,
            "status": c.status,
            "description": c.description,
            "cover_url": cover_url,
            "episode_count": len(eps),
            "season_count": len({ep.season or 1 for ep in eps}),
            "done_count": done,
            "learning_count": learning,
        })
    return {"courses": result}


@router.get("/courses/{course_id}/episodes")
async def list_episodes(
    course_id: str,
    filter: str = Query("all", pattern="^(all|done|learning|new)$"),
    season: Optional[int] = Query(None, ge=1),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """某课程的剧集列表 + 学习状态（可按 all/done/learning/new 过滤，可按季筛选）"""
    student = await _get_student(current_user, db)
    course = (await db.execute(
        select(VideoCourse).where(VideoCourse.id == course_id)
    )).scalar_one_or_none()
    if not course:
        raise HTTPException(status_code=404, detail="课程不存在")

    stmt = select(VideoEpisode).where(
        VideoEpisode.course_id == course_id, VideoEpisode.ready.is_(True)
    )
    if season is not None:
        stmt = stmt.where(VideoEpisode.season == season)
    eps = (await db.execute(
        stmt.order_by(VideoEpisode.season, VideoEpisode.episode_no)
    )).scalars().all()
    progresses = (await db.execute(
        select(VideoProgress).where(VideoProgress.student_id == student.id)
    )).scalars().all()
    prog_map = {p.episode_id: p for p in progresses}

    items = []
    # 季汇总：[{season, episode_count}]（不受 status 过滤影响，供前端做季切换）
    all_eps = (await db.execute(
        select(VideoEpisode).where(
            VideoEpisode.course_id == course_id, VideoEpisode.ready.is_(True)
        ).order_by(VideoEpisode.season, VideoEpisode.episode_no)
    )).scalars().all()
    season_counters: dict = {}
    for ep in all_eps:
        season_counters[ep.season or 1] = season_counters.get(ep.season or 1, 0) + 1
    seasons = [{"season": s, "episode_count": n} for s, n in sorted(season_counters.items())]

    for ep in eps:
        prog = prog_map.get(ep.id)
        status = _derive_status(ep.sentence_count or 0, prog.sentence_states if prog else None)
        if filter != "all" and status != filter:
            continue
        items.append({
            "id": ep.id,
            "season": ep.season or 1,
            "episode_no": ep.episode_no,
            "title": ep.title,
            "duration_ms": ep.duration_ms,
            "sentence_count": ep.sentence_count,
            "status": status,
            "last_sentence_idx": prog.last_sentence_idx if prog else 0,
            "thumbnail_url": _episode_thumb(ep.video_path),
        })
    return {
        "course": {"id": course.id, "title": course.title, "series": course.series},
        "seasons": seasons,
        "episodes": items,
    }


# ============ 剧集详情（句子 + 我的进度） ============

@router.get("/episodes/{episode_id}")
async def get_episode(
    episode_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """剧集详情：逐句数组 + 我的句级进度 + 视频播放地址"""
    student = await _get_student(current_user, db)
    ep = (await db.execute(
        select(VideoEpisode).where(VideoEpisode.id == episode_id)
    )).scalar_one_or_none()
    if not ep:
        raise HTTPException(status_code=404, detail="剧集不存在")

    sentences = (await db.execute(
        select(VideoSentence).where(VideoSentence.episode_id == episode_id).order_by(VideoSentence.idx)
    )).scalars().all()
    prog = (await db.execute(
        select(VideoProgress).where(
            VideoProgress.student_id == student.id, VideoProgress.episode_id == episode_id
        )
    )).scalar_one_or_none()

    course = (await db.execute(
        select(VideoCourse).where(VideoCourse.id == ep.course_id)
    )).scalar_one_or_none()

    return {
        "id": ep.id,
        "course_id": ep.course_id,
        "course_title": course.title if course else "",
        "season": ep.season or 1,
        "episode_no": ep.episode_no,
        "title": ep.title,
        "duration_ms": ep.duration_ms,
        # 主：nginx/后端静态直出（原生播放器/老内核 WebView 对静态 Range 支持最稳）；
        # 回退：Python 流式端点，供静态不可用时兜底。
        "video_url": f"/uploads/{ep.video_path.lstrip('/')}" if ep.video_path else f"/api/v1/video/episodes/{ep.id}/file",
        "video_url_fallback": f"/api/v1/video/episodes/{ep.id}/file",
        "status": _derive_status(ep.sentence_count or 0, prog.sentence_states if prog else None),
        "last_sentence_idx": prog.last_sentence_idx if prog else 0,
        "sentence_states": (prog.sentence_states if prog and prog.sentence_states else {}),
        "sentences": [
            {"idx": s.idx, "start_ms": s.start_ms, "end_ms": s.end_ms, "en": s.en, "zh": s.zh}
            for s in sentences
        ],
    }


# ============ 视频文件（HTTP Range / 206） ============

@router.api_route("/episodes/{episode_id}/file", methods=["GET", "HEAD"])
async def stream_video(episode_id: str, request: Request, db: AsyncSession = Depends(get_db)):
    """支持 Range 的视频流端点，供 <video> 拖动 seek。视频非敏感资源，不鉴权。"""
    ep = (await db.execute(
        select(VideoEpisode).where(VideoEpisode.id == episode_id)
    )).scalar_one_or_none()
    if not ep:
        raise HTTPException(status_code=404, detail="剧集不存在")

    file_path = _resolve_video_path(ep.video_path)
    file_size = file_path.stat().st_size
    content_type = mimetypes.guess_type(str(file_path))[0] or "video/mp4"

    if request.method == "HEAD":
        return FileResponse(file_path, media_type=content_type,
                            headers={"Accept-Ranges": "bytes", "Content-Length": str(file_size)})

    range_header = request.headers.get("range") or request.headers.get("Range")
    rng = _parse_range(range_header, file_size)

    def _iter(path: Path, start: int, end: int, chunk: int = 1024 * 1024):
        with open(path, "rb") as f:
            f.seek(start)
            remaining = end - start + 1
            while remaining > 0:
                data = f.read(min(chunk, remaining))
                if not data:
                    break
                remaining -= len(data)
                yield data

    if rng is None:
        # 无 Range：整文件返回
        resp = FileResponse(file_path, media_type=content_type, headers={"Accept-Ranges": "bytes"})
        return resp

    start, end = rng
    headers = {
        "Content-Range": f"bytes {start}-{end}/{file_size}",
        "Accept-Ranges": "bytes",
        "Content-Length": str(end - start + 1),
        "Cache-Control": "public, max-age=3600",
    }
    return StreamingResponse(_iter(file_path, start, end), status_code=206, headers=headers, media_type=content_type)


# ============ 进度保存 ============

@router.post("/episodes/{episode_id}/progress")
async def save_progress(
    episode_id: str,
    data: ProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """保存句级进度：更新 last_sentence_idx，并把 listened_indices 标为已听（保留既有 best_score）"""
    student = await _get_student(current_user, db)
    ep = (await db.execute(
        select(VideoEpisode).where(VideoEpisode.id == episode_id)
    )).scalar_one_or_none()
    if not ep:
        raise HTTPException(status_code=404, detail="剧集不存在")

    prog = (await db.execute(
        select(VideoProgress).where(
            VideoProgress.student_id == student.id, VideoProgress.episode_id == episode_id
        )
    )).scalar_one_or_none()
    if not prog:
        prog = VideoProgress(student_id=student.id, episode_id=episode_id, sentence_states={})
        db.add(prog)
        await db.flush()

    states = dict(prog.sentence_states or {})
    for idx in data.listened_indices:
        if 0 <= idx < (ep.sentence_count or 0) or idx == data.last_sentence_idx:
            key = str(idx)
            st = dict(states.get(key) or {})
            st["listened"] = True
            states[key] = st
    prog.sentence_states = states
    prog.last_sentence_idx = max(0, data.last_sentence_idx)

    # JSON 列原地修改需显式标记
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(prog, "sentence_states")
    await db.commit()

    return {
        "last_sentence_idx": prog.last_sentence_idx,
        "status": _derive_status(ep.sentence_count or 0, states),
    }


# ============ AI 跟读评测 ============

@router.post("/episodes/{episode_id}/sentences/{idx}/readalong")
async def readalong(
    episode_id: str,
    idx: int,
    audio: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交某句跟读录音 -> ASR -> 单词级评测 -> 回写 best_score 与 listened"""
    student = await _get_student(current_user, db)
    ep = (await db.execute(
        select(VideoEpisode).where(VideoEpisode.id == episode_id)
    )).scalar_one_or_none()
    if not ep:
        raise HTTPException(status_code=404, detail="剧集不存在")

    sentence = (await db.execute(
        select(VideoSentence).where(
            VideoSentence.episode_id == episode_id, VideoSentence.idx == idx
        )
    )).scalar_one_or_none()
    if not sentence:
        raise HTTPException(status_code=404, detail="句子不存在")

    audio_data = await audio.read()

    # ASR（英文识别）
    asr_text = ""
    if settings.NLS_APP_KEY and settings.ALIYUN_ACCESS_KEY_ID:
        try:
            asr_text = await _asr_recognize(audio_data)
        except Exception:
            asr_text = ""

    # 目标词：从英文句提取（去标点）
    target_words = re.findall(r"[A-Za-z']+", sentence.en or "")
    eval_result = await _evaluate_line(sentence.en or "", target_words, asr_text)
    score01 = float(eval_result.get("score", 0.0) or 0.0)
    score100 = round(score01 * 100)

    # 回写进度
    prog = (await db.execute(
        select(VideoProgress).where(
            VideoProgress.student_id == student.id, VideoProgress.episode_id == episode_id
        )
    )).scalar_one_or_none()
    if not prog:
        prog = VideoProgress(student_id=student.id, episode_id=episode_id, sentence_states={})
        db.add(prog)
        await db.flush()
    states = dict(prog.sentence_states or {})
    key = str(idx)
    st = dict(states.get(key) or {})
    st["listened"] = True
    st["best_score"] = max(int(st.get("best_score") or 0), score100)
    states[key] = st
    prog.sentence_states = states
    from sqlalchemy.orm.attributes import flag_modified
    flag_modified(prog, "sentence_states")
    await db.commit()

    return {
        "idx": idx,
        "asr_text": asr_text,
        "word_results": eval_result.get("word_results", []),
        "score": score100,
        "best_score": st["best_score"],
        "status": _derive_status(ep.sentence_count or 0, states),
        "feedback": "太棒了！" if score01 >= 0.8 else ("不错哦！" if score01 >= 0.5 else "再试一次，你可以的！"),
    }
