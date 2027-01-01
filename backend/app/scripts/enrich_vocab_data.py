"""
为单词生成丰富的学习内容（8 大模块）
自然拼读 / 词性多义 / 常用短语 / 造句 / 词族 / 易混辨析 / 词根词缀 / 助记
"""
import asyncio
import json
import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

import httpx
from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified
from app.core.database import AsyncSessionLocal
from app.models.knowledge_point import KnowledgePoint
from app.core.config import settings

BATCH_SIZE = 3  # 每批处理几个单词

ENRICH_PROMPT = """你是小学英语教学专家。请为以下英语单词生成丰富的学习内容，帮助小学生全方位掌握单词。

单词列表：
{word_list}

【自然拼读规则参考】
请根据以下核心拼读规则分析每个单词的发音结构：

1. 短元音规则（闭音节）：元音后跟辅音结尾，发短音
   - a→/æ/ (cat), e→/ɛ/ (bed), i→/ɪ/ (sit), o→/ɒ/ (hot), u→/ʌ/ (cup)

2. 魔法 E 规则（开音节）：词尾不发音的 e 使前面元音发长音（字母本音）
   - a_e→/eɪ/ (cake), i_e→/aɪ/ (kite), o_e→/əʊ/ (home), u_e→/juː/ (cute)

3. 元音组合规则：两个元音字母组合发一个长音
   - ai/ay→/eɪ/ (rain, play), ea/ee→/iː/ (team, bee), oa/ow→/əʊ/ (boat, snow)
   - oo→/uː/ (moon) 或 // (book), ou/ow→/aʊ/ (house, cow)
   - oi/oy→/ɔɪ/ (coin, toy), ar→/ɑː/ (car), er/ir/ur→/ɜː/ (her, bird, turn)
   - or→/ɔː/ (fork), al→/ɔːl/ (ball), igh→/aɪ/ (light), augh→/ɔː/ (laugh)

4. 辅音组合规则：
   - 辅音连缀：bl, br, cl, cr, dr, fl, fr, gl, gr, pl, pr, sk, sl, sm, sn, sp, st, sw, tr, scr, spr, str
   - 辅音字母组合（发一个音）：ch→/tʃ/, sh→/ʃ/, th→/θ/或/ð/, ph→/f/, wh→/w/, ck→/k/, ng→/ŋ/

5. 特殊规则：
   - 软 C/G：c 在 e,i,y 前发/s/（city），g 在 e,i,y 前发/dʒ/（giant）
   - 硬 C/G：c 在 a,o,u 前发/k/（cat），g 在 a,o,u 前发/g/（go）
   - qu 总是发/kw/（queen）
   - 词尾 -le：前面辅音+/əl/（apple, table）
   - 双写辅音：中间元音发短音（rabbit, summer）

要求：
1. 所有内容适合小学生，语言简洁生动有趣
2. 例句贴近小学生日常生活（学校、家庭、朋友、动物、食物等）
3. 自然拼读是核心，必须准确应用上述规则分析单词
4. 词族只在该词有明显韵脚模式时填写（如 -at, -ool, -ig 等），否则设为 null
5. 易混辨析只在确实有易混词时填写，否则设为 null
6. 词根词缀只对较长单词（一般≥6个字母）或含常见词缀的词填写，短词设为 null
7. 助记要有趣好记，可用谐音、联想、画面感等方式

请严格按以下 JSON 格式输出，只输出 JSON 不要其他内容：
```json
[
  {{
    "word": "单词原文（必须与输入一致）",
    "phonics": {{
      "syllables": ["音", "节"],
      "syllable_display": "音·节",
      "syllable_type": "闭音节/开音节/魔法E/元音组合/辅音组合等",
      "decode_steps": [
        {{"letters": "字母组合", "sound": "/音标/", "hint": "儿童友好的发音提示，如'像吹蜡烛fu——'"}}
      ],
      "rules": [
        {{"rule": "规则名称（如'魔法E规则'、'短元音规则'）", "explain": "用儿童能懂的语言解释规则", "examples": ["ex1", "ex2"]}}
      ]
    }},
    "pos_info": [
      {{"pos": "n./v./adj./adv.", "meaning": "中文释义", "example": "English example."}}
    ],
    "phrases": [
      {{"phrase": "短语", "meaning": "中文意思", "example": "例句."}}
    ],
    "sentences": [
      {{"en": "English sentence.", "zh": "中文翻译。"}}
    ],
    "word_family": {{
      "pattern": "-xx",
      "family_words": [{{"word": "w1", "meaning": "意思"}}],
      "rhyme_sentence": "A fun rhyme sentence."
    }},
    "confusion_pairs": [
      {{"confuse_with": "word", "compare": "区别说明", "trick": "记忆窍门"}}
    ],
    "word_parts": {{
      "prefix": "前缀或null",
      "root": "词根",
      "suffix": "后缀或null",
      "explain": "词根含义说明"
    }},
    "memory_tip": "趣味助记方法"
  }}
]
```

注意：
- word_family / confusion_pairs / word_parts 没有时设为 null，不要硬编
- phrases 至少 2 个，sentences 至少 2 个
- pos_info 小学生只需 1-2 个常见义项
- decode_steps 要覆盖单词的每个发音部分
- syllable_type 必须填写，说明该单词属于哪种音节类型
- rules 中要引用上述拼读规则，给出规则名称和具体应用"""


def _extract_words(content_items: list) -> list:
    """从 content_items 提取单词基本信息"""
    words = []
    for item in content_items:
        if not isinstance(item, dict):
            continue
        text = item.get("text") or item.get("word", "")
        if not text:
            continue
        words.append({
            "text": text.strip(),
            "phonetic": item.get("phonetic", ""),
            "meaning": item.get("meaning", ""),
            "example": item.get("example", ""),
        })
    return words


def _is_already_enriched(item: dict) -> bool:
    """检查单词是否已经有丰富数据（包含音节类型）"""
    phonics = item.get("phonics")
    if not phonics:
        return False
    # 检查是否有音节类型（新字段）
    if not phonics.get("syllable_type"):
        return False
    return bool(item.get("phrases") and item.get("sentences"))


async def _call_ai(words: list[dict]) -> list[dict]:
    """调用 AI 为一批单词生成丰富内容"""
    word_list_text = ""
    for i, w in enumerate(words, 1):
        word_list_text += f"{i}. {w['text']}  {w['phonetic']}  {w['meaning']}\n"

    prompt = ENRICH_PROMPT.format(word_list=word_list_text.strip())

    try:
        async with httpx.AsyncClient(timeout=120.0) as client:
            resp = await client.post(
                f"{settings.AI_API_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {settings.AI_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": settings.AI_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": 0.7,
                },
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]

            # 提取 JSON
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0]
            elif "```" in content:
                content = content.split("```")[1].split("```")[0]

            results = json.loads(content.strip())
            if isinstance(results, list):
                return results
            return []
    except Exception as e:
        print(f"   ❌ AI 调用失败: {e}")
        return []


def _merge_enriched(original: dict, enriched: dict) -> dict:
    """将 AI 生成的丰富数据合并到原始单词数据中"""
    result = dict(original)  # 保留原有字段

    # 合并各模块
    field_map = {
        "phonics": "phonics",
        "pos_info": "pos_info",
        "phrases": "phrases",
        "sentences": "sentences",
        "word_family": "word_family",
        "confusion_pairs": "confusion_pairs",
        "word_parts": "word_parts",
        "memory_tip": "memory_tip",
    }
    for src_key, dst_key in field_map.items():
        if src_key in enriched and enriched[src_key] is not None:
            result[dst_key] = enriched[src_key]

    return result


async def enrich_vocab_data():
    """为所有词汇知识点中的单词生成丰富学习内容"""
    if not settings.AI_API_KEY:
        print("❌ AI_API_KEY 未配置，无法运行")
        return

    async with AsyncSessionLocal() as session:
        # 查找所有英语词汇知识点
        result = await session.execute(
            select(KnowledgePoint).where(
                KnowledgePoint.subject == "EN",
                KnowledgePoint.dimension == "vocabulary",
                KnowledgePoint.content_items.isnot(None),
            ).order_by(KnowledgePoint.level, KnowledgePoint.unit, KnowledgePoint.name)
        )
        kps = result.scalars().all()

        if not kps:
            print("❌ 未找到词汇知识点")
            return

        # 统计
        total_words = 0
        already_enriched = 0
        to_enrich = 0

        for kp in kps:
            items = kp.content_items if isinstance(kp.content_items, list) else json.loads(kp.content_items or "[]")
            for item in items:
                if not isinstance(item, dict):
                    continue
                text = item.get("text") or item.get("word", "")
                if not text:
                    continue
                total_words += 1
                if _is_already_enriched(item):
                    already_enriched += 1
                else:
                    to_enrich += 1

        print(f"📋 找到 {len(kps)} 个词汇知识点，共 {total_words} 个单词")
        print(f"   已丰富: {already_enriched}，待丰富: {to_enrich}")
        print(f"{'='*60}\n")

        if to_enrich == 0:
            print("✅ 所有单词已丰富，无需处理")
            return

        enriched_count = 0
        failed_count = 0
        saved_count = 0
        start_time = time.time()

        # 逐知识点处理
        for kp in kps:
            items = kp.content_items if isinstance(kp.content_items, list) else json.loads(kp.content_items or "[]")
            if not isinstance(items, list):
                continue

            # 提取需要丰富的单词
            need_enrich = []
            for idx, item in enumerate(items):
                if not isinstance(item, dict):
                    continue
                text = item.get("text") or item.get("word", "")
                if not text:
                    continue
                if not _is_already_enriched(item):
                    need_enrich.append((idx, item))

            if not need_enrich:
                continue

            kp_name = kp.name or kp.code or kp.id
            print(f"📖 {kp.level} {kp_name} — {len(need_enrich)} 个单词待丰富")

            # 分批处理
            for batch_start in range(0, len(need_enrich), BATCH_SIZE):
                batch = need_enrich[batch_start:batch_start + BATCH_SIZE]
                batch_words = [{"text": w.get("text") or w.get("word", ""),
                                "phonetic": w.get("phonetic", ""),
                                "meaning": w.get("meaning", ""),
                                "example": w.get("example", "")}
                               for _, w in batch]

                word_names = "、".join(w["text"] for w in batch_words)
                print(f"   🔄 生成中: {word_names}")

                ai_results = await _call_ai(batch_words)

                if not ai_results:
                    failed_count += len(batch)
                    print(f"   ❌ 本批失败")
                    continue

                # 按 word 字段匹配结果
                result_map = {}
                for r in ai_results:
                    w = r.get("word", "")
                    if w:
                        result_map[w.lower()] = r

                for idx, original_item in batch:
                    word_text = (original_item.get("text") or original_item.get("word", "")).lower()
                    if word_text in result_map:
                        items[idx] = _merge_enriched(original_item, result_map[word_text])
                        enriched_count += 1
                    else:
                        failed_count += 1

                saved_count += len(batch)

                # 每处理 10 个词打印进度
                if saved_count % 10 < BATCH_SIZE:
                    elapsed = time.time() - start_time
                    rate = enriched_count / max(elapsed / 60, 0.1)
                    remaining = (to_enrich - enriched_count - failed_count) / max(rate, 0.1)
                    print(f"   💾 进度: {enriched_count}/{to_enrich} | "
                          f"速度: {rate:.1f}词/分 | 预计剩余: {remaining:.0f}分钟")

            # 保存更新后的 content_items（用新列表确保 SQLAlchemy 检测变更）
            kp.content_items = list(items)
            flag_modified(kp, "content_items")

            # 每 5 个知识点提交一次
            if (enriched_count + failed_count) % 15 < len(need_enrich):
                await session.commit()
                print(f"   💾 已保存\n")

        # 最终提交
        await session.commit()

        elapsed = time.time() - start_time
        print(f"\n{'='*60}")
        print(f"✅ 完成！成功丰富 {enriched_count} 个单词，失败 {failed_count} 个")
        print(f"⏱️ 总耗时: {elapsed/60:.1f} 分钟")

        # 最终统计
        result2 = await session.execute(
            select(KnowledgePoint).where(
                KnowledgePoint.subject == "EN",
                KnowledgePoint.dimension == "vocabulary",
                KnowledgePoint.content_items.isnot(None),
            )
        )
        kps2 = result2.scalars().all()
        enriched_total = 0
        total_total = 0
        for kp in kps2:
            items = kp.content_items if isinstance(kp.content_items, list) else []
            for item in items:
                if isinstance(item, dict) and (item.get("text") or item.get("word")):
                    total_total += 1
                    if _is_already_enriched(item):
                        enriched_total += 1

        print(f"📊 数据库中 {enriched_total}/{total_total} 个单词已有丰富内容")


if __name__ == "__main__":
    asyncio.run(enrich_vocab_data())
