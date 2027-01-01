"""
OCR Service Interfaces (Port)
Defines abstract interfaces for OCR recognition
"""
from typing import Protocol, List, Optional, Dict, Any
from dataclasses import dataclass, field
from enum import Enum


class OCRProvider(str, Enum):
    """OCR服务商枚举"""
    ALIYUN = "aliyun"
    BAIDU = "baidu"
    TENCENT = "tencent"
    HEHE = "hehe"
    MOCK = "mock"


class EduOCRApi(str, Enum):
    """阿里云教育场景OCR API枚举"""
    PAPER_OCR = "RecognizeEduPaperOcr"              # 整页试卷识别
    PAPER_CUT = "RecognizeEduPaperCut"              # 试卷切题识别
    QUESTION_OCR = "RecognizeEduQuestionOcr"        # 题目识别
    FORMULA = "RecognizeEduFormula"                 # 数学公式识别
    ORAL_CALCULATION = "RecognizeEduOralCalculation" # 口算判断题
    PAPER_STRUCTURED = "RecognizeEduPaperStructed"  # 精细版结构化切题（注意拼写）


@dataclass
class OCRAnswerItem:
    """单个答案识别结果"""
    question_number: int  # 题号
    answer: str  # 识别出的答案（选择题：A/B/C/D）
    confidence: float = 0.0  # 置信度 0.0-1.0
    raw_text: str = ""  # 原始识别文本
    bbox: Optional[Dict[str, int]] = None  # 边界框坐标


@dataclass
class OCRAnswerResult:
    """答题卡识别结果"""
    success: bool = True
    answers: List[OCRAnswerItem] = field(default_factory=list)
    overall_confidence: float = 0.0
    raw_result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    
    # 图片元信息
    image_width: int = 0
    image_height: int = 0


@dataclass
class OCRResult:
    """通用OCR识别结果"""
    success: bool = True
    text: str = ""  # 识别出的全部文本
    blocks: List[Dict[str, Any]] = field(default_factory=list)  # 文本块
    confidence: float = 0.0
    raw_result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


@dataclass
class EduPaperResult:
    """整页试卷识别结果"""
    success: bool = True
    content: str = ""  # 整页文本内容
    elements: List[Dict[str, Any]] = field(default_factory=list)  # 各元素（含坐标）
    width: int = 0
    height: int = 0
    confidence: float = 0.0
    raw_result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


@dataclass
class EduQuestionItem:
    """单个题目识别结果"""
    question_number: int = 0  # 题号
    question_text: str = ""  # 题干内容
    options: List[str] = field(default_factory=list)  # 选项（选择题）
    answer: str = ""  # 答案（如果有）
    question_type: str = ""  # 题型：choice/fill_blank/short_answer/calculation
    bbox: Optional[Dict[str, int]] = None  # 边界框坐标
    confidence: float = 0.0
    # 层级结构支持
    part_number: int = 0  # 大题编号
    part_title: str = ""  # 大题标题（如"一、计算题"）
    sub_number: int = 0  # 小题编号（在大题内的序号）
    # 子题支持（如计算题中的多个算式）
    sub_questions: List['EduQuestionItem'] = field(default_factory=list)


@dataclass
class EduPaperPart:
    """试卷大题"""
    part_number: int  # 大题编号
    part_title: str  # 大题标题
    questions: List[EduQuestionItem] = field(default_factory=list)  # 小题列表


@dataclass
class EduPaperCutResult:
    """试卷切题识别结果"""
    success: bool = True
    questions: List[EduQuestionItem] = field(default_factory=list)
    # 层级结构
    parts: List[EduPaperPart] = field(default_factory=list)
    raw_result: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None


class IOCRService(Protocol):
    """OCR服务抽象接口 (Port)
    
    定义OCR服务必须实现的方法
    """
    
    @property
    def provider(self) -> OCRProvider:
        """返回服务商标识"""
        ...
    
    async def recognize_answer_sheet(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRAnswerResult:
        """识别答题卡图片
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            OCRAnswerResult: 答题卡识别结果
        """
        ...
    
    async def recognize_text(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRResult:
        """通用文本识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            OCRResult: 文本识别结果
        """
        ...
    
    async def health_check(self) -> bool:
        """健康检查
        
        Returns:
            bool: 服务是否可用
        """
        ...


class IEduOCRService(Protocol):
    """教育场景OCR服务接口
    
    支持阿里云教育场景的全部OCR能力
    """
    
    @property
    def provider(self) -> OCRProvider:
        """返回服务商标识"""
        ...
    
    async def recognize_paper(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduPaperResult:
        """整页试卷识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            EduPaperResult: 整页识别结果
        """
        ...
    
    async def recognize_paper_cut(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduPaperCutResult:
        """试卷切题识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            EduPaperCutResult: 切题识别结果
        """
        ...
    
    async def recognize_question(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduQuestionItem:
        """题目识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            EduQuestionItem: 题目识别结果
        """
        ...
    
    async def recognize_formula(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRResult:
        """数学公式识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            OCRResult: 公式识别结果（LaTeX格式）
        """
        ...
    
    async def recognize_oral_calculation(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> OCRAnswerResult:
        """口算判断题识别
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            OCRAnswerResult: 口算识别结果
        """
        ...
    
    async def recognize_paper_structured(
        self,
        image_data: bytes,
        options: Optional[Dict[str, Any]] = None,
    ) -> EduPaperCutResult:
        """精细版结构化切题
        
        Args:
            image_data: 图片二进制数据
            options: 可选配置参数
            
        Returns:
            EduPaperCutResult: 结构化切题结果
        """
        ...
    
    async def health_check(self) -> bool:
        """健康检查"""
        ...
