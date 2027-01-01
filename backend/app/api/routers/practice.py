"""
英语随手练 API 路由（Phase 3A）

闭环骨架：发起练习(题库抽题) -> 一屏一题作答(带自信度) -> 提交判分
        -> 三路写回(四态画像/错题本/会话明细) -> 复盘页聚合 -> 薄弱回流(overview)
题目只从「生成→审核→入库」流程产出的题库中抽取，不做在线 AI 即时出题；
错因诊断复用 submissions 的诊断提示词（交互类能力，非试题生成）。
"""
import json
from datetime import datetime
from typing import Optional, List, Dict

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, or_, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm.attributes import flag_modified

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User, UserRole
from app.models.student import Student
from app.models.question import Question, QuestionKnowledgePoint
from app.models.knowledge_point import KnowledgePoint
from app.models.cognition import KnowledgePointMastery
from app.models.mistake_record import MistakeRecord
from app.models.practice import PracticeSession
from app.services.mastery_service import MasteryService

router = APIRouter(prefix="/practice", tags=["practice"])

# 随手练抽取的题型：选择 + 判断 + 填空（judgment 随样板模板接入；fill_blank 低频，单次练习占比受 MAX_FILL_BLANK_RATIO 约束）
PRACTICE_QUESTION_TYPES = ["choice", "judgment", "fill_blank"]
# fill_blank 在单次抽题中的占比上限（≤10%）：填空题仅作点缀，不喧宾夺主
MAX_FILL_BLANK_RATIO = 0.1
# 3A 开放的知识点维度
PRACTICE_DIMENSIONS = ["grammar", "pattern", "vocabulary"]

DIMENSION_LABELS = {"grammar": "语法", "pattern": "句型", "vocabulary": "词汇"}
STATUS_LABELS = {"mastered": "真会", "false_mastery": "假会", "fuzzy": "模糊", "blank": "空白"}


# ============ Schemas ============

class SessionCreateRequest(BaseModel):
    knowledge_point_ids: List[str] = Field(..., min_length=1, max_length=3)
    question_count: int = Field(5, ge=3, le=10)


class AnswerItemIn(BaseModel):
    question_id: str
    answer: str
    confidence: Optional[str] = None  # sure/unsure/unknown; null视为sure


class SessionSubmitRequest(BaseModel):
    answers: List[AnswerItemIn]


# ============ 内部工具 ============

async def _get_student(current_user: User, db: AsyncSession) -> Student:
    """取当前登录用户的学生档案（练习数据均挂在 students.id 上）"""
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅学生可使用")
    result = await db.execute(select(Student).where(Student.user_id == current_user.id))
    student = result.scalar_one_or_none()
    if not student:
        # 超管或学生账号缺少档案时自动创建，避免 VAL-001 报错
        import uuid
        from app.services import policy_service as _pol
        student = Student(
            id=uuid.uuid4().hex[:36],
            user_id=current_user.id,
            grade=current_user.grade if hasattr(current_user, 'grade') else None,
            region_id=_pol.default_region_id(),
            region_year_id=_pol.default_year_id(),
        )
        db.add(student)
        await db.commit()
        await db.refresh(student)
    return student


async def _get_own_session(session_id: str, student: Student, db: AsyncSession) -> PracticeSession:
    result = await db.execute(
        select(PracticeSession).where(
            PracticeSession.id == session_id,
            PracticeSession.student_id == student.id,
            PracticeSession.subject == "EN",
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="练习不存在")
    return session


def _judge_answer(question: Question, student_answer: str) -> int:
    """选择/判断/填空题判分，返回 1=对 0=错"""
    correct = str((question.answer or {}).get("correct", "")).strip()
    student = str(student_answer or "").strip()
    if question.question_type == "judgment":
        true_set = {"对", "正确", "TRUE", "T", "√", "YES", "Y"}
        false_set = {"错", "错误", "FALSE", "F", "×", "X", "NO", "N"}

        def norm(v: str) -> str:
            u = v.upper()
            if u in true_set or v in true_set:
                return "T"
            if u in false_set or v in false_set:
                return "F"
            return u
        return 1 if norm(correct) == norm(student) else 0
    if question.question_type == "fill_blank":
        # 填空题：精确匹配（忽略首尾空格，不区分大小写）
        return 1 if correct.lower() == student.lower() and correct and student else 0
    # choice：取答案首个选项字母比较（兼容 "A" / "A. am" 两种形式）
    return 1 if correct.upper()[:1] == student.upper()[:1] and correct and student else 0


def _signal_of(is_correct: int, confidence: Optional[str]) -> str:
    """复盘信号：自信地错(假会) / 蒙对 / 对但不稳 / 普通"""
    if is_correct == 0 and confidence in (None, "sure"):
        return "confident_wrong"
    if is_correct == 1 and confidence == "unknown":
        return "lucky_guess"
    # 对 + 犹豫/没底 → 假会或不稳线索，进入重点复盘
    if is_correct == 1 and confidence in ("hesitant", "unsure"):
        return "unstable_correct"
    return "normal"


async def _upsert_mistake(
    db: AsyncSession,
    student_id: str,
    question: Question,
    student_answer: str,
    session_id: str,
    confidence: Optional[str],
    entry_reason: str,
):
    """错题入本（沿用作业批改的规则：答错优先级高于蒙对）"""
    existing = await db.execute(
        select(MistakeRecord).where(
            MistakeRecord.student_id == student_id,
            MistakeRecord.question_id == question.id,
        )
    )
    record = existing.scalar_one_or_none()
    if record:
        record.wrong_answer = str(student_answer)
        record.confidence = confidence
        if entry_reason == "wrong":
            record.entry_reason = "wrong"
            record.last_wrong_at = datetime.utcnow()
            record.mastery_level = max(0, record.mastery_level - 1)
    else:
        db.add(MistakeRecord(
            student_id=student_id,
            question_id=question.id,
            source_type="practice",
            source_id=session_id,
            wrong_answer=str(student_answer),
            correct_answer=json.dumps(question.answer, ensure_ascii=False),
            confidence=confidence,
            entry_reason=entry_reason,
        ))


def _normalize_content(raw, *, with_answer: bool) -> dict:
    """题目内容归一化与脱敏。

    - content 兼容 JSON 字符串（历史数据），统一解析为 dict
    - options 兼容两种存量形态：数组 ["A. am", ...] 与对象 {"A": "am", ...}，
      统一归一化为前端已支持的「字母. 文本」数组，修复对象形态下选项渲染/选中失效
    - 答题阶段（with_answer=False）剥离 content 内嵌的 answer/explanation，防止答案泄漏
    """
    if isinstance(raw, str):
        try:
            content = json.loads(raw)
        except Exception:
            content = {}
    else:
        content = dict(raw or {})
    if not isinstance(content, dict):
        content = {}

    options = content.get("options")
    if isinstance(options, dict):
        content["options"] = [
            f"{key}. {options[key]}" for key in sorted(options.keys(), key=str)
        ]

    if not with_answer:
        for key in ("answer", "explanation"):
            content.pop(key, None)
    return content


def _question_payload(q: Question, with_answer: bool = False) -> dict:
    """题目脱敏输出（答题阶段不下发答案）"""
    payload = {
        "id": q.id,
        "question_type": q.question_type,
        "content": _normalize_content(q.content, with_answer=with_answer),
        "difficulty": q.difficulty,
    }
    if with_answer:
        payload["answer"] = q.answer or {}
        payload["analysis"] = q.analysis
    return payload


async def _pick_bank_questions(
    db: AsyncSession,
    kp_ids: List[str],
    exclude_ids: set,
    limit: int,
) -> List[Question]:
    """从题库抽取关联指定知识点、未做过的英语选择题"""
    result = await db.execute(
        select(Question)
        .join(QuestionKnowledgePoint, QuestionKnowledgePoint.question_id == Question.id)
        .where(
            QuestionKnowledgePoint.knowledge_point_id.in_(kp_ids),
            Question.question_type.in_(PRACTICE_QUESTION_TYPES),
            Question.subject == "EN",
            or_(Question.status.is_(None), Question.status == "active"),  # C1 清洗：跳过已下架题
        )
        .distinct()
    )
    # fill_blank 占比上限（向下取整）：limit<10 时为 0（不出填空），limit=10 时最多 1 道，严格 ≤10%
    max_fill_blank = int(limit * MAX_FILL_BLANK_RATIO)
    picked: List[Question] = []
    fill_blank_count = 0
    for q in result.scalars().all():
        if q.id in exclude_ids:
            continue
        # 听力题（content.audio_text 非空）播放器目前仅样板预览页支持，随手练暂不抽
        content = q.content or {}
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except Exception:
                content = {}
        if content.get("audio_text"):
            continue
        if q.question_type == "fill_blank":
            if fill_blank_count >= max_fill_blank:
                continue
            fill_blank_count += 1
        picked.append(q)
        exclude_ids.add(q.id)
        if len(picked) >= limit:
            break
    return picked


async def _answered_question_ids(db: AsyncSession, student_id: str) -> set:
    """该生历史英语练习中出现过的题目ID（去重用，仅 EN 会话）"""
    result = await db.execute(
        select(PracticeSession.question_ids).where(
            PracticeSession.student_id == student_id,
            PracticeSession.subject == "EN",
        )
    )
    answered = set()
    for (qids,) in result.all():
        for qid in qids or []:
            answered.add(qid)
    return answered


# ============ 端点 ============

@router.get("/overview")
async def get_overview(
    lite: bool = Query(False, description="轻量模式：跳过知识点选单的重查询，仅返回首页所需的角标/横幅/最近练习"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """英语乐园首页数据：薄弱回流 + 待复盘 + 最近练习 + 可选知识点

    lite=True 时不返回 knowledge_points（选手动练习页才需要，含 content_items 体积达数百 KB），
    供首页 EnglishHome/EnglishPractice 快速渲染，避免下载与解析大 payload。
    """
    student = await _get_student(current_user, db)

    # 1. 薄弱知识点（假会置顶，其次模糊）
    weak_result = await db.execute(
        select(KnowledgePointMastery, KnowledgePoint)
        .join(KnowledgePoint, KnowledgePointMastery.knowledge_point_id == KnowledgePoint.id)
        .where(
            KnowledgePointMastery.student_id == student.id,
            KnowledgePoint.subject == "EN",
            KnowledgePointMastery.status.in_(["false_mastery", "fuzzy"]),
        )
        .order_by(KnowledgePointMastery.updated_at.desc())
    )
    weak_rows = weak_result.all()
    weak_points = sorted(
        [
            {
                "knowledge_point_id": kp.id,
                "name": kp.name,
                "dimension": kp.dimension,
                "dimension_label": DIMENSION_LABELS.get(kp.dimension, kp.dimension),
                "unit": kp.unit,
                "status": m.status,
                "status_label": STATUS_LABELS.get(m.status, m.status),
                "total_count": m.total_count,
                "correct_count": m.correct_count,
            }
            for m, kp in weak_rows
        ],
        key=lambda x: 0 if x["status"] == "false_mastery" else 1,
    )[:10]

    # 2. 会话记录（待复盘 + 最近，仅英语学科会话）
    session_result = await db.execute(
        select(PracticeSession)
        .where(
            PracticeSession.student_id == student.id,
            PracticeSession.subject == "EN",
        )
        .order_by(PracticeSession.created_at.desc())
        .limit(20)
    )
    sessions = list(session_result.scalars().all())

    kp_name_cache: Dict[str, str] = {}
    all_kp_ids = {kp_id for s in sessions for kp_id in (s.knowledge_point_ids or [])}
    if all_kp_ids:
        kp_result = await db.execute(select(KnowledgePoint).where(KnowledgePoint.id.in_(all_kp_ids)))
        kp_name_cache = {kp.id: kp.name for kp in kp_result.scalars().all()}

    def session_brief(s: PracticeSession) -> dict:
        return {
            "id": s.id,
            "status": s.status,
            "total_count": s.total_count,
            "correct_count": s.correct_count,
            "knowledge_point_names": [kp_name_cache.get(k, "") for k in (s.knowledge_point_ids or []) if kp_name_cache.get(k)],
            "created_at": s.created_at.isoformat() if s.created_at else None,
        }

    pending_review = [session_brief(s) for s in sessions if s.status == "submitted"]
    recent_sessions = [session_brief(s) for s in sessions[:10]]

    # 可选知识点（含 content_items）仅手动练习页 PracticeSelect 需要，体积可达数百 KB；
    # lite 模式跳过这两处重查询与大数组，首页快速渲染
    knowledge_points_payload: List[dict] = []
    if not lite:
        # 每个知识点的可抽题数（口径与 _pick_bank_questions 对齐：EN + 指定题型 + 未下架），
        # 供前端只展示「有题可练」的知识点，避免选到空知识点后报错
        avail_rows = await db.execute(
            select(QuestionKnowledgePoint.knowledge_point_id, func.count(func.distinct(Question.id)))
            .join(Question, Question.id == QuestionKnowledgePoint.question_id)
            .where(
                Question.subject == "EN",
                Question.question_type.in_(PRACTICE_QUESTION_TYPES),
                or_(Question.status.is_(None), Question.status == "active"),
            )
            .group_by(QuestionKnowledgePoint.knowledge_point_id)
        )
        avail_map = {kp_id: cnt for kp_id, cnt in avail_rows.all()}

        # 3. 可选知识点（先按年级 level 分组，再按单元 unit 筛选）
        kp_list_result = await db.execute(
            select(KnowledgePoint)
            .where(
                KnowledgePoint.subject == "EN",
                KnowledgePoint.dimension.in_(PRACTICE_DIMENSIONS),
            )
            .order_by(KnowledgePoint.level, KnowledgePoint.unit, KnowledgePoint.name)
        )
        levels: Dict[str, List[dict]] = {}
        for kp in kp_list_result.scalars().all():
            # 解析 content_items
            content_items = []
            if kp.content_items:
                if isinstance(kp.content_items, list):
                    content_items = kp.content_items
                elif isinstance(kp.content_items, str):
                    try:
                        import json
                        content_items = json.loads(kp.content_items)
                    except:
                        pass

            level_key = kp.level or "other"
            if level_key not in levels:
                levels[level_key] = []
            levels[level_key].append({
                "id": kp.id,
                "name": kp.name,
                "unit": kp.unit,
                "level": kp.level,
                "dimension": kp.dimension,
                "dimension_label": DIMENSION_LABELS.get(kp.dimension, kp.dimension),
                "content_items": content_items[:5],
                "question_count": avail_map.get(kp.id, 0),
            })

        knowledge_points_payload = [
            {
                "level": level,
                "level_label": level.replace("PU", "年级 ") if level.startswith("PU") else level,
                "points": points,
            }
            for level, points in sorted(levels.items()) if points
        ]

    return {
        "weak_points": weak_points,
        "pending_review": pending_review,
        "recent_sessions": recent_sessions,
        "knowledge_points": knowledge_points_payload,
        "recommended": [wp["knowledge_point_id"] for wp in weak_points[:5]],
    }


@router.post("/sessions")
async def create_session(
    request: SessionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """发起随手练：仅从题库抽已审核题目，不足时按实际数量降级"""
    student = await _get_student(current_user, db)

    kp_result = await db.execute(
        select(KnowledgePoint).where(KnowledgePoint.id.in_(request.knowledge_point_ids))
    )
    kps = list(kp_result.scalars().all())
    if not kps:
        raise HTTPException(status_code=400, detail="未找到所选知识点")

    kp_ids = [kp.id for kp in kps]
    answered = await _answered_question_ids(db, student.id)

    questions = await _pick_bank_questions(db, kp_ids, set(answered), request.question_count)

    # 只从题库抽取（题目须走 生成→审核→入库 流程），不足时按实际抽到数量降级，不再 AI 即时补题
    if not questions:
        raise HTTPException(status_code=400, detail="所选知识点的题库暂无可用题目，请先通过审核流程入库题目")

    session = PracticeSession(
        student_id=student.id,
        subject="EN",
        knowledge_point_ids=kp_ids,
        question_ids=[q.id for q in questions],
        status="in_progress",
        total_count=len(questions),
        created_at=datetime.utcnow(),
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return {
        "session_id": session.id,
        "knowledge_points": [{"id": kp.id, "name": kp.name} for kp in kps],
        "questions": [_question_payload(q) for q in questions],
    }


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取会话与题目（刷新/续答用，不含答案）"""
    student = await _get_student(current_user, db)
    session = await _get_own_session(session_id, student, db)

    q_result = await db.execute(select(Question).where(Question.id.in_(session.question_ids or [])))
    q_map = {q.id: q for q in q_result.scalars().all()}
    ordered = [q_map[qid] for qid in (session.question_ids or []) if qid in q_map]

    kp_result = await db.execute(
        select(KnowledgePoint).where(KnowledgePoint.id.in_(session.knowledge_point_ids or []))
    )

    return {
        "session_id": session.id,
        "status": session.status,
        "knowledge_points": [{"id": kp.id, "name": kp.name} for kp in kp_result.scalars().all()],
        "questions": [_question_payload(q) for q in ordered],
    }


@router.post("/sessions/{session_id}/submit")
async def submit_session(
    session_id: str,
    request: SessionSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交答案：判分 + 三路写回（四态画像 / 错题本 / 会话明细）"""
    student = await _get_student(current_user, db)
    session = await _get_own_session(session_id, student, db)
    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="该练习已提交过")
    if not request.answers:
        raise HTTPException(status_code=400, detail="答案不能为空")

    q_result = await db.execute(select(Question).where(Question.id.in_(session.question_ids or [])))
    q_map = {q.id: q for q in q_result.scalars().all()}

    details = []
    graded_items = []
    correct_count = 0

    for item in request.answers:
        question = q_map.get(item.question_id)
        if not question:
            continue
        confidence = item.confidence if item.confidence in ("sure", "unsure", "unknown") else None
        is_correct = _judge_answer(question, item.answer)
        if is_correct == 1:
            correct_count += 1

        details.append({
            "question_id": question.id,
            "student_answer": item.answer,
            "correct_answer": str((question.answer or {}).get("correct", "")),
            "is_correct": is_correct,
            "confidence": confidence,
            "signal": _signal_of(is_correct, confidence),
            "diagnosis": None,
        })
        graded_items.append({
            "question_id": question.id,
            "is_correct": is_correct,
            "confidence": confidence,
        })

        # 错题入本：答错 -> wrong；不会但答对(蒙对) -> lucky_guess
        if is_correct == 0:
            await _upsert_mistake(db, student.id, question, item.answer, session.id, confidence, "wrong")
        elif is_correct == 1 and confidence == "unknown":
            await _upsert_mistake(db, student.id, question, item.answer, session.id, confidence, "lucky_guess")

    # 四态画像写回
    await MasteryService.update_mastery_after_grading(db, student.id, graded_items)

    session.details = details
    session.correct_count = correct_count
    session.total_count = len(details)
    session.status = "submitted"
    session.submitted_at = datetime.utcnow()
    await db.commit()

    return {
        "session_id": session.id,
        "total_count": session.total_count,
        "correct_count": correct_count,
    }


@router.get("/sessions/{session_id}/review")
async def get_review(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """复盘数据聚合：逐题四要素（事实回放/考点/掌握状态/信号）"""
    student = await _get_student(current_user, db)
    session = await _get_own_session(session_id, student, db)
    if session.status == "in_progress":
        raise HTTPException(status_code=400, detail="练习尚未提交，无法复盘")

    details = session.details or []
    question_ids = [d["question_id"] for d in details]

    q_result = await db.execute(select(Question).where(Question.id.in_(question_ids)))
    q_map = {q.id: q for q in q_result.scalars().all()}

    # 题目 -> 知识点
    qkp_result = await db.execute(
        select(QuestionKnowledgePoint).where(QuestionKnowledgePoint.question_id.in_(question_ids))
    )
    q_to_kps: Dict[str, List[str]] = {}
    all_kp_ids = set()
    for qkp in qkp_result.scalars().all():
        q_to_kps.setdefault(qkp.question_id, []).append(qkp.knowledge_point_id)
        all_kp_ids.add(qkp.knowledge_point_id)

    kp_map: Dict[str, KnowledgePoint] = {}
    mastery_map: Dict[str, str] = {}
    if all_kp_ids:
        kp_result = await db.execute(select(KnowledgePoint).where(KnowledgePoint.id.in_(all_kp_ids)))
        kp_map = {kp.id: kp for kp in kp_result.scalars().all()}
        mastery_result = await db.execute(
            select(KnowledgePointMastery).where(
                KnowledgePointMastery.student_id == student.id,
                KnowledgePointMastery.knowledge_point_id.in_(all_kp_ids),
            )
        )
        mastery_map = {m.knowledge_point_id: m.status for m in mastery_result.scalars().all()}

    items = []
    for detail in details:
        question = q_map.get(detail["question_id"])
        if not question:
            continue
        kp_infos = []
        for kp_id in q_to_kps.get(question.id, []):
            kp = kp_map.get(kp_id)
            if not kp:
                continue
            status = mastery_map.get(kp_id, "blank")
            kp_infos.append({
                "id": kp.id,
                "name": kp.name,
                "status": status,
                "status_label": STATUS_LABELS.get(status, status),
            })
        items.append({
            **_question_payload(question, with_answer=True),
            "student_answer": detail.get("student_answer"),
            "is_correct": detail.get("is_correct"),
            "confidence": detail.get("confidence"),
            "signal": detail.get("signal", "normal"),
            "has_diagnosis": bool(detail.get("diagnosis")),
            "knowledge_points": kp_infos,
        })

    signals = [d.get("signal") for d in details]
    return {
        "session_id": session.id,
        "status": session.status,
        "total_count": session.total_count,
        "correct_count": session.correct_count,
        "lucky_guess_count": signals.count("lucky_guess"),
        "confident_wrong_count": signals.count("confident_wrong"),
        "items": items,
    }


@router.post("/sessions/{session_id}/questions/{question_id}/diagnosis")
async def get_question_diagnosis(
    session_id: str,
    question_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """复盘页按需 AI 错因诊断（复用作业诊断的提示词与调用逻辑，结果缓存进会话明细）"""
    from app.api.routers.submissions import _build_diagnosis_prompt, _call_ai_for_diagnosis

    student = await _get_student(current_user, db)
    session = await _get_own_session(session_id, student, db)
    details = session.details or []

    target_index = next(
        (i for i, d in enumerate(details) if d.get("question_id") == question_id), None
    )
    if target_index is None:
        raise HTTPException(status_code=404, detail="该题不在本次练习中")

    detail = details[target_index]
    if detail.get("diagnosis"):
        return {"cached": True, "content": detail["diagnosis"]}

    question = (await db.execute(select(Question).where(Question.id == question_id))).scalar_one_or_none()
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")

    qkp_result = await db.execute(
        select(KnowledgePoint)
        .join(QuestionKnowledgePoint, QuestionKnowledgePoint.knowledge_point_id == KnowledgePoint.id)
        .where(QuestionKnowledgePoint.question_id == question_id)
    )
    kp_infos = list(qkp_result.scalars().all())

    prompt = _build_diagnosis_prompt(
        question=question,
        student_answer=detail.get("student_answer"),
        confidence=detail.get("confidence"),
        is_correct=detail.get("is_correct", 0),
        kp_infos=kp_infos,
    )
    try:
        content = await _call_ai_for_diagnosis(prompt)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"AI诊断失败: {exc}")

    detail["diagnosis"] = content
    session.details = details
    flag_modified(session, "details")
    await db.commit()

    return {"cached": False, "content": content}


@router.post("/sessions/{session_id}/finish-review")
async def finish_review(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """标记复盘完成"""
    student = await _get_student(current_user, db)
    session = await _get_own_session(session_id, student, db)
    if session.status == "in_progress":
        raise HTTPException(status_code=400, detail="练习尚未提交")

    if session.status != "reviewed":
        session.status = "reviewed"
        session.reviewed_at = datetime.utcnow()
        await db.commit()

    return {"session_id": session.id, "status": session.status}


# ============ 练习档案统计接口 ============

from datetime import timedelta

@router.get("/stats-summary")
async def get_stats_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """练习档案统计看板：总览 + 近期趋势 + 薄弱TOP5 + 掌握进度"""
    student = await _get_student(current_user, db)

    # 1. 总会话统计
    all_sessions_result = await db.execute(
        select(PracticeSession).where(
            PracticeSession.student_id == student.id,
            PracticeSession.subject == "EN",
            PracticeSession.status.in_(["submitted", "reviewed"]),
        )
    )
    all_sessions = list(all_sessions_result.scalars().all())
    total_sessions = len(all_sessions)
    total_questions = sum(s.total_count or 0 for s in all_sessions)
    total_correct = sum(s.correct_count or 0 for s in all_sessions)
    overall_accuracy = round(total_correct / total_questions * 100, 1) if total_questions > 0 else 0

    # 2. 最近 30 天每日统计
    now = datetime.utcnow()
    days = 30
    start_date = now - timedelta(days=days)
    recent_sessions = [s for s in all_sessions if s.created_at and s.created_at >= start_date]

    daily_map: Dict[str, Dict] = {}
    for s in recent_sessions:
        day_key = s.created_at.strftime("%m-%d")
        if day_key not in daily_map:
            daily_map[day_key] = {"date": day_key, "count": 0, "correct": 0}
        daily_map[day_key]["count"] += s.total_count or 0
        daily_map[day_key]["correct"] += s.correct_count or 0

    # 补齐缺失日期
    daily_stats = []
    for i in range(days - 1, -1, -1):
        d = now - timedelta(days=i)
        key = d.strftime("%m-%d")
        if key in daily_map:
            entry = daily_map[key]
            entry["accuracy"] = round(entry["correct"] / entry["count"] * 100) if entry["count"] > 0 else 0
            daily_stats.append(entry)
        else:
            daily_stats.append({"date": key, "count": 0, "correct": 0, "accuracy": 0})

    # 3. 薄弱知识点 TOP5（正确率最低）
    kp_stats_result = await db.execute(
        select(KnowledgePointMastery, KnowledgePoint)
        .join(KnowledgePoint, KnowledgePointMastery.knowledge_point_id == KnowledgePoint.id)
        .where(
            KnowledgePointMastery.student_id == student.id,
            KnowledgePoint.subject == "EN",
            KnowledgePointMastery.total_count > 0,
        )
    )
    kp_stats_rows = kp_stats_result.all()
    kp_accuracy_list = []
    for m, kp in kp_stats_rows:
        acc = round(m.correct_count / m.total_count * 100) if m.total_count > 0 else 0
        kp_accuracy_list.append({
            "id": kp.id,
            "name": kp.name,
            "unit": kp.unit,
            "dimension": kp.dimension,
            "dimension_label": DIMENSION_LABELS.get(kp.dimension, kp.dimension),
            "total_count": m.total_count,
            "correct_count": m.correct_count,
            "accuracy": acc,
            "status": m.status,
            "status_label": STATUS_LABELS.get(m.status, m.status),
        })
    weak_top5 = sorted(kp_accuracy_list, key=lambda x: x["accuracy"])[:5]

    # 4. 掌握进度（按单元分组）
    all_kp_result = await db.execute(
        select(KnowledgePoint)
        .where(KnowledgePoint.subject == "EN", KnowledgePoint.dimension.in_(PRACTICE_DIMENSIONS))
        .order_by(KnowledgePoint.unit, KnowledgePoint.name)
    )
    all_kps = list(all_kp_result.scalars().all())
    mastery_map_all = {}
    if all_kps:
        m_result = await db.execute(
            select(KnowledgePointMastery).where(
                KnowledgePointMastery.student_id == student.id,
                KnowledgePointMastery.knowledge_point_id.in_([kp.id for kp in all_kps]),
            )
        )
        mastery_map_all = {m.knowledge_point_id: m.status for m in m_result.scalars().all()}

    unit_progress: Dict[str, Dict] = {}
    for kp in all_kps:
        unit = kp.unit or "其他"
        if unit not in unit_progress:
            unit_progress[unit] = {"unit": unit, "total": 0, "mastered": 0, "learning": 0, "unstarted": 0}
        unit_progress[unit]["total"] += 1
        status = mastery_map_all.get(kp.id, "blank")
        if status == "mastered":
            unit_progress[unit]["mastered"] += 1
        elif status in ("false_mastery", "fuzzy"):
            unit_progress[unit]["learning"] += 1
        else:
            unit_progress[unit]["unstarted"] += 1

    return {
        "total_sessions": total_sessions,
        "total_questions": total_questions,
        "total_correct": total_correct,
        "overall_accuracy": overall_accuracy,
        "daily_stats": daily_stats,
        "weak_top5": weak_top5,
        "unit_progress": list(unit_progress.values()),
    }
