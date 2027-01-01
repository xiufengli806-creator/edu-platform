"""
Answer Comparison Service
Compare student answers with correct answers and calculate scores
"""
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models import Exam, ExamQuestion, Question
from app.models.answer_sheet import AnswerSheet, AnswerSheetItem, AnswerSheetStatus
from app.ocr_services.interfaces import OCRAnswerItem


@dataclass
class ComparisonResult:
    """答案对比结果"""
    question_number: int
    student_answer: str
    correct_answer: str
    is_correct: bool
    score: Decimal
    max_score: Decimal


@dataclass
class ScoringResult:
    """得分结果"""
    total_score: Decimal
    total_questions: int
    correct_count: int
    wrong_count: int
    items: List[ComparisonResult]


class AnswerComparisonService:
    """答案对比服务
    
    负责将学生答案与标准答案对比，计算得分
    """
    
    @staticmethod
    def normalize_answer(answer: str) -> str:
        """标准化答案格式
        
        Args:
            answer: 原始答案字符串
            
        Returns:
            str: 标准化后的答案
        """
        if not answer:
            return ""
        
        # 去除空白字符
        answer = answer.strip().upper()
        
        # 移除常见分隔符，统一格式
        answer = answer.replace("，", ",").replace("、", ",")
        answer = answer.replace(" ", "")
        
        return answer
    
    @staticmethod
    def compare_choice_answer(
        student_answer: str,
        correct_answer: str,
    ) -> bool:
        """对比选择题答案
        
        Args:
            student_answer: 学生答案
            correct_answer: 标准答案
            
        Returns:
            bool: 是否正确
        """
        student = AnswerComparisonService.normalize_answer(student_answer)
        correct = AnswerComparisonService.normalize_answer(correct_answer)
        
        # 直接比较
        if student == correct:
            return True
        
        # 处理多选情况（如 "AB" vs "A,B"）
        student_set = set(student.replace(",", ""))
        correct_set = set(correct.replace(",", ""))
        
        return student_set == correct_set
    
    @staticmethod
    async def get_exam_answers(
        db: AsyncSession,
        exam_id: str,
    ) -> Dict[int, Tuple[str, Decimal]]:
        """获取试卷的标准答案
        
        Args:
            db: 数据库会话
            exam_id: 试卷ID
            
        Returns:
            Dict[int, Tuple[str, Decimal]]: 题号 -> (正确答案, 满分)
        """
        # 查询试卷及其题目
        result = await db.execute(
            select(Exam)
            .options(selectinload(Exam.questions).selectinload(ExamQuestion.question))
            .where(Exam.id == exam_id)
        )
        exam = result.scalar_one_or_none()
        
        if not exam:
            return {}
        
        answers = {}
        for eq in exam.questions:
            question = eq.question
            # 只处理选择题
            if question.question_type == "choice":
                # 从答案中提取正确选项
                correct_answer = question.answer.get("correct", "") if question.answer else ""
                answers[eq.order_num] = (correct_answer, Decimal(str(eq.score)))
        
        return answers
    
    @staticmethod
    async def compare_and_score(
        db: AsyncSession,
        answer_sheet: AnswerSheet,
        ocr_answers: List[OCRAnswerItem],
    ) -> ScoringResult:
        """对比答案并计算得分
        
        Args:
            db: 数据库会话
            answer_sheet: 答题卡记录
            ocr_answers: OCR识别的答案列表
            
        Returns:
            ScoringResult: 得分结果
        """
        # 获取标准答案
        correct_answers = await AnswerComparisonService.get_exam_answers(
            db, answer_sheet.exam_id
        )
        
        if not correct_answers:
            return ScoringResult(
                total_score=Decimal("0"),
                total_questions=0,
                correct_count=0,
                wrong_count=0,
                items=[],
            )
        
        # 对比每道题
        items = []
        total_score = Decimal("0")
        correct_count = 0
        wrong_count = 0
        
        for ocr_item in ocr_answers:
            q_num = ocr_item.question_number
            student_answer = ocr_item.answer
            
            # 获取标准答案和满分
            if q_num in correct_answers:
                correct_answer, max_score = correct_answers[q_num]
            else:
                # 没有找到对应题目
                correct_answer = ""
                max_score = Decimal("0")
            
            # 对比答案
            is_correct = AnswerComparisonService.compare_choice_answer(
                student_answer, correct_answer
            )
            
            # 计算得分
            score = max_score if is_correct else Decimal("0")
            
            # 统计
            if is_correct:
                correct_count += 1
                total_score += score
            else:
                wrong_count += 1
            
            items.append(ComparisonResult(
                question_number=q_num,
                student_answer=student_answer,
                correct_answer=correct_answer,
                is_correct=is_correct,
                score=score,
                max_score=max_score,
            ))
        
        return ScoringResult(
            total_score=total_score,
            total_questions=len(items),
            correct_count=correct_count,
            wrong_count=wrong_count,
            items=items,
        )
    
    @staticmethod
    async def save_answer_items(
        db: AsyncSession,
        answer_sheet: AnswerSheet,
        scoring_result: ScoringResult,
        ocr_answers: List[OCRAnswerItem],
    ) -> List[AnswerSheetItem]:
        """保存答题项到数据库
        
        Args:
            db: 数据库会话
            answer_sheet: 答题卡记录
            scoring_result: 得分结果
            ocr_answers: OCR识别的答案列表
            
        Returns:
            List[AnswerSheetItem]: 创建的答题项列表
        """
        # 创建答案映射
        ocr_map = {item.question_number: item for item in ocr_answers}
        
        items = []
        for result in scoring_result.items:
            ocr_item = ocr_map.get(result.question_number)
            
            item = AnswerSheetItem(
                answer_sheet_id=answer_sheet.id,
                question_number=result.question_number,
                student_answer=result.student_answer,
                correct_answer=result.correct_answer,
                ocr_text=ocr_item.raw_text if ocr_item else None,
                ocr_confidence=ocr_item.confidence if ocr_item else None,
                is_correct=result.is_correct,
                score=result.score,
                max_score=result.max_score,
            )
            db.add(item)
            items.append(item)
        
        return items
    
    @staticmethod
    async def update_answer_sheet_score(
        db: AsyncSession,
        answer_sheet: AnswerSheet,
        scoring_result: ScoringResult,
    ) -> None:
        """更新答题卡得分信息
        
        Args:
            db: 数据库会话
            answer_sheet: 答题卡记录
            scoring_result: 得分结果
        """
        from datetime import datetime
        
        answer_sheet.total_score = scoring_result.total_score
        answer_sheet.total_questions = scoring_result.total_questions
        answer_sheet.correct_count = scoring_result.correct_count
        answer_sheet.wrong_count = scoring_result.wrong_count
        answer_sheet.status = AnswerSheetStatus.COMPLETED
        answer_sheet.processed_at = datetime.utcnow()
