from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from pydantic import BaseModel, Field

from app.core.deps import get_current_student
from app.services.interview_profiles import (
    interview_audio,
    interview_excerpt,
    interview_profile,
    list_interview_profiles,
)
from app.services.learning_methods import (
    answer_learning_method_question,
    list_learning_method_people,
    search_learning_methods,
)

router = APIRouter(
    prefix="/learning-methods",
    tags=["学习方法"],
    dependencies=[Depends(get_current_student)],
)


@router.get("")
def list_learning_methods(
    q: str = Query("", max_length=100),
    space_id: str = Query("", max_length=100),
    problem_id: str = Query("", max_length=100),
    checkpoint_type: str = Query(
        "",
        max_length=40,
        description="卡点类型 concept|link|fluency|transfer；不限数学",
    ),
    reviewed_only: bool = False,
):
    return search_learning_methods(
        q,
        space_id=space_id,
        problem_id=problem_id,
        reviewed_only=reviewed_only,
        checkpoint_type=checkpoint_type,
    )


@router.get("/people")
def list_people():
    return list_learning_method_people()


class LearningMethodQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=200)
    problem_id: str = Field(default="", max_length=100)


@router.post("/ask")
def ask_learning_method(payload: LearningMethodQuestion):
    return answer_learning_method_question(payload.question.strip(), payload.problem_id)


@router.get("/interview-profiles")
def list_profiles():
    return list_interview_profiles()


@router.get("/interview-profiles/{profile_id}")
def get_profile(profile_id: str):
    profile = interview_profile(profile_id)
    if profile is None:
        raise HTTPException(404, "人物画像不存在")
    return profile


@router.get("/interview-profiles/{profile_id}/entries/{entry_id}/sources/{source_index}")
def get_excerpt(profile_id: str, entry_id: str, source_index: int):
    excerpt = interview_excerpt(profile_id, entry_id, source_index)
    if excerpt is None:
        raise HTTPException(404, "访谈片段不存在")
    return excerpt


@router.get("/interview-audio/{work_id}.mp3")
def get_audio(work_id: str):
    path = interview_audio(work_id)
    if path is None:
        raise HTTPException(404, "访谈录音不存在")
    return FileResponse(path, media_type="audio/mpeg", headers={"Cache-Control": "private, max-age=3600"})
