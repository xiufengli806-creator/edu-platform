"""
Exams API router
"""
from typing import Optional, List
from urllib.parse import quote
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_teacher
from app.models import User
from app.models.exam import Exam, ExamQuestion
from app.schemas.exam import (
    ExamCreate,
    ExamUpdate,
    ExamResponse,
    ExamDetailResponse,
    ExamListResponse,
    ExamQuestionCreate,
    AutoGenerateRequest,
    QuestionInExam,
)
from app.services.exam_service import ExamService

router = APIRouter(prefix="/exams", tags=["exams"])


@router.get("", response_model=ExamListResponse)
async def list_exams(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    subject: Optional[str] = None,
    grade: Optional[int] = None,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List exams with pagination and filters"""
    exams, total = await ExamService.get_list(
        db,
        page=page,
        page_size=page_size,
        subject=subject,
        grade=grade,
        status=status,
    )
    
    items = []
    for e in exams:
        items.append(_exam_to_response(e))
    
    return ExamListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.get("/{exam_id}", response_model=ExamDetailResponse)
async def get_exam(
    exam_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get exam by ID with questions"""
    exam = await ExamService.get_by_id(db, exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    return _exam_to_detail_response(exam)


@router.post("", response_model=ExamDetailResponse, status_code=status.HTTP_201_CREATED)
async def create_exam(
    data: ExamCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Create a new exam (teacher only)"""
    exam = await ExamService.create(db, data, current_user.id)
    return _exam_to_detail_response(exam)


@router.patch("/{exam_id}", response_model=ExamDetailResponse)
async def update_exam(
    exam_id: str,
    data: ExamUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Update exam (teacher only)"""
    exam = await ExamService.get_by_id(db, exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    if exam.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to update this exam")
    
    exam = await ExamService.update(db, exam, data)
    return _exam_to_detail_response(exam)


@router.delete("/{exam_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_exam(
    exam_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Delete exam (teacher only)"""
    exam = await ExamService.get_by_id(db, exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    if exam.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized to delete this exam")
    
    await ExamService.delete(db, exam)


@router.post("/auto-generate", response_model=ExamDetailResponse, status_code=status.HTTP_201_CREATED)
async def auto_generate_exam(
    data: AutoGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Auto-generate exam based on criteria (teacher only)"""
    exam = await ExamService.auto_generate(db, data, current_user.id)
    return _exam_to_detail_response(exam)


@router.post("/{exam_id}/questions", response_model=ExamDetailResponse)
async def add_question_to_exam(
    exam_id: str,
    data: ExamQuestionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Add a question to exam"""
    exam = await ExamService.get_by_id(db, exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    if exam.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized")
    
    await ExamService.add_question(db, exam_id, data.question_id, data.score)
    
    # Reload exam
    exam = await ExamService.get_by_id(db, exam_id)
    return _exam_to_detail_response(exam)


@router.delete("/{exam_id}/questions/{question_id}", response_model=ExamDetailResponse)
async def remove_question_from_exam(
    exam_id: str,
    question_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Remove a question from exam"""
    exam = await ExamService.get_by_id(db, exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    if exam.created_by != current_user.id and current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Not authorized")
    
    await ExamService.remove_question(db, exam_id, question_id)
    
    # Reload exam
    exam = await ExamService.get_by_id(db, exam_id)
    return _exam_to_detail_response(exam)


@router.get("/{exam_id}/export/pdf")
async def export_exam_pdf(
    exam_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Export exam as PDF"""
    exam = await ExamService.get_by_id(db, exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    # Generate PDF
    pdf_bytes = await _generate_pdf(exam)
    
    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(exam.title)}.pdf"
        }
    )


@router.get("/{exam_id}/export/word")
async def export_exam_word(
    exam_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Export exam as Word document"""
    exam = await ExamService.get_by_id(db, exam_id)
    if not exam:
        raise HTTPException(status_code=404, detail="Exam not found")
    
    # Generate Word document
    doc_bytes = await _generate_word(exam)
    
    return StreamingResponse(
        iter([doc_bytes]),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(exam.title)}.docx"
        }
    )


def _exam_to_response(e: Exam) -> ExamResponse:
    """Convert Exam model to response schema"""
    # Use _question_count if available (from subquery), otherwise calculate
    question_count = getattr(e, '_question_count', None)
    if question_count is None:
        question_count = len(e.questions) if e.questions else 0
    
    return ExamResponse(
        id=e.id,
        title=e.title,
        subject=e.subject,
        grade=e.grade,
        duration=e.duration,
        total_score=e.total_score,
        status=e.status,
        description=e.description,
        settings=e.settings,
        created_by=e.created_by,
        created_at=e.created_at,
        updated_at=e.updated_at,
        question_count=question_count,
    )


def _exam_to_detail_response(e: Exam) -> ExamDetailResponse:
    """Convert Exam model to detail response schema"""
    questions = []
    if e.questions:
        for eq in e.questions:
            if eq.question:
                questions.append(QuestionInExam(
                    id=eq.question.id,
                    subject=eq.question.subject,
                    question_type=eq.question.question_type,
                    difficulty=eq.question.difficulty,
                    content=eq.question.content,
                    score=eq.score,
                    order_num=eq.order_num,
                ))
    
    return ExamDetailResponse(
        id=e.id,
        title=e.title,
        subject=e.subject,
        grade=e.grade,
        duration=e.duration,
        total_score=e.total_score,
        status=e.status,
        description=e.description,
        settings=e.settings,
        created_by=e.created_by,
        created_at=e.created_at,
        updated_at=e.updated_at,
        question_count=len(questions),
        questions=questions,
    )


async def _generate_pdf(exam: Exam) -> bytes:
    """Generate PDF from exam with Chinese font support"""
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
        from reportlab.lib.units import cm
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.cidfonts import UnicodeCIDFont
        from io import BytesIO
    except ImportError:
        # Fallback: return empty PDF if reportlab not installed
        return b"%PDF-1.4\n%EOF"
    
    # Register Chinese font (STSong-Light is a standard CID font for Chinese)
    pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
    
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    
    # Custom styles with Chinese font
    title_style = ParagraphStyle(
        'ChineseTitle',
        fontName='STSong-Light',
        fontSize=18,
        alignment=1,  # Center
        spaceAfter=20,
    )
    question_style = ParagraphStyle(
        'ChineseQuestion',
        fontName='STSong-Light',
        fontSize=12,
        spaceAfter=10,
    )
    normal_style = ParagraphStyle(
        'ChineseNormal',
        fontName='STSong-Light',
        fontSize=10,
    )
    
    elements = []
    
    # Title
    elements.append(Paragraph(exam.title, title_style))
    elements.append(Spacer(1, 1*cm))
    
    # Exam info
    info_text = f"学科: {exam.subject}  年级: {exam.grade or '未指定'}  时长: {exam.duration}分钟  总分: {exam.total_score}分"
    elements.append(Paragraph(info_text, normal_style))
    elements.append(Spacer(1, 1*cm))
    
    # Questions
    for eq in exam.questions:
        if eq.question:
            q_text = f"{eq.order_num}. ({eq.score}分) {eq.question.content.get('text', '')}"
            elements.append(Paragraph(q_text, question_style))
            
            # Add options for choice questions
            if eq.question.question_type == "choice":
                options = eq.question.content.get('options', [])
                for i, opt in enumerate(options):
                    opt_text = f"   {chr(65+i)}. {opt}"
                    elements.append(Paragraph(opt_text, normal_style))
            
            elements.append(Spacer(1, 0.5*cm))
    
    doc.build(elements)
    return buffer.getvalue()


async def _generate_word(exam: Exam) -> bytes:
    """Generate Word document from exam"""
    try:
        from docx import Document
        from docx.shared import Pt, Cm
        from io import BytesIO
    except ImportError:
        # Fallback: return empty docx if python-docx not installed
        return b"PK\x05\x06" + b"\x00" * 18
    
    doc = Document()
    
    # Title
    title = doc.add_heading(exam.title, 0)
    title.alignment = 1  # Center
    
    # Exam info
    info = doc.add_paragraph()
    info.add_run(f"学科: {exam.subject}  年级: {exam.grade or '未指定'}  时长: {exam.duration}分钟  总分: {exam.total_score}分")
    
    doc.add_paragraph()  # Spacer
    
    # Questions
    for eq in exam.questions:
        if eq.question:
            q_para = doc.add_paragraph()
            q_para.add_run(f"{eq.order_num}. ({eq.score}分) ").bold = True
            q_para.add_run(eq.question.content.get('text', ''))
            
            # Add options for choice questions
            if eq.question.question_type == "choice":
                options = eq.question.content.get('options', [])
                for i, opt in enumerate(options):
                    doc.add_paragraph(f"   {chr(65+i)}. {opt}")
            
            doc.add_paragraph()  # Spacer
    
    buffer = BytesIO()
    doc.save(buffer)
    return buffer.getvalue()
