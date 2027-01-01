"""
作业 OCR 识别服务
用于拍照批改场景：识别作业照片中的答案，匹配题库题目
"""
import os
import re
import json
from typing import List, Dict, Any, Optional

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.assignment import Assignment, AssignmentSheet
from app.models.exam import Exam, ExamQuestion
from app.models.question import Question


class HomeworkOCRService:
    """作业 OCR 识别服务"""

    def __init__(self):
        self._adapter = None

    def _get_adapter(self):
        """获取 OCR 适配器（延迟初始化）"""
        if self._adapter is None:
            from app.ocr_services import AliyunOCRAdapter
            self._adapter = AliyunOCRAdapter()
        return self._adapter

    async def recognize_homework(
        self,
        photo_urls: List[str],
        assignment_id: str,
        db: AsyncSession,
    ) -> Dict[str, Any]:
        """
        识别作业照片中的答案

        Args:
            photo_urls: 照片 URL 列表（相对路径）
            assignment_id: 作业 ID
            db: 数据库会话

        Returns:
            {
                "success": True,
                "answers": [{"question_id": "xxx", "answer": "B", "confidence": 0.95, ...}, ...],
                "overall_confidence": 0.92,
                "unrecognized": [...],  # 无法识别的题号
            }
        """
        # 1. 获取作业关联的题目信息
        questions_info = await self._get_assignment_questions(assignment_id, db)
        if not questions_info:
            raise ValueError("作业没有关联的题目")

        # 2. 获取作业单布局信息（如果有）
        layout_info = await self._get_sheet_layout(assignment_id, db)

        # 3. 读取照片并调用 OCR
        all_answers = []
        all_confidences = []

        for photo_url in photo_urls:
            photo_path = self._resolve_photo_path(photo_url)
            if not os.path.exists(photo_path):
                continue

            with open(photo_path, "rb") as f:
                image_data = f.read()

            # 调用阿里云 OCR
            adapter = self._get_adapter()
            try:
                ocr_result = await adapter.recognize_answer_sheet(image_data)
            except Exception as e:
                # OCR 调用失败时，返回空结果让前端提示用户
                return {
                    "success": False,
                    "error": f"OCR服务调用失败: {str(e)}",
                    "answers": [],
                    "overall_confidence": 0,
                }

            if not ocr_result.success:
                continue

            # 4. 将 OCR 结果匹配到题目
            for item in ocr_result.answers:
                answer_info = self._match_answer_to_question(
                    ocr_answer=item,
                    questions_info=questions_info,
                )
                if answer_info:
                    all_answers.append(answer_info)
                    all_confidences.append(item.confidence)

        # 5. 计算整体置信度
        overall_confidence = sum(all_confidences) / len(all_confidences) if all_confidences else 0

        # 6. 找出未识别的题目
        recognized_qids = {a["question_id"] for a in all_answers}
        unrecognized = [
            {"question_id": q["question_id"], "order": q["order"]}
            for q in questions_info
            if q["question_id"] not in recognized_qids
        ]

        return {
            "success": True,
            "answers": all_answers,
            "overall_confidence": round(overall_confidence, 3),
            "unrecognized": unrecognized,
            "total_questions": len(questions_info),
            "recognized_count": len(all_answers),
        }

    async def _get_assignment_questions(
        self, assignment_id: str, db: AsyncSession
    ) -> List[Dict[str, Any]]:
        """获取作业关联的题目信息"""
        result = await db.execute(
            select(Assignment)
            .options(
                selectinload(Assignment.exam)
                .selectinload(Exam.questions)
                .selectinload(ExamQuestion.question)
            )
            .where(Assignment.id == assignment_id)
        )
        assignment = result.scalar_one_or_none()
        if not assignment or not assignment.exam:
            return []

        questions_info = []
        for eq in sorted(assignment.exam.questions, key=lambda x: x.order_num):
            q = eq.question
            if not q:
                continue
            questions_info.append({
                "question_id": q.id,
                "order": eq.order_num,
                "question_type": q.question_type,
                "content": q.content or {},
                "answer": q.answer,
                "score": float(eq.score),
            })
        return questions_info

    async def _get_sheet_layout(
        self, assignment_id: str, db: AsyncSession
    ) -> Optional[List[Dict]]:
        """获取作业单布局信息"""
        result = await db.execute(
            select(AssignmentSheet)
            .where(AssignmentSheet.assignment_id == assignment_id)
            .order_by(AssignmentSheet.created_at.desc())
        )
        sheet = result.scalars.first()
        return sheet.layout if sheet else None

    def _resolve_photo_path(self, photo_url: str) -> str:
        """将相对 URL 转为绝对文件路径"""
        # photo_url 格式: /uploads/homework-photos/xxx.jpg
        if photo_url.startswith("/uploads/"):
            base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
            return os.path.join(base_dir, photo_url.lstrip("/"))
        return photo_url

    def _match_answer_to_question(
        self,
        ocr_answer: Any,
        questions_info: List[Dict[str, Any]],
    ) -> Optional[Dict[str, Any]]:
        """
        将 OCR 识别的答案匹配到具体题目

        Args:
            ocr_answer: OCR 识别的单个答案项（含 question_number, answer, confidence）
            questions_info: 题目信息列表

        Returns:
            匹配结果或 None
        """
        # 按题号匹配
        q_number = getattr(ocr_answer, "question_number", 0)
        matched_q = None
        for q in questions_info:
            if q["order"] == q_number:
                matched_q = q
                break

        if not matched_q:
            return None

        # 解析答案
        raw_answer = getattr(ocr_answer, "answer", "")
        confidence = getattr(ocr_answer, "confidence", 0)
        raw_text = getattr(ocr_answer, "raw_text", "")

        # 选择题：标准化为 A/B/C/D
        if matched_q["question_type"] == "choice":
            parsed_answer = self._parse_choice_answer(raw_answer, raw_text)
        else:
            # 填空题：保留原始文本
            parsed_answer = raw_answer.strip() if raw_answer else raw_text.strip()

        return {
            "question_id": matched_q["question_id"],
            "order": matched_q["order"],
            "question_type": matched_q["question_type"],
            "answer": parsed_answer,
            "raw_answer": raw_answer,
            "raw_text": raw_text,
            "confidence": round(confidence, 3),
            "needs_confirmation": confidence < 0.6,
        }

    def _parse_choice_answer(self, raw_answer: str, raw_text: str) -> str:
        """
        解析选择题答案，标准化为 A/B/C/D

        支持多种输入格式：
        - "A" / "B" / "C" / "D"
        - "a" / "b" (小写)
        - "○A" / "A." (带标记)
        - "第1个" / "第二个" (中文)
        """
        text = (raw_answer or raw_text or "").strip().upper()

        # 直接匹配
        if text in ("A", "B", "C", "D"):
            return text

        # 提取字母
        match = re.search(r"[ABCD]", text)
        if match:
            return match.group()

        # 中文数字
        cn_map = {"一": "A", "二": "B", "三": "C", "四": "D", "1": "A", "2": "B", "3": "C", "4": "D"}
        for cn, letter in cn_map.items():
            if cn in text:
                return letter

        return text or "UNKNOWN"
