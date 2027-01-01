"""
Scraper API router
Web crawling and content parsing endpoints
"""
from typing import Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.core.database import get_db
from app.core.deps import get_current_user, get_current_admin
from app.models import User
from app.models.scraper import ScrapeTask, ScrapeResult, ScraperSite
from app.schemas.scraper import (
    ScrapeTaskCreate,
    ScrapeTaskUpdate,
    ScrapeTaskResponse,
    ScrapeTaskListResponse,
    ScrapeTaskQueryParams,
    ScrapeResultResponse,
    ScrapeResultListResponse,
    ScrapeResultQueryParams,
    ScrapeResultReview,
    ScraperSiteCreate,
    ScraperSiteUpdate,
    ScraperSiteResponse,
    ScrapePreviewResponse,
)
from app.scraper_services.interfaces import (
    ScrapeContext,
    TaskType,
    ScraperType,
)
from app.scraper_services.scraper_factory import ScraperFactory

router = APIRouter(prefix="/scraper", tags=["scraper"])


# ============ Scrape Task Endpoints ============

@router.get("/tasks", response_model=ScrapeTaskListResponse)
async def list_scrape_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    task_type: Optional[str] = None,
    status: Optional[str] = None,
    source_site: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List scrape tasks with pagination and filters"""
    query = select(ScrapeTask)
    count_query = select(func.count(ScrapeTask.id))
    
    # Apply filters
    if task_type:
        query = query.where(ScrapeTask.task_type == task_type)
        count_query = count_query.where(ScrapeTask.task_type == task_type)
    if status:
        query = query.where(ScrapeTask.status == status)
        count_query = count_query.where(ScrapeTask.status == status)
    if source_site:
        query = query.where(ScrapeTask.source_site == source_site)
        count_query = count_query.where(ScrapeTask.source_site == source_site)
    
    # Get total count
    total = await db.scalar(count_query) or 0
    
    # Get paginated results
    offset = (page - 1) * page_size
    query = query.order_by(ScrapeTask.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    tasks = list(result.scalars().all())
    
    return ScrapeTaskListResponse(
        items=[ScrapeTaskResponse.model_validate(t) for t in tasks],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.get("/tasks/{task_id}", response_model=ScrapeTaskResponse)
async def get_scrape_task(
    task_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get scrape task by ID"""
    result = await db.execute(
        select(ScrapeTask).where(ScrapeTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(status_code=404, detail="Scrape task not found")
    
    return ScrapeTaskResponse.model_validate(task)


@router.post("/tasks", response_model=ScrapeTaskResponse, status_code=status.HTTP_201_CREATED)
async def create_scrape_task(
    data: ScrapeTaskCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Create a new scrape task (admin only)"""
    task = ScrapeTask(
        task_type=data.task_type,
        target_url=data.target_url,
        source_site=data.source_site,
        scraper_type=data.scraper_type,
        config=data.config,
        status="pending",
        created_by=current_user.id,
    )
    db.add(task)
    await db.commit()
    await db.refresh(task)
    
    return ScrapeTaskResponse.model_validate(task)


@router.post("/tasks/{task_id}/run", response_model=ScrapeTaskResponse)
async def run_scrape_task(
    task_id: str,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Execute a scrape task (admin only)"""
    result = await db.execute(
        select(ScrapeTask).where(ScrapeTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(status_code=404, detail="Scrape task not found")
    
    if task.status == "running":
        raise HTTPException(status_code=400, detail="Task is already running")
    
    # Update status to running
    task.status = "running"
    await db.commit()
    
    # Execute scraping in background
    background_tasks.add_task(
        _execute_scrape_task,
        task_id,
        task.target_url,
        task.task_type,
        task.scraper_type,
        task.config,
    )
    
    return ScrapeTaskResponse.model_validate(task)


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scrape_task(
    task_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Delete a scrape task (admin only)"""
    result = await db.execute(
        select(ScrapeTask).where(ScrapeTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(status_code=404, detail="Scrape task not found")
    
    await db.delete(task)
    await db.commit()


# ============ Scrape Result Endpoints ============

@router.get("/results", response_model=ScrapeResultListResponse)
async def list_scrape_results(
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
    task_id: Optional[str] = None,
    status: Optional[str] = None,
    target_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List scrape results with pagination and filters"""
    query = select(ScrapeResult)
    count_query = select(func.count(ScrapeResult.id))
    
    # Apply filters
    if task_id:
        query = query.where(ScrapeResult.task_id == task_id)
        count_query = count_query.where(ScrapeResult.task_id == task_id)
    if status:
        query = query.where(ScrapeResult.status == status)
        count_query = count_query.where(ScrapeResult.status == status)
    if target_type:
        query = query.where(ScrapeResult.target_type == target_type)
        count_query = count_query.where(ScrapeResult.target_type == target_type)
    
    # Get total count
    total = await db.scalar(count_query) or 0
    
    # Get paginated results
    offset = (page - 1) * page_size
    query = query.order_by(ScrapeResult.created_at.desc()).offset(offset).limit(page_size)
    result = await db.execute(query)
    results = list(result.scalars().all())
    
    return ScrapeResultListResponse(
        items=[ScrapeResultResponse.model_validate(r) for r in results],
        total=total,
        page=page,
        page_size=page_size,
        pages=(total + page_size - 1) // page_size if total > 0 else 0,
    )


@router.get("/results/{result_id}", response_model=ScrapeResultResponse)
async def get_scrape_result(
    result_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get scrape result by ID"""
    result = await db.execute(
        select(ScrapeResult).where(ScrapeResult.id == result_id)
    )
    scrape_result = result.scalar_one_or_none()
    
    if not scrape_result:
        raise HTTPException(status_code=404, detail="Scrape result not found")
    
    return ScrapeResultResponse.model_validate(scrape_result)


@router.post("/results/{result_id}/approve", response_model=ScrapeResultResponse)
async def approve_scrape_result(
    result_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Approve a scrape result (admin only)"""
    result = await db.execute(
        select(ScrapeResult).where(ScrapeResult.id == result_id)
    )
    scrape_result = result.scalar_one_or_none()
    
    if not scrape_result:
        raise HTTPException(status_code=404, detail="Scrape result not found")
    
    scrape_result.status = "approved"
    scrape_result.reviewed_by = current_user.id
    scrape_result.reviewed_at = datetime.utcnow().isoformat()
    
    # TODO: Create actual question/knowledge_point from parsed_data
    
    await db.commit()
    await db.refresh(scrape_result)
    
    return ScrapeResultResponse.model_validate(scrape_result)


@router.post("/results/{result_id}/reject", response_model=ScrapeResultResponse)
async def reject_scrape_result(
    result_id: str,
    data: ScrapeResultReview,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Reject a scrape result (admin only)"""
    result = await db.execute(
        select(ScrapeResult).where(ScrapeResult.id == result_id)
    )
    scrape_result = result.scalar_one_or_none()
    
    if not scrape_result:
        raise HTTPException(status_code=404, detail="Scrape result not found")
    
    scrape_result.status = "rejected"
    scrape_result.review_note = data.review_note
    scrape_result.reviewed_by = current_user.id
    scrape_result.reviewed_at = datetime.utcnow().isoformat()
    
    await db.commit()
    await db.refresh(scrape_result)
    
    return ScrapeResultResponse.model_validate(scrape_result)


# ============ Scraper Site Endpoints ============

@router.get("/sites", response_model=list[ScraperSiteResponse])
async def list_scraper_sites(
    enabled: Optional[bool] = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List scraper site configurations"""
    query = select(ScraperSite)
    
    if enabled is not None:
        query = query.where(ScraperSite.enabled == enabled)
    
    query = query.order_by(ScraperSite.name)
    result = await db.execute(query)
    sites = list(result.scalars().all())
    
    return [ScraperSiteResponse.model_validate(s) for s in sites]


@router.post("/sites", response_model=ScraperSiteResponse, status_code=status.HTTP_201_CREATED)
async def create_scraper_site(
    data: ScraperSiteCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Create a new scraper site configuration (admin only)"""
    site = ScraperSite(
        name=data.name,
        domain=data.domain,
        site_type=data.site_type,
        scraper_type=data.scraper_type,
        config=data.config,
        headers=data.headers,
        cookies=data.cookies,
        enabled=data.enabled,
        description=data.description,
    )
    db.add(site)
    await db.commit()
    await db.refresh(site)
    
    return ScraperSiteResponse.model_validate(site)


@router.patch("/sites/{site_id}", response_model=ScraperSiteResponse)
async def update_scraper_site(
    site_id: str,
    data: ScraperSiteUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Update a scraper site configuration (admin only)"""
    result = await db.execute(
        select(ScraperSite).where(ScraperSite.id == site_id)
    )
    site = result.scalar_one_or_none()
    
    if not site:
        raise HTTPException(status_code=404, detail="Scraper site not found")
    
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(site, field, value)
    
    await db.commit()
    await db.refresh(site)
    
    return ScraperSiteResponse.model_validate(site)


@router.delete("/sites/{site_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_scraper_site(
    site_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Delete a scraper site configuration (admin only)"""
    result = await db.execute(
        select(ScraperSite).where(ScraperSite.id == site_id)
    )
    site = result.scalar_one_or_none()
    
    if not site:
        raise HTTPException(status_code=404, detail="Scraper site not found")
    
    await db.delete(site)
    await db.commit()


# ============ Preview Endpoint ============

@router.post("/preview", response_model=ScrapePreviewResponse)
async def preview_scrape(
    url: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_admin),
):
    """Preview a URL before creating a scrape task (admin only)"""
    try:
        # Create context for preview
        context = ScrapeContext(
            task_id="preview",
            task_type=TaskType.QUESTION,
            target_url=url,
            scraper_type=ScraperType.HTTP,
        )
        
        # Execute scraping
        result = await ScraperFactory.scrape(context)
        
        if not result.success:
            raise HTTPException(status_code=400, detail=result.error_message)
        
        # Generate preview
        content_preview = result.raw_content[:500] if result.raw_content else ""
        
        return ScrapePreviewResponse(
            url=url,
            title=result.page_title,
            content_preview=content_preview,
            suggested_type="question" if "题" in content_preview else "knowledge",
            suggested_selectors=None,
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ============ Background Task ============

async def _execute_scrape_task(
    task_id: str,
    target_url: str,
    task_type: str,
    scraper_type: str,
    config: dict,
):
    """Execute scrape task in background"""
    from app.core.database import AsyncSessionLocal
    
    async with AsyncSessionLocal() as db:
        try:
            # Get task
            result = await db.execute(
                select(ScrapeTask).where(ScrapeTask.id == task_id)
            )
            task = result.scalar_one_or_none()
            
            if not task:
                return
            
            # Create context
            context = ScrapeContext(
                task_id=task_id,
                task_type=TaskType(task_type),
                target_url=target_url,
                scraper_type=ScraperType(scraper_type),
                config=config or {},
                selectors=config.get("selectors", {}) if config else {},
            )
            
            # Execute scraping
            scrape_result = await ScraperFactory.scrape(context)
            
            if scrape_result.success:
                # Save result
                result = ScrapeResult(
                    task_id=task_id,
                    source_url=target_url,
                    raw_content=scrape_result.raw_content,
                    target_type=task_type,
                    status="pending",
                )
                db.add(result)
                
                # Update task status
                task.status = "completed"
                task.result_count = 1
                task.completed_at = datetime.utcnow().isoformat()
            else:
                task.status = "failed"
                task.error_message = scrape_result.error_message
            
            await db.commit()
            
        except Exception as e:
            # Update task as failed
            result = await db.execute(
                select(ScrapeTask).where(ScrapeTask.id == task_id)
            )
            task = result.scalar_one_or_none()
            if task:
                task.status = "failed"
                task.error_message = str(e)
                await db.commit()
