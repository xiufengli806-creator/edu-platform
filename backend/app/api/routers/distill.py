"""
知识蒸馏 API

将B站教育视频蒸馏为结构化知识内容：
- 任务管理：创建/查看/删除蒸馏任务
- 执行蒸馏：获取视频信息 → ASR转写 → AI结构化
- 结果审核：查看/通过/拒绝蒸馏结果
"""
import json
import re
import httpx
from datetime import datetime
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.core.config import settings
from app.models.user import User
from app.models.distill import DistillTask, DistillResult

router = APIRouter(prefix="/distill", tags=["知识蒸馏"])


# ============ Schemas ============

class TaskCreate(BaseModel):
    title: str = Field(..., description="任务名称")
    source_type: str = Field("single", description="single/batch/collection")
    source_urls: List[str] = Field(..., description="B站视频URL列表")
    target_module: str = Field("grammar", description="目标模块: grammar/explanation/reading/vocab")
    target_mapping: Optional[dict] = Field(None, description="知识点映射配置")
    distill_prompt: Optional[str] = Field(None, description="AI蒸馏提示词")


class TaskResponse(BaseModel):
    id: str
    title: str
    source_type: str
    source_urls: Optional[list]
    target_module: str
    status: str
    progress: int
    total_videos: int
    completed_videos: int
    error_message: Optional[str]
    created_at: str
    completed_at: Optional[str]

    class Config:
        from_attributes = True


class ResultResponse(BaseModel):
    id: str
    task_id: str
    video_url: Optional[str]
    video_title: Optional[str]
    video_duration: Optional[int]
    raw_transcript: Optional[str]
    structured_content: Optional[list]
    target_code: Optional[str]
    target_name: Optional[str]
    review_status: str
    review_note: Optional[str]
    created_at: str

    class Config:
        from_attributes = True


class ReviewAction(BaseModel):
    action: str = Field(..., description="approve/reject")
    note: Optional[str] = Field(None, description="审核备注")
    edited_content: Optional[list] = Field(None, description="编辑后的内容")


# ============ 默认蒸馏提示词 ============

DEFAULT_PROMPTS = {
    "grammar": """你是小学英语语法教学专家。请从以下视频转写文稿中提取语法知识点内容。

要求：
1. 识别文稿中讲解的语法知识点
2. 提取规则、例句、记忆口诀、常见错误
3. 语言简洁生动，适合小学生理解

请严格按以下 JSON 格式输出：
```json
[
  {"type": "rule", "title": "规则说明", "content": "简明扼要的规则描述"},
  {"type": "example", "title": "例句", "content": "2-3个典型例句"},
  {"type": "tip", "title": "记忆口诀", "content": "记忆技巧或口诀"},
  {"type": "mistake", "title": "常见错误", "content": "学生容易犯的错误"}
]
```

视频转写文稿：
{transcript}""",

    "explanation": """你是教育内容专家。请从以下视频转写文稿中提取知识讲解内容。

要求：
1. 总结核心知识点
2. 提取关键概念和解释
3. 列出常见错误和注意事项

请严格按以下 JSON 格式输出：
```json
{
  "summary": "知识点概述（2-3句话）",
  "key_points": [
    {"title": "要点标题", "content": "要点内容"}
  ],
  "common_mistakes": [
    {"mistake": "常见错误", "correction": "正确做法"}
  ],
  "extensions": [
    {"title": "拓展内容", "content": "拓展说明"}
  ]
}
```

视频转写文稿：
{transcript}""",
}


# ============ 任务管理 ============

@router.get("/tasks", response_model=List[TaskResponse])
async def list_tasks(
    status: Optional[str] = None,
    target_module: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取蒸馏任务列表"""
    query = select(DistillTask).order_by(DistillTask.created_at.desc())
    
    if status:
        query = query.where(DistillTask.status == status)
    if target_module:
        query = query.where(DistillTask.target_module == target_module)
    
    result = await db.execute(query)
    tasks = result.scalars().all()
    
    return [
        TaskResponse(
            id=t.id,
            title=t.title,
            source_type=t.source_type,
            source_urls=t.source_urls,
            target_module=t.target_module,
            status=t.status,
            progress=t.progress or 0,
            total_videos=t.total_videos or 0,
            completed_videos=t.completed_videos or 0,
            error_message=t.error_message,
            created_at=t.created_at.isoformat() if t.created_at else "",
            completed_at=t.completed_at.isoformat() if t.completed_at else None,
        )
        for t in tasks
    ]


@router.get("/tasks/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取任务详情"""
    result = await db.execute(select(DistillTask).where(DistillTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    return TaskResponse(
        id=task.id,
        title=task.title,
        source_type=task.source_type,
        source_urls=task.source_urls,
        target_module=task.target_module,
        status=task.status,
        progress=task.progress or 0,
        total_videos=task.total_videos or 0,
        completed_videos=task.completed_videos or 0,
        error_message=task.error_message,
        created_at=task.created_at.isoformat() if task.created_at else "",
        completed_at=task.completed_at.isoformat() if task.completed_at else None,
    )


@router.post("/tasks")
async def create_task(
    data: TaskCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """创建蒸馏任务"""
    # 验证URL格式
    valid_urls = []
    for url in data.source_urls:
        if "bilibili.com" in url or "b23.tv" in url:
            valid_urls.append(url)
    
    if not valid_urls:
        raise HTTPException(status_code=400, detail="请提供有效的B站视频链接")
    
    task = DistillTask(
        title=data.title,
        source_type=data.source_type,
        source_urls=valid_urls,
        target_module=data.target_module,
        target_mapping=data.target_mapping,
        distill_prompt=data.distill_prompt or DEFAULT_PROMPTS.get(data.target_module, ""),
        created_by=current_user.id,
        total_videos=len(valid_urls),
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    
    # 异步执行蒸馏
    background_tasks.add_task(run_distill_pipeline, task.id)
    
    return {"id": task.id, "message": "任务已创建，开始蒸馏"}


@router.delete("/tasks/{task_id}")
async def delete_task(
    task_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """删除任务及其结果"""
    result = await db.execute(select(DistillTask).where(DistillTask.id == task_id))
    task = result.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    # 删除关联结果
    results = await db.execute(select(DistillResult).where(DistillResult.task_id == task_id))
    for r in results.scalars().all():
        await db.delete(r)
    
    await db.delete(task)
    await db.commit()
    
    return {"message": "已删除"}


# ============ 结果管理 ============

@router.get("/tasks/{task_id}/results", response_model=List[ResultResponse])
async def list_results(
    task_id: str,
    review_status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取任务的蒸馏结果列表"""
    query = select(DistillResult).where(DistillResult.task_id == task_id)
    
    if review_status:
        query = query.where(DistillResult.review_status == review_status)
    
    query = query.order_by(DistillResult.created_at)
    result = await db.execute(query)
    results = result.scalars().all()
    
    return [
        ResultResponse(
            id=r.id,
            task_id=r.task_id,
            video_url=r.video_url,
            video_title=r.video_title,
            video_duration=r.video_duration,
            raw_transcript=r.raw_transcript,
            structured_content=r.structured_content,
            target_code=r.target_code,
            target_name=r.target_name,
            review_status=r.review_status,
            review_note=r.review_note,
            created_at=r.created_at.isoformat() if r.created_at else "",
        )
        for r in results
    ]


@router.post("/results/{result_id}/review")
async def review_result(
    result_id: str,
    data: ReviewAction,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """审核蒸馏结果"""
    result = await db.execute(select(DistillResult).where(DistillResult.id == result_id))
    distill_result = result.scalar_one_or_none()
    if not distill_result:
        raise HTTPException(status_code=404, detail="结果不存在")
    
    if data.action == "approve":
        distill_result.review_status = "approved"
        distill_result.reviewed_by = current_user.id
        distill_result.reviewed_at = datetime.utcnow()
        
        # 如果编辑了内容，使用编辑后的版本
        if data.edited_content:
            distill_result.structured_content = data.edited_content
            distill_result.review_status = "edited"
        
        # 写入目标数据表
        await _write_to_target(distill_result, db)
        
    elif data.action == "reject":
        distill_result.review_status = "rejected"
        distill_result.reviewed_by = current_user.id
        distill_result.reviewed_at = datetime.utcnow()
        distill_result.review_note = data.note
    else:
        raise HTTPException(status_code=400, detail="无效操作")
    
    await db.commit()
    return {"message": "已处理"}


@router.post("/tasks/{task_id}/batch-approve")
async def batch_approve(
    task_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """批量通过所有待审核结果"""
    results = await db.execute(
        select(DistillResult).where(
            DistillResult.task_id == task_id,
            DistillResult.review_status == "pending"
        )
    )
    
    approved = 0
    for r in results.scalars().all():
        r.review_status = "approved"
        r.reviewed_by = current_user.id
        r.reviewed_at = datetime.utcnow()
        await _write_to_target(r, db)
        approved += 1
    
    await db.commit()
    return {"message": f"已通过 {approved} 条结果"}


# ============ B站视频信息 ============

@router.post("/parse-video")
async def parse_video_info(
    url: str,
    current_user: User = Depends(get_current_user),
):
    """解析B站视频信息（标题、分P列表）"""
    video_info = await _fetch_bilibili_info(url)
    return video_info


# ============ 蒸馏流水线 ============

async def run_distill_pipeline(task_id: str):
    """执行蒸馏流水线（异步后台任务）"""
    from app.core.database import AsyncSessionLocal
    
    async with AsyncSessionLocal() as db:
        # 获取任务
        result = await db.execute(select(DistillTask).where(DistillTask.id == task_id))
        task = result.scalar_one_or_none()
        if not task:
            return
        
        try:
            task.status = "fetching"
            await db.commit()
            
            urls = task.source_urls or []
            total = len(urls)
            completed = 0
            
            for idx, url in enumerate(urls):
                # Step 1: 获取视频信息
                video_info = await _fetch_bilibili_info(url)
                
                # Step 2: ASR 转写（如果有音频URL）
                transcript = ""
                if video_info.get("audio_url"):
                    task.status = "transcribing"
                    transcript = await _transcribe_audio(video_info["audio_url"])
                
                # Step 3: AI 结构化蒸馏
                structured = None
                if transcript:
                    task.status = "distilling"
                    structured = await _ai_distill(
                        transcript=transcript,
                        prompt=task.distill_prompt or DEFAULT_PROMPTS.get(task.target_module, ""),
                        target_module=task.target_module,
                    )
                
                # Step 4: 保存结果
                distill_result = DistillResult(
                    task_id=task_id,
                    video_url=url,
                    video_title=video_info.get("title", ""),
                    video_duration=video_info.get("duration"),
                    raw_transcript=transcript,
                    structured_content=structured,
                    target_code=_extract_target_code(video_info.get("title", ""), task.target_mapping),
                    target_name=video_info.get("title", ""),
                )
                db.add(distill_result)
                
                completed += 1
                task.completed_videos = completed
                task.progress = int(completed / total * 100) if total > 0 else 0
                await db.commit()
            
            # 完成
            task.status = "review"  # 等待审核
            task.completed_at = datetime.utcnow()
            await db.commit()
            
        except Exception as e:
            task.status = "failed"
            task.error_message = str(e)
            await db.commit()
            print(f"[Distill] 任务失败: {e}")


async def _fetch_bilibili_info(url: str) -> dict:
    """获取B站视频信息"""
    # 提取 BV 号
    bv_match = re.search(r"(BV[a-zA-Z0-9]+)", url)
    if not bv_match:
        return {"title": "", "duration": 0}
    
    bvid = bv_match.group(1)
    
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            # 获取视频信息
            resp = await client.get(
                f"https://api.bilibili.com/x/web-interface/view",
                params={"bvid": bvid},
                headers={"User-Agent": "Mozilla/5.0"}
            )
            data = resp.json().get("data", {})
            
            return {
                "title": data.get("title", ""),
                "duration": data.get("duration", 0),
                "desc": data.get("desc", ""),
                "owner": data.get("owner", {}).get("name", ""),
                "pages": [
                    {"cid": p["cid"], "title": p["part"], "duration": p["duration"]}
                    for p in data.get("pages", [])
                ],
                "audio_url": None,  # 需要进一步获取播放URL才能拿到音频
            }
    except Exception as e:
        print(f"[Distill] 获取视频信息失败: {e}")
        return {"title": "", "duration": 0}


async def _transcribe_audio(audio_url: str) -> str:
    """ASR 转写音频（使用 dashscope 长音频转写）"""
    # TODO: 实现 dashscope paraformer-v2 长音频转写
    # 目前返回空字符串，后续接入
    return ""


async def _ai_distill(transcript: str, prompt: str, target_module: str) -> list:
    """AI 结构化蒸馏"""
    if not settings.AI_API_KEY:
        return []
    
    try:
        # 截断过长的文稿
        max_chars = 8000
        if len(transcript) > max_chars:
            transcript = transcript[:max_chars] + "..."
        
        # 填充提示词
        final_prompt = prompt.replace("{transcript}", transcript)
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{settings.AI_API_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.AI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.AI_MODEL,
                    "messages": [{"role": "user", "content": final_prompt}],
                    "temperature": 0.3,
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            
            # 提取 JSON
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]
            
            return json.loads(content.strip())
    except Exception as e:
        print(f"[Distill] AI 蒸馏失败: {e}")
        return []


def _extract_target_code(title: str, mapping: dict) -> str:
    """从标题提取目标知识点编码"""
    if not mapping:
        return ""
    
    # 简单的关键词匹配
    for code, keywords in mapping.items():
        if isinstance(keywords, list):
            for kw in keywords:
                if kw in title:
                    return code
        elif isinstance(keywords, str) and keywords in title:
            return code
    
    return ""


async def _write_to_target(result: DistillResult, db: AsyncSession):
    """将蒸馏结果写入目标数据表"""
    if not result.structured_content:
        return
    
    if result.target_code == "grammar":
        # 写入 grammar_topics.sections
        from app.models.grammar import GrammarTopic
        topic_result = await db.execute(
            select(GrammarTopic).where(GrammarTopic.code == result.target_code)
        )
        topic = topic_result.scalar_one_or_none()
        if topic:
            topic.sections = result.structured_content
            topic.explanation_generated = True
    
    # TODO: 其他目标模块的写入逻辑
    # - explanation: 写入 knowledge_explanations
    # - reading: 写入 reading_passages
    # - vocab: 写入 knowledge_points.content_items
