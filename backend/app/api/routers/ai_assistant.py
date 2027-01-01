"""
AI Assistant API Router
智能内容处理助手API
"""
import uuid
import logging
import io
import os
import tempfile
from datetime import datetime
from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks, File, UploadFile, Form
from fastapi.responses import StreamingResponse
from urllib.parse import quote
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_admin
from app.core.response import APIResponse
from app.models import User
from app.models.ai_assistant import AITask, TaskType, TaskStatus
from app.schemas.ai_assistant import (
    CreateTaskRequest,
    ConfirmTaskRequest,
    FetchUrlRequest,
    FetchMultipleRequest,
    TaskResponse,
    TaskListResponse,
    WebFetchResult,
    ExportResponse,
)
from app.services.intent_parser import IntentParser
from app.services.ai_content_processor import AIContentProcessor
from app.services.web_fetch import web_fetch_service
from app.services.document_export import DocumentExportService
from docx import Document

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/ai-assistant", tags=["ai-assistant"])


# ============ 任务管理API ============

@router.post("/task", summary="创建AI处理任务")
async def create_task(
    request: CreateTaskRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """创建新的AI处理任务"""
    try:
        # 创建任务记录
        task = AITask(
            id=str(uuid.uuid4()),
            user_id=str(current_user.id),
            command=request.command,
            task_type=TaskType.CUSTOM,
            status=TaskStatus.PENDING,
            file_ids=request.file_ids or [],
            urls=request.urls or [],
            enable_web_fetch=str(request.enable_web_fetch).lower(),
        )
        
        db.add(task)
        await db.commit()
        await db.refresh(task)
        
        # 后台处理任务
        background_tasks.add_task(
            process_task_background,
            str(task.id),
            request.command,
            request.file_ids or [],
            request.urls or [],
            request.enable_web_fetch,
            request.enable_smart_search,
            request.document_content,
            request.direct_input,
        )
        
        return APIResponse.success(
            data={"task_id": str(task.id), "status": task.status.value},
            message="任务已创建，正在处理中"
        )
        
    except Exception as e:
        logger.error(f"创建任务失败: {e}")
        return APIResponse.error(code="AI-001", message=f"创建任务失败: {str(e)}")


@router.get("/task/{task_id}", response_model=TaskResponse, summary="获取任务状态")
async def get_task(
    task_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取任务状态和结果"""
    try:
        result = await db.execute(
            select(AITask).where(AITask.id == task_id)
        )
        task = result.scalar_one_or_none()
        
        if not task:
            raise HTTPException(status_code=404, detail="任务不存在")
        
        # 构建数据源列表
        data_sources = []
        if task.file_ids:
            data_sources.extend([f"file:{fid}" for fid in task.file_ids])
        if task.urls:
            data_sources.extend([f"url:{url}" for url in task.urls])
        
        return TaskResponse(
            id=str(task.id),
            status=task.status,
            task_type=task.task_type,
            command=task.command,
            intent_summary=task.intent_summary,
            keywords=task.keywords or [],
            output_structure=task.output_structure or "文章",
            data_sources=data_sources,
            preview_content=task.result_content,
            error_message=task.error_message,
            created_at=task.created_at,
            processed_at=task.processed_at,
        )
        
    except ValueError:
        raise HTTPException(status_code=400, detail="无效的任务ID")


@router.get("/tasks", response_model=TaskListResponse, summary="获取任务列表")
async def list_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    status: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """获取用户的任务列表"""
    # 构建查询
    query = select(AITask).where(AITask.user_id == current_user.id)
    
    if status:
        query = query.where(AITask.status == TaskStatus(status))
    
    # 计算总数
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()
    
    # 分页
    query = query.order_by(AITask.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    
    result = await db.execute(query)
    tasks = result.scalars().all()
    
    items = []
    for task in tasks:
        data_sources = []
        if task.file_ids:
            data_sources.extend([f"file:{fid}" for fid in task.file_ids])
        if task.urls:
            data_sources.extend([f"url:{url}" for url in task.urls])
        
        items.append(TaskResponse(
            id=str(task.id),
            status=task.status,
            task_type=task.task_type,
            command=task.command,
            intent_summary=task.intent_summary,
            keywords=task.keywords or [],
            output_structure=task.output_structure or "文章",
            data_sources=data_sources,
            preview_content=task.result_content,
            error_message=task.error_message,
            created_at=task.created_at,
            processed_at=task.processed_at,
        ))
    
    return TaskListResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.post("/task/{task_id}/confirm", summary="确认任务结果")
async def confirm_task(
    task_id: str,
    request: ConfirmTaskRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """确认任务结果"""
    result = await db.execute(
        select(AITask).where(AITask.id == uuid.UUID(task_id))
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    if task.status != TaskStatus.PREVIEW:
        raise HTTPException(status_code=400, detail="任务状态不允许确认")
    
    # 如果用户修改了内容，更新
    if request.modified_content:
        task.result_content = request.modified_content
    
    task.status = TaskStatus.CONFIRMED
    await db.commit()
    
    return APIResponse.success(message="任务已确认")


@router.post("/task/{task_id}/export", summary="导出任务结果")
async def export_task(
    task_id: str,
    format: str = Query("word", description="导出格式: word 或 pdf"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """导出任务结果为文档"""
    result = await db.execute(
        select(AITask).where(AITask.id == uuid.UUID(task_id))
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    if task.status not in [TaskStatus.PREVIEW, TaskStatus.CONFIRMED]:
        raise HTTPException(status_code=400, detail="任务状态不允许导出")
    
    # TODO: 实际的导出逻辑
    # 这里返回一个模拟的下载链接
    download_url = f"/api/v1/ai-assistant/download/{task_id}?format={format}"
    
    task.export_format = format
    task.status = TaskStatus.EXPORTED
    task.exported_at = datetime.utcnow()
    await db.commit()
    
    return APIResponse.success(
        data={
            "task_id": task_id,
            "format": format,
            "download_url": download_url,
        },
        message="导出成功"
    )


# ============ 网页爬取API ============

@router.post("/fetch-url", summary="获取网页内容")
async def fetch_web_content(
    request: FetchUrlRequest,
    current_user: User = Depends(get_current_user),
):
    """获取单个网页的内容"""
    result = await web_fetch_service.fetch_url(request.url)
    return APIResponse.success(data=result)


@router.post("/fetch-multiple", summary="批量获取网页内容")
async def fetch_multiple_urls(
    request: FetchMultipleRequest,
    current_user: User = Depends(get_current_user),
):
    """批量获取多个网页的内容"""
    results = await web_fetch_service.fetch_multiple(request.urls)
    return APIResponse.success(data=results)


# ============ 快捷功能API ============

@router.post("/quick/history-timeline", summary="快速生成历史脉络表")
async def quick_history_timeline(
    topic: str = Query(..., description="历史主题，如'中国历史'"),
    current_user: User = Depends(get_current_user),
):
    """快速生成历史脉络表"""
    processor = AIContentProcessor()
    try:
        result = await processor.generate_history_timeline(topic)
        return APIResponse.success(data={"content": result})
    except Exception as e:
        return APIResponse.error(message=str(e))


@router.post("/quick/poet-timeline", summary="快速生成诗人年表")
async def quick_poet_timeline(
    poet: str = Query(..., description="诗人姓名，如'李白'"),
    current_user: User = Depends(get_current_user),
):
    """快速生成诗人年表"""
    processor = AIContentProcessor()
    try:
        result = await processor.generate_poet_timeline(poet)
        return APIResponse.success(data={"content": result})
    except Exception as e:
        return APIResponse.error(message=str(e))


@router.post("/quick/extract-vocabulary", summary="快速提取英文词汇")
async def quick_extract_vocabulary(
    content: str = Query(..., description="要提取词汇的内容"),
    current_user: User = Depends(get_current_user),
):
    """从文本中提取英文词汇"""
    processor = AIContentProcessor()
    try:
        result = await processor.extract_vocabulary(content)
        return APIResponse.success(data={"content": result})
    except Exception as e:
        return APIResponse.error(message=str(e))


# ============ 文档处理API ============

ALLOWED_DOC_EXTENSIONS = {'docx', 'doc', 'txt', 'md'}


@router.post("/upload-document", summary="上传并解析文档")
async def upload_document(
    file: UploadFile = File(..., description="Word或文本文档"),
    current_user: User = Depends(get_current_user),
):
    """上传Word文档并解析内容"""
    # 验证文件类型
    filename = file.filename or ""
    file_ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    
    if file_ext not in ALLOWED_DOC_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"不支持的文件类型。支持: {', '.join(ALLOWED_DOC_EXTENSIONS)}"
        )
    
    try:
        # 读取文件内容
        content = await file.read()
        
        # 解析文档
        if file_ext in ['docx', 'doc']:
            # 解析Word文档
            doc = Document(io.BytesIO(content))
            
            # 提取文本内容
            paragraphs = []
            for para in doc.paragraphs:
                if para.text.strip():
                    paragraphs.append(para.text)
            
            # 提取表格内容
            tables_content = []
            for table in doc.tables:
                table_data = []
                for row in table.rows:
                    row_data = [cell.text.strip() for cell in row.cells]
                    table_data.append(' | '.join(row_data))
                if table_data:
                    tables_content.append('\n'.join(table_data))
            
            
            extracted_text = '\n\n'.join(paragraphs)
            if tables_content:
                extracted_text += '\n\n--- 表格内容 ---\n\n' + '\n\n'.join(tables_content)
            
        else:
            # 纯文本文件
            extracted_text = content.decode('utf-8', errors='ignore')
        
        
        return APIResponse.success(data={
            "filename": filename,
            "file_type": file_ext,
            "content": extracted_text,
            "char_count": len(extracted_text),
            "paragraph_count": len(paragraphs) if file_ext in ['docx', 'doc'] else extracted_text.count('\n') + 1,
        })
        
    except Exception as e:
        logger.error(f"解析文档失败: {e}")
        raise HTTPException(status_code=400, detail=f"解析文档失败: {str(e)}")


@router.post("/extract-content", summary="从文档中提取指定内容")
async def extract_content(
    file: UploadFile = File(..., description="Word或文本文档"),
    extract_type: str = Form("all", description="提取类型: all/headings/tables/keywords"),
    keywords: str = Form("", description="关键词，逗号分隔"),
    current_user: User = Depends(get_current_user),
):
    """从文档中提取特定内容"""
    filename = file.filename or ""
    file_ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    
    if file_ext not in ALLOWED_DOC_EXTENSIONS:
        raise HTTPException(status_code=400, detail="不支持的文件类型")
    
    try:
        content = await file.read()
        result = {"filename": filename, "extract_type": extract_type}
        
        if file_ext in ['docx', 'doc']:
            doc = Document(io.BytesIO(content))
            
            if extract_type == "all":
                # 提取全部内容
                text = '\n'.join([p.text for p in doc.paragraphs if p.text.strip()])
                result["content"] = text
                
            elif extract_type == "headings":
                # 提取标题（假设标题是加粗或大字体）
                headings = []
                for para in doc.paragraphs:
                    if para.style.name.startswith('Heading') or (para.runs and para.runs[0].bold):
                        headings.append(para.text)
                result["headings"] = headings
                result["content"] = '\n'.join(headings)
                
            elif extract_type == "tables":
                # 提取所有表格
                tables = []
                for i, table in enumerate(doc.tables):
                    table_data = []
                    for row in table.rows:
                        row_data = [cell.text.strip() for cell in row.cells]
                        table_data.append(row_data)
                    tables.append({"index": i, "data": table_data})
                result["tables"] = tables
                result["content"] = '\n'.join([str(t) for t in tables])
                
            elif extract_type == "keywords":
                # 提取包含关键词的段落
                keyword_list = [k.strip() for k in keywords.split(',') if k.strip()]
                matched = []
                for para in doc.paragraphs:
                    if any(kw in para.text for kw in keyword_list):
                        matched.append(para.text)
                result["matched_paragraphs"] = matched
                result["content"] = '\n\n'.join(matched)
        else:
            # 纯文本处理
            text = content.decode('utf-8', errors='ignore')
            if extract_type == "keywords":
                keyword_list = [k.strip() for k in keywords.split(',') if k.strip()]
                lines = text.split('\n')
                matched = [line for line in lines if any(kw in line for kw in keyword_list)]
                result["matched_lines"] = matched
                result["content"] = '\n'.join(matched)
            else:
                result["content"] = text
        
        
        return APIResponse.success(data=result)
        
    except Exception as e:
        logger.error(f"提取内容失败: {e}")
        raise HTTPException(status_code=400, detail=f"提取内容失败: {str(e)}")


@router.get("/download/{task_id}", summary="下载导出文档")
async def download_export(
    task_id: str,
    format: str = Query("word", description="导出格式: word 或 pdf"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """下载导出的文档"""
    result = await db.execute(
        select(AITask).where(AITask.id == uuid.UUID(task_id))
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    
    if not task.result_content:
        raise HTTPException(status_code=400, detail="任务无内容可导出")
    
    try:
        export_service = DocumentExportService()
        
        if format == "word":
            file_bytes = export_service.export_to_word(
                content=task.result_content,
                title=task.intent_summary or "AI处理结果",
            )
            filename = f"ai_result_{task_id[:8]}.docx"
            media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        else:
            file_bytes = export_service.export_to_pdf(
                content=task.result_content,
                title=task.intent_summary or "AI处理结果",
            )
            filename = f"ai_result_{task_id[:8]}.pdf"
            media_type = "application/pdf"
        
        
        return StreamingResponse(
            io.BytesIO(file_bytes),
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )
        
    except Exception as e:
        logger.error(f"导出文档失败: {e}")
        raise HTTPException(status_code=400, detail=f"导出失败: {str(e)}")


@router.post("/export-content", summary="直接导出内容")
async def export_content(
    content: str = Form(..., description="要导出的内容"),
    title: str = Form("导出内容", description="文档标题"),
    format: str = Form("word", description="导出格式: word 或 pdf"),
    current_user: User = Depends(get_current_user),
):
    """直接导出内容为文档"""
    try:
        export_service = DocumentExportService()
        
        if format == "word":
            file_bytes = export_service.export_to_word(content=content, title=title)
            filename = f"{title}.docx"
            media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        else:
            file_bytes = export_service.export_to_pdf(content=content, title=title)
            filename = f"{title}.pdf"
            media_type = "application/pdf"
        
        # URL编码文件名以支持中文
        encoded_filename = quote(filename)
        
        return StreamingResponse(
            io.BytesIO(file_bytes),
            media_type=media_type,
            headers={"Content-Disposition": f"attachment; filename*=UTF-8''{encoded_filename}"}
        )
        
    except Exception as e:
        logger.error(f"导出内容失败: {e}")
        raise HTTPException(status_code=400, detail=f"导出失败: {str(e)}")


# ============ 后台任务处理 ============

async def process_task_background(
    task_id: str,
    command: str,
    file_ids: List[str],
    urls: List[str],
    enable_web_fetch: bool,
    enable_smart_search: bool = False,
    document_content: str = None,
    direct_input: str = None,
):
    """后台处理任务"""
    from app.core.database import AsyncSessionLocal
    
    async with AsyncSessionLocal() as db:
        try:
            # 更新状态为处理中
            result = await db.execute(
                select(AITask).where(AITask.id == task_id)
            )
            task = result.scalar_one_or_none()
            if not task:
                return
            
            task.status = TaskStatus.PROCESSING
            await db.commit()
            
            # 1. 解析意图
            parser = IntentParser()
            intent = await parser.parse_command(command)
            
            task.task_type = intent["task_type"]
            task.keywords = intent["keywords"]
            task.output_structure = intent["output_structure"]
            task.intent_summary = intent["intent_summary"]
            await db.commit()
            
            # 2. 收集数据源内容
            sources = []
            data_source_labels = []
            
            # 上传的文档内容
            if document_content:
                sources.append(f"[上传文档]\n{document_content}")
                data_source_labels.append("上传文档")
            
            
            # 直接输入的内容
            if direct_input:
                sources.append(f"[用户输入]\n{direct_input}")
                data_source_labels.append("直接输入")
            
            
            # 获取网页内容 (保留兼容)
            if urls:
                for url in urls:
                    fetch_result = await web_fetch_service.fetch_url(url)
                    if "error" not in fetch_result:
                        sources.append(f"[来源: {fetch_result.get('title', url)}]\n{fetch_result.get('content', '')}")
                data_source_labels.append("网页内容")
            
            # 3. AI处理 (支持智能搜索)
            processor = AIContentProcessor()
            result_content, extra_sources = await processor.process_with_smart_search(
                task_type=intent["task_type"],
                command=command,
                sources=sources,
                output_structure=intent["output_structure"],
                enable_smart_search=enable_smart_search
            )
            data_source_labels.extend(extra_sources)
            
            # 4. 保存结果
            task.result_content = result_content
            task.source_content = "\n\n---\n\n".join(sources) if sources else None
            task.status = TaskStatus.PREVIEW
            task.processed_at = datetime.utcnow()
            await db.commit()
            
            logger.info(f"任务处理完成: {task_id}")
            
        except Exception as e:
            logger.error(f"任务处理失败: {task_id} - {e}")
            # 更新失败状态
            result = await db.execute(
                select(AITask).where(AITask.id == task_id)
            )
            task = result.scalar_one_or_none()
            if task:
                task.status = TaskStatus.FAILED
                task.error_message = str(e)
                await db.commit()
