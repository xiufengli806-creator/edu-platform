"""
Paper Submissions API router
试卷拍照识别与题库入库
"""
import os
import uuid
from typing import Optional, List
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File, Form, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_student, get_current_teacher
from app.models import User, Student
from app.models.paper_submission import PaperSubmission

router = APIRouter(prefix="/paper-submissions", tags=["paper-submissions"])

UPLOAD_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))),
    "uploads",
)
PAPER_PHOTOS_DIR = os.path.join(UPLOAD_DIR, "paper-photos")


async def _get_student(db: AsyncSession, user: User) -> Student:
    result = await db.execute(select(Student).where(Student.user_id == user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return student


def _ps_to_dict(ps: PaperSubmission) -> dict:
    """PaperSubmission 模型转 dict"""
    return {
        "id": ps.id,
        "student_id": ps.student_id,
        "photo_urls": ps.photo_urls or [],
        "subject": ps.subject,
        "grade": ps.grade,
        "title": ps.title,
        "ocr_text": ps.ocr_text,
        "ocr_structured": ps.ocr_structured,
        "ai_questions": ps.ai_questions,
        "ai_review_status": ps.ai_review_status,
        "reviewed_questions": ps.reviewed_questions,
        "import_status": ps.import_status,
        "reviewed_by_teacher": ps.reviewed_by_teacher,
        "created_at": ps.created_at.isoformat() if ps.created_at else None,
        "reviewed_at": ps.reviewed_at.isoformat() if ps.reviewed_at else None,
        "student_name": ps.student.user.real_name if ps.student and ps.student.user else None,
    }


# ============ 1. 学生上传试卷照片 ============

@router.post("/upload")
async def upload_paper(
    title: Optional[str] = Form(None),
    subject: Optional[str] = Form(None),
    grade: Optional[int] = Form(None),
    files: List[UploadFile] = File(...),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """学生上传试卷照片（支持多张）"""
    student = await _get_student(db, current_user)

    if not files:
        raise HTTPException(status_code=400, detail="请至少上传一张照片")

    # 确保目录存在
    os.makedirs(PAPER_PHOTOS_DIR, exist_ok=True)

    photo_urls = []
    for f in files:
        ext = os.path.splitext(f.filename or ".jpg")[1] or ".jpg"
        save_name = f"{uuid.uuid4().hex}{ext}"
        save_path = os.path.join(PAPER_PHOTOS_DIR, save_name)

        content = await f.read()
        with open(save_path, "wb") as out:
            out.write(content)

        photo_urls.append(f"/uploads/paper-photos/{save_name}")

    # 创建 PaperSubmission 记录
    ps = PaperSubmission(
        id=str(uuid.uuid4()),
        student_id=student.id,
        photo_urls=photo_urls,
        subject=subject,
        grade=grade,
        title=title or "未命名试卷",
        ai_review_status="pending",
        import_status="pending",
    )
    db.add(ps)
    await db.commit()

    return {
        "success": True,
        "paper_submission_id": ps.id,
        "photo_urls": photo_urls,
        "status": ps.ai_review_status,
    }


# ============ 2. 学生查看自己上传的试卷 ============

@router.get("/my")
async def my_papers(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """学生查看自己上传的试卷列表"""
    student = await _get_student(db, current_user)

    # 总数
    count_result = await db.execute(
        select(PaperSubmission).where(PaperSubmission.student_id == student.id)
    )
    total = len(count_result.scalars().all())

    # 分页
    result = await db.execute(
        select(PaperSubmission)
        .options(selectinload(PaperSubmission.student).selectinload(Student.user))
        .where(PaperSubmission.student_id == student.id)
        .order_by(PaperSubmission.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    papers = result.scalars().all()

    return {
        "items": [_ps_to_dict(p) for p in papers],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# ============ 3. 老师查看所有待处理试卷 ============

@router.get("/teacher-list")
async def teacher_list(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    status: Optional[str] = None,
    subject: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """老师查看所有学生上传的试卷"""
    query = select(PaperSubmission).options(
        selectinload(PaperSubmission.student).selectinload(Student.user)
    )

    if status:
        query = query.where(PaperSubmission.ai_review_status == status)
    if subject:
        query = query.where(PaperSubmission.subject == subject)

    # 总数
    count_q = query  # noqa
    all_items = (await db.execute(count_q)).scalars().all()
    total = len(all_items)

    # 分页
    result = await db.execute(
        query.order_by(PaperSubmission.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    papers = result.scalars().all()

    return {
        "items": [_ps_to_dict(p) for p in papers],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


# ============ 4. 触发 OCR + AI 生成 ============

@router.post("/{paper_id}/process")
async def process_paper(
    paper_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """触发 OCR 识别 + AI 生成答案"""
    result = await db.execute(
        select(PaperSubmission).where(PaperSubmission.id == paper_id)
    )
    ps = result.scalar_one_or_none()
    if not ps:
        raise HTTPException(status_code=404, detail="试卷不存在")
    if not ps.photo_urls:
        raise HTTPException(status_code=400, detail="试卷没有照片")

    # 更新状态为处理中
    ps.ai_review_status = "processing"
    await db.commit()

    try:
        from app.services.paper_ocr_service import PaperOCRService
        service = PaperOCRService()
        ocr_result = await service.process_paper(ps.photo_urls, ps.subject)

        ps.ocr_text = ocr_result["ocr_text"]
        ps.ocr_structured = ocr_result["ocr_structured"]
        ps.ai_questions = ocr_result["ai_questions"]
        ps.ai_review_status = "reviewed"  # 等待老师校对
        await db.commit()

        return {
            "success": True,
            "paper_submission_id": ps.id,
            "question_count": len(ocr_result["ai_questions"]),
            "status": ps.ai_review_status,
        }
    except Exception as e:
        ps.ai_review_status = "pending"
        await db.commit()
        raise HTTPException(status_code=500, detail=f"处理失败: {str(e)}")


# ============ 5. 获取待校对题目列表 ============

@router.get("/{paper_id}/review")
async def review_paper(
    paper_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取试卷的 OCR + AI 结果供老师校对"""
    result = await db.execute(
        select(PaperSubmission)
        .options(selectinload(PaperSubmission.student).selectinload(Student.user))
        .where(PaperSubmission.id == paper_id)
    )
    ps = result.scalar_one_or_none()
    if not ps:
        raise HTTPException(status_code=404, detail="试卷不存在")

    return {
        **_ps_to_dict(ps),
        "questions": ps.ai_questions or [],
    }


# ============ 6. 老师确认入库 ============

@router.post("/{paper_id}/import")
async def import_paper(
    paper_id: str,
    data: dict,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """老师确认校对结果并入库

    data: {
        "reviewed_questions": [
            {
                "question_text": "...",
                "question_type": "choice",
                "options": ["A. ...", "B. ..."],
                "answer": "A",
                "analysis": "...",
                "difficulty": 3,
                "knowledge_points": ["加法", "进位"],
                "import_to_bank": true
            },
            ...
        ]
    }
    """
    result = await db.execute(
        select(PaperSubmission).where(PaperSubmission.id == paper_id)
    )
    ps = result.scalar_one_or_none()
    if not ps:
        raise HTTPException(status_code=404, detail="试卷不存在")

    reviewed_questions = data.get("reviewed_questions", [])
    if not reviewed_questions:
        raise HTTPException(status_code=400, detail="请提供校对后的题目列表")

    from app.services.paper_import_service import PaperImportService
    service = PaperImportService()
    import_result = await service.import_questions(
        db, ps, reviewed_questions, current_user.id,
    )

    return {
        "success": True,
        "import_result": import_result,
    }
