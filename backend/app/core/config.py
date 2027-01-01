from typing import List
from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings"""
    
    # App
    APP_NAME: str = "AI Learning Platform"
    DEBUG: bool = True
    VERSION: str = "0.1.0"
    
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/ai_learning"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # JWT
    JWT_SECRET: str = "your-super-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440  # 24小时
    
    # CORS
    CORS_ORIGINS: List[str] = ["http://localhost:5173", "http://localhost:5174", "http://localhost:5175", "http://localhost:5176", "http://localhost:3000", "http://127.0.0.1:5173", "http://127.0.0.1:5174", "http://127.0.0.1:5175", "http://127.0.0.1:5176", "capacitor://localhost", "http://localhost", "https://localhost"]
    
    # AI (Qwen/通义千问)
    AI_API_KEY: str = ""
    AI_API_URL: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    AI_MODEL: str = "qwen-plus"  # qwen-turbo, qwen-plus, qwen-max
    
    # Aliyun OCR
    ALIYUN_ACCESS_KEY_ID: str = ""
    ALIYUN_ACCESS_KEY_SECRET: str = ""
    ALIYUN_OCR_ENDPOINT: str = "https://ocr-api.cn-hangzhou.aliyuncs.com"

    # Aliyun NLS 智能语音交互（ASR/TTS 降级通道；AccessKey 复用上方 OCR 的密钥）
    # 主 ASR 已改走百炼 Paraformer（DASHSCOPE_API_KEY），NLS 未开通大包时可不配
    NLS_APP_KEY: str = ""  # 未配置时识别走 DashScope；都没有则前端改点选/打字
    NLS_GATEWAY: str = "https://nls-gateway-cn-shanghai.aliyuncs.com"

    # 语音：百炼 DashScope（ASR Paraformer + TTS CosyVoice）
    # CosyVoice / Paraformer 使用 dashscope SDK WebSocket，需要标准 DashScope API Key（sk- 开头）
    # 如果 AI_API_KEY 是 Token Plan 密钥（sk-sp- 开头），需要单独配置 DASHSCOPE_API_KEY
    DASHSCOPE_API_KEY: str = ""  # 留空则复用 AI_API_KEY（非 sk-sp-）
    COSYVOICE_MODEL: str = "cosyvoice-v1"
    COSYVOICE_VOICE_ZH: str = "longtong"  # 中文讲解：龙彤（童声）
    COSYVOICE_VOICE_EN: str = "loongstella"  # 英文单词：Stella（中英双语）

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
