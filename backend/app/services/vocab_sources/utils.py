"""适配器共用的解析小工具（原先写在 vocab_series 路由里）"""
import json
from typing import Dict, List, Optional


def parse_items(raw) -> List[Dict]:
    """解析 content_items JSON，只保留有文本的词条"""
    if not raw:
        return []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except (ValueError, TypeError):
            return []
    if not isinstance(raw, list):
        return []
    return [it for it in raw if isinstance(it, dict) and (it.get("text") or it.get("word"))]


def infer_type(text: str, declared: Optional[str] = None) -> str:
    """判断词条类型。

    PU 的 content_items 全部没写 type，若一律当单词，625 个多词条目（占 41%）
    会被带进拼写/默写步骤，而这些步骤只对真实单词有意义，故按文本形态兜底推断。
    """
    if declared in ("word", "phrase", "sentence"):
        return declared
    t = (text or "").strip()
    if " " not in t:
        return "word"
    if t[-1:] in ("?", "!"):
        return "sentence"
    if t[:1].isupper() and len(t.split()) >= 3:
        return "sentence"
    return "phrase"


def phrase_brief(item: Dict) -> Optional[str]:
    """取词条首个短语，拼成「英文｜中文」（词表揭示后的扩展展示用）"""
    phrases = item.get("phrases")
    if isinstance(phrases, list) and phrases:
        p = phrases[0]
        phrase = (p.get("phrase") or "").strip()
        meaning = (p.get("meaning") or "").strip()
        if phrase:
            return f"{phrase}｜{meaning}" if meaning else phrase
    return None
