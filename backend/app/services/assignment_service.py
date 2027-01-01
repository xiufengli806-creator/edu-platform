"""
Assignment service for homework management
"""
from typing import List, Optional, Tuple
from decimal import Decimal
from datetime import datetime
from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.assignment import Assignment, AssignmentStatus
from app.models.exam import Exam, ExamQuestion
from app.models.class_ import Class
from app.models.student import Student
from app.models.user import User
from app.models.class_ import class_students
from app.schemas.assignment import (
    AssignmentCreate,
    AssignmentUpdate,
)


class AssignmentService:
    """Service for assignment operations"""
    
    @staticmethod
    async def get_list(
        db: AsyncSession,
        page: int = 1,
        page_size: int = 10,
        status: Optional[str] = None,
        class_id: Optional[str] = None,
        created_by: Optional[str] = None,
    ) -> Tuple[List[Assignment], int]:
        """Get assignment list with pagination and filters"""
        query = select(Assignment).options(
            selectinload(Assignment.exam),
            selectinload(Assignment.class_),
        )
        count_query = select(func.count(Assignment.id))
        
        # Apply filters
        conditions = []
        if status:
            conditions.append(Assignment.status == status)
        if class_id:
            conditions.append(Assignment.class_id == class_id)
        if created_by:
            conditions.append(Assignment.created_by == created_by)
        
        if conditions:
            query = query.where(and_(*conditions))
            count_query = count_query.where(and_(*conditions))
        
        # Get total count
        total = await db.scalar(count_query) or 0
        
        # Get paginated results
        offset = (page - 1) * page_size
        query = query.order_by(Assignment.created_at.desc()).offset(offset).limit(page_size)
        result = await db.execute(query)
        assignments = result.scalars().all()
        
        return list(assignments), total
    
    @staticmethod
    async def get_by_id(db: AsyncSession, assignment_id: str) -> Optional[Assignment]:
        """Get assignment by ID with relationships"""
        result = await db.execute(
            select(Assignment)
            .options(
                selectinload(Assignment.exam).selectinload(Exam.questions).selectinload(ExamQuestion.question),
                selectinload(Assignment.class_),
                selectinload(Assignment.creator),
            )
            .where(Assignment.id == assignment_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def create(
        db: AsyncSession,
        data: AssignmentCreate,
        created_by: str,
    ) -> Assignment:
        """Create a new assignment"""
        # Get exam to copy total_score
        exam = await db.get(Exam, data.exam_id)
        if not exam:
            raise ValueError("Exam not found")
        
        # Get class to count students
        class_ = await db.get(Class, data.class_id)
        if not class_:
            raise ValueError("Class not found")
        
        # Count students in class
        student_count = await db.scalar(
            select(func.count()).select_from(class_students).where(
                class_students.c.class_id == data.class_id
            )
        ) or 0
        
        assignment = Assignment(
            title=data.title,
            description=data.description,
            exam_id=data.exam_id,
            class_id=data.class_id,
            created_by=created_by,
            publish_time=data.publish_time,
            due_time=data.due_time,
            total_score=exam.total_score,
            passing_score=data.passing_score or Decimal("60.0"),
            allow_late_submission=data.allow_late_submission or 0,
            max_attempts=data.max_attempts or 1,
            settings=data.settings,
            student_count=student_count,
        )
        db.add(assignment)
        await db.flush()
        
        # Reload with relationships
        result = await db.execute(
            select(Assignment)
            .options(
                selectinload(Assignment.exam).selectinload(Exam.questions).selectinload(ExamQuestion.question),
                selectinload(Assignment.class_),
            )
            .where(Assignment.id == assignment.id)
        )
        return result.scalar_one()
    
    @staticmethod
    async def update(
        db: AsyncSession,
        assignment: Assignment,
        data: AssignmentUpdate,
    ) -> Assignment:
        """Update assignment"""
        update_data = data.model_dump(exclude_unset=True)
        
        for field, value in update_data.items():
            setattr(assignment, field, value)
        
        await db.flush()
        
        # Reload with relationships
        result = await db.execute(
            select(Assignment)
            .options(
                selectinload(Assignment.exam).selectinload(Exam.questions).selectinload(ExamQuestion.question),
                selectinload(Assignment.class_),
            )
            .where(Assignment.id == assignment.id)
        )
        return result.scalar_one()
    
    @staticmethod
    async def delete(db: AsyncSession, assignment: Assignment) -> None:
        """Delete assignment"""
        await db.delete(assignment)
        await db.flush()
    
    @staticmethod
    async def publish(db: AsyncSession, assignment: Assignment) -> Assignment:
        """Publish assignment"""
        if assignment.status != AssignmentStatus.DRAFT.value:
            raise ValueError("Only draft assignments can be published")
        
        assignment.status = AssignmentStatus.PUBLISHED.value
        assignment.publish_time = datetime.utcnow()
        await db.flush()
        
        return assignment
    
    @staticmethod
    async def close(db: AsyncSession, assignment: Assignment) -> Assignment:
        """Close assignment"""
        if assignment.status != AssignmentStatus.PUBLISHED.value:
            raise ValueError("Only published assignments can be closed")
        
        assignment.status = AssignmentStatus.CLOSED.value
        await db.flush()
        
        return assignment
    
    @staticmethod
    async def get_statistics(db: AsyncSession, assignment_id: str) -> dict:
        """Get assignment statistics"""
        assignment = await AssignmentService.get_by_id(db, assignment_id)
        if not assignment:
            raise ValueError("Assignment not found")
        
        # Calculate statistics
        total_students = assignment.student_count
        submitted = assignment.submitted_count
        graded = assignment.graded_count
        
        # Calculate submission rate
        submission_rate = (submitted / total_students * 100) if total_students > 0 else 0
        
        # Calculate average score (would need Submission model)
        # For now, return basic stats
        return {
            "assignment_id": assignment_id,
            "title": assignment.title,
            "total_students": total_students,
            "submitted_count": submitted,
            "graded_count": graded,
            "not_submitted_count": total_students - submitted,
            "submission_rate": round(submission_rate, 2),
            "status": assignment.status,
        }
    
    @staticmethod
    async def get_student_list(
        db: AsyncSession,
        assignment_id: str,
    ) -> List[dict]:
        """Get list of students with submission status for an assignment"""
        assignment = await db.get(Assignment, assignment_id)
        if not assignment:
            raise ValueError("Assignment not found")
        
        # Get students in class
        result = await db.execute(
            select(Student, User)
            .join(class_students, Student.id == class_students.c.student_id)
            .join(User, Student.user_id == User.id)
            .where(class_students.c.class_id == assignment.class_id)
        )
        students = result.all()
        
        # TODO: Join with submissions to get submission status
        # For now, return basic student list
        student_list = []
        for student, user in students:
            student_list.append({
                "id": str(student.id),
                "name": user.real_name,
                "student_number": student.student_number,
                "status": "not_submitted",  # Placeholder
                "score": None,
                "submitted_at": None,
            })
        
        return student_list
    
    @staticmethod
    async def update_submission_counts(
        db: AsyncSession,
        assignment_id: str,
    ) -> None:
        """Update submission counts for an assignment"""
        assignment = await db.get(Assignment, assignment_id)
        if assignment:
            # This would be called after submission operations
            # For now, just flush
            await db.flush()
