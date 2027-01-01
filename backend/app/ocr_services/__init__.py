"""
OCR Service Package for Answer Sheet Recognition
Supports multiple OCR providers with Port-Adapter architecture
"""
from app.ocr_services.interfaces import (
    IOCRService,
    IEduOCRService,
    OCRResult,
    OCRAnswerResult,
    OCRAnswerItem,
    OCRProvider,
    EduOCRApi,
    EduPaperResult,
    EduPaperCutResult,
    EduQuestionItem,
)
from app.ocr_services.aliyun_adapter import AliyunOCRAdapter
from app.ocr_services.mock_adapter import MockOCRAdapter

__all__ = [
    "IOCRService",
    "IEduOCRService",
    "OCRResult",
    "OCRAnswerResult",
    "OCRAnswerItem",
    "OCRProvider",
    "EduOCRApi",
    "EduPaperResult",
    "EduPaperCutResult",
    "EduQuestionItem",
    "AliyunOCRAdapter",
    "MockOCRAdapter",
]
