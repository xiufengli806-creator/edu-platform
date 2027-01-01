"""
扩充语法知识点内容 - 为内容较少的知识点添加更多例句和讲解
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

EXPAND_PROMPT = """你是小学英语语法教学专家。请为以下知识点扩充讲解内容。

当前内容：
{current_content}

知识点信息：
- 名称：{topic_name}（{topic_name_en}）
- 板块：{board_label}

要求：
1. 保留现有内容，在此基础上扩充
2. 补充更多实用例句（至少再补 2-3 个）
3. 补充常见错误或易混点
4. 可以添加做题技巧或记忆口诀
5. 语言简洁生动，适合小学生

请严格按以下 JSON 格式输出（type 只能是 rule/example/tip/mistake 之一）：
```json
[
  {{"type": "rule", "title": "标题", "content": "内容"}},
  {{"type": "example", "title": "标题", "content": "内容"}},
  {{"type": "tip", "title": "标题", "content": "内容"}},
  {{"type": "mistake", "title": "标题", "content": "内容"}}
]
```

注意：输出内容应比原来更丰富，建议 6-8 个 section。只输出 JSON，不要其他内容。"""


async def expand_content(topic: GrammarTopic) -> list:
    """调用 AI 扩充知识点内容"""
    if not settings.AI_API_KEY:
        print(f"  ⚠️  AI_API_KEY 未配置")
        return []

    # 格式化当前内容
    current_sections = topic.sections or []
    current_text = ""
    for s in current_sections:
        type_label = {"rule": "规则", "example": "例句", "tip": "技巧", "mistake": "易错点"}.get(s.get("type", ""), "")
        current_text += f"【{type_label}】{s.get('title', '')}\n{s.get('content', '')}\n\n"

    board_label = BOARD_LABELS.get(topic.board, topic.board)
    prompt = EXPAND_PROMPT.format(
        current_content=current_text.strip() or "（暂无内容，请生成完整讲解）",
        topic_name=topic.name,
        topic_name_en=topic.name_en or "",
        board_label=board_label,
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
        print(f"  ⚠️  AI 扩充失败: {e}")
        return []


async def enrich_grammar_content():
    """扩充内容较少的知识点"""
    async with AsyncSessionLocal() as session:
        # 查找所有 L3 知识点
        result = await session.execute(
            select(GrammarTopic).where(
                GrammarTopic.level == 3,
                GrammarTopic.enabled == True
            ).order_by(GrammarTopic.board, GrammarTopic.parent_code, GrammarTopic.sort_order)
        )
        all_topics = result.scalars().all()
        
        # 筛选需要扩充的：sections 为 null 或 section 数量 <= 4
        topics_to_enrich = []
        for t in all_topics:
            if t.sections is None:
                topics_to_enrich.append(t)
            elif isinstance(t.sections, list) and len(t.sections) <= 4:
                topics_to_enrich.append(t)
            elif isinstance(t.sections, str):
                try:
                    secs = json.loads(t.sections)
                    if len(secs) <= 4:
                        topics_to_enrich.append(t)
                except:
                    topics_to_enrich.append(t)
        
        print(f"📋 找到 {len(topics_to_enrich)} 个需要扩充的知识点\n")
        
        enriched = 0
        failed = 0
        
        for topic in topics_to_enrich:
            current_count = len(topic.sections) if isinstance(topic.sections, list) else 0
            print(f"📝 {topic.code} — {topic.name} (当前 {current_count} sections)")
            
            sections = await expand_content(topic)
            
            if sections and len(sections) > current_count:
                topic.sections = sections
                topic.explanation_generated = True
                enriched += 1
                print(f"   ✅ 扩充到 {len(sections)} 个 section (+{len(sections) - current_count})")
            elif sections:
                topic.sections = sections
                enriched += 1
                print(f"   ✅ 更新为 {len(sections)} 个 section")
            else:
                failed += 1
                print(f"   ❌ 扩充失败")
            
            if (enriched + failed) % 5 == 0:
                await session.commit()
                print(f"   💾 已保存进度...")
        
        await session.commit()
        
        print(f"\n{'='*50}")
        print(f"✅ 完成！成功扩充 {enriched} 个，失败 {failed} 个")
        
        # 统计
        total_result = await session.execute(
            select(GrammarTopic).where(GrammarTopic.sections.isnot(None))
        )
        total_with_sections = len(total_result.scalars().all())
        
        # 统计 section 总数
        all_result = await session.execute(
            select(GrammarTopic).where(GrammarTopic.level == 3, GrammarTopic.enabled == True)
        )
        total_sections = 0
        for t in all_result.scalars().all():
            if isinstance(t.sections, list):
                total_sections += len(t.sections)
        
        print(f"📊 数据库中共 {total_with_sections} 个知识点有内容")
        print(f"📊 总计 {total_sections} 个 section")


if __name__ == "__main__":
    asyncio.run(enrich_grammar_content())
