"""
知识点导入API
支持：提示词模板管理、JSON校验导入、知识点批量导入
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_
from typing import List, Optional
from pydantic import BaseModel, Field
from datetime import datetime
import json
import uuid

from app.core.deps import get_db, get_current_user
from app.models.user import User
from app.models.knowledge_point import KnowledgePoint
from app.models.textbook import Textbook, Chapter, ExamPoint, ChapterKnowledgePoint, PromptTemplate

router = APIRouter(prefix="/knowledge-import", tags=["知识点导入"])


# ============ Schemas ============

class TextbookInfo(BaseModel):
    name: str
    publisher: Optional[str] = None
    subject: str
    grade: Optional[int] = None
    semester: Optional[str] = None
    level: Optional[str] = None  # 级别覆盖（如 PU0/PU1，不填则由年级+学期自动生成）


class ExamPointData(BaseModel):
    name: str
    description: Optional[str] = None
    question_types: Optional[List[str]] = None
    frequency: Optional[int] = 3


class ExplanationData(BaseModel):
    """知识点讲解内容"""
    summary: Optional[str] = None
    content: Optional[str] = None
    key_points: Optional[List[dict]] = None
    examples: Optional[List[dict]] = None
    common_mistakes: Optional[List[dict]] = None
    exam_analysis: Optional[List[dict]] = None
    teaching_tips: Optional[List[dict]] = None
    prerequisites: Optional[List[dict]] = None
    extensions: Optional[List[dict]] = None
    difficulty_level: Optional[str] = "基础"
    learning_objectives: Optional[List[dict]] = None
    estimated_time: Optional[int] = 5


class KnowledgePointData(BaseModel):
    code: Optional[str] = None
    name: str
    category: Optional[str] = None
    difficulty: Optional[int] = 3
    description: Optional[str] = None
    keywords: Optional[List[str]] = None
    is_core: Optional[bool] = False
    content_items: Optional[List[dict]] = None  # 具体内容项列表
    exam_points: Optional[List[ExamPointData]] = None
    explanation: Optional[ExplanationData] = None  # 讲解内容
    fun_questions: Optional[List[dict]] = None  # 趣味题目（低幼版四大名著等）


class ChapterData(BaseModel):
    chapter_code: str
    title: str
    parent_code: Optional[str] = None
    level: Optional[int] = 1
    order_index: Optional[int] = 1
    knowledge_points: Optional[List[KnowledgePointData]] = None


class ImportData(BaseModel):
    textbook: TextbookInfo
    chapters: List[ChapterData]


class ValidationResult(BaseModel):
    is_valid: bool
    message: str
    stats: dict
    warnings: List[str] = []
    errors: List[str] = []


class ImportResult(BaseModel):
    success: bool
    message: str
    textbook_id: Optional[str] = None
    chapter_count: int = 0
    knowledge_point_count: int = 0
    exam_point_count: int = 0
    details: dict = {}


class PromptTemplateCreate(BaseModel):
    name: str
    category: str
    description: Optional[str] = None
    prompt_content: str
    output_format: Optional[str] = None
    is_default: Optional[bool] = False


class PromptTemplateResponse(BaseModel):
    id: str
    name: str
    category: str
    description: Optional[str]
    prompt_content: str
    output_format: Optional[str]
    use_count: int
    is_default: bool
    created_at: str

    class Config:
        from_attributes = True


# ============ 提示词模板管理 ============

@router.get("/prompt-templates", response_model=List[PromptTemplateResponse])
async def list_prompt_templates(
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取提示词模板列表"""
    query = select(PromptTemplate).where(PromptTemplate.status == 'active')
    if category:
        query = query.where(PromptTemplate.category == category)
    query = query.order_by(PromptTemplate.is_default.desc(), PromptTemplate.created_at.desc())
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/prompt-templates", response_model=PromptTemplateResponse)
async def create_prompt_template(
    data: PromptTemplateCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """创建提示词模板"""
    template = PromptTemplate(
        name=data.name,
        category=data.category,
        description=data.description,
        prompt_content=data.prompt_content,
        output_format=data.output_format,
        is_default=data.is_default,
        created_by=current_user.id
    )
    
    # 如果设为默认，取消其他同类型的默认
    if data.is_default:
        result = await db.execute(
            select(PromptTemplate).where(
                PromptTemplate.category == data.category,
                PromptTemplate.is_default == True
            )
        )
        for t in result.scalars().all():
            t.is_default = False
    
    db.add(template)
    await db.commit()
    await db.refresh(template)
    return template


@router.get("/prompt-templates/{template_id}", response_model=PromptTemplateResponse)
async def get_prompt_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取提示词模板详情"""
    result = await db.execute(
        select(PromptTemplate).where(PromptTemplate.id == template_id)
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")
    
    # 更新使用统计
    template.use_count += 1
    template.last_used_at = datetime.utcnow().isoformat()
    await db.commit()
    
    return template


@router.delete("/prompt-templates/{template_id}")
async def delete_prompt_template(
    template_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除提示词模板"""
    result = await db.execute(
        select(PromptTemplate).where(PromptTemplate.id == template_id)
    )
    template = result.scalar_one_or_none()
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")
    
    template.status = 'deleted'
    await db.commit()
    return {"message": "删除成功"}


# ============ JSON校验 ============

@router.post("/validate", response_model=ValidationResult)
async def validate_import_data(
    data: ImportData,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """校验导入数据"""
    errors = []
    warnings = []
    stats = {
        "chapter_count": len(data.chapters),
        "knowledge_point_count": 0,
        "exam_point_count": 0,
        "duplicate_codes": [],
        "existing_codes": []
    }
    
    # 校验教材信息
    if not data.textbook.name:
        errors.append("教材名称不能为空")
    if not data.textbook.subject:
        errors.append("学科不能为空")
    
    # 收集所有知识点编码
    kp_codes = set()
    
    for chapter in data.chapters:
        if not chapter.chapter_code:
            errors.append(f"章节 '{chapter.title}' 缺少章节编码")
        
        if chapter.knowledge_points:
            stats["knowledge_point_count"] += len(chapter.knowledge_points)
            
            for kp in chapter.knowledge_points:
                if kp.code:
                    # 检查编码重复
                    if kp.code in kp_codes:
                        errors.append(f"知识点编码重复: {kp.code}")
                    kp_codes.add(kp.code)
                    
                    # 检查数据库中是否已存在
                    result = await db.execute(
                        select(KnowledgePoint).where(KnowledgePoint.code == kp.code)
                    )
                    existing = result.scalar_one_or_none()
                    if existing:
                        stats["existing_codes"].append({
                            "code": kp.code,
                            "name": existing.name
                        })
                
                # 统计考点
                if kp.exam_points:
                    stats["exam_point_count"] += len(kp.exam_points)
    
    # 判断校验结果
    is_valid = len(errors) == 0
    
    if stats["existing_codes"]:
        warnings.append(f"发现 {len(stats['existing_codes'])} 个知识点编码已存在，导入时将更新")
    
    message = "校验通过" if is_valid else f"校验失败，发现 {len(errors)} 个错误"
    
    return ValidationResult(
        is_valid=is_valid,
        message=message,
        stats=stats,
        warnings=warnings,
        errors=errors
    )


# ============ 重复知识点检测 ============

class DuplicateCheckResult(BaseModel):
    """重复检测结果"""
    has_duplicates: bool
    duplicates: List[dict] = []  # [{kp1, kp2, similarity, reason}]
    suggestions: List[str] = []  # 合并建议


@router.post("/check-duplicates", response_model=DuplicateCheckResult)
async def check_duplicate_knowledge_points(
    data: ImportData,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """检测导入数据中的重复知识点
    
    检测逻辑：
    1. 同教材+同单元+同维度的知识点
    2. 名称相似度高的知识点
    3. 数据库中已存在的相似知识点
    """
    duplicates = []
    suggestions = []
    
    # 收集所有待导入的知识点
    all_kps = []
    for chapter in data.chapters:
        if chapter.knowledge_points:
            for kp in chapter.knowledge_points:
                all_kps.append({
                    "name": kp.name,
                    "code": kp.code,
                    "category": kp.category,
                    "curriculum": None,  # 从教材继承
                    "level": None,  # 从教材继承
                    "chapter_title": chapter.title,
                })
    
    # 1. 检测导入数据内部的重复
    for i, kp1 in enumerate(all_kps):
        for j, kp2 in enumerate(all_kps):
            if i >= j:
                continue
            
            similarity = _calculate_similarity(kp1["name"], kp2["name"])
            if similarity > 0.7:  # 70%相似度阈值
                duplicates.append({
                    "kp1": {"name": kp1["name"], "code": kp1["code"], "chapter": kp1["chapter_title"]},
                    "kp2": {"name": kp2["name"], "code": kp2["code"], "chapter": kp2["chapter_title"]},
                    "similarity": round(similarity, 2),
                    "reason": "名称高度相似"
                })
    
    # 2. 检测与数据库已有知识点的重复
    for kp in all_kps:
        if kp["code"]:
            # 按编码查询
            existing = await db.execute(
                select(KnowledgePoint).where(KnowledgePoint.code == kp["code"])
            )
            existing_kp = existing.scalar_one_or_none()
            if existing_kp:
                duplicates.append({
                    "kp1": {"name": kp["name"], "code": kp["code"], "chapter": kp["chapter_title"]},
                    "kp2": {"name": existing_kp.name, "code": existing_kp.code, "id": existing_kp.id},
                    "similarity": 1.0,
                    "reason": "编码已存在，导入时将更新"
                })
        
        # 按名称模糊匹配
        existing_by_name = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.name.ilike(f"%{kp['name'][:10]}%"))
        )
        existing_kps = existing_by_name.scalars().all()
        for existing in existing_kps:
            similarity = _calculate_similarity(kp["name"], existing.name)
            if similarity > 0.6:  # 60%相似度
                duplicates.append({
                    "kp1": {"name": kp["name"], "code": kp["code"], "chapter": kp["chapter_title"]},
                    "kp2": {"name": existing.name, "code": existing.code, "id": existing.id},
                    "similarity": round(similarity, 2),
                    "reason": "与已有知识点相似"
                })
    
    # 生成合并建议
    if duplicates:
        seen_pairs = set()
        for dup in duplicates:
            pair_key = tuple(sorted([dup["kp1"].get("name", ""), dup["kp2"].get("name", "")]))
            if pair_key not in seen_pairs:
                seen_pairs.add(pair_key)
                suggestions.append(
                    f'建议合并: "{dup["kp1"].get("name", "")}" 和 "{dup["kp2"].get("name", "")}" (相似度 {dup["similarity"]*100:.0f}%)'
                )
    
    return DuplicateCheckResult(
        has_duplicates=len(duplicates) > 0,
        duplicates=duplicates[:20],  # 最多返回20条
        suggestions=suggestions[:10]  # 最多返回10条建议
    )


def _calculate_similarity(name1: str, name2: str) -> float:
    """计算两个名称的相似度（简单的字符重叠率）"""
    if not name1 or not name2:
        return 0.0
    
    # 标准化处理
    n1 = name1.lower().strip()
    n2 = name2.lower().strip()
    
    if n1 == n2:
        return 1.0
    
    # 计算字符交集
    set1 = set(n1)
    set2 = set(n2)
    intersection = len(set1 & set2)
    union = len(set1 | set2)
    
    if union == 0:
        return 0.0
    
    # Jaccard相似度
    jaccard = intersection / union
    
    # 考虑前缀匹配
    prefix_len = 0
    for c1, c2 in zip(n1, n2):
        if c1 == c2:
            prefix_len += 1
        else:
            break
    prefix_score = prefix_len / max(len(n1), len(n2))
    
    # 综合得分
    return 0.6 * jaccard + 0.4 * prefix_score


# ============ 导入执行 ============

@router.post("/import", response_model=ImportResult)
async def execute_import(
    data: ImportData,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """执行知识点导入"""
    try:
        # 1. 查找或创建教材（按名称合并）
        result = await db.execute(
            select(Textbook).where(Textbook.name == data.textbook.name)
        )
        textbook = result.scalar_one_or_none()
        
        if textbook:
            # 教材已存在，更新章节数量（累加）
            textbook.chapter_count = (textbook.chapter_count or 0) + len(data.chapters)
            textbook.updated_at = datetime.utcnow().isoformat()
        else:
            # 创建新教材
            textbook = Textbook(
                name=data.textbook.name,
                publisher=data.textbook.publisher,
                subject=data.textbook.subject,
                grade=data.textbook.grade,
                semester=data.textbook.semester,
                chapter_count=len(data.chapters)
            )
            db.add(textbook)
        await db.flush()  # 获取ID
        
        # 生成 curriculum 和 level 字段值（知识点继承）
        # curriculum: 从教材名称提取简短的教材体系名称
        curriculum = _extract_curriculum(data.textbook.name, data.textbook.subject)
        
        # level: 优先使用教材指定的级别覆盖（如 PU0），否则从年级+学期生成（如：一年上、三年下）
        level = data.textbook.level or _generate_level(data.textbook.grade, data.textbook.semester)
        
        # 2. 创建章节和知识点
        chapter_map = {}  # code -> Chapter对象
        kp_count = 0
        ep_count = 0
        
        for chapter_data in data.chapters:
            # 查找或创建章节（按编码合并）
            result = await db.execute(
                select(Chapter).where(
                    Chapter.textbook_id == textbook.id,
                    Chapter.chapter_code == chapter_data.chapter_code
                )
            )
            chapter = result.scalar_one_or_none()
            
            if chapter:
                # 章节已存在，更新标题（如果需要）
                if chapter_data.title and chapter.title != chapter_data.title:
                    chapter.title = chapter_data.title
            else:
                # 创建新章节
                chapter = Chapter(
                    textbook_id=textbook.id,
                    chapter_code=chapter_data.chapter_code,
                    title=chapter_data.title,
                    level=chapter_data.level or 1,
                    order_index=chapter_data.order_index or 1
                )
                db.add(chapter)
                await db.flush()
            
            chapter_map[chapter_data.chapter_code] = chapter
            
            # 处理知识点
            if chapter_data.knowledge_points:
                chapter.knowledge_point_count = len(chapter_data.knowledge_points)
                
                for idx, kp_data in enumerate(chapter_data.knowledge_points):
                    # 创建或更新知识点
                    kp = None
                    if kp_data.code:
                        result = await db.execute(
                            select(KnowledgePoint).where(KnowledgePoint.code == kp_data.code)
                        )
                        kp = result.scalar_one_or_none()
                    
                    # 从章节编码提取单元信息 (如 U1, U1.1 -> U1)
                    unit_code = chapter_data.chapter_code.split('.')[0] if chapter_data.chapter_code else None
                    
                    # 合并 content_items 和 fun_questions
                    merged_content_items = kp_data.content_items or []
                    if kp_data.fun_questions and merged_content_items:
                        # 把 fun_questions 加到第一个 content_item 中
                        merged_content_items[0] = {
                            **merged_content_items[0],
                            "fun_questions": kp_data.fun_questions
                        }
                    elif kp_data.fun_questions:
                        # 如果没有 content_items，创建一个只包含 fun_questions 的
                        merged_content_items = [{"fun_questions": kp_data.fun_questions}]
                    
                    if not kp:
                        kp = KnowledgePoint(
                            code=kp_data.code or f"{data.textbook.subject}-{uuid.uuid4().hex[:8].upper()}",
                            name=kp_data.name,
                            subject=data.textbook.subject,
                            dimension=kp_data.category,  # category -> dimension
                            curriculum=curriculum,  # 自动继承教材体系
                            level=level,  # 自动继承年级学期
                            unit=unit_code,  # 自动从章节编码提取单元
                            description=kp_data.description,
                            content_items=merged_content_items  # 合并后的内容项列表
                        )
                        db.add(kp)
                        await db.flush()
                    else:
                        # 更新已有知识点
                        kp.name = kp_data.name
                        if kp_data.description:
                            kp.description = kp_data.description
                        if kp_data.category:
                            kp.dimension = kp_data.category
                        if merged_content_items:
                            kp.content_items = merged_content_items
                        # 更新 curriculum、level、unit（如果为空）
                        if not kp.curriculum:
                            kp.curriculum = curriculum
                        if not kp.level:
                            kp.level = level
                        if not kp.unit:
                            kp.unit = unit_code
                    
                    kp_count += 1
                    
                    # 创建章节-知识点关联
                    ckp = ChapterKnowledgePoint(
                        chapter_id=chapter.id,
                        knowledge_point_id=kp.id,
                        order_index=idx + 1,
                        is_core=kp_data.is_core or False
                    )
                    db.add(ckp)
                    
                    # 处理考点
                    if kp_data.exam_points:
                        for ep_data in kp_data.exam_points:
                            ep = ExamPoint(
                                knowledge_point_id=kp.id,
                                code=f"{kp.code}-E{ep_count + 1:03d}",
                                name=ep_data.name,
                                description=ep_data.description,
                                question_types=ep_data.question_types,
                                frequency=ep_data.frequency or 3
                            )
                            db.add(ep)
                            ep_count += 1
                    
                    # 处理讲解内容
                    if kp_data.explanation:
                        from app.models.explanation import KnowledgeExplanation
                        # 检查是否已存在讲解
                        existing_exp = await db.execute(
                            select(KnowledgeExplanation).where(
                                KnowledgeExplanation.knowledge_point_id == kp.id
                            )
                        )
                        explanation = existing_exp.scalar_one_or_none()
                        
                        exp_data = kp_data.explanation
                        if not explanation:
                            # 创建新讲解
                            explanation = KnowledgeExplanation(
                                knowledge_point_id=kp.id,
                                title=kp.name,
                                summary=exp_data.summary,
                                content=exp_data.content,
                                key_points=exp_data.key_points,
                                examples=exp_data.examples,
                                common_mistakes=exp_data.common_mistakes,
                                exam_analysis=exp_data.exam_analysis,
                                teaching_tips=exp_data.teaching_tips,
                                prerequisites=exp_data.prerequisites,
                                extensions=exp_data.extensions,
                                difficulty_level=exp_data.difficulty_level or "基础",
                                learning_objectives=exp_data.learning_objectives,
                                estimated_time=exp_data.estimated_time or 5,
                                ai_generated=True
                            )
                            db.add(explanation)
                        else:
                            # 更新已有讲解（仅更新非空字段）
                            if exp_data.summary:
                                explanation.summary = exp_data.summary
                            if exp_data.content:
                                explanation.content = exp_data.content
                            if exp_data.key_points:
                                explanation.key_points = exp_data.key_points
                            if exp_data.examples:
                                explanation.examples = exp_data.examples
                            if exp_data.common_mistakes:
                                explanation.common_mistakes = exp_data.common_mistakes
                            if exp_data.exam_analysis:
                                explanation.exam_analysis = exp_data.exam_analysis
                            if exp_data.teaching_tips:
                                explanation.teaching_tips = exp_data.teaching_tips
                            if exp_data.difficulty_level:
                                explanation.difficulty_level = exp_data.difficulty_level
        
        # 更新教材统计
        textbook.knowledge_point_count = kp_count
        
        await db.commit()
        
        return ImportResult(
            success=True,
            message=f"导入成功",
            textbook_id=textbook.id,
            chapter_count=len(data.chapters),
            knowledge_point_count=kp_count,
            exam_point_count=ep_count,
            details={
                "textbook_name": textbook.name,
                "subject": textbook.subject,
                "curriculum": curriculum,
                "level": level
            }
        )
        
    except Exception as e:
        await db.rollback()
        return ImportResult(
            success=False,
            message=f"导入失败: {str(e)}"
        )


def _extract_curriculum(textbook_name: str, subject: str) -> str:
    """从教材名称提取简短的教材体系名称"""
    # 学科映射
    subject_names = {
        'EN': '英语',
        'ZH': '语文', 
        'MA': '数学'
    }
    
    # 尝试识别常见教材体系
    if 'Power Up' in textbook_name or 'PowerUp' in textbook_name:
        return 'Power Up'
    if '人教版' in textbook_name or '人民教育出版社' in textbook_name:
        return f"人教版{subject_names.get(subject, '')}"
    if '牛津' in textbook_name:
        return f"牛津{subject_names.get(subject, '')}"
    if '外研社' in textbook_name or '外研版' in textbook_name:
        return f"外研版{subject_names.get(subject, '')}"
    if '北师大' in textbook_name:
        return f"北师大版{subject_names.get(subject, '')}"
    
    # 默认：取教材名称前半部分（去掉年级学期信息）
    import re
    # 移除年级、学期、上下册等词
    name = re.sub(r'[一二三四五六七八九十]+年级', '', textbook_name)
    name = re.sub(r'[上下]册|[上下]学期|[上下]卷', '', name)
    name = re.sub(r'\d+年级', '', name)
    name = name.strip()
    
    # 如果处理后太长，取前10个字符
    if len(name) > 15:
        return name[:10].strip()
    return name or textbook_name[:10]


def _generate_level(grade: Optional[int], semester: Optional[str]) -> Optional[str]:
    """从年级和学期生成级别字符串"""
    if not grade:
        return None
    
    # 中文数字映射
    grade_cn = {
        1: '一', 2: '二', 3: '三', 4: '四', 5: '五', 6: '六',
        7: '七', 8: '八', 9: '九', 10: '十', 11: '十一', 12: '十二'
    }
    
    grade_str = grade_cn.get(grade, str(grade))
    
    # 学期映射
    semester_str = ''
    if semester:
        if semester in ['上', '上册', '上学期', '1']:
            semester_str = '上'
        elif semester in ['下', '下册', '下学期', '2']:
            semester_str = '下'
        else:
            semester_str = semester
    
    return f"{grade_str}年{semester_str}" if semester_str else f"{grade_str}年"


# ============ 导入结果查看 ============

@router.get("/textbooks/{textbook_id}")
async def get_textbook_detail(
    textbook_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取教材详情（含章节和知识点）"""
    result = await db.execute(
        select(Textbook).where(Textbook.id == textbook_id)
    )
    textbook = result.scalar_one_or_none()
    if not textbook:
        raise HTTPException(status_code=404, detail="教材不存在")
    
    # 获取所有章节
    result = await db.execute(
        select(Chapter).where(Chapter.textbook_id == textbook_id).order_by(Chapter.order_index)
    )
    chapters = result.scalars().all()
    
    # 预加载所有章节的知识点
    chapter_ids = [ch.id for ch in chapters]
    ckps_result = await db.execute(
        select(ChapterKnowledgePoint).where(
            ChapterKnowledgePoint.chapter_id.in_(chapter_ids)
        ).order_by(ChapterKnowledgePoint.order_index)
    )
    all_ckps = ckps_result.scalars().all()
    
    # 获取知识点详情
    kp_ids = [ckp.knowledge_point_id for ckp in all_ckps]
    kps_result = await db.execute(
        select(KnowledgePoint).where(KnowledgePoint.id.in_(kp_ids))
    )
    all_kps = {kp.id: kp for kp in kps_result.scalars().all()}
    
    # 获取考点
    eps_result = await db.execute(
        select(ExamPoint).where(ExamPoint.knowledge_point_id.in_(kp_ids))
    )
    all_eps = eps_result.scalars().all()
    
    # 按知识点分组考点
    eps_by_kp = {}
    for ep in all_eps:
        if ep.knowledge_point_id not in eps_by_kp:
            eps_by_kp[ep.knowledge_point_id] = []
        eps_by_kp[ep.knowledge_point_id].append({
            "id": ep.id,
            "name": ep.name,
            "frequency": ep.frequency
        })
    
    # 按章节分组知识点
    kps_by_chapter = {}
    for ckp in all_ckps:
        if ckp.chapter_id not in kps_by_chapter:
            kps_by_chapter[ckp.chapter_id] = []
        kp = all_kps.get(ckp.knowledge_point_id)
        if kp:
            kps_by_chapter[ckp.chapter_id].append({
                "id": kp.id,
                "code": kp.code,
                "name": kp.name,
                "category": kp.dimension,
                "stage": kp.stage,
                "description": kp.description,
                "content_items": kp.content_items,
                "subject": kp.subject,
                "curriculum": kp.curriculum,
                "level": kp.level,
                "dimension": kp.dimension,
                "is_core": ckp.is_core,
                "exam_points": eps_by_kp.get(kp.id, [])
            })
    
    # 构建章节树
    def build_chapter_tree(chapters, parent_id=None):
        result = []
        for ch in chapters:
            if ch.parent_id == parent_id:
                node = {
                    "id": ch.id,
                    "chapter_code": ch.chapter_code,
                    "title": ch.title,
                    "level": ch.level,
                    "knowledge_point_count": ch.knowledge_point_count,
                    "knowledge_points": kps_by_chapter.get(ch.id, []),
                    "children": build_chapter_tree(chapters, ch.id)
                }
                result.append(node)
        return result
    
    chapter_tree = build_chapter_tree(chapters)
    
    return {
        "textbook": {
            "id": textbook.id,
            "name": textbook.name,
            "publisher": textbook.publisher,
            "subject": textbook.subject,
            "grade": textbook.grade,
            "semester": textbook.semester,
            "chapter_count": textbook.chapter_count,
            "knowledge_point_count": textbook.knowledge_point_count
        },
        "chapters": chapter_tree
    }


@router.get("/textbooks/{textbook_id}/chapters/{chapter_id}/knowledge-points")
async def get_chapter_knowledge_points(
    textbook_id: str,
    chapter_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取章节的知识点列表"""
    result = await db.execute(
        select(ChapterKnowledgePoint).where(
            ChapterKnowledgePoint.chapter_id == chapter_id
        ).order_by(ChapterKnowledgePoint.order_index)
    )
    ckps = result.scalars().all()
    
    kps_data = []
    for ckp in ckps:
        kp_result = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.id == ckp.knowledge_point_id)
        )
        kp = kp_result.scalar_one_or_none()
        if kp:
            # 获取考点
            eps_result = await db.execute(
                select(ExamPoint).where(ExamPoint.knowledge_point_id == kp.id)
            )
            eps = eps_result.scalars().all()
            
            kps_data.append({
                "id": kp.id,
                "code": kp.code,
                "name": kp.name,
                "category": kp.dimension,  # dimension -> category
                "description": kp.description,
                "is_core": ckp.is_core,
                "exam_points": [{
                    "id": ep.id,
                    "name": ep.name,
                    "frequency": ep.frequency
                } for ep in eps]
            })
    
    return kps_data


# ============ 教材管理API ============

@router.get("/textbooks")
async def list_textbooks(
    skip: int = 0,
    limit: int = 20,
    subject: Optional[str] = None,
    grade: Optional[int] = None,
    search: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取教材列表"""
    query = select(Textbook)
    
    # 筛选条件
    if subject:
        query = query.where(Textbook.subject == subject)
    if grade:
        query = query.where(Textbook.grade == grade)
    if search:
        query = query.where(
            or_(
                Textbook.name.ilike(f"%{search}%"),
                Textbook.publisher.ilike(f"%{search}%")
            )
        )
    
    # 排序和分页
    query = query.order_by(Textbook.created_at.desc())
    query = query.offset(skip).limit(limit)
    
    result = await db.execute(query)
    textbooks = result.scalars().all()
    
    # 获取总数
    count_query = select(Textbook)
    if subject:
        count_query = count_query.where(Textbook.subject == subject)
    if grade:
        count_query = count_query.where(Textbook.grade == grade)
    if search:
        count_query = count_query.where(
            or_(
                Textbook.name.ilike(f"%{search}%"),
                Textbook.publisher.ilike(f"%{search}%")
            )
        )
    count_result = await db.execute(count_query)
    total = len(count_result.scalars().all())
    
    return {
        "items": [{
            "id": tb.id,
            "name": tb.name,
            "publisher": tb.publisher,
            "subject": tb.subject,
            "grade": tb.grade,
            "semester": tb.semester,
            "chapter_count": tb.chapter_count,
            "knowledge_point_count": tb.knowledge_point_count,
            "created_at": tb.created_at.isoformat() if tb.created_at and hasattr(tb.created_at, 'isoformat') else (tb.created_at if tb.created_at else None)
        } for tb in textbooks],
        "total": total,
        "skip": skip,
        "limit": limit
    }


@router.delete("/textbooks/clear-all")
async def clear_all_textbooks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """清空所有教材和知识点数据（用于测试）"""
    from sqlalchemy import text
    
    # 使用原生 SQL 快速删除所有数据（注意顺序：先删关联表，再删主表）
    try:
        # 删除知识点讲解
        await db.execute(text("DELETE FROM knowledge_explanations"))
        
        # 删除考点
        await db.execute(text("DELETE FROM exam_points"))
        
        # 删除知识点前置关系
        await db.execute(text("DELETE FROM kp_prerequisites"))
        
        # 删除题目-知识点关联
        await db.execute(text("DELETE FROM question_knowledge_points"))
        
        # 删除题目标签
        await db.execute(text("DELETE FROM question_tags"))
        
        # 删除章节-知识点关联
        await db.execute(text("DELETE FROM chapter_knowledge_points"))
        
        # 删除知识点
        await db.execute(text("DELETE FROM knowledge_points"))
        
        # 删除章节
        await db.execute(text("DELETE FROM chapters"))
        
        # 删除教材
        await db.execute(text("DELETE FROM textbooks"))
        
        await db.commit()
        
        return {
            "success": True,
            "message": "已清空所有教材和知识点数据"
        }
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=f"清空失败：{str(e)}")


@router.delete("/textbooks/{textbook_id}")
async def delete_textbook(
    textbook_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除教材（级联删除章节、知识点）"""
    result = await db.execute(
        select(Textbook).where(Textbook.id == textbook_id)
    )
    textbook = result.scalar_one_or_none()
    
    if not textbook:
        raise HTTPException(status_code=404, detail="教材不存在")
    
    # 收集所有要删除的知识点ID
    knowledge_point_ids = set()
    
    # 获取所有章节
    chapters_result = await db.execute(
        select(Chapter).where(Chapter.textbook_id == textbook_id)
    )
    chapters = chapters_result.scalars().all()
    
    # 收集知识点ID，删除考点、章节知识点关联
    for chapter in chapters:
        # 获取章节知识点关联
        ckps_result = await db.execute(
            select(ChapterKnowledgePoint).where(ChapterKnowledgePoint.chapter_id == chapter.id)
        )
        ckps = ckps_result.scalars().all()
        for ckp in ckps:
            knowledge_point_ids.add(ckp.knowledge_point_id)
            # 删除考点
            eps_result = await db.execute(
                select(ExamPoint).where(ExamPoint.knowledge_point_id == ckp.knowledge_point_id)
            )
            eps = eps_result.scalars().all()
            for ep in eps:
                await db.delete(ep)
            await db.delete(ckp)
        await db.delete(chapter)
    
    # 删除知识点（包括其讲解、前置关系等）
    deleted_kp_count = 0
    for kp_id in knowledge_point_ids:
        kp_result = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.id == kp_id)
        )
        kp = kp_result.scalar_one_or_none()
        if kp:
            await db.delete(kp)
            deleted_kp_count += 1
    
    # 删除教材
    await db.delete(textbook)
    await db.commit()
    
    return {
        "success": True, 
        "message": f"已删除教材：{textbook.name}，同步删除 {deleted_kp_count} 个知识点"
    }


# ============ 知识点选择器API ============

@router.get("/knowledge-points/select")
async def select_knowledge_points(
    textbook_id: Optional[str] = None,
    chapter_id: Optional[str] = None,
    subject: Optional[str] = None,
    search: Optional[str] = None,
    difficulty: Optional[int] = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """知识点选择器：获取知识点列表（支持筛选和搜索）"""
    
    if textbook_id:
        # 按教材获取知识点树
        result = await db.execute(
            select(Chapter).where(Chapter.textbook_id == textbook_id).order_by(Chapter.order_index)
        )
        chapters = result.scalars().all()
        
        tree = []
        for chapter in chapters:
            # 获取章节的知识点
            ckps_result = await db.execute(
                select(ChapterKnowledgePoint).where(
                    ChapterKnowledgePoint.chapter_id == chapter.id
                ).order_by(ChapterKnowledgePoint.order_index)
            )
            ckps = ckps_result.scalars().all()
            
            kps = []
            for ckp in ckps:
                kp_result = await db.execute(
                    select(KnowledgePoint).where(KnowledgePoint.id == ckp.knowledge_point_id)
                )
                kp = kp_result.scalar_one_or_none()
                if kp:
                    # 应用筛选条件
                    if difficulty and kp.difficulty != difficulty:
                        continue
                    if search and search.lower() not in kp.name.lower() and search.lower() not in (kp.code or "").lower():
                        continue
                    
                    kps.append({
                        "id": kp.id,
                        "code": kp.code,
                        "name": kp.name,
                        "category": kp.dimension,
                        "difficulty": kp.difficulty,
                        "description": kp.description,
                        "is_core": ckp.is_core,
                        "chapter_id": chapter.id,
                        "chapter_title": chapter.title
                    })
            
            if kps:  # 只添加有知识点的章节
                tree.append({
                    "chapter_id": chapter.id,
                    "chapter_code": chapter.chapter_code,
                    "chapter_title": chapter.title,
                    "level": chapter.level,
                    "knowledge_points": kps
                })
        
        return {"mode": "tree", "data": tree}
    
    else:
        # 全局搜索知识点
        query = select(KnowledgePoint)
        
        if subject:
            # 根据学科筛选（通过编码前缀）
            query = query.where(KnowledgePoint.code.ilike(f"{subject}-%"))
        if search:
            query = query.where(
                or_(
                    KnowledgePoint.name.ilike(f"%{search}%"),
                    KnowledgePoint.code.ilike(f"%{search}%"),
                    KnowledgePoint.description.ilike(f"%{search}%")
                )
            )
        if difficulty:
            query = query.where(KnowledgePoint.difficulty == difficulty)
        
        query = query.limit(limit)
        result = await db.execute(query)
        knowledge_points = result.scalars().all()
        
        return {
            "mode": "list",
            "data": [{
                "id": kp.id,
                "code": kp.code,
                "name": kp.name,
                "category": kp.dimension,
                "difficulty": kp.difficulty,
                "description": kp.description
            } for kp in knowledge_points]
        }


# ============ AI知识点关联API ============

class AIKnowledgeMatchRequest(BaseModel):
    """AI知识点匹配请求"""
    question_content: str = Field(..., description="题目内容")
    question_type: Optional[str] = Field(None, description="题型")
    options: Optional[List[str]] = Field(None, description="选项（选择题）")
    answer: Optional[str] = Field(None, description="答案")
    analysis: Optional[str] = Field(None, description="解析")
    subject: Optional[str] = Field(None, description="学科")


class AIKnowledgeMatchItem(BaseModel):
    """AI知识点匹配结果项"""
    knowledge_point_id: str
    code: Optional[str] = None
    name: str
    is_primary: bool = False
    weight: int = 5
    confidence: int = 0
    reason: str = ""


@router.post("/knowledge-points/ai-match")
async def ai_match_knowledge_points(
    request: AIKnowledgeMatchRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """AI智能关联知识点"""
    from app.core.config import settings
    
    # 构建知识点库（用于匹配）
    kp_result = await db.execute(
        select(KnowledgePoint).limit(500)  # 限制知识点数量避免token过多
    )
    all_kps = kp_result.scalars().all()
    
    if not all_kps:
        return {"success": False, "message": "知识点库为空", "matched": []}
    
    # 构建知识点列表字符串
    kp_list_str = "\n".join([
        f"- {kp.code or 'N/A'} | {kp.name} | {kp.dimension or 'N/A'} | {kp.description or 'N/A'}"
        for kp in all_kps[:200]  # 最多200个
    ])
    
    # 构建AI提示词
    prompt = f"""你是一位教育领域的知识点分析专家。请分析以下题目，识别其考查的知识点。

## 题目信息
- 学科：{request.subject or '未知'}
- 题型：{request.question_type or '未知'}
- 题干：{request.question_content}
{f"- 选项：{chr(10).join(request.options)}" if request.options else ""}
{f"- 答案：{request.answer}" if request.answer else ""}
{f"- 解析：{request.analysis}" if request.analysis else ""}

## 知识点库
以下是当前学科的知识点列表（格式：编码 | 名称 | 类别 | 描述）：
{kp_list_str}

## 任务
1. 分析题目考查的核心知识点
2. 从知识点库中匹配最相关的知识点（最多3个）
3. 判断每个匹配的置信度（0-100）和是否为主知识点

## 输出格式（只输出JSON，不要其他内容）
```json
{{
  "matched": [
    {{
      "code": "知识点编码",
      "name": "知识点名称",
      "is_primary": true,
      "weight": 8,
      "confidence": 85,
      "reason": "匹配理由"
    }}
  ]
}}
```

请开始分析。"""

    # 调用AI
    matched_data = []
    
    if settings.AI_API_KEY:
        try:
            import openai
            client = openai.AsyncOpenAI(
                api_key=settings.AI_API_KEY,
                base_url=settings.AI_API_URL if settings.AI_API_URL else None,
            )
            
            response = await client.chat.completions.create(
                model=settings.AI_MODEL,
                messages=[
                    {"role": "system", "content": "你是一个专业的教育知识点分析助手。"},
                    {"role": "user", "content": prompt},
                ],
                max_tokens=1000,
                temperature=0.3,
            )
            
            ai_response = response.choices[0].message.content
            
            # 解析JSON
            import json
            import re
            json_match = re.search(r'```json\s*([\s\S]*?)\s*```', ai_response)
            if json_match:
                ai_data = json.loads(json_match.group(1))
            else:
                ai_data = json.loads(ai_response)
            
            # 匹配知识点ID
            for item in ai_data.get("matched", []):
                code = item.get("code", "")
                name = item.get("name", "")
                
                # 查找匹配的知识点
                matched_kp = None
                for kp in all_kps:
                    if code and kp.code == code:
                        matched_kp = kp
                        break
                    if name and kp.name == name:
                        matched_kp = kp
                        break
                
                if matched_kp:
                    matched_data.append({
                        "knowledge_point_id": matched_kp.id,
                        "code": matched_kp.code,
                        "name": matched_kp.name,
                        "is_primary": item.get("is_primary", False),
                        "weight": item.get("weight", 5),
                        "confidence": item.get("confidence", 50),
                        "reason": item.get("reason", "")
                    })
                    
        except Exception as e:
            # AI调用失败，返回空结果
            return {"success": False, "message": f"AI分析失败：{str(e)}", "matched": []}
    else:
        # 没有配置AI，返回模拟数据
        # 根据关键词简单匹配
        content_lower = request.question_content.lower()
        for kp in all_kps[:5]:
            if kp.name and kp.name.lower() in content_lower:
                matched_data.append({
                    "knowledge_point_id": kp.id,
                    "code": kp.code,
                    "name": kp.name,
                    "is_primary": len(matched_data) == 0,
                    "weight": 8 if len(matched_data) == 0 else 5,
                    "confidence": 80 if len(matched_data) == 0 else 60,
                    "reason": "关键词匹配"
                })
        
        if not matched_data and all_kps:
            # 返回第一个作为示例
            kp = all_kps[0]
            matched_data.append({
                "knowledge_point_id": kp.id,
                "code": kp.code,
                "name": kp.name,
                "is_primary": True,
                "weight": 5,
                "confidence": 50,
                "reason": "示例匹配（未配置AI服务）"
            })
    
    return {
        "success": True,
        "message": f"匹配到 {len(matched_data)} 个知识点",
        "matched": matched_data
    }


# ============ 知识点统计API ============

@router.get("/knowledge-points/stats")
async def get_knowledge_points_stats(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取所有知识点的关联题目数量统计"""
    from app.models.question import QuestionKnowledgePoint
    from sqlalchemy import func
    
    # 查询每个知识点关联的题目数量
    result = await db.execute(
        select(
            QuestionKnowledgePoint.knowledge_point_id,
            func.count(QuestionKnowledgePoint.question_id).label('question_count')
        ).group_by(QuestionKnowledgePoint.knowledge_point_id)
    )
    
    stats = {}
    for row in result:
        stats[row.knowledge_point_id] = row.question_count
    
    return stats


@router.get("/knowledge-points/{knowledge_point_id}/stats")
async def get_knowledge_point_stats(
    knowledge_point_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取单个知识点的统计信息"""
    from app.models.question import QuestionKnowledgePoint
    from sqlalchemy import func
    
    # 获取知识点信息
    kp_result = await db.execute(
        select(KnowledgePoint).where(KnowledgePoint.id == knowledge_point_id)
    )
    kp = kp_result.scalar_one_or_none()
    if not kp:
        raise HTTPException(status_code=404, detail="知识点不存在")
    
    # 获取关联题目数量
    qkp_result = await db.execute(
        select(func.count(QuestionKnowledgePoint.question_id)).where(
            QuestionKnowledgePoint.knowledge_point_id == knowledge_point_id
        )
    )
    question_count = qkp_result.scalar() or 0
    
    # 获取讲解状态
    from app.models.explanation import KnowledgeExplanation
    exp_result = await db.execute(
        select(KnowledgeExplanation).where(KnowledgeExplanation.knowledge_point_id == knowledge_point_id)
    )
    explanation = exp_result.scalar_one_or_none()
    
    return {
        "id": kp.id,
        "code": kp.code,
        "name": kp.name,
        "subject": kp.subject,
        "dimension": kp.dimension,
        "question_count": question_count,
        "has_explanation": explanation is not None,
        "explanation_id": explanation.id if explanation else None
    }


# ============ 知识点前置关系API ============

class PrerequisiteCreate(BaseModel):
    """创建前置关系"""
    kp_id: str
    prerequisite_kp_id: str


@router.get("/knowledge-points/{knowledge_point_id}/prerequisites")
async def get_prerequisites(
    knowledge_point_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取知识点的前置关系"""
    from app.models.knowledge_point import KnowledgePointPrerequisite
    
    # 获取该知识点需要的前置知识点
    prereqs_result = await db.execute(
        select(KnowledgePointPrerequisite).where(
            KnowledgePointPrerequisite.kp_id == knowledge_point_id
        )
    )
    prerequisites = prereqs_result.scalars().all()
    
    # 获取以该知识点为前置的知识点
    dependents_result = await db.execute(
        select(KnowledgePointPrerequisite).where(
            KnowledgePointPrerequisite.prerequisite_kp_id == knowledge_point_id
        )
    )
    dependents = dependents_result.scalars().all()
    
    # 获取相关知识点详情
    all_kp_ids = [p.prerequisite_kp_id for p in prerequisites] + [d.kp_id for d in dependents]
    if all_kp_ids:
        kps_result = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.id.in_(all_kp_ids))
        )
        kps_map = {kp.id: kp for kp in kps_result.scalars().all()}
    else:
        kps_map = {}
    
    return {
        "prerequisites": [
            {
                "id": p.id,
                "knowledge_point_id": p.prerequisite_kp_id,
                "code": kps_map.get(p.prerequisite_kp_id, {}).code if p.prerequisite_kp_id in kps_map else None,
                "name": kps_map.get(p.prerequisite_kp_id, {}).name if p.prerequisite_kp_id in kps_map else "未知"
            }
            for p in prerequisites
            if p.prerequisite_kp_id in kps_map
        ],
        "dependents": [
            {
                "id": d.id,
                "knowledge_point_id": d.kp_id,
                "code": kps_map.get(d.kp_id, {}).code if d.kp_id in kps_map else None,
                "name": kps_map.get(d.kp_id, {}).name if d.kp_id in kps_map else "未知"
            }
            for d in dependents
            if d.kp_id in kps_map
        ]
    }


@router.post("/knowledge-points/prerequisites")
async def add_prerequisite(
    data: PrerequisiteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """添加前置关系"""
    from app.models.knowledge_point import KnowledgePointPrerequisite
    
    # 检查是否已存在
    existing = await db.execute(
        select(KnowledgePointPrerequisite).where(
            KnowledgePointPrerequisite.kp_id == data.kp_id,
            KnowledgePointPrerequisite.prerequisite_kp_id == data.prerequisite_kp_id
        )
    )
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="该前置关系已存在")
    
    # 检查是否会造成循环依赖
    if data.kp_id == data.prerequisite_kp_id:
        raise HTTPException(status_code=400, detail="不能将自己设为前置知识点")
    
    prereq = KnowledgePointPrerequisite(
        kp_id=data.kp_id,
        prerequisite_kp_id=data.prerequisite_kp_id
    )
    db.add(prereq)
    await db.commit()
    
    return {"success": True, "message": "添加成功"}


@router.delete("/knowledge-points/prerequisites/{prereq_id}")
async def delete_prerequisite(
    prereq_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """删除前置关系"""
    from app.models.knowledge_point import KnowledgePointPrerequisite
    
    result = await db.execute(
        select(KnowledgePointPrerequisite).where(KnowledgePointPrerequisite.id == prereq_id)
    )
    prereq = result.scalar_one_or_none()
    
    if not prereq:
        raise HTTPException(status_code=404, detail="前置关系不存在")
    
    await db.delete(prereq)
    await db.commit()
    
    return {"success": True, "message": "删除成功"}


@router.get("/knowledge-points/{knowledge_point_id}/learning-path")
async def get_learning_path(
    knowledge_point_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取知识点的学习路径（递归获取所有前置知识点）"""
    from app.models.knowledge_point import KnowledgePointPrerequisite
    
    # 获取当前知识点信息
    kp_result = await db.execute(
        select(KnowledgePoint).where(KnowledgePoint.id == knowledge_point_id)
    )
    current_kp = kp_result.scalar_one_or_none()
    if not current_kp:
        raise HTTPException(status_code=404, detail="知识点不存在")
    
    # 递归获取所有前置知识点
    async def get_all_prerequisites(kp_id: str, visited: set = None) -> list:
        if visited is None:
            visited = set()
        
        if kp_id in visited:
            return []
        visited.add(kp_id)
        
        result = await db.execute(
            select(KnowledgePointPrerequisite).where(
                KnowledgePointPrerequisite.kp_id == kp_id
            )
        )
        prereqs = result.scalars().all()
        
        all_prereqs = []
        for prereq in prereqs:
            prereq_kp_result = await db.execute(
                select(KnowledgePoint).where(KnowledgePoint.id == prereq.prerequisite_kp_id)
            )
            prereq_kp = prereq_kp_result.scalar_one_or_none()
            
            if prereq_kp and prereq_kp.id not in visited:
                # 递归获取前置的前置
                nested_prereqs = await get_all_prerequisites(prereq_kp.id, visited)
                all_prereqs.extend(nested_prereqs)
                all_prereqs.append({
                    "id": prereq_kp.id,
                    "code": prereq_kp.code,
                    "name": prereq_kp.name,
                    "subject": prereq_kp.subject,
                    "dimension": prereq_kp.dimension,
                    "level": prereq_kp.level
                })
        
        return all_prereqs
    
    learning_path = await get_all_prerequisites(knowledge_point_id)
    
    return {
        "current": {
            "id": current_kp.id,
            "code": current_kp.code,
            "name": current_kp.name,
            "subject": current_kp.subject,
            "dimension": current_kp.dimension,
            "level": current_kp.level
        },
        "learning_path": learning_path,
        "total_prerequisites": len(learning_path)
    }
