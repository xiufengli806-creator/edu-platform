"""
Mastery service: 知识点掌握状态计算
综合"对错 + 自信度"两个维度，维护学生每个知识点的真实掌握状态：
  mastered=真会, false_mastery=假会, fuzzy=模糊, blank=空白

2C-1 调优（2026-07-31）：
- 阈值集中为模块常量，便于后续用真实数据校准
- 假会误报修正：窗口正确率很高时的单次"自信但错"视为波动（fuzzy），不直接标红
- 时间衰减：真会状态超过保鲜期未复习，展示层降为"模糊(该复习)"，不改写库存状态
- 统一写回通道 record_event：词卡/角色扮演等不经题目的场景共用同一套累计+判定逻辑
"""
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.cognition import KnowledgePointMastery
from app.models.question import QuestionKnowledgePoint

# ============ 判定阈值（集中可调，待真实数据积累后继续校准） ============

# 最近表现窗口大小
RECENT_WINDOW = 10
# 判"真会"所需的最少作答次数（低于此数据量不给真会结论）
MASTERED_MIN_EVENTS = 2
# 判"真会"的窗口正确率下限
MASTERED_ACCURACY = 0.7
# 单次"自信但错"的宽容条件：窗口样本数达到此值且正确率不低于宽容线时，视为波动而非假会
FALSE_MASTERY_FORGIVE_MIN_EVENTS = 4
FALSE_MASTERY_FORGIVE_ACCURACY = 0.8
# "不会"标记占比达到此值判空白
BLANK_UNKNOWN_RATIO = 0.5
# 真会状态保鲜期（天）：超过后展示层降为"模糊(该复习)"
MASTERED_DECAY_DAYS = 14

# ============ 诊断建议模板（A3：规则生成，不调 LLM） ============
# 每个状态一句"结论 + 行动"，文案里出现的数字全部来自库存计数与最近窗口，
# 保证家长和学生能拿建议去对上练习记录，而不是收到一段与数据无关的漂亮话。
ADVICE_BY_STATUS: Dict[str, str] = {
    "mastered": (
        "状态：真会（已掌握）。近期在有把握的情况下连续答对，正确率也达标。"
        "建议：可以往变式和应用层走一步，把「会做」练成「熟」；"
        "这类知识点隔两周不回访就会退步，到期回访一次即可。"
    ),
    "false_mastery": (
        "状态：假会（很有把握却答错）。这比不会更要紧——你判断时是自信的，"
        "但结论稳定地偏向错误，说明脑内有一套自洽的错规则。"
        "建议：先回讲解页重读「常见错误」和「要点总结」，作答前把判断依据口述一遍；"
        "这一轮把握度请选「不确定」，连对3题且都敢选「很确定」才会转回真会。"
    ),
    "fuzzy": (
        "状态：模糊（会一半）。时而对时而错，或者对的时候自己也说不太准。"
        "建议：重看讲解的要点总结与例句，再把错题本里这个知识点的题重做一遍；"
        "目标不是做完，而是连续3题都敢选「很确定」。"
    ),
    "blank": (
        "状态：空白（还没入门）。最近的作答里「不会」占多数，蒙对的不算掌握。"
        "建议：从讲解页第一段重新学起，先只做基础层的题；"
        "不会就照实选「不会」，比乱猜更有帮助。"
    ),
}


class MasteryService:
    """知识点掌握状态计算服务"""

    @staticmethod
    async def update_mastery_after_grading(
        db: AsyncSession,
        student_id: str,
        graded_items: List[Dict[str, Any]],
    ) -> None:
        """批改完成后更新学生的知识点掌握状态

        graded_items: [{"question_id": str, "is_correct": int, "confidence": str|None}]
        """
        # 1. 找出所有涉及的题目对应的知识点
        question_ids = [item["question_id"] for item in graded_items]
        if not question_ids:
            return

        result = await db.execute(
            select(QuestionKnowledgePoint).where(
                QuestionKnowledgePoint.question_id.in_(question_ids)
            )
        )
        qkp_list = list(result.scalars().all())

        # question_id -> [kp_id]
        q_to_kps: Dict[str, List[str]] = {}
        for qkp in qkp_list:
            q_to_kps.setdefault(qkp.question_id, []).append(qkp.knowledge_point_id)

        # 2. 按知识点聚合本次作答
        kp_events: Dict[str, List[Dict[str, Any]]] = {}
        for item in graded_items:
            for kp_id in q_to_kps.get(item["question_id"], []):
                kp_events.setdefault(kp_id, []).append(item)

        if not kp_events:
            return

        # 3. 逐知识点更新
        now_str = datetime.utcnow().isoformat()
        for kp_id, events in kp_events.items():
            mastery = await MasteryService._get_or_create(db, student_id, kp_id)

            for ev in events:
                MasteryService._apply_event(
                    mastery,
                    ev.get("is_correct", 0),
                    ev.get("confidence"),
                    now_str,
                )

            # 重新判定状态
            mastery.status = MasteryService._judge_status(mastery)
            MasteryService.refresh_advice(mastery)
            mastery.updated_at = datetime.utcnow()

        await db.flush()

    @staticmethod
    async def record_event(
        db: AsyncSession,
        student_id: str,
        kp_id: str,
        is_correct: int,
        confidence: Optional[str],
    ) -> KnowledgePointMastery:
        """不经题目关联，直接对单个知识点记一次作答事件

        词卡/角色扮演等场景的统一写回通道，与批改链路共用同一套累计+判定逻辑。
        调用方自行 commit。
        """
        mastery = await MasteryService._get_or_create(db, student_id, kp_id)
        now = datetime.utcnow()
        MasteryService._apply_event(mastery, is_correct, confidence, now.isoformat())
        mastery.status = MasteryService._judge_status(mastery)
        MasteryService.refresh_advice(mastery)
        mastery.updated_at = now
        await db.flush()
        return mastery

    @staticmethod
    def _apply_event(
        m: KnowledgePointMastery,
        is_correct: int,
        confidence: Optional[str],
        at: str,
    ) -> None:
        """把一次作答事件累计进统计字段与最近表现窗口（confidence 为 None 视为 sure）"""
        m.total_count += 1
        if is_correct == 1:
            m.correct_count += 1
        elif is_correct == 0:
            m.wrong_count += 1

        # 四级把握度：sure / hesitant / unsure / unknown（旧三级 unsure 仍兼容）
        if confidence in ("unsure", "hesitant"):
            m.unsure_count += 1
        elif confidence == "unknown":
            m.unknown_count += 1
            if is_correct == 1:
                m.lucky_guess_count += 1

        # 假会信号: 确认会(或未标记)但答错
        if is_correct == 0 and confidence in (None, "sure"):
            m.confident_wrong_count += 1

        recent = list(m.recent_results or [])
        recent.append({
            "correct": is_correct,
            "confidence": confidence,
            "at": at,
        })
        m.recent_results = recent[-RECENT_WINDOW:]

    @staticmethod
    def _judge_status(m: KnowledgePointMastery) -> str:
        """依据最近表现判定掌握状态（阈值见模块顶部常量）

        优先级: 假会 > 空白 > 模糊 > 真会
        """
        recent = list(m.recent_results or [])
        if not recent:
            return "blank"

        # 取最近窗口统计
        recent_n = len(recent)
        recent_correct = sum(1 for r in recent if r.get("correct") == 1)
        recent_confident_wrong = sum(
            1 for r in recent
            if r.get("correct") == 0 and r.get("confidence") in (None, "sure")
        )
        recent_unknown = sum(1 for r in recent if r.get("confidence") == "unknown")
        recent_unsure = sum(
            1 for r in recent if r.get("confidence") in ("unsure", "hesitant")
        )
        recent_accuracy = recent_correct / recent_n

        # 最近3次的表现权重最高
        last3 = recent[-3:]
        last3_all_confident_correct = (
            len(last3) > 0 and all(
                r.get("correct") == 1 and r.get("confidence") in (None, "sure")
                for r in last3
            )
        )
        last3_has_confident_wrong = any(
            r.get("correct") == 0 and r.get("confidence") in (None, "sure")
            for r in last3
        )

        # 1) 假会: 最近仍出现"确认会但答错"
        #    误报修正：窗口样本充足且正确率很高时的单次失误，视为波动（fuzzy）而非假会，
        #    避免手滑/笔误把长期稳定的知识点直接标红吓到家长
        if last3_has_confident_wrong:
            if (
                recent_n >= FALSE_MASTERY_FORGIVE_MIN_EVENTS
                and recent_accuracy >= FALSE_MASTERY_FORGIVE_ACCURACY
                and recent_confident_wrong <= 1
            ):
                return "fuzzy"
            return "false_mastery"

        # 2) 空白: 最近以"不会"为主（含蒙对）
        if recent_unknown > 0 and (recent_unknown / recent_n) >= BLANK_UNKNOWN_RATIO:
            return "blank"

        # 3) 真会: 最近3次都是"确认会+答对"，且数据量与整体正确率达标
        if (
            last3_all_confident_correct
            and recent_n >= MASTERED_MIN_EVENTS
            and recent_accuracy >= MASTERED_ACCURACY
        ):
            return "mastered"

        # 4) 模糊: 其余情况（unsure为主、对错交替、数据不足等）
        if recent_unsure > 0 or recent_accuracy < MASTERED_ACCURACY:
            return "fuzzy"

        # 兜底: 正确率尚可但不满足真会条件
        return "fuzzy"

    @staticmethod
    def display_status(m: KnowledgePointMastery) -> Tuple[str, bool]:
        """展示层状态（含时间衰减）：返回 (status, decayed)

        真会状态超过保鲜期（MASTERED_DECAY_DAYS）未再作答 → 降为 fuzzy 并标记 decayed=True，
        前端据此显示"该复习了"而非"没掌握"。只影响读取展示，不改写库存状态；
        学生再次作答后状态由判定逻辑自然刷新。
        """
        status = m.status or "blank"
        if status != "mastered":
            return status, False

        last_dt = MasteryService._last_attempt_at(m)
        if last_dt is None:
            return status, False

        if (datetime.utcnow() - last_dt).days > MASTERED_DECAY_DAYS:
            return "fuzzy", True
        return status, False

    @staticmethod
    def _last_attempt_at(m: KnowledgePointMastery) -> Optional[datetime]:
        """最近一次作答时间（从 recent_results 尾部取），无法解析时返回 None"""
        recent = list(m.recent_results or [])
        last_at = recent[-1].get("at") if recent else None
        if not last_at:
            return None
        try:
            return datetime.fromisoformat(last_at)
        except (ValueError, TypeError):
            return None

    @staticmethod
    def build_advice(m: KnowledgePointMastery) -> str:
        """用规则模板生成可解释的诊断建议（A3，决策 D-13：不调 LLM）

        只读库存计数与最近窗口：离线可用、零成本、文案里的数字能跟练习记录对上。
        """
        recent = list(m.recent_results or [])
        if not recent or (m.total_count or 0) == 0:
            return (
                "还没有有效作答记录。先去讲解页学一遍，再做几道要选把握度的题，"
                "有了对错和信心两个信号才能给出诊断。"
            )

        n = len(recent)
        correct = sum(1 for r in recent if r.get("correct") == 1)
        unsure = sum(1 for r in recent if r.get("confidence") == "unsure")
        unknown = sum(1 for r in recent if r.get("confidence") == "unknown")
        confident_wrong = sum(
            1 for r in recent
            if r.get("correct") == 0 and r.get("confidence") in (None, "sure")
        )
        status = m.status or "blank"
        parts = [
            ADVICE_BY_STATUS.get(status) or ADVICE_BY_STATUS["fuzzy"],
            (
                f"依据：近{n}次答对{correct}次（{round(correct / n * 100)}%），"
                f"其中把握度「不确定」{unsure}次、「不会」{unknown}次、「很确定却答错」{confident_wrong}次。"
            ),
        ]

        if m.lucky_guess_count:
            parts.append(
                f"提示：累计有{m.lucky_guess_count}次选「不会」却答对（蒙对），"
                "这类不计入掌握，需要一次有把握的复现。"
            )

        _display, decayed = MasteryService.display_status(m)
        if decayed:
            last_dt = MasteryService._last_attempt_at(m)
            days = (datetime.utcnow() - last_dt).days if last_dt else MASTERED_DECAY_DAYS + 1
            parts.append(
                f"提示：距上次练习已{days}天，超过保鲜期{MASTERED_DECAY_DAYS}天，"
                "库存仍是真会，但今天应先复习再学新的。"
            )

        if (m.total_count or 0) < MASTERED_MIN_EVENTS:
            parts.append(
                f"提示：目前只累计{m.total_count}次作答，样本较少，结论会随后续练习修正。"
            )

        return " ".join(parts)

    @staticmethod
    def refresh_advice(m: KnowledgePointMastery) -> str:
        """重算并回写建议文案与版本水印，让 ai_advice 与当前计数自洽"""
        advice = MasteryService.build_advice(m)
        m.ai_advice = advice
        m.advice_stat_version = m.total_count or 0
        return advice

    @staticmethod
    async def _get_or_create(
        db: AsyncSession,
        student_id: str,
        kp_id: str,
    ) -> KnowledgePointMastery:
        result = await db.execute(
            select(KnowledgePointMastery).where(
                and_(
                    KnowledgePointMastery.student_id == student_id,
                    KnowledgePointMastery.knowledge_point_id == kp_id,
                )
            )
        )
        mastery = result.scalar_one_or_none()
        if mastery:
            return mastery

        mastery = KnowledgePointMastery(
            student_id=student_id,
            knowledge_point_id=kp_id,
            status="blank",
        )
        db.add(mastery)
        await db.flush()
        return mastery
