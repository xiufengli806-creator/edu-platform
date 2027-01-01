"""
AI Content Parser
Uses LLM to parse scraped content and extract structured data
"""
import json
import re
from typing import List, Dict, Any, Optional
from dataclasses import asdict

from app.scraper_services.interfaces import (
    IContentParser,
    ParsedQuestion,
    ParsedKnowledge,
)
from app.core.config import settings


class AIContentParser(IContentParser):
    """AI辅助内容解析服务
    
    使用大语言模型解析爬取的试题和知识点内容
    """
    
    # 试题解析提示词模板
    QUESTION_PARSE_PROMPT = """你是一个专业的试题解析助手。请分析以下内容，提取试题信息。

内容：
{content}

请以JSON格式返回以下信息：
1. question_type: 题型（choice/fill_blank/short_answer/essay）
2. content: 题目内容
   - text: 题干文本
   - options: 选项列表（选择题）
3. answer: 答案信息
   - correct: 正确答案
   - explanation: 答案说明
4. analysis: 解析说明
5. knowledge_points: 相关知识点编码列表（根据内容推断，格式如：EN-PU0-G-BE-IS）
6. difficulty: 难度评估（1-5）
7. confidence: 解析置信度（0.0-1.0）

只返回JSON，不要其他内容。"""

    # 知识点解析提示词模板
    KNOWLEDGE_PARSE_PROMPT = """你是一个专业的知识点解析助手。请分析以下内容，提取知识点信息。

内容：
{content}

请以JSON格式返回以下信息：
1. name: 知识点名称
2. code: 知识点编码（如：EN-PU0-G-BE-IS，根据内容推断）
3. description: 知识点描述
4. dimension: 维度（grammar/vocabulary/topic/phonics/pattern/skill）
5. content_sections: 内容分段列表，每段包含：
   - title: 分段标题
   - content: 分段内容
   - type: 类型（definition/example/usage/note）
6. related_kp_codes: 相关知识点编码列表
7. confidence: 解析置信度（0.0-1.0）

只返回JSON，不要其他内容。"""
    
    def __init__(
        self,
        api_key: Optional[str] = None,
        api_url: Optional[str] = None,
        model: str = "gpt-4",
        max_tokens: int = 2000,
    ):
        """初始化AI解析器
        
        Args:
            api_key: API密钥
            api_url: API地址
            model: 模型名称
            max_tokens: 最大token数
        """
        self.api_key = api_key or settings.AI_API_KEY
        self.api_url = api_url or settings.AI_API_URL
        self.model = model
        self.max_tokens = max_tokens
        self._client = None
    
    def _get_client(self):
        """获取AI客户端（延迟初始化）"""
        if self._client is None:
            try:
                import openai
                self._client = openai.AsyncOpenAI(
                    api_key=self.api_key,
                    base_url=self.api_url if self.api_url else None,
                )
            except ImportError:
                raise RuntimeError("openai package not installed. Please install it with: pip install openai")
        return self._client
    
    async def _call_llm(self, prompt: str) -> str:
        """调用LLM API
        
        Args:
            prompt: 提示词
            
        Returns:
            str: LLM响应内容
        """
        if not self.api_key:
            # 没有配置API Key时返回模拟数据
            return await self._mock_response(prompt)
        
        client = self._get_client()
        
        response = await client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": "你是一个专业的教育内容解析助手。"},
                {"role": "user", "content": prompt},
            ],
            max_tokens=self.max_tokens,
            temperature=0.3,
        )
        
        return response.choices[0].message.content
    
    async def _mock_response(self, prompt: str) -> str:
        """模拟响应（用于测试）"""
        if "试题" in prompt:
            return json.dumps({
                "question_type": "choice",
                "content": {
                    "text": "示例题目",
                    "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"]
                },
                "answer": {
                    "correct": "A",
                    "explanation": "这是正确答案"
                },
                "analysis": "这是解析内容",
                "knowledge_points": [],
                "difficulty": 3,
                "confidence": 0.5
            }, ensure_ascii=False)
        else:
            return json.dumps({
                "name": "示例知识点",
                "code": None,
                "description": "这是知识点描述",
                "dimension": "grammar",
                "content_sections": [],
                "related_kp_codes": [],
                "confidence": 0.5
            }, ensure_ascii=False)
    
    async def parse_questions(
        self,
        raw_content: str,
        url: str
    ) -> List[ParsedQuestion]:
        """解析试题内容
        
        Args:
            raw_content: 原始内容（HTML或文本）
            url: 来源URL
            
        Returns:
            List[ParsedQuestion]: 解析后的试题列表
        """
        # 先清理HTML标签
        text_content = self._clean_html(raw_content)
        
        # 分割成多个试题块
        question_blocks = self._split_questions(text_content)
        
        results = []
        for block in question_blocks:
            if len(block.strip()) < 10:
                continue
            
            try:
                # 调用LLM解析
                prompt = self.QUESTION_PARSE_PROMPT.format(content=block)
                response = await self._call_llm(prompt)
                
                # 解析JSON响应
                data = self._parse_json_response(response)
                
                if data:
                    question = ParsedQuestion(
                        question_type=data.get("question_type", "choice"),
                        content=data.get("content", {"text": block}),
                        answer=data.get("answer", {"correct": ""}),
                        analysis=data.get("analysis"),
                        knowledge_point_codes=data.get("knowledge_points", []),
                        difficulty=data.get("difficulty"),
                        confidence=data.get("confidence", 0.5),
                    )
                    results.append(question)
                    
            except Exception as e:
                # 解析失败，创建基础记录
                results.append(ParsedQuestion(
                    question_type="unknown",
                    content={"text": block[:500]},
                    answer={"correct": ""},
                    confidence=0.0,
                ))
        
        return results
    
    async def parse_knowledge(
        self,
        raw_content: str,
        url: str
    ) -> ParsedKnowledge:
        """解析知识点内容
        
        Args:
            raw_content: 原始内容（HTML或文本）
            url: 来源URL
            
        Returns:
            ParsedKnowledge: 解析后的知识点
        """
        # 清理HTML标签
        text_content = self._clean_html(raw_content)
        
        try:
            # 调用LLM解析
            prompt = self.KNOWLEDGE_PARSE_PROMPT.format(content=text_content[:3000])
            response = await self._call_llm(prompt)
            
            # 解析JSON响应
            data = self._parse_json_response(response)
            
            if data:
                return ParsedKnowledge(
                    name=data.get("name", "未知知识点"),
                    description=data.get("description"),
                    code=data.get("code"),
                    dimension=data.get("dimension"),
                    content_sections=data.get("content_sections", []),
                    related_kp_codes=data.get("related_kp_codes", []),
                    confidence=data.get("confidence", 0.5),
                )
                
        except Exception as e:
            pass
        
        # 解析失败，返回基础信息
        return ParsedKnowledge(
            name="解析失败",
            description=text_content[:500],
            confidence=0.0,
        )
    
    async def match_knowledge_points(
        self,
        text: str,
        knowledge_point_codes: List[str]
    ) -> List[Dict[str, Any]]:
        """匹配知识点
        
        Args:
            text: 待匹配文本
            knowledge_point_codes: 候选知识点编码列表
            
        Returns:
            List[Dict]: 匹配结果，包含知识点编码和匹配度
        """
        if not knowledge_point_codes:
            return []
        
        results = []
        for code in knowledge_point_codes:
            # 简单的关键词匹配
            # 实际应用中可以使用更复杂的匹配算法
            score = self._calculate_relevance(text, code)
            results.append({
                "code": code,
                "score": score,
            })
        
        # 按匹配度排序
        results.sort(key=lambda x: x["score"], reverse=True)
        return results
    
    async def estimate_difficulty(self, question: ParsedQuestion) -> int:
        """评估试题难度
        
        Args:
            question: 解析后的试题
            
        Returns:
            int: 难度等级 1-5
        """
        if question.difficulty:
            return question.difficulty
        
        # 基于题目类型和内容长度估算
        base_difficulty = {
            "choice": 2,
            "fill_blank": 3,
            "short_answer": 3,
            "essay": 4,
        }
        
        difficulty = base_difficulty.get(question.question_type, 3)
        
        # 根据内容长度调整
        text_len = len(question.content.get("text", ""))
        if text_len > 200:
            difficulty = min(5, difficulty + 1)
        elif text_len < 50:
            difficulty = max(1, difficulty - 1)
        
        return difficulty
    
    def _clean_html(self, html: str) -> str:
        """清理HTML标签"""
        # 移除script和style标签及其内容
        text = re.sub(r'<script[^>]*>.*?</script>', '', html, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r'<style[^>]*>.*?</style>', '', text, flags=re.DOTALL | re.IGNORECASE)
        
        # 移除所有HTML标签
        text = re.sub(r'<[^>]+>', ' ', text)
        
        # 清理多余空白
        text = re.sub(r'\s+', ' ', text)
        text = text.strip()
        
        return text
    
    def _split_questions(self, text: str) -> List[str]:
        """分割文本为多个试题块"""
        # 尝试按题号分割
        pattern = r'(?:^|\n)\s*(\d+)[\.、）]\s*'
        parts = re.split(pattern, text)
        
        if len(parts) > 3:
            # 重新组合题号和内容
            questions = []
            for i in range(1, len(parts), 2):
                if i + 1 < len(parts):
                    questions.append(f"{parts[i]}. {parts[i+1]}")
            return questions
        
        # 如果没有找到题号，返回整个文本
        return [text] if text.strip() else []
    
    def _parse_json_response(self, response: str) -> Optional[dict]:
        """解析JSON响应"""
        try:
            # 尝试直接解析
            return json.loads(response)
        except json.JSONDecodeError:
            pass
        
        # 尝试提取JSON块
        json_match = re.search(r'```json\s*([\s\S]*?)\s*```', response)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # 尝试提取花括号内容
        brace_match = re.search(r'\{[\s\S]*\}', response)
        if brace_match:
            try:
                return json.loads(brace_match.group(0))
            except json.JSONDecodeError:
                pass
        
        return None
    
    def _calculate_relevance(self, text: str, code: str) -> float:
        """计算文本与知识点编码的相关性"""
        # 简化实现：基于编码关键词匹配
        code_parts = code.split("-")
        score = 0.0
        
        for part in code_parts:
            if part.lower() in text.lower():
                score += 0.2
        
        return min(1.0, score)


class MockContentParser(IContentParser):
    """模拟内容解析器（用于测试）"""
    
    async def parse_questions(
        self,
        raw_content: str,
        url: str
    ) -> List[ParsedQuestion]:
        """返回模拟的试题"""
        return [
            ParsedQuestion(
                question_type="choice",
                content={
                    "text": "示例选择题",
                    "options": ["A. 选项1", "B. 选项2", "C. 选项3", "D. 选项4"]
                },
                answer={"correct": "A", "explanation": "这是正确答案"},
                analysis="这是解析内容",
                knowledge_point_codes=["EN-PU0-G-BE"],
                difficulty=2,
                confidence=0.8,
            )
        ]
    
    async def parse_knowledge(
        self,
        raw_content: str,
        url: str
    ) -> ParsedKnowledge:
        """返回模拟的知识点"""
        return ParsedKnowledge(
            name="示例知识点",
            description="这是知识点描述",
            dimension="grammar",
            content_sections=[
                {"title": "定义", "content": "这是定义内容", "type": "definition"}
            ],
            related_kp_codes=[],
            confidence=0.8,
        )
    
    async def match_knowledge_points(
        self,
        text: str,
        knowledge_point_codes: List[str]
    ) -> List[Dict[str, Any]]:
        """返回模拟的匹配结果"""
        return [{"code": code, "score": 0.5} for code in knowledge_point_codes]
    
    async def estimate_difficulty(self, question: ParsedQuestion) -> int:
        """返回模拟的难度"""
        return 3
