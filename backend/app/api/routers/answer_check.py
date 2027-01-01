"""单题即时判分 API（答题反馈层 P2）

背景：乐园单元测验 / 乐园关卡 / 阅读闯关 / 英语练习 四块原本是「整卷提交制」——
答题阶段由 `_normalize_content(with_answer=False)` 剥掉答案防泄漏，只有最后 submit
才拿到对错。为了做「一题一反馈」，这里补一个**只读、不落库**的单题判分接口。

口径唯一的保证：判分直接复用 `practice._judge_answer`（learning_park / reading 的整卷
判分也是它），因此单题反馈的对错与最终整卷得分不可能出现分歧。
"""
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.question import Question
from app.models.user import User

router = APIRouter(prefix="/questions", tags=["答题判分"])


class AnswerCheckRequest(BaseModel):
    student_answer: str


def _loads(raw: Any) -> Dict[str, Any]:
    """content/answer 兼容 JSON 字符串（历史数据）与 dict 两种存量形态"""
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        import json
        try:
            data = json.loads(raw)
        except Exception:
            return {}
        return data if isinstance(data, dict) else {}
    return {}


@router.post("/{question_id}/check")
async def check_single_answer(
    question_id: str,
    req: AnswerCheckRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """单题判分：返回正误 + 正确答案 + 解析，不写任何会话/画像数据。

    最终落库仍由各模块自己的 /submit 完成，本接口只服务于「答完立刻知道对错」。
    """
    question = (await db.execute(
        select(Question).where(Question.id == question_id)
    )).scalar_one_or_none()
    if not question:
        raise HTTPException(status_code=404, detail="题目不存在")
    if question.status not in (None, "active"):
        raise HTTPException(status_code=404, detail="题目当前不可作答")

    # 判分复用整卷的同一函数，避免两套口径
    from app.api.routers.practice import _judge_answer

    answer = _loads(question.answer)
    content = _loads(question.content)
    correct = str(answer.get("correct") or content.get("answer") or "")
    explanation = str(
        answer.get("explanation") or content.get("explanation") or question.analysis or ""
    )
    is_correct = _judge_answer(question, req.student_answer)

    return {
        "question_id": question.id,
        "question_type": question.question_type,
        "student_answer": (req.student_answer or "").strip(),
        "is_correct": int(is_correct),
        "correct_answer": correct,
        "explanation": explanation,
    }
