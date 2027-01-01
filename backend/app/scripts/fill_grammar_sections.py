"""
为缺失内容的语法知识点生成讲解内容
使用 AI 生成 rule/example/tip/mistake 四段式讲解
"""
import asyncio
import json
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import httpx
from sqlalchemy import select
from app.core.database import AsyncSessionLocal
from app.models.grammar import GrammarTopic
from app.core.config import settings

BOARD_LABELS = {
    "part_of_speech": "词性篇",
    "sentence": "句子篇",
    "tense": "时态篇",
}

GENERATE_PROMPT = """你是小学英语语法教学专家。请为以下知识点生成讲解内容。

知识点信息：
- 名称：{topic_name}（{topic_name_en}）
- 板块：{board_label}
- 描述：{description}

要求：
1. 适合小学生理解，语言简洁生动
2. 用常见例子说明，例句要贴近小学生生活
3. 指出常见错误和易混点
4. 可以添加实用的做题技巧或记忆口诀

请严格按以下 JSON 格式输出（type 只能是 rule/example/tip/mistake 之一）：
```json
[
  {{"type": "rule", "title": "标题", "content": "内容"}},
  {{"type": "example", "title": "标题", "content": "内容"}},
  {{"type": "tip", "title": "标题", "content": "内容"}},
  {{"type": "mistake", "title": "标题", "content": "内容"}}
]
```

注意：输出内容应丰富实用，建议 4-6 个 section。只输出 JSON，不要其他内容。"""


async def generate_content(topic: GrammarTopic) -> list:
    """调用 AI 生成知识点内容"""
    if not settings.AI_API_KEY:
        print(f"  ⚠️  AI_API_KEY 未配置")
        return []

    board_label = BOARD_LABELS.get(topic.board, topic.board)
    prompt = GENERATE_PROMPT.format(
        topic_name=topic.name,
        topic_name_en=topic.name_en or "",
        board_label=board_label,
        description=topic.description or "",
    )

    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(
                f"{settings.AI_API_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.AI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.AI_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.6,
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]

            # 提取 JSON
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]

            sections = json.loads(content.strip())
            if isinstance(sections, list) and len(sections) > 0:
                return sections
            else:
                print(f"  ⚠️  AI 返回格式异常")
                return []
    except Exception as e:
        print(f"  ⚠️  AI 生成失败: {e}")
        return []


async def fill_missing_sections():
    """为缺失内容的知识点生成讲解"""
    async with AsyncSessionLocal() as session:
        # 查找所有缺失的 L3 知识点
        result = await session.execute(
            select(GrammarTopic).where(
                GrammarTopic.level == 3,
                GrammarTopic.enabled == True,
                GrammarTopic.sections.is_(None)
            ).order_by(GrammarTopic.board, GrammarTopic.parent_code, GrammarTopic.sort_order)
        )
        missing_topics = result.scalars().all()
        
        print(f"📋 找到 {len(missing_topics)} 个缺失内容的知识点\n")
        
        generated = 0
        failed = 0
        
        for topic in missing_topics:
            print(f"📝 {topic.code} — {topic.name}")
            
            sections = await generate_content(topic)
            
            if sections:
                topic.sections = sections
                topic.explanation_generated = True
                generated += 1
                print(f"   ✅ 生成 {len(sections)} 个 section")
            else:
                failed += 1
                print(f"   ❌ 生成失败")
            
            # 每生成 5 个提交一次
            if (generated + failed) % 5 == 0:
                await session.commit()
                print(f"   💾 已保存进度...")
        
        await session.commit()
        
        print(f"\n{'='*50}")
        print(f"✅ 完成！成功生成 {generated} 个，失败 {failed} 个")
        
        # 统计
        total_result = await session.execute(
            select(GrammarTopic).where(GrammarTopic.sections.isnot(None))
        )
        total_with_sections = len(total_result.scalars().all())
        print(f"📊 数据库中共 {total_with_sections} 个知识点有 sections 内容")


if __name__ == "__main__":
    asyncio.run(fill_missing_sections())
