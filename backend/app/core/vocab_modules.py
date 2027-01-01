"""词汇 8 大模块的显示口径归一（API 出口单向转换，内容侧与存量数据都不动）

同一个模块在三处用了三套字段名，入库前核对才暴露：
  词族  契约 {core, members[], note} / PU 存量 {pattern, family_words[], rhyme_sentence} / 前端只认后者
  易混  契约 [{word, difference}] / PU 存量 [{word, explain}] / 前端要 [{confuse_with, compare, trick}]
  词缀  契约 {parts[], explain} / PU 存量 {prefix, root, suffix, explain} / 前端只认后者

不改内容侧（契约是给生产用的、已产 9160 词），也不改存量库（PU 数据在跑），
只在 API 出口把契约形态转成前端形态：前端一行代码不用动，两套数据源都能渲染。
已是前端口径的数据原样透传，避免把 PU 的 rhyme_sentence 之类改写坏。
"""
from typing import Any, Dict, List, Optional


def _family(value: Any) -> Any:
    """{core, members, note} -> {pattern, family_words, rhyme_sentence}"""
    if not isinstance(value, dict):
        return value
    if "members" not in value and "family_words" in value:
        return value  # 已是前端口径（PU 存量）
    return {
        "pattern": value.get("core"),
        "family_words": [_member(x) for x in (value.get("members") or []) if _member(x)],
        "rhyme_sentence": value.get("note"),
    }


def _member(item: Any) -> Optional[Dict[str, str]]:
    """词族成员：契约里是字符串，个别存量稿写成 {word, meaning}，两种都不许静默丢"""
    if isinstance(item, str):
        return {"word": item, "meaning": ""}
    if isinstance(item, dict) and item.get("word"):
        return {"word": str(item["word"]), "meaning": str(item.get("meaning") or "")}
    return None


def _confusion(value: Any) -> Any:
    """[{word, difference}] / [{word, explain}] -> [{confuse_with, compare, trick}]"""
    if not isinstance(value, list):
        return value
    out: List[Dict[str, Optional[str]]] = []
    for item in value:
        if not isinstance(item, dict):
            continue
        if "confuse_with" in item:
            out.append(item)
            continue
        out.append({
            "confuse_with": item.get("word"),
            "compare": item.get("difference") or item.get("explain") or "",
            "trick": item.get("trick"),
        })
    return out


def _parts(value: Any) -> Any:
    """{parts[], explain} -> {prefix, root, suffix, explain}

    契约把词缀拆成有序数组，前端口径按位置分三个槽：以 - 结尾的是前缀、
    以 - 开头的是后缀，其余算词根；都不带缀标记的合成词（home / work）
    全归词根用 + 连接，否则三个槽会空两个，展示成半截。
    """
    if not isinstance(value, dict):
        return value
    if "parts" not in value and ("prefix" in value or "root" in value or "suffix" in value):
        return value  # 已是前端口径
    prefix: List[str] = []
    root: List[str] = []
    suffix: List[str] = []
    for raw in value.get("parts") or []:
        part = str(raw)
        stripped = part.strip("-")
        if not stripped:
            root.append(part)
        elif part.startswith("-") and part.endswith("-"):
            # 首尾都标了接点的写法（-equ-）本身是词根：当前缀会显示成 ad--equ-
            root.append(stripped)
        elif part.endswith("-"):
            prefix.append(part)
        elif part.startswith("-"):
            suffix.append(part)
        else:
            root.append(part)
    return {
        "prefix": "-".join(x.rstrip("-") for x in prefix) + "-" if prefix else None,
        "root": " + ".join(root) if root else None,
        "suffix": suffix[0] if len(suffix) == 1 else ("+".join(suffix) if suffix else None),
        "explain": value.get("explain"),
    }


def to_display_modules(detail: Dict[str, Any]) -> Dict[str, Any]:
    """就地把词族/易混/词缀三个模块转成前端口径；null 与未知形态原样保留"""
    if not isinstance(detail, dict):
        return detail
    if "word_family" in detail:
        detail["word_family"] = _family(detail["word_family"])
    if "confusion_pairs" in detail:
        detail["confusion_pairs"] = _confusion(detail["confusion_pairs"])
    if "word_parts" in detail:
        detail["word_parts"] = _parts(detail["word_parts"])
    return detail
