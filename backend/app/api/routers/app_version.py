"""
应用版本管理 API 路由
- 检查更新（客户端调用）
- 发布新版本（管理员调用）
- 获取版本历史
"""
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import User, UserRole
from app.models.app_version import AppVersion

router = APIRouter(prefix="/app-version", tags=["app-version"])


# ============ Schemas ============

class VersionCheckResponse(BaseModel):
    has_update: bool
    latest_version_code: Optional[int] = None
    latest_version_name: Optional[str] = None
    apk_url: Optional[str] = None
    apk_size: Optional[int] = None
    changelog: Optional[str] = None
    is_force_update: bool = False


class VersionPublishRequest(BaseModel):
    version_code: int
    version_name: str
    changelog: Optional[str] = None
    is_force_update: bool = False


# ============ API Endpoints ============

@router.get("/check", response_model=VersionCheckResponse)
async def check_update(
    current_version: int = 0,
    platform: str = "android",
    db: AsyncSession = Depends(get_db),
):
    """检查是否有新版本（客户端启动时调用）"""
    result = await db.execute(
        select(AppVersion).where(
            AppVersion.is_published == True,
            AppVersion.platform == platform,
        ).order_by(AppVersion.version_code.desc()).limit(1)
    )
    latest = result.scalar_one_or_none()

    if not latest:
        return VersionCheckResponse(has_update=False)

    # 即使没有更新，也返回当前版本信息（用于显示 changelog）
    if latest.version_code <= current_version:
        return VersionCheckResponse(
            has_update=False,
            latest_version_code=latest.version_code,
            latest_version_name=latest.version_name,
            changelog=latest.changelog,
        )

    return VersionCheckResponse(
        has_update=True,
        latest_version_code=latest.version_code,
        latest_version_name=latest.version_name,
        apk_url=latest.apk_url,
        apk_size=latest.apk_size,
        changelog=latest.changelog,
        is_force_update=latest.is_force_update,
    )


@router.get("/latest")
async def get_latest_version(
    platform: str = "android",
    db: AsyncSession = Depends(get_db),
):
    """获取最新版本信息（公开接口）"""
    result = await db.execute(
        select(AppVersion).where(
            AppVersion.is_published == True,
            AppVersion.platform == platform,
        ).order_by(AppVersion.version_code.desc()).limit(1)
    )
    latest = result.scalar_one_or_none()
    if not latest:
        return {"version_code": 0, "version_name": "0.0.0", "has_update": False}

    return {
        "version_code": latest.version_code,
        "version_name": latest.version_name,
        "apk_url": latest.apk_url,
        "apk_size": latest.apk_size,
        "changelog": latest.changelog,
        "is_force_update": latest.is_force_update,
        "published_at": latest.published_at,
    }


@router.post("/publish")
async def publish_version(
    req: VersionPublishRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """发布新版本（管理员）- 记录版本信息，APK 通过 scp 单独上传"""
    if user.role not in (UserRole.ADMIN, UserRole.SUPERADMIN):
        raise HTTPException(status_code=403, detail="需要管理员权限")

    # 如果版本已存在，更新 changelog（幂等发布）
    existing = await db.execute(
        select(AppVersion).where(AppVersion.version_code == req.version_code)
    )
    if existing.scalar_one_or_none():
        ver = existing.scalar_one()
        if req.changelog:
            ver.changelog = req.changelog
        if req.is_force_update:
            ver.is_force_update = req.is_force_update
        await db.flush()
        return {
            "success": True,
            "version_code": ver.version_code,
            "version_name": ver.version_name,
            "updated": True,
        }

    # APK 通过 scp 上传到 download/edu-app.apk，这里只记录元数据
    apk_url = "/download/edu-app.apk"

    version = AppVersion(
        version_code=req.version_code,
        version_name=req.version_name,
        apk_url=apk_url,
        changelog=req.changelog,
        is_force_update=req.is_force_update,
        is_published=True,
        published_at=datetime.utcnow(),
    )
    db.add(version)
    await db.flush()

    return {
        "success": True,
        "version_code": version.version_code,
        "version_name": version.version_name,
    }


@router.get("/history")
async def get_version_history(
    limit: int = 20,
    db: AsyncSession = Depends(get_db),
):
    """获取版本发布历史"""
    result = await db.execute(
        select(AppVersion)
        .where(AppVersion.is_published == True)
        .order_by(AppVersion.version_code.desc())
        .limit(limit)
    )
    versions = result.scalars().all()

    return {
        "versions": [
            {
                "version_code": v.version_code,
                "version_name": v.version_name,
                "changelog": v.changelog,
                "apk_size": v.apk_size,
                "is_force_update": v.is_force_update,
                "published_at": v.published_at,
            }
            for v in versions
        ]
    }
