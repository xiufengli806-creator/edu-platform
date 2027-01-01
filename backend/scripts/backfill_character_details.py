"""生字释义与造句 AI 一次性补全脚本

为 grade_characters 表补全 meaning（字义解释）与 example_sentence（造句），
供故事阅读器「点字查详情」使用。

用法:
    cd backend && source venv/bin/activate
    python -m scripts.backfill_character_details --dry-run     # 试跑1批，不写库
    python -m scripts.backfill_character_details               # 补全全部缺失的字
    python -m scripts.backfill_character_details --limit 40    # 只处理40个字
    python -m scripts.backfill_character_details --force       # 重新生成（含已有的）

特性:
    - 幂等：默认跳过已有 meaning 的字，可重复执行
    - 容错：单批失败仅记录并继续，不中断整体流程
    - 分批：每批 20 字，减少 API 调用次数
"""
import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
from sqlalchemy import select

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.character import GradeCharacter

BATCH_SIZE = 20

SYSTEM_PROMPT = (
    "你是一位小学语文老师，擅长用孩子能听懂的话解释汉字。请严格按照要求的 JSON 格式输出，不要输出任何多余说明。"
)


def build_prompt(characters):
    """构建批量补全提示词"""
    lines = []
    for c in characters:
        words = ""
        try:
            word_list = json.loads(c.words) if c.words else []
            if word_list:
                words = f"（已有组词：{'、'.join(word_list[:3])}）"
        except (ValueError, TypeError):
            pass
        lines.append(f"- {c.character}  拼音：{c.pinyin or '未知'}{words}")

    char_lines = "\n".join(lines)
    return f"""请为下面这些小学生字，各写一条字义解释和一个例句。

{char_lines}

要求：
1. 释义(meaning)：20字以内，用小学生能听懂的话说清这个字的意思，不要用生僻词
2. 造句(sentence)：15字以内的完整句子，必须包含这个字，贴近孩子的生活场景
3. 严格按下面的 JSON 数组格式输出，元素顺序与上面的字一致：

[
  {{"character": "天", "meaning": "头顶上的空间，也指一日", "sentence": "今天的天空特别蓝。"}}
]"""


def parse_ai_json(content: str):
    """从 AI 返回内容中提取 JSON 数组（兼容 markdown 代码块包裹）"""
    match = re.search(r'```json\s*([\s\S]*?)\s*```', content)
    json_str = match.group(1) if match else content.strip()

    if json_str.startswith('```'):
        json_str = re.sub(r'^```\w*\n?', '', json_str)
        json_str = re.sub(r'\n?```$', '', json_str)

    data = json.loads(json_str)
    if isinstance(data, dict):
        # 兼容 {"characters": [...]} 之类的包裹
        for value in data.values():
            if isinstance(value, list):
                return value
        raise ValueError("返回的 JSON 对象中未找到数组")
    if not isinstance(data, list):
        raise ValueError("返回格式不是 JSON 数组")
    return data


async def call_ai(prompt: str) -> str:
    """调用大模型（与项目其他 AI 调用保持一致的方式）"""
    async with httpx.AsyncClient(timeout=120.0) as client:
        response = await client.post(
            f"{settings.AI_API_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {settings.AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_MODEL,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                "temperature": 0.3,
                "max_tokens": 3000,
            },
        )

    if response.status_code != 200:
        raise ValueError(f"AI API 调用失败: {response.status_code} - {response.text[:200]}")

    return response.json()["choices"][0]["message"]["content"]


async def backfill(dry_run: bool = False, limit: int = 0, force: bool = False):
    if not settings.AI_API_KEY:
        print("❌ AI_API_KEY 未配置，请先在 backend/.env 中设置")
        return 1

    async with AsyncSessionLocal() as db:
        query = select(GradeCharacter).order_by(GradeCharacter.grade, GradeCharacter.order_index)
        if not force:
            query = query.where(
                (GradeCharacter.meaning.is_(None)) | (GradeCharacter.meaning == "")
            )
        result = await db.execute(query)
        pending = list(result.scalars().all())

        if limit > 0:
            pending = pending[:limit]

        if not pending:
            print("✅ 所有生字都已有释义，无需补全（用 --force 可强制重新生成）")
            return 0

        batches = [pending[i:i + BATCH_SIZE] for i in range(0, len(pending), BATCH_SIZE)]
        if dry_run:
            batches = batches[:1]

        print(f"待补全 {len(pending)} 个字，共 {len(batches)} 批"
              f"{'（试跑模式，仅处理第1批且不写库）' if dry_run else ''}")

        filled = 0
        failed_batches = []

        for index, batch in enumerate(batches, start=1):
            chars_preview = "".join(c.character for c in batch)
            print(f"\n[{index}/{len(batches)}] {chars_preview}")

            try:
                content = await call_ai(build_prompt(batch))
                items = parse_ai_json(content)
            except Exception as exc:  # 单批失败不中断整体
                print(f"   ⚠️ 失败：{exc}")
                failed_batches.append(index)
                continue

            # 按汉字匹配回填，避免顺序错位
            by_char = {}
            for item in items:
                if isinstance(item, dict) and item.get("character"):
                    by_char[str(item["character"]).strip()] = item

            for char in batch:
                item = by_char.get(char.character)
                if not item:
                    print(f"   ⚠️ {char.character} 未返回结果，跳过")
                    continue

                meaning = str(item.get("meaning") or "").strip()
                sentence = str(item.get("sentence") or "").strip()
                if not meaning:
                    print(f"   ⚠️ {char.character} 释义为空，跳过")
                    continue

                if dry_run:
                    print(f"   {char.character}：{meaning} / {sentence}")
                else:
                    char.meaning = meaning[:200]
                    char.example_sentence = sentence
                filled += 1

            if not dry_run:
                await db.commit()
                print(f"   ✅ 已写入 {len(batch)} 字")

        print("\n" + "=" * 42)
        print(f"完成：成功处理 {filled} 字" + ("（试跑未写库）" if dry_run else ""))
        if failed_batches:
            print(f"失败批次：{failed_batches}（可重新执行本脚本，已完成的会自动跳过）")
        print("=" * 42)

    return 0


def main():
    parser = argparse.ArgumentParser(description="生字释义与造句 AI 补全")
    parser.add_argument("--dry-run", action="store_true", help="仅试跑第1批，不写入数据库")
    parser.add_argument("--limit", type=int, default=0, help="最多处理多少个字（0=不限）")
    parser.add_argument("--force", action="store_true", help="强制重新生成（含已有释义的字）")
    args = parser.parse_args()

    sys.exit(asyncio.run(backfill(dry_run=args.dry_run, limit=args.limit, force=args.force)))


if __name__ == "__main__":
    main()
