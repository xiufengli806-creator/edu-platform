"""
Demo Answer Sheet API Router
For testing answer sheet recognition and scoring
"""
import os
import uuid
from datetime import datetime
from typing import Optional, List
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status, Query, File, UploadFile, Form, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db, AsyncSessionLocal
from app.core.deps import get_current_user, get_current_admin
from app.models import User, Exam, ExamQuestion
from app.models.answer_sheet import AnswerSheet, AnswerSheetItem, AnswerSheetStatus
from app.schemas.answer_sheet import (
    AnswerSheetCreate,
    AnswerSheetResponse,
    AnswerSheetListResponse,
    AnswerItemResponse,
    ScoringResultResponse,
    ExamInfoResponse,
    ExamListResponse,
    OCRProviderResponse,
    OCRProviderListResponse,
)
from app.ocr_services import AliyunOCRAdapter, MockOCRAdapter, OCRProvider
from app.ocr_services.interfaces import OCRAnswerItem, EduOCRApi
from app.services.answer_comparison_service import AnswerComparisonService

router = APIRouter(prefix="/demo", tags=["demo"])

# 文件上传目录
UPLOAD_DIR = "uploads/answer_sheets"


def ensure_upload_dir():
    """确保上传目录存在"""
    os.makedirs(UPLOAD_DIR, exist_ok=True)


def get_ocr_adapter(provider: str):
    """获取OCR适配器"""
    if provider == "aliyun":
        return AliyunOCRAdapter()
    elif provider == "mock":
        return MockOCRAdapter()
    else:
        # 默认使用mock
        return MockOCRAdapter()


# ============ OCR Test Endpoints ============

@router.post("/ocr-test")
async def test_ocr(
    file: UploadFile = File(..., description="图片文件"),
    api_type: str = Form("structured", description="API类型: paper/structured/oral/formula"),
    ocr_provider: str = Form("aliyun", description="OCR服务商"),
    current_user: User = Depends(get_current_user),
):
    """直接测试OCR识别
    
    API类型说明：
    - paper: 整页试卷识别（适合获取整体内容）
    - structured: 精细结构化切题（适合切分题目）
    - oral: 口算判题（自动判断对错）
    - formula: 数学公式识别（输出LaTeX）
    """
    # 读取图片
    image_data = await file.read()
    
    # 获取适配器
    adapter = get_ocr_adapter(ocr_provider)
    
    try:
        if api_type == "paper":
            result = await adapter.recognize_paper(image_data, {"image_type": "photo"})
            return {
                "success": result.success,
                "content": result.content,
                "width": result.width,
                "height": result.height,
                "element_count": len(result.elements),
                "elements": result.elements[:10],  # 只返回前10个
                "error": result.error_message,
            }
        
        elif api_type == "structured":
            result = await adapter.recognize_paper_structured(image_data)
            return {
                "success": result.success,
                "question_count": len(result.questions),
                "questions": [
                    {
                        "number": q.question_number,
                        "text": q.question_text[:200] if q.question_text else "",
                        "type": q.question_type,
                        "options": q.options,
                        "bbox": q.bbox,
                    }
                    for q in result.questions
                ],
                "error": result.error_message,
            }
        
        elif api_type == "oral":
            result = await adapter.recognize_oral_calculation(image_data)
            return {
                "success": result.success,
                "question_count": len(result.answers),
                "answers": [
                    {
                        "number": a.question_number,
                        "title": a.raw_text,
                        "result": a.answer,  # right/wrong/unknown
                        "confidence": a.confidence,
                    }
                    for a in result.answers
                ],
                "overall_confidence": result.overall_confidence,
                "error": result.error_message,
            }
        
        elif api_type == "formula":
            result = await adapter.recognize_formula(image_data)
            return {
                "success": result.success,
                "latex": result.text,
                "confidence": result.confidence,
                "error": result.error_message,
            }
        
        else:
            return {"success": False, "error": f"未知的API类型: {api_type}"}
    
    except Exception as e:
        return {"success": False, "error": str(e)}
    finally:
        await adapter.close()


# ============ Exam Endpoints ============

@router.get("/exams", response_model=ExamListResponse)
async def list_exams_for_demo(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取可用试卷列表（用于Demo选择）"""
    # 查询已发布的试卷
    result = await db.execute(
        select(Exam).where(Exam.status == "published").order_by(Exam.created_at.desc())
    )
    exams = list(result.scalars().all())
    
    # 统计每份试卷的选择题数量
    items = []
    for exam in exams:
        # 统计选择题数量
        eq_result = await db.execute(
            select(func.count(ExamQuestion.id))
            .join(ExamQuestion.question)
            .where(ExamQuestion.exam_id == exam.id)
        )
        question_count = eq_result.scalar() or 0
        
        items.append(ExamInfoResponse(
            id=exam.id,
            title=exam.title,
            subject=exam.subject,
            grade=exam.grade,
            total_score=exam.total_score,
            question_count=question_count,
        ))
    
    return ExamListResponse(items=items, total=len(items))


# ============ OCR Provider Endpoints ============

@router.get("/ocr-providers", response_model=OCRProviderListResponse)
async def list_ocr_providers(
    current_user: User = Depends(get_current_user),
):
    """获取可用的OCR服务商列表"""
    providers = [
        OCRProviderResponse(
            provider="aliyun",
            name="阿里云OCR",
            available=True,  # TODO: 实际检查配置
            description="支持手写体、印刷体、数学公式识别",
        ),
        OCRProviderResponse(
            provider="mock",
            name="模拟OCR",
            available=True,
            description="用于测试，返回模拟数据",
        ),
    ]
    
    return OCRProviderListResponse(providers=providers)


# ============ Answer Sheet Endpoints ============

@router.post("/answer-sheets", response_model=AnswerSheetResponse, status_code=status.HTTP_201_CREATED)
async def create_answer_sheet(
    exam_id: str = Form(..., description="试卷ID"),
    student_id: Optional[str] = Form(None, description="学生ID"),
    ocr_provider: str = Form("aliyun", description="OCR服务商"),
    file: UploadFile = File(..., description="答题卡图片"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """上传答题卡图片
    
    支持的图片格式：JPG、PNG
    """
    # 验证试卷存在
    exam_result = await db.execute(select(Exam).where(Exam.id == exam_id))
    exam = exam_result.scalar_one_or_none()
    if not exam:
        raise HTTPException(status_code=404, detail="试卷不存在")
    
    # 验证文件类型
    if file.filename:
        ext = file.filename.rsplit(".", 1)[-1].lower()
        if ext not in ["jpg", "jpeg", "png"]:
            raise HTTPException(status_code=400, detail="仅支持JPG、PNG格式图片")
    else:
        ext = "jpg"
    
    # 保存文件
    ensure_upload_dir()
    file_id = str(uuid.uuid4())
    file_path = os.path.join(UPLOAD_DIR, f"{file_id}.{ext}")
    
    content = await file.read()
    with open(file_path, "wb") as f:
        f.write(content)
    
    # 创建答题卡记录
    image_url = f"/static/answer_sheets/{file_id}.{ext}"
    
    answer_sheet = AnswerSheet(
        exam_id=exam_id,
        student_id=student_id,
        image_url=image_url,
        image_path=file_path,
        ocr_provider=ocr_provider,
        status=AnswerSheetStatus.PENDING,
    )
    db.add(answer_sheet)
    await db.commit()
    await db.refresh(answer_sheet)
    
    return AnswerSheetResponse(
        id=answer_sheet.id,
        exam_id=answer_sheet.exam_id,
        student_id=answer_sheet.student_id,
        image_url=answer_sheet.image_url,
        ocr_provider=answer_sheet.ocr_provider,
        ocr_confidence=answer_sheet.ocr_confidence,
        total_score=answer_sheet.total_score,
        total_questions=answer_sheet.total_questions,
        correct_count=answer_sheet.correct_count,
        wrong_count=answer_sheet.wrong_count,
        status=answer_sheet.status,
        error_message=answer_sheet.error_message,
        created_at=str(answer_sheet.created_at),
        processed_at=str(answer_sheet.processed_at) if answer_sheet.processed_at else None,
    )


@router.post("/answer-sheets/{answer_sheet_id}/recognize", response_model=AnswerSheetResponse)
async def recognize_answer_sheet(
    answer_sheet_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """执行OCR识别和判分
    
    后台异步执行，立即返回任务状态
    """
    # 查询答题卡
    result = await db.execute(
        select(AnswerSheet).where(AnswerSheet.id == answer_sheet_id)
    )
    answer_sheet = result.scalar_one_or_none()
    
    if not answer_sheet:
        raise HTTPException(status_code=404, detail="答题卡不存在")
    
    if answer_sheet.status == AnswerSheetStatus.PROCESSING:
        raise HTTPException(status_code=400, detail="正在处理中，请稍候")
    
    # 更新状态
    answer_sheet.status = AnswerSheetStatus.PROCESSING
    await db.commit()
    
    # 后台执行识别
    background_tasks.add_task(
        _process_answer_sheet,
        answer_sheet_id,
    )
    
    return AnswerSheetResponse(
        id=answer_sheet.id,
        exam_id=answer_sheet.exam_id,
        student_id=answer_sheet.student_id,
        image_url=answer_sheet.image_url,
        ocr_provider=answer_sheet.ocr_provider,
        ocr_confidence=answer_sheet.ocr_confidence,
        total_score=answer_sheet.total_score,
        total_questions=answer_sheet.total_questions,
        correct_count=answer_sheet.correct_count,
        wrong_count=answer_sheet.wrong_count,
        status=answer_sheet.status,
        error_message=answer_sheet.error_message,
        created_at=str(answer_sheet.created_at),
        processed_at=str(answer_sheet.processed_at) if answer_sheet.processed_at else None,
    )


@router.get("/answer-sheets/{answer_sheet_id}", response_model=AnswerSheetResponse)
async def get_answer_sheet(
    answer_sheet_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取答题卡详情"""
    result = await db.execute(
        select(AnswerSheet).where(AnswerSheet.id == answer_sheet_id)
    )
    answer_sheet = result.scalar_one_or_none()
    
    if not answer_sheet:
        raise HTTPException(status_code=404, detail="答题卡不存在")
    
    return AnswerSheetResponse(
        id=answer_sheet.id,
        exam_id=answer_sheet.exam_id,
        student_id=answer_sheet.student_id,
        image_url=answer_sheet.image_url,
        ocr_provider=answer_sheet.ocr_provider,
        ocr_confidence=float(answer_sheet.ocr_confidence) if answer_sheet.ocr_confidence else None,
        total_score=answer_sheet.total_score,
        total_questions=answer_sheet.total_questions,
        correct_count=answer_sheet.correct_count,
        wrong_count=answer_sheet.wrong_count,
        status=answer_sheet.status,
        error_message=answer_sheet.error_message,
        created_at=str(answer_sheet.created_at),
        processed_at=str(answer_sheet.processed_at) if answer_sheet.processed_at else None,
    )


@router.get("/answer-sheets/{answer_sheet_id}/result", response_model=ScoringResultResponse)
async def get_scoring_result(
    answer_sheet_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取判分结果详情"""
    # 查询答题卡
    result = await db.execute(
        select(AnswerSheet).where(AnswerSheet.id == answer_sheet_id)
    )
    answer_sheet = result.scalar_one_or_none()
    
    if not answer_sheet:
        raise HTTPException(status_code=404, detail="答题卡不存在")
    
    if answer_sheet.status != AnswerSheetStatus.COMPLETED:
        raise HTTPException(status_code=400, detail=f"答题卡尚未完成处理，当前状态：{answer_sheet.status}")
    
    # 查询答题项
    items_result = await db.execute(
        select(AnswerSheetItem)
        .where(AnswerSheetItem.answer_sheet_id == answer_sheet_id)
        .order_by(AnswerSheetItem.question_number)
    )
    items = list(items_result.scalars().all())
    
    # 计算正确率
    accuracy = (answer_sheet.correct_count / answer_sheet.total_questions * 100) if answer_sheet.total_questions > 0 else 0
    
    return ScoringResultResponse(
        answer_sheet_id=answer_sheet.id,
        total_score=answer_sheet.total_score,
        total_questions=answer_sheet.total_questions,
        correct_count=answer_sheet.correct_count,
        wrong_count=answer_sheet.wrong_count,
        accuracy=round(accuracy, 2),
        items=[
            AnswerItemResponse(
                id=item.id,
                question_number=item.question_number,
                student_answer=item.student_answer or "",
                correct_answer=item.correct_answer or "",
                is_correct=item.is_correct,
                score=item.score,
                max_score=item.max_score,
                ocr_confidence=float(item.ocr_confidence) if item.ocr_confidence else None,
            )
            for item in items
        ],
    )


@router.get("/answer-sheets", response_model=AnswerSheetListResponse)
async def list_answer_sheets(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    exam_id: Optional[str] = None,
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取答题卡列表"""
    query = select(AnswerSheet)
    count_query = select(func.count(AnswerSheet.id))
    
    # 筛选条件
    if exam_id:
        query = query.where(AnswerSheet.exam_id == exam_id)
        count_query = count_query.where(AnswerSheet.exam_id == exam_id)
    if status:
        query = query.where(AnswerSheet.status == status)
        count_query = count_query.where(AnswerSheet.status == status)
    
    # 统计总数
    total = await db.scalar(count_query) or 0
    
    # 分页查询
    offset = (page - 1) * page_size
    query = query.order_by(AnswerSheet.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    sheets = list(result.scalars().all())
    
    return AnswerSheetListResponse(
        items=[
            AnswerSheetResponse(
                id=s.id,
                exam_id=s.exam_id,
                student_id=s.student_id,
                image_url=s.image_url,
                ocr_provider=s.ocr_provider,
                ocr_confidence=float(s.ocr_confidence) if s.ocr_confidence else None,
                total_score=s.total_score,
                total_questions=s.total_questions,
                correct_count=s.correct_count,
                wrong_count=s.wrong_count,
                status=s.status,
                error_message=s.error_message,
                created_at=str(s.created_at),
                processed_at=str(s.processed_at) if s.processed_at else None,
            )
            for s in sheets
        ],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.delete("/answer-sheets/{answer_sheet_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_answer_sheet(
    answer_sheet_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """删除答题卡（管理员）"""
    result = await db.execute(
        select(AnswerSheet).where(AnswerSheet.id == answer_sheet_id)
    )
    answer_sheet = result.scalar_one_or_none()
    
    if not answer_sheet:
        raise HTTPException(status_code=404, detail="答题卡不存在")
    
    # 删除关联文件
    if answer_sheet.image_path and os.path.exists(answer_sheet.image_path):
        os.remove(answer_sheet.image_path)
    
    await db.delete(answer_sheet)
    await db.commit()


# ============ Background Task ============

async def _process_answer_sheet(answer_sheet_id: str):
    """后台处理答题卡识别和判分"""
    async with AsyncSessionLocal() as db:
        try:
            # 获取答题卡
            result = await db.execute(
                select(AnswerSheet).where(AnswerSheet.id == answer_sheet_id)
            )
            answer_sheet = result.scalar_one_or_none()
            
            if not answer_sheet:
                return
            
            # 获取试卷选择题数量
            eq_result = await db.execute(
                select(func.count(ExamQuestion.id))
                .where(ExamQuestion.exam_id == answer_sheet.exam_id)
            )
            question_count = eq_result.scalar() or 10
            
            # 读取图片
            if answer_sheet.image_path and os.path.exists(answer_sheet.image_path):
                with open(answer_sheet.image_path, "rb") as f:
                    image_data = f.read()
            else:
                raise ValueError("图片文件不存在")
            
            # 获取OCR适配器并识别
            adapter = get_ocr_adapter(answer_sheet.ocr_provider)
            ocr_result = await adapter.recognize_answer_sheet(
                image_data,
                options={"question_count": question_count},
            )
            
            if not ocr_result.success:
                answer_sheet.status = AnswerSheetStatus.FAILED
                answer_sheet.error_message = ocr_result.error_message or "OCR识别失败"
                await db.commit()
                return
            
            # 保存OCR结果
            answer_sheet.ocr_raw_result = ocr_result.raw_result
            answer_sheet.ocr_confidence = Decimal(str(ocr_result.overall_confidence))
            answer_sheet.parsed_answers = [
                {
                    "question_number": item.question_number,
                    "answer": item.answer,
                    "confidence": item.confidence,
                }
                for item in ocr_result.answers
            ]
            
            # 对比答案并计算得分
            scoring_result = await AnswerComparisonService.compare_and_score(
                db, answer_sheet, ocr_result.answers
            )
            
            # 保存答题项
            await AnswerComparisonService.save_answer_items(
                db, answer_sheet, scoring_result, ocr_result.answers
            )
            
            # 更新得分
            await AnswerComparisonService.update_answer_sheet_score(
                db, answer_sheet, scoring_result
            )
            
            await db.commit()
            
        except Exception as e:
            # 标记失败
            result = await db.execute(
                select(AnswerSheet).where(AnswerSheet.id == answer_sheet_id)
            )
            answer_sheet = result.scalar_one_or_none()
            if answer_sheet:
                answer_sheet.status = AnswerSheetStatus.FAILED
                answer_sheet.error_message = str(e)
                await db.commit()
