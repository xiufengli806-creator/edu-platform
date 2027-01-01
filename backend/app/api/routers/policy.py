"""Policy / exam-region APIs (学习发展框架 §7 information layer)."""
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_active_user, get_current_student
from app.models.student import Student
from app.models.user import User
from app.services import policy_service as pol

router = APIRouter(prefix="/policy", tags=["政策考区"])


class RegionUpdateBody(BaseModel):
    region_id: str = Field(..., description="考区 ID，如 cn-jl-liaoyuan")
    year_id: Optional[str] = Field(None, description="生效学年，默认 2025-2026")


async def _student_row(db: AsyncSession, user: User) -> Student:
    result = await db.execute(select(Student).where(Student.user_id == user.id))
    student = result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student profile not found")
    return student


async def _ensure_default_region(db: AsyncSession, student: Student) -> Student:
    """Lazy-write default 辽源 + 2025-2026 when student has no region binding."""
    changed = False
    if not student.region_id:
        student.region_id = pol.default_region_id()
        changed = True
    if not student.region_year_id:
        student.region_year_id = pol.default_year_id()
        changed = True
    if changed:
        await db.commit()
        await db.refresh(student)
    return student


@router.get("/regions")
async def api_list_regions(
    current_user: User = Depends(get_current_active_user),
):
    return {
        "default_region_id": pol.default_region_id(),
        "regions": pol.list_regions(),
        "academic_years": pol.list_academic_years(),
        "exam_types": pol.list_exam_types(),
    }


@router.get("/national-principles")
async def api_national_principles(
    current_user: User = Depends(get_current_active_user),
):
    return pol.get_national_principles()


@router.get("/profiles")
async def api_list_profiles(
    region_id: Optional[str] = None,
    exam_type_id: Optional[str] = None,
    year_id: Optional[str] = None,
    status: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
):
    return {"items": pol.list_profiles(region_id, exam_type_id, year_id, status)}


@router.get("/profiles/{profile_id}")
async def api_get_profile(
    profile_id: str,
    current_user: User = Depends(get_current_active_user),
):
    p = pol.get_profile(profile_id)
    if not p:
        raise HTTPException(status_code=404, detail="Profile not found")
    return p


@router.get("/resolve")
async def api_resolve_profile(
    region_id: Optional[str] = None,
    exam_type_id: Optional[str] = Query(
        None, description="显式考试类型；缺省按学生年级自动选择"
    ),
    year_id: Optional[str] = Query(None, description="学年，缺省学生绑定或 2025-2026"),
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    student = await _ensure_default_region(db, await _student_row(db, current_user))
    rid = region_id or student.region_id or pol.default_region_id()
    yid = year_id or student.region_year_id or pol.default_year_id()
    resolved = pol.resolve_profile_for_grade(
        rid, grade=student.grade, year_id=yid, exam_type_id=exam_type_id
    )
    return {
        "region_id": resolved["region_id"],
        "year_id": resolved["year_id"],
        "exam_type_id": resolved["exam_type_id"],
        "profile_id": resolved.get("profile_id"),
        "source": resolved.get("source"),
        "grade": student.grade,
        "profile": resolved.get("profile"),
        "region": pol.get_region(rid),
    }


@router.get("/me/region")
async def api_my_region(
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    student = await _ensure_default_region(db, await _student_row(db, current_user))
    rid = student.region_id or pol.default_region_id()
    yid = student.region_year_id or pol.default_year_id()
    by_grade = pol.resolve_profile_for_grade(rid, grade=student.grade, year_id=yid)
    return {
        "region_id": rid,
        "year_id": yid,
        "grade": student.grade,
        "region": pol.get_region(rid),
        "resolved": by_grade,
        "resolved_zhongkao": pol.resolve_active_profile(rid, "zhongkao", yid),
        "resolved_gaokao": pol.resolve_active_profile(rid, "gaokao", yid),
        "resolved_primary": pol.get_profile(pol.PRIMARY_PROFILE_ID),
    }


@router.patch("/me/region")
async def api_set_my_region(
    body: RegionUpdateBody,
    current_user: User = Depends(get_current_student),
    db: AsyncSession = Depends(get_db),
):
    if not pol.get_region(body.region_id):
        raise HTTPException(status_code=400, detail="Unknown region_id")
    student = await _student_row(db, current_user)
    student.region_id = body.region_id
    student.region_year_id = body.year_id or student.region_year_id or pol.default_year_id()
    await db.commit()
    await db.refresh(student)
    return {
        "region_id": student.region_id,
        "year_id": student.region_year_id,
        "region": pol.get_region(student.region_id),
    }


@router.get("/scope-bindings")
async def api_scope_bindings(
    profile_id: Optional[str] = None,
    scope_tag: Optional[str] = None,
    mapping_status: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
):
    return {
        "items": pol.list_scope_bindings(profile_id, scope_tag, mapping_status),
    }
