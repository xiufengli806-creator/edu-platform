"""
题库入库服务
将老师校对后的试卷题目逐题导入题库
"""
import uuid
from datetime import datetime
from typing import List, Dict, Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.models.question import Question, QuestionKnowledgePoint
from app.models.knowledge_point import KnowledgePoint
from app.models.paper_submission import PaperSubmission


class PaperImportService:
    """题库入库服务"""

    async def import_questions(
        self,
        db: AsyncSession,
        paper_submission: PaperSubmission,
        reviewed_questions: List[Dict[str, Any]],
        teacher_id: str,
    ) -> Dict[str, Any]:
        """将老师校对后的题目导入题库

        Args:
            db: 数据库会话
            paper_submission: 试卷提交记录
            reviewed_questions: 老师校对后的题目列表，每题包含:
                - question_text: 题干
                - question_type: 题型
                - options: 选项（选择题）
                - answer: 答案
                - analysis: 解析
                - difficulty: 难度
                - knowledge_points: 知识点标签列表
                - import_to_bank: 是否入库（bool）
            teacher_id: 老师 ID

        Returns:
            {"imported_count": N, "skipped_count": M, "question_ids": [...]}
        """
        imported_ids = []
        skipped = 0

        for q in reviewed_questions:
            # 跳过不入库的题目
            if not q.get("import_to_bank", False):
                skipped += 1
                continue

            # 跳过没有题干或答案的题目
            if not q.get("question_text") or not q.get("answer"):
                skipped += 1
                continue

            # 映射题型
            question_type = self._map_question_type(q.get("question_type", ""))

            # 构建 content JSON
            content = self._build_content(q)

            # 构建 answer JSON
            answer = self._build_answer(q)

            # 创建 Question 记录
            question = Question(
                id=str(uuid.uuid4()),
                subject=paper_submission.subject or "MA",
                grade=paper_submission.grade or 3,
                question_type=question_type,
                difficulty=q.get("difficulty", 3),
                content=content,
                answer=answer,
                analysis=q.get("analysis", ""),
                source="ocr",
                created_by=teacher_id,
            )
            db.add(question)

            # 关联知识点
            kp_names = q.get("knowledge_points", [])
            if kp_names:
                await self._link_knowledge_points(db, question, kp_names, paper_submission.subject)

            imported_ids.append(question.id)

        # 更新 PaperSubmission 状态
        paper_submission.import_status = "completed"
        paper_submission.reviewed_questions = reviewed_questions
        paper_submission.reviewed_by_teacher = teacher_id
        paper_submission.reviewed_at = datetime.utcnow()

        await db.commit()

        return {
            "imported_count": len(imported_ids),
            "skipped_count": skipped,
            "question_ids": imported_ids,
        }

    def _map_question_type(self, ocr_type: str) -> str:
        """将 OCR 识别的题型映射到题库题型"""
        mapping = {
            "choice": "choice",
            "choice_single": "choice",
            "choice_multiple": "choice",
            "fill_blank": "fill_blank",
            "calculation": "calculation",
            "short_answer": "short_answer",
            "essay": "essay",
            "judge": "judge",
            "matching": "matching",
            "ordering": "ordering",
        }
        return mapping.get(ocr_type, "short_answer")

    def _build_content(self, q: Dict[str, Any]) -> Dict[str, Any]:
        """构建 Question.content JSON"""
        content = {
            "question_text": q.get("question_text", ""),
        }

        # 选择题选项
        options = q.get("options", [])
        if options:
            content["options"] = options

        # 子题
        sub_questions = q.get("sub_questions", [])
        if sub_questions:
            content["sub_questions"] = sub_questions

        return content

    def _build_answer(self, q: Dict[str, Any]) -> Dict[str, Any]:
        """构建 Question.answer JSON"""
        answer_value = q.get("answer", "")
        question_type = q.get("question_type", "")

        if question_type in ("choice", "choice_single"):
            return {"type": "choice", "answer": answer_value}
        elif question_type == "choice_multiple":
            return {"type": "multiple_choice", "answer": answer_value}
        elif question_type == "judge":
            return {"type": "judge", "answer": answer_value}
        else:
            return {"type": "text", "answer": answer_value}

    async def _link_knowledge_points(
        self,
        db: AsyncSession,
        question: Question,
        kp_names: List[str],
        subject: Optional[str] = None,
    ):
        """为题目关联知识点（按名称查找或自动创建）"""
        for i, name in enumerate(kp_names):
            if not name or not name.strip():
                continue

            name = name.strip()

            # 查找已有知识点
            result = await db.execute(
                select(KnowledgePoint).where(
                    KnowledgePoint.name == name,
                    KnowledgePoint.subject == subject or question.subject,
                ).limit(1)
            )
            kp = result.scalar_one_or_none()

            # 不存在则创建
            if not kp:
                kp = KnowledgePoint(
                    id=str(uuid.uuid4()),
                    subject=subject or question.subject,
                    name=name,
                )
                db.add(kp)
                await db.flush()

            # 创建关联
            qkp = QuestionKnowledgePoint(
                id=str(uuid.uuid4()),
                question_id=question.id,
                knowledge_point_id=kp.id,
                is_primary=(i == 0),  # 第一个为主知识点
                weight=max(1, 10 - i * 3),  # 权重递减
            )
            db.add(qkp)
