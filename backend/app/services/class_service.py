"""
Class service
"""
from typing import List, Optional
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models import Class, Student, Teacher, User
from app.schemas.class_ import ClassCreate, ClassUpdate


class ClassService:
    """Service for class operations"""
    
    @staticmethod
    async def get_list(
        db: AsyncSession,
        skip: int = 0,
        limit: int = 100,
        grade: Optional[int] = None,
        name: Optional[str] = None,
        teacher_id: Optional[str] = None,
    ) -> tuple[List[Class], int]:
        """Get class list with pagination"""
        query = select(Class)
        count_query = select(func.count(Class.id))
        
        if grade:
            query = query.where(Class.grade == grade)
            count_query = count_query.where(Class.grade == grade)
        if name:
            query = query.where(Class.name.contains(name))
            count_query = count_query.where(Class.name.contains(name))
        
        # Filter by teacher_id if provided
        if teacher_id:
            from app.models.class_ import class_teachers
            query = query.join(
                class_teachers, Class.id == class_teachers.c.class_id
            ).where(class_teachers.c.teacher_id == teacher_id)
            count_query = count_query.join(
                class_teachers, Class.id == class_teachers.c.class_id
            ).where(class_teachers.c.teacher_id == teacher_id)
        
        # Get total count
        total = await db.scalar(count_query)
        
        # Get paginated results
        query = query.order_by(Class.created_at.desc()).offset(skip).limit(limit)
        result = await db.execute(query)
        classes = result.scalars().all()
        
        # Get student and teacher counts
        class_list = []
        for c in classes:
            # Count students
            student_count = await db.scalar(
                select(func.count())
                .select_from(Class.students.property.secondary)
                .where(Class.students.property.secondary.c.class_id == c.id)
            )
            # Count teachers
            teacher_count = await db.scalar(
                select(func.count())
                .select_from(Class.teachers.property.secondary)
                .where(Class.teachers.property.secondary.c.class_id == c.id)
            )
            class_list.append({
                "id": c.id,
                "name": c.name,
                "grade": c.grade,
                "description": c.description,
                "created_at": c.created_at,
                "updated_at": c.updated_at,
                "student_count": student_count or 0,
                "teacher_count": teacher_count or 0,
            })
        
        return class_list, total or 0
    
    @staticmethod
    async def get_by_id(db: AsyncSession, class_id: str) -> Optional[Class]:
        """Get class by ID with relationships"""
        query = (
            select(Class)
            .options(selectinload(Class.students).selectinload(Student.user))
            .options(selectinload(Class.teachers).selectinload(Teacher.user))
            .where(Class.id == class_id)
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(db: AsyncSession, class_data: ClassCreate) -> Class:
        """Create a new class"""
        class_ = Class(**class_data.model_dump())
        db.add(class_)
        await db.commit()
        await db.refresh(class_)
        return class_
    
    @staticmethod
    async def update(db: AsyncSession, class_: Class, class_data: ClassUpdate) -> Class:
        """Update a class"""
        update_data = class_data.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(class_, field, value)
        await db.commit()
        await db.refresh(class_)
        return class_
    
    @staticmethod
    async def delete(db: AsyncSession, class_: Class) -> None:
        """Delete a class"""
        await db.delete(class_)
        await db.commit()
    
    @staticmethod
    async def add_students(db: AsyncSession, class_: Class, student_ids: List[str]) -> Class:
        """Add students to class"""
        students = await db.execute(
            select(Student).where(Student.id.in_(student_ids))
        )
        student_list = students.scalars().all()
        for student in student_list:
            if student not in class_.students:
                class_.students.append(student)
        await db.commit()
        await db.refresh(class_, ["students"])
        return class_
    
    @staticmethod
    async def remove_student(db: AsyncSession, class_: Class, student_id: str) -> Class:
        """Remove a student from class"""
        student = await db.get(Student, student_id)
        if student and student in class_.students:
            class_.students.remove(student)
            await db.commit()
        await db.refresh(class_, ["students"])
        return class_
    
    @staticmethod
    async def add_teachers(db: AsyncSession, class_: Class, teacher_ids: List[str]) -> Class:
        """Add teachers to class"""
        teachers = await db.execute(
            select(Teacher).where(Teacher.id.in_(teacher_ids))
        )
        teacher_list = teachers.scalars().all()
        for teacher in teacher_list:
            if teacher not in class_.teachers:
                class_.teachers.append(teacher)
        await db.commit()
        await db.refresh(class_, ["teachers"])
        return class_
    
    @staticmethod
    async def remove_teacher(db: AsyncSession, class_: Class, teacher_id: str) -> Class:
        """Remove a teacher from class"""
        teacher = await db.get(Teacher, teacher_id)
        if teacher and teacher in class_.teachers:
            class_.teachers.remove(teacher)
            await db.commit()
        await db.refresh(class_, ["teachers"])
        return class_
