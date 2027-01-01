"""
Classes API router
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_admin, get_current_user, get_current_teacher
from app.models import User, Class
from app.schemas.class_ import (
    ClassCreate, ClassUpdate, ClassResponse, ClassDetail,
    ClassAddStudents, ClassAddTeachers, StudentBrief, TeacherBrief
)
from app.services.class_service import ClassService

router = APIRouter(prefix="/classes", tags=["classes"])


@router.get("/my-classes")
async def get_my_classes(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_teacher),
):
    """Get classes for current teacher"""
    from app.models.teacher import Teacher
    from app.models.class_ import class_teachers
    
    result = await db.execute(
        select(Teacher).where(Teacher.user_id == current_user.id)
    )
    teacher = result.scalar_one_or_none()
    if not teacher:
        return []
    
    # Get classes for this teacher
    result = await db.execute(
        select(Class)
        .join(class_teachers, Class.id == class_teachers.c.class_id)
        .where(class_teachers.c.teacher_id == teacher.id)
    )
    classes = result.scalars().all()
    
    return [
        {
            "id": c.id,
            "name": c.name,
            "grade": c.grade,
            "description": c.description,
            "created_at": c.created_at,
            "updated_at": c.updated_at,
        }
        for c in classes
    ]


@router.get("", response_model=dict)
async def list_classes(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    grade: Optional[int] = None,
    name: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all classes (admin sees all, teacher sees their classes)"""
    skip = (page - 1) * page_size
    
    # Admin sees all classes, teacher sees only their classes
    teacher_id = None
    if current_user.role == "teacher":
        from app.models.teacher import Teacher
        result = await db.execute(
            select(Teacher).where(Teacher.user_id == current_user.id)
        )
        teacher = result.scalar_one_or_none()
        if teacher:
            teacher_id = teacher.id
        else:
            # Teacher has no profile, return empty list
            return {
                "items": [],
                "total": 0,
                "page": page,
                "page_size": page_size,
                "pages": 0,
            }
    elif current_user.role == "student":
        # Students don't have access to list classes
        raise HTTPException(status_code=403, detail="Students cannot access class list")
    
    classes, total = await ClassService.get_list(
        db, skip=skip, limit=page_size, grade=grade, name=name, teacher_id=teacher_id
    )
    return {
        "items": classes,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": (total + page_size - 1) // page_size if total > 0 else 0,
    }


@router.post("", response_model=ClassResponse, status_code=status.HTTP_201_CREATED)
async def create_class(
    class_data: ClassCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Create a new class (admin only)"""
    class_ = await ClassService.create(db, class_data)
    return ClassResponse(
        id=class_.id,
        name=class_.name,
        grade=class_.grade,
        description=class_.description,
        created_at=class_.created_at,
        updated_at=class_.updated_at,
        student_count=0,
        teacher_count=0,
    )


@router.get("/{class_id}", response_model=ClassDetail)
async def get_class(
    class_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Get class by ID with students and teachers (admin only)"""
    class_ = await ClassService.get_by_id(db, class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")
    
    students = [
        StudentBrief(
            id=s.id,
            user_id=s.user_id,
            username=s.user.username,
            real_name=s.user.real_name,
            grade=s.grade,
            student_number=s.student_number,
        )
        for s in class_.students
    ]
    
    teachers = [
        TeacherBrief(
            id=t.id,
            user_id=t.user_id,
            username=t.user.username,
            real_name=t.user.real_name,
            subjects=t.subjects,
        )
        for t in class_.teachers
    ]
    
    return ClassDetail(
        id=class_.id,
        name=class_.name,
        grade=class_.grade,
        description=class_.description,
        created_at=class_.created_at,
        updated_at=class_.updated_at,
        student_count=len(students),
        teacher_count=len(teachers),
        students=students,
        teachers=teachers,
    )


@router.patch("/{class_id}", response_model=ClassResponse)
async def update_class(
    class_id: str,
    class_data: ClassUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Update a class (admin only)"""
    class_ = await ClassService.get_by_id(db, class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")
    
    updated_class = await ClassService.update(db, class_, class_data)
    return ClassResponse(
        id=updated_class.id,
        name=updated_class.name,
        grade=updated_class.grade,
        description=updated_class.description,
        created_at=updated_class.created_at,
        updated_at=updated_class.updated_at,
        student_count=len(updated_class.students) if hasattr(updated_class, 'students') else 0,
        teacher_count=len(updated_class.teachers) if hasattr(updated_class, 'teachers') else 0,
    )


@router.delete("/{class_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_class(
    class_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Delete a class (admin only)"""
    class_ = await ClassService.get_by_id(db, class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")
    await ClassService.delete(db, class_)


@router.post("/{class_id}/students", response_model=ClassDetail)
async def add_students_to_class(
    class_id: str,
    data: ClassAddStudents,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Add students to a class (admin only)"""
    class_ = await ClassService.get_by_id(db, class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")
    
    class_ = await ClassService.add_students(db, class_, data.student_ids)
    
    # Refresh to get updated relationships
    class_ = await ClassService.get_by_id(db, class_id)
    
    students = [
        StudentBrief(
            id=s.id,
            user_id=s.user_id,
            username=s.user.username,
            real_name=s.user.real_name,
            grade=s.grade,
            student_number=s.student_number,
        )
        for s in class_.students
    ]
    
    teachers = [
        TeacherBrief(
            id=t.id,
            user_id=t.user_id,
            username=t.user.username,
            real_name=t.user.real_name,
            subjects=t.subjects,
        )
        for t in class_.teachers
    ]
    
    return ClassDetail(
        id=class_.id,
        name=class_.name,
        grade=class_.grade,
        description=class_.description,
        created_at=class_.created_at,
        updated_at=class_.updated_at,
        student_count=len(students),
        teacher_count=len(teachers),
        students=students,
        teachers=teachers,
    )


@router.delete("/{class_id}/students/{student_id}", response_model=ClassDetail)
async def remove_student_from_class(
    class_id: str,
    student_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Remove a student from a class (admin only)"""
    class_ = await ClassService.get_by_id(db, class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")
    
    class_ = await ClassService.remove_student(db, class_, student_id)
    
    # Refresh to get updated relationships
    class_ = await ClassService.get_by_id(db, class_id)
    
    students = [
        StudentBrief(
            id=s.id,
            user_id=s.user_id,
            username=s.user.username,
            real_name=s.user.real_name,
            grade=s.grade,
            student_number=s.student_number,
        )
        for s in class_.students
    ]
    
    teachers = [
        TeacherBrief(
            id=t.id,
            user_id=t.user_id,
            username=t.user.username,
            real_name=t.user.real_name,
            subjects=t.subjects,
        )
        for t in class_.teachers
    ]
    
    return ClassDetail(
        id=class_.id,
        name=class_.name,
        grade=class_.grade,
        description=class_.description,
        created_at=class_.created_at,
        updated_at=class_.updated_at,
        student_count=len(students),
        teacher_count=len(teachers),
        students=students,
        teachers=teachers,
    )


@router.post("/{class_id}/teachers", response_model=ClassDetail)
async def add_teachers_to_class(
    class_id: str,
    data: ClassAddTeachers,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Add teachers to a class (admin only)"""
    class_ = await ClassService.get_by_id(db, class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")
    
    class_ = await ClassService.add_teachers(db, class_, data.teacher_ids)
    
    # Refresh to get updated relationships
    class_ = await ClassService.get_by_id(db, class_id)
    
    students = [
        StudentBrief(
            id=s.id,
            user_id=s.user_id,
            username=s.user.username,
            real_name=s.user.real_name,
            grade=s.grade,
            student_number=s.student_number,
        )
        for s in class_.students
    ]
    
    teachers = [
        TeacherBrief(
            id=t.id,
            user_id=t.user_id,
            username=t.user.username,
            real_name=t.user.real_name,
            subjects=t.subjects,
        )
        for t in class_.teachers
    ]
    
    return ClassDetail(
        id=class_.id,
        name=class_.name,
        grade=class_.grade,
        description=class_.description,
        created_at=class_.created_at,
        updated_at=class_.updated_at,
        student_count=len(students),
        teacher_count=len(teachers),
        students=students,
        teachers=teachers,
    )


@router.delete("/{class_id}/teachers/{teacher_id}", response_model=ClassDetail)
async def remove_teacher_from_class(
    class_id: str,
    teacher_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Remove a teacher from a class (admin only)"""
    class_ = await ClassService.get_by_id(db, class_id)
    if not class_:
        raise HTTPException(status_code=404, detail="Class not found")
    
    class_ = await ClassService.remove_teacher(db, class_, teacher_id)
    
    # Refresh to get updated relationships
    class_ = await ClassService.get_by_id(db, class_id)
    
    students = [
        StudentBrief(
            id=s.id,
            user_id=s.user_id,
            username=s.user.username,
            real_name=s.user.real_name,
            grade=s.grade,
            student_number=s.student_number,
        )
        for s in class_.students
    ]
    
    teachers = [
        TeacherBrief(
            id=t.id,
            user_id=t.user_id,
            username=t.user.username,
            real_name=t.user.real_name,
            subjects=t.subjects,
        )
        for t in class_.teachers
    ]
    
    return ClassDetail(
        id=class_.id,
        name=class_.name,
        grade=class_.grade,
        description=class_.description,
        created_at=class_.created_at,
        updated_at=class_.updated_at,
        student_count=len(students),
        teacher_count=len(teachers),
        students=students,
        teachers=teachers,
    )
