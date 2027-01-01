"""
AI Content Processor Service
AI内容处理服务
"""
import json
import logging
from typing import Optional, List
import httpx
from app.core.config import settings
from app.models.ai_assistant import TaskType

logger = logging.getLogger(__name__)


class AIContentProcessor:
    """AI内容处理服务"""
    
    def __init__(self):
        self.api_key = settings.AI_API_KEY
        self.api_url = settings.AI_API_URL
        self.model = settings.AI_MODEL
    
    async def process(
        self,
        task_type: TaskType,
        command: str,
        sources: List[str],
        output_structure: str = "文章"
    ) -> str:
        """
        处理内容并生成结果
        返回Markdown格式
        """
        # 构建提示词
        prompt = self._build_prompt(task_type, command, sources, output_structure)
        
        try:
            result = await self._call_qwen(prompt)
            return result
        except Exception as e:
            logger.error(f"AI处理失败: {e}")
            raise
    
    def _build_prompt(
        self,
        task_type: TaskType,
        command: str,
        sources: List[str],
        output_structure: str
    ) -> str:
        """构建处理提示词"""
        
        source_content = "\n\n---\n\n".join(sources) if sources else "无外部内容"
        
        structure_guide = {
            "表格": "请使用Markdown表格格式输出，包含清晰的表头和内容行。",
            "时间线": "请按时间顺序排列，每个条目标注时间节点和关键内容。",
            "列表": "请使用有序或无序列表，条目清晰、简洁。",
            "文章": "请以文章形式输出，段落清晰，逻辑连贯。"
        }
        
        task_guide = {
            TaskType.DOCUMENT_ORGANIZE: "你是一个文档整理专家。请根据用户命令，从提供的内容中提取和整理相关信息。",
            TaskType.KNOWLEDGE_STRUCTURE: "你是一个知识整理专家。请根据用户命令，梳理知识结构，生成清晰的内容。",
            TaskType.CONTENT_GENERATE: "你是一个内容创作专家。请根据用户命令和提供的信息，创作高质量的内容。",
            TaskType.CUSTOM: "你是一个智能助手。请根据用户命令完成任务。"
        }
        
        prompt = f"""{task_guide.get(task_type, task_guide[TaskType.CUSTOM])}

用户命令：{command}

{structure_guide.get(output_structure, structure_guide["文章"])}

参考内容：
{source_content}

请根据用户命令和参考内容，生成结果。直接输出内容，不要包含额外的解释。
如果输出结构是表格，请使用Markdown表格格式。
如果是时间线，请标注时间节点。
"""
        return prompt
    
    async def generate_history_timeline(self, topic: str) -> str:
        """生成历史脉络表"""
        prompt = f"""请生成"{topic}"的历史脉络表。

要求：
1. 使用Markdown表格格式
2. 包含以下列：时间段/朝代、关键事件、关键人物、历史意义
3. 按时间顺序排列
4. 内容准确、简洁

请直接输出表格："""
        
        return await self._call_qwen(prompt)
    
    async def generate_poet_timeline(self, poet: str) -> str:
        """生成诗人年表"""
        prompt = f"""请生成诗人"{poet}"的生平年表。

要求：
1. 使用Markdown表格格式
2. 包含以下列：年份/年龄、主要事件、代表作品、创作背景
3. 按时间顺序排列
4. 突出重要的人生节点和创作高峰

请直接输出表格："""
        
        return await self._call_qwen(prompt)
    
    async def extract_vocabulary(self, content: str) -> str:
        """提取英文词汇"""
        prompt = f"""请从以下内容中提取所有英文词汇，并整理成词汇表。

内容：
{content}

要求：
1. 使用Markdown表格格式
2. 包含以下列：单词、词性、释义、例句（如有）
3. 按字母顺序排列
4. 只提取有实际意义的词汇（排除简单冠词、介词等）

请直接输出表格："""
        
        return await self._call_qwen(prompt)
    
    async def smart_search(self, command: str) -> tuple[bool, str]:
        """
        AI智能搜索：判断是否需要网络信息，并获取相关内容
        返回: (是否需要搜索, 搜索结果内容)
        """
        # Step 1: 判断是否需要搜索
        analyze_prompt = f"""分析以下用户需求，判断是否需要搜索网络信息才能更好地完成任务。

用户需求：{command}

请只回答 YES 或 NO：
- YES: 如果需要搜索最新的信息、实时数据、具体网页内容等
- NO: 如果可以基于通用知识或用户提供的文档内容完成

回答："""

        try:
            need_search = await self._call_qwen(analyze_prompt)
            need_search = "YES" in need_search.upper()

            if not need_search:
                return False, ""

            # Step 2: 提取搜索关键词
            keyword_prompt = f"""根据用户需求，提取用于网络搜索的关键词。

用户需求：{command}

请只输出3-5个搜索关键词，用逗号分隔："""

            keywords = await self._call_qwen(keyword_prompt)
            keywords = [k.strip() for k in keywords.replace("，", ",").split(",") if k.strip()]

            if not keywords:
                return False, ""

            # Step 3: 使用大模型内置搜索能力生成相关内容
            # 这里让大模型基于其知识库生成相关的背景信息
            search_prompt = f"""请基于你的知识，为以下搜索关键词提供详细的背景信息和相关内容：

搜索关键词：{', '.join(keywords)}

原始需求：{command}

请提供：
1. 相关的背景知识
2. 重要的事实和数据
3. 相关的时间线和事件

内容："""

            search_content = await self._call_qwen(search_prompt)
            return True, search_content

        except Exception as e:
            logger.error(f"AI智能搜索失败: {e}")
            return False, ""

    async def process_with_smart_search(
        self,
        task_type: TaskType,
        command: str,
        sources: List[str],
        output_structure: str = "文章",
        enable_smart_search: bool = False
    ) -> tuple[str, List[str]]:
        """
        处理内容并生成结果（支持AI智能搜索）
        返回: (结果内容, 数据源列表)
        """
        data_sources = []

        # 如果启用智能搜索，尝试获取网络信息
        if enable_smart_search:
            need_search, search_content = await self.smart_search(command)
            if need_search and search_content:
                sources.append(f"[AI智能搜索结果]\n{search_content}")
                data_sources.append("AI智能搜索")

        # 调用原有处理逻辑
        result = await self.process(task_type, command, sources, output_structure)
        return result, data_sources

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
            "temperature": 0.7,
        }

        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(
                f"{self.api_url}/chat/completions",
                headers=headers,
                json=payload
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
