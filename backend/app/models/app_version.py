"""
AppVersion model - 应用版本管理
用于 APK 更新检测与下载安装
"""
import uuid
from datetime import datetime
from sqlalchemy import Column, String, Integer, Text, DateTime, Boolean

from app.models.base import Base


class AppVersion(Base):
    """应用版本记录"""
    __tablename__ = "app_versions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    version_code = Column(Integer, nullable=False, unique=True, index=True)  # 版本号（整数，如 1, 2, 3）
    version_name = Column(String(50), nullable=False)  # 版本名（如 "1.2.0"）
    platform = Column(String(20), default="android")  # 平台: android/ios/web
    apk_url = Column(String(500), nullable=True)  # APK 下载地址
    apk_size = Column(Integer, nullable=True)  # APK 文件大小（字节）
    web_bundle_version = Column(String(50), nullable=True)  # Web 资源包版本号（用于热更新）
    changelog = Column(Text, nullable=True)  # 更新日志
    is_force_update = Column(Boolean, default=False)  # 是否强制更新
    is_published = Column(Boolean, default=False)  # 是否已发布
    published_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<AppVersion v{self.version_code} {self.version_name}>"
