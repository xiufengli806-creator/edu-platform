"""Power Up textbook practice and per-student attempt history."""
import json
from datetime import datetime
from pathlib import Path
from random import choice
from uuid import NAMESPACE_URL, UUID, uuid5

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert as postgres_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.routers.power_up_pu0 import PU0_UNIT_8, PU0_UNIT_9
from app.api.routers.practice import _get_student
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.mistake_record import MistakeRecord
from app.models.practice import PracticeSession
from app.models.question import Question
from app.models.student import Student
from app.models.user import User

router = APIRouter(prefix="/power-up", tags=["power-up"])

# Choice answers are option text. The ordering question uses exact phrase order.
PU1_UNIT_1 = [
    ("Which one can you use to erase a pencil mark?",
     ["A ruler", "A rubber", "A crayon"], "A rubber", "用橡皮擦掉铅笔写的字。橡皮是 rubber。"),
    ("I have two ___.",
     ["pencil", "pencils", "a pencil"], "pencils", "two 表示两支，pencil 要用复数 pencils。"),
    ("The book is on the desk. 书在哪里？",
     ["桌子下面", "桌子旁边", "桌子上面"], "桌子上面", "on the desk 表示在桌子上面。"),
    ("The crayon is ___ the pencil case. You need to open the case to get it.",
     ["in", "on", "under"], "in", "要打开铅笔盒才能拿到蜡笔，所以蜡笔在盒子里，用 in。"),
    ("___ are my books.",
     ["This", "These", "It"], "These", "books 是复数，用 These are 来介绍近处的多件物品。"),
    ("___ the blue pen?",
     ["Where are", "Where is", "What are"], "Where is", "问一支钢笔的位置，用 Where is。"),
    ("Which question asks about the location of two pencils?",
     ["Where is the pencil?", "Where are the pencils?", "Where the pencils are?"],
     "Where are the pencils?", "问两支铅笔的位置，用 Where are，are 放在 the pencils 前。"),
    ("老师请你打开书。她会怎么说？",
     ["Close your book, please.", "Look at the board, please.", "Open your book, please."],
     "Open your book, please.", "open your book 表示打开书。"),
    ("A: Where’s my bag?\nB: ___",
     ["It’s under your chair.", "It’s blue.", "These are my books."],
     "It’s under your chair.", "Where’s 问位置，under your chair 指出了书包的位置。"),
    ("把词组排成问句。",
     ["the rubber", "is", "Where"], ["Where", "is", "the rubber"],
     "问一件物品的位置时，按 Where + is + 物品的顺序组句。"),
]
UNITS = {
    "PU1-HELLO": ("PU1", 0, "Hello Unit", []),
    "PU1-U1": ("PU1", 1, "Our New School", PU1_UNIT_1),
    "PU1-U2": ("PU1", 2, "All about us", []),
    "PU1-U3": ("PU1", 3, "Fun on the farm", []),
    "PU1-U4": ("PU1", 4, "Food with friends", []),
    "PU1-U5": ("PU1", 5, "Happy birthday!", []),
    "PU1-U6": ("PU1", 6, "A day out", []),
    "PU1-U7": ("PU1", 7, "Let’s play!", []),
    "PU1-U8": ("PU1", 8, "At home", []),
    "PU1-U9": ("PU1", 9, "Happy holidays", []),
    "PU0-HELLO": ("PU0", 0, "Hello Unit", []),
    "PU0-U1": ("PU0", 1, "Friends and family", []),
    "PU0-U2": ("PU0", 2, "At school", []),
    "PU0-U3": ("PU0", 3, "Food shopping", []),
    "PU0-U4": ("PU0", 4, "At home", []),
    "PU0-U5": ("PU0", 5, "My body", []),
    "PU0-U6": ("PU0", 6, "My toys", []),
    "PU0-U7": ("PU0", 7, "Free time", []),
    "PU0-U8": ("PU0", 8, "We are having fun", PU0_UNIT_8),
    "PU0-U9": ("PU0", 9, "Moving to the farm", PU0_UNIT_9),
}


def _question_records(questions):
    return [
        {"text": prompt, "options": options, "correct_answer": answer, "explanation": explanation}
        for prompt, options, answer, explanation in questions
    ]


ROUND_BANK = json.loads(Path(__file__).with_name("power_up_rounds.json").read_text(encoding="utf-8"))
pu1_questions = _question_records(PU1_UNIT_1)
pu1_questions[2].update(text="The book is on the desk. Where is the book?",
                        options=["Under the desk", "Next to the desk", "On the desk"],
                        correct_answer="On the desk")
pu1_questions[7]["text"] = "Your book is closed. What can your teacher say to ask you to open it?"
pu1_questions[9]["text"] = "Put the words in order to make a question."
ROUND_BANK["PU1-U1"] = [pu1_questions]
PREVIOUS_BANK_ROUNDS = {"PU1-U1": 1, "PU0-U8": 3, "PU0-U9": 3}
for unit, rounds in ROUND_BANK.items():
    for variant, questions in enumerate(rounds, 1):
        for position, question in enumerate(questions, 1):
            question["id"] = str(uuid5(NAMESPACE_URL, f"powerup/{unit}/{variant}/{position}"))


async def _unit_rounds(db: AsyncSession, unit_id: str):
    """Prefer complete database groups and use bundled groups as a fallback."""
    rounds = list(ROUND_BANK.get(unit_id, ()))
    rows = (await db.scalars(select(Question).where(
        Question.source == "power_up_bank", Question.subject == "EN",
        Question.content["unit_id"].as_string() == unit_id,
    ))).all()
    groups = {}
    for row in rows:
        content = row.content
        groups.setdefault(content["variant"], {})[content["position"]] = {
            "id": row.id, "text": content["text"], "options": content["options"],
            "correct_answer": row.answer["correct"], "explanation": row.analysis,
            **({"audio_id": content["audio_id"], "transcript": content["transcript"]}
               if "audio_id" in content else {}),
        }
    for variant, questions in sorted(groups.items()):
        if set(questions) != set(range(1, 11)):
            continue
        group = [questions[position] for position in range(1, 11)]
        if 1 <= variant <= len(rounds):
            rounds[variant - 1] = group
        elif variant == len(rounds) + 1:
            rounds.append(group)
    if not rounds:
        raise HTTPException(404, "该单元暂无练习")
    return rounds


def _question_payload(questions):
    return [
        {
            "text": question["text"],
            "options": question["options"],
            "type": "choice" if isinstance(question["correct_answer"], str) else "ordering",
            **({"audio_id": question["audio_id"]} if "audio_id" in question else {}),
        }
        for question in questions
    ]


class Submission(BaseModel):
    session_id: UUID
    answers: list[str | list[str]] = Field(min_length=1, max_length=30)


class MistakeSelection(BaseModel):
    mistake_ids: list[UUID] = Field(min_length=1, max_length=30)


def _unit(unit_id: str):
    if unit_id not in UNITS:
        raise HTTPException(404, "该单元暂无练习")
    return UNITS[unit_id]


def _sessions(student_id: str, unit_id: str):
    return (
        PracticeSession.student_id == student_id,
        PracticeSession.subject == f"powerup:{unit_id}",
        PracticeSession.status == "submitted",
    )


@router.get("/units")
async def list_units(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    imported = set((await db.scalars(
        select(Question.content["unit_id"].as_string()).where(Question.source == "power_up_bank").distinct()
    )).all())
    return [
        {"id": unit_id, "level": level, "number": number, "title": title}
        for unit_id, (level, number, title, _) in UNITS.items()
        if unit_id in ROUND_BANK or unit_id in imported
    ]


@router.get("/units/{unit_id}/questions")
async def get_questions(unit_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    *_, legacy_questions = _unit(unit_id)
    return _question_payload(_question_records(legacy_questions) or (await _unit_rounds(db, unit_id))[0])


@router.get("/units/{unit_id}/stats")
async def get_stats(unit_id: str, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    _unit(unit_id)
    student = await _get_student(user, db)
    filters = _sessions(student.id, unit_id)
    rounds, total, correct = (await db.execute(
        select(func.count(), func.coalesce(func.sum(PracticeSession.total_count), 0),
               func.coalesce(func.sum(PracticeSession.correct_count), 0)).where(*filters)
    )).one()
    recent = (await db.execute(
        select(PracticeSession.id, PracticeSession.total_count, PracticeSession.correct_count,
               PracticeSession.submitted_at).where(*filters)
        .order_by(PracticeSession.submitted_at.desc(), PracticeSession.id.desc())
    )).mappings().all()
    pending = await _pending_round(db, student.id, unit_id, _bank_ids(await _unit_rounds(db, unit_id)))
    return {"rounds": rounds, "accuracy": round(100 * correct / total, 1) if total else None,
            "recent": [dict(row) for row in recent], "has_pending_round": pending is not None}


async def _lock_student(db: AsyncSession, student_id: str):
    # An UPDATE also serializes writes per student on SQLite.
    await db.execute(update(Student).where(Student.id == student_id).values(updated_at=Student.updated_at))


def _session_payload(session: PracticeSession):
    return {"session_id": session.id, "questions": _question_payload(session.details)}


async def _save_session(db: AsyncSession, student_id: str, unit_id: str, questions: list[dict]):
    session = PracticeSession(
        student_id=student_id, subject=f"powerup:{unit_id}", status="in_progress",
        knowledge_point_ids=[],
        question_ids=[q.get("id", f"{unit_id}-{i}") for i, q in enumerate(questions, 1)],
        total_count=len(questions), details=questions,
    )
    db.add(session)
    await db.commit()
    return _session_payload(session)


def _bank_ids(rounds: list):
    return {q["id"] for questions in rounds for q in questions}


async def _pending_round(db: AsyncSession, student_id: str, unit_id: str, bank_ids: set[str]):
    sessions = (await db.scalars(select(PracticeSession).where(
        PracticeSession.student_id == student_id,
        PracticeSession.subject == f"powerup:{unit_id}",
        PracticeSession.status == "in_progress",
    ).order_by(PracticeSession.created_at.desc()))).all()
    return next((session for session in sessions if session.question_ids and set(session.question_ids) <= bank_ids), None)


async def _draw_questions(db: AsyncSession, student_id: str, unit_id: str):
    rounds = await _unit_rounds(db, unit_id)
    bank_ids = _bank_ids(rounds)
    pending = await _pending_round(db, student_id, unit_id, bank_ids)
    if pending is not None:
        await db.commit()
        return _session_payload(pending)

    history = (await db.execute(
        select(PracticeSession.question_ids, PracticeSession.details[0]["_bank_rounds"].as_integer())
        .where(*_sessions(student_id, unit_id)).order_by(PracticeSession.submitted_at, PracticeSession.id)
    )).all()
    used = set()
    for ids, recorded_size in history:
        if not ids or not set(ids) <= bank_ids:
            continue
        used.update(ids)
        # Close each historical cycle against the bank available at that time.
        size = recorded_size or PREVIOUS_BANK_ROUNDS.get(unit_id, len(rounds))
        cycle_ids = {q["id"] for group in rounds[:size] for q in group}
        if cycle_ids <= used:
            used.clear()
    questions = [
        choice([q for q in candidates if q["id"] not in used])
        for candidates in zip(*rounds, strict=True)
    ]
    questions[0] = {**questions[0], "_bank_rounds": len(rounds)}
    return await _save_session(db, student_id, unit_id, questions)


@router.post("/units/{unit_id}/sessions")
async def start_session(unit_id: str, version: int = 1, user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    *_, legacy_questions = _unit(unit_id)
    student = await _get_student(user, db)
    if version == 2:
        await _lock_student(db, student.id)
        return await _draw_questions(db, student.id, unit_id)
    return await _save_session(
        db, student.id, unit_id, _question_records(legacy_questions) or (await _unit_rounds(db, unit_id))[0],
    )


@router.post("/mistake-sessions")
async def start_mistake_session(data: MistakeSelection, user: User = Depends(get_current_user),
                                db: AsyncSession = Depends(get_db)):
    student = await _get_student(user, db)
    ids = [str(id_) for id_ in data.mistake_ids]
    if len(ids) != len(set(ids)):
        raise HTTPException(422, "请选择不同的错题")
    rows = (await db.execute(select(MistakeRecord.id, Question).join(
        Question, Question.id == MistakeRecord.question_id,
    ).where(
        MistakeRecord.student_id == student.id, MistakeRecord.id.in_(ids),
        Question.subject == "EN", Question.source.in_(("power_up", "power_up_bank")),
    ))).all()
    by_id = dict(rows)
    if len(by_id) != len(ids):
        raise HTTPException(404, "所选错题不存在或无法组卷")
    questions = [
        {**by_id[id_].content, "id": by_id[id_].id, "mistake_id": id_,
         "correct_answer": by_id[id_].answer["correct"], "explanation": by_id[id_].analysis}
        for id_ in ids
    ]
    return await _save_session(db, student.id, "mistakes", questions)


@router.get("/mistake-sessions/{session_id}")
async def get_mistake_session(session_id: UUID, user: User = Depends(get_current_user),
                              db: AsyncSession = Depends(get_db)):
    student = await _get_student(user, db)
    session = await db.scalar(select(PracticeSession).where(
        PracticeSession.id == str(session_id), PracticeSession.student_id == student.id,
        PracticeSession.subject == "powerup:mistakes",
    ))
    if session is None:
        raise HTTPException(404, "未找到错题练习")
    if session.status == "submitted":
        return {"result": _result_payload(session)}
    return _session_payload(session)


def _answer_text(answer):
    return answer if isinstance(answer, str) else " ".join(answer) + "?"


async def _record_mistake(db: AsyncSession, user: User, session: PracticeSession, question: dict, item: dict):
    if question.get("mistake_id"):
        record = await db.scalar(select(MistakeRecord).where(
            MistakeRecord.id == question["mistake_id"], MistakeRecord.student_id == session.student_id,
        ))
        if record:
            if item["is_correct"]:
                record.mark_correct()
            else:
                record.mark_wrong()
                record.wrong_answer = _answer_text(item["student_answer"])
        return
    if item["is_correct"]:
        return

    # Older in-progress rounds have no bank ID. Give each original question a stable ID.
    question_id = question.get("id") or str(uuid5(
        NAMESPACE_URL, f"{session.subject}/{json.dumps(question, ensure_ascii=False, sort_keys=True)}",
    ))
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else postgres_insert
    content = {key: value for key, value in question.items() if key in {"text", "options", "audio_id", "transcript"}}
    content["source"] = "power_up"
    await db.execute(insert(Question).values(
        id=question_id, subject="EN", question_type="choice" if isinstance(question["correct_answer"], str) else "ordering",
        content=content, answer={"correct": question["correct_answer"]}, analysis=question["explanation"],
        source="power_up", status="disabled", disabled_reason="practice_only", created_by=user.id,
    ).on_conflict_do_nothing(index_elements=[Question.id]))
    record = await db.scalar(select(MistakeRecord).where(
        MistakeRecord.student_id == session.student_id, MistakeRecord.question_id == question_id,
    ))
    wrong_answer = _answer_text(item["student_answer"])
    correct_answer = _answer_text(item["correct_answer"])
    if record:
        record.wrong_answer = wrong_answer
        record.correct_answer = correct_answer
        record.last_wrong_at = datetime.utcnow()
        record.mastery_level = max(0, record.mastery_level - 1)
    else:
        db.add(MistakeRecord(
            student_id=session.student_id, question_id=question_id, source_type="practice",
            source_id=session.id, wrong_answer=wrong_answer, correct_answer=correct_answer,
            entry_reason="wrong",
        ))


@router.post("/units/{unit_id}/submit")
async def submit(unit_id: str, data: Submission, user: User = Depends(get_current_user),
                 db: AsyncSession = Depends(get_db)):
    legacy_questions = _unit(unit_id)[-1] if unit_id != "mistakes" else []
    student = await _get_student(user, db)
    await _lock_student(db, student.id)
    session_id = str(data.session_id)
    session = await db.scalar(select(PracticeSession).where(
        PracticeSession.id == session_id, PracticeSession.student_id == student.id,
        PracticeSession.subject == f"powerup:{unit_id}",
    ))
    if session is None:
        raise HTTPException(404, "未找到该练习")
    if session.status == "submitted":
        return _result_payload(session)
    if session.status != "in_progress":
        raise HTTPException(404, "未找到可交卷的练习")

    questions = session.details or _question_records(legacy_questions)
    if len(data.answers) != session.total_count:
        raise HTTPException(422, "请完成所有题目后再交卷")
    details = []
    for submitted, question in zip(data.answers, questions, strict=True):
        options, answer = question["options"], question["correct_answer"]
        if isinstance(answer, str):
            valid = isinstance(submitted, str) and submitted in options
        else:
            valid = isinstance(submitted, list) and sorted(submitted) == sorted(options)
        if not valid:
            raise HTTPException(422, "请完成所有题目后再交卷")
        item = {
            "text": question["text"], "student_answer": submitted, "correct_answer": answer,
            "is_correct": submitted == answer, "explanation": question["explanation"],
        }
        if "audio_id" in question:
            item.update(audio_id=question["audio_id"], transcript=question["transcript"])
        details.append(item)

    for question, item in zip(questions, details, strict=True):
        await _record_mistake(db, user, session, question, item)

    if "_bank_rounds" in questions[0]:
        details[0]["_bank_rounds"] = questions[0]["_bank_rounds"]
    session.status = "submitted"
    session.submitted_at = datetime.utcnow()
    session.details = details
    session.correct_count = sum(item["is_correct"] for item in details)
    await db.commit()
    return _result_payload(session)


async def _result(db: AsyncSession, student_id: str, unit_id: str, session_id: str):
    session = await db.scalar(
        select(PracticeSession).where(PracticeSession.id == session_id, *_sessions(student_id, unit_id))
        .execution_options(populate_existing=True)
    )
    if session is None:
        raise HTTPException(404, "未找到已交卷的练习")
    return _result_payload(session)


def _result_payload(session: PracticeSession):
    items = [{key: value for key, value in item.items() if key != "_bank_rounds"} for item in session.details]
    return {"total_count": session.total_count, "correct_count": session.correct_count, "items": items}


@router.get("/units/{unit_id}/sessions/{session_id}")
async def get_result(unit_id: str, session_id: UUID, user: User = Depends(get_current_user),
                     db: AsyncSession = Depends(get_db)):
    _unit(unit_id)
    student = await _get_student(user, db)
    return await _result(db, student.id, unit_id, str(session_id))
