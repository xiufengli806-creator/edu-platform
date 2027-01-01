"""
Intent Parser Service
意图解析服务 - 解析用户自然语言命令
"""
import json
import logging
from typing import Optional, List
import httpx
from app.core.config import settings
from app.models.ai_assistant import TaskType

logger = logging.getLogger(__name__)


class IntentParser:
    """意图解析服务"""
    
    def __init__(self):
        self.api_key = settings.AI_API_KEY
        self.api_url = settings.AI_API_URL
        self.model = settings.AI_MODEL
    
    async def parse_command(self, command: str) -> dict:
        """
        解析用户命令，识别：
        - task_type: 任务类型
        - keywords: 关键词
        - output_structure: 输出结构要求
        - search_queries: 需要搜索的查询
        - file_processing: 文件处理需求
        - intent_summary: 任务意图摘要
        """
        prompt = f"""分析用户命令，提取任务信息：

命令：{command}

请返回JSON格式（不要包含```json标记，直接返回JSON）：
{{
    "task_type": "document_organize|knowledge_structure|content_generate|custom",
    "keywords": ["关键词1", "关键词2"],
    "output_structure": "表格|时间线|列表|文章",
    "search_queries": ["搜索词1", "搜索词2"],
    "file_processing": ["提取词汇", "整理格式"],
    "intent_summary": "任务意图摘要"
}}

说明：
- task_type: 
  - document_organize: 文档整理，如"整理文档中的英文词汇"
  - knowledge_structure: 知识梳理，如"输出历史脉络表"、"梳理诗人年表"
  - content_generate: 内容生成，如"搜索并生成报告"
  - custom: 自定义任务
- keywords: 提取的关键词
- output_structure: 输出的结构形式
- search_queries: 如果需要搜索网页，填写搜索词
- file_processing: 如果涉及文件处理，填写处理需求
- intent_summary: 用一句话概括任务意图"""

        try:
            result = await self._call_qwen(prompt)
            # 解析返回的JSON
            # 清理可能的markdown标记
            result = result.strip()
            if result.startswith("```"):
                result = result.split("```")[1]
                if result.startswith("json"):
                    result = result[4:]
                if result.endswith("```"):
                    result = result[:-3]
                result = result.strip()
            
            parsed = json.loads(result)
            
            # 验证并设置默认值
            return {
                "task_type": TaskType(parsed.get("task_type", "custom")),
                "keywords": parsed.get("keywords", []),
                "output_structure": parsed.get("output_structure", "文章"),
                "search_queries": parsed.get("search_queries", []),
                "file_processing": parsed.get("file_processing", []),
                "intent_summary": parsed.get("intent_summary", command[:50]),
            }
        except Exception as e:
            logger.error(f"意图解析失败: {e}")
            # 返回默认值
            return {
                "task_type": TaskType.CUSTOM,
                "keywords": [],
                "output_structure": "文章",
                "search_queries": [],
                "file_processing": [],
                "intent_summary": command[:50],
            }
    
    async def _call_qwen(self, prompt: str) -> str:
        """调用Qwen API"""
        if not self.api_key:
            raise ValueError("AI API Key未配置")
        
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        
        payload = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3,  # 低温度保证输出稳定
        }
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{self.api_url}/chat/completions",
                headers=headers,
                json=payload
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
