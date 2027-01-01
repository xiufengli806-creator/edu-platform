"""
知识乐园内容导入脚本
将 rawdata/edu 下的 md 知识框架解析为 知识域→内容单元→知识块 结构入库，并自动生成域级大关卡。

用法（在 backend 目录下）：
    python scripts/import_park_content.py            # 导入全部三个域
    python scripts/import_park_content.py --domain mengxue   # 只导入蒙学乐园
"""
import argparse
import asyncio
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import select, delete

from app.core.database import AsyncSessionLocal, engine
from app.models.base import Base
from app.models.learning_park import ParkDomain, ParkUnit, ParkLevel

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EDU_DIR = os.path.join(REPO_ROOT, "rawdata", "edu")

# ============ 域配置 ============

DOMAINS = [
    {"code": "mengxue", "name": "蒙学乐园", "icon": "🏮",
     "description": "三字经、千字文、声律启蒙、古诗词——古代小朋友的启蒙课本，朗朗上口，好玩又好记！"},
    {"code": "history", "name": "历史乐园", "icon": "📜",
     "description": "从商周到清朝，从名著到朝代故事——像听故事一样学中国历史！"},
    {"code": "science", "name": "科学启蒙", "icon": "🔭",
     "description": "地球与宇宙、生命科学、物质科学——用小学生能懂的方式探索科学世界！"},
]

# 百家姓占位内容（资料缺失，预置基础版）
BAIJIA_XING_MD = """### 背景说明

《百家姓》成书于北宋初年，距今已有一千多年历史。它把常见的姓氏编成四字一句的韵文，像一首长长的歌，读起来顺口，记起来容易。

虽然叫"百家姓"，实际上收录了五百多个姓氏。它和《三字经》《千字文》合称"三百千"，是古代小朋友识字启蒙的必读书。

### 原文诵读

> 赵钱孙李，周吴郑王。冯陈褚卫，蒋沈韩杨。
> 朱秦尤许，何吕施张。孔曹严华，金魏陶姜。

### 白话意思

这四句列出了十六个常见姓氏。古代小朋友就是这样一边拍手念，一边认识了这些字。

### 藏在里面的道理

《百家姓》为什么把"赵"排在第一？因为这本书成书于宋朝，宋朝的皇帝姓赵，国姓当然要排第一！"钱"排第二，是因为当时吴越国的国王姓钱，他主动归顺宋朝，百姓安居乐业，人们用这种方式感谢他。

### 你知道吗

- 你的姓氏在《百家姓》里吗？现在的"王、李、张"是中国人数最多的三大姓氏。
- 《百家姓》里没有"百家"这个姓，"百家"是指很多姓氏的意思。
- 中国人说"贵姓"时回答"免贵姓某"，是传统的礼貌说法。
"""


# ============ Markdown 解析 ============

def _section_type(title: str) -> str:
    """根据三级标题关键词映射知识块类型"""
    if not title:
        return "knowledge"
    if any(k in title for k in ("背景", "简介", "认识")):
        return "background"
    if any(k in title for k in ("原文", "诵读", "朗读")):
        return "original"
    if any(k in title for k in ("白话", "意思", "翻译")):
        return "translation"
    if any(k in title for k in ("道理", "赏析", "启示", "含义")):
        return "insight"
    if any(k in title for k in ("你知道吗", "小知识", "趣味")):
        return "fun_fact"
    if any(k in title for k in ("一览", "速查", "对照", "总览")):
        return "table"
    return "knowledge"


def _count_words(text: str) -> int:
    return len(re.sub(r"\s+", "", text))


def parse_md_units(md_text: str, mode: str, default_group: str, skip_groups: tuple = ()):
    """解析 md 为内容单元列表

    mode:
      h1_group: # 一级标题作为分组，## 二级标题作为内容单元
      flat:     ## 二级标题作为内容单元，分组统一为 default_group

    返回: [{group_name, title, sections: [{type,title,content}]}]
    """
    units = []
    current_group = default_group
    current_unit = None   # {title, sections, pending_intro: [lines]}
    current_section = None  # {title, lines}
    in_code_block = False

    def close_section():
        nonlocal current_section
        if current_unit is not None and current_section is not None:
            content = "\n".join(current_section["lines"]).strip()
            if content:
                current_unit["sections"].append({
                    "type": _section_type(current_section["title"]),
                    "title": current_section["title"],
                    "content": content,
                })
        current_section = None

    def close_unit():
        nonlocal current_unit
        close_section()
        if current_unit is not None:
            # 未归入三级标题的前置内容作为 intro
            intro = "\n".join(current_unit["pending_intro"]).strip()
            if intro:
                current_unit["sections"].insert(0, {"type": "intro", "title": "内容介绍", "content": intro})
            if current_unit["sections"]:
                units.append({
                    "group_name": current_unit["group"],
                    "title": current_unit["title"],
                    "sections": current_unit["sections"],
                })
        current_unit = None

    for line in md_text.splitlines():
        stripped = line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
        if in_code_block:
            target = current_section["lines"] if current_section is not None else (current_unit["pending_intro"] if current_unit else None)
            if target is not None:
                target.append(line)
            continue

        h1 = re.match(r"^#\s+(.+?)\s*$", stripped)
        h2 = re.match(r"^##\s+(.+?)\s*$", stripped)
        h3 = re.match(r"^#{3,6}\s+(.+?)\s*$", stripped)

        if h1 and mode == "h1_group":
            close_unit()
            current_group = h1.group(1).strip()
            continue
        if h2:
            close_unit()
            if any(sk in current_group for sk in skip_groups):
                continue
            current_unit = {"group": current_group, "title": h2.group(1).strip(), "sections": [], "pending_intro": []}
            continue
        if h3 and current_unit is not None:
            close_section()
            current_section = {"title": h3.group(1).strip(), "lines": []}
            continue

        if stripped.startswith("# ") and mode == "flat":
            continue  # flat 模式忽略文档主标题
        if current_unit is not None:
            if current_section is not None:
                current_section["lines"].append(line)
            else:
                # 分隔线/纯空行不进 intro
                if stripped == "---":
                    continue
                current_unit["pending_intro"].append(line)

    close_unit()

    # 过滤过短的单元
    result = []
    for u in units:
        text_len = sum(_count_words(s["content"]) for s in u["sections"])
        if text_len >= 80:
            result.append(u)
    return result


def read_md(path: str) -> str:
    with open(path, "r", encoding="utf-8") as f:
        return f.read()


# ============ 域导入 ============

async def upsert_units(db, domain_id: int, domain_code: str, items, source_path_prefix: str):
    """items: parse_md_units 结果。按 source_path upsert，返回按序的 unit 列表"""
    units = []
    for idx, item in enumerate(items):
        source_path = f"{source_path_prefix}::{item['group_name']}::{item['title']}"
        existing = (await db.execute(
            select(ParkUnit).where(ParkUnit.source_path == source_path)
        )).scalar_one_or_none()
        unit = existing or ParkUnit(source_path=source_path)
        unit.domain_id = domain_id
        unit.group_name = item["group_name"]
        unit.title = item["title"]
        unit.sort_order = idx
        unit.sections = item["sections"]
        unit.source_type = "preset"
        unit.word_count = sum(_count_words(s["content"]) for s in item["sections"])
        db.add(unit)
        await db.flush()
        units.append(unit)
    return units


async def regenerate_levels(db, domain_id: str, units: list, units_per_level: int = 4):
    """按单元顺序自动生成域级关卡（删除重建）"""
    await db.execute(delete(ParkLevel).where(ParkLevel.domain_id == domain_id))
    level_no = 0
    for i in range(0, len(units), units_per_level):
        chunk = units[i:i + units_per_level]
        level_no += 1
        db.add(ParkLevel(
            domain_id=domain_id,
            level_no=level_no,
            title=f"第{level_no}关",
            unit_ids=[u.id for u in chunk],
            question_count=8,
            pass_rate=0.6,
        ))


async def import_mengxue(db, domain_id: str):
    total = 0
    # 1) 蒙学经典：h1 分组（三字经/千字文/声律启蒙），跳过附录与教师家长指南
    path = os.path.join(EDU_DIR, "语文", "蒙学经典（小学生版）.md")
    items = parse_md_units(
        read_md(path), mode="h1_group", default_group="什么是蒙学",
        skip_groups=("附录", "蒙学怎么学"),
    )
    units = await upsert_units(db, domain_id, "mengxue", items, path)
    total += len(units)
    print(f"  蒙学经典: {len(units)} 个单元")

    # 2) 古诗词与诗词韵律
    path2 = os.path.join(EDU_DIR, "历史", "中国经典诗人与古诗词（小学生版）.md")
    items2 = parse_md_units(read_md(path2), mode="flat", default_group="古诗词")
    units2 = await upsert_units(db, domain_id, "mengxue", items2, path2)
    total += len(units2)
    print(f"  古诗词与韵律: {len(units2)} 个单元")

    # 3) 百家姓（预置占位内容）
    items3 = parse_md_units(BAIJIA_XING_MD, mode="flat", default_group="百家姓")
    units3 = await upsert_units(db, domain_id, "mengxue", items3, "builtin::百家姓")
    total += len(units3)
    print(f"  百家姓: {len(units3)} 个单元")

    return units + units2 + units3


async def import_md_dir(db, domain_id: str, dir_name: str, exclude_names: tuple = (), skip_dup_suffix: bool = False):
    dir_path = os.path.join(EDU_DIR, dir_name)
    if not os.path.isdir(dir_path):
        print(f"  目录不存在，跳过: {dir_path}")
        return []
    files = sorted(f for f in os.listdir(dir_path) if f.endswith(".md"))
    if skip_dup_suffix:
        names = set(files)
        # 跳过无“详解”版本但存在“详解”同名文件的旧版
        filtered = []
        for f in files:
            if "详解" not in f:
                sibling = f.replace("（小学生版）.md", "详解（小学生版）.md")
                if sibling in names and sibling != f:
                    continue
            filtered.append(f)
        files = filtered
    files = [f for f in files if not any(ex in f for ex in exclude_names)]

    all_units = []
    for fname in files:
        fpath = os.path.join(dir_path, fname)
        group = re.sub(r"（小学生版）?\.md$", "", fname)
        items = parse_md_units(read_md(fpath), mode="flat", default_group=group)
        units = await upsert_units(db, domain_id, "", items, fpath)
        all_units.extend(units)
        print(f"  {fname}: {len(units)} 个单元")
    return all_units


async def import_domain(code: str):
    domain_conf = next(d for d in DOMAINS if d["code"] == code)
    async with AsyncSessionLocal() as db:
        domain = (await db.execute(
            select(ParkDomain).where(ParkDomain.code == code)
        )).scalar_one_or_none()
        if not domain:
            domain = ParkDomain(
                code=code,
                name=domain_conf["name"],
                icon=domain_conf["icon"],
                description=domain_conf["description"],
            )
            db.add(domain)
            await db.flush()
        domain.name = domain_conf["name"]
        domain.icon = domain_conf["icon"]
        domain.description = domain_conf["description"]
        domain.sort_order = DOMAINS.index(domain_conf)
        domain.enabled = True
        await db.flush()

        print(f"导入 {domain_conf['name']}（{code}）...")
        if code == "mengxue":
            units = await import_mengxue(db, domain.id)
        elif code == "history":
            units = await import_md_dir(
                db, domain.id, "历史",
                exclude_names=("中国经典诗人与古诗词",),
                skip_dup_suffix=True,
            )
        elif code == "science":
            units = await import_md_dir(db, domain.id, "科学")
        else:
            units = []

        # 重新编号 sort_order（跨文件连续）
        for idx, u in enumerate(units):
            u.sort_order = idx

        await regenerate_levels(db, domain.id, units)
        await db.commit()
        print(f"  共 {len(units)} 个单元，{(len(units) + 3) // 4} 个关卡")


async def main(codes: list):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    for code in codes:
        await import_domain(code)
    print("导入完成。")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--domain", choices=["mengxue", "history", "science"], default=None)
    args = parser.parse_args()
    codes = [args.domain] if args.domain else [d["code"] for d in DOMAINS]
    asyncio.run(main(codes))
