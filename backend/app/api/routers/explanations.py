"""
Knowledge Explanations API router
支持讲解内容管理、学习追踪、AI生成
"""
from typing import Optional, List, Dict, Any
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import json
import httpx

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_teacher, get_current_admin
from app.core.config import settings
from app.models import User
from app.models.knowledge_point import KnowledgePoint
from app.schemas.explanation import (
    ExplanationCreate,
    ExplanationUpdate,
    ExplanationResponse,
    ExplanationListResponse,
    ExplanationFilter,
    LearningRecordUpdate,
    LearningRecordResponse,
    LearningProgressStats,
    KnowledgePointBrief,
)
from app.services.explanation_service import ExplanationService, LearningRecordService

router = APIRouter(prefix="/explanations", tags=["explanations"])


# ============ AI 生成相关（静态路由必须在动态路由之前）============

class AIGenerateRequest(BaseModel):
    knowledge_point_ids: List[str]
    mode: str = 'basic'  # basic/complete/upgrade/exam
    style: str = 'standard'  # standard/fun/exam


class AIGenerateResult(BaseModel):
    knowledge_point_id: str
    knowledge_point_name: str
    explanation: Optional[ExplanationResponse] = None
    success: bool
    message: Optional[str] = None


class CheckStatusRequest(BaseModel):
    knowledge_point_ids: List[str]


@router.post("/check-status")
async def check_explanation_status(
    data: CheckStatusRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """检查知识点是否有讲解"""
    from app.models.explanation import KnowledgeExplanation
    
    result = {}
    for kp_id in data.knowledge_point_ids:
        existing = await db.execute(
            select(KnowledgeExplanation).where(
                KnowledgeExplanation.knowledge_point_id == kp_id
            )
        )
        explanation = existing.scalar_one_or_none()
        result[kp_id] = explanation is not None
    
    return result


@router.post("/ai-generate", response_model=List[AIGenerateResult])
async def ai_generate_explanations(
    data: AIGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """AI 批量生成讲解内容"""
    from app.models.explanation import KnowledgeExplanation
    
    results = []
    
    for kp_id in data.knowledge_point_ids:
        # 获取知识点
        kp_result = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.id == kp_id)
        )
        kp = kp_result.scalar_one_or_none()
        
        if not kp:
            results.append(AIGenerateResult(
                knowledge_point_id=kp_id,
                knowledge_point_name="未知",
                success=False,
                message="知识点不存在"
            ))
            continue
        
        # 检查是否已有讲解
        existing = await db.execute(
            select(KnowledgeExplanation).where(
                KnowledgeExplanation.knowledge_point_id == kp_id
            )
        )
        explanation = existing.scalar_one_or_none()
        
        # 根据 mode 生成内容（真实调用大模型，AI 不可用时自动回退到模板）
        generated = await _generate_explanation_with_ai(kp, data.mode or 'basic')
        
        if explanation:
            # 更新现有讲解
            for key, value in generated.items():
                if value is not None:
                    setattr(explanation, key, value)
            explanation.ai_generated = True
            results.append(AIGenerateResult(
                knowledge_point_id=kp_id,
                knowledge_point_name=kp.name,
                explanation=_explanation_to_response(explanation),
                success=True,
                message="讲解已更新"
            ))
        else:
            # 创建新讲解
            explanation = KnowledgeExplanation(
                knowledge_point_id=kp_id,
                title=kp.name,
                ai_generated=True,
                created_by=current_user.id,
                **generated
            )
            db.add(explanation)
            await db.flush()  # 获取数据库生成的ID和默认值
            await db.refresh(explanation)  # 刷新对象以获取所有字段
            results.append(AIGenerateResult(
                knowledge_point_id=kp_id,
                knowledge_point_name=kp.name,
                explanation=_explanation_to_response(explanation),
                success=True,
                message="讲解已创建"
            ))
    
    await db.commit()
    return results


# ============ AI 优化/补充讲解内容 ============

class AIOptimizeRequest(BaseModel):
    """AI优化讲解请求"""
    knowledge_point_id: str
    mode: str = 'enhance'  # enhance(补充增强)/rewrite(重写)/expand(扩展内容)


class AIOptimizeResult(BaseModel):
    """AI优化讲解结果"""
    knowledge_point_id: str
    knowledge_point_name: str
    explanation: Optional[ExplanationResponse] = None
    success: bool
    message: Optional[str] = None
    changes: Optional[Dict[str, Any]] = None  # 变更说明


@router.post("/ai-optimize", response_model=AIOptimizeResult)
async def ai_optimize_explanation(
    data: AIOptimizeRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """
    AI优化/补充讲解内容（使用Qwen大模型）
    
    mode:
    - enhance: 补充增强，保留原有内容，补充缺失字段
    - rewrite: 重写内容，用AI重新生成
    - expand: 扩展内容，增加更多示例和练习
    """
    from app.models.explanation import KnowledgeExplanation
    
    # 获取知识点
    kp_result = await db.execute(
        select(KnowledgePoint).where(KnowledgePoint.id == data.knowledge_point_id)
    )
    kp = kp_result.scalar_one_or_none()
    
    if not kp:
        return AIOptimizeResult(
            knowledge_point_id=data.knowledge_point_id,
            knowledge_point_name="未知",
            success=False,
            message="知识点不存在"
        )
    
    # 获取现有讲解
    existing = await db.execute(
        select(KnowledgeExplanation).where(
            KnowledgeExplanation.knowledge_point_id == data.knowledge_point_id
        )
    )
    explanation = existing.scalar_one_or_none()
    
    # 构建优化提示词
    prompt = _build_optimize_prompt(kp, explanation, data.mode)
    
    try:
        # 调用AI优化
        response_text = await _call_qwen_api(prompt)
        optimized = _parse_ai_response(response_text)
        
        changes = {}
        
        if explanation:
            # 更新现有讲解
            if optimized.get('summary') and optimized['summary'] != explanation.summary:
                changes['summary'] = {'old': explanation.summary, 'new': optimized['summary']}
                explanation.summary = optimized['summary']
            
            if optimized.get('content') and optimized['content'] != explanation.content:
                changes['content'] = '内容已更新'
                explanation.content = optimized['content']
            
            if optimized.get('key_points'):
                changes['key_points'] = f"更新了 {len(optimized['key_points'])} 个要点"
                explanation.key_points = optimized['key_points']
            
            if optimized.get('examples'):
                changes['examples'] = f"更新了 {len(optimized['examples'])} 个示例"
                explanation.examples = optimized['examples']
            
            if optimized.get('common_mistakes'):
                changes['common_mistakes'] = f"更新了 {len(optimized['common_mistakes'])} 个常见错误"
                explanation.common_mistakes = optimized['common_mistakes']
            
            if optimized.get('exam_analysis'):
                changes['exam_analysis'] = f"更新了 {len(optimized['exam_analysis'])} 个考点分析"
                explanation.exam_analysis = optimized['exam_analysis']
            
            if optimized.get('teaching_tips'):
                changes['teaching_tips'] = f"更新了 {len(optimized['teaching_tips'])} 条教学建议"
                explanation.teaching_tips = optimized['teaching_tips']
            
            explanation.ai_generated = True
            
            result = AIOptimizeResult(
                knowledge_point_id=data.knowledge_point_id,
                knowledge_point_name=kp.name,
                explanation=_explanation_to_response(explanation),
                success=True,
                message="讲解内容已优化",
                changes=changes if changes else None
            )
        else:
            # 创建新讲解
            explanation = KnowledgeExplanation(
                knowledge_point_id=data.knowledge_point_id,
                title=kp.name,
                summary=optimized.get('summary', f"本知识点讲解{kp.name}。"),
                content=optimized.get('content', f"## {kp.name}\n\n{kp.description or '暂无详细内容'}"),
                key_points=optimized.get('key_points'),
                examples=optimized.get('examples'),
                common_mistakes=optimized.get('common_mistakes'),
                exam_analysis=optimized.get('exam_analysis'),
                teaching_tips=optimized.get('teaching_tips'),
                difficulty_level=optimized.get('difficulty_level', '基础'),
                estimated_time=optimized.get('estimated_time', 5),
                ai_generated=True,
                created_by=current_user.id,
            )
            db.add(explanation)
            await db.flush()
            await db.refresh(explanation)
            
            result = AIOptimizeResult(
                knowledge_point_id=data.knowledge_point_id,
                knowledge_point_name=kp.name,
                explanation=_explanation_to_response(explanation),
                success=True,
                message="讲解内容已生成",
                changes={"created": True}
            )
        
        await db.commit()
        return result
        
    except Exception as e:
        await db.rollback()
        return AIOptimizeResult(
            knowledge_point_id=data.knowledge_point_id,
            knowledge_point_name=kp.name,
            success=False,
            message=f"AI优化失败: {str(e)}"
        )


def _build_optimize_prompt(kp: KnowledgePoint, explanation, mode: str) -> str:
    """构建优化讲解内容的提示词"""
    subject_names = {'EN': '英语', 'ZH': '语文', 'MA': '数学'}
    subject = subject_names.get(kp.subject, kp.subject)
    
    # 构建现有内容描述
    existing_content = ""
    if explanation:
        existing_content = f"""
## 现有讲解内容
- 概要：{explanation.summary or '无'}
- 详细内容：{(explanation.content or '无')[:200]}...
- 要点数量：{len(explanation.key_points) if explanation.key_points else 0}
- 示例数量：{len(explanation.examples) if explanation.examples else 0}
- 常见错误数量：{len(explanation.common_mistakes) if explanation.common_mistakes else 0}
"""
    
    # 根据模式构建提示
    if mode == 'enhance':
        mode_instruction = """
## 优化任务：补充增强
请保留原有内容的核心，补充完善以下方面：
1. 如果缺少概要(summary)，请补充
2. 如果要点(key_points)少于3个，请补充到3-4个
3. 如果示例(examples)少于2个，请补充到2-3个
4. 如果缺少常见错误(common_mistakes)，请添加2-3个
5. 如果缺少考点分析(exam_analysis)，请添加
"""
    elif mode == 'rewrite':
        mode_instruction = """
## 优化任务：重写内容
请用更专业、更生动的方式重新编写讲解内容：
1. 重新撰写概要，使其更精炼
2. 重写详细内容，结构更清晰，语言更生动
3. 重新整理要点，突出重点
4. 更新示例，使用更贴近学生生活的例子
5. 更新常见错误，针对性更强
"""
    else:  # expand
        mode_instruction = """
## 优化任务：扩展内容
请在保留原有内容基础上扩展：
1. 扩展详细内容，增加更多解释和背景知识
2. 增加更多示例（至少3-4个）
3. 添加教学建议(teaching_tips)
4. 添加学习目标(learning_objectives)
5. 扩展考点分析，增加答题技巧
"""
    
    prompt = f"""
你是一位资深的中小学教育专家，请优化以下知识点的讲解内容。

## 知识点信息
- 名称：{kp.name}
- 学科：{subject}
- 类别：{kp.dimension or '未知'}
- 级别：{kp.level or '未知'}
- 描述：{kp.description or '无'}
{existing_content}

{mode_instruction}

## 输出格式（JSON）
请输出以下JSON格式（只输出JSON，不要其他文字）：
```json
{{
  "summary": "一句话概要（50字内）",
  "content": "详细讲解内容（200-400字）",
  "key_points": [
    {{"title": "要点标题", "content": "要点详细说明", "importance": "高/中/低"}}
  ],
  "examples": [
    {{"text": "示例内容", "note": "示例说明", "type": "正例/反例"}}
  ],
  "common_mistakes": [
    {{"mistake": "常见错误", "correction": "正确做法", "explanation": "原因分析"}}
  ],
  "exam_analysis": [
    {{"name": "考点名称", "frequency": "高频/中频/低频", "question_types": ["题型1", "题型2"]}}
  ],
  "teaching_tips": [
    {{"scenario": "教学场景", "suggestion": "教学建议"}}
  ],
  "difficulty_level": "基础/进阶/拓展",
  "estimated_time": 5
}}
```

## 内容要求
1. 内容准确专业，适合中小学生理解
2. 语言生动有趣，避免过于学术化
3. 示例贴近学生生活实际
4. 常见错误针对性强
"""
    return prompt


# ============ Explanation CRUD ============

@router.get("", response_model=ExplanationListResponse)
async def list_explanations(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    subject: Optional[str] = None,
    dimension: Optional[str] = None,
    curriculum: Optional[str] = None,
    level: Optional[str] = None,
    knowledge_point_id: Optional[str] = None,
    keyword: Optional[str] = None,
    has_content: Optional[bool] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List explanations with pagination and filters"""
    explanations, total = await ExplanationService.get_list(
        db,
        page=page,
        page_size=page_size,
        subject=subject,
        dimension=dimension,
        curriculum=curriculum,
        level=level,
        knowledge_point_id=knowledge_point_id,
        keyword=keyword,
        has_content=has_content,
    )
    
    items = [_explanation_to_response(e) for e in explanations]
    
    return ExplanationListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.get("/{explanation_id}", response_model=ExplanationResponse)
async def get_explanation(
    explanation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get explanation by ID"""
    explanation = await ExplanationService.get_by_id(db, explanation_id)
    if not explanation:
        raise HTTPException(status_code=404, detail="Explanation not found")
    
    # Increment view count
    await ExplanationService.increment_view_count(db, explanation)
    await db.commit()
    
    return _explanation_to_response(explanation)


@router.post("", response_model=ExplanationResponse, status_code=status.HTTP_201_CREATED)
async def create_explanation(
    data: ExplanationCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),  # 需要教师权限
):
    """Create a new explanation (teacher only)"""
    try:
        explanation = await ExplanationService.create(db, data, current_user.id)
        await db.commit()
        return _explanation_to_response(explanation)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.put("/{explanation_id}", response_model=ExplanationResponse)
async def update_explanation(
    explanation_id: str,
    data: ExplanationUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Update an explanation (teacher only)"""
    explanation = await ExplanationService.get_by_id(db, explanation_id)
    if not explanation:
        raise HTTPException(status_code=404, detail="Explanation not found")
    
    explanation = await ExplanationService.update(db, explanation, data)
    await db.commit()
    return _explanation_to_response(explanation)


@router.delete("/{explanation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_explanation(
    explanation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),  # 需要管理员权限
):
    """Delete an explanation (admin only)"""
    explanation = await ExplanationService.get_by_id(db, explanation_id)
    if not explanation:
        raise HTTPException(status_code=404, detail="Explanation not found")
    
    await ExplanationService.delete(db, explanation)
    await db.commit()


# ============ Knowledge Point Explanation ============

@router.get("/by-kp/{knowledge_point_id}", response_model=ExplanationResponse)
async def get_explanation_by_knowledge_point(
    knowledge_point_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get explanation by knowledge point ID"""
    explanation = await ExplanationService.get_by_knowledge_point_id(db, knowledge_point_id)
    if not explanation:
        raise HTTPException(status_code=404, detail="Explanation not found for this knowledge point")
    
    # Increment view count
    await ExplanationService.increment_view_count(db, explanation)
    await db.commit()
    
    return _explanation_to_response(explanation)


# ============ Learning Records ============

@router.get("/{explanation_id}/learning-record", response_model=LearningRecordResponse)
async def get_learning_record(
    explanation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get current user's learning record for an explanation"""
    record = await LearningRecordService.get_or_create(db, current_user.id, explanation_id)
    await db.commit()
    return LearningRecordResponse.model_validate(record)


@router.post("/{explanation_id}/learning-record", response_model=LearningRecordResponse)
async def update_learning_record(
    explanation_id: str,
    data: LearningRecordUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update learning progress for an explanation"""
    # Verify explanation exists
    explanation = await ExplanationService.get_by_id(db, explanation_id)
    if not explanation:
        raise HTTPException(status_code=404, detail="Explanation not found")
    
    record = await LearningRecordService.get_or_create(db, current_user.id, explanation_id)
    record = await LearningRecordService.update_progress(db, record, data)
    await db.commit()
    
    return LearningRecordResponse.model_validate(record)


@router.get("/users/me/learning-progress", response_model=LearningProgressStats)
async def get_my_learning_progress(
    subject: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get current user's learning progress statistics"""
    stats = await LearningRecordService.get_user_stats(db, current_user.id, subject)
    return LearningProgressStats(**stats)


# ============ 讲解页「相关练习」作答闭环 ============
# 复用随手练同一套判分/写回机器（_judge_answer / MasteryService / 错题本），
# 只是取题范围限定为本讲解所挂知识点的固定题集，而非随机抽题去重。

class PracticeAnswerItem(BaseModel):
    question_id: str
    answer: str
    confidence: Optional[str] = None  # sure/unsure/unknown；null 视为 sure


class PracticeSubmitRequest(BaseModel):
    answers: List[PracticeAnswerItem]


MASTERY_STATUS_LABELS = {
    "mastered": "真会", "false_mastery": "假会", "fuzzy": "模糊", "blank": "空白",
}


async def _practice_questions(db: AsyncSession, kp_id: str) -> List[Any]:
    """取该知识点下可作答的题目（活动题、选择/判断/填空），按难度排序"""
    from sqlalchemy import or_
    from app.models.question import Question, QuestionKnowledgePoint
    result = await db.execute(
        select(Question)
        .join(QuestionKnowledgePoint, QuestionKnowledgePoint.question_id == Question.id)
        .where(
            QuestionKnowledgePoint.knowledge_point_id == kp_id,
            Question.question_type.in_(["choice", "judgment", "fill_blank"]),
            or_(Question.status.is_(None), Question.status == "active"),
        )
        .order_by(Question.difficulty, Question.created_at, Question.id)
    )
    return list(result.scalars().all())


@router.get("/{explanation_id}/practice")
async def get_practice_questions(
    explanation_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """讲解页相关练习：返回脱敏题目（不含答案）"""
    from app.api.routers.practice import _normalize_content

    explanation = await ExplanationService.get_by_id(db, explanation_id)
    if not explanation:
        raise HTTPException(status_code=404, detail="Explanation not found")

    questions = await _practice_questions(db, explanation.knowledge_point_id)
    return {
        "explanation_id": explanation.id,
        "knowledge_point_id": explanation.knowledge_point_id,
        "total": len(questions),
        "questions": [
            {
                "id": q.id,
                "question_type": q.question_type,
                "difficulty": q.difficulty,
                "content": _normalize_content(q.content, with_answer=False),
            }
            for q in questions
        ],
    }


async def _atlas_question_set(db: AsyncSession, kp_id: str):
    from app.api.routers.practice import _question_payload

    point = await db.get(KnowledgePoint, kp_id)
    if not point or point.subject not in {"MA", "ZH", "EN"}:
        raise HTTPException(status_code=404, detail="知识点不存在")

    questions = []
    for question in await _practice_questions(db, kp_id):
        answer = question.answer
        if question.subject != point.subject or not isinstance(answer, dict):
            continue
        if answer.get("correct") is None or not str(answer["correct"]).strip():
            continue
        payload = _question_payload(question)
        content = payload["content"]
        text = content.get("text") or content.get("question")
        if not isinstance(text, str) or not text.strip() or content.get("images"):
            continue
        payload["content"] = {"text": text}
        if question.question_type == "choice":
            options = content.get("options")
            if not isinstance(options, list) or not options or not all(isinstance(option, str) for option in options):
                continue
            payload["content"]["options"] = options
        questions.append((question, payload))
    return questions


def _featured_atlas_question(questions):
    if len(questions) < 2:
        return None
    return next(
        ((q, payload) for q, payload in questions if q.analysis and q.analysis.strip()),
        None,
    )


@router.get("/by-knowledge-point/{kp_id}/atlas-questions")
async def get_atlas_questions(
    kp_id: str,
    offset: int = Query(0, ge=0),
    limit: int = Query(6, ge=1, le=30),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    questions = await _atlas_question_set(db, kp_id)
    featured = _featured_atlas_question(questions)
    practice = [payload for q, payload in questions if not featured or q.id != featured[0].id]
    example = None
    if featured:
        question, payload = featured
        example = {**payload, "analysis": question.analysis, "correct_answer": str(question.answer["correct"])}
    return {"example": example, "total": len(practice), "questions": practice[offset:offset + limit]}


@router.post("/by-knowledge-point/{kp_id}/atlas-questions/submit")
async def submit_atlas_question(
    kp_id: str,
    item: PracticeAnswerItem,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    questions = await _atlas_question_set(db, kp_id)
    featured = _featured_atlas_question(questions)
    if not item.answer.strip():
        raise HTTPException(status_code=400, detail="请填写答案")
    if (featured and item.question_id == featured[0].id) or not any(
        q.id == item.question_id for q, _ in questions
    ):
        raise HTTPException(status_code=400, detail="题目不属于本次知识点练习")
    explanation = await ExplanationService.get_by_knowledge_point_id(db, kp_id)
    return await _submit_point_practice(
        db, current_user, kp_id, [item], explanation.id if explanation else None,
        [q for q, _ in questions],
    )


@router.post("/{explanation_id}/practice/submit")
async def submit_practice(
    explanation_id: str,
    request: PracticeSubmitRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """提交讲解页相关练习并同步掌握情况和学习进度。"""
    explanation = await ExplanationService.get_by_id(db, explanation_id)
    if not explanation:
        raise HTTPException(status_code=404, detail="Explanation not found")
    questions = await _practice_questions(db, explanation.knowledge_point_id)
    return await _submit_point_practice(
        db, current_user, explanation.knowledge_point_id, request.answers, explanation.id, questions,
    )


async def _submit_point_practice(db, current_user, kp_id, answers, explanation_id, questions):
    from app.api.routers.practice import _judge_answer, _signal_of, _upsert_mistake, _get_student
    from app.models.cognition import KnowledgePointMastery
    from app.services.mastery_service import MasteryService

    if not answers:
        raise HTTPException(status_code=400, detail="答案不能为空")

    q_map = {q.id: q for q in questions}

    # Validate the whole batch before scoring or writing any learning state.
    answer_ids = [item.question_id for item in answers]
    if len(answer_ids) != len(set(answer_ids)):
        raise HTTPException(status_code=400, detail="同一道题不能重复提交")
    if any(question_id not in q_map for question_id in answer_ids):
        raise HTTPException(status_code=400, detail="题目不属于本次知识点练习")

    student = await _get_student(current_user, db)
    graded_items = []
    results = []
    correct_count = 0
    for item in answers:
        question = q_map[item.question_id]
        confidence = item.confidence if item.confidence in ("sure", "unsure", "unknown") else None
        is_correct = _judge_answer(question, item.answer)
        if is_correct == 1:
            correct_count += 1
        graded_items.append({"question_id": question.id, "is_correct": is_correct, "confidence": confidence})
        if is_correct == 0:
            await _upsert_mistake(db, student.id, question, item.answer, explanation_id or kp_id, confidence, "wrong")
        elif is_correct == 1 and confidence == "unknown":
            await _upsert_mistake(db, student.id, question, item.answer, explanation_id or kp_id, confidence, "lucky_guess")
        results.append({
            "question_id": question.id,
            "is_correct": is_correct,
            "correct_answer": str((question.answer or {}).get("correct", "")),
            "analysis": question.analysis,
            "signal": _signal_of(is_correct, confidence),
        })

    await MasteryService.update_mastery_after_grading(db, student.id, graded_items)

    m_result = await db.execute(
        select(KnowledgePointMastery).where(
            KnowledgePointMastery.student_id == student.id,
            KnowledgePointMastery.knowledge_point_id == kp_id,
        )
    )
    mastery = m_result.scalar_one_or_none()
    status = mastery.status if mastery else "blank"

    # 学习进度联动：完成一次有效作答即视为学过，不依赖页面滚动位置
    record = (await LearningRecordService.mark_learned(db, current_user.id, explanation_id)
              if explanation_id else None)

    await db.commit()
    return {
        "total": len(results),
        "correct_count": correct_count,
        "mastery_status": status,
        "mastery_label": MASTERY_STATUS_LABELS.get(status, status),
        "learning_status": record.status if record else None,
        "learning_progress": record.progress if record else None,
        "results": results,
    }


# ============ Helper Functions ============

def _explanation_to_response(e) -> ExplanationResponse:
    """Convert Explanation model to response schema"""
    kp_brief = None
    if e.knowledge_point:
        kp_brief = KnowledgePointBrief(
            id=e.knowledge_point.id,
            name=e.knowledge_point.name,
            code=e.knowledge_point.code,
            subject=e.knowledge_point.subject,
            dimension=e.knowledge_point.dimension,
            curriculum=e.knowledge_point.curriculum,
            level=e.knowledge_point.level,
            unit=e.knowledge_point.unit,
        )
    
    return ExplanationResponse(
        id=e.id or "",
        knowledge_point_id=e.knowledge_point_id,
        knowledge_point=kp_brief,
        title=e.title,
        summary=e.summary,
        content=e.content,
        examples=e.examples,
        key_points=e.key_points,
        sections=e.sections,
        # 扩展字段
        common_mistakes=getattr(e, 'common_mistakes', None),
        exam_analysis=getattr(e, 'exam_analysis', None),
        teaching_tips=getattr(e, 'teaching_tips', None),
        prerequisites=getattr(e, 'prerequisites', None),
        extensions=getattr(e, 'extensions', None),
        difficulty_level=getattr(e, 'difficulty_level', '基础') or '基础',
        learning_objectives=getattr(e, 'learning_objectives', None),
        # 统计字段
        estimated_time=e.estimated_time or 5,
        view_count=e.view_count or 0,
        question_count=e.question_count or 0,
        ai_generated=e.ai_generated or False,
        created_by=e.created_by,
        created_at=e.created_at,
        updated_at=e.updated_at,
    )


# ============ AI 生成相关 ============

class AIGenerateRequest(BaseModel):
    knowledge_point_ids: List[str]
    mode: str = 'basic'  # basic/complete/upgrade/exam
    style: str = 'standard'  # standard/fun/exam


class AIGenerateResult(BaseModel):
    knowledge_point_id: str
    knowledge_point_name: str
    explanation: Optional[ExplanationResponse] = None
    success: bool
    message: Optional[str] = None


class CheckStatusRequest(BaseModel):
    knowledge_point_ids: List[str]


@router.post("/check-status")
async def check_explanation_status(
    data: CheckStatusRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """检查知识点是否有讲解"""
    from app.models.explanation import KnowledgeExplanation
    
    result = {}
    for kp_id in data.knowledge_point_ids:
        existing = await db.execute(
            select(KnowledgeExplanation).where(
                KnowledgeExplanation.knowledge_point_id == kp_id
            )
        )
        explanation = existing.scalar_one_or_none()
        result[kp_id] = explanation is not None
    
    return result


@router.post("/ai-generate", response_model=List[AIGenerateResult])
async def ai_generate_explanations(
    data: AIGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """AI 批量生成讲解内容"""
    from app.models.explanation import KnowledgeExplanation
    
    results = []
    
    for kp_id in data.knowledge_point_ids:
        # 获取知识点
        kp_result = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.id == kp_id)
        )
        kp = kp_result.scalar_one_or_none()
        
        if not kp:
            results.append(AIGenerateResult(
                knowledge_point_id=kp_id,
                knowledge_point_name="未知",
                success=False,
                message="知识点不存在"
            ))
            continue
        
        # 检查是否已有讲解
        existing = await db.execute(
            select(KnowledgeExplanation).where(
                KnowledgeExplanation.knowledge_point_id == kp_id
            )
        )
        explanation = existing.scalar_one_or_none()
        
        # 使用 AI 生成内容（如果配置了 AI API）
        generated = await _generate_explanation_with_ai(kp, data.mode)
        
        if explanation:
            # 更新现有讲解
            for key, value in generated.items():
                if value is not None:
                    setattr(explanation, key, value)
            explanation.ai_generated = True
            results.append(AIGenerateResult(
                knowledge_point_id=kp_id,
                knowledge_point_name=kp.name,
                explanation=_explanation_to_response(explanation),
                success=True,
                message="讲解已更新"
            ))
        else:
            # 创建新讲解
            explanation = KnowledgeExplanation(
                knowledge_point_id=kp_id,
                title=kp.name,
                ai_generated=True,
                **generated
            )
            db.add(explanation)
            results.append(AIGenerateResult(
                knowledge_point_id=kp_id,
                knowledge_point_name=kp.name,
                explanation=_explanation_to_response(explanation),
                success=True,
                message="讲解已创建"
            ))
    
    await db.commit()
    return results


def _generate_basic_explanation(kp: KnowledgePoint) -> dict:
    """生成基础讲解内容"""
    subject_names = {'EN': '英语', 'ZH': '语文', 'MA': '数学'}
    dimension_names = {
        'grammar': '语法', 'vocabulary': '词汇', 'phonics': '自然拼读',
        'pattern': '句型', 'skill': '技能', 'topic': '话题',
        '汉字': '汉字', '拼音': '拼音', '阅读': '阅读', '写作': '写作',
        '概念': '概念', '运算': '运算', '应用': '应用',
    }
    
    subject = subject_names.get(kp.subject, kp.subject)
    dimension = dimension_names.get(kp.dimension, kp.dimension or '')
    
    return {
        'summary': f"本知识点讲解{kp.name}，属于{subject}学科的{dimension}领域。",
        'content': f"""## {kp.name}

### 知识概述
{kp.description or f'{kp.name}是{subject}学科中的重要知识点，属于{dimension}类别。'}

### 学习要点
1. 理解{kp.name}的基本概念
2. 掌握{kp.name}的核心内容
3. 能够运用{kp.name}解决问题

### 学习建议
认真学习本知识点，多做练习巩固理解。
""",
        'difficulty_level': '基础',
        'estimated_time': 5,
    }


def _generate_complete_explanation(kp: KnowledgePoint) -> dict:
    """生成完整讲解内容"""
    basic = _generate_basic_explanation(kp)
    
    basic['key_points'] = [
        {'title': f'{kp.name}的定义', 'content': f'准确理解{kp.name}的含义和适用范围', 'importance': '高'},
        {'title': '核心概念', 'content': f'掌握{kp.name}的核心概念和关键要素', 'importance': '高'},
        {'title': '应用方法', 'content': f'学会在实际中运用{kp.name}解决问题', 'importance': '中'},
    ]
    
    basic['examples'] = [
        {'text': f'示例1：{kp.name}的基本应用', 'note': '这是最基础的应用场景', 'type': 'positive'},
        {'text': f'示例2：{kp.name}的进阶应用', 'note': '需要注意关键点', 'type': 'positive'},
    ]
    
    basic['common_mistakes'] = [
        {'mistake': f'常见错误：对{kp.name}理解不全面', 'correction': '要全面理解概念', 'explanation': '很多学生容易忽略细节'},
    ]
    
    basic['estimated_time'] = 10
    return basic


def _generate_exam_explanation(kp: KnowledgePoint) -> dict:
    """生成考试导向讲解内容"""
    complete = _generate_complete_explanation(kp)
    
    complete['exam_analysis'] = [
        {
            'name': f'{kp.name}的常见考法',
            'frequency': '高频',
            'question_types': ['选择题', '填空题', '应用题'],
            'tips': '注意审题，理解题意后再作答'
        }
    ]
    
    complete['difficulty_level'] = '进阶'
    complete['estimated_time'] = 15
    return complete


# ============ AI 调用辅助函数 ============

async def _call_qwen_api(prompt: str) -> str:
    """调用通义千问 API"""
    if not settings.AI_API_KEY:
        raise ValueError("AI_API_KEY 未配置，请在 .env 文件中设置")
    
    async with httpx.AsyncClient(timeout=60.0) as client:
        response = await client.post(
            f"{settings.AI_API_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_MODEL,
                "messages": [
                    {"role": "system", "content": "你是一位资深的教育专家，擅长编写清晰、易懂的知识点讲解内容。"},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
                "max_tokens": 4000,
            }
        )
        
        if response.status_code != 200:
            raise ValueError(f"AI API 调用失败: {response.status_code} - {response.text}")
        
        result = response.json()
        return result["choices"][0]["message"]["content"]


def _build_prompt_for_kp(kp: KnowledgePoint, mode: str) -> str:
    """构建生成讲解内容的提示词"""
    subject_names = {'EN': '英语', 'ZH': '语文', 'MA': '数学'}
    subject = subject_names.get(kp.subject, kp.subject)
    
    # 构建知识点信息
    kp_info = f"""
## 知识点信息
- 名称：{kp.name}
- 学科：{subject}
- 维度/类别：{kp.dimension or '未知'}
- 教材体系：{kp.curriculum or '通用'}
- 级别：{kp.level or '未知'}
- 描述：{kp.description or '无'}
"""
    
    # 添加具体内容项（如果有）
    if kp.content_items:
        kp_info += f"\n具体内容项：\n"
        for item in kp.content_items[:5]:  # 最多5项
            if isinstance(item, dict):
                item_str = " | ".join(f"{k}: {v}" for k, v in item.items() if v)
                kp_info += f"- {item_str}\n"
    
    # 根据模式构建不同的输出要求
    if mode == 'basic':
        output_format = """
## 输出要求（JSON格式）
请输出以下 JSON 格式的内容（只输出 JSON，不要其他文字）：
```json
{
  "summary": "一句话概要（50字以内，用于卡片展示）",
  "content": "详细讲解内容（Markdown格式，包含知识概述、学习要点、学习建议三个部分）",
  "difficulty_level": "基础",
  "estimated_time": 5
}
```
"""
    elif mode == 'complete':
        output_format = """
## 输出要求（JSON格式）
请输出以下 JSON 格式的内容（只输出 JSON，不要其他文字）：
```json
{
  "summary": "一句话概要（50字以内）",
  "content": "详细讲解内容（Markdown格式）",
  "key_points": [
    {"title": "要点1标题", "content": "要点1详细说明", "importance": "高/中/低"},
    {"title": "要点2标题", "content": "要点2详细说明", "importance": "高/中/低"}
  ],
  "examples": [
    {"text": "示例内容", "note": "示例说明", "type": "positive"}
  ],
  "common_mistakes": [
    {"mistake": "常见错误描述", "correction": "正确做法", "explanation": "为什么错"}
  ],
  "difficulty_level": "进阶",
  "estimated_time": 10
}
```
"""
    else:  # exam mode
        output_format = """
## 输出要求（JSON格式）
请输出以下 JSON 格式的内容（只输出 JSON，不要其他文字）：
```json
{
  "summary": "一句话概要（50字以内）",
  "content": "详细讲解内容（Markdown格式）",
  "key_points": [
    {"title": "要点标题", "content": "要点说明", "importance": "高/中/低"}
  ],
  "examples": [
    {"text": "示例内容", "note": "示例说明", "type": "positive"}
  ],
  "common_mistakes": [
    {"mistake": "常见错误", "correction": "正确做法", "explanation": "解释"}
  ],
  "exam_analysis": [
    {
      "name": "考点名称",
      "frequency": "高频/中频/低频",
      "question_types": ["题型1", "题型2"],
      "tips": "答题技巧"
    }
  ],
  "difficulty_level": "进阶",
  "estimated_time": 15
}
```
"""
    
    prompt = f"""
你是一位教育专家，请为以下知识点生成讲解内容。

{kp_info}

{output_format}

## 生成要求
1. 内容要准确、专业，适合中小学生理解
2. 语言要生动有趣，避免过于学术化
3. 举例要贴近学生生活实际
4. 要点总结要突出重点，便于记忆
5. 常见错误要针对性强，帮助学生避坑
"""
    
    return prompt


def _parse_ai_response(response_text: str) -> dict:
    """解析 AI 返回的 JSON 内容"""
    try:
        # 尝试直接解析
        return json.loads(response_text)
    except json.JSONDecodeError:
        # 尝试提取 JSON 代码块
        import re
        json_match = re.search(r'```json\s*([\s\S]*?)\s*```', response_text)
        if json_match:
            return json.loads(json_match.group(1))
        json_match = re.search(r'```\s*([\s\S]*?)\s*```', response_text)
        if json_match:
            return json.loads(json_match.group(1))
        raise ValueError(f"无法解析 AI 返回的内容: {response_text[:200]}...")


async def _generate_explanation_with_ai(kp: KnowledgePoint, mode: str) -> dict:
    """使用 AI 生成讲解内容"""
    try:
        prompt = _build_prompt_for_kp(kp, mode)
        response_text = await _call_qwen_api(prompt)
        result = _parse_ai_response(response_text)
        
        # 确保必要字段存在
        if 'summary' not in result:
            result['summary'] = f"本知识点讲解{kp.name}。"
        if 'content' not in result:
            result['content'] = f"## {kp.name}\n\n{kp.description or '暂无详细内容'}"
        if 'difficulty_level' not in result:
            result['difficulty_level'] = '基础'
        if 'estimated_time' not in result:
            result['estimated_time'] = 5
            
        return result
    except Exception as e:
        # AI 调用失败时，回退到模板化生成
        print(f"AI 生成失败，回退到模板化生成: {e}")
        if mode == 'basic':
            return _generate_basic_explanation(kp)
        elif mode == 'complete':
            return _generate_complete_explanation(kp)
        else:
            return _generate_exam_explanation(kp)
