"""
Web Fetch Service
网页爬取服务 - 使用httpx + BeautifulSoup
"""
import logging
from typing import List, Optional
import httpx
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class WebFetchService:
    """网页内容获取服务"""
    
    def __init__(self):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
    
    async def fetch_url(self, url: str) -> dict:
        """
        获取单个URL的内容
        返回：{url, title, content, markdown, error}
        """
        try:
            async with httpx.AsyncClient(
                timeout=30.0, 
                follow_redirects=True,
                headers=self.headers
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
                
                # 解析HTML
                soup = BeautifulSoup(response.text, 'html.parser')
                
                # 提取标题
                title = soup.title.string.strip() if soup.title else ""
                
                # 移除无关元素
                for element in soup(['script', 'style', 'nav', 'footer', 'aside', 'iframe', 'noscript']):
                    element.decompose()
                
                # 获取主要内容
                main_content = (
                    soup.find('main') or 
                    soup.find('article') or 
                    soup.find('div', class_='content') or
                    soup.find('div', class_='article') or
                    soup.find('body')
                )
                
                if main_content:
                    # 提取文本内容
                    text_content = main_content.get_text(separator='\n', strip=True)
                    
                    # 转换为Markdown格式
                    markdown_content = self._html_to_markdown(main_content)
                else:
                    text_content = soup.get_text(separator='\n', strip=True)
                    markdown_content = text_content
                
                # 清理内容
                text_content = self._clean_text(text_content)
                
                return {
                    "url": url,
                    "title": title,
                    "content": text_content[:10000],  # 限制长度
                    "markdown": markdown_content[:15000],  # Markdown可以稍长
                }
                
        except httpx.TimeoutException:
            logger.error(f"获取URL超时: {url}")
            return {"url": url, "error": "请求超时"}
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP错误: {url} - {e.response.status_code}")
            return {"url": url, "error": f"HTTP错误: {e.response.status_code}"}
        except Exception as e:
            logger.error(f"获取URL失败: {url} - {str(e)}")
            return {"url": url, "error": str(e)}
    
    async def fetch_multiple(self, urls: List[str]) -> List[dict]:
        """批量获取多个URL的内容"""
        results = []
        for url in urls:
            result = await self.fetch_url(url)
            results.append(result)
        return results
    
    def _html_to_markdown(self, element) -> str:
        """将HTML元素转换为Markdown"""
        markdown_lines = []
        
        for child in element.descendants:
            if child.name == 'h1':
                text = child.get_text(strip=True)
                if text:
                    markdown_lines.append(f"\n# {text}\n")
            elif child.name == 'h2':
                text = child.get_text(strip=True)
                if text:
                    markdown_lines.append(f"\n## {text}\n")
            elif child.name == 'h3':
                text = child.get_text(strip=True)
                if text:
                    markdown_lines.append(f"\n### {text}\n")
            elif child.name == 'h4':
                text = child.get_text(strip=True)
                if text:
                    markdown_lines.append(f"\n#### {text}\n")
            elif child.name == 'p':
                text = child.get_text(strip=True)
                if text:
                    markdown_lines.append(f"\n{text}\n")
            elif child.name == 'li':
                text = child.get_text(strip=True)
                if text:
                    markdown_lines.append(f"- {text}")
            elif child.name == 'strong' or child.name == 'b':
                text = child.get_text(strip=True)
                if text:
                    markdown_lines.append(f"**{text}**")
            elif child.name == 'em' or child.name == 'i':
                text = child.get_text(strip=True)
                if text:
                    markdown_lines.append(f"*{text}*")
            elif child.name == 'code':
                text = child.get_text(strip=True)
                if text:
                    markdown_lines.append(f"`{text}`")
            elif child.name == 'a':
                text = child.get_text(strip=True)
                href = child.get('href', '')
                if text and href:
                    markdown_lines.append(f"[{text}]({href})")
            elif child.name == 'br':
                markdown_lines.append("\n")
        
        # 合并并清理
        result = ''.join(markdown_lines)
        result = self._clean_text(result)
        return result
    
    def _clean_text(self, text: str) -> str:
        """清理文本内容"""
        # 移除多余空白
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            line = line.strip()
            if line:
                cleaned_lines.append(line)
        
        # 合并行
        result = '\n'.join(cleaned_lines)
        
        # 移除连续多个空行
        while '\n\n\n' in result:
            result = result.replace('\n\n\n', '\n\n')
        
        return result


# 单例实例
web_fetch_service = WebFetchService()
