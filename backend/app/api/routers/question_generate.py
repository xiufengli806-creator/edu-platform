"""
知识点智能出题API
根据选中的知识点自动生成出题提示词，配合豆包APP批量生成试题
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from pydantic import BaseModel, Field

from sqlalchemy import or_

from app.core.deps import get_db, get_current_user, get_current_teacher
from app.models.user import User
from app.models.knowledge_point import KnowledgePoint, KnowledgePointPrerequisite
from app.models.textbook import PromptTemplate
from app.services.question_authoring import (make_blueprint, authoring_contract, normalize_candidate,
    resolve_point, quality_errors)
from app.services.grammar_questions import stem_key

router = APIRouter(prefix="/question-generate", tags=["智能出题"])


# ============ Schemas ============

class QuestionTypeConfig(BaseModel):
    """题型配置"""
    type: str = Field(..., pattern="^(choice|fill_blank|judgment|short_answer|essay|calculation|geometry)$", description="题型")
    count: int = Field(5, ge=1, le=50, description="题目数量")
    difficulty: int = Field(3, ge=1, le=5, description="难度1-5")


class PromptGenerateRequest(BaseModel):
    """生成提示词请求"""
    knowledge_point_ids: List[str] = Field(..., description="知识点ID列表")
    subject: str = Field("EN", pattern="^(EN|ZH|MA)$", description="学科: EN/ZH/MA")
    curriculum: Optional[str] = Field(None, description="教材体系: Power Up")
    level: Optional[str] = Field(None, description="级别: PU0/PU1/PU2...")
    dimension: Optional[str] = Field(None, description="知识点类别: grammar/vocabulary/topic/phonics/pattern/skill")
    grade: Optional[int] = Field(None, ge=1, le=12, description="年级(兼容)")
    question_types: List[QuestionTypeConfig] = Field(
        default_factory=lambda: [
            QuestionTypeConfig(type="choice", count=5, difficulty=2),
            QuestionTypeConfig(type="fill_blank", count=3, difficulty=3),
        ],
        min_length=1, description="题型配置列表"
    )
    requirements: Optional[str] = Field(None, description="附加出题要求")
    template_id: Optional[str] = Field(None, description="使用指定提示词模板ID")


class KnowledgePointInfo(BaseModel):
    """知识点简要信息"""
    id: str
    name: str
    code: Optional[str] = None
    dimension: Optional[str] = None
    description: Optional[str] = None
    content_items: Optional[list] = None


class RelatedKnowledgePointInfo(BaseModel):
    """关联知识点简要信息"""
    id: str
    name: str
    dimension: Optional[str] = None
    relation: str = "same_level"  # same_level/same_dimension/prerequisite


class PromptGenerateResponse(BaseModel):
    """生成提示词响应"""
    prompt: str = Field(..., description="完整的提示词文本")
    knowledge_points: List[KnowledgePointInfo] = Field(..., description="使用的知识点信息")
    related_knowledge_points: List[RelatedKnowledgePointInfo] = Field(default_factory=list, description="关联知识点")
    estimated_questions: int = Field(..., description="预计生成题目总数")


# ============ 辅助函数 ============

# 学科名称映射
SUBJECT_NAMES = {
    'EN': '英语',
    'ZH': '语文',
    'MA': '数学',
}

# 题型名称映射
QUESTION_TYPE_NAMES = {
    'choice': '选择题',
    'fill_blank': '填空题',
    'judgment': '判断题',
    'short_answer': '简答题',
    'essay': '作文题',
    'calculation': '计算题',
}

# 维度名称映射
DIMENSION_NAMES = {
    'grammar': '语法',
    'vocabulary': '词汇',
    'topic': '话题',
    'phonics': '自然拼读',
    'pattern': '句型',
    'skill': '技能',
}

# 难度描述映射
DIFFICULTY_DESC = {
    1: '基础（识记）',
    2: '简单（理解）',
    3: '中等（应用）',
    4: '较难（分析）',
    5: '困难（综合）',
}


# 题型出题指导
QUESTION_TYPE_GUIDANCE = {
    'choice': {
        'name': '选择题',
        'guidance': '设置4个选项(A/B/C/D), 干扰项应基于常见错误或易混淆点设计, 避免明显不合理的选项。',
        'difficulty_tips': {
            1: '考查基本概念的识记, 选项差异明显',
            2: '考查对规则的理解, 需区分相近概念',
            3: '需要运用知识点解决实际语境问题',
            4: '涉及多个知识点的综合判断',
            5: '复杂语境下的灵活运用, 需要推理分析',
        },
    },
    'fill_blank': {
        'name': '填空题',
        'guidance': '空白处用____表示, 答案应唯一明确。可以是单词填写、句型补全或变形填写。英语填空题请在 content 中包含: text(含____的句子)、word_bank(4个候选词数组)、answer.correct(正确词)。干扰词应与正确答案词性相同、语义相关但不同。',
        'difficulty_tips': {
            1: '直接填写已学单词或短语',
            2: '根据语境选择正确的词汇形式',
            3: '需要理解句意后进行词形变化',
            4: '根据上下文综合判断, 可能涉及多处填空',
            5: '开放性较强, 需要综合多个知识点',
        },
    },
    'judgment': {
        'name': '判断题',
        'guidance': '给出一个陈述句, 判断正误。错误项应是真实常见的误用, 不要设计明显荒谬的错误。',
        'difficulty_tips': {
            1: '基本事实或规则的正误判断',
            2: '需要理解规则才能判断的语句',
            3: '容易混淆的规则或用法',
            4: '涉及例外情况或特殊用法',
            5: '需要综合多条规则进行判断',
        },
    },
    'short_answer': {
        'name': '简答题',
        'guidance': '设计开放性问题, 要求用完整句子作答。答案应有明确的评分要点。',
        'difficulty_tips': {
            1: '简单的造句或翻译',
            2: '根据提示完成对话或短文',
            3: '情境描述或简短写作',
            4: '综合运用多个知识点进行表达',
            5: '创意写作或复杂情境应用',
        },
    },
}


def _format_content_items(content_items: list) -> str:
    """格式化知识点内容项"""
    if not content_items:
        return ""
    # 兼容 JSON 字符串
    if isinstance(content_items, str):
        import json
        try:
            content_items = json.loads(content_items)
        except Exception:
            return ""
    if not isinstance(content_items, list):
        return ""
    
    lines = []
    for idx, item in enumerate(content_items[:10], 1):  # 最多10个
        if isinstance(item, dict):
            # 语法类
            if item.get('pattern'):
                line = f"  {idx}. 句型: {item['pattern']}"
                if item.get('usage'):
                    line += f" | 用法: {item['usage']}"
                if item.get('examples'):
                    examples = item['examples'] if isinstance(item['examples'], list) else [item['examples']]
                    line += f" | 例句: {'; '.join(str(e) for e in examples[:3])}"
                if item.get('response'):
                    line += f" | 回答: {item['response']}"
                if item.get('rule'):
                    line += f" | 规则: {item['rule']}"
                lines.append(line)
            # 字词类
            elif item.get('text'):
                line = f"  {idx}. {item['text']}"
                if item.get('meaning'):
                    line += f" -- {item['meaning']}"
                if item.get('type'):
                    line += f" ({item['type']})"
                lines.append(line)
            # 古诗类
            elif item.get('title'):
                line = f"  {idx}. 《{item['title']}》"
                if item.get('author'):
                    line += f" -- {item['author']}"
                if item.get('content'):
                    line += f": {item['content'][:50]}"
                lines.append(line)
            # 通用
            else:
                parts = []
                for key in ['text', 'name', 'content', 'word', 'phrase', 'rule']:
                    if item.get(key):
                        parts.append(str(item[key]))
                if parts:
                    lines.append(f"  {idx}. {'; '.join(parts)}")
                else:
                    lines.append(f"  {idx}. {str(item)}")
        else:
            lines.append(f"  {idx}. {str(item)}")
    
    return "\n".join(lines)


def _build_prompt(
    knowledge_points: list,
    related_points: list,
    subject: str,
    curriculum: Optional[str],
    level: Optional[str],
    dimension: Optional[str],
    grade: Optional[int],
    question_types: List[QuestionTypeConfig],
    requirements: Optional[str],
) -> str:
    """构建丰富的出题提示词"""
    
    subject_name = SUBJECT_NAMES.get(subject, subject)
    total_count = sum(qt.count for qt in question_types)
    kp_names = '、'.join([kp.name for kp in knowledge_points])
    
    # === 角色与背景 ===
    p = []
    p.append(f"# 角色\n")
    p.append(f"你是一位经验丰富的小学{subject_name}教师, 擅长针对具体知识点设计高质量的练习题。")
    p.append(f"你深谙{subject_name}教学规律, 能根据学生的认知水平设计出既有针对性又有趣味性的题目。\n\n")
    
    # === 教学背景 ===
    p.append(f"# 教学背景\n")
    if curriculum:
        p.append(f"- 使用教材: {curriculum}\n")
    if level:
        p.append(f"- 当前级别: {level}\n")
    if grade:
        p.append(f"- 适用年级: {grade}年级\n")
    p.append(f"- 学科: {subject_name}\n")
    if dimension:
        p.append(f"- 重点类别: {DIMENSION_NAMES.get(dimension, dimension)}\n")
    p.append(f"- 本次出题围绕: **{kp_names}**\n")
    p.append(f"- 共需生成 **{total_count}** 道题目\n\n")
    
    # === 核心知识点详解 ===
    p.append(f"# 核心知识点(必须覆盖)\n")
    p.append(f"以下是本次出题必须紧扣的知识点, 每道题都应与至少一个知识点相关:\n\n")
    
    for idx, kp in enumerate(knowledge_points, 1):
        dim_name = DIMENSION_NAMES.get(kp.dimension, kp.dimension or '综合')
        p.append(f"## 知识点{idx}: {kp.name}\n")
        p.append(f"- 类别: {dim_name}\n")
        if kp.code:
            p.append(f"- 编码: {kp.code}\n")
        if kp.description:
            p.append(f"- 教学目标: {kp.description}\n")
        if kp.content_items:
            content_str = _format_content_items(kp.content_items)
            if content_str:
                p.append(f"- 核心内容:\n{content_str}\n")
        p.append("\n")
    
    # === 关联知识点(上下文) ===
    if related_points:
        p.append(f"# 关联知识点(可适当融合)\n")
        p.append(f"以下是同阶段学习的相关知识点, 出题时可适当融合以增加题目的综合性和真实感:\n\n")
        for rp in related_points:
            dim_name = DIMENSION_NAMES.get(rp.dimension, rp.dimension or '综合')
            line = f"- **{rp.name}** ({dim_name})"
            if rp.description:
                line += f": {rp.description}"
            p.append(line + "\n")
        p.append("\n")
    
    # === 出题要求(细化) ===
    p.append(f"# 出题要求\n\n")
    
    for qt in question_types:
        guidance = QUESTION_TYPE_GUIDANCE.get(qt.type, {})
        type_name = guidance.get('name', QUESTION_TYPE_NAMES.get(qt.type, qt.type))
        diff_desc = DIFFICULTY_DESC.get(qt.difficulty, f"难度{qt.difficulty}")
        diff_tip = guidance.get('difficulty_tips', {}).get(qt.difficulty, '')
        type_guidance = guidance.get('guidance', '')
        
        p.append(f"## {type_name} x {qt.count}道 | {diff_desc}\n")
        if type_guidance:
            p.append(f"- 设计要求: {type_guidance}\n")
        if diff_tip:
            p.append(f"- 难度特征: {diff_tip}\n")
        p.append(f"- 每道题的knowledge_tags请填写对应的知识点名称(从核心知识点中选)\n")
        p.append("\n")
    
    # === 附加要求 ===
    if requirements:
        p.append(f"# 特别要求\n")
        p.append(f"{requirements}\n\n")
    
    # === 质量标准 ===
    p.append(f"# 质量标准\n")
    coverage = "每个核心知识点至少被2道题覆盖" if total_count >= 2 * len(knowledge_points) else "优先均衡覆盖不同核心知识点，不得为凑覆盖给无关题挂多个标签"
    p.append(f"1. **知识覆盖**: {coverage}，一题只设一个主要考点\n")
    p.append(f"2. **难度匹配**: 题目难度要符合{level or '当前'}级别学生的认知水平, 不超纲\n")
    p.append(f"3. **语境真实**: 题目素材尽量贴近小学生的校园生活和日常场景\n")
    p.append(f"4. **解析详尽**: 每题的explanation要解释为什么选这个答案, 帮助学生理解知识点\n")
    p.append(f"5. **选项科学**: 选择题的干扰项要基于学生常见错误设计, 具有合理迷惑性\n")
    p.append(f"6. **答案明确**: 每道题必须有唯一正确答案\n\n")
    p.append("7. **充分线索**: 方位题必须有明确文字位置线索或实际配图；时态题给出足够的时间、动作状态或结果线索。不能凭常识猜位置、凭单一模糊词强行区分时态。\n")
    p.append("8. **逐项复核**: 把每个选项代入题干，若有第二个可接受答案则重写；解析须说明正确项及每个干扰项对应的错误。判断题只判断明确的语法规则，不把人物身份或生活常识当语法正误。\n")
    p.append("9. **有效扩量**: 同一考点轮换规则识别、情境应用、错误辨析等角度；只替换人名、数字或选项顺序不算新题。A/B/C/D 答案位置均衡，不能按答案字母解释规则。\n")
    p.append("10. **填空约束**: 给出原词或中文语义限制，保证单一标准答案；禁止无语境的 This is ____ book. 等开放填空。填空的 word_bank 若提供，必须包含正确词且无重复。\n\n")
    
    # === 输出格式 ===
    p.append("# 输出格式\n")
    
    # 列出所有本次使用的题型代码
    type_codes = [qt.type for qt in question_types]
    type_code_desc = ', '.join([f'"{t}"' for t in type_codes])
    p.append(f"**重要**: question_type字段必须使用以下精确值: {type_code_desc}\n")
    p.append("题型代码对照: choice=选择题, fill_blank=填空题, judgment=判断题, short_answer=简答题\n\n")
    p.append("请严格按照以下JSON格式输出, **只输出JSON, 不要包含任何其他文字**:\n")
    p.append("```json\n")
    p.append('{\n')
    p.append('  "questions": [\n')
    
    # 为每种题型生成一个示例
    examples = []
    for qt in question_types:
        if qt.type == 'choice':
            examples.append(
                '    {\n'
                '      "question_type": "choice",\n'
                '      "question_text": "题目文本",\n'
                '      "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"],\n'
                '      "correct_answer": "A",\n'
                '      "explanation": "详细解析",\n'
                '      "knowledge_tags": ["知识点名称"],\n'
                f'      "difficulty": {qt.difficulty}\n'
                '    }'
            )
        elif qt.type == 'fill_blank':
            examples.append(
                '    {\n'
                '      "question_type": "fill_blank",\n'
                '      "question_text": "Yesterday Ben ____ (go) to school on foot.",\n'
                '      "options": [],\n'
                '      "word_bank": ["went", "go", "goes", "going"],\n'
                '      "correct_answer": "went",\n'
                '      "explanation": "详细解析",\n'
                '      "knowledge_tags": ["知识点名称"],\n'
                f'      "difficulty": {qt.difficulty}\n'
                '    }'
            )
        elif qt.type == 'judgment':
            examples.append(
                '    {\n'
                '      "question_type": "judgment",\n'
                '      "question_text": "判断语法正误: He go to school every day.",\n'
                '      "options": [],\n'
                '      "correct_answer": "错误",\n'
                '      "explanation": "详细解析",\n'
                '      "knowledge_tags": ["知识点名称"],\n'
                f'      "difficulty": {qt.difficulty}\n'
                '    }'
            )
        elif qt.type == 'short_answer':
            examples.append(
                '    {\n'
                '      "question_type": "short_answer",\n'
                '      "question_text": "用所给词造句",\n'
                '      "options": [],\n'
                '      "correct_answer": "参考答案",\n'
                '      "explanation": "详细解析",\n'
                '      "knowledge_tags": ["知识点名称"],\n'
                f'      "difficulty": {qt.difficulty}\n'
                '    }'
            )
    
    p.append(',\n'.join(examples) + '\n')
    p.append('  ]\n')
    p.append('}\n')
    p.append("```\n")
    
    return "".join(p) + authoring_contract(make_blueprint(knowledge_points, question_types))


# ============ API端点 ============

@router.post("/prompt", response_model=PromptGenerateResponse)
async def generate_question_prompt(
    data: PromptGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """
    根据知识点生成出题提示词
    
    生成的提示词可直接复制到豆包APP等AI工具中, 批量生成试题。
    AI返回的JSON格式与系统试题导入格式兼容。
    """
    # 1. 获取知识点详情
    knowledge_points = []
    for kp_id in data.knowledge_point_ids:
        result = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.id == kp_id)
        )
        kp = result.scalar_one_or_none()
        if kp:
            knowledge_points.append(kp)
    
    if not knowledge_points or set(data.knowledge_point_ids) != {p.id for p in knowledge_points} or any(p.subject != data.subject for p in knowledge_points):
        raise HTTPException(status_code=400, detail="知识点不存在或与学科不一致")
    
    # 1.5 查找关联知识点(同教材同级别的其他知识点)
    selected_ids = set(data.knowledge_point_ids)
    related_points = []
    
    # 基于同教材、同级别查找兄弟知识点
    ref_kp = knowledge_points[0]
    if ref_kp.curriculum and ref_kp.level:
        result = await db.execute(
            select(KnowledgePoint).where(
                KnowledgePoint.subject == data.subject,
                KnowledgePoint.curriculum == ref_kp.curriculum,
                KnowledgePoint.level == ref_kp.level,
                KnowledgePoint.id.notin_(selected_ids),
            ).limit(10)
        )
        related_points = list(result.scalars().all())
    
    # 补充: 查找前置知识点
    for kp in knowledge_points:
        prereq_result = await db.execute(
            select(KnowledgePoint).join(
                KnowledgePointPrerequisite,
                KnowledgePointPrerequisite.prerequisite_kp_id == KnowledgePoint.id
            ).where(
                KnowledgePointPrerequisite.kp_id == kp.id,
                KnowledgePoint.id.notin_(selected_ids),
            )
        )
        for prereq in prereq_result.scalars().all():
            if prereq.id not in {rp.id for rp in related_points}:
                related_points.append(prereq)
    
    # 2. 如果指定了模板，使用模板
    template_content = None
    if data.template_id:
        result = await db.execute(
            select(PromptTemplate).where(PromptTemplate.id == data.template_id)
        )
        template = result.scalar_one_or_none()
        if template:
            template_content = template.prompt_content
            # 更新模板使用统计
            template.use_count += 1
            from datetime import datetime
            template.last_used_at = datetime.utcnow().isoformat()
            await db.commit()
    
    # 3. 构建提示词
    if template_content:
        # 使用自定义模板，替换占位符
        kp_names = ", ".join([kp.name for kp in knowledge_points])
        kp_details = "\n".join([
            f"- {kp.name} ({DIMENSION_NAMES.get(kp.dimension, kp.dimension or '综合')}): {kp.description or '无描述'}"
            for kp in knowledge_points
        ])
        qt_desc = ", ".join([
            f"{QUESTION_TYPE_NAMES.get(qt.type, qt.type)}{qt.count}道"
            for qt in data.question_types
        ])
        
        prompt = template_content
        prompt = prompt.replace("{{知识点列表}}", kp_names)
        prompt = prompt.replace("{{知识点详情}}", kp_details)
        prompt = prompt.replace("{{题型配置}}", qt_desc)
        prompt = prompt.replace("{{学科}}", SUBJECT_NAMES.get(data.subject, data.subject))
        if data.grade:
            prompt = prompt.replace("{{年级}}", f"{data.grade}年级")
        if data.requirements:
            prompt = prompt.replace("{{附加要求}}", data.requirements)
        prompt += "\n" + _build_prompt(knowledge_points, related_points, data.subject, data.curriculum, data.level, data.dimension, data.grade, data.question_types, data.requirements)
    else:
        # 使用默认模板
        prompt = _build_prompt(
            knowledge_points=knowledge_points,
            related_points=related_points,
            subject=data.subject,
            curriculum=data.curriculum,
            level=data.level,
            dimension=data.dimension,
            grade=data.grade,
            question_types=data.question_types,
            requirements=data.requirements,
        )
    
    # 4. 计算预计题目数
    estimated = sum(qt.count for qt in data.question_types)
    
    return PromptGenerateResponse(
        prompt=prompt,
        knowledge_points=[
            KnowledgePointInfo(
                id=kp.id,
                name=kp.name,
                code=kp.code,
                dimension=kp.dimension,
                description=kp.description,
                content_items=kp.content_items,
            )
            for kp in knowledge_points
        ],
        related_knowledge_points=[
            RelatedKnowledgePointInfo(
                id=rp.id,
                name=rp.name,
                dimension=rp.dimension,
                relation='same_level',
            )
            for rp in related_points
        ],
        estimated_questions=estimated,
    )


# ============ 自动生成端点 ============

class AutoGenerateRequest(BaseModel):
    """自动生成试题请求"""
    knowledge_point_ids: List[str] = Field(..., description="知识点ID列表")
    subject: str = Field("MA", pattern="^(EN|ZH|MA)$", description="学科: EN/ZH/MA")
    curriculum: Optional[str] = None
    level: Optional[str] = None
    dimension: Optional[str] = None
    grade: Optional[int] = Field(None, ge=1, le=12)
    question_types: List[QuestionTypeConfig] = Field(
        default_factory=lambda: [
            QuestionTypeConfig(type="choice", count=5, difficulty=2),
            QuestionTypeConfig(type="fill_blank", count=3, difficulty=3),
        ], min_length=1
    )
    requirements: Optional[str] = None
    template_id: Optional[str] = None


class GeneratedQuestion(BaseModel):
    """生成的单道题目"""
    id: Optional[str] = None
    status: str = "pending"
    question_type: str
    content: dict
    answer: dict = Field(default_factory=dict)
    analysis: Optional[str] = None
    difficulty: int = 3
    knowledge_point_ids: List[str] = Field(default_factory=list)


class AutoGenerateResponse(BaseModel):
    """自动生成响应"""
    success: bool
    message: str
    created_count: int = 0
    questions: List[GeneratedQuestion] = []
    errors: List[str] = []


async def _call_ai_for_questions(prompt: str, total_count: int) -> List[dict]:
    """调用AI API生成试题，返回题目列表"""
    from app.core.config import settings
    
    if not settings.AI_API_KEY:
        raise ValueError("AI_API_KEY 未配置，请在 .env 文件中设置 AI_API_KEY")
    
    import httpx
    
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{settings.AI_API_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_MODEL,
                "messages": [
                    {"role": "system", "content": "你是一位资深的小学教育专家，擅长根据知识点设计高质量的练习题。请严格按照JSON格式输出。"},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.7,
                "max_tokens": min(12000, 1200 * total_count + 1000),
            }
        )
        
        if response.status_code != 200:
            raise ValueError(f"AI API 调用失败: {response.status_code} - {response.text}")
        
        result = response.json()
        ai_content = result["choices"][0]["message"]["content"]
    
    # 解析JSON
    import re
    import json
    
    # 尝试提取 ```json ... ``` 中的内容
    json_match = re.search(r'```json\s*([\s\S]*?)\s*```', ai_content)
    if json_match:
        json_str = json_match.group(1)
    else:
        # 尝试直接解析
        json_str = ai_content
    
    # 清理可能的markdown标记
    json_str = json_str.strip()
    if json_str.startswith('```'):
        json_str = re.sub(r'^```\w*\n?', '', json_str)
        json_str = re.sub(r'\n?```$', '', json_str)
    
    data = json.loads(json_str)
    
    # 兼容两种格式: {"questions": [...]} 或直接 [...]
    if isinstance(data, dict):
        return data.get("questions", [])
    elif isinstance(data, list):
        return data
    else:
        raise ValueError("AI返回格式无法解析")


async def _save_questions_to_db(
    db: AsyncSession, questions: List[dict], subject: str, grade: Optional[int],
    knowledge_point_ids: List[str], created_by: str, blueprint=None, saved_questions=None,
) -> tuple:
    """候选逐题校验，只保存待审题；数据库错误整批回滚；预览仅返回实际保存的题。"""
    from app.models.question import Question, QuestionTag, QuestionKnowledgePoint
    from app.models.grammar import GrammarTopic
    from app.services.number_grading import loads_dict

    points = (await db.execute(select(KnowledgePoint).where(KnowledgePoint.id.in_(knowledge_point_ids)))).scalars().all()
    if set(knowledge_point_ids) != {p.id for p in points} or any(p.subject != subject for p in points):
        raise ValueError("选中知识点不存在或与学科不一致")
    slots = {slot["blueprint_id"]: slot for slot in (blueprint or [])}
    used_slots = set()
    existing = (await db.execute(select(Question.content).where(Question.subject == subject))).scalars().all()
    stems = {stem_key(loads_dict(c).get("text", "")) for c in existing}
    grammar_codes = set((await db.execute(select(GrammarTopic.code).where(GrammarTopic.level == 3, GrammarTopic.enabled == True))).scalars().all())
    created_count, errors = 0, []
    for idx, data in enumerate(questions):
        try:
            if not isinstance(data, dict):
                raise ValueError("题目必须为对象")
            qtype, content, answer, analysis = normalize_candidate(data)
            point_id = resolve_point(data, points)
            issues = quality_errors(qtype, content, answer, analysis, strict=True)
            difficulty = data.get("difficulty", 3)
            if type(difficulty) is not int or difficulty not in range(1, 6):
                issues.append("难度必须为1到5的整数")
            if grade is not None and grade not in range(1, 13):
                issues.append("年级必须为1到12")
            if content.get("tested_rule") in {p.name for p in points}:
                issues.append("具体规则不能只是知识点大类名称")
            links = content.get("grammar_topic_codes", [])
            if not isinstance(links, list) or not set(links) <= grammar_codes:
                issues.append("语法知识点编码不存在或未启用")
            slot = slots.get(content.get("blueprint_id"))
            if slots:
                if not slot or content.get("blueprint_id") in used_slots:
                    issues.append("题位不存在或重复")
                elif (point_id != slot["knowledge_point_id"] or qtype != slot["question_type"]
                      or difficulty != slot["difficulty"] or content.get("task_type") != slot["task_type"]
                      or content.get("family_id") != slot["family_id"]):
                    issues.append("考点、题型、难度或题目家族与蓝图不符")
            key = stem_key(content["text"])
            if key in stems:
                issues.append("题干与已有题或本批题目重复")
            if issues:
                raise ValueError("；".join(issues))
            content["knowledge_point_id"] = point_id
            content["authoring_version"] = 2
            if slot:
                content["rule_id"] = slot["rule_id"]
                content["source_rule"] = slot["source_rule"]
            question = Question(subject=subject, grade=grade, question_type=qtype, difficulty=difficulty,
                                content=content, answer=answer, analysis=analysis, source="ai_generate",
                                status="pending", created_by=created_by)
            db.add(question)
            await db.flush()
            db.add(QuestionTag(question_id=question.id, knowledge_point_id=point_id))
            db.add(QuestionKnowledgePoint(question_id=question.id, knowledge_point_id=point_id,
                                         is_primary=True, weight=5))
            await db.flush()
            created_count += 1
            stems.add(key)
            used_slots.add(content.get("blueprint_id"))
            if saved_questions is not None:
                saved_questions.append(GeneratedQuestion(id=question.id, status="pending", question_type=qtype,
                    content={k: content[k] for k in ("text", "options", "word_bank", "micro_skill", "tested_rule", "task_type") if k in content},
                    answer={}, analysis=None, difficulty=difficulty, knowledge_point_ids=[point_id]))
        except (ValueError, TypeError, KeyError) as exc:
            errors.append(f"题目{idx+1}: {exc}")
    if created_count:
        await db.commit()
    return created_count, errors


@router.post("/auto", response_model=AutoGenerateResponse)
async def auto_generate_questions(
    data: AutoGenerateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """
    全自动生成试题并入库
    
    1. 根据知识点构建提示词
    2. 直接调用AI API生成试题
    3. 解析并保存到题库
    4. 返回生成结果
    """
    try:
        # 1. 获取知识点详情
        knowledge_points = []
        for kp_id in data.knowledge_point_ids:
            result = await db.execute(
                select(KnowledgePoint).where(KnowledgePoint.id == kp_id)
            )
            kp = result.scalar_one_or_none()
            if kp:
                knowledge_points.append(kp)
        
        if not knowledge_points or set(data.knowledge_point_ids) != {p.id for p in knowledge_points} or any(p.subject != data.subject for p in knowledge_points):
            return AutoGenerateResponse(success=False, message="知识点不存在或与学科不一致")
        
        blueprint = make_blueprint(knowledge_points, data.question_types)
        prompt = _build_prompt(knowledge_points, [], data.subject, data.curriculum, data.level,
                               data.dimension, data.grade, data.question_types, data.requirements)
        if data.template_id:
            template = (await db.execute(select(PromptTemplate).where(
                PromptTemplate.id == data.template_id, PromptTemplate.status == 'active'))).scalar_one_or_none()
            if not template:
                return AutoGenerateResponse(success=False, message="提示词模板不存在或未启用")
            custom = template.prompt_content.replace("{{知识点列表}}", ", ".join(p.name for p in knowledge_points))
            custom = custom.replace("{{学科}}", SUBJECT_NAMES.get(data.subject, data.subject))
            custom = custom.replace("{{附加要求}}", data.requirements or "")
            prompt = custom + "\n" + prompt
        ai_questions = []
        # 小批生成减少 JSON 截断；每批仅允许对应题位，最后统一校验入库。
        for start in range(0, len(blueprint), 8):
            chunk = blueprint[start:start + 8]
            generated = await _call_ai_for_questions(prompt + "\n本次仅生成这些题位，其余题位留待下一批：\n" + authoring_contract(chunk), len(chunk))
            if not isinstance(generated, list) or len(generated) != len(chunk):
                raise ValueError("生成题量与本批题位不一致，请重试")
            allowed = {slot["blueprint_id"] for slot in chunk}
            if any(not isinstance(q, dict) or q.get("blueprint_id") not in allowed for q in generated):
                raise ValueError("生成结果包含本批之外的题位")
            ai_questions.extend(generated)
        saved = []
        created_count, errors = await _save_questions_to_db(db, ai_questions, data.subject, data.grade,
            data.knowledge_point_ids, current_user.id, blueprint=blueprint, saved_questions=saved)
        return AutoGenerateResponse(success=created_count > 0,
            message=f"已生成 {created_count} 道待审题，审核通过后供学生练习" + (f"，{len(errors)} 道未通过校验" if errors else ""),
            created_count=created_count, questions=saved, errors=errors)

    except ValueError as e:
        await db.rollback()
        return AutoGenerateResponse(success=False, message=str(e))
    except Exception as e:
        await db.rollback()
        return AutoGenerateResponse(success=False, message=f"生成失败: {str(e)}")


@router.get("/templates")
async def get_question_generate_templates(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取可用于智能出题的提示词模板列表"""
    result = await db.execute(
        select(PromptTemplate).where(
            PromptTemplate.status == 'active',
            PromptTemplate.category.in_(['knowledge_point', 'exam_point', 'question_generate'])
        ).order_by(PromptTemplate.is_default.desc(), PromptTemplate.created_at.desc())
    )
    templates = result.scalars().all()
    
    return [{
        "id": t.id,
        "name": t.name,
        "category": t.category,
        "description": t.description,
        "is_default": t.is_default,
        "use_count": t.use_count,
    } for t in templates]


@router.get("/defaults")
async def get_question_generate_defaults(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取智能出题的默认配置（题型、难度、维度选项等）"""
    # 动态获取维度选项
    from app.services.question_service import KnowledgePointService
    dimensions = await KnowledgePointService.get_dimensions(db)
    curriculums = await KnowledgePointService.get_curriculums(db)
    levels = await KnowledgePointService.get_levels(db)
    
    return {
        "question_types": [
            {"type": "choice", "name": "选择题", "default_count": 5, "default_difficulty": 2},
            {"type": "fill_blank", "name": "填空题", "default_count": 3, "default_difficulty": 3},
            {"type": "judgment", "name": "判断题", "default_count": 3, "default_difficulty": 1},
            {"type": "short_answer", "name": "简答题", "default_count": 2, "default_difficulty": 3},
        ],
        "difficulty_options": [
            {"value": 1, "label": "基础（识记）"},
            {"value": 2, "label": "简单（理解）"},
            {"value": 3, "label": "中等（应用）"},
            {"value": 4, "label": "较难（分析）"},
            {"value": 5, "label": "困难（综合）"},
        ],
        "subjects": [
            {"value": "EN", "label": "英语"},
            {"value": "ZH", "label": "语文"},
            {"value": "MA", "label": "数学"},
        ],
        "dimensions": [
            {"value": d, "label": DIMENSION_NAMES.get(d, d)} for d in dimensions
        ],
        "curriculums": [
            {"value": c, "label": c} for c in curriculums
        ],
        "levels": [
            {"value": l, "label": l} for l in levels
        ],
    }


# ============ 人工独立作答与审核 ============
class BlindAttempt(BaseModel):
    answer: str = Field(..., min_length=1, max_length=2000)


class ReviewDecision(BaseModel):
    decision: str = Field(..., pattern='^(approve|reject)$')
    fingerprint: Optional[str] = None
    context_sufficient: bool = False
    unique_answer: bool = False
    explanation_consistent: bool = False
    answer_supported: bool = False
    option_reviews: dict[str, str] = Field(default_factory=dict)
    note: str = Field('', max_length=2000)


@router.get('/review/pending')
async def pending_questions(
    page: int = 1, page_size: int = 20,
    db: AsyncSession = Depends(get_db), current_user: User = Depends(get_current_teacher),
):
    from sqlalchemy import func
    from app.models.question import Question
    from app.services.number_grading import loads_dict
    if page < 1 or not 1 <= page_size <= 100:
        raise HTTPException(400, '分页参数无效')
    condition = Question.status == 'pending'
    total = await db.scalar(select(func.count(Question.id)).where(condition))
    rows = (await db.execute(select(Question).where(condition).order_by(Question.created_at, Question.id)
                            .offset((page-1)*page_size).limit(page_size))).scalars().all()
    # 不返回 answer、解析、干扰项错因或之前的作答，确保初次独立作答不提前展示标准答案。
    return {'total': total, 'items': [dict(id=q.id, question_type=q.question_type, difficulty=q.difficulty,
        content={k:v for k,v in loads_dict(q.content).items() if k in ('text','options','word_bank','images')}) for q in rows]}


async def _pending_question(db, question_id):
    from app.models.question import Question
    q = (await db.execute(select(Question).where(Question.id == question_id).with_for_update())).scalar_one_or_none()
    if not q:
        raise HTTPException(404, '题目不存在')
    if q.status != 'pending':
        raise HTTPException(409, '题目已处理或不在待审状态，请刷新')
    return q


async def _persist_review(db, q, content, status, reason=None):
    """乐观锁保护 SQLite：拒绝在另一请求已改题或审结后覆盖其结果。"""
    from sqlalchemy import update
    from datetime import datetime, timezone
    from app.models.question import Question
    changed = await db.execute(update(Question).where(
        Question.id == q.id, Question.status == 'pending', Question.analysis == q.analysis,
        Question.updated_at == q.updated_at, Question.question_type == q.question_type,
        Question.subject == q.subject, Question.grade == q.grade, Question.difficulty == q.difficulty,
    ).values(content=content, status=status, disabled_reason=reason,
             updated_at=datetime.now(timezone.utc).isoformat()).execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        await db.rollback()
        raise HTTPException(409, '题目已被修改或审核，请刷新后重新核对')
    await db.commit()


@router.post('/review/{question_id}/attempt')
async def attempt_pending_question(
    question_id: str, data: BlindAttempt, db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    from datetime import datetime, timezone
    from app.services.number_grading import grade_answer, loads_dict
    from app.services.question_authoring import review_fingerprint
    q = await _pending_question(db, question_id)
    content = dict(loads_dict(q.content))
    answer = loads_dict(q.answer)
    snapshot = review_fingerprint(q)
    review = dict(content.get('quality_review') or {})
    attempts = dict(review.get('attempts') or {})
    # 同一教师对同一版本只保留第一次答案；不能看过答案后改成“独立作答一致”。
    previous = attempts.get(current_user.id)
    if not previous or previous.get('fingerprint') != snapshot:
        if not data.answer.strip():
            raise HTTPException(400, '独立作答不能为空')
        graded = grade_answer(q.question_type, content, answer, data.answer)
        objective = q.question_type in {'choice','judgment','fill_blank','calculation'}
        previous = dict(fingerprint=snapshot, answer=data.answer, agrees=graded.is_correct if objective else None,
                        attempted_at=datetime.now(timezone.utc).isoformat())
        attempts[current_user.id] = previous
        review['attempts'] = attempts
        content['quality_review'] = review
        await _persist_review(db, q, content, 'pending')
    from app.models.question import QuestionKnowledgePoint
    linked_points = (await db.execute(select(KnowledgePoint.id, KnowledgePoint.name, QuestionKnowledgePoint.is_primary)
        .join(QuestionKnowledgePoint, QuestionKnowledgePoint.knowledge_point_id == KnowledgePoint.id)
        .where(QuestionKnowledgePoint.question_id == q.id))).all()
    from app.models.grammar import GrammarTopic
    grammar_points = (await db.execute(select(GrammarTopic.code, GrammarTopic.name).where(
        GrammarTopic.code.in_(content.get('grammar_topic_codes') or [])))).all()
    return dict(id=q.id, fingerprint=snapshot, independent_answer=previous['answer'], agrees=previous['agrees'],
                answer=answer, analysis=q.analysis, tested_rule=content.get('tested_rule'),
                micro_skill=content.get('micro_skill'), task_type=content.get('task_type'),
                distractor_diagnostics=content.get('distractor_diagnostics', {}),
                grammar_topics=[dict(code=row[0], name=row[1]) for row in grammar_points],
                source_rule=content.get('source_rule'), source_section=content.get('source_section'),
                knowledge_points=[dict(id=row[0],name=row[1],is_primary=row[2]) for row in linked_points])


@router.post('/review/{question_id}/decision')
async def review_pending_question(
    question_id: str, data: ReviewDecision, db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    from datetime import datetime, timezone
    from app.models.question import QuestionKnowledgePoint
    from app.services.number_grading import loads_dict, option_list
    from app.services.question_authoring import review_fingerprint
    q = await _pending_question(db, question_id)
    content = dict(loads_dict(q.content))
    review = dict(content.get('quality_review') or {})
    if data.decision == 'approve':
        snapshot = review_fingerprint(q)
        attempt = (review.get('attempts') or {}).get(current_user.id)
        if not attempt or data.fingerprint != snapshot or attempt.get('fingerprint') != snapshot:
            raise HTTPException(409, '须先对当前版本独立作答，修改过的题目须重新审核')
        if attempt.get('agrees') is False:
            raise HTTPException(400, '独立答案与预设答案不一致，请退回核查')
        if not all((data.context_sufficient, data.unique_answer, data.explanation_consistent, data.answer_supported)):
            raise HTTPException(400, '须确认语境充分、答案唯一、解析一致且规则有依据')
        issues = quality_errors(q.question_type, content, loads_dict(q.answer), q.analysis,
                                strict=content.get('authoring_version') == 2)
        if q.question_type == 'choice':
            keys = {chr(65+i) for i in range(len(option_list(content)))}
            if set(data.option_reviews) != keys or any(len(v.strip()) < 8 for v in data.option_reviews.values()):
                issues.append('请逐项填写每个选项的成立或排除理由（至少8字）')
        if q.source == 'ai_generate':
            linked = (await db.execute(select(QuestionKnowledgePoint).where(
                QuestionKnowledgePoint.question_id == q.id, QuestionKnowledgePoint.is_primary == True))).scalars().all()
            if len(linked) != 1 or (content.get('authoring_version') == 2 and linked[0].knowledge_point_id != content.get('knowledge_point_id')):
                issues.append('主要知识点关联与命题记录不一致')
            elif not (await db.scalar(select(KnowledgePoint.id).where(
                KnowledgePoint.id == linked[0].knowledge_point_id, KnowledgePoint.subject == q.subject))):
                issues.append('知识点不存在或与题目学科不一致')
        if q.source == 'grammar_curated' and content.get('authoring_version') == 2:
            from app.models.grammar import GrammarTopic
            code = content.get('primary_grammar_topic_code')
            if (q.subject != 'EN' or content.get('anchor_scope') != 'grammar_only'
                    or content.get('grammar_topic_codes') != [code]
                    or not await db.scalar(select(GrammarTopic.id).where(
                        GrammarTopic.code == code, GrammarTopic.level == 3, GrammarTopic.enabled == True))):
                issues.append('主要语法知识点不存在、未启用或关联不一致')
        if issues:
            raise HTTPException(400, '；'.join(issues))
        status, reason = 'active', None
    else:
        if len(data.note.strip()) < 8:
            raise HTTPException(400, '请说明退回原因（至少8字）')
        status, reason = 'disabled', '审核退回：' + data.note[:40]
    review.update(decision=data.decision, reviewer_id=current_user.id,
                  reviewed_at=datetime.now(timezone.utc).isoformat(), fingerprint=review_fingerprint(q),
                  option_reviews=data.option_reviews, note=data.note,
                  checks=dict(context_sufficient=data.context_sufficient, unique_answer=data.unique_answer,
                              explanation_consistent=data.explanation_consistent, answer_supported=data.answer_supported))
    content['quality_review'] = review
    await _persist_review(db, q, content, status, reason)
    return {'id': q.id, 'status': status}
