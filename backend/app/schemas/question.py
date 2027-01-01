"""
Question schemas
"""
from typing import Optional, List, Any
from pydantic import BaseModel, Field, field_validator
import json


# ============ KnowledgePoint Schemas ============

class ChapterSource(BaseModel):
    """知识点所属章节来源"""
    chapter_id: str = Field(..., description="章节ID")
    chapter_code: str = Field(..., description="章节编码")
    chapter_title: str = Field(..., description="章节名称")
    textbook_id: str = Field(..., description="教材ID")
    textbook_name: str = Field(..., description="教材名称")
    is_core: bool = Field(False, description="是否核心知识点")
    order_index: Optional[int] = Field(None, description="在章节中的顺序")


class KnowledgePointBase(BaseModel):
    subject: str = Field(..., description="学科")
    name: str = Field(..., description="知识点名称")
    parent_id: Optional[str] = Field(None, description="父知识点ID")
    grade: Optional[int] = Field(None, description="年级(兼容)")


class KnowledgePointCreate(KnowledgePointBase):
    """创建知识点 - v1.1.0 升级"""
    code: Optional[str] = Field(None, description="知识点编码(如: EN-PU0-G-BE-IS)")
    dimension: Optional[str] = Field(None, description="维度: grammar/vocabulary/topic/phonics/pattern/skill")
    curriculum: Optional[str] = Field(None, description="教材体系: Power Up")
    level: Optional[str] = Field(None, description="级别: PU0/PU1/PU2...")
    stage: Optional[int] = Field(1, description="学习阶段: 1=初学, 2=巩固, 3=拓展")
    unit: Optional[str] = Field(None, description="单元: U1/U2/U3...")
    description: Optional[str] = Field(None, description="描述说明")
    content_items: Optional[List[dict]] = Field(None, description="具体内容项列表")


class KnowledgePointUpdate(BaseModel):
    """更新知识点 - v1.1.0 升级"""
    name: Optional[str] = None
    parent_id: Optional[str] = None
    code: Optional[str] = None
    dimension: Optional[str] = None
    curriculum: Optional[str] = None
    level: Optional[str] = None
    stage: Optional[int] = None
    unit: Optional[str] = None
    description: Optional[str] = None
    content_items: Optional[List[dict]] = Field(None, description="具体内容项列表")


class KnowledgePointResponse(KnowledgePointBase):
    """知识点响应 - v1.1.0 升级"""
    id: str
    code: Optional[str] = None
    dimension: Optional[str] = None
    curriculum: Optional[str] = None
    level: Optional[str] = None
    stage: Optional[int] = 1
    unit: Optional[str] = None
    description: Optional[str] = None
    content_items: Optional[List[dict]] = None
    chapter_sources: Optional[List[ChapterSource]] = Field(None, description="所属章节来源列表")
    created_at: Optional[str] = None
    
    model_config = {"from_attributes": True}
    
    @field_validator('content_items', mode='before')
    @classmethod
    def parse_content_items(cls, v):
        """将content_items从JSON字符串转换为list"""
        if v is None:
            return None
        if isinstance(v, str):
            try:
                return json.loads(v)
            except json.JSONDecodeError:
                return []
        if isinstance(v, list):
            return v
        return []


class KnowledgePointTree(KnowledgePointResponse):
    """知识点树形结构"""
    children: List["KnowledgePointTree"] = []


class KnowledgePointFilter(BaseModel):
    """知识点筛选参数 - v1.1.0 新增"""
    subject: Optional[str] = None
    dimension: Optional[str] = None
    curriculum: Optional[str] = None
    level: Optional[str] = None
    unit: Optional[str] = None
    parent_id: Optional[str] = None
    keyword: Optional[str] = None


# ============ QuestionKnowledgePoint Schemas ============

class QuestionKnowledgePointBase(BaseModel):
    """题目-知识点关联基础"""
    knowledge_point_id: str = Field(..., description="知识点ID")
    is_primary: bool = Field(True, description="是否主知识点")
    weight: int = Field(5, ge=1, le=10, description="考察权重1-10")
    cognitive_level: Optional[str] = Field(None, description="认知层次: remember/understand/apply/analyze/evaluate/create")


class QuestionKnowledgePointCreate(QuestionKnowledgePointBase):
    """创建题目-知识点关联"""
    pass


class QuestionKnowledgePointResponse(QuestionKnowledgePointBase):
    """题目-知识点关联响应"""
    id: str
    knowledge_point: Optional[KnowledgePointResponse] = None
    created_at: str
    
    model_config = {"from_attributes": True}


# ============ Question Schemas ============

class QuestionContent(BaseModel):
    """题目内容结构"""
    text: str = Field(..., description="题干文本")
    options: Optional[List[str] | dict[str, str]] = Field(None, description="选项(选择题)")
    word_bank: Optional[List[str]] = None
    micro_skill: Optional[str] = None
    tested_rule: Optional[str] = None
    task_type: Optional[str] = None
    family_id: Optional[str] = None
    blueprint_id: Optional[str] = None
    distractor_diagnostics: Optional[dict] = None
    images: Optional[List[str]] = Field(None, description="图片URL列表")


class QuestionAnswer(BaseModel):
    """答案结构"""
    correct: Any = Field(..., description="正确答案")
    explanation: Optional[str] = Field(None, description="答案说明")


class QuestionBase(BaseModel):
    subject: str = Field(..., description="学科")
    grade: Optional[int] = Field(None, description="年级")
    question_type: str = Field(..., description="题型: choice/fill_blank/short_answer/essay")
    difficulty: int = Field(3, ge=1, le=5, description="难度1-5")
    content: QuestionContent = Field(..., description="题目内容")
    answer: QuestionAnswer = Field(..., description="答案")
    analysis: Optional[str] = Field(None, description="解析")


class QuestionCreate(QuestionBase):
    """创建题目 - v1.1.0 升级支持主辅知识点"""
    knowledge_point_ids: Optional[List[str]] = Field(None, description="关联知识点ID列表(兼容旧接口)")
    knowledge_points: Optional[List[QuestionKnowledgePointCreate]] = Field(None, description="知识点关联列表(新接口,支持主辅和权重)")


class QuestionUpdate(BaseModel):
    """更新题目 - v1.1.0 升级支持主辅知识点"""
    subject: Optional[str] = None
    grade: Optional[int] = None
    question_type: Optional[str] = None
    difficulty: Optional[int] = Field(None, ge=1, le=5)
    content: Optional[QuestionContent] = None
    answer: Optional[QuestionAnswer] = None
    analysis: Optional[str] = None
    knowledge_point_ids: Optional[List[str]] = Field(None, description="关联知识点ID列表(兼容旧接口)")
    knowledge_points: Optional[List[QuestionKnowledgePointCreate]] = Field(None, description="知识点关联列表(新接口)")


class QuestionBrief(BaseModel):
    """题目简要信息"""
    id: str
    subject: str
    grade: Optional[int]
    question_type: str
    difficulty: int
    content_text: str = Field(..., description="题干文本(截取)")
    created_at: str
    
    model_config = {"from_attributes": True}


class QuestionResponse(QuestionBase):
    """题目响应 - v1.1.0 升级"""
    id: str
    source: str
    status: Optional[str] = "active"
    created_by: str
    created_at: str
    updated_at: str
    knowledge_points: List[KnowledgePointResponse] = []  # 兼容旧字段
    question_knowledge_points: List[QuestionKnowledgePointResponse] = []  # 新字段
    
    model_config = {"from_attributes": True}


class QuestionListResponse(BaseModel):
    items: List[QuestionResponse]
    total: int
    page: int
    page_size: int
    pages: int


class QuestionListParams(BaseModel):
    """题目查询参数"""
    page: int = 1
    page_size: int = 10
    subject: Optional[str] = None
    grade: Optional[int] = None
    question_type: Optional[str] = None
    difficulty: Optional[int] = None
    knowledge_point_id: Optional[str] = None
    keyword: Optional[str] = None


# ============ Question Import Schemas ============

class ParsedQuestion(BaseModel):
    """解析后的题目"""
    question_type: str = Field(..., description="题型")
    content: dict = Field(..., description="题目内容")
    answer: dict = Field(..., description="答案")
    analysis: Optional[str] = Field(None, description="解析")


class QuestionImportPreviewResponse(BaseModel):
    """导入预览响应"""
    questions: List[ParsedQuestion] = Field(default_factory=list, description="解析的题目列表")
    total: int = Field(..., description="解析题目总数")
    extracted_text: str = Field(..., description="提取的文本内容")


class QuestionImportError(BaseModel):
    """导入错误"""
    index: int = Field(..., description="题目索引")
    content: str = Field(..., description="题目内容摘要")
    error: str = Field(..., description="错误信息")


class QuestionImportResponse(BaseModel):
    """导入响应"""
    success: int = Field(..., description="成功导入数量")
    failed: int = Field(..., description="失败数量")
    questions: List[QuestionResponse] = Field(default_factory=list, description="成功导入的题目")
    errors: List[QuestionImportError] = Field(default_factory=list, description="导入错误列表")


# ============ JSON Import Schemas ============

class QuestionJsonItem(BaseModel):
    """单个试题JSON格式"""
    question_type: str = Field(..., description="题型: choice/fill_blank/judgment/short_answer")
    question_text: str = Field(..., description="题干内容")
    options: Optional[List[str]] = Field(None, description="选项列表(选择题)")
    correct_answer: Any = Field(..., description="正确答案")
    explanation: Optional[str] = Field(None, description="答案解析")
    knowledge_tags: Optional[List[str]] = Field(None, description="知识点标签")
    difficulty: int = Field(2, ge=1, le=5, description="难度1-5")
    source: Optional[str] = Field(None, description="题目来源")
    knowledge_point_id: Optional[str] = None
    knowledge_point_ids: Optional[List[str]] = None
    blueprint_id: Optional[str] = None
    micro_skill: Optional[str] = None
    tested_rule: Optional[str] = None
    task_type: Optional[str] = None
    family_id: Optional[str] = None
    distractor_diagnostics: Optional[dict] = None
    word_bank: Optional[List[str]] = None
    estimated_time: Optional[int] = Field(None, description="预计答题时间(分钟)")
    scoring_points: Optional[List[dict]] = Field(None, description="评分点(简答题)")


class QuestionJsonImport(BaseModel):
    """试题JSON导入请求"""
    @field_validator('subject', mode='before')
    @classmethod
    def normalize_subject(cls, value):
        value = {'英语': 'EN', '语文': 'ZH', '数学': 'MA'}.get(str(value).strip(), str(value).strip())
        if value not in {'EN', 'ZH', 'MA'}:
            raise ValueError('学科须为 EN/ZH/MA')
        return value

    subject: str = Field(..., description="学科")
    grade: Optional[int] = Field(None, description="年级")
    questions: List[QuestionJsonItem] = Field(..., description="试题列表")


class QuestionJsonValidateResult(BaseModel):
    """JSON校验结果"""
    is_valid: bool = Field(..., description="是否有效")
    message: str = Field(..., description="校验结果消息")
    total_count: int = Field(0, description="总题数")
    valid_count: int = Field(0, description="有效题数")
    errors: List[dict] = Field(default_factory=list, description="错误详情")
    questions: List[dict] = Field(default_factory=list, description="解析后的题目列表")


class QuestionJsonImportResult(BaseModel):
    """JSON导入结果"""
    success: int = Field(0, description="成功导入数量")
    failed: int = Field(0, description="失败数量")
    message: str = Field("", description="结果消息")
    questions: List[QuestionResponse] = Field(default_factory=list, description="成功导入的题目")
    errors: List[dict] = Field(default_factory=list, description="失败详情")
