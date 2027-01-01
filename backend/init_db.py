"""
Initialize database and create admin user
"""
import asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import engine, AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.base import Base
from app.models import User, UserRole, Student, Teacher, Parent, Class
from app.models.question import Question, QuestionTag
from app.models.knowledge_point import KnowledgePoint
from app.models.exam import Exam, ExamQuestion
from app.models.assignment import Assignment
from app.models.submission import Submission, AnswerItem
from app.models.mistake_record import MistakeRecord


async def init_db():
    """Create all tables"""
    async with engine.begin() as conn:
        # Create all tables
        await conn.run_sync(Base.metadata.create_all)
    print("Database tables created!")


async def create_admin():
    """Create admin user"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(select(User).where(User.username == "admin"))
        if result.scalar_one_or_none():
            print("Admin user already exists!")
            return
        
        admin = User(
            username="admin",
            hashed_password=get_password_hash("admin123"),
            email="admin@example.com",
            real_name="系统管理员",
            role=UserRole.ADMIN.value,
            is_active=True,
        )
        session.add(admin)
        await session.commit()
        print("Admin user created!")
        print("Username: admin")
        print("Password: admin123")


async def create_superadmin():
    """Create superadmin user"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        result = await session.execute(select(User).where(User.username == "superadmin"))
        if result.scalar_one_or_none():
            print("Superadmin user already exists!")
            return
        
        superadmin = User(
            username="superadmin",
            hashed_password=get_password_hash("superadmin123"),
            email="superadmin@example.com",
            real_name="超级管理员",
            role=UserRole.SUPERADMIN.value,
            is_active=True,
        )
        session.add(superadmin)
        await session.commit()
        print("Superadmin user created!")
        print("Username: superadmin")
        print("Password: superadmin123")


async def create_test_data():
    """Create test users, classes, and sample questions"""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        
        # Check if test data exists
        result = await session.execute(select(User).where(User.username == "teacher1"))
        if result.scalar_one_or_none():
            print("Test data already exists!")
            return
        
        # Create teacher user
        teacher_user = User(
            username="teacher1",
            hashed_password=get_password_hash("teacher123"),
            email="teacher1@example.com",
            real_name="张老师",
            role=UserRole.TEACHER.value,
            is_active=True,
        )
        session.add(teacher_user)
        await session.flush()
        
        teacher = Teacher(
            id=teacher_user.id,
            user_id=teacher_user.id,
            employee_number="T001",
            school="示例学校",
            subjects="数学,物理",
        )
        session.add(teacher)
        
        # Create student users
        students = []
        for i in range(1, 4):
            student_user = User(
                username=f"student{i}",
                hashed_password=get_password_hash("student123"),
                email=f"student{i}@example.com",
                real_name=f"学生{i}",
                role=UserRole.STUDENT.value,
                is_active=True,
            )
            session.add(student_user)
            await session.flush()
            
            from app.services import policy_service as _pol
            student = Student(
                id=student_user.id,
                user_id=student_user.id,
                grade=7,
                student_number=f"S00{i}",
                school="示例学校",
                region_id=_pol.default_region_id(),
                region_year_id=_pol.default_year_id(),
            )
            session.add(student)
            students.append(student)
        
        # Create parent user
        parent_user = User(
            username="parent1",
            hashed_password=get_password_hash("parent123"),
            email="parent1@example.com",
            real_name="家长1",
            role=UserRole.PARENT.value,
            is_active=True,
        )
        session.add(parent_user)
        await session.flush()
        
        parent = Parent(
            id=parent_user.id,
            user_id=parent_user.id,
            occupation="工程师",
        )
        session.add(parent)
        
        # Create class
        class_ = Class(
            name="七年级一班",
            grade=7,
            description="示例班级",
        )
        session.add(class_)
        await session.flush()
        
        # Add students to class using insert
        from app.models.class_ import class_students, class_teachers
        for student in students:
            await session.execute(
                class_students.insert().values(class_id=class_.id, student_id=student.id)
            )
        
        # Add teacher to class
        await session.execute(
            class_teachers.insert().values(class_id=class_.id, teacher_id=teacher.id)
        )
        
        # Create sample knowledge points
        kps = []
        math_kps = [
            ("有理数", None),
            ("整数的加减", None),
            ("整数的乘除", None),
            ("一元一次方程", None),
        ]
        for name, parent_id in math_kps:
            kp = KnowledgePoint(
                subject="数学",
                grade=7,
                name=name,
                parent_id=parent_id,
            )
            session.add(kp)
            await session.flush()
            kps.append(kp)
        
        # Create sample questions
        questions_data = [
            {
                "subject": "数学",
                "grade": 7,
                "question_type": "choice",
                "difficulty": 2,
                "content": {"text": "下列哪个数是正整数？", "options": ["-3", "0", "5", "2.5"]},
                "answer": {"correct": "C", "explanation": "正整数是大于0的整数"},
                "analysis": "正整数是指大于0的整数，不包括0和负数",
            },
            {
                "subject": "数学",
                "grade": 7,
                "question_type": "fill_blank",
                "difficulty": 3,
                "content": {"text": "若 x + 5 = 12，则 x = ____。"},
                "answer": {"correct": "7", "explanation": "移项得 x = 12 - 5 = 7"},
                "analysis": "一元一次方程的解法：移项，合并同类项",
            },
            {
                "subject": "数学",
                "grade": 7,
                "question_type": "choice",
                "difficulty": 1,
                "content": {"text": "(-3) + 5 = ?", "options": ["-8", "-2", "2", "8"]},
                "answer": {"correct": "C", "explanation": "异号两数相加，取绝对值较大的符号"},
                "analysis": "有理数加法：异号两数相加，取绝对值较大的符号，并用较大的绝对值减去较小的绝对值",
            },
        ]
        
        for q_data in questions_data:
            question = Question(
                subject=q_data["subject"],
                grade=q_data["grade"],
                question_type=q_data["question_type"],
                difficulty=q_data["difficulty"],
                content=q_data["content"],
                answer=q_data["answer"],
                analysis=q_data["analysis"],
                source="manual",
                created_by=teacher_user.id,
            )
            session.add(question)
            await session.flush()
            
            # Add knowledge point tags
            if kps:
                tag = QuestionTag(
                    question_id=question.id,
                    knowledge_point_id=kps[0].id,
                )
                session.add(tag)
        
        await session.commit()
        print("\nTest data created!")
        print("Teachers: teacher1 / teacher123")
        print("Students: student1-3 / student123")
        print("Parents: parent1 / parent123")
        print(f"Knowledge points: {len(kps)} created")
        print(f"Sample questions: {len(questions_data)} created")


async def main():
    print("Initializing database...")
    await init_db()
    print("\nCreating superadmin user...")
    await create_superadmin()
    print("\nCreating admin user...")
    await create_admin()
    print("\nCreating test data...")
    await create_test_data()
    print("\nDone! You can now start the server with:")
    print("uvicorn app.main:app --reload --port 8002")


if __name__ == "__main__":
    asyncio.run(main())
