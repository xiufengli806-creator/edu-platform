"""
Submission service for student assignment submissions
"""
from typing import List, Optional, Tuple, Dict, Any
from decimal import Decimal
from datetime import datetime
import re
import unicodedata
from sqlalchemy import null, select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.submission import Submission, SubmissionStatus, AnswerItem
from app.models.assignment import Assignment, AssignmentStatus
from app.models.exam import Exam, ExamQuestion
from app.models.question import Question
from app.models.student import Student
from app.models.class_ import class_students
from app.models.mistake_record import MistakeRecord
from app.services.number_grading import grade_answer, parse_number
from app.schemas.submission import (
    SubmissionCreate,
    SubmissionUpdate,
    AnswerSubmit,
)


class SubmissionService:
    """Service for submission operations"""
    
    @staticmethod
    async def get_or_create_draft(
        db: AsyncSession,
        assignment_id: str,
        student_id: str,
    ) -> Submission:
        """Get existing draft submission or create a new one"""
        assignment = await db.get(Assignment, assignment_id)
        if not assignment:
            raise ValueError("Assignment not found")
        membership = await db.scalar(
            select(class_students.c.student_id).where(
                class_students.c.class_id == assignment.class_id,
                class_students.c.student_id == student_id,
            )
        )
        if not membership:
            raise ValueError("学生不在该作业班级")

        # Check for existing draft
        result = await db.execute(
            select(Submission)
            .where(
                and_(
                    Submission.assignment_id == assignment_id,
                    Submission.student_id == student_id,
                    Submission.status == SubmissionStatus.DRAFT.value,
                )
            )
        )
        submission = result.scalar_one_or_none()
        
        if submission:
            return submission
        
        # Check if assignment is published
        if assignment.status != AssignmentStatus.PUBLISHED.value:
            raise ValueError("Assignment is not published")
        
        # Check attempt count
        attempt_count = await db.scalar(
            select(func.count(Submission.id))
            .where(
                and_(
                    Submission.assignment_id == assignment_id,
                    Submission.student_id == student_id,
                )
            )
        ) or 0
        
        if attempt_count >= assignment.max_attempts:
            raise ValueError("Maximum attempts reached")
        
        # Create new draft submission
        submission = Submission(
            assignment_id=assignment_id,
            student_id=student_id,
            status=SubmissionStatus.DRAFT.value,
            attempt=attempt_count + 1,
        )
        db.add(submission)
        await db.flush()
        
        return submission
    
    @staticmethod
    async def get_by_id(db: AsyncSession, submission_id: str) -> Optional[Submission]:
        """Get submission by ID with relationships"""
        result = await db.execute(
            select(Submission)
            .options(
                selectinload(Submission.assignment).selectinload(Assignment.exam).selectinload(Exam.questions).selectinload(ExamQuestion.question),
                selectinload(Submission.student).selectinload(Student.user),
                selectinload(Submission.answer_items).selectinload(AnswerItem.question),
            )
            .where(Submission.id == submission_id)
        )
        return result.scalar_one_or_none()
    
    @staticmethod
    async def get_student_submissions(
        db: AsyncSession,
        student_id: str,
        status: Optional[str] = None,
    ) -> List[Submission]:
        """Get all submissions for a student"""
        query = select(Submission).options(
            selectinload(Submission.assignment).selectinload(Assignment.exam),
        ).where(Submission.student_id == student_id)
        
        if status:
            query = query.where(Submission.status == status)
        
        query = query.order_by(Submission.created_at.desc())
        result = await db.execute(query)
        return list(result.scalars().all())
    
    @staticmethod
    async def get_assignment_submissions(
        db: AsyncSession,
        assignment_id: str,
    ) -> List[Submission]:
        """Get all submissions for an assignment"""
        result = await db.execute(
            select(Submission)
            .options(
                selectinload(Submission.student).selectinload(Student.user),
            )
            .where(Submission.assignment_id == assignment_id)
            .order_by(Submission.submitted_at.desc())
        )
        return list(result.scalars().all())
    
    @staticmethod
    async def save_answers(
        db: AsyncSession,
        submission: Submission,
        answers: List[Dict[str, Any]],
    ) -> Submission:
        """Save student answers"""
        submission.answers = answers
        submission.updated_at = datetime.utcnow()
        await db.flush()
        return submission
    
    @staticmethod
    async def submit(
        db: AsyncSession,
        submission: Submission,
        answers: List[Dict[str, Any]],
    ) -> Submission:
        """Submit the assignment and auto-grade"""
        # Save answers
        submission.answers = answers
        submission.status = SubmissionStatus.SUBMITTED.value
        submission.submitted_at = datetime.utcnow()
        
        # Get assignment with exam questions
        assignment = await db.execute(
            select(Assignment)
            .options(
                selectinload(Assignment.exam).selectinload(Exam.questions).selectinload(ExamQuestion.question),
            )
            .where(Assignment.id == submission.assignment_id)
        )
        assignment = assignment.scalar_one()
        exam = assignment.exam
        
        # Auto-grade
        total_score = Decimal("0.0")
        grading_result = []
        needs_manual_review = False
        graded_items = []  # 用于批改后更新知识点掌握状态
        
        # Create answer items
        for eq in exam.questions:
            question = eq.question
            student_answer = None
            confidence = None
            
            # Find student answer for this question
            for ans in answers:
                if ans.get("question_id") == question.id:
                    student_answer = ans.get("answer")
                    confidence = ans.get("confidence")
                    break
            
            if SubmissionService._requires_manual_review(question):
                needs_manual_review = True
                db.add(AnswerItem(
                    submission_id=submission.id,
                    question_id=question.id,
                    exam_question_id=eq.id,
                    student_answer=student_answer,
                    correct_answer=question.answer,
                    max_score=eq.score,
                    score=null(),
                    is_correct=null(),
                    auto_graded=0,
                    confidence=confidence,
                ))
                continue

            # Grade the answer
            score, is_correct, feedback = SubmissionService._grade_question(
                question, student_answer, eq.score
            )
            
            total_score += score
            
            grading_result.append({
                "question_id": question.id,
                "score": float(score),
                "max_score": float(eq.score),
                "is_correct": is_correct,
                "feedback": feedback,
                "confidence": confidence,
            })
            
            # Create answer item
            answer_item = AnswerItem(
                submission_id=submission.id,
                question_id=question.id,
                exam_question_id=eq.id,
                student_answer=student_answer,
                correct_answer=question.answer,
                max_score=eq.score,
                score=score,
                is_correct=is_correct,
                auto_graded=1,
                feedback=feedback,
                confidence=confidence,
            )
            db.add(answer_item)
            
            graded_items.append({
                "question_id": question.id,
                "is_correct": is_correct,
                "confidence": confidence,
            })
            
            # 错题入本: 答错 → wrong; "不会但答对"(蒙对) → lucky_guess
            if is_correct == 0:  # Wrong answer
                await SubmissionService._add_mistake_record(
                    db, submission.student_id, question.id,
                    student_answer, question.answer, submission.id,
                    confidence=confidence, entry_reason="wrong",
                )
            elif is_correct == 1 and confidence == "unknown":  # 蒙对
                await SubmissionService._add_mistake_record(
                    db, submission.student_id, question.id,
                    student_answer, question.answer, submission.id,
                    confidence=confidence, entry_reason="lucky_guess",
                )
        
        submission.grading_result = grading_result
        submission.total_score = total_score
        if not needs_manual_review:
            submission.status = SubmissionStatus.GRADED.value
            submission.graded_at = datetime.utcnow()
        
        await db.flush()
        
        # 批改后更新知识点掌握状态（真会/假会/模糊/空白）
        from app.services.mastery_service import MasteryService
        try:
            await MasteryService.update_mastery_after_grading(
                db, submission.student_id, graded_items
            )
        except Exception:
            pass  # 掌握状态更新失败不影响批改主流程
        
        # Update assignment submission counts
        await SubmissionService._update_assignment_counts(db, submission.assignment_id)
        
        return submission
    
    @staticmethod
    def _requires_manual_review(question: Question) -> bool:
        answer = question.answer or {}
        if not isinstance(answer, dict):
            return question.question_type in {"essay", "short_answer"}
        grading = answer.get("grading")
        return (
            question.question_type == "essay"
            or (isinstance(grading, dict) and grading.get("mode") == "manual")
            or (question.question_type == "short_answer" and not answer.get("keywords"))
        )

    @staticmethod
    def _grade_question(
        question: Question,
        student_answer: Any,
        max_score: Decimal,
    ) -> Tuple[Decimal, int, str]:
        """Grade a single question and return (score, is_correct, feedback)"""
        if SubmissionService._requires_manual_review(question):
            return Decimal("0.0"), 0, "需要人工批改"
        if student_answer is None:
            return Decimal("0.0"), 0, "未作答"
        
        correct_answer = question.answer
        question_type = question.question_type
        
        if question_type == "judgment" and question.subject == "MA":
            result = grade_answer(question_type, question.content, correct_answer, student_answer)
            if result.is_correct:
                return max_score, 1, "正确"
            return Decimal("0.0"), 0, f"正确答案是 {result.correct_display}"

        if question_type == "choice":
            # Multiple choice: exact match
            correct = str(correct_answer.get("correct", "")).upper()
            student = str(student_answer).upper()
            
            if correct == student:
                return max_score, 1, "正确"
            else:
                return Decimal("0.0"), 0, f"正确答案是 {correct}"
        
        elif question_type == "fill_blank":
            correct = str(correct_answer.get("correct", "")).strip().lower()
            student = str(student_answer).strip().lower()
            if isinstance(student_answer, list):
                blanks = [str(value).strip() if value is not None else "" for value in student_answer]
                if not blanks or not all(blanks):
                    return Decimal("0.0"), 0, "答案不完整"
                if len(blanks) == 1:
                    student = blanks[0].lower()
                else:
                    expected_blanks = re.split(r"[,，;；、\n]", correct)
                    submitted_parts = [unicodedata.normalize("NFKC", value).lower() for value in blanks]
                    expected_parts = [unicodedata.normalize("NFKC", value).strip() for value in expected_blanks]
                    if submitted_parts == expected_parts:
                        return max_score, 1, "正确"

            if question.subject == "MA" and not (
                isinstance(student_answer, list) and len(student_answer) > 1
            ):
                expected_number = parse_number(correct)
                if expected_number is not None and parse_number(student) == expected_number:
                    return max_score, 1, "正确"
            
            if correct == student:
                return max_score, 1, "正确"
            else:
                return Decimal("0.0"), 0, f"正确答案是 {correct_answer.get('correct', '')}"
        
        elif question_type == "short_answer":
            # Short answer: keyword matching (simplified)
            correct_keywords = correct_answer.get("keywords", [])
            if isinstance(correct_keywords, str):
                correct_keywords = [correct_keywords]
            
            student_text = str(student_answer).lower()
            matched = sum(1 for kw in correct_keywords if kw.lower() in student_text)
            
            if matched == len(correct_keywords):
                return max_score, 1, "正确"
            elif matched > 0:
                partial_score = max_score * Decimal(str(matched / len(correct_keywords)))
                return partial_score, 2, "部分正确"
            else:
                return Decimal("0.0"), 0, "答案不完整"
        
        else:
            # Essay or other types: needs manual grading
            return Decimal("0.0"), 0, "需要人工批改"
    
    @staticmethod
    async def _add_mistake_record(
        db: AsyncSession,
        student_id: str,
        question_id: str,
        wrong_answer: Any,
        correct_answer: Any,
        submission_id: str,
        confidence: Optional[str] = None,
        entry_reason: str = "wrong",
    ):
        """Add a mistake record for wrong answer or lucky guess"""
        # Check if already exists
        existing = await db.execute(
            select(MistakeRecord).where(
                and_(
                    MistakeRecord.student_id == student_id,
                    MistakeRecord.question_id == question_id,
                )
            )
        )
        existing = existing.scalar_one_or_none()
        
        if existing:
            existing.wrong_answer = str(wrong_answer)
            existing.confidence = confidence
            if entry_reason == "wrong":
                existing.entry_reason = "wrong"  # 答错优先级高于蒙对
                existing.last_wrong_at = datetime.utcnow()
                existing.mastery_level = max(0, existing.mastery_level - 1)
        else:
            record = MistakeRecord(
                student_id=student_id,
                question_id=question_id,
                source_type="submission",
                source_id=submission_id,
                wrong_answer=str(wrong_answer),
                correct_answer=str(correct_answer),
                confidence=confidence,
                entry_reason=entry_reason,
            )
            db.add(record)
    
    @staticmethod
    async def _update_assignment_counts(db: AsyncSession, assignment_id: str):
        """Update assignment submission and graded counts"""
        assignment = await db.get(Assignment, assignment_id)
        if assignment:
            submitted = await db.scalar(
                select(func.count(Submission.id))
                .where(
                    and_(
                        Submission.assignment_id == assignment_id,
                        Submission.status.in_([
                            SubmissionStatus.SUBMITTED.value,
                            SubmissionStatus.GRADED.value,
                        ]),
                    )
                )
            ) or 0
            
            graded = await db.scalar(
                select(func.count(Submission.id))
                .where(Submission.assignment_id == assignment_id)
                .where(Submission.status == SubmissionStatus.GRADED.value)
            ) or 0
            
            assignment.submitted_count = submitted
            assignment.graded_count = graded
