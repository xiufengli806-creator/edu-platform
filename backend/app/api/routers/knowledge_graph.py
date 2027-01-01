"""
Knowledge Graph API - 知识图谱
提供知识点关系图谱数据（前置关系 + 共现关系），支持学生个人掌握着色与教师班级薄弱着色。
"""
import json
import re
import uuid
from collections import defaultdict
from typing import List, Optional

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func, and_, or_, case
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.deps import get_current_user, require_roles
from app.models.user import User, UserRole
from app.models.student import Student
from app.models.teacher import Teacher
from app.models.class_ import Class, class_students, class_teachers
from app.models.knowledge_point import KnowledgePoint, KnowledgePointPrerequisite
from app.models.question import QuestionKnowledgePoint, QuestionTag
from app.models.cognition import KnowledgePointMastery

router = APIRouter(prefix="/knowledge-graph", tags=["knowledge-graph"])

# ============ 数据模型 ============

LARGE_SUBJECT_THRESHOLD = 50  # 知识点数超过此阈值则需分档展示


class GraphNode(BaseModel):
    id: str
    name: str
    subject: str
    level: Optional[str] = None
    unit: Optional[str] = None
    dimension: Optional[str] = None
    category: Optional[str] = None  # 用于 ECharts 分组


class GraphEdge(BaseModel):
    source: str
    target: str
    edge_type: str  # prerequisite / cooccurrence
    weight: int = 1
    source_col: Optional[str] = None  # 'ai' / 'manual' for prerequisite


class GraphResponse(BaseModel):
    nodes: List[GraphNode]
    edges: List[GraphEdge]
    levels: Optional[List[str]] = None  # 可用档位列表（大数据学科）
    categories: List[str] = []  # 分组名列表


# ============ 辅助函数 ============

async def _get_student(db: AsyncSession, current_user: User) -> Student:
    result = await db.execute(select(Student).where(Student.user_id == current_user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return student


async def _get_teacher(db: AsyncSession, current_user: User) -> Teacher:
    result = await db.execute(select(Teacher).where(Teacher.user_id == current_user.id))
    teacher = result.scalar_one_or_none()
    if not teacher:
        raise HTTPException(status_code=404, detail="Teacher profile not found")
    return teacher


async def _get_kp_nodes(db: AsyncSession, subject: str, level: Optional[str] = None) -> List[KnowledgePoint]:
    """按学科/档位获取知识点列表"""
    query = select(KnowledgePoint).where(KnowledgePoint.subject == subject)
    if level:
        query = query.where(KnowledgePoint.level == level)
    result = await db.execute(query.order_by(KnowledgePoint.unit, KnowledgePoint.name))
    return list(result.scalars().all())


async def _get_prerequisite_edges(db: AsyncSession, kp_ids: List[str]) -> List[GraphEdge]:
    """获取指定知识点范围内的前置关系边"""
    if not kp_ids:
        return []
    result = await db.execute(
        select(KnowledgePointPrerequisite).where(
            and_(
                KnowledgePointPrerequisite.kp_id.in_(kp_ids),
                KnowledgePointPrerequisite.prerequisite_kp_id.in_(kp_ids),
            )
        )
    )
    prereqs = result.scalars().all()
    edges = []
    for p in prereqs:
        source_val = getattr(p, 'source', None) or 'manual'
        edges.append(GraphEdge(
            source=p.prerequisite_kp_id,
            target=p.kp_id,
            edge_type="prerequisite",
            weight=1,
            source_col=source_val,
        ))
    return edges


async def _get_cooccurrence_edges(db: AsyncSession, kp_ids: List[str]) -> List[GraphEdge]:
    """计算共现关系：从同一题目关联多个知识点得出共现对"""
    if not kp_ids:
        return []
    kp_set = set(kp_ids)

    # 从 question_knowledge_points 查同一 question_id 关联的多个 kp
    result = await db.execute(
        select(QuestionKnowledgePoint.question_id, QuestionKnowledgePoint.knowledge_point_id).where(
            QuestionKnowledgePoint.knowledge_point_id.in_(kp_ids)
        )
    )
    qkp_rows = result.all()

    # 辅助: 从 question_tags 补充
    result2 = await db.execute(
        select(QuestionTag.question_id, QuestionTag.knowledge_point_id).where(
            QuestionTag.knowledge_point_id.in_(kp_ids)
        )
    )
    qt_rows = result2.all()

    # 合并 question->kp 映射
    q_to_kps = defaultdict(set)
    for q_id, kp_id in qkp_rows:
        q_to_kps[q_id].add(kp_id)
    for q_id, kp_id in qt_rows:
        q_to_kps[q_id].add(kp_id)

    # 生成共现对
    pair_count = defaultdict(int)
    for kps in q_to_kps.values():
        filtered = [k for k in kps if k in kp_set]
        if len(filtered) < 2:
            continue
        filtered.sort()
        for i in range(len(filtered)):
            for j in range(i + 1, len(filtered)):
                pair_count[(filtered[i], filtered[j])] += 1

    edges = []
    for (a, b), count in pair_count.items():
        edges.append(GraphEdge(
            source=a,
            target=b,
            edge_type="cooccurrence",
            weight=count,
        ))
    return edges


def _determine_category(kp: KnowledgePoint) -> str:
    """根据学科特点确定节点分组"""
    if kp.subject == "MA":
        return kp.unit or "其他"
    elif kp.subject == "EN":
        return kp.dimension or "其他"
    else:
        return kp.unit or kp.dimension or "其他"


_GRADE_ORDER = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6}


def _level_sort_key(level: str) -> tuple:
    """按教学顺序排序档位: 一年上 < 一年下 < 二年上 < ..."""
    if not level:
        return (99, 9, "")
    grade = _GRADE_ORDER.get(level[0], 50)
    semester = 0 if level.endswith("上") else 1
    return (grade, semester, level)


async def _get_level_list(db: AsyncSession, subject: str) -> List[dict]:
    """获取学科的档位清单（按教学顺序排序）"""
    level_result = await db.execute(
        select(KnowledgePoint.level, func.count()).where(
            KnowledgePoint.subject == subject
        ).group_by(KnowledgePoint.level)
    )
    levels = [{"level": row[0], "count": row[1]} for row in level_result.all() if row[0]]
    levels.sort(key=lambda x: _level_sort_key(x["level"]))
    return levels


@router.get("/atlas")
async def get_knowledge_atlas(
    subject: str = Query(..., pattern="^(MA|ZH|EN)$"),
    grade: Optional[int] = Query(None, ge=1, le=12),
    include_mastery: bool = Query(False),
    stage: str = Query('primary', pattern='^(primary|junior|senior)$'),
    region_id: Optional[str] = Query(None, description="考区 ID，缺省取学生档案"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """分层知识地图。小学请求不返回七年级及以上目录。按考区切换教材档案。"""
    from app.services.knowledge_atlas_service import get_atlas
    from app.models.student import Student
    from app.services import policy_service as pol
    rid = region_id
    if not rid:
        st = (
            await db.execute(select(Student).where(Student.user_id == current_user.id))
        ).scalar_one_or_none()
        rid = (st.region_id if st else None) or pol.default_region_id()
    return await get_atlas(
        db, subject, current_user.id, grade, include_mastery, stage, region_id=rid
    )


# ============ 图结构接口 ============

@router.get("")
async def get_graph_structure(
    subject: str = Query(..., description="学科: EN/ZH/MA"),
    level: Optional[str] = Query(None, description="年级学期档位(仅大数据学科需要)"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取知识图谱结构（节点+边），学科自适应"""
    # 先看该学科知识点总数
    count_result = await db.execute(
        select(func.count()).select_from(KnowledgePoint).where(KnowledgePoint.subject == subject)
    )
    total = count_result.scalar() or 0

    # 大数据学科且没指定 level，返回档位列表让前端选
    if total > LARGE_SUBJECT_THRESHOLD and not level:
        levels = await _get_level_list(db, subject)
        return {"needs_level_selection": True, "levels": levels, "total": total}

    # 获取节点
    kp_list = await _get_kp_nodes(db, subject, level)
    kp_ids = [kp.id for kp in kp_list]

    # 获取边
    prereq_edges = await _get_prerequisite_edges(db, kp_ids)
    cooccur_edges = await _get_cooccurrence_edges(db, kp_ids)

    # 构造节点 & 分组
    categories_set = set()
    nodes = []
    for kp in kp_list:
        cat = _determine_category(kp)
        categories_set.add(cat)
        nodes.append(GraphNode(
            id=kp.id,
            name=kp.name,
            subject=kp.subject,
            level=kp.level,
            unit=kp.unit,
            dimension=kp.dimension,
            category=cat,
        ))

    return {
        "needs_level_selection": False,
        "nodes": [n.dict() for n in nodes],
        "edges": [e.dict() for e in prereq_edges + cooccur_edges],
        "categories": sorted(categories_set),
        "total": len(nodes),
    }


# ============ 学生个人叠加 ============

@router.get("/my")
async def get_my_graph(
    subject: str = Query(..., description="学科: EN/ZH/MA"),
    level: Optional[str] = Query(None, description="年级学期档位"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """学生个人图谱：节点含掌握状态着色"""
    student = await _get_student(db, current_user)

    # 获取基础图结构
    kp_list = await _get_kp_nodes(db, subject, level)

    # 大学科无level时返回档位列表
    if len(kp_list) > LARGE_SUBJECT_THRESHOLD and not level:
        levels = await _get_level_list(db, subject)
        return {"needs_level_selection": True, "levels": levels}

    kp_ids = [kp.id for kp in kp_list]

    # 获取该学生的掌握状态（展示层含时间衰减：真会超过保鲜期降为"该复习"）
    mastery_result = await db.execute(
        select(KnowledgePointMastery).where(
            and_(
                KnowledgePointMastery.student_id == student.id,
                KnowledgePointMastery.knowledge_point_id.in_(kp_ids),
            )
        )
    )
    from app.services.mastery_service import MasteryService
    mastery_map = {}
    for m in mastery_result.scalars().all():
        status, decayed = MasteryService.display_status(m)
        mastery_map[m.knowledge_point_id] = (status, decayed)

    # 获取边
    prereq_edges = await _get_prerequisite_edges(db, kp_ids)
    cooccur_edges = await _get_cooccurrence_edges(db, kp_ids)

    # 构造节点
    categories_set = set()
    nodes = []
    status_counts = {"mastered": 0, "false_mastery": 0, "fuzzy": 0, "blank": 0, "untested": 0}
    for kp in kp_list:
        cat = _determine_category(kp)
        categories_set.add(cat)
        status, decayed = mastery_map.get(kp.id, ("untested", False))
        if status in status_counts:
            status_counts[status] += 1
        nodes.append({
            "id": kp.id,
            "name": kp.name,
            "subject": kp.subject,
            "level": kp.level,
            "unit": kp.unit,
            "dimension": kp.dimension,
            "category": cat,
            "mastery_status": status,
            "decayed": decayed,
        })

    return {
        "needs_level_selection": False,
        "nodes": nodes,
        "edges": [e.dict() for e in prereq_edges + cooccur_edges],
        "categories": sorted(categories_set),
        "status_counts": status_counts,
        "total": len(nodes),
        "student_grade": student.grade,
    }


# ============ 教师班级叠加 ============

@router.get("/class/{class_id}")
async def get_class_graph(
    class_id: str,
    subject: str = Query(..., description="学科: EN/ZH/MA"),
    level: Optional[str] = Query(None, description="年级学期档位"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """教师班级图谱：节点含班级薄弱度着色"""
    # 验证教师身份
    if current_user.role not in [UserRole.TEACHER.value, UserRole.SUPERADMIN.value, UserRole.ADMIN.value]:
        raise HTTPException(status_code=403, detail="Only teachers can access this endpoint")

    # 验证班级存在
    cls = await db.get(Class, class_id)
    if not cls:
        raise HTTPException(status_code=404, detail="Class not found")

    # 获取班级学生ID列表
    stu_result = await db.execute(
        select(class_students.c.student_id).where(class_students.c.class_id == class_id)
    )
    student_ids = [row[0] for row in stu_result.all()]

    # 获取基础图结构
    kp_list = await _get_kp_nodes(db, subject, level)

    if len(kp_list) > LARGE_SUBJECT_THRESHOLD and not level:
        levels = await _get_level_list(db, subject)
        return {"needs_level_selection": True, "levels": levels}

    kp_ids = [kp.id for kp in kp_list]

    # 聚合班级掌握数据
    weak_map = {}  # kp_id -> weak_level
    if student_ids and kp_ids:
        mastery_result = await db.execute(
            select(
                KnowledgePointMastery.knowledge_point_id,
                func.count().label("total_students"),
                func.sum(
                    case(
                        (KnowledgePointMastery.status == "false_mastery", 1),
                        else_=0
                    )
                ).label("false_mastery_count"),
                func.sum(
                    case(
                        (KnowledgePointMastery.status.in_(["fuzzy", "blank"]), 1),
                        else_=0
                    )
                ).label("weak_count"),
            ).where(
                and_(
                    KnowledgePointMastery.student_id.in_(student_ids),
                    KnowledgePointMastery.knowledge_point_id.in_(kp_ids),
                )
            ).group_by(KnowledgePointMastery.knowledge_point_id)
        )
        for row in mastery_result.all():
            kp_id = row[0]
            total_stu = row[1] or 1
            false_mastery_count = row[2] or 0
            weak_count = row[3] or 0
            # 薄弱等级判定
            weak_ratio = (false_mastery_count + weak_count) / total_stu
            if weak_ratio > 0.5:
                weak_map[kp_id] = "severe"
            elif weak_ratio > 0.25:
                weak_map[kp_id] = "mild"
            else:
                weak_map[kp_id] = "none"

    # 获取边
    prereq_edges = await _get_prerequisite_edges(db, kp_ids)
    cooccur_edges = await _get_cooccurrence_edges(db, kp_ids)

    # 构造节点
    categories_set = set()
    nodes = []
    for kp in kp_list:
        cat = _determine_category(kp)
        categories_set.add(cat)
        nodes.append({
            "id": kp.id,
            "name": kp.name,
            "subject": kp.subject,
            "level": kp.level,
            "unit": kp.unit,
            "dimension": kp.dimension,
            "category": cat,
            "weak_level": weak_map.get(kp.id, "none"),
        })

    return {
        "needs_level_selection": False,
        "nodes": nodes,
        "edges": [e.dict() for e in prereq_edges + cooccur_edges],
        "categories": sorted(categories_set),
        "class_name": cls.name,
        "student_count": len(student_ids),
        "total": len(nodes),
    }


# ============ AI 前置关系建议 ============

class AISuggestRequest(BaseModel):
    subject: str = Field(..., description="学科: EN/ZH/MA")
    level: Optional[str] = Field(None, description="年级学期档位（大数据学科可选）")


class PrerequisitePair(BaseModel):
    kp_name: str
    prerequisite_name: str
    kp_id: Optional[str] = None
    prerequisite_id: Optional[str] = None


class BulkConfirmRequest(BaseModel):
    pairs: List[dict] = Field(..., description="[{kp_id, prerequisite_kp_id}, ...]")


@router.post("/prerequisites/ai-suggest")
async def ai_suggest_prerequisites(
    data: AISuggestRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """AI 辅助生成前置关系建议（不落库，供教师校对）"""
    if current_user.role not in [UserRole.TEACHER.value, UserRole.SUPERADMIN.value, UserRole.ADMIN.value]:
        raise HTTPException(status_code=403, detail="Only teachers/admin can use this feature")

    if not settings.AI_API_KEY:
        raise HTTPException(status_code=500, detail="AI_API_KEY 未配置")

    # 获取知识点列表
    kp_list = await _get_kp_nodes(db, data.subject, data.level)
    if len(kp_list) == 0:
        raise HTTPException(status_code=404, detail="该范围内没有知识点")

    # 构建名称映射
    name_to_id = {kp.name: kp.id for kp in kp_list}
    kp_names = [kp.name for kp in kp_list]

    # 构建 prompt
    subject_desc = {"MA": "小学数学", "EN": "小学英语", "ZH": "小学语文"}.get(data.subject, data.subject)
    level_desc = f"（{data.level}）" if data.level else ""
    names_str = "、".join(kp_names)

    prompt = f"""你是一位资深{subject_desc}教研专家。以下是{subject_desc}{level_desc}的知识点列表：

{names_str}

请分析这些知识点之间的前置依赖关系（即学习知识点A之前，需要先掌握知识点B），输出合理的前置关系配对。

要求：
1. 只输出确定性强的前置关系（学习A必须以B为基础）
2. 每个知识点最多有2-3个前置
3. 避免自循环或间接循环
4. 严格使用上面列表中的知识点名称

请严格按以下JSON格式输出：
```json
[
  {{"kp_name": "知识点A名称", "prerequisite_name": "前置知识点B名称"}},
  ...
]
```"""

    try:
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
                        {"role": "system", "content": f"你是一位资深{subject_desc}教研专家，擅长知识体系与学习路径分析。请严格按JSON格式输出。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.3,
                    "max_tokens": 4000,
                },
            )
            if response.status_code != 200:
                raise HTTPException(status_code=502, detail=f"AI API error: {response.status_code}")

            ai_content = response.json()["choices"][0]["message"]["content"]
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail="AI API 超时")

    # 解析 JSON
    json_match = re.search(r'```json\s*([\s\S]*?)\s*```', ai_content)
    json_str = json_match.group(1) if json_match else ai_content.strip()
    json_str = re.sub(r'^```\w*\n?', '', json_str)
    json_str = re.sub(r'\n?```$', '', json_str)

    try:
        pairs_raw = json.loads(json_str)
    except json.JSONDecodeError:
        raise HTTPException(status_code=502, detail="AI 返回格式无法解析")

    # 匹配ID
    suggestions = []
    for pair in pairs_raw:
        kp_name = pair.get("kp_name", "")
        prereq_name = pair.get("prerequisite_name", "")
        suggestions.append({
            "kp_name": kp_name,
            "prerequisite_name": prereq_name,
            "kp_id": name_to_id.get(kp_name),
            "prerequisite_id": name_to_id.get(prereq_name),
            "matched": kp_name in name_to_id and prereq_name in name_to_id,
        })

    matched_count = sum(1 for s in suggestions if s["matched"])
    return {
        "suggestions": suggestions,
        "total": len(suggestions),
        "matched": matched_count,
        "unmatched": len(suggestions) - matched_count,
    }


@router.post("/prerequisites/bulk-confirm")
async def bulk_confirm_prerequisites(
    data: BulkConfirmRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """批量确认前置关系（教师勾选后写入）"""
    if current_user.role not in [UserRole.TEACHER.value, UserRole.SUPERADMIN.value, UserRole.ADMIN.value]:
        raise HTTPException(status_code=403, detail="Only teachers/admin can use this feature")

    created = 0
    skipped = 0
    errors = []

    for pair in data.pairs:
        kp_id = pair.get("kp_id")
        prereq_id = pair.get("prerequisite_kp_id")
        if not kp_id or not prereq_id:
            errors.append("缺少 kp_id 或 prerequisite_kp_id")
            continue
        if kp_id == prereq_id:
            errors.append(f"自循环: {kp_id}")
            continue

        # 检查重复
        existing = await db.execute(
            select(KnowledgePointPrerequisite).where(
                and_(
                    KnowledgePointPrerequisite.kp_id == kp_id,
                    KnowledgePointPrerequisite.prerequisite_kp_id == prereq_id,
                )
            )
        )
        if existing.scalar_one_or_none():
            skipped += 1
            continue

        prereq = KnowledgePointPrerequisite(
            id=str(uuid.uuid4()),
            kp_id=kp_id,
            prerequisite_kp_id=prereq_id,
            source="ai",
        )
        db.add(prereq)
        created += 1

    await db.commit()
    return {"created": created, "skipped": skipped, "errors": errors}
