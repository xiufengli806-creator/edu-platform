"""
情景对话模块 API（与语法模块同构：学习 + 考察两环节）

组织轴：场景/地点。5 板块 → 场景叶子（挂四维 sections）。
数据载体：复用 grammar_topics 表，board ∈ DIALOGUE_BOARDS；进度复用 grammar_progress。
- 知识树：板块(L1) → 场景(L2，叶子，挂 sections)
- 学习环节：场景树 → 场景四维讲解 → 进度三态
- 考察环节：对话闯关（从题库按 content.dialogue_topic_codes 抽题，**不含 AI 出题**）
"""
import json
import random
from datetime import datetime
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.student import Student
from app.models.question import Question
from app.models.grammar import GrammarTopic, GrammarProgress

router = APIRouter(prefix="/dialogue", tags=["dialogue"])

# 情景对话 5 板块（与 grammar 的 part_of_speech/sentence/tense 天然隔离）
DIALOGUE_BOARDS = ["home", "school", "public_places", "travel", "social"]

BOARD_LABELS = {
    "home": "居家",
    "school": "校园",
    "public_places": "公共场所",
    "travel": "出行旅行",
    "social": "社交往来",
}
BOARD_ICONS = {
    "home": "🏠",
    "school": "🏫",
    "public_places": "🏪",
    "travel": "✈️",
    "social": "🤝",
}
STATUS_LABELS = {
    "not_started": "未开始",
    "learning": "学习中",
    "mastered": "已掌握",
}


# ============ Schemas ============

class SceneNode(BaseModel):
    """场景叶子（L2，可点进详情）"""
    code: str
    name: str
    name_en: Optional[str] = None
    level: int
    description: Optional[str] = None
    status: Optional[str] = None
    status_label: Optional[str] = None
    practice_count: Optional[int] = 0


class BoardSummary(BaseModel):
    code: str
    name: str
    name_en: Optional[str] = None
    icon: str
    description: Optional[str] = None
    total_count: int = 0
    mastered_count: int = 0
    children: List[SceneNode] = []


class TreeResponse(BaseModel):
    boards: List[BoardSummary]
    total_scenes: int
    total_mastered: int


class SceneDetail(BaseModel):
    code: str
    name: str
    name_en: Optional[str] = None
    board: str
    board_label: str
    level: int
    parent_code: Optional[str] = None
    description: Optional[str] = None
    sections: Optional[List[dict]] = None
    status: str = "not_started"
    practice_count: int = 0
    correct_count: int = 0

    @field_validator('sections', mode='before')
    @classmethod
    def parse_sections(cls, v):
        if v is None:
            return None
        if isinstance(v, str):
            try:
                return json.loads(v)
            except (json.JSONDecodeError, TypeError):
                return None
        if isinstance(v, list):
            return v
        return None


class ChallengeStartRequest(BaseModel):
    scene_codes: Optional[List[str]] = None  # 指定场景，为空则全部已就绪场景
    question_count: int = Field(8, ge=3, le=15)


class ChallengeAnswerItem(BaseModel):
    question_id: str
    answer: str


class ChallengeSubmitRequest(BaseModel):
    session_id: str
    answers: List[ChallengeAnswerItem]


class ChallengeQuestion(BaseModel):
    id: str
    question_type: str
    content: dict
    difficulty: int = 2
    scene_code: Optional[str] = None
    scene_name: Optional[str] = None


class ChallengeStartResponse(BaseModel):
    session_id: str
    questions: List[ChallengeQuestion]
    total_count: int
    scene_names: List[str]


class ChallengeResult(BaseModel):
    session_id: str
    total_count: int
    correct_count: int
    accuracy: float
    passed: bool
    stars: int
    details: List[dict]


# ============ Helper ============

async def _get_student(current_user: User, db: AsyncSession) -> Student:
    result = await db.execute(select(Student).where(Student.user_id == current_user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="未找到学生信息")
    return student


async def _get_progress_map(student_id: str, db: AsyncSession) -> Dict[str, GrammarProgress]:
    result = await db.execute(
        select(GrammarProgress).where(GrammarProgress.student_id == student_id)
    )
    records = result.scalars().all()
    return {r.topic_code: r for r in records}


def _stars_of(accuracy: float) -> int:
    if accuracy >= 0.9:
        return 3
    if accuracy >= 0.75:
        return 2
    if accuracy >= 0.6:
        return 1
    return 0


# ============ 知识树 ============

@router.get("/tree", response_model=TreeResponse)
async def get_dialogue_tree(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取情景对话场景树（板块 → 场景，含学习进度）"""
    student = await _get_student(current_user, db)
    progress_map = await _get_progress_map(student.id, db)

    result = await db.execute(
        select(GrammarTopic).where(
            GrammarTopic.board.in_(DIALOGUE_BOARDS),
            GrammarTopic.enabled == True,
        ).order_by(GrammarTopic.sort_order.asc())
    )
    all_topics = result.scalars().all()

    boards_dict: Dict[str, List[GrammarTopic]] = {}
    for t in all_topics:
        boards_dict.setdefault(t.board, []).append(t)

    boards: List[BoardSummary] = []
    total_mastered = 0
    for board_code in DIALOGUE_BOARDS:
        if board_code not in boards_dict:
            continue
        board_topics = boards_dict[board_code]

        l1 = next((t for t in board_topics if t.level == 1), None)
        scenes = [t for t in board_topics if t.level == 2]
        total_count = len(scenes)
        mastered_count = sum(
            1 for s in scenes
            if progress_map.get(s.code) and progress_map[s.code].status == "mastered"
        )
        total_mastered += mastered_count

        children = []
        for s in scenes:
            prog = progress_map.get(s.code)
            status = prog.status if prog else "not_started"
            children.append(SceneNode(
                code=s.code,
                name=s.name,
                name_en=s.name_en,
                level=s.level,
                description=s.description,
                status=status,
                status_label=STATUS_LABELS.get(status, status),
                practice_count=prog.practice_count if prog else 0,
            ))

        boards.append(BoardSummary(
            code=board_code,
            name=BOARD_LABELS.get(board_code, board_code),
            name_en=l1.name_en if l1 else None,
            icon=BOARD_ICONS.get(board_code, "💬"),
            description=l1.description if l1 else None,
            total_count=total_count,
            mastered_count=mastered_count,
            children=children,
        ))

    return TreeResponse(
        boards=boards,
        total_scenes=sum(b.total_count for b in boards),
        total_mastered=total_mastered,
    )


# ============ 场景详情 ============

@router.get("/scenes/{code}", response_model=SceneDetail)
async def get_scene_detail(
    code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取场景详情（四维 sections 讲解）"""
    student = await _get_student(current_user, db)

    result = await db.execute(
        select(GrammarTopic).where(GrammarTopic.code == code, GrammarTopic.board.in_(DIALOGUE_BOARDS))
    )
    topic = result.scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=404, detail="场景不存在")

    prog_result = await db.execute(
        select(GrammarProgress).where(
            GrammarProgress.student_id == student.id,
            GrammarProgress.topic_code == code,
        )
    )
    progress = prog_result.scalar_one_or_none()

    return SceneDetail(
        code=topic.code,
        name=topic.name,
        name_en=topic.name_en,
        board=topic.board,
        board_label=BOARD_LABELS.get(topic.board, topic.board),
        level=topic.level,
        parent_code=topic.parent_code,
        description=topic.description,
        sections=topic.sections,
        status=progress.status if progress else "not_started",
        practice_count=progress.practice_count if progress else 0,
        correct_count=progress.correct_count if progress else 0,
    )


# ============ 学习进度统计 ============

@router.get("/progress")
async def get_progress(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取学生情景对话学习统计（场景为 L2 叶子）"""
    student = await _get_student(current_user, db)
    progress_map = await _get_progress_map(student.id, db)

    result = await db.execute(
        select(GrammarTopic).where(
            GrammarTopic.board.in_(DIALOGUE_BOARDS),
            GrammarTopic.level == 2,
            GrammarTopic.enabled == True,
        )
    )
    all_scenes = result.scalars().all()
    total = len(all_scenes)
    mastered = sum(1 for s in all_scenes if progress_map.get(s.code) and progress_map[s.code].status == "mastered")
    learning = sum(1 for s in all_scenes if progress_map.get(s.code) and progress_map[s.code].status == "learning")
    # 仅统计对话场景相关进度
    scene_codes = {s.code for s in all_scenes}
    dlg_progress = [p for code, p in progress_map.items() if code in scene_codes]
    total_practice = sum(p.practice_count for p in dlg_progress)
    total_correct = sum(p.correct_count for p in dlg_progress)

    return {
        "total_scenes": total,
        "mastered": mastered,
        "learning": learning,
        "not_started": total - mastered - learning,
        "total_practice": total_practice,
        "total_correct": total_correct,
        "accuracy": round(total_correct / max(total_practice, 1) * 100, 1),
    }


# ============ 对话闯关 ============

@router.post("/challenge/start", response_model=ChallengeStartResponse)
async def start_challenge(
    data: ChallengeStartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """开始对话闯关（从题库按 content.dialogue_topic_codes 抽题，无 AI 补题）"""
    student = await _get_student(current_user, db)

    # 确定场景范围（仅 L2）
    query = select(GrammarTopic).where(
        GrammarTopic.board.in_(DIALOGUE_BOARDS),
        GrammarTopic.level == 2,
        GrammarTopic.enabled == True,
    )
    if data.scene_codes:
        query = query.where(GrammarTopic.code.in_(data.scene_codes))
    result = await db.execute(query)
    scenes = result.scalars().all()
    if not scenes:
        raise HTTPException(status_code=400, detail="没有可练习的场景")

    scene_name_map = {s.code: s.name for s in scenes}
    scene_codes = list(scene_name_map.keys())

    # 抽题：在各场景间轮转，每场景命中 content.dialogue_topic_codes
    questions = await _pick_dialogue_questions(db, scene_codes, data.question_count, scene_name_map)
    if not questions:
        raise HTTPException(status_code=400, detail="题库中暂无该场景的对话题，请先放量导入")

    used_scene_codes = list({q["scene_code"] for q in questions if q.get("scene_code")})

    from app.models.practice import PracticeSession
    session = PracticeSession(
        student_id=student.id,
        subject="dialogue",
        knowledge_point_ids=used_scene_codes or scene_codes,
        question_ids=[q["id"] for q in questions],
        status="in_progress",
        total_count=len(questions),
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return ChallengeStartResponse(
        session_id=session.id,
        questions=[ChallengeQuestion(**q) for q in questions],
        total_count=len(questions),
        scene_names=[scene_name_map[c] for c in used_scene_codes if c in scene_name_map] or list(scene_name_map.values()),
    )


async def _pick_dialogue_questions(db: AsyncSession, scene_codes: List[str], count: int, scene_name_map: Dict[str, str]) -> List[dict]:
    """在各场景题库中轮转抽题，凑够 count（不足则有多少出多少）。

    暂排除听力题（含 audio_text）——与语法闯关一致，听力播放走样板预览，不进闯关。
    """
    picked: List[dict] = []
    seen_ids = set()
    per_scene: Dict[str, List[Question]] = {}
    for code in scene_codes:
        rows = await _find_questions_for_scene(db, code)
        per_scene[code] = rows

    # 轮转抽取，保证场景多样性：第 idx 轮从每个场景取第 idx 题，直到凑够或全部取尽
    idx = 0
    while len(picked) < count:
        advanced = False
        for code in scene_codes:
            pool = per_scene.get(code) or []
            if idx >= len(pool):
                continue
            q = pool[idx]
            if q.id not in seen_ids:
                seen_ids.add(q.id)
                picked.append({
                    "id": q.id,
                    "question_type": q.question_type,
                    "content": q.content or {},
                    "difficulty": q.difficulty or 2,
                    "scene_code": code,
                    "scene_name": scene_name_map.get(code, code),
                })
                advanced = True
            if len(picked) >= count:
                break
        if not advanced:
            break
        idx += 1

    random.shuffle(picked)
    return picked[:count]


async def _find_questions_for_scene(db: AsyncSession, scene_code: str) -> List[Question]:
    """从题库抽取关联该场景的对话题（content.dialogue_topic_codes 命中 scene_code）"""
    sql = text("""
        SELECT q.id FROM questions q,
               json_each(json_extract(q.content, '$.dialogue_topic_codes')) je
        WHERE q.subject = 'EN'
          AND (q.status IS NULL OR q.status = 'active')
          AND je.value = :code
          AND json_extract(q.content, '$.audio_text') IS NULL
        ORDER BY RANDOM()
    """)
    result = await db.execute(sql, {"code": scene_code})
    ids = [r[0] for r in result.fetchall()]
    if not ids:
        return []
    q_result = await db.execute(select(Question).where(Question.id.in_(ids)))
    return list(q_result.scalars().all())


@router.post("/challenge/submit", response_model=ChallengeResult)
async def submit_challenge(
    data: ChallengeSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交对话闯关答案（判分：choice 单字母大小写不敏感、judgment 正确/错误）"""
    student = await _get_student(current_user, db)

    from app.models.practice import PracticeSession
    result = await db.execute(
        select(PracticeSession).where(
            PracticeSession.id == data.session_id,
            PracticeSession.student_id == student.id,
            PracticeSession.subject == "dialogue",
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="闯关会话不存在")
    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="闯关已结束")

    answer_map = {a.question_id: a.answer for a in data.answers}
    details = []
    correct_count = 0
    # 按场景归集本次答题：scene_code -> [总答题数, 答对数]
    scene_stats: Dict[str, List[int]] = {}

    for qid in session.question_ids:
        student_answer = (answer_map.get(qid, "") or "").strip()
        q_result = await db.execute(select(Question).where(Question.id == qid))
        question = q_result.scalar_one_or_none()
        scene_codes: List[str] = []
        if question:
            content = question.content or {}
            scene_codes = content.get("dialogue_topic_codes") or []
            correct_answer = str(content.get("answer", "")).strip()
            explanation = content.get("explanation", "")
            if question.question_type == "choice":
                is_correct = student_answer.upper() == correct_answer.upper()
            else:  # judgment / 其他按原文比对
                is_correct = student_answer == correct_answer
        else:
            correct_answer = ""
            explanation = ""
            is_correct = False

        if is_correct:
            correct_count += 1

        for sc in scene_codes:
            st = scene_stats.setdefault(sc, [0, 0])
            st[0] += 1
            st[1] += 1 if is_correct else 0

        details.append({
            "question_id": qid,
            "student_answer": student_answer,
            "correct_answer": correct_answer,
            "is_correct": 1 if is_correct else 0,
            "explanation": explanation,
        })

    total = session.total_count or len(session.question_ids)
    accuracy = round(correct_count / max(total, 1), 4)
    stars = _stars_of(accuracy)
    passed = accuracy >= 0.6

    session.status = "submitted"
    session.correct_count = correct_count
    session.details = details
    session.submitted_at = datetime.utcnow()

    # 更新进度（按场景归集真实答题数/答对数）
    for scene_code, (sc_total, sc_correct) in scene_stats.items():
        prog_result = await db.execute(
            select(GrammarProgress).where(
                GrammarProgress.student_id == student.id,
                GrammarProgress.topic_code == scene_code,
            )
        )
        progress = prog_result.scalar_one_or_none()
        if not progress:
            progress = GrammarProgress(
                student_id=student.id,
                topic_code=scene_code,
                status="learning",
                practice_count=0,
                correct_count=0,
            )
            db.add(progress)
        progress.practice_count += sc_total
        progress.correct_count += sc_correct
        progress.last_practice_at = datetime.utcnow()
        rate = sc_correct / max(sc_total, 1)
        if rate >= 0.8:
            progress.status = "mastered"
        elif rate >= 0.4:
            progress.status = "learning"

    await db.commit()

    return ChallengeResult(
        session_id=session.id,
        total_count=total,
        correct_count=correct_count,
        accuracy=accuracy,
        passed=passed,
        stars=stars,
        details=details,
    )
