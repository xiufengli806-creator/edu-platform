"""
Questions API router - v1.1.0 升级
支持主辅知识点、权重、多维度筛选
"""
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query, File, UploadFile, Form
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_teacher, get_current_admin
from app.models import User
from app.models.question import Question, QuestionTag, QuestionKnowledgePoint
from app.schemas.question import (
    QuestionCreate,
    QuestionUpdate,
    QuestionResponse,
    QuestionListResponse,
    KnowledgePointResponse,
    KnowledgePointCreate,
    KnowledgePointUpdate,
    KnowledgePointTree,
    QuestionKnowledgePointResponse,
    QuestionImportPreviewResponse,
    QuestionImportResponse,
    QuestionImportError,
    ParsedQuestion,
    QuestionJsonImport,
    QuestionJsonValidateResult,
    QuestionJsonImportResult,
)
from app.services.question_service import QuestionService, KnowledgePointService
from app.services.question_import_service import QuestionImportService
from app.services.question_integrity import audit_question, blocking_issues, describe

router = APIRouter(prefix="/questions", tags=["questions"])


def _as_dict(value):
    """pydantic 模型 / dict / JSON 串 → dict（入库校验用）"""
    if value is None:
        return {}
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if isinstance(value, dict):
        return value
    return value


def integrity_guard(question_type: str, content, answer, analysis=None) -> None:
    """入库前结构校验：挡掉缺答案/缺选项/选项重复/答案越界的题（审计 F09）"""
    issues = audit_question(question_type, _as_dict(content), _as_dict(answer), analysis)
    blocking = blocking_issues(issues)
    if blocking:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"题目结构不完整，不能入库：{describe(blocking)}",
        )


@router.get("", response_model=QuestionListResponse)
async def list_questions(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    subject: Optional[str] = None,
    grade: Optional[int] = None,
    question_type: Optional[str] = None,
    difficulty: Optional[int] = None,
    knowledge_point_id: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List questions with pagination and filters"""
    questions, total = await QuestionService.get_list(
        db,
        page=page,
        page_size=page_size,
        subject=subject,
        grade=grade,
        question_type=question_type,
        difficulty=difficulty,
        knowledge_point_id=knowledge_point_id,
        only_active=current_user.role not in {"teacher", "admin", "superadmin"},
    )
    
    items = []
    for q in questions:
        items.append(_question_to_response(q))
    
    return QuestionListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.get("/{question_id}", response_model=QuestionResponse)
async def get_question(
    question_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get question by ID"""
    question = await QuestionService.get_by_id(db, question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    if current_user.role not in {"teacher", "admin", "superadmin"} and question.status not in (None, "active"):
        raise HTTPException(status_code=404, detail="Question not found")
    return _question_to_response(question)


@router.post("", response_model=QuestionResponse, status_code=status.HTTP_201_CREATED)
async def create_question(
    data: QuestionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Create a new question (teacher only)"""
    integrity_guard(data.question_type, data.content, data.answer, data.analysis)
    question = await QuestionService.create(db, data, current_user.id)
    await db.commit()
    return _question_to_response(question)


@router.patch("/{question_id}", response_model=QuestionResponse)
async def update_question(
    question_id: str,
    data: QuestionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Update question (teacher only)"""
    question = await QuestionService.get_by_id(db, question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    
    if question.created_by != current_user.id and current_user.role not in {"admin", "superadmin"}:
        raise HTTPException(status_code=403, detail="Not authorized to update this question")

    # 改题也不能把题改成不可判分（未提交的字段沿用库里的原值）
    integrity_guard(
        data.question_type or question.question_type,
        data.content if data.content is not None else question.content,
        data.answer if data.answer is not None else question.answer,
        data.analysis if data.analysis is not None else question.analysis,
    )
    question = await QuestionService.update(db, question, data)
    await db.commit()
    return _question_to_response(question)


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_question(
    question_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Delete question (teacher only)"""
    question = await QuestionService.get_by_id(db, question_id)
    if not question:
        raise HTTPException(status_code=404, detail="Question not found")
    
    if question.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to delete this question")
    
    await QuestionService.delete(db, question)


# ============ Question Import Endpoints ============

ALLOWED_EXTENSIONS = {'pdf', 'docx', 'doc'}


def _get_file_extension(filename: str) -> str:
    """Get file extension from filename"""
    if '.' not in filename:
        return ''
    return filename.rsplit('.', 1)[1].lower()


@router.post("/import/preview", response_model=QuestionImportPreviewResponse)
async def preview_import(
    file: UploadFile = File(..., description="PDF or Word document"),
    question_type: str = Form('auto', description="Question type: choice/fill_blank/short_answer/auto"),
    current_user: User = Depends(get_current_teacher),
):
    """
    Preview questions from uploaded file without importing
    
    Supports PDF and Word documents (.pdf, .docx, .doc)
    """
    # Validate file type
    file_ext = _get_file_extension(file.filename or "")
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    # Read file content
    file_content = await file.read()
    
    try:
        # Preview import
        parsed_questions, extracted_text = await QuestionImportService.preview_import(
            file_content=file_content,
            file_type=file_ext,
            question_type=question_type,
        )
        
        return QuestionImportPreviewResponse(
            questions=[ParsedQuestion(**q) for q in parsed_questions],
            total=len(parsed_questions),
            extracted_text=extracted_text[:5000],  # Limit text length
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/import", response_model=QuestionImportResponse)
async def import_questions(
    file: UploadFile = File(..., description="PDF or Word document"),
    subject: str = Form(..., description="Subject of questions"),
    grade: Optional[int] = Form(None, description="Grade level"),
    difficulty: int = Form(3, ge=1, le=5, description="Default difficulty 1-5"),
    question_type: str = Form('auto', description="Question type: choice/fill_blank/short_answer/auto"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """
    Import questions from uploaded file
    
    Supports PDF and Word documents (.pdf, .docx, .doc)
    
    - **subject**: Required - Subject of the questions (e.g., 数学, 语文, 英语)
    - **grade**: Optional - Grade level
    - **difficulty**: Default difficulty (1-5, default: 3)
    - **question_type**: Question type filter (choice/fill_blank/short_answer/auto)
    """
    # Validate file type
    file_ext = _get_file_extension(file.filename or "")
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type. Allowed: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    # Read file content
    file_content = await file.read()
    
    try:
        # Import questions
        created_questions, errors = await QuestionImportService.import_from_file(
            db=db,
            file_content=file_content,
            file_type=file_ext,
            subject=subject,
            created_by=current_user.id,
            grade=grade,
            difficulty=difficulty,
            question_type=question_type,
        )
        
        # Convert to response
        response = QuestionImportResponse(
            success=len(created_questions),
            failed=len(errors),
            questions=[_question_to_response(q) for q in created_questions],
            errors=[QuestionImportError(**e) for e in errors],
        )
        await db.commit()
        return response
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


# ============ JSON Import Endpoints ============

@router.post("/import-json/validate", response_model=QuestionJsonValidateResult)
async def validate_json_import(
    data: QuestionJsonImport,
    current_user: User = Depends(get_current_teacher),
):
    """
    校验JSON格式试题数据
    
    用于在外部AI工具（如豆包）生成试题后，先校验格式是否正确
    """
    from app.services.question_authoring import normalize_candidate, quality_errors
    errors, valid = [], []
    for index, item in enumerate(data.questions):
        qtype, content, answer, analysis = normalize_candidate(item.model_dump(exclude_none=True))
        issues = quality_errors(qtype, content, answer, analysis, strict=True)
        if issues:
            errors.append({"index": index, "error": "；".join(issues)})
        else:
            valid.append({"index": index, "question_type": qtype, "content": content, "answer": answer})
    return QuestionJsonValidateResult(is_valid=not errors and bool(valid),
        message=f"结构与命题字段校验：{len(valid)}/{len(data.questions)} 道通过；入库时另核对知识点与重复题，保存后仍须审题",
        total_count=len(data.questions), valid_count=len(valid), errors=errors, questions=valid)


@router.post("/import-json", response_model=QuestionJsonImportResult)
async def import_json_questions(
    data: QuestionJsonImport,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """
    从JSON格式导入试题
    
    适用于外部AI工具（如豆包）生成的试题批量导入
    """
    from app.models.question import Question
    from app.models.knowledge_point import KnowledgePoint
    from sqlalchemy import select
    
    from app.api.routers.question_generate import _save_questions_to_db
    from app.schemas.question import QuestionAnswer, QuestionContent
    points = (await db.execute(select(KnowledgePoint).where(KnowledgePoint.subject == data.subject))).scalars().all()
    saved = []
    count, messages = await _save_questions_to_db(db,
        [q.model_dump(exclude_none=True) for q in data.questions], data.subject, data.grade,
        [p.id for p in points], current_user.id, saved_questions=saved)
    questions = []
    for item in saved:
        q = await QuestionService.get_by_id(db, item.id)
        response = _question_to_response(q).model_copy(update={
            "answer": QuestionAnswer(correct=None), "analysis": None, "content": QuestionContent(**item.content)})
        questions.append(response)
    import re
    errors = []
    for message in messages:
        matched = re.match(r"题目(\d+):", message)
        index = int(matched[1]) - 1 if matched else 0
        errors.append({"index": index, "question_text": data.questions[index].question_text[:50], "error": message})
    return QuestionJsonImportResult(success=count, failed=len(messages),
        message=f"已导入 {count} 道待审题，审核通过后供学生练习",
        errors=errors, questions=questions)


# Knowledge Points endpoints
knowledge_router = APIRouter(prefix="/knowledge-points", tags=["knowledge-points"])


@knowledge_router.get("", response_model=List[KnowledgePointResponse])
async def list_knowledge_points(
    subject: Optional[str] = None,
    grade: Optional[int] = None,
    dimension: Optional[str] = Query(None, description="维度: grammar/vocabulary/topic/phonics/pattern/skill"),
    curriculum: Optional[str] = Query(None, description="教材体系: Power Up"),
    level: Optional[str] = Query(None, description="级别: PU0/PU1/PU2..."),
    unit: Optional[str] = Query(None, description="单元: U1/U2/U3..."),
    parent_id: Optional[str] = Query(None, description="父知识点ID，传空字符串查询根节点"),
    keyword: Optional[str] = Query(None, description="关键词搜索"),
    lite: bool = Query(False, description="轻量模式：不返回 content_items/chapter_sources，且不查章节来源，供仅按 level/unit 归类的列表页快速加载"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List knowledge points - v1.1.0 升级支持多维度筛选"""
    points = await KnowledgePointService.get_list(
        db, subject, grade, dimension, curriculum, level, unit, parent_id, keyword
    )
    if lite:
        return _kp_list_to_response_light(points)
    return await _kp_list_to_response_with_sources(db, points)


@knowledge_router.get("/tree", response_model=List[KnowledgePointTree])
async def get_knowledge_point_tree(
    subject: Optional[str] = None,
    grade: Optional[int] = None,
    dimension: Optional[str] = Query(None, description="维度"),
    curriculum: Optional[str] = Query(None, description="教材体系"),
    level: Optional[str] = Query(None, description="级别"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get knowledge points as tree structure - v1.1.0 新增"""
    tree = await KnowledgePointService.get_tree(
        db, subject, grade, dimension, curriculum, level
    )
    return tree


@knowledge_router.get("/dimensions", response_model=List[str])
async def get_dimensions(
    subject: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get available dimensions - v1.1.0 新增"""
    return await KnowledgePointService.get_dimensions(db, subject)


@knowledge_router.get("/curriculums", response_model=List[str])
async def get_curriculums(
    subject: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get available curriculums - v1.1.0 新增"""
    return await KnowledgePointService.get_curriculums(db, subject)


@knowledge_router.get("/levels", response_model=List[str])
async def get_levels(
    curriculum: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get available levels - v1.1.0 新增"""
    return await KnowledgePointService.get_levels(db, curriculum)


@knowledge_router.get("/{kp_id}", response_model=KnowledgePointResponse)
async def get_knowledge_point(
    kp_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get knowledge point by ID"""
    kp = await KnowledgePointService.get_by_id(db, kp_id)
    if not kp:
        raise HTTPException(status_code=404, detail="Knowledge point not found")
    return await _kp_to_response_with_sources(db, kp)


@knowledge_router.get("/{kp_id}/prerequisites", response_model=List[KnowledgePointResponse])
async def get_knowledge_point_prerequisites(
    kp_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get prerequisites for a knowledge point - v1.1.0 新增"""
    kp = await KnowledgePointService.get_by_id(db, kp_id)
    if not kp:
        raise HTTPException(status_code=404, detail="Knowledge point not found")
    prereqs = await KnowledgePointService.get_prerequisites(db, kp_id)
    return [_kp_to_response(p) for p in prereqs]


@knowledge_router.post("", response_model=KnowledgePointResponse, status_code=status.HTTP_201_CREATED)
async def create_knowledge_point(
    data: KnowledgePointCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Create a new knowledge point (teacher only) - v1.1.0 升级"""
    kp = await KnowledgePointService.create(db, data)
    return _kp_to_response(kp)


@knowledge_router.patch("/{kp_id}", response_model=KnowledgePointResponse)
async def update_knowledge_point(
    kp_id: str,
    data: KnowledgePointUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Update knowledge point (admin only) - v1.1.0 新增"""
    kp = await KnowledgePointService.get_by_id(db, kp_id)
    if not kp:
        raise HTTPException(status_code=404, detail="Knowledge point not found")
    kp = await KnowledgePointService.update(db, kp, data)
    return _kp_to_response(kp)


@knowledge_router.delete("/{kp_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_knowledge_point(
    kp_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Delete knowledge point (admin only)"""
    kp = await KnowledgePointService.get_by_id(db, kp_id)
    if not kp:
        raise HTTPException(status_code=404, detail="Knowledge point not found")
    await KnowledgePointService.delete(db, kp)


def _kp_to_response(kp) -> KnowledgePointResponse:
    """Convert KnowledgePoint model to response schema - v1.1.0"""
    return KnowledgePointResponse(
        id=kp.id,
        subject=kp.subject,
        name=kp.name,
        parent_id=kp.parent_id,
        grade=kp.grade,
        code=kp.code,
        dimension=kp.dimension,
        curriculum=kp.curriculum,
        level=kp.level,
        stage=kp.stage,
        unit=kp.unit,
        description=kp.description,
        content_items=kp.content_items,
        chapter_sources=None,  # 默认为空，需要异步函数填充
        created_at=kp.created_at,
    )


async def _kp_to_response_with_sources(db: AsyncSession, kp) -> KnowledgePointResponse:
    """Convert KnowledgePoint model to response schema with chapter sources - v1.1.0"""
    from app.schemas.question import ChapterSource
    
    chapter_sources = await KnowledgePointService.get_chapter_sources(db, kp.id)
    
    return KnowledgePointResponse(
        id=kp.id,
        subject=kp.subject,
        name=kp.name,
        parent_id=kp.parent_id,
        grade=kp.grade,
        code=kp.code,
        dimension=kp.dimension,
        curriculum=kp.curriculum,
        level=kp.level,
        stage=kp.stage,
        unit=kp.unit,
        description=kp.description,
        content_items=kp.content_items,
        chapter_sources=[ChapterSource(**s) for s in chapter_sources] if chapter_sources else None,
        created_at=kp.created_at,
    )


def _kp_list_to_response_light(points: list) -> List[KnowledgePointResponse]:
    """轻量转换：仅返回结构类字段，剔除体积大的 content_items/chapter_sources，
    不额外查章节来源。供只需 level/unit/code 的列表页（如学生知识讲解）快速加载"""
    return [
        KnowledgePointResponse(
            id=p.id,
            subject=p.subject,
            name=p.name,
            parent_id=p.parent_id,
            grade=p.grade,
            code=p.code,
            dimension=p.dimension,
            curriculum=p.curriculum,
            level=p.level,
            stage=p.stage,
            unit=p.unit,
            description=p.description,
            content_items=None,
            chapter_sources=None,
            created_at=p.created_at,
        )
        for p in points
    ]


async def _kp_list_to_response_with_sources(db: AsyncSession, points: list) -> List[KnowledgePointResponse]:
    """批量转换知识点列表，带章节来源 - v1.1.0"""
    from app.schemas.question import ChapterSource
    
    if not points:
        return []
    
    # 批量查询章节来源
    kp_ids = [p.id for p in points]
    sources_map = await KnowledgePointService.get_chapter_sources_batch(db, kp_ids)
    
    result = []
    for p in points:
        sources = sources_map.get(p.id, [])
        result.append(KnowledgePointResponse(
            id=p.id,
            subject=p.subject,
            name=p.name,
            parent_id=p.parent_id,
            grade=p.grade,
            code=p.code,
            dimension=p.dimension,
            curriculum=p.curriculum,
            level=p.level,
            stage=p.stage,
            unit=p.unit,
            description=p.description,
            content_items=p.content_items,
            chapter_sources=[ChapterSource(**s) for s in sources] if sources else None,
            created_at=p.created_at,
        ))
    return result


def _question_to_response(q: Question) -> QuestionResponse:
    """Convert Question model to response schema - v1.1.0 升级"""
    # 兼容旧字段：从 tags 获取知识点
    knowledge_points = [
        _kp_to_response(tag.knowledge_point)
        for tag in q.tags
    ]
    
    # 新字段：从 question_knowledge_points 获取
    question_knowledge_points = []
    for qkp in q.knowledge_points:
        qkp_resp = QuestionKnowledgePointResponse(
            id=qkp.id,
            knowledge_point_id=qkp.knowledge_point_id,
            is_primary=qkp.is_primary,
            weight=qkp.weight,
            cognitive_level=qkp.cognitive_level,
            knowledge_point=_kp_to_response(qkp.knowledge_point) if qkp.knowledge_point else None,
            created_at=qkp.created_at,
        )
        question_knowledge_points.append(qkp_resp)
    
    return QuestionResponse(
        id=q.id,
        subject=q.subject,
        grade=q.grade,
        question_type=q.question_type,
        difficulty=q.difficulty,
        content=q.content,
        answer=q.answer,
        analysis=q.analysis,
        source=q.source,
        status=q.status,
        created_by=q.created_by,
        created_at=q.created_at,
        updated_at=q.updated_at,
        knowledge_points=knowledge_points,
        question_knowledge_points=question_knowledge_points,
    )
