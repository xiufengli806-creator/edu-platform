"""
Parent router for parent functionality
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User, UserRole
from app.models.parent import Parent
from app.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/parent", tags=["parent"])


@router.get("/children")
async def get_my_children(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get all children linked to current parent"""
    if current_user.role not in [UserRole.PARENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only parents can access this endpoint")

    # Get parent profile
    result = await db.execute(
        select(Parent).where(Parent.user_id == current_user.id)
    )
    parent = result.scalar_one_or_none()
    if not parent:
        raise HTTPException(status_code=404, detail="Parent profile not found")

    children = await AnalyticsService.get_parent_children(db, parent.id)
    return {"children": children}


@router.post("/bind")
async def bind_student(
    student_username: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Bind a student to current parent by student username"""
    if current_user.role not in [UserRole.PARENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only parents can access this endpoint")

    # Get parent profile
    result = await db.execute(
        select(Parent).where(Parent.user_id == current_user.id)
    )
    parent = result.scalar_one_or_none()
    if not parent:
        raise HTTPException(status_code=404, detail="Parent profile not found")

    result = await AnalyticsService.bind_child(db, parent.id, student_username)
    
    if not result["success"]:
        raise HTTPException(status_code=400, detail=result["message"])
    
    return result


@router.delete("/unbind/{student_id}")
async def unbind_student(
    student_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Unbind a student from current parent"""
    if current_user.role not in [UserRole.PARENT.value, UserRole.SUPERADMIN.value]:
        raise HTTPException(status_code=403, detail="Only parents can access this endpoint")

    # Get parent profile
    result = await db.execute(
        select(Parent).where(Parent.user_id == current_user.id)
    )
    parent = result.scalar_one_or_none()
    if not parent:
        raise HTTPException(status_code=404, detail="Parent profile not found")

    # Find student
    from app.models.student import Student
    student_result = await db.execute(
        select(Student).where(Student.id == student_id)
    )
    student = student_result.scalar_one_or_none()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    # Check if bound
    if student not in parent.students:
        raise HTTPException(status_code=400, detail="Student is not bound to you")

    # Unbind
    parent.students.remove(student)
    await db.commit()

    return {"success": True, "message": "解绑成功"}
