"""
OCR Demo API Router
OCR功能测试Demo，支持试题录入和作业批改场景

场景：
1. 试题录入 - 印刷体识别，支持Word/PDF/图片，用于录入题库
2. 作业批改 - 手写体+印刷体识别，仅支持图片
"""
import base64
import json
import time
from typing import Optional, List, Dict, Any
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Form, File, UploadFile
from pydantic import BaseModel

from app.core.deps import get_current_user
from app.models import User
from app.ocr_services import AliyunOCRAdapter, MockOCRAdapter
from app.ocr_services.interfaces import EduPaperCutResult, EduQuestionItem

router = APIRouter(prefix="/ocr-demo", tags=["ocr-demo"])


def get_ocr_adapter(provider: str):
    """获取OCR适配器"""
    if provider == "aliyun":
        return AliyunOCRAdapter()
    return MockOCRAdapter()


def image_to_base64(image_data: bytes, mime_type: str = "image/png") -> str:
    """将图片转换为base64编码"""
    base64_str = base64.b64encode(image_data).decode('utf-8')
    return f"data:{mime_type};base64,{base64_str}"


# ============ Response Models ============

class ImageRegion(BaseModel):
    """图片/图形区域"""
    region_type: str  # figure/image/geometry 题目附图/几何图形
    bbox: Dict[str, int]
    description: str = ""


class FormulaContent(BaseModel):
    """公式内容"""
    latex: str  # LaTeX格式公式
    bbox: Optional[Dict[str, int]] = None
    confidence: float = 0.0


class OCRQuestionPreview(BaseModel):
    """识别出的题目预览"""
    number: int
    question_text: str
    question_type: str  # choice/fill_blank/short_answer/geometry/calculation
    options: List[str] = []
    answer: str = ""
    bbox: Optional[Dict[str, int]] = None
    confidence: float = 0.0
    # 新增：公式内容
    formulas: List[FormulaContent] = []
    # 新增：图片/图形区域
    image_regions: List[ImageRegion] = []
    # 新增：是否包含几何图形
    has_geometry: bool = False
    # 层级结构
    part_number: int = 0
    part_title: str = ""
    sub_number: int = 0
    sub_questions: List['OCRQuestionPreview'] = []


class OCRPaperPart(BaseModel):
    """试卷大题"""
    part_number: int
    part_title: str
    questions: List[OCRQuestionPreview] = []


class OCRPreviewResponse(BaseModel):
    """OCR识别预览响应"""
    success: bool
    file_type: str  # image/pdf/word
    ocr_provider: str
    ocr_api: str
    question_count: int
    questions: List[OCRQuestionPreview]
    parts: List[OCRPaperPart] = []  # 层级结构
    image_preview: Optional[str] = None  # base64编码的图片预览
    overall_confidence: float = 0.0
    raw_result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    process_time_ms: int = 0


class AnswerPreviewItem(BaseModel):
    """答题识别预览项"""
    question_number: int
    student_answer: str
    correct_answer: str = ""
    is_correct: Optional[bool] = None
    confidence: float = 0.0
    bbox: Optional[Dict[str, int]] = None
    raw_text: str = ""


class AnswerPreviewResponse(BaseModel):
    """答题识别预览响应"""
    success: bool
    ocr_provider: str
    answer_count: int
    answers: List[AnswerPreviewItem]
    overall_confidence: float = 0.0
    correct_count: int = 0
    wrong_count: int = 0
    accuracy: float = 0.0
    image_preview: Optional[str] = None
    raw_result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    process_time_ms: int = 0


class OralAnswerItem(BaseModel):
    """口算判题项"""
    question_number: int
    title: str  # 题目内容，如 "59 - 25 = 34"
    result: str  # right/wrong/unknown
    is_correct: bool
    confidence: float = 0.0
    bbox: Optional[Dict[str, int]] = None


class OralCalculationResponse(BaseModel):
    """口算判题响应"""
    success: bool
    ocr_provider: str
    question_count: int
    correct_count: int
    wrong_count: int
    unknown_count: int
    accuracy: float = 0.0
    answers: List[OralAnswerItem]
    image_preview: Optional[str] = None
    raw_result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    process_time_ms: int = 0


# ============ 试题录入预览（支持Word/PDF/图片） ============

@router.post("/question-preview", response_model=OCRPreviewResponse)
async def preview_questions(
    file: UploadFile = File(..., description="试卷文件（图片/PDF/Word）"),
    ocr_provider: str = Form("aliyun", description="OCR服务商: aliyun/mock"),
    ocr_api: str = Form("structured", description="OCR API: structured/paper"),
    page: int = Form(1, description="PDF页码"),
    current_user: User = Depends(get_current_user),
):
    """
    试题录入预览（印刷体识别）
    
    支持文件格式：
    - 图片：JPG、PNG
    - PDF：多页文档（逐页识别）
    - Word：.docx文档（提取图片或文本）
    
    OCR API类型：
    - structured: 精细结构化切题（推荐，识别题目和选项）
    - paper: 整页识别（获取全部文本）
    """
    start_time = time.time()
    
    filename = file.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    file_data = await file.read()
    
    if ext in ["jpg", "jpeg", "png"]:
        result = await _process_image_questions(file_data, ocr_provider, ocr_api)
    elif ext == "pdf":
        result = await _process_pdf_questions(file_data, ocr_provider, page)
    elif ext in ["docx", "doc"]:
        result = await _process_word_questions(file_data, ocr_provider)
    else:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {ext}，支持: jpg, png, pdf, docx")
    
    result.process_time_ms = int((time.time() - start_time) * 1000)
    return result


async def _process_image_questions(
    image_data: bytes,
    ocr_provider: str,
    ocr_api: str,
) -> OCRPreviewResponse:
    """处理图片OCR识别"""
    adapter = get_ocr_adapter(ocr_provider)
    
    try:
        if ocr_api == "paper":
            result = await adapter.recognize_paper(image_data)
            if result.success:
                questions = []
                for idx, elem in enumerate(result.elements[:30], 1):
                    questions.append(EduQuestionItem(
                        question_number=idx,
                        question_text=elem.get("text", ""),
                        question_type="short_answer",
                        confidence=elem.get("prob", 0.0),
                        bbox=elem.get("bbox"),
                    ))
                cut_result = EduPaperCutResult(success=True, questions=questions, raw_result=result.raw_result)
            else:
                cut_result = EduPaperCutResult(success=False, error_message=result.error_message)
        else:
            cut_result = await adapter.recognize_paper_structured(image_data)
        
        if not cut_result.success:
            return OCRPreviewResponse(
                success=False, file_type="image", ocr_provider=ocr_provider, ocr_api=ocr_api,
                question_count=0, questions=[], error=cut_result.error_message,
            )
        
        questions = []
        total_conf = 0.0
        for q in cut_result.questions:
            questions.append(OCRQuestionPreview(
                number=q.question_number,
                question_text=q.question_text,
                question_type=q.question_type,
                options=q.options,
                answer=q.answer,
                bbox=q.bbox,
                confidence=q.confidence,
                part_number=q.part_number,
                part_title=q.part_title,
                sub_number=q.sub_number,
                sub_questions=[
                    OCRQuestionPreview(
                        number=sq.question_number,
                        question_text=sq.question_text,
                        question_type=sq.question_type,
                        part_number=sq.part_number,
                        part_title=sq.part_title,
                        sub_number=sq.sub_number,
                    )
                    for sq in q.sub_questions
                ] if q.sub_questions else [],
            ))
            total_conf += q.confidence
        
        # 转换层级结构
        parts = []
        for part in cut_result.parts:
            parts.append(OCRPaperPart(
                part_number=part.part_number,
                part_title=part.part_title,
                questions=[
                    OCRQuestionPreview(
                        number=q.question_number,
                        question_text=q.question_text,
                        question_type=q.question_type,
                        options=q.options,
                        answer=q.answer,
                        bbox=q.bbox,
                        confidence=q.confidence,
                        part_number=q.part_number,
                        part_title=q.part_title,
                        sub_number=q.sub_number,
                    )
                    for q in part.questions
                ],
            ))
        
        return OCRPreviewResponse(
            success=True, file_type="image", ocr_provider=ocr_provider, ocr_api=ocr_api,
            question_count=len(questions), questions=questions, parts=parts,
            image_preview=image_to_base64(image_data),
            overall_confidence=total_conf / len(questions) if questions else 0.0,
            raw_result=cut_result.raw_result,
        )
    except Exception as e:
        return OCRPreviewResponse(
            success=False, file_type="image", ocr_provider=ocr_provider, ocr_api=ocr_api,
            question_count=0, questions=[], error=str(e),
        )
    finally:
        await adapter.close()


async def _process_pdf_questions(
    pdf_data: bytes,
    ocr_provider: str,
    page: int,
) -> OCRPreviewResponse:
    """处理PDF OCR识别"""
    try:
        from pdf2image import convert_from_bytes
        
        images = convert_from_bytes(pdf_data, first_page=page, last_page=page)
        if not images:
            return OCRPreviewResponse(
                success=False, file_type="pdf", ocr_provider=ocr_provider, ocr_api="structured",
                question_count=0, questions=[], error="无法解析PDF页面",
            )
        
        img = images[0]
        buffer = BytesIO()
        img.save(buffer, format='PNG')
        image_data = buffer.getvalue()
        
        result = await _process_image_questions(image_data, ocr_provider, "structured")
        result.file_type = "pdf"
        return result
        
    except ImportError:
        return OCRPreviewResponse(
            success=False, file_type="pdf", ocr_provider=ocr_provider, ocr_api="structured",
            question_count=0, questions=[], error="需要安装pdf2image: pip install pdf2image",
        )
    except Exception as e:
        return OCRPreviewResponse(
            success=False, file_type="pdf", ocr_provider=ocr_provider, ocr_api="structured",
            question_count=0, questions=[], error=str(e),
        )


async def _process_word_questions(
    word_data: bytes,
    ocr_provider: str,
) -> OCRPreviewResponse:
    """处理Word文档OCR识别"""
    try:
        from docx import Document
        
        doc = Document(BytesIO(word_data))
        
        # 提取文本
        text_content = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        
        # 提取嵌入图片
        images = []
        for rel in doc.part.rels.values():
            if "image" in rel.reltype:
                images.append(rel.target_part.blob)
        
        if images:
            result = await _process_image_questions(images[0], ocr_provider, "structured")
            result.file_type = "word"
            return result
        
        # 没有图片，返回文本
        questions = []
        for idx, text in enumerate(text_content[:30], 1):
            questions.append(OCRQuestionPreview(
                number=idx, question_text=text, question_type="short_answer",
            ))
        
        return OCRPreviewResponse(
            success=True, file_type="word", ocr_provider=ocr_provider, ocr_api="text_extract",
            question_count=len(questions), questions=questions,
        )
        
    except ImportError:
        return OCRPreviewResponse(
            success=False, file_type="word", ocr_provider=ocr_provider, ocr_api="text_extract",
            question_count=0, questions=[], error="需要安装python-docx: pip install python-docx",
        )
    except Exception as e:
        return OCRPreviewResponse(
            success=False, file_type="word", ocr_provider=ocr_provider, ocr_api="text_extract",
            question_count=0, questions=[], error=str(e),
        )


# ============ 作业批改预览（仅支持图片） ============

@router.post("/answer-preview", response_model=AnswerPreviewResponse)
async def preview_answers(
    file: UploadFile = File(..., description="答题卡图片（JPG/PNG）"),
    ocr_provider: str = Form("aliyun", description="OCR服务商: aliyun/mock"),
    correct_answers: str = Form("[]", description="正确答案JSON数组"),
    current_user: User = Depends(get_current_user),
):
    """
    作业批改预览（手写体+印刷体识别）
    
    仅支持图片格式：JPG、PNG
    
    正确答案格式示例：
    - 选择题：["A", "B", "C", "D", "A"]
    - 判断题：["对", "错", "对"]
    """
    start_time = time.time()
    
    try:
        answers_list = json.loads(correct_answers)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="正确答案格式错误，请提供JSON数组")
    
    filename = file.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    
    if ext not in ["jpg", "jpeg", "png"]:
        raise HTTPException(status_code=400, detail="作业批改仅支持图片格式（JPG/PNG）")
    
    file_data = await file.read()
    adapter = get_ocr_adapter(ocr_provider)
    
    try:
        # 使用结构化切题识别答案
        result = await adapter.recognize_paper_structured(file_data)
        
        if not result.success:
            return AnswerPreviewResponse(
                success=False, ocr_provider=ocr_provider, answer_count=0, answers=[],
                error=result.error_message,
                process_time_ms=int((time.time() - start_time) * 1000),
            )
        
        # 转换并对比答案
        answers = []
        correct_count = 0
        wrong_count = 0
        total_confidence = 0.0
        
        for idx, q in enumerate(result.questions):
            correct_ans = answers_list[idx] if idx < len(answers_list) else ""
            student_ans = q.answer or ""
            
            # 对比答案
            is_correct = None
            if correct_ans and student_ans:
                is_correct = student_ans.strip().upper() == correct_ans.strip().upper()
                if is_correct:
                    correct_count += 1
                else:
                    wrong_count += 1
            
            answers.append(AnswerPreviewItem(
                question_number=q.question_number,
                student_answer=student_ans,
                correct_answer=correct_ans,
                is_correct=is_correct,
                confidence=q.confidence,
                bbox=q.bbox,
                raw_text=q.question_text,
            ))
            total_confidence += q.confidence
        
        total = correct_count + wrong_count
        accuracy = (correct_count / total * 100) if total > 0 else 0.0
        
        return AnswerPreviewResponse(
            success=True,
            ocr_provider=ocr_provider,
            answer_count=len(answers),
            answers=answers,
            overall_confidence=total_confidence / len(answers) if answers else 0.0,
            correct_count=correct_count,
            wrong_count=wrong_count,
            accuracy=round(accuracy, 2),
            image_preview=image_to_base64(file_data),
            raw_result=result.raw_result,
            process_time_ms=int((time.time() - start_time) * 1000),
        )
        
    except Exception as e:
        return AnswerPreviewResponse(
            success=False, ocr_provider=ocr_provider, answer_count=0, answers=[],
            error=str(e), process_time_ms=int((time.time() - start_time) * 1000),
        )
    finally:
        await adapter.close()


# ============ 口算判题预览（仅支持图片） ============

@router.post("/oral-calculation-preview", response_model=OralCalculationResponse)
async def preview_oral_calculation(
    file: UploadFile = File(..., description="口算题图片（JPG/PNG）"),
    ocr_provider: str = Form("aliyun", description="OCR服务商: aliyun/mock"),
    current_user: User = Depends(get_current_user),
):
    """
    口算判题预览（手写体识别）
    
    仅支持图片格式：JPG、PNG
    自动识别口算题并判断对错
    """
    start_time = time.time()
    
    filename = file.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    
    if ext not in ["jpg", "jpeg", "png"]:
        raise HTTPException(status_code=400, detail="口算判题仅支持图片格式（JPG/PNG）")
    
    file_data = await file.read()
    adapter = get_ocr_adapter(ocr_provider)
    
    try:
        result = await adapter.recognize_oral_calculation(file_data)
        
        if not result.success:
            return OralCalculationResponse(
                success=False, ocr_provider=ocr_provider, question_count=0,
                correct_count=0, wrong_count=0, unknown_count=0, answers=[],
                error=result.error_message,
                process_time_ms=int((time.time() - start_time) * 1000),
            )
        
        # 转换结果
        answers = []
        correct_count = 0
        wrong_count = 0
        unknown_count = 0
        
        for ans in result.answers:
            is_correct = ans.answer == "right"
            if ans.answer == "right":
                correct_count += 1
            elif ans.answer == "wrong":
                wrong_count += 1
            else:
                unknown_count += 1
            
            answers.append(OralAnswerItem(
                question_number=ans.question_number,
                title=ans.raw_text,
                result=ans.answer,
                is_correct=is_correct,
                confidence=ans.confidence,
                bbox=ans.bbox,
            ))
        
        total = correct_count + wrong_count
        accuracy = (correct_count / total * 100) if total > 0 else 0.0
        
        return OralCalculationResponse(
            success=True,
            ocr_provider=ocr_provider,
            question_count=len(answers),
            correct_count=correct_count,
            wrong_count=wrong_count,
            unknown_count=unknown_count,
            accuracy=round(accuracy, 2),
            answers=answers,
            image_preview=image_to_base64(file_data),
            raw_result=result.raw_result,
            process_time_ms=int((time.time() - start_time) * 1000),
        )
        
    except Exception as e:
        return OralCalculationResponse(
            success=False, ocr_provider=ocr_provider, question_count=0,
            correct_count=0, wrong_count=0, unknown_count=0, answers=[],
            error=str(e), process_time_ms=int((time.time() - start_time) * 1000),
        )
    finally:
        await adapter.close()


# ============ 公式识别接口（仅支持图片） ============

class FormulaPreviewResponse(BaseModel):
    """公式识别响应"""
    success: bool
    ocr_provider: str
    latex: str  # LaTeX格式公式
    confidence: float = 0.0
    image_preview: Optional[str] = None
    raw_result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    process_time_ms: int = 0


@router.post("/formula-preview", response_model=FormulaPreviewResponse)
async def preview_formula(
    file: UploadFile = File(..., description="公式图片（JPG/PNG）"),
    ocr_provider: str = Form("aliyun", description="OCR服务商: aliyun/mock"),
    current_user: User = Depends(get_current_user),
):
    """
    公式识别预览
    
    仅支持图片格式：JPG、PNG
    识别数学公式并输出LaTeX格式
    
    适用场景：
    - 试题中的数学公式识别
    - 几何题中的公式提取
    """
    start_time = time.time()
    
    filename = file.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    
    if ext not in ["jpg", "jpeg", "png"]:
        raise HTTPException(status_code=400, detail="公式识别仅支持图片格式（JPG/PNG）")
    
    file_data = await file.read()
    adapter = get_ocr_adapter(ocr_provider)
    
    try:
        result = await adapter.recognize_formula(file_data)
        
        if not result.success:
            return FormulaPreviewResponse(
                success=False, ocr_provider=ocr_provider, latex="",
                error=result.error_message,
                process_time_ms=int((time.time() - start_time) * 1000),
            )
        
        return FormulaPreviewResponse(
            success=True,
            ocr_provider=ocr_provider,
            latex=result.text,
            confidence=result.confidence,
            image_preview=image_to_base64(file_data),
            raw_result=result.raw_result,
            process_time_ms=int((time.time() - start_time) * 1000),
        )
        
    except Exception as e:
        return FormulaPreviewResponse(
            success=False, ocr_provider=ocr_provider, latex="",
            error=str(e), process_time_ms=int((time.time() - start_time) * 1000),
        )
    finally:
        await adapter.close()


# ============ 综合识别接口（题目+公式+图形） ============

class ComprehensivePreviewResponse(BaseModel):
    """综合识别响应"""
    success: bool
    file_type: str
    ocr_provider: str
    question_count: int
    questions: List[OCRQuestionPreview]
    # 额外信息
    formula_count: int = 0
    geometry_count: int = 0
    image_region_count: int = 0
    # 图片预览
    image_preview: Optional[str] = None
    overall_confidence: float = 0.0
    raw_result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    process_time_ms: int = 0


@router.post("/comprehensive-preview", response_model=ComprehensivePreviewResponse)
async def preview_comprehensive(
    file: UploadFile = File(..., description="试卷文件（图片/PDF/Word）"),
    ocr_provider: str = Form("aliyun", description="OCR服务商: aliyun/mock"),
    recognize_formulas: bool = Form(True, description="是否识别公式"),
    page: int = Form(1, description="PDF页码"),
    current_user: User = Depends(get_current_user),
):
    """
    综合识别预览（试题+公式+图形）
    
    支持文件格式：
    - 图片：JPG、PNG
    - PDF：多页文档（逐页识别）
    - Word：.docx文档
    
    功能：
    - 识别题目和选项
    - 识别数学公式（输出LaTeX）
    - 识别几何图形区域
    - 识别题目附图区域
    """
    start_time = time.time()
    
    filename = file.filename or ""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    file_data = await file.read()
    
    # 获取基础识别结果
    if ext in ["jpg", "jpeg", "png"]:
        base_result = await _process_image_questions(file_data, ocr_provider, "structured")
        image_data = file_data
    elif ext == "pdf":
        base_result = await _process_pdf_questions(file_data, ocr_provider, page)
        image_data = None
    elif ext in ["docx", "doc"]:
        base_result = await _process_word_questions(file_data, ocr_provider)
        image_data = None
    else:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型: {ext}")
    
    if not base_result.success:
        return ComprehensivePreviewResponse(
            success=False, file_type=ext, ocr_provider=ocr_provider,
            question_count=0, questions=[],
            error=base_result.error,
            process_time_ms=int((time.time() - start_time) * 1000),
        )
    
    # 增强题目信息：添加公式和图形区域
    enhanced_questions = []
    formula_count = 0
    geometry_count = 0
    image_region_count = 0
    
    adapter = get_ocr_adapter(ocr_provider)
    try:
        for q in base_result.questions:
            eq = OCRQuestionPreview(
                number=q.number,
                question_text=q.question_text,
                question_type=q.question_type,
                options=q.options,
                answer=q.answer,
                bbox=q.bbox,
                confidence=q.confidence,
                formulas=[],
                image_regions=[],
                has_geometry=False,
            )
            
            # 检测题干中是否包含公式标记
            if recognize_formulas and _detect_formula_in_text(q.question_text):
                formulas = _extract_formulas_from_raw(base_result.raw_result, q.number)
                eq.formulas = formulas
                formula_count += len(formulas)
            
            # 从原始结果中提取图形区域
            regions = _extract_image_regions_from_raw(base_result.raw_result, q.number)
            eq.image_regions = regions
            image_region_count += len(regions)
            
            # 检测是否为几何题
            if _detect_geometry_question(q.question_text) or any(r.region_type == "geometry" for r in regions):
                eq.has_geometry = True
                eq.question_type = "geometry"
                geometry_count += 1
            
            enhanced_questions.append(eq)
    finally:
        await adapter.close()
    
    return ComprehensivePreviewResponse(
        success=True,
        file_type=base_result.file_type,
        ocr_provider=ocr_provider,
        question_count=len(enhanced_questions),
        questions=enhanced_questions,
        formula_count=formula_count,
        geometry_count=geometry_count,
        image_region_count=image_region_count,
        image_preview=base_result.image_preview,
        overall_confidence=base_result.overall_confidence,
        raw_result=base_result.raw_result,
        process_time_ms=int((time.time() - start_time) * 1000),
    )


def _detect_formula_in_text(text: str) -> bool:
    """检测文本中是否包含公式"""
    formula_indicators = [
        "$",  # LaTeX标记
        "\\frac", "\\sqrt", "\\sum", "\\int", "\\lim",
        "^{", "_{", "\\frac{", "\\left(", "\\right)",
        "²", "³", "√", "∫", "∑", "π", "θ", "α", "β",
    ]
    return any(indicator in text for indicator in formula_indicators)


def _detect_geometry_question(text: str) -> bool:
    """检测是否为几何题"""
    geometry_keywords = [
        "三角形", "矩形", "正方形", "圆", "椭圆", "梯形", "平行四边形",
        "角度", "边长", "面积", "周长", "体积", "表面积",
        "平行", "垂直", "相交", "相切", "对称",
        "AB", "BC", "CD", "DA", "∠", "△", "○", "□",
    ]
    return any(kw in text for kw in geometry_keywords)


def _extract_formulas_from_raw(raw_result: Optional[Dict], question_number: int) -> List[FormulaContent]:
    """从原始结果中提取公式"""
    formulas = []
    if not raw_result:
        return formulas
    
    try:
        data_str = raw_result.get("Data", "{}")
        if isinstance(data_str, str):
            import json as json_module
            data = json_module.loads(data_str)
        else:
            data = data_str
        
        part_info_list = data.get("part_info", [])
        for part_info in part_info_list:
            subject_list = part_info.get("subject_list", [])
            for idx, subject in enumerate(subject_list, 1):
                if idx != question_number:
                    continue
                
                element_list = subject.get("element_list", [])
                for elem in element_list:
                    if elem.get("type") == "formula":
                        latex = elem.get("text", "") or elem.get("latex", "")
                        if latex:
                            pos = elem.get("pos", [])
                            bbox = None
                            if pos and len(pos) >= 4:
                                bbox = {
                                    "x": pos[0].get("x", 0),
                                    "y": pos[0].get("y", 0),
                                    "width": pos[2].get("x", 0) - pos[0].get("x", 0),
                                    "height": pos[2].get("y", 0) - pos[0].get("y", 0),
                                }
                            formulas.append(FormulaContent(
                                latex=latex,
                                bbox=bbox,
                                confidence=elem.get("prob", 0.0),
                            ))
    except Exception:
        pass
    
    return formulas


def _extract_image_regions_from_raw(raw_result: Optional[Dict], question_number: int) -> List[ImageRegion]:
    """从原始结果中提取图片/图形区域"""
    regions = []
    if not raw_result:
        return regions
    
    try:
        data_str = raw_result.get("Data", "{}")
        if isinstance(data_str, str):
            import json as json_module
            data = json_module.loads(data_str)
        else:
            data = data_str
        
        part_info_list = data.get("part_info", [])
        for part_info in part_info_list:
            subject_list = part_info.get("subject_list", [])
            for idx, subject in enumerate(subject_list, 1):
                if idx != question_number:
                    continue
                
                element_list = subject.get("element_list", [])
                for elem in element_list:
                    elem_type = elem.get("type", "")
                    if elem_type in ["figure", "image", "geometry", "graph"]:
                        pos = elem.get("pos", [])
                        if pos and len(pos) >= 4:
                            bbox = {
                                "x": pos[0].get("x", 0),
                                "y": pos[0].get("y", 0),
                                "width": pos[2].get("x", 0) - pos[0].get("x", 0),
                                "height": pos[2].get("y", 0) - pos[0].get("y", 0),
                            }
                            regions.append(ImageRegion(
                                region_type=elem_type,
                                bbox=bbox,
                                description=elem.get("text", ""),
                            ))
    except Exception:
        pass
    
    return regions


# ============ 试题入库接口 ============

class QuestionImportItem(BaseModel):
    """待入库的试题数据"""
    number: int
    question_text: str
    question_type: str  # choice/fill_blank/short_answer/geometry/calculation
    options: List[str] = []
    answer: str = ""
    analysis: str = ""
    subject: str = "数学"
    grade: Optional[int] = None
    difficulty: int = 3
    # 公式
    formulas: List[FormulaContent] = []
    # 图片区域
    image_regions: List[ImageRegion] = []
    has_geometry: bool = False
    # 是否选中入库
    selected: bool = True
    # 层级结构
    part_number: int = 0
    part_title: str = ""
    sub_number: int = 0


class QuestionImportRequest(BaseModel):
    """试题入库请求"""
    questions: List[QuestionImportItem]
    source: str = "ocr"  # 来源


class QuestionImportResult(BaseModel):
    """单个试题入库结果"""
    number: int
    success: bool
    question_id: Optional[str] = None
    error: Optional[str] = None


class QuestionImportResponse(BaseModel):
    """试题入库响应"""
    success: bool
    total: int
    imported: int
    failed: int
    results: List[QuestionImportResult]
    error: Optional[str] = None


@router.post("/import-questions", response_model=QuestionImportResponse)
async def import_questions(
    request: QuestionImportRequest,
    current_user: User = Depends(get_current_user),
):
    """
    将OCR识别的试题入库
    
    接收OCR识别结果，转换为标准题目格式并存入题库
    """
    from sqlalchemy.ext.asyncio import AsyncSession
    from app.core.database import get_db
    from app.models.question import Question
    
    results = []
    imported = 0
    failed = 0
    
    # 获取数据库会话
    async for session in get_db():
        try:
            for item in request.questions:
                if not item.selected:
                    continue
                    
                try:
                    # 构建content字段
                    content = {
                        "text": item.question_text,
                    }
                    
                    # 选择题添加选项
                    if item.question_type == "choice" and item.options:
                        content["options"] = item.options
                    
                    # 几何题添加图形信息
                    if item.has_geometry and item.image_regions:
                        content["image_regions"] = [
                            {
                                "type": r.region_type,
                                "bbox": r.bbox,
                                "description": r.description
                            }
                            for r in item.image_regions
                        ]
                    
                    # 公式信息
                    if item.formulas:
                        content["formulas"] = [
                            {
                                "latex": f.latex,
                                "bbox": f.bbox
                            }
                            for f in item.formulas
                        ]
                    
                    # 构建answer字段
                    answer = {
                        "correct": item.answer,
                        "explanation": item.analysis,
                    }
                    
                    # 创建题目
                    question = Question(
                        subject=item.subject,
                        grade=item.grade,
                        question_type=item.question_type,
                        difficulty=item.difficulty,
                        content=content,
                        answer=answer,
                        analysis=item.analysis,
                        source=request.source,
                        created_by=current_user.id,
                    )
                    session.add(question)
                    await session.flush()
                    
                    results.append(QuestionImportResult(
                        number=item.number,
                        success=True,
                        question_id=question.id,
                    ))
                    imported += 1
                    
                except Exception as e:
                    results.append(QuestionImportResult(
                        number=item.number,
                        success=False,
                        error=str(e),
                    ))
                    failed += 1
            
            # get_db 会自动 commit
            break
            
        except Exception as e:
            # get_db 会自动 rollback
            return QuestionImportResponse(
                success=False,
                total=len(request.questions),
                imported=0,
                failed=len(request.questions),
                results=[],
                error=str(e),
            )
    
    return QuestionImportResponse(
        success=True,
        total=len([q for q in request.questions if q.selected]),
        imported=imported,
        failed=failed,
        results=results,
    )
