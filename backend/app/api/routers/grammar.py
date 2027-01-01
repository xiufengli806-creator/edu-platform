"""
小学英语语法模块 API

三大板块：词性篇 → 句子篇 → 时态篇
- 知识树导航 + 学习进度
- 语法知识介绍（视频蒸馏内容）
- 语法闯关（仅从题库抽已审核题目，不做在线 AI 出题）
"""
import json
import httpx
from datetime import datetime
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select, func, update, text, bindparam
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.config import settings
from app.models.user import User
from app.models.student import Student
from app.models.question import Question
from app.models.grammar import GrammarTopic, GrammarProgress
from app.services.number_grading import grade_answer, loads_dict
from app.services.grammar_questions import assemble_questions, challenge_content, question_answer

router = APIRouter(prefix="/grammar", tags=["grammar"])

BOARD_LABELS = {
    "part_of_speech": "词性篇",
    "sentence": "句子篇",
    "tense": "时态篇",
}
BOARD_ICONS = {
    "part_of_speech": "📝",
    "sentence": "📋",
    "tense": "⏰",
}
STATUS_LABELS = {
    "not_started": "未开始",
    "learning": "学习中",
    "mastered": "已掌握",
}


# ============ Schemas ============

class TopicNode(BaseModel):
    code: str
    name: str
    name_en: Optional[str] = None
    level: int
    description: Optional[str] = None
    children: List["TopicNode"] = []
    # 进度（仅 level 3 有）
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
    children: List[TopicNode] = []


class TreeResponse(BaseModel):
    boards: List[BoardSummary]
    total_topics: int
    total_mastered: int


class TopicDetail(BaseModel):
    code: str
    name: str
    name_en: Optional[str] = None
    board: str
    board_label: str
    level: int
    parent_code: Optional[str] = None
    description: Optional[str] = None
    sections: Optional[List[dict]] = None
    explanation_generated: bool = False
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
    topic_codes: Optional[List[str]] = None  # 指定知识点，为空则全部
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
    topic_code: Optional[str] = None
    topic_name: Optional[str] = None


class ChallengeStartResponse(BaseModel):
    session_id: str
    questions: List[ChallengeQuestion]
    total_count: int
    topic_names: List[str]


class ChallengeResult(BaseModel):
    session_id: str
    total_count: int
    correct_count: int
    accuracy: float
    passed: bool
    stars: int
    details: List[dict]
    # 本场实际考到的知识点及其累计值（未考到的不在列）
    topics: List[dict] = Field(default_factory=list)


# ============ Helper ============

async def _get_student(current_user: User, db: AsyncSession) -> Student:
    result = await db.execute(select(Student).where(Student.user_id == current_user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="未找到学生信息")
    return student


async def _get_progress_map(student_id: str, db: AsyncSession) -> Dict[str, GrammarProgress]:
    """获取学生所有语法学习进度（按 topic_code 索引）"""
    result = await db.execute(
        select(GrammarProgress).where(GrammarProgress.student_id == student_id)
    )
    records = result.scalars().all()
    return {r.topic_code: r for r in records}


def _topic_to_node(topic: GrammarTopic, progress: Optional[GrammarProgress] = None) -> TopicNode:
    status = progress.status if progress else "not_started"
    return TopicNode(
        code=topic.code,
        name=topic.name,
        name_en=topic.name_en,
        level=topic.level,
        description=topic.description,
        status=status,
        status_label=STATUS_LABELS.get(status, status),
        practice_count=progress.practice_count if progress else 0,
    )


def _stars_of(accuracy: float) -> int:
    if accuracy >= 0.9:
        return 3
    if accuracy >= 0.75:
        return 2
    if accuracy >= 0.6:
        return 1
    return 0


# 掌握判定阈值：证据不足（累计答题量未达下限）一律只算“学习中”，
# 不能因为某一局整体正确率高就把整片选题范围标成掌握。
MASTERY_MIN_ANSWERS = 5
MASTERY_ACCURACY = 0.8
MASTERY_KEEP_ACCURACY = 0.6  # 已掌握后的回落缓冲，避免单次发挥波动反复抖动


def _topic_codes_of(content: Any, scope_codes: set) -> List[str]:
    """题目实际关联的知识点（只保留落在本场范围内且题目真正考到的）"""
    codes = loads_dict(content).get("grammar_topic_codes") or []
    if isinstance(codes, str):
        codes = [codes]
    return [str(c) for c in codes if str(c) in scope_codes]


def _next_status(practice_count: int, correct_count: int, current_status: str) -> str:
    """按该知识点的累计答题量与累计正确率判定状态

    practice_count / correct_count 均为“题量”口径：一道题计一次。
    """
    accuracy = correct_count / max(practice_count, 1)
    if practice_count >= MASTERY_MIN_ANSWERS and accuracy >= MASTERY_ACCURACY:
        return "mastered"
    if current_status == "mastered" and accuracy >= MASTERY_KEEP_ACCURACY:
        return "mastered"
    return "learning" if practice_count > 0 else "not_started"


# ============ 知识树 ============

@router.get("/tree", response_model=TreeResponse)
async def get_grammar_tree(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取语法知识树（含学生学习进度）"""
    student = await _get_student(current_user, db)
    progress_map = await _get_progress_map(student.id, db)

    # 获取所有知识点
    result = await db.execute(
        select(GrammarTopic).where(GrammarTopic.enabled == True).order_by(GrammarTopic.sort_order.asc())
    )
    all_topics = result.scalars().all()

    # 按板块分组
    boards_dict: Dict[str, List[GrammarTopic]] = {}
    for t in all_topics:
        boards_dict.setdefault(t.board, []).append(t)

    boards = []
    total_mastered = 0

    board_order = ["part_of_speech", "sentence", "tense"]
    for board_code in board_order:
        if board_code not in boards_dict:
            continue
        board_topics = boards_dict[board_code]

        # 统计该板块下 level3 知识点数
        l3_topics = [t for t in board_topics if t.level == 3]
        total_count = len(l3_topics)
        mastered_count = sum(1 for t in l3_topics if progress_map.get(t.code, None) and progress_map[t.code].status == "mastered")
        total_mastered += mastered_count

        # 构建树: level2 → level3 children（两遍扫描，避免排序导致 L3 先于 L2 出现）
        l2_map: Dict[str, GrammarTopic] = {}
        children_map: Dict[str, List[GrammarTopic]] = {}
        # 第一遍：注册所有 L2 父节点
        for t in board_topics:
            if t.level == 2:
                l2_map[t.code] = t
                children_map[t.code] = []
        # 第二遍：将 L3 挂到对应 L2 父节点下
        for t in board_topics:
            if t.level == 3:
                parent = t.parent_code
                if parent in children_map:
                    children_map[parent].append(t)

        board_children = []
        for code, l2_topic in l2_map.items():
            node = _topic_to_node(l2_topic)
            node.children = [
                _topic_to_node(child, progress_map.get(child.code))
                for child in children_map.get(code, [])
            ]
            board_children.append(node)

        boards.append(BoardSummary(
            code=board_code,
            name=BOARD_LABELS.get(board_code, board_code),
            name_en=next((t.name_en for t in board_topics if t.level == 1), None),
            icon=BOARD_ICONS.get(board_code, "📖"),
            description=next((t.description for t in board_topics if t.level == 1), None),
            total_count=total_count,
            mastered_count=mastered_count,
            children=board_children,
        ))

    return TreeResponse(
        boards=boards,
        total_topics=sum(b.total_count for b in boards),
        total_mastered=total_mastered,
    )


# ============ 知识点详情 ============

@router.get("/topics/{code}", response_model=TopicDetail)
async def get_topic_detail(
    code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取语法知识点详情（含 AI 讲解内容）"""
    student = await _get_student(current_user, db)

    result = await db.execute(select(GrammarTopic).where(GrammarTopic.code == code))
    topic = result.scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=404, detail="知识点不存在")

    # 进度
    prog_result = await db.execute(
        select(GrammarProgress).where(
            GrammarProgress.student_id == student.id,
            GrammarProgress.topic_code == code,
        )
    )
    progress = prog_result.scalar_one_or_none()

    return TopicDetail(
        code=topic.code,
        name=topic.name,
        name_en=topic.name_en,
        board=topic.board,
        board_label=BOARD_LABELS.get(topic.board, topic.board),
        level=topic.level,
        parent_code=topic.parent_code,
        description=topic.description,
        sections=topic.sections,
        explanation_generated=topic.explanation_generated or False,
        status=progress.status if progress else "not_started",
        practice_count=progress.practice_count if progress else 0,
        correct_count=progress.correct_count if progress else 0,
    )


# ============ AI 讲解生成 ============

class ExplainRequest(BaseModel):
    force: bool = False


@router.post("/topics/{code}/explain")
async def explain_topic(
    code: str,
    data: ExplainRequest = ExplainRequest(),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """AI 生成语法知识讲解（rule/example/tip/mistake 四段式）"""
    result = await db.execute(select(GrammarTopic).where(GrammarTopic.code == code))
    topic = result.scalar_one_or_none()
    if not topic:
        raise HTTPException(status_code=404, detail="知识点不存在")

    # 已有讲解且不强制重新生成，直接返回缓存
    if topic.sections and not data.force:
        return {
            "sections": topic.sections,
            "cached": True,
        }

    board_label = BOARD_LABELS.get(topic.board, topic.board)
    prompt = f"""你是小学英语语法教学专家。请为以下知识点生成讲解内容。

知识点：{topic.name}（{topic.name_en or ''}）
所属板块：{board_label}
描述：{topic.description or ''}

要求：
1. 适合小学生理解，语言简洁生动
2. 用常见例子说明
3. 指出常见错误

请严格按以下 JSON 格式输出：
```json
[
  {{"type": "rule", "title": "规则说明", "content": "简明扼要的规则描述"}},
  {{"type": "example", "title": "举例说明", "content": "2-3个典型例句或例子"}},
  {{"type": "tip", "title": "小贴士", "content": "记忆技巧或注意事项"}},
  {{"type": "mistake", "title": "常见错误", "content": "学生容易犯的错误"}}
]
```"""

    sections = None
    if settings.AI_API_KEY:
        try:
            async with httpx.AsyncClient(timeout=60.0) as client:
                resp = await client.post(
                    f"{settings.AI_API_URL}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {settings.AI_API_KEY}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": settings.AI_MODEL,
                        "messages": [{"role": "user", "content": prompt}],
                        "temperature": 0.7,
                    },
                )
                resp.raise_for_status()
                content = resp.json()["choices"][0]["message"]["content"]
                if "```json" in content:
                    content = content.split("```json")[1].split("```")[0]
                elif "```" in content:
                    content = content.split("```")[1].split("```")[0]
                sections = json.loads(content.strip())
        except Exception as e:
            print(f"[Grammar AI] 讲解生成失败: {e}")

    # AI 不可用或失败时，用模板兜底
    if not sections:
        sections = [
            {"type": "rule", "title": "规则说明", "content": topic.description or f"{topic.name}是英语语法的重要组成部分。"},
            {"type": "example", "title": "举例说明", "content": f"例如：{topic.name}在日常英语中非常常见。"},
            {"type": "tip", "title": "小贴士", "content": f"记住{topic.name}的基本用法，多读多练就能掌握。"},
            {"type": "mistake", "title": "常见错误", "content": f"注意不要混淆{topic.name}的用法。"},
        ]

    # 缓存到数据库
    topic.sections = sections
    topic.explanation_generated = True
    await db.commit()

    return {
        "sections": sections,
        "cached": False,
    }


# ============ 学习进度 ============

@router.get("/progress")
async def get_progress(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取学生语法学习统计

    口径统一（分母均为可练的 level 3 知识点，不含情景对话等其他记录）：
    - total_topics：启用中的语法叶子知识点总数
    - mastered / learning / not_started：按知识点个数统计
    - total_practice：语法知识点累计答题量（题数，不是闯关次数）
    - total_correct：累计答对题数；accuracy = total_correct / total_practice
    """
    student = await _get_student(current_user, db)
    progress_map = await _get_progress_map(student.id, db)

    # 统计 level 3 知识点
    result = await db.execute(
        select(GrammarTopic).where(GrammarTopic.level == 3, GrammarTopic.enabled == True)
    )
    all_l3 = result.scalars().all()
    total = len(all_l3)
    l3_records = [progress_map[t.code] for t in all_l3 if t.code in progress_map]
    mastered = sum(1 for p in l3_records if p.status == "mastered")
    learning = sum(1 for p in l3_records if p.status == "learning")
    total_practice = sum(p.practice_count or 0 for p in l3_records)
    total_correct = sum(p.correct_count or 0 for p in l3_records)

    return {
        "total_topics": total,
        "mastered": mastered,
        "learning": learning,
        "not_started": total - mastered - learning,
        "topics_practiced": sum(1 for p in l3_records if (p.practice_count or 0) > 0),
        "total_practice": total_practice,
        "total_correct": total_correct,
        "accuracy": round(total_correct / max(total_practice, 1) * 100, 1),
    }


# ============ 语法闯关 ============

@router.post("/challenge/start", response_model=ChallengeStartResponse)
async def start_challenge(
    data: ChallengeStartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """开始语法闯关（仅从题库抽题，题目须走 生成→审核→入库 流程）"""
    student = await _get_student(current_user, db)

    # 确定知识点范围（仅 level 3）
    if data.topic_codes:
        result = await db.execute(
            select(GrammarTopic).where(
                GrammarTopic.code.in_(data.topic_codes),
                GrammarTopic.level == 3,
                GrammarTopic.enabled == True,
            )
        )
    else:
        result = await db.execute(
            select(GrammarTopic).where(
                GrammarTopic.level == 3,
                GrammarTopic.enabled == True,
            )
        )
    topics = result.scalars().all()
    if not topics:
        raise HTTPException(status_code=400, detail="没有可练习的知识点")

    topic_code_list = [t.code for t in topics]
    topic_name_map = {t.code: t.name for t in topics}

    # 从题库中抽取关联该知识点的题目（content.grammar_topic_codes 命中），
    # 不再在线 AI 出题；题目不足时按实际抽到数量降级
    questions = await _pick_grammar_questions(db, topics, data.question_count, student.id)

    # 创建会话记录（存到 practice_sessions 表，subject 标记为 grammar）
    from app.models.practice import PracticeSession
    session = PracticeSession(
        student_id=student.id,
        subject="grammar",
        knowledge_point_ids=topic_code_list,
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
        topic_names=list(set(topic_name_map.values())),
    )


async def _pick_grammar_questions(
    db: AsyncSession, topics: List[GrammarTopic], count: int, student_id: Optional[str] = None,
) -> List[dict]:
    """一次加载范围内候选题，过滤后组卷；缺题补位、覆盖均衡、近期避重。"""
    names = {t.code: t.name for t in topics}
    query = text("""
        SELECT DISTINCT q.id FROM questions q,
               json_each(json_extract(q.content, '$.grammar_topic_codes')) je
        WHERE q.subject = 'EN'
          AND (q.status IS NULL OR q.status = 'active')
          AND je.value IN :codes
          AND json_extract(q.content, '$.audio_text') IS NULL
    """).bindparams(bindparam("codes", expanding=True))
    ids = (await db.execute(query, {"codes": list(names)})).scalars().all()
    rows = (await db.execute(select(Question).where(Question.id.in_(ids)))).scalars().all() if ids else []
    candidates, skipped = [], 0
    for q in rows:
        content = challenge_content(q)
        if content is None:
            skipped += 1
            continue
        codes = _topic_codes_of(content, set(names))
        if not codes:
            continue
        candidates.append({
            "id": q.id, "question_type": q.question_type, "content": content,
            "difficulty": q.difficulty or 2, "topic_codes": codes, "topic_names": names,
        })
    if not candidates:
        raise HTTPException(
            status_code=400,
            detail="所选知识点的题库暂无可用题目，请先通过生成→审核→入库流程补充题目"
            + (f"（本次有 {skipped} 道题因结构、解析或展示依赖问题被隔离）" if skipped else ""),
        )
    recent_ids = set()
    if student_id:
        from app.models.practice import PracticeSession
        recent = (await db.execute(
            select(PracticeSession.question_ids).where(
                PracticeSession.student_id == student_id, PracticeSession.subject == "grammar",
            ).order_by(PracticeSession.created_at.desc(), PracticeSession.id.desc()).limit(5)
        )).scalars().all()
        recent_ids = {qid for batch in recent for qid in (batch or [])}
    return assemble_questions(candidates, count, recent_ids)


async def _find_questions_for_topic(db: AsyncSession, topic_code: str, count: int) -> List[Question]:
    """从题库抽取关联该语法知识点的题（content.grammar_topic_codes 命中 topic_code）

    注：暂排除听力题（含 audio_text）——听力播放 UI 属阶段 3，未就绪前不入闯关，
    避免学生看到"Listen and choose"却无音频可播。阶段 3 完成后可移除此过滤。
    """
    sql = text("""
        SELECT q.id FROM questions q,
               json_each(json_extract(q.content, '$.grammar_topic_codes')) je
        WHERE q.subject = 'EN'
          AND (q.status IS NULL OR q.status = 'active')
          AND je.value = :code
          AND json_extract(q.content, '$.audio_text') IS NULL
        ORDER BY RANDOM()
        LIMIT :n
    """)
    result = await db.execute(sql, {"code": topic_code, "n": count})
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
    """提交语法闯关答案"""
    student = await _get_student(current_user, db)

    from app.models.practice import PracticeSession
    result = await db.execute(
        select(PracticeSession).where(
            PracticeSession.id == data.session_id,
            PracticeSession.student_id == student.id,
            PracticeSession.subject == "grammar",
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="闯关会话不存在")
    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="闯关已结束")

    # 逐题判分：以题库标准答案为准，客户端上报什么就判什么，不信任自报结果
    answer_map = {a.question_id: a.answer for a in data.answers}
    qids = list(session.question_ids or [])
    scope_codes = set(session.knowledge_point_ids or [])
    q_result = await db.execute(select(Question).where(Question.id.in_(qids)))
    questions_by_id = {q.id: q for q in q_result.scalars().all()}

    details = []
    correct_count = 0
    topic_stats: Dict[str, Dict[str, int]] = {}  # topic_code -> {total, correct}

    for qid in qids:
        student_answer = str(answer_map.get(qid, "") or "")
        question = questions_by_id.get(qid)
        if question is None:
            details.append({
                "question_id": qid,
                "student_answer": student_answer,
                "correct_answer": "",
                "is_correct": 0,
                "explanation": "",
                "topic_codes": [],
            })
            continue

        content = loads_dict(question.content)
        answer = question_answer(question)
        explanation = str(answer.get("explanation") or answer.get("analysis") or question.analysis or content.get("explanation") or "")
        # answer 列优先，缺失时回退 content.answer（存量题目两种写法都有）
        graded = grade_answer(
            question.question_type,
            content,
            answer,
            student_answer,
        )
        if graded.is_correct:
            correct_count += 1

        # 只给本题真正考到的知识点累计证据；缺标准答案的题不计入掌握度
        codes = _topic_codes_of(content, scope_codes)
        if graded.judgeable:
            for code in codes:
                stat = topic_stats.setdefault(code, {"total": 0, "correct": 0})
                stat["total"] += 1
                if graded.is_correct:
                    stat["correct"] += 1

        details.append({
            "question_id": qid,
            "student_answer": student_answer,
            "correct_answer": graded.correct_display or str(content.get("answer") or ""),
            "is_correct": 1 if graded.is_correct else 0,
            "explanation": explanation,
            "topic_codes": codes,
        })

    total = session.total_count or len(qids)
    accuracy = round(correct_count / max(total, 1), 4)
    stars = _stars_of(accuracy)
    passed = accuracy >= 0.6

    # 更新会话
    session.status = "submitted"
    session.total_count = total
    session.correct_count = correct_count
    session.details = details
    session.submitted_at = datetime.utcnow()

    # 更新进度：只动本场实际考到的知识点，没考到的 topic 一律不碰
    # practice_count = 该知识点累计答题量，correct_count = 累计答对量，正确率 = 后者除以前者
    for topic_code, stat in topic_stats.items():
        prog_result = await db.execute(
            select(GrammarProgress).where(
                GrammarProgress.student_id == student.id,
                GrammarProgress.topic_code == topic_code,
            )
        )
        progress = prog_result.scalar_one_or_none()
        if not progress:
            progress = GrammarProgress(
                student_id=student.id,
                topic_code=topic_code,
                status="not_started",
                practice_count=0,
                correct_count=0,
            )
            db.add(progress)

        progress.practice_count = (progress.practice_count or 0) + stat["total"]
        progress.correct_count = (progress.correct_count or 0) + stat["correct"]
        progress.last_practice_at = datetime.utcnow()
        progress.status = _next_status(
            progress.practice_count, progress.correct_count, progress.status or "not_started"
        )

    await db.commit()

    # 回显本场考到的知识点：累计答题量 / 累计答对量 / 当前状态
    topic_rows = []
    if topic_stats:
        name_result = await db.execute(
            select(GrammarTopic).where(GrammarTopic.code.in_(list(topic_stats.keys())))
        )
        prog_result = await db.execute(
            select(GrammarProgress).where(
                GrammarProgress.student_id == student.id,
                GrammarProgress.topic_code.in_(list(topic_stats.keys())),
            )
        )
        prog_map = {p.topic_code: p for p in prog_result.scalars().all()}
        for t in name_result.scalars().all():
            stat = topic_stats.get(t.code) or {}
            record = prog_map.get(t.code)
            topic_rows.append({
                "topic_code": t.code,
                "topic_name": t.name,
                "session_total": stat.get("total", 0),
                "session_correct": stat.get("correct", 0),
                "practice_count": record.practice_count if record else 0,
                "correct_count": record.correct_count if record else 0,
                "status": record.status if record else "not_started",
            })

    return ChallengeResult(
        session_id=session.id,
        total_count=total,
        correct_count=correct_count,
        accuracy=accuracy,
        passed=passed,
        stars=stars,
        details=details,
        topics=topic_rows,
    )


# ============ 样板题校验（C2-1）============

@router.get("/samples")
async def get_sample_questions(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """样板题校验预览：返回全部 source='sample_v2' 题目（含 audio_text 供听力 TTS 预览）。

    - 按 rowid 保序，使同 group_id 的听力组题相邻，前端可"音频只播一次、多题依次"。
    - 仅供样板质量人工校验；生产闯关另走 _pick_grammar_questions 的过滤与组卷流程。
    """
    sql = text("""
        SELECT id, question_type, difficulty, grade, content
        FROM questions
        WHERE source = 'sample_v2'
        ORDER BY rowid
    """)
    result = await db.execute(sql)
    items = []
    for r in result.fetchall():
        content = r[4]
        if isinstance(content, str):
            try:
                content = json.loads(content)
            except Exception:
                content = {}
        items.append({
            "id": r[0],
            "question_type": r[1],
            "difficulty": r[2] or 2,
            "grade": r[3],
            "content": content or {},
        })
    return {"total": len(items), "questions": items}
