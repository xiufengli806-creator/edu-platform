"""
Knowledge Explanation schemas - 知识讲解模块
"""
from typing import Optional, List
from pydantic import BaseModel, Field
from datetime import datetime


# ============ Section Schemas ============

class SectionItem(BaseModel):
    """分段内容项"""
    title: str = Field(..., description="段落标题")
    content: str = Field(..., description="段落内容")
    type: str = Field("text", description="类型: text/image/formula/table/tips")


class ExampleItem(BaseModel):
    """例句/示例项"""
    text: str = Field(..., description="例句文本")
    image: Optional[str] = Field(None, description="配图URL")
    note: Optional[str] = Field(None, description="注释说明")
    type: Optional[str] = Field(None, description="类型: positive/negative")


class KeyPointItem(BaseModel):
    """要点项（title 可选：语文等批次只有 content，前端已按 content 兜底渲染）"""
    title: Optional[str] = Field(None, description="要点标题")
    content: str = Field(..., description="要点内容")
    importance: Optional[str] = Field(None, description="重要性: 高/中/低")


class CommonMistakeItem(BaseModel):
    """常见错误项"""
    mistake: str = Field(..., description="错误描述")
    correction: str = Field(..., description="正确做法")
    explanation: Optional[str] = Field(None, description="错误原因分析")


class ExamAnalysisItem(BaseModel):
    """考点分析项"""
    name: str = Field(..., description="考点名称")
    description: Optional[str] = Field(None, description="考点描述")
    frequency: Optional[str] = Field(None, description="考查频率: 高频/中频/低频")
    question_types: Optional[List[str]] = Field(None, description="常见题型")
    tips: Optional[str] = Field(None, description="答题技巧")


class TeachingTipItem(BaseModel):
    """教学建议项"""
    scenario: str = Field(..., description="教学场景")
    suggestion: str = Field(..., description="教学建议")


class PrerequisiteItem(BaseModel):
    """前置知识项"""
    name: str = Field(..., description="知识点名称")
    description: Optional[str] = Field(None, description="知识点描述")
    level: Optional[str] = Field(None, description="掌握程度要求")


class ExtensionItem(BaseModel):
    """拓展内容项"""
    title: str = Field(..., description="拓展标题")
    content: str = Field(..., description="拓展内容")
    type: Optional[str] = Field(None, description="拓展类型")


class LearningObjectiveItem(BaseModel):
    """学习目标项"""
    objective: str = Field(..., description="学习目标")
    bloom_level: Optional[str] = Field(None, description="布鲁姆认知层级")


# ============ Explanation Schemas ============

class ExplanationBase(BaseModel):
    """讲解基础字段"""
    title: Optional[str] = Field(None, description="讲解标题（默认用知识点名称）")
    summary: Optional[str] = Field(None, description="概要说明（100字内）")
    content: Optional[str] = Field(None, description="详细讲解内容（富文本/Markdown）")
    examples: Optional[List[ExampleItem]] = Field(None, description="例句/示例")
    key_points: Optional[List[KeyPointItem]] = Field(None, description="要点总结")
    sections: Optional[List[SectionItem]] = Field(None, description="分段内容")
    # 扩展字段
    common_mistakes: Optional[List[CommonMistakeItem]] = Field(None, description="常见错误")
    exam_analysis: Optional[List[ExamAnalysisItem]] = Field(None, description="考点分析")
    teaching_tips: Optional[List[TeachingTipItem]] = Field(None, description="教学建议")
    prerequisites: Optional[List[PrerequisiteItem]] = Field(None, description="前置知识")
    extensions: Optional[List[ExtensionItem]] = Field(None, description="拓展内容")
    difficulty_level: Optional[str] = Field("基础", description="难度级别: 基础/进阶/拓展")
    learning_objectives: Optional[List[LearningObjectiveItem]] = Field(None, description="学习目标")
    estimated_time: int = Field(5, ge=1, le=60, description="预计学习时长（分钟）")


class ExplanationCreate(ExplanationBase):
    """创建讲解"""
    knowledge_point_id: str = Field(..., description="关联知识点ID")
    ai_generated: bool = Field(False, description="是否AI生成")


class ExplanationUpdate(BaseModel):
    """更新讲解"""
    title: Optional[str] = None
    summary: Optional[str] = None
    content: Optional[str] = None
    examples: Optional[List[ExampleItem]] = None
    key_points: Optional[List[KeyPointItem]] = None
    sections: Optional[List[SectionItem]] = None
    common_mistakes: Optional[List[CommonMistakeItem]] = None
    exam_analysis: Optional[List[ExamAnalysisItem]] = None
    teaching_tips: Optional[List[TeachingTipItem]] = None
    prerequisites: Optional[List[PrerequisiteItem]] = None
    extensions: Optional[List[ExtensionItem]] = None
    difficulty_level: Optional[str] = None
    learning_objectives: Optional[List[LearningObjectiveItem]] = None
    estimated_time: Optional[int] = Field(None, ge=1, le=60)


class KnowledgePointBrief(BaseModel):
    """知识点简要信息（用于响应）"""
    id: str
    name: str
    code: Optional[str] = None
    subject: str
    dimension: Optional[str] = None
    curriculum: Optional[str] = None
    level: Optional[str] = None
    unit: Optional[str] = None
    
    model_config = {"from_attributes": True}


class ExplanationResponse(ExplanationBase):
    """讲解响应"""
    id: str
    knowledge_point_id: str
    knowledge_point: Optional[KnowledgePointBrief] = None
    view_count: int = 0
    question_count: int = 0
    ai_generated: bool = False
    created_by: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    model_config = {"from_attributes": True}


class ExplanationListResponse(BaseModel):
    """讲解列表响应"""
    items: List[ExplanationResponse]
    total: int
    page: int
    page_size: int
    pages: int


class ExplanationFilter(BaseModel):
    """讲解筛选参数"""
    subject: Optional[str] = None
    dimension: Optional[str] = None
    curriculum: Optional[str] = None
    level: Optional[str] = None
    knowledge_point_id: Optional[str] = None
    keyword: Optional[str] = None
    has_content: Optional[bool] = None  # 是否有内容


# ============ Learning Record Schemas ============

class LearningRecordUpdate(BaseModel):
    """更新学习记录"""
    progress: int = Field(..., ge=0, le=100, description="进度百分比")
    time_spent: int = Field(0, ge=0, description="本次学习时长（秒）")
    last_position: Optional[int] = Field(None, description="最后阅读位置")


class LearningRecordResponse(BaseModel):
    """学习记录响应"""
    id: str
    user_id: str
    explanation_id: str
    progress: int = 0
    time_spent: int = 0
    last_position: int = 0
    status: str = "not_started"
    completed_at: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    
    model_config = {"from_attributes": True}


class LearningProgressStats(BaseModel):
    """学习进度统计"""
    total_explanations: int = Field(..., description="总讲解数")
    completed_count: int = Field(0, description="已完成数")
    learning_count: int = Field(0, description="学习中数")
    not_started_count: int = Field(0, description="未开始数")
    total_time_spent: int = Field(0, description="总学习时长（秒）")
    completion_rate: float = Field(0.0, description="完成率")


# ============ AI Generation Schemas ============

class AIGenerateRequest(BaseModel):
    """AI生成请求"""
    knowledge_point_id: str = Field(..., description="知识点ID")
    additional_context: Optional[str] = Field(None, description="额外上下文（如关联试题内容）")


class AIGenerateResponse(BaseModel):
    """AI生成响应"""
    title: str
    summary: str
    sections: List[SectionItem]
    examples: List[ExampleItem]
    key_points: List[KeyPointItem]
    estimated_time: int
