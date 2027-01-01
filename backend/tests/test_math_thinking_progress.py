import pytest
from fastapi import HTTPException

from app.api.routers.math_thinking import ProgressPayload, _validate_course, merge_progress


def _valid_course():
    def choices():
        return [{"id": "a", "label": "A", "correct": True}, {"id": "b", "label": "B", "correct": False}]

    return {
        "id": "pattern",
        "kind": "pattern",
        "title": "找规律",
        "subtitle": "观察重复与变化",
        "duration": "8分钟",
        "colors": {"primary": "#315b55", "soft": "#eef6f2"},
        "intro": {"options": choices()},
        "method": [{}, {}, {}],
        "representations": [{}, {}, {}],
        "example": {},
        "diagnosis": {"options": choices()},
        "retell": {"options": choices()},
        "evidence": [{}, {}, {}, {}, {}],
    }


def test_course_content_validation_accepts_complete_eight_card_contract():
    _validate_course(_valid_course())


def test_course_content_validation_rejects_ambiguous_correct_answers():
    course = _valid_course()
    course["diagnosis"]["options"][1]["correct"] = True

    with pytest.raises(HTTPException) as error:
        _validate_course(course)

    assert error.value.status_code == 422
    assert "diagnosis" in error.value.detail


def _valid_study_course():
    questions = []
    for index in range(4):
        questions.append({
            "id": f"queue-q{index + 1}",
            "level": "basic",
            "type": "choice",
            "answer": "a",
            "options": [{"id": "a", "label": "正确"}, {"id": "b", "label": "错误"}],
        })
    return {
        "format": "study-v1",
        "id": "queue",
        "title": "排队问题",
        "subtitle": "分清位置和人数",
        "grade": "一年级",
        "estimatedMinutes": 18,
        "goals": ["会区分第几个和有几个"],
        "explanation": [{"title": "概念讲解"}],
        "distinctions": [],
        "method": [],
        "example": {"steps": [{"title": "辨认条件"}]},
        "levels": [{"id": "basic", "label": "基础练习"}],
        "questions": questions,
        "mistakeLabels": {"double-self": "重复计算本人"},
    }


def test_course_content_validation_accepts_study_course_contract():
    _validate_course(_valid_study_course())


def test_course_content_validation_rejects_study_course_without_enough_practice():
    course = _valid_study_course()
    course["questions"] = course["questions"][:3]

    with pytest.raises(HTTPException) as error:
        _validate_course(course)

    assert error.value.status_code == 422
    assert "4道练习题" in error.value.detail


def test_merge_progress_is_idempotent_and_preserves_all_devices():
    payload = ProgressPayload(
        completedLessonIds=["one-to-one-2", "one-to-one-3"],
        attempts={"one-to-one-1": 2, "one-to-one-2": 1},
        hintUses={"one-to-one-2": 1},
    )

    merged = merge_progress(
        ["one-to-one-1", "one-to-one-2"],
        {"one-to-one-1": 3},
        {"one-to-one-1": 1},
        payload,
    )

    assert merged == (
        ["one-to-one-1", "one-to-one-2", "one-to-one-3"],
        {"one-to-one-1": 3, "one-to-one-2": 1},
        {"one-to-one-1": 1, "one-to-one-2": 1},
        {},
    )
    assert merge_progress(*merged[:3], payload, merged[3]) == merged


def test_merge_progress_never_accepts_negative_counts():
    merged = merge_progress([], {}, {}, ProgressPayload(attempts={"lesson": -3}))
    assert merged[1]["lesson"] == 0


def test_merge_card_course_evidence_keeps_mastery_and_latest_choice():
    payload = ProgressPayload(cardCourseRecords={
        "transfer": {
            "completedCardIds": [1, 2, 7],
            "cardVisits": {"1": 2},
            "interactionCounts": {"action": 2},
            "choices": {"retell": {"choiceId": "half", "correct": True, "attempts": 2}},
            "mistakeTags": ["retell:memory"],
            "evidenceIds": ["action", "retell"],
            "retellPassed": True,
            "startedAt": "2026-10-19T08:00:00Z",
            "updatedAt": "2026-10-19T09:00:00Z",
            "completedAt": None,
        }
    })
    server = {
        "transfer": {
            "completedCardIds": [0, 1],
            "cardVisits": {"1": 1},
            "interactionCounts": {"action": 1, "lab": 3},
            "choices": {"retell": {"choiceId": "memory", "correct": False, "attempts": 1}},
            "mistakeTags": ["intro:4"],
            "evidenceIds": ["method"],
            "retellPassed": False,
            "startedAt": "2026-10-19T07:00:00Z",
            "updatedAt": "2026-10-19T08:30:00Z",
            "completedAt": None,
        }
    }

    merged = merge_progress([], {}, {}, payload, server)[3]["transfer"]
    assert merged["completedCardIds"] == [0, 1, 2, 7]
    assert merged["cardVisits"]["1"] == 2
    assert merged["interactionCounts"] == {"action": 2, "lab": 3}
    assert merged["choices"]["retell"]["choiceId"] == "half"
    assert merged["retellPassed"] is True
    assert set(merged["evidenceIds"]) == {"action", "method", "retell"}


def test_merge_study_course_keeps_practice_evidence_across_devices():
    server = {
        "queue": {
            "study": {
                "phase": "practice",
                "explanationProgress": 3,
                "exampleProgress": 4,
                "practiceAttempts": {
                    "q1": {
                        "answer": "8",
                        "correct": False,
                        "attempts": 1,
                        "hintUsed": False,
                        "durationSeconds": 20,
                        "mistakeType": "double-self",
                        "updatedAt": "2026-10-19T08:00:00Z",
                    }
                },
                "completedLevels": [],
                "startedAt": "2026-10-19T07:00:00Z",
                "updatedAt": "2026-10-19T08:00:00Z",
                "completedAt": None,
            }
        }
    }
    payload = ProgressPayload(cardCourseRecords={
        "queue": {
            "study": {
                "phase": "practice",
                "explanationProgress": 3,
                "exampleProgress": 4,
                "practiceAttempts": {
                    "q1": {
                        "answer": "7",
                        "correct": True,
                        "attempts": 2,
                        "hintUsed": True,
                        "durationSeconds": 35,
                        "mistakeType": "double-self",
                        "updatedAt": "2026-10-19T08:05:00Z",
                    }
                },
                "completedLevels": ["follow"],
                "startedAt": "2026-10-19T07:05:00Z",
                "updatedAt": "2026-10-19T08:05:00Z",
                "completedAt": None,
            }
        }
    })

    study = merge_progress([], {}, {}, payload, server)[3]["queue"]["study"]
    assert study["practiceAttempts"]["q1"]["correct"] is True
    assert study["practiceAttempts"]["q1"]["attempts"] == 2
    assert study["practiceAttempts"]["q1"]["hintUsed"] is True
    assert study["completedLevels"] == ["follow"]
