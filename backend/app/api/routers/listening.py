"""
英语听力练习 API 路由

流程：
1. GET  /tree        听力知识点树（题型轴 / 能力轴）+ 每节点可用题数
2. POST /sessions    按选中知识点抽题组会话（同 group_id 整组抽取、共享一段音频）
3. GET  /sessions/{id}      获取会话（含题目与音频，不含答案）
4. POST /sessions/{id}/submit  提交判分，回传逐题正误 + 解析 + 听力原文
5. GET  /history     本人近期会话成绩
"""
import json
import random
import uuid as _uuid
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User, UserRole
from app.models.student import Student
from app.models.listening import ListeningSession
from app.services.number_grading import is_question_judgeable

router = APIRouter(prefix="/listening", tags=["listening"])


# ============ Schemas ============

class ListeningStartRequest(BaseModel):
    kp_ids: List[str] = Field(default_factory=list)   # 选中的题型/能力节点（可为空，与 level 至少选其一）
    level: Optional[int] = Field(None, ge=1, le=3)     # 听力难度：1 基础 / 2 进阶 / 3 挑战（None=不限）
    max_groups: int = Field(4, ge=1, le=6)   # 每次会话最多几个音频组


class ListeningAnswer(BaseModel):
    question_id: str
    student_answer: str = ""


class ListeningSubmitRequest(BaseModel):
    answers: List[ListeningAnswer]
    duration_seconds: int = Field(0, ge=0)


class ListeningCheckRequest(BaseModel):
    question_id: str
    student_answer: str = ""


# ============ 内部工具 ============

async def _get_student(current_user: User, db: AsyncSession) -> Student:
    if current_user.role not in [UserRole.STUDENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="仅学生可使用")
    result = await db.execute(select(Student).where(Student.user_id == current_user.id))
    student = result.scalar_one_or_none()
    if not student:
        from app.services import policy_service as _pol
        student = Student(
            id=_uuid.uuid4().hex[:36],
            user_id=current_user.id,
            grade=current_user.grade if hasattr(current_user, "grade") else None,
            region_id=_pol.default_region_id(),
            region_year_id=_pol.default_year_id(),
        )
        db.add(student)
        await db.commit()
        await db.refresh(student)
    return student


def _loads(v):
    if isinstance(v, str):
        try:
            return json.loads(v)
        except Exception:
            return {}
    return v or {}


# ============ 端点 ============

@router.get("/tree")
async def get_tree(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """听力知识点树 + 每节点可用题数（module='listening' 且已挂该节点）+ 各难度可用题数"""
    counts = await db.execute(text("""
        SELECT qkp.knowledge_point_id, COUNT(*) AS c
        FROM question_knowledge_points qkp
        JOIN questions q ON q.id = qkp.question_id
        WHERE json_extract(q.content, '$.module') = 'listening'
          AND json_extract(q.content, '$.audio_text') IS NOT NULL
          AND (q.status IS NULL OR q.status = 'active')
        GROUP BY qkp.knowledge_point_id
    """))
    count_map = {r[0]: r[1] for r in counts.fetchall()}

    # 各难度可用题数（同一模块题库，按 content.listening_level 统计）
    lvl_rows = await db.execute(text("""
        SELECT json_extract(q.content, '$.listening_level') AS lvl, COUNT(*) AS c
        FROM questions q
        WHERE q.subject = 'EN'
          AND json_extract(q.content, '$.module') = 'listening'
          AND json_extract(q.content, '$.audio_text') IS NOT NULL
          AND (q.status IS NULL OR q.status = 'active')
        GROUP BY lvl
    """))
    lvl_map = {int(r[0]): r[1] for r in lvl_rows.fetchall() if r[0] is not None}
    level_meta = [
        (1, "基础（听词/单句）", "适合一年级：只听一个单词或一句话"),
        (2, "进阶（几句话）", "2~4 句的小对话或微短文，一个问题"),
        (3, "挑战（整段）", "长对话或整段短文，多问题"),
    ]
    levels = [{"level": lv, "name": nm, "description": ds,
               "available_count": lvl_map.get(lv, 0)} for lv, nm, ds in level_meta]

    rows = await db.execute(text("""
        SELECT id, code, name, parent_id, description
        FROM knowledge_points
        WHERE subject = 'EN' AND dimension = 'listening'
        ORDER BY code
    """))
    nodes = rows.fetchall()
    name_by_id = {r[0]: r[2] for r in nodes}

    qt, sk = [], []
    for r in nodes:
        nid, code, name, parent_id, desc = r[0], r[1], r[2], r[3], r[4]
        if not code or code == "LST":
            continue  # 根节点不可选
        axis = "type" if code.startswith("LST-QT-") else "skill"
        item = {
            "id": nid, "code": code, "name": name,
            "parent": name_by_id.get(parent_id, ""),
            "description": desc or "", "available_count": count_map.get(nid, 0),
        }
        (qt if axis == "type" else sk).append(item)

    return {"types": qt, "skills": sk, "levels": levels}


@router.post("/sessions")
async def create_session(
    request: ListeningStartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """按难度/知识点抽题组会话；同 group_id 的题整组抽取、共享一段音频

    kp_ids 与 level 均为空时视为「综合·全部难度」，从整个听力题库随机抽题（一键开练默认）。
    """
    student = await _get_student(current_user, db)

    # 候选题：module=listening + audio 非空 +（难度过滤）+（知识点过滤）
    conditions = [
        "q.subject = 'EN'",
        "(q.status IS NULL OR q.status = 'active')",
        "json_extract(q.content, '$.module') = 'listening'",
        "json_extract(q.content, '$.audio_text') IS NOT NULL",
    ]
    params: dict = {}
    join = ""
    if request.level:
        conditions.append("json_extract(q.content, '$.listening_level') = :lvl")
        params["lvl"] = request.level
    if request.kp_ids:
        ph = ",".join(f":kp{i}" for i in range(len(request.kp_ids)))
        params.update({f"kp{i}": kid for i, kid in enumerate(request.kp_ids)})
        join = "JOIN question_knowledge_points qkp ON qkp.question_id = q.id"
        conditions.append(f"qkp.knowledge_point_id IN ({ph})")
    sql = text(f"""
        SELECT DISTINCT q.id, q.question_type, q.difficulty, q.grade, q.content, q.answer
        FROM questions q
        {join}
        WHERE {' AND '.join(conditions)}
    """)
    rows = (await db.execute(sql, params)).fetchall()
    if not rows:
        raise HTTPException(status_code=400, detail="所选范围暂无听力题，请换其他难度或知识点")

    # 听力和语法/数学随手练用同一套判据：缺选项或缺答案的题不能给学生做（审计 F09）
    usable = [r for r in rows if is_question_judgeable(r[1], _loads(r[4]), _loads(r[5]))]
    isolated = len(rows) - len(usable)
    if not usable:
        raise HTTPException(
            status_code=400,
            detail=f"所选范围的 {len(rows)} 道听力题都缺标准答案或选项，已隔离，请先补全题目",
        )

    # 按 group_id 聚组（无 group_id 的单题自成一组）
    groups: dict = {}
    for r in usable:
        content = _loads(r[4])
        gid = content.get("group_id") or f"single::{r[0]}"
        groups.setdefault(gid, []).append({"id": r[0], "qt": r[1], "content": content, "answer": _loads(r[5])})

    # 随机挑选组，累计不超过 max_groups 组
    gids = list(groups.keys())
    random.shuffle(gids)
    chosen = gids[: request.max_groups]

    items = []
    total = 0
    for gi, gid in enumerate(chosen):
        qs = groups[gid]
        first_content = qs[0]["content"]
        q_payload = []
        for qi, q in enumerate(qs):
            c = q["content"]
            q_payload.append({
                "q_index": qi,
                "question_id": q["id"],
                "question_type": q["qt"],
                "text": c.get("text", ""),
                "options": c.get("options", {}) if q["qt"] == "choice" else {},
                "images": c.get("images", []),
                "sub_type": c.get("sub_type", ""),
            })
        items.append({
            "group_index": gi,
            "group_id": first_content.get("group_id"),
            "audio_text": first_content.get("audio_text", ""),
            "audio_plays": first_content.get("audio_plays", 2),
            "is_dialogue": bool(first_content.get("group_id")) or _looks_dialogue(first_content.get("audio_text", "")),
            "questions": q_payload,
        })
        total += len(q_payload)

    session = ListeningSession(
        student_id=student.id,
        kp_ids=request.kp_ids,
        total_count=total,
        status="in_progress",
        items=items,
        created_at=datetime.utcnow(),
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    return {
        "session_id": session.id,
        "total_count": total,
        "group_count": len(items),
        "isolated_count": isolated,   # 本次因缺答案/缺选项被隔开的候选题数
        "items": items,
    }


def _looks_dialogue(audio_text: str) -> bool:
    import re
    return bool(audio_text) and bool(re.search(r"^\s*[\w']+\s*:", audio_text, re.M))


@router.get("/sessions/{session_id}")
async def get_session(
    session_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    student = await _get_student(current_user, db)
    session = (await db.execute(
        select(ListeningSession).where(
            ListeningSession.id == session_id,
            ListeningSession.student_id == student.id,
        )
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="听力会话不存在")
    return {
        "session_id": session.id,
        "status": session.status,
        "total_count": session.total_count,
        "correct_count": session.correct_count,
        "accuracy": session.accuracy,
        "duration_seconds": session.duration_seconds,
        "items": session.items,
    }


@router.post("/sessions/{session_id}/submit")
async def submit_session(
    session_id: str,
    request: ListeningSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    student = await _get_student(current_user, db)
    session = (await db.execute(
        select(ListeningSession).where(
            ListeningSession.id == session_id,
            ListeningSession.student_id == student.id,
        )
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="听力会话不存在")
    if session.status != "in_progress":
        raise HTTPException(status_code=400, detail="该练习已提交")

    ans_map = {a.question_id: (a.student_answer or "").strip() for a in request.answers}

    # 取回正确答案用于判分
    qids = [q["question_id"] for g in (session.items or []) for q in g["questions"]]
    correct_info = {}
    if qids:
        ph = ",".join(f":q{i}" for i in range(len(qids)))
        rows = (await db.execute(
            text(f"SELECT id, content, answer FROM questions WHERE id IN ({ph})"),
            {f"q{i}": qid for i, qid in enumerate(qids)},
        )).fetchall()
        for r in rows:
            c = _loads(r[1])
            a = _loads(r[2])
            correct_info[r[0]] = {
                "correct": a.get("correct") or c.get("answer") or "",
                "explanation": a.get("explanation") or c.get("explanation") or "",
            }

    items = session.items or []
    correct_count = 0
    total = 0
    for g in items:
        g["audio_text"] = g.get("audio_text", "")
        for q in g["questions"]:
            total += 1
            info = correct_info.get(q["question_id"], {})
            correct = str(info.get("correct", ""))
            student_ans = ans_map.get(q["question_id"], "")
            ok = _judge(q["question_type"], correct, student_ans)
            if ok:
                correct_count += 1
            q["student_answer"] = student_ans
            q["correct"] = correct
            q["explanation"] = info.get("explanation", "")
            q["is_correct"] = 1 if ok else 0

    accuracy = round(correct_count / total * 100, 1) if total else 0.0
    session.items = items
    session.total_count = total
    session.correct_count = correct_count
    session.accuracy = accuracy
    session.duration_seconds = request.duration_seconds
    session.status = "submitted"
    session.submitted_at = datetime.utcnow()
    await db.commit()

    return {
        "session_id": session.id,
        "total_count": total,
        "correct_count": correct_count,
        "accuracy": accuracy,
        "duration_seconds": session.duration_seconds,
        "items": items,
    }


def _judge(qt: str, correct: str, student: str) -> bool:
    if not student:
        return False
    if qt in ("choice", "judgment"):
        return student.strip().upper() == correct.strip().upper()
    # fill_blank：忽略大小写与首尾空格
    return student.strip().lower() == correct.strip().lower()


@router.post("/sessions/{session_id}/check")
async def check_answer(
    session_id: str,
    request: ListeningCheckRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """单题即时判分：校验题目属于该会话后，返回正误/正确答案/解析（不改变会话状态）。

    供“一题一反馈→下一题”的练习流使用；最终仍由 /submit 汇总落库。
    """
    student = await _get_student(current_user, db)
    session = (await db.execute(
        select(ListeningSession).where(
            ListeningSession.id == session_id,
            ListeningSession.student_id == student.id,
        )
    )).scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="听力会话不存在")

    qids = [q["question_id"] for g in (session.items or []) for q in g["questions"]]
    if request.question_id not in qids:
        raise HTTPException(status_code=400, detail="该题不属于当前练习")
    q_type = next(
        (q["question_type"] for g in (session.items or []) for q in g["questions"]
         if q["question_id"] == request.question_id),
        "choice",
    )

    r = (await db.execute(
        text("SELECT content, answer FROM questions WHERE id = :qid"),
        {"qid": request.question_id},
    )).first()
    c = _loads(r[0]) if r else {}
    a = _loads(r[1]) if r else {}
    correct = str(a.get("correct") or c.get("answer") or "")
    explanation = a.get("explanation") or c.get("explanation") or ""
    student_ans = (request.student_answer or "").strip()
    ok = _judge(q_type, correct, student_ans)

    return {
        "question_id": request.question_id,
        "is_correct": 1 if ok else 0,
        "correct": correct,
        "explanation": explanation,
    }


@router.get("/history")
async def get_history(
    limit: int = 10,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    student = await _get_student(current_user, db)
    rows = (await db.execute(
        select(ListeningSession).where(
            ListeningSession.student_id == student.id,
            ListeningSession.status == "submitted",
        ).order_by(ListeningSession.created_at.desc()).limit(limit)
    )).scalars().all()
    return {
        "sessions": [{
            "session_id": s.id,
            "total_count": s.total_count,
            "correct_count": s.correct_count,
            "accuracy": s.accuracy,
            "duration_seconds": s.duration_seconds,
            "created_at": s.created_at.isoformat() if s.created_at else None,
        } for s in rows]
    }
