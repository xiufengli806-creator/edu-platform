"""Regression coverage for assignment questions that require teacher review."""

import asyncio
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.services.mastery_service import MasteryService
from app.services.submission_service import SubmissionService


@pytest.mark.parametrize(
    "question_type,answer",
    [
        ("short_answer", {"correct": ["2", "3"]}),
        ("fill_blank", {"correct": "5", "grading": {"mode": "manual"}}),
    ],
)
def test_submission_keeps_manual_answers_pending(monkeypatch, question_type, answer):
    question = SimpleNamespace(id="q", question_type=question_type, answer=answer)
    exam_question = SimpleNamespace(id="eq", question=question, score=Decimal("2"))
    assignment = SimpleNamespace(exam=SimpleNamespace(questions=[exam_question]))
    db = AsyncMock()
    db.execute.return_value.scalar_one = Mock(return_value=assignment)
    db.add = Mock()
    monkeypatch.setattr(SubmissionService, "_update_assignment_counts", AsyncMock())
    monkeypatch.setattr(MasteryService, "update_mastery_after_grading", AsyncMock())
    submission = SimpleNamespace(id="s", student_id="p", assignment_id="a", graded_at=None)

    asyncio.run(SubmissionService.submit(db, submission, [{"question_id": "q", "answer": "错误答案"}]))

    item = db.add.call_args.args[0]
    assert item.auto_graded == 0
    assert item.student_answer == "错误答案"
    assert submission.status == "submitted"
    assert submission.graded_at is None
    assert submission.grading_result == []
    assert submission.total_score == 0


@pytest.mark.parametrize("answer,score", [("3/4", 2), (["0.75"], 2), ("3/8", 0), (["3", "4"], 0)])
def test_math_assignment_accepts_equivalent_fraction(answer, score):
    question = SimpleNamespace(subject="MA", question_type="fill_blank", answer={"correct": "6/8"})

    actual, _, _ = SubmissionService._grade_question(question, answer, Decimal("2"))

    assert actual == score


@pytest.mark.parametrize("answer,score", [("正确", 2), ("错误", 0)])
def test_math_assignment_grades_judgment(answer, score):
    question = SimpleNamespace(subject="MA", question_type="judgment", content={}, answer={"correct": "正确"})
    actual, _, _ = SubmissionService._grade_question(question, answer, Decimal("2"))
    assert actual == score


def test_mixed_math_assignment_preserves_manual_answer_snapshot(monkeypatch):
    auto = SimpleNamespace(id="auto", subject="MA", question_type="fill_blank", answer={"correct": "6/8"})
    manual = SimpleNamespace(id="manual", question_type="short_answer", answer={"correct": "1－1/6＝5/6"})
    questions = [
        SimpleNamespace(id=question.id, question=question, score=Decimal("2"))
        for question in (auto, manual)
    ]
    db = AsyncMock()
    db.execute.return_value.scalar_one = Mock(return_value=SimpleNamespace(exam=SimpleNamespace(questions=questions)))
    db.add = Mock()
    monkeypatch.setattr(SubmissionService, "_update_assignment_counts", AsyncMock())
    monkeypatch.setattr(MasteryService, "update_mastery_after_grading", AsyncMock())
    mistake = AsyncMock()
    monkeypatch.setattr(SubmissionService, "_add_mistake_record", mistake)
    submission = SimpleNamespace(id="s", student_id="p", assignment_id="a", graded_at=None)

    asyncio.run(SubmissionService.submit(db, submission, [
        {"question_id": "auto", "answer": "3/4"},
        {"question_id": "manual", "answer": "1－1/6＝5/6", "confidence": "unsure"},
    ]))

    automatic, pending = [call.args[0] for call in db.add.call_args_list]
    assert (automatic.score, automatic.auto_graded) == (Decimal("2"), 1)
    assert pending.auto_graded == 0
    assert pending.correct_answer == manual.answer
    assert pending.confidence == "unsure"
    assert submission.status == "submitted"
    assert submission.total_score == Decimal("2")
    assert [item["question_id"] for item in submission.grading_result] == ["auto"]
    mistake.assert_not_awaited()
