"""
Mock OCR Adapter
For testing without actual OCR service
"""
import random
from typing import Optional, Dict, Any, List

from app.ocr_services.interfaces import (
    IOCRService,
    IEduOCRService,
    OCRResult,
    OCRAnswerResult,
    OCRAnswerItem,
    OCRProvider,
    EduPaperResult,
    EduPaperCutResult,
    EduQuestionItem,
)


class MockOCRAdapter(IOCRService, IEduOCRService):
    """模拟OCR适配器（用于测试）
    
    不调用实际OCR服务，返回模拟数据
    """
    
    def __init__(
        self,
        default_confidence: float = 0.85,
        error_rate: float = 0.0,
    ):
        """初始化模拟适配器
        
        Args:
            default_confidence: 默认置信度
            error_rate: 错误率（0.0-1.0），用于测试错误处理
        """
        self._default_confidence = default_confidence
        self._error_rate = error_rate
    
    @property
    def provider(self) -> OCRProvider:
        """返回服务商标识"""
        return OCRProvider.MOCK
    
    async def recognize_answer_sheet(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRAnswerResult:
        """模拟识别答题卡"""
        if random.random() < self._error_rate:
            return OCRAnswerResult(
                success=False,
                error_message="Mock OCR error: simulated failure",
            )
        
        question_count = 10
        specified_answers = None
        
        if options:
            question_count = options.get("question_count", 10)
            specified_answers = options.get("answers")
        
        answers: List[OCRAnswerItem] = []
        choices = ["A", "B", "C", "D"]
        
        for i in range(1, question_count + 1):
            if specified_answers and i <= len(specified_answers):
                answer = specified_answers[i - 1]
            else:
                answer = random.choice(choices)
            
            answers.append(OCRAnswerItem(
                question_number=i,
                answer=answer,
                confidence=self._default_confidence + random.uniform(-0.1, 0.1),
                raw_text=f"第{i}题选择{answer}",
                bbox={
                    "x": random.randint(100, 500),
                    "y": random.randint(100, 800),
                    "width": random.randint(50, 100),
                    "height": random.randint(30, 50),
                },
            ))
        
        return OCRAnswerResult(
            success=True,
            answers=answers,
            overall_confidence=self._default_confidence,
            raw_result={"mock": True, "provider": "mock"},
            image_width=1000,
            image_height=1500,
        )
    
    async def recognize_text(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRResult:
        """模拟文本识别"""
        if random.random() < self._error_rate:
            return OCRResult(
                success=False,
                error_message="Mock OCR error: simulated failure",
            )
        
        return OCRResult(
            success=True,
            text="这是模拟识别的文本内容。\n第二行文本。\n第三行文本。",
            blocks=[
                {"text": "这是模拟识别的文本内容。", "confidence": 0.9},
                {"text": "第二行文本。", "confidence": 0.85},
                {"text": "第三行文本。", "confidence": 0.88},
            ],
            confidence=self._default_confidence,
            raw_result={"mock": True},
        )
    
    # ==================== 教育场景OCR接口 ====================
    
    async def recognize_paper(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduPaperResult:
        """模拟整页试卷识别"""
        if random.random() < self._error_rate:
            return EduPaperResult(
                success=False,
                error_message="Mock OCR error: simulated failure",
            )
        
        elements = [
            {"text": "一、选择题（每题5分）", "prob": 0.95},
            {"text": "1. 下列哪个是质数？", "prob": 0.92},
            {"text": "A. 4  B. 6  C. 7  D. 8", "prob": 0.88},
            {"text": "2. 计算：2+3×4=?", "prob": 0.90},
            {"text": "A. 20  B. 14  C. 12  D. 9", "prob": 0.85},
            {"text": "二、填空题", "prob": 0.93},
            {"text": "3. 圆的面积公式是______。", "prob": 0.87},
            {"text": "4. 三角形内角和是______度。", "prob": 0.91},
        ]
        
        return EduPaperResult(
            success=True,
            content="\n".join(e["text"] for e in elements),
            elements=elements,
            width=1000,
            height=1500,
            confidence=self._default_confidence,
            raw_result={"mock": True, "provider": "mock"},
        )
    
    async def recognize_paper_cut(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduPaperCutResult:
        """模拟试卷切题识别"""
        return await self.recognize_paper_structured(image_data, options)
    
    async def recognize_question(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduQuestionItem:
        """模拟题目识别"""
        return EduQuestionItem(
            question_number=1,
            question_text="模拟识别的题目内容：下列哪个是质数？",
            options=["A. 4", "B. 6", "C. 7", "D. 8"],
            answer="",
            question_type="choice",
            confidence=self._default_confidence,
        )
    
    async def recognize_formula(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRResult:
        """模拟公式识别"""
        if random.random() < self._error_rate:
            return OCRResult(
                success=False,
                error_message="Mock OCR error: simulated failure",
            )
        
        # 返回模拟的LaTeX公式
        formulas = [
            r"\frac{a}{b}",
            r"\sqrt{x^2 + y^2}",
            r"\int_{0}^{1} x^2 dx",
            r"\sum_{i=1}^{n} i = \frac{n(n+1)}{2}",
            r"x = \frac{-b \pm \sqrt{b^2-4ac}}{2a}",
        ]
        
        return OCRResult(
            success=True,
            text=random.choice(formulas),
            confidence=self._default_confidence,
            raw_result={"mock": True, "provider": "mock"},
        )
    
    async def recognize_oral_calculation(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRAnswerResult:
        """模拟口算判题识别"""
        if random.random() < self._error_rate:
            return OCRAnswerResult(
                success=False,
                error_message="Mock OCR error: simulated failure",
            )
        
        # 模拟口算题
        oral_questions = [
            ("12 + 8 = 20", "right"),
            ("25 - 13 = 12", "right"),
            ("6 × 7 = 42", "right"),
            ("45 ÷ 9 = 5", "right"),
            ("15 + 25 = 35", "wrong"),  # 错误示例
            ("100 - 37 = 63", "right"),
            ("8 × 9 = 72", "right"),
            ("56 ÷ 8 = 7", "right"),
        ]
        
        answers = []
        for i, (title, result) in enumerate(oral_questions, 1):
            answers.append(OCRAnswerItem(
                question_number=i,
                answer=result,
                confidence=self._default_confidence + random.uniform(-0.05, 0.05),
                raw_text=title,
                bbox={
                    "x": random.randint(50, 200),
                    "y": 100 + (i - 1) * 80,
                    "width": random.randint(200, 300),
                    "height": 50,
                },
            ))
        
        return OCRAnswerResult(
            success=True,
            answers=answers,
            overall_confidence=self._default_confidence,
            raw_result={"mock": True, "provider": "mock"},
            image_width=800,
            image_height=1000,
        )
    
    async def recognize_paper_structured(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduPaperCutResult:
        """模拟精细版结构化切题"""
        if random.random() < self._error_rate:
            return EduPaperCutResult(
                success=False,
                error_message="Mock OCR error: simulated failure",
            )
        
        # 模拟各种类型的题目
        questions = [
            EduQuestionItem(
                question_number=1,
                question_text="下列哪个是质数？",
                options=["A. 4", "B. 6", "C. 7", "D. 8"],
                answer="C",
                question_type="choice",
                confidence=0.92,
                bbox={"x": 50, "y": 100, "width": 400, "height": 80},
            ),
            EduQuestionItem(
                question_number=2,
                question_text="计算：$2+3\\times4=$______。",
                options=[],
                answer="14",
                question_type="fill_blank",
                confidence=0.88,
                bbox={"x": 50, "y": 200, "width": 400, "height": 60},
            ),
            EduQuestionItem(
                question_number=3,
                question_text="如图，在△ABC中，∠A=60°，∠B=50°，则∠C=______度。",
                options=[],
                answer="70",
                question_type="geometry",
                confidence=0.85,
                bbox={"x": 50, "y": 300, "width": 450, "height": 150},
            ),
            EduQuestionItem(
                question_number=4,
                question_text="求圆的面积公式：$S=\\pi r^2$，当$r=3$时，$S=$______。",
                options=[],
                answer="9π",
                question_type="fill_blank",
                confidence=0.90,
                bbox={"x": 50, "y": 480, "width": 400, "height": 60},
            ),
            EduQuestionItem(
                question_number=5,
                question_text="解方程：$x^2 - 5x + 6 = 0$",
                options=["A. x=2或x=3", "B. x=1或x=6", "C. x=-2或x=-3", "D. x=2或x=-3"],
                answer="A",
                question_type="choice",
                confidence=0.87,
                bbox={"x": 50, "y": 560, "width": 450, "height": 100},
            ),
        ]
        
        return EduPaperCutResult(
            success=True,
            questions=questions,
            raw_result={"mock": True, "provider": "mock"},
        )
    
    async def health_check(self) -> bool:
        """健康检查（总是返回True）"""
        return True
    
    async def close(self):
        """关闭连接（Mock无需操作）"""
        pass
