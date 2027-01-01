"""
交互词卡 API 路由（Phase 3B）

学习包(按单元聚合词汇知识点) -> 领取卡片队列(到期复习优先+新卡补足)
-> 单卡提交(四档掌握等级 -> 间隔排期 + 聚合写回四态画像)
中文口答语义宽判复用通义千问底座（面向低年级儿童从宽判定）。
"""
import json
from datetime import datetime
from typing import Optional, List, Dict

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.models.knowledge_point import KnowledgePoint
from app.models.wordcard import WordCardRecord
from app.services.mastery_service import MasteryService
from app.services.wordcard_service import (
    VALID_LEVELS,
    REQUEUE_LEVELS,
    next_schedule,
    mastery_event_of,
)
from app.api.routers.practice import _get_student

router = APIRouter(prefix="/wordcards", tags=["wordcards"])

DEFAULT_ROUND_SIZE = 8

LEVEL_LABELS = {
    "instant": "秒答",
    "hint1": "提示后会",
    "hint2plus": "多次提示",
    "unknown": "还不会",
}


# ============ Schemas ============

class QueueRequest(BaseModel):
    knowledge_point_id: Optional[str] = None  # 指定学习包；不传且 mode=review 时跨包取到期卡
    mode: str = "learn"  # learn=学新包(含包内到期卡) / review=今日复习
    round_size: int = Field(DEFAULT_ROUND_SIZE, ge=3, le=15)


class JudgeRequest(BaseModel):
    word: str
    meaning: str  # 标准中文释义
    example: Optional[str] = None
    child_answer: str  # 孩子口答的中文（ASR转写）


class SubmitRequest(BaseModel):
    knowledge_point_id: str
    item_index: int
    word: str
    level: str  # instant/hint1/hint2plus/unknown
    hints_used: int = 0


class AskTurn(BaseModel):
    role: str  # child=孩子提问 / teacher=小老师回答
    content: str


class AskRequest(BaseModel):
    """数字人自由问答（Phase 3C）：对话历史由前端维护，后端无状态"""
    word: str
    meaning: str
    example: Optional[str] = None
    knowledge_point_id: Optional[str] = None  # 用于反查级别与单元
    question: str
    history: List[AskTurn] = Field(default_factory=list)


# ============ 内部工具 ============

def _parse_items(kp: KnowledgePoint) -> List[dict]:
    """解析知识点的内容项（单词卡数据），兼容字符串/列表两种存法"""
    raw = kp.content_items
    if not raw:
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return []
    if not isinstance(raw, list):
        return []
    items = []
    for item in raw:
        if isinstance(item, dict) and item.get("text"):
            items.append({
                "word": str(item.get("text", "")).strip(),
                "phonetic": item.get("phonetic"),
                "meaning": str(item.get("meaning", "")).strip(),
                "example": item.get("example"),
            })
    return items


def _card_payload(kp: KnowledgePoint, index: int, item: dict, record: Optional[WordCardRecord]) -> dict:
    return {
        "knowledge_point_id": kp.id,
        "knowledge_point_name": kp.name,
        "unit": kp.unit,
        "item_index": index,
        "word": item["word"],
        "phonetic": item.get("phonetic"),
        "meaning": item["meaning"],
        "example": item.get("example"),
        "is_review": bool(record and record.learn_count > 0),
        "mastery_level": record.mastery_level if record else None,
        "learn_count": record.learn_count if record else 0,
    }


async def _records_map(db: AsyncSession, student_id: str, kp_ids: List[str]) -> Dict[tuple, WordCardRecord]:
    """(kp_id, item_index) -> record"""
    if not kp_ids:
        return {}
    result = await db.execute(
        select(WordCardRecord).where(
            WordCardRecord.student_id == student_id,
            WordCardRecord.knowledge_point_id.in_(kp_ids),
        )
    )
    return {(r.knowledge_point_id, r.item_index): r for r in result.scalars().all()}


async def _vocab_kps(db: AsyncSession) -> List[KnowledgePoint]:
    result = await db.execute(
        select(KnowledgePoint)
        .where(KnowledgePoint.subject == "EN", KnowledgePoint.dimension == "vocabulary")
        .order_by(KnowledgePoint.unit, KnowledgePoint.name)
    )
    return list(result.scalars().all())


# ============ 端点 ============

@router.get("/packs")
async def list_packs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """学习包列表：按单元分组的词汇知识点（含学习进度与待复习数）"""
    student = await _get_student(current_user, db)
    kps = await _vocab_kps(db)
    records = await _records_map(db, student.id, [kp.id for kp in kps])
    now = datetime.utcnow()

    units: Dict[str, List[dict]] = {}
    for kp in kps:
        items = _parse_items(kp)
        if not items:
            continue
        learned = 0
        due = 0
        for idx in range(len(items)):
            r = records.get((kp.id, idx))
            if r and r.learn_count > 0:
                learned += 1
                if r.next_review_at and r.next_review_at <= now:
                    due += 1
        unit = kp.unit or "其他"
        units.setdefault(unit, []).append({
            "knowledge_point_id": kp.id,
            "name": kp.name,
            "total": len(items),
            "learned": learned,
            "due": due,
            "sample_words": [it["word"] for it in items[:4]],
        })

    return {
        "units": [
            {"unit": unit, "packs": packs}
            for unit, packs in sorted(units.items())
        ]
    }


@router.get("/today")
async def today_overview(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """今日待复习概览（英语乐园首页卡片）"""
    student = await _get_student(current_user, db)
    now = datetime.utcnow()

    due_result = await db.execute(
        select(func.count(WordCardRecord.id)).where(
            WordCardRecord.student_id == student.id,
            WordCardRecord.next_review_at <= now,
        )
    )
    due_count = due_result.scalar() or 0

    learned_result = await db.execute(
        select(func.count(WordCardRecord.id)).where(
            WordCardRecord.student_id == student.id,
            WordCardRecord.learn_count > 0,
        )
    )

    # 到期卡示例词
    sample_result = await db.execute(
        select(WordCardRecord.word).where(
            WordCardRecord.student_id == student.id,
            WordCardRecord.next_review_at <= now,
        ).limit(4)
    )

    return {
        "due_count": due_count,
        "learned_total": learned_result.scalar() or 0,
        "sample_words": [row[0] for row in sample_result.all()],
    }


@router.post("/queue")
async def get_queue(
    request: QueueRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """领取一轮卡片：到期复习卡优先，新卡补足"""
    student = await _get_student(current_user, db)
    now = datetime.utcnow()

    if request.mode == "review":
        # 今日复习：跨包取到期卡
        due_result = await db.execute(
            select(WordCardRecord)
            .where(
                WordCardRecord.student_id == student.id,
                WordCardRecord.next_review_at <= now,
            )
            .order_by(WordCardRecord.next_review_at)
            .limit(request.round_size)
        )
        due_records = list(due_result.scalars().all())
        if not due_records:
            return {"cards": [], "mode": "review"}

        kp_ids = list({r.knowledge_point_id for r in due_records})
        kp_result = await db.execute(select(KnowledgePoint).where(KnowledgePoint.id.in_(kp_ids)))
        kp_map = {kp.id: kp for kp in kp_result.scalars().all()}

        cards = []
        for r in due_records:
            kp = kp_map.get(r.knowledge_point_id)
            if not kp:
                continue
            items = _parse_items(kp)
            if r.item_index < len(items):
                cards.append(_card_payload(kp, r.item_index, items[r.item_index], r))
        return {"cards": cards, "mode": "review"}

    # 学新包模式
    if not request.knowledge_point_id:
        raise HTTPException(status_code=400, detail="请指定学习包")

    kp = (await db.execute(
        select(KnowledgePoint).where(KnowledgePoint.id == request.knowledge_point_id)
    )).scalar_one_or_none()
    if not kp:
        raise HTTPException(status_code=404, detail="学习包不存在")

    items = _parse_items(kp)
    if not items:
        raise HTTPException(status_code=400, detail="该学习包暂无词卡内容")

    records = await _records_map(db, student.id, [kp.id])

    due_cards = []
    new_cards = []
    for idx, item in enumerate(items):
        r = records.get((kp.id, idx))
        if r and r.learn_count > 0:
            if r.next_review_at and r.next_review_at <= now:
                due_cards.append(_card_payload(kp, idx, item, r))
        else:
            new_cards.append(_card_payload(kp, idx, item, r))

    cards = (due_cards + new_cards)[:request.round_size]
    return {"cards": cards, "mode": "learn", "pack_name": kp.name}


@router.post("/judge")
async def judge_meaning(
    request: JudgeRequest,
    current_user: User = Depends(get_current_user),
):
    """中文口答语义宽判：对/近似/错 + 一句话童趣反馈"""
    from app.core.config import settings
    import httpx

    child_answer = (request.child_answer or "").strip()
    if not child_answer:
        return {"verdict": "wrong", "feedback": "没有听清你说什么，再试一次好吗？"}

    # 完全一致直接判对，省一次 AI 调用
    if child_answer.replace(" ", "") in request.meaning.replace(" ", ""):
        return {"verdict": "correct", "feedback": "答对啦，真棒！"}

    if not settings.AI_API_KEY:
        raise HTTPException(status_code=503, detail="AI服务未配置")

    prompt = f"""一个小学低年级孩子在学英语单词，请判断他说的中文意思是否正确。

单词：{request.word}
标准释义：{request.meaning}
例句：{request.example or '无'}
孩子说的：{child_answer}

判定原则（从宽）：
1. 同义表达、口语化表达、近义词都算对（如"高兴的"="开心"）
2. 语音识别可能有轻微偏差（同音字、方言腔），意思接近即算对
3. 只说对了一部分核心含义算"近似"
4. 意思完全不相关才算"错"

严格按以下JSON输出，feedback是给孩子听的一句话（不超过20字，语气亲切）：
```json
{{"verdict": "correct或close或wrong", "feedback": "一句话反馈"}}
```"""

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{settings.AI_API_URL}/chat/completions",
                headers={"Authorization": f"Bearer {settings.AI_API_KEY}", "Content-Type": "application/json"},
                json={
                    "model": settings.AI_MODEL,
                    "messages": [
                        {"role": "system", "content": "你是耐心的儿童英语启蒙老师，判定从宽，鼓励为主。只输出JSON。"},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.2,
                    "max_tokens": 200,
                },
            )
        content = response.json()["choices"][0]["message"]["content"]
        import re
        match = re.search(r'\{[\s\S]*\}', content)
        data = json.loads(match.group(0)) if match else {}
        verdict = data.get("verdict", "wrong")
        if verdict not in ("correct", "close", "wrong"):
            verdict = "wrong"
        return {
            "verdict": verdict,
            "feedback": str(data.get("feedback", ""))[:50] or "我们再听一遍这个单词吧",
        }
    except Exception:
        # AI 不可用时兜底：包含核心字算近似
        overlap = set(child_answer) & set(request.meaning)
        verdict = "close" if len(overlap) >= 1 else "wrong"
        return {"verdict": verdict, "feedback": "让我们再核对一下意思吧"}


# ============ 数字人自由问答（Phase 3C） ============

MAX_LEARNED_WORDS = 60  # 注入 prompt 的已学词上限，防止 prompt 过长
MAX_ANSWER_CHARS = 90  # 回答要念出来，太长孩子听不住


async def _learned_words(db: AsyncSession, student_id: str) -> List[str]:
    """孩子已学过的词（供 AI 举例时优先使用，避免用没学过的词）"""
    result = await db.execute(
        select(WordCardRecord.word)
        .where(
            WordCardRecord.student_id == student_id,
            WordCardRecord.learn_count > 0,
        )
        .order_by(WordCardRecord.last_learned_at.desc())
        .limit(MAX_LEARNED_WORDS)
    )
    return [row[0] for row in result.all() if row[0]]


def _build_ask_messages(request: AskRequest, level: Optional[str], unit: Optional[str],
                        learned: List[str]) -> List[dict]:
    """拼装对话消息：系统角色 + 当前单词上下文 + 历史轮次 + 本次提问"""
    scope = f"孩子目前学到 {level or '启蒙'} 阶段" + (f"的 {unit} 单元" if unit else "")
    learned_hint = (
        f"\n孩子已经学过这些词，举例子时优先用它们：{'、'.join(learned[:40])}"
        if learned else ""
    )

    system = f"""你是一位亲切的儿童英语小老师，正在陪一个小学低年级的孩子学英语单词。

当前在学的单词：{request.word}
意思：{request.meaning}
例句：{request.example or '无'}
{scope}{learned_hint}

回答要求：
1. 用中文回答，短句、口语化，二年级孩子能听懂
2. 一次只讲一个点，全部回答不超过 60 字（要念给孩子听，太长他会走神）
3. 不讲语法术语（不说“及物动词”“名词单复数”，改说“它后面要跟东西”这样的话）
4. 举例句用简单词，英文后面要跟中文意思
5. 如果孩子问的与学英语无关（比如问你几岁、聊游戏），先温和回一句，再把话题引回当前单词
6. 多鼓励，不批评

严格按下面 JSON 输出，suggestions 是两个孩子可能想接着问的短问题（各不超 12 字）：
```json
{{"answer": "给孩子听的回答", "suggestions": ["追问1", "追问2"]}}
```"""

    messages = [{"role": "system", "content": system}]
    # 只带最近几轮，控制 token
    for turn in request.history[-4:]:
        messages.append({
            "role": "assistant" if turn.role == "teacher" else "user",
            "content": turn.content,
        })
    messages.append({"role": "user", "content": request.question})
    return messages


@router.post("/ask")
async def ask_teacher(
    request: AskRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """向数字人小老师提问（当前单词相关），返回口语化回答 + 追问建议"""
    from app.core.config import settings
    import httpx
    import re

    question = (request.question or "").strip()
    if not question:
        return {"answer": "你想问什么呢？说给我听听吧！", "suggestions": []}

    if not settings.AI_API_KEY:
        raise HTTPException(
            status_code=503,
            detail={"code": "ai_not_configured", "message": "小老师正在休息，稍后再问吧"},
        )

    # 上下文：级别/单元 + 已学词表
    level = unit = None
    if request.knowledge_point_id:
        kp_result = await db.execute(
            select(KnowledgePoint).where(KnowledgePoint.id == request.knowledge_point_id)
        )
        kp = kp_result.scalar_one_or_none()
        if kp:
            level, unit = kp.level, kp.unit

    learned: List[str] = []
    try:
        student = await _get_student(current_user, db)
        learned = await _learned_words(db, student.id)
    except HTTPException:
        # 无学生档案（如 superadmin 试用）不影响提问，只是少一层上下文
        pass

    messages = _build_ask_messages(request, level, unit, learned)

    try:
        async with httpx.AsyncClient(timeout=40.0) as client:
            response = await client.post(
                f"{settings.AI_API_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.AI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.AI_MODEL,
                    "messages": messages,
                    "temperature": 0.7,
                    "max_tokens": 500,
                },
            )
        content = response.json()["choices"][0]["message"]["content"]
        match = re.search(r'\{[\s\S]*\}', content)
        data = json.loads(match.group(0)) if match else {}

        answer = str(data.get("answer") or "").strip()
        if not answer:
            # AI 没按格式返回时，直接用原文兼容
            answer = content.strip()[:MAX_ANSWER_CHARS]

        suggestions = [
            str(s).strip()[:16]
            for s in (data.get("suggestions") or [])
            if str(s).strip()
        ][:2]

        return {"answer": answer[:MAX_ANSWER_CHARS], "suggestions": suggestions}
    except Exception:
        # AI 不可用时用卡片自带信息拼一句，不让面板空着
        fallback = f"{request.word} 是「{request.meaning}」的意思。"
        if request.example:
            fallback += f"比如：{request.example}"
        return {"answer": fallback[:MAX_ANSWER_CHARS], "suggestions": []}


@router.post("/submit")
async def submit_card(
    request: SubmitRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """提交单卡结果：更新记录与复习排期 + 聚合写回四态画像"""
    student = await _get_student(current_user, db)
    if request.level not in VALID_LEVELS:
        raise HTTPException(status_code=400, detail="无效的掌握等级")

    now = datetime.utcnow()

    result = await db.execute(
        select(WordCardRecord).where(
            WordCardRecord.student_id == student.id,
            WordCardRecord.knowledge_point_id == request.knowledge_point_id,
            WordCardRecord.item_index == request.item_index,
        )
    )
    record = result.scalar_one_or_none()

    prev_streak = record.streak if record else 0
    streak, review_at = next_schedule(request.level, prev_streak, now)

    if record:
        record.mastery_level = request.level
        record.learn_count = (record.learn_count or 0) + 1
        record.streak = streak
        record.last_learned_at = now
        record.next_review_at = review_at
        record.updated_at = now
    else:
        record = WordCardRecord(
            student_id=student.id,
            knowledge_point_id=request.knowledge_point_id,
            item_index=request.item_index,
            word=request.word,
            mastery_level=request.level,
            learn_count=1,
            streak=streak,
            last_learned_at=now,
            next_review_at=review_at,
        )
        db.add(record)

    # 聚合写回四态画像（不经题目，直接对知识点记一次作答事件，统一走 MasteryService 通道）
    is_correct, confidence = mastery_event_of(request.level)
    await MasteryService.record_event(db, student.id, request.knowledge_point_id, is_correct, confidence)

    await db.commit()

    return {
        "level": request.level,
        "level_label": LEVEL_LABELS.get(request.level, request.level),
        "requeue": request.level in REQUEUE_LEVELS,
        "next_review_at": review_at.isoformat(),
        "streak": streak,
    }
