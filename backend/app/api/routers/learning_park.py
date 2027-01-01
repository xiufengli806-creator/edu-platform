"""
知识乐园 API 路由（通用 学→练→闯 框架）
- 知识域列表/内容单元学习
- 单元练习题（AI 生成 + 落库）
- 域级大关卡闯关（抽题/判分/星级）
"""
import random
from datetime import datetime
from typing import Optional, List, Dict, Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.student import Student
from app.models.question import Question
from app.models.learning_park import (
    ParkDomain, ParkUnit, ParkUnitQuestion,
    ParkLevel, ParkLevelSession, ParkLearnProgress,
)

router = APIRouter(prefix="/parks", tags=["知识乐园"])


# ============ 工具函数 ============

async def _get_student(current_user: User, db: AsyncSession) -> Student:
    result = await db.execute(select(Student).where(Student.user_id == current_user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="未找到学生信息")
    return student


def _stars_of(rate: float, pass_rate: float) -> int:
    if rate < pass_rate:
        return 0
    if rate >= 0.9:
        return 3
    if rate >= 0.75:
        return 2
    return 1


def _unit_text(unit: ParkUnit) -> str:
    """拼接单元所有知识块为纯文本（供 AI 出题）"""
    parts = [f"《{unit.title}》"]
    for sec in (unit.sections or []):
        title = sec.get("title") or ""
        content = sec.get("content") or ""
        parts.append(f"【{title}】\n{content}")
    return "\n\n".join(parts)


def _question_payload(question: Question) -> Dict[str, Any]:
    """题目下发（不含答案）"""
    return {
        "id": question.id,
        "question_type": question.question_type,
        "content": question.content or {},
        "difficulty": question.difficulty or 2,
    }


# ============ 知识域 ============

@router.get("")
async def list_parks(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """知识域列表（含当前学生的进度统计）"""
    domains = list((await db.execute(
        select(ParkDomain).where(ParkDomain.enabled == True).order_by(ParkDomain.sort_order.asc())
    )).scalars().all())
    if not domains:
        return []

    domain_ids = [d.id for d in domains]

    # 每域单元数
    unit_count_map = dict((await db.execute(
        select(ParkUnit.domain_id, func.count(ParkUnit.id))
        .where(ParkUnit.domain_id.in_(domain_ids))
        .group_by(ParkUnit.domain_id)
    )).all())

    # 学生进度（非学生角色返回零值）
    student = (await db.execute(select(Student).where(Student.user_id == current_user.id))).scalar_one_or_none()
    learned_map: Dict[str, int] = {}
    stars_map: Dict[str, int] = {}
    passed_map: Dict[str, int] = {}
    total_level_map: Dict[str, int] = {}

    levels = list((await db.execute(
        select(ParkLevel).where(ParkLevel.domain_id.in_(domain_ids))
    )).scalars().all())
    for lv in levels:
        total_level_map[lv.domain_id] = total_level_map.get(lv.domain_id, 0) + 1

    if student:
        unit_rows = (await db.execute(
            select(ParkUnit.domain_id, func.count(ParkLearnProgress.id))
            .join(ParkLearnProgress, ParkLearnProgress.unit_id == ParkUnit.id)
            .where(
                ParkUnit.domain_id.in_(domain_ids),
                ParkLearnProgress.student_id == student.id,
                ParkLearnProgress.finished == True,
            )
            .group_by(ParkUnit.domain_id)
        )).all()
        learned_map = dict(unit_rows)

        # 每域星级：每关取最佳成绩，求和
        level_ids = [lv.id for lv in levels]
        if level_ids:
            sessions = list((await db.execute(
                select(ParkLevelSession).where(
                    ParkLevelSession.student_id == student.id,
                    ParkLevelSession.level_id.in_(level_ids),
                    ParkLevelSession.status == "submitted",
                )
            )).scalars().all())
            level_domain = {lv.id: lv.domain_id for lv in levels}
            best_stars: Dict[str, int] = {}
            best_passed: Dict[str, bool] = {}
            for s in sessions:
                if s.level_id not in best_stars or (s.stars or 0) > best_stars[s.level_id]:
                    best_stars[s.level_id] = s.stars or 0
                best_passed[s.level_id] = best_passed.get(s.level_id, False) or bool(s.passed)
            for lv_id, st in best_stars.items():
                did = level_domain[lv_id]
                stars_map[did] = stars_map.get(did, 0) + st
                if best_passed.get(lv_id):
                    passed_map[did] = passed_map.get(did, 0) + 1

    items = []
    for d in domains:
        items.append({
            "id": d.id,
            "code": d.code,
            "name": d.name,
            "icon": d.icon,
            "description": d.description,
            "unit_count": unit_count_map.get(d.id, 0),
            "level_count": total_level_map.get(d.id, 0),
            "learned_count": learned_map.get(d.id, 0),
            "total_stars": stars_map.get(d.id, 0),
            "passed_levels": passed_map.get(d.id, 0),
        })
    return items


# ============ 内容单元 ============

@router.get("/units/{unit_id}")
async def get_unit(
    unit_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """内容单元详情（sections）"""
    unit = (await db.execute(select(ParkUnit).where(ParkUnit.id == unit_id))).scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=404, detail="内容单元不存在")
    domain = (await db.execute(select(ParkDomain).where(ParkDomain.id == unit.domain_id))).scalar_one_or_none()

    student = (await db.execute(select(Student).where(Student.user_id == current_user.id))).scalar_one_or_none()
    progress = None
    question_count = 0
    if student:
        progress = (await db.execute(
            select(ParkLearnProgress).where(
                ParkLearnProgress.student_id == student.id,
                ParkLearnProgress.unit_id == unit.id,
            )
        )).scalar_one_or_none()
    question_count = (await db.execute(
        select(func.count(ParkUnitQuestion.id)).where(ParkUnitQuestion.unit_id == unit.id)
    )).scalar() or 0

    return {
        "id": unit.id,
        "domain_code": domain.code if domain else None,
        "domain_name": domain.name if domain else None,
        "group_name": unit.group_name,
        "title": unit.title,
        "subtitle": unit.subtitle,
        "sections": unit.sections or [],
        "word_count": unit.word_count or 0,
        "question_count": question_count,
        "finished": bool(progress.finished) if progress else False,
        "quiz_done": bool(progress.quiz_done) if progress else False,
    }


class UnitProgressUpdate(BaseModel):
    finished: bool = True


@router.post("/units/{unit_id}/progress")
async def update_unit_progress(
    unit_id: str,
    data: UnitProgressUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """上报单元学习完成"""
    student = await _get_student(current_user, db)
    unit = (await db.execute(select(ParkUnit).where(ParkUnit.id == unit_id))).scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=404, detail="内容单元不存在")
    progress = (await db.execute(
        select(ParkLearnProgress).where(
            ParkLearnProgress.student_id == student.id,
            ParkLearnProgress.unit_id == unit.id,
        )
    )).scalar_one_or_none()
    if not progress:
        progress = ParkLearnProgress(student_id=student.id, unit_id=unit.id)
        db.add(progress)
    progress.finished = data.finished
    await db.commit()
    return {"unit_id": unit.id, "finished": progress.finished}


@router.get("/{code}/units")
async def list_units(
    code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """域内内容单元列表（分组 + 学习进度标记）"""
    domain = (await db.execute(select(ParkDomain).where(ParkDomain.code == code))).scalar_one_or_none()
    if not domain:
        raise HTTPException(status_code=404, detail="知识域不存在")

    units = list((await db.execute(
        select(ParkUnit).where(ParkUnit.domain_id == domain.id).order_by(ParkUnit.sort_order.asc())
    )).scalars().all())

    student = (await db.execute(select(Student).where(Student.user_id == current_user.id))).scalar_one_or_none()
    progress_map: Dict[str, ParkLearnProgress] = {}
    if student and units:
        rows = (await db.execute(
            select(ParkLearnProgress).where(
                ParkLearnProgress.student_id == student.id,
                ParkLearnProgress.unit_id.in_([u.id for u in units]),
            )
        )).scalars().all()
        progress_map = {p.unit_id: p for p in rows}

    items = []
    for u in units:
        p = progress_map.get(u.id)
        items.append({
            "id": u.id,
            "group_name": u.group_name,
            "title": u.title,
            "subtitle": u.subtitle,
            "sort_order": u.sort_order,
            "word_count": u.word_count or 0,
            "finished": bool(p.finished) if p else False,
            "quiz_done": bool(p.quiz_done) if p else False,
        })

    return {
        "domain": {
            "id": domain.id, "code": domain.code, "name": domain.name,
            "icon": domain.icon, "description": domain.description,
        },
        "units": items,
    }


# ============ 单元练习题 ============

def _build_unit_quiz_prompt(unit: ParkUnit, count: int) -> str:
    return f"""请根据下面这个知识单元《{unit.title}》的内容，出 {count} 道练习题，用于检验小学生对内容的掌握情况。

【出题要求】
1. 题型混合：选择题(choice)、判断题(judgment)，选择题至少占一半。
2. 所有题目的答案必须能在原文中找到依据，不要出超纲或有争议的问题。
3. 语言通俗有趣，适合小学生阅读。
4. 选择题必须有4个选项，正确选项位置随机分布。
5. 判断题的正确答案只能是"对"或"错"。

【输出格式】严格输出 JSON，不要输出其他内容：
```json
{{"questions": [
  {{"question_type": "choice", "question_text": "题干", "options": ["选项1", "选项2", "选项3", "选项4"], "correct_answer": "A", "explanation": "解析", "difficulty": 2}},
  {{"question_type": "judgment", "question_text": "判断陈述", "correct_answer": "对", "explanation": "解析", "difficulty": 2}}
]}}
```

【单元内容】
{_unit_text(unit)[:5000]}
"""


async def _generate_unit_questions(
    db: AsyncSession,
    unit: ParkUnit,
    count: int,
    created_by: str,
) -> List[Question]:
    """对单元调用 AI 出题并入库（含单元关联）"""
    from app.api.routers.question_generate import _call_ai_for_questions

    prompt = _build_unit_quiz_prompt(unit, count)
    try:
        ai_questions = await _call_ai_for_questions(prompt, count)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"AI出题失败：{e}")

    created: List[Question] = []
    type_alias = {"judge": "judgment", "fill": "fill_blank", "multiple_choice": "choice", "single_choice": "choice"}
    for q_data in ai_questions:
        try:
            q_type = type_alias.get(q_data.get("question_type", ""), q_data.get("question_type", ""))
            if q_type not in ("choice", "judgment", "fill_blank"):
                continue
            content: Dict[str, Any] = {"text": q_data.get("question_text", "")}
            if q_type == "choice":
                options = q_data.get("options") or []
                if len(options) < 2:
                    continue
                content["options"] = options
            if q_type == "fill_blank":
                word_bank = q_data.get("word_bank") or []
                if word_bank:
                    content["word_bank"] = word_bank
            correct = q_data.get("correct_answer", "")
            if not content["text"] or not correct:
                continue
            question = Question(
                subject="ZH",
                question_type=q_type,
                difficulty=int(q_data.get("difficulty", 2)),
                content=content,
                answer={"correct": str(correct)},
                analysis=q_data.get("explanation", ""),
                source="park_generate",
                created_by=created_by,
            )
            db.add(question)
            await db.flush()
            db.add(ParkUnitQuestion(unit_id=unit.id, question_id=question.id, question_source="ai"))
            created.append(question)
        except Exception:
            continue
    if created:
        await db.commit()
    return created


class UnitQuizRequest(BaseModel):
    question_count: int = Field(5, ge=1, le=20)


@router.post("/units/{unit_id}/quiz")
async def create_unit_quiz(
    unit_id: str,
    req: UnitQuizRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """获取单元练习题：优先取已有关联题，不足时 AI 补题并落库"""
    student = await _get_student(current_user, db)
    unit = (await db.execute(select(ParkUnit).where(ParkUnit.id == unit_id))).scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=404, detail="内容单元不存在")

    rows = (await db.execute(
        select(Question)
        .join(ParkUnitQuestion, ParkUnitQuestion.question_id == Question.id)
        .where(
            ParkUnitQuestion.unit_id == unit.id,
            or_(Question.status.is_(None), Question.status == "active"),  # C1 清洗：跳过已下架题
        )
    )).scalars().all()
    pool = list(rows)
    random.shuffle(pool)
    picked = pool[:req.question_count]

    need = req.question_count - len(picked)
    if need > 0:
        new_qs = await _generate_unit_questions(db, unit, need, current_user.id)
        picked.extend(new_qs[:need])

    if not picked:
        raise HTTPException(status_code=502, detail="未能生成题目，请稍后重试")

    random.shuffle(picked)

    # 标记练习进行中不强制，提交后再标 quiz_done
    return {
        "unit_id": unit.id,
        "unit_title": unit.title,
        "questions": [_question_payload(q) for q in picked],
    }


class QuizAnswerItem(BaseModel):
    question_id: str
    answer: str


class UnitQuizSubmitRequest(BaseModel):
    answers: List[QuizAnswerItem]


@router.post("/units/{unit_id}/quiz/submit")
async def submit_unit_quiz(
    unit_id: str,
    req: UnitQuizSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交单元练习答案：判分 + 标记 quiz_done"""
    student = await _get_student(current_user, db)
    unit = (await db.execute(select(ParkUnit).where(ParkUnit.id == unit_id))).scalar_one_or_none()
    if not unit:
        raise HTTPException(status_code=404, detail="内容单元不存在")
    if not req.answers:
        raise HTTPException(status_code=400, detail="答案不能为空")

    from app.api.routers.practice import _judge_answer

    q_map = {q.id: q for q in (await db.execute(
        select(Question).where(Question.id.in_([a.question_id for a in req.answers]))
    )).scalars().all()}

    details = []
    correct_count = 0
    for item in req.answers:
        question = q_map.get(item.question_id)
        if not question:
            continue
        is_correct = _judge_answer(question, item.answer)
        correct_count += is_correct
        details.append({
            "question_id": question.id,
            "question_text": (question.content or {}).get("text", ""),
            "question_type": question.question_type,
            "options": (question.content or {}).get("options"),
            "word_bank": (question.content or {}).get("word_bank"),
            "student_answer": item.answer,
            "correct_answer": str((question.answer or {}).get("correct", "")),
            "analysis": question.analysis or "",
            "is_correct": is_correct,
        })

    total = len(details)
    # 标记练习完成
    progress = (await db.execute(
        select(ParkLearnProgress).where(
            ParkLearnProgress.student_id == student.id,
            ParkLearnProgress.unit_id == unit.id,
        )
    )).scalar_one_or_none()
    if not progress:
        progress = ParkLearnProgress(student_id=student.id, unit_id=unit.id)
        db.add(progress)
    progress.quiz_done = True
    await db.commit()

    return {
        "unit_id": unit.id,
        "total_count": total,
        "correct_count": correct_count,
        "accuracy": round(correct_count / total * 100) if total else 0,
        "details": details,
    }


# ============ 域级大关卡 ============

@router.get("/{code}/levels")
async def list_levels(
    code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """关卡列表（含解锁状态与最佳星级）"""
    domain = (await db.execute(select(ParkDomain).where(ParkDomain.code == code))).scalar_one_or_none()
    if not domain:
        raise HTTPException(status_code=404, detail="知识域不存在")

    levels = list((await db.execute(
        select(ParkLevel).where(ParkLevel.domain_id == domain.id).order_by(ParkLevel.level_no.asc())
    )).scalars().all())

    student = (await db.execute(select(Student).where(Student.user_id == current_user.id))).scalar_one_or_none()
    best_map: Dict[str, Dict[str, Any]] = {}
    if student and levels:
        sessions = (await db.execute(
            select(ParkLevelSession).where(
                ParkLevelSession.student_id == student.id,
                ParkLevelSession.level_id.in_([lv.id for lv in levels]),
                ParkLevelSession.status == "submitted",
            )
        )).scalars().all()
        for s in sessions:
            cur = best_map.get(s.level_id)
            if not cur or (s.stars or 0) > cur["stars"]:
                best_map[s.level_id] = {"stars": s.stars or 0, "passed": bool(s.passed)}
            elif s.passed:
                cur["passed"] = True

    # 关卡标题引用的单元名
    unit_ids_all = []
    for lv in levels:
        unit_ids_all.extend(lv.unit_ids or [])
    unit_title_map: Dict[str, str] = {}
    if unit_ids_all:
        unit_rows = (await db.execute(
            select(ParkUnit.id, ParkUnit.title).where(ParkUnit.id.in_(unit_ids_all))
        )).all()
        unit_title_map = dict(unit_rows)

    items = []
    prev_passed = True  # 第1关默认解锁
    for lv in levels:
        info = best_map.get(lv.id, {"stars": 0, "passed": False})
        items.append({
            "id": lv.id,
            "level_no": lv.level_no,
            "title": lv.title,
            "question_count": lv.question_count,
            "pass_rate": lv.pass_rate,
            "unit_titles": [unit_title_map.get(uid, "") for uid in (lv.unit_ids or []) if unit_title_map.get(uid)],
            "unlocked": prev_passed,
            "best_stars": info["stars"],
            "passed": info["passed"],
        })
        prev_passed = info["passed"]

    return {"domain_code": code, "levels": items}


class LevelStartResponse(BaseModel):
    session_id: str
    level_title: str
    questions: List[Dict[str, Any]]


@router.post("/levels/{level_id}/start", response_model=LevelStartResponse)
async def start_level(
    level_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """开启闯关：从关卡关联单元抽题，不足时 AI 补题"""
    student = await _get_student(current_user, db)
    level = (await db.execute(select(ParkLevel).where(ParkLevel.id == level_id))).scalar_one_or_none()
    if not level:
        raise HTTPException(status_code=404, detail="关卡不存在")

    # 解锁校验：上一关须通过（第1关除外）
    if level.level_no > 1:
        prev = (await db.execute(
            select(ParkLevel).where(
                ParkLevel.domain_id == level.domain_id,
                ParkLevel.level_no == level.level_no - 1,
            )
        )).scalar_one_or_none()
        if prev:
            prev_passed = (await db.execute(
                select(ParkLevelSession).where(
                    ParkLevelSession.student_id == student.id,
                    ParkLevelSession.level_id == prev.id,
                    ParkLevelSession.status == "submitted",
                    ParkLevelSession.passed == True,
                )
            )).scalars().first()
            if not prev_passed:
                raise HTTPException(status_code=403, detail="请先通过上一关")

    # 抽题：关卡关联单元的题库
    unit_ids = level.unit_ids or []
    rows = (await db.execute(
        select(Question)
        .join(ParkUnitQuestion, ParkUnitQuestion.question_id == Question.id)
        .where(
            ParkUnitQuestion.unit_id.in_(unit_ids),
            or_(Question.status.is_(None), Question.status == "active"),  # C1 清洗：跳过已下架题
        )
    )).scalars().all()
    pool = list(rows)
    random.shuffle(pool)
    picked = pool[:level.question_count]

    # 不足时按单元 AI 补题
    need = level.question_count - len(picked)
    if need > 0 and unit_ids:
        units = list((await db.execute(
            select(ParkUnit).where(ParkUnit.id.in_(unit_ids))
        )).scalars().all())
        # 优先从题量少的单元补
        qcount = dict((await db.execute(
            select(ParkUnitQuestion.unit_id, func.count(ParkUnitQuestion.id))
            .where(ParkUnitQuestion.unit_id.in_(unit_ids))
            .group_by(ParkUnitQuestion.unit_id)
        )).all())
        units.sort(key=lambda u: qcount.get(u.id, 0))
        for unit in units:
            if need <= 0:
                break
            batch = min(need, 5)
            new_qs = await _generate_unit_questions(db, unit, batch, current_user.id)
            picked.extend(new_qs)
            need = level.question_count - len(picked)

    if not picked:
        raise HTTPException(status_code=502, detail="本关暂无题目，请稍后重试")

    random.shuffle(picked)
    picked = picked[:level.question_count]

    session = ParkLevelSession(
        student_id=student.id,
        level_id=level.id,
        question_ids=[q.id for q in picked],
        status="in_progress",
        total_count=len(picked),
    )
    db.add(session)
    await db.commit()

    return LevelStartResponse(
        session_id=session.id,
        level_title=level.title,
        questions=[_question_payload(q) for q in picked],
    )


class LevelSubmitRequest(BaseModel):
    answers: List[QuizAnswerItem]


@router.post("/level-sessions/{session_id}/submit")
async def submit_level(
    session_id: str,
    req: LevelSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交闯关答案：判分 + 星级 + 过关判定"""
    student = await _get_student(current_user, db)
    session = (await db.execute(
        select(ParkLevelSession).where(
            ParkLevelSession.id == session_id,
            ParkLevelSession.student_id == student.id,
        )
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="闯关会话不存在")
    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="该闯关已提交过")
    if not req.answers:
        raise HTTPException(status_code=400, detail="答案不能为空")

    level = (await db.execute(select(ParkLevel).where(ParkLevel.id == session.level_id))).scalar_one_or_none()
    if not level:
        raise HTTPException(status_code=404, detail="关卡不存在")

    from app.api.routers.practice import _judge_answer

    q_map = {q.id: q for q in (await db.execute(
        select(Question).where(Question.id.in_(session.question_ids or []))
    )).scalars().all()}

    details = []
    correct_count = 0
    for item in req.answers:
        question = q_map.get(item.question_id)
        if not question:
            continue
        is_correct = _judge_answer(question, item.answer)
        correct_count += is_correct
        details.append({
            "question_id": question.id,
            "question_text": (question.content or {}).get("text", ""),
            "question_type": question.question_type,
            "options": (question.content or {}).get("options"),
            "word_bank": (question.content or {}).get("word_bank"),
            "student_answer": item.answer,
            "correct_answer": str((question.answer or {}).get("correct", "")),
            "analysis": question.analysis or "",
            "is_correct": is_correct,
        })

    total = len(details)
    rate = correct_count / total if total else 0.0
    stars = _stars_of(rate, level.pass_rate or 0.6)
    passed = rate >= (level.pass_rate or 0.6)

    session.details = details
    session.correct_count = correct_count
    session.total_count = total
    session.stars = stars
    session.passed = passed
    session.status = "submitted"
    session.submitted_at = datetime.utcnow()
    await db.commit()

    return {
        "session_id": session.id,
        "level_id": level.id,
        "level_title": level.title,
        "total_count": total,
        "correct_count": correct_count,
        "accuracy": round(rate * 100),
        "stars": stars,
        "passed": passed,
        "details": details,
    }


@router.get("/level-sessions/{session_id}")
async def get_level_result(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """查询已提交闯关的结果（刷新结果页用）"""
    student = await _get_student(current_user, db)
    session = (await db.execute(
        select(ParkLevelSession).where(
            ParkLevelSession.id == session_id,
            ParkLevelSession.student_id == student.id,
        )
    )).scalar_one_or_none()
    if not session or session.status != "submitted":
        raise HTTPException(status_code=404, detail="闯关结果不存在")
    total = session.total_count or 0
    return {
        "session_id": session.id,
        "level_id": session.level_id,
        "total_count": total,
        "correct_count": session.correct_count or 0,
        "accuracy": round(session.correct_count / total * 100) if total else 0,
        "stars": session.stars or 0,
        "passed": bool(session.passed),
        "details": session.details or [],
    }
