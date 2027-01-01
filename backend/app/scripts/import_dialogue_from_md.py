"""
情景对话知识点导入：docs/dialogue/情景对话模块-场景清单与知识样例.md → grammar_topics 表

设计（与语法 import_grammar_from_md.py 平行，但**只重建对话 board、不碰语法树**）：
- 数据载体复用 grammar_topics：board ∈ {home,school,public_places,travel,social}
  - Level 1: 板块（居家/校园/公共场所/出行旅行/社交往来），读 §附 JSON 的 boards
  - Level 2: 场景叶子（mall/kitchen/...），读 §附 JSON 的 scenes；有知识样例的场景挂四维 sections
- 四维 sections 解析自 §三「在商场」知识样例：md 中形如 "## XXX（rule/example/tip/mistake）" 的小节 → section 条目，
  content 保留原始 markdown（前端用 marked 渲染）。当前仅 mall 有样例，其余场景 sections 留空待放量。

运行:
  cd backend
  python -m app.scripts.import_dialogue_from_md --dry-run   # 预览，不写库
  python -m app.scripts.import_dialogue_from_md --apply     # 写库（先备份 DB！）
"""
import argparse
import asyncio
import json
import re
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from sqlalchemy import select, delete
from app.core.database import AsyncSessionLocal, engine
from app.models.base import Base
from app.models.grammar import GrammarTopic

# 设计 md（唯一事实源）
DIALOGUE_MD = Path(__file__).resolve().parents[3] / "docs" / "dialogue" / "情景对话模块-场景清单与知识样例.md"

# 对话板块（与 dialogue.py 的 DIALOGUE_BOARDS 保持一致）
DIALOGUE_BOARDS = {"home", "school", "public_places", "travel", "social"}

SECTION_TYPES = {"rule", "example", "tip", "mistake"}


# ============ md 解析 ============

def _read_md() -> str:
    if not DIALOGUE_MD.exists():
        raise FileNotFoundError(f"设计 md 不存在: {DIALOGUE_MD}")
    return DIALOGUE_MD.read_text(encoding="utf-8")


def parse_scene_json(md: str) -> dict:
    """取文末最后一个 ```json 块（§附 场景清单 JSON）：{module, boards, scenes}"""
    blocks = re.findall(r"```json\s*([\s\S]*?)\s*```", md)
    if not blocks:
        raise ValueError("md 中未找到 ```json 代码块")
    data = json.loads(blocks[-1])
    if "boards" not in data or "scenes" not in data:
        raise ValueError("§附 JSON 缺少 boards/scenes")
    return data


def _extract_sections(region: str) -> dict:
    """从一段 md 文本解析 {scene_code: sections[]}。

    scene_code 从 "> (scene_)code：`xxx`" 标记行提取；section 取形如
    "## 标题（rule|example|tip|mistake）" 的小节，content 保留原始 markdown
    （截到下一个 --- 分隔线前，前端用 marked 渲染）。
    非四维标题（如 ## 说明 / ## 入库命令 / ## 考察题）因无类型标记被跳过，
    故文末 questions JSON 不会污染 sections。
    """
    code_m = re.search(r"code[：:]\s*`([a-z_]+)`", region)
    if not code_m:
        return {}
    scene_code = code_m.group(1)

    sections = []
    parts = re.split(r"^(## .+?)\s*$", region, flags=re.M)
    # re.split 带捕获组：parts = [前言, 标题1, 内容1, 标题2, 内容2, ...]
    for i in range(1, len(parts), 2):
        heading = parts[i].strip().lstrip("#").strip()
        body = parts[i + 1] if i + 1 < len(parts) else ""
        tm = re.search(r"[（(]\s*(rule|example|tip|mistake)\s*[）)]", heading)
        if not tm:
            continue
        stype = tm.group(1)
        title = re.sub(r"[（(]\s*(rule|example|tip|mistake)\s*[）)]", "", heading).strip()
        content = body.strip()
        # 去掉区块尾部的分隔线与下一章节残留
        content = re.split(r"\n---\s*\n", content)[0].strip()
        if content:
            sections.append({"type": stype, "title": title, "content": content})

    return {scene_code: sections} if sections else {}


def parse_scene_sections(md: str) -> dict:
    """多源解析场景四维 sections → {scene_code: sections[]}

    来源1：设计 md §三「在商场」知识样例区块（mall 的事实源）。
    来源2：docs/dialogue/放量-*.md 各场景独立放量文件（并行放量，Worker 各写各的、
           互不相交）；同 code 时放量文件覆盖设计 md（以放量为准）。
    """
    result = {}

    # 来源1：设计 md §三 区块
    m = re.search(r"^## 三、(.*?)^(?=## [一二三四五六七八九十]、|\Z)", md, re.S | re.M)
    if m:
        result.update(_extract_sections(m.group(0)))

    # 来源2：放量-*.md（多源合并）
    for f in sorted(DIALOGUE_MD.parent.glob("放量-*.md")):
        try:
            txt = f.read_text(encoding="utf-8")
        except Exception:
            continue
        result.update(_extract_sections(txt))

    return result


# ============ 建树 ============

def build_topic_rows(md: str) -> tuple:
    """构建对话 GrammarTopic 行列表（L1 板块 + L2 场景）；返回 (rows, sections_map)"""
    data = parse_scene_json(md)
    sections_map = parse_scene_sections(md)

    rows = []
    # L1 板块
    for b in data["boards"]:
        rows.append(dict(
            code=b["code"], parent_code=None, board=b["code"],
            name=b["name"], name_en=b.get("name_en"), level=1,
            sort_order=b.get("sort_order", 0), description=b.get("description"),
        ))

    # L2 场景（按板块内出现顺序排 sort_order）
    board_seq = {}
    for s in data["scenes"]:
        board = s["board"]
        if board not in DIALOGUE_BOARDS:
            raise ValueError(f"场景 {s['code']} 的 board={board} 不在对话板块集合内")
        board_seq[board] = board_seq.get(board, 0) + 1
        sections = sections_map.get(s["code"])
        rows.append(dict(
            code=s["code"], parent_code=board, board=board,
            name=s["name"], name_en=s.get("name_en"), level=2,
            sort_order=board_seq[board],
            description=s.get("description"),
            sections=sections,
            explanation_generated=bool(sections),
        ))

    return rows, sections_map


# ============ 入库 ============

async def run(apply: bool):
    md = _read_md()
    rows, sections_map = build_topic_rows(md)

    n_board = sum(1 for r in rows if r["level"] == 1)
    n_scene = sum(1 for r in rows if r["level"] == 2)
    n_with_sec = sum(1 for r in rows if r["level"] == 2 and r.get("sections"))
    print(f"解析结果：{len(rows)} 行（L1 板块={n_board}, L2 场景={n_scene}, 有 sections={n_with_sec}）")
    for board in ["home", "school", "public_places", "travel", "social"]:
        cnt = sum(1 for r in rows if r["board"] == board and r["level"] == 2)
        bname = next((r["name"] for r in rows if r["code"] == board and r["level"] == 1), board)
        print(f"  {bname}: {cnt} 个场景")

    # 校验 code 唯一
    codes = [r["code"] for r in rows]
    dup = {c for c in codes if codes.count(c) > 1}
    if dup:
        raise ValueError(f"code 重复: {dup}")

    if sections_map:
        for sc, secs in sections_map.items():
            print(f"  📖 {sc}: {len(secs)} 个 section → {[s['type'] for s in secs]}")

    if not apply:
        print("\n[dry-run] 未写库。加 --apply 正式导入。")
        return

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        # 只清除对话 board 的旧行（保留语法树！）
        existing = (await session.execute(
            select(GrammarTopic).where(GrammarTopic.board.in_(DIALOGUE_BOARDS))
        )).scalars().all()
        if existing:
            print(f"\n清除旧对话知识点 {len(existing)} 条（重建模式，不动语法树）...")
            await session.execute(delete(GrammarTopic).where(GrammarTopic.board.in_(DIALOGUE_BOARDS)))
        for r in rows:
            session.add(GrammarTopic(**r))
        await session.commit()

    print(f"✅ 已导入 {len(rows)} 条对话知识点（板块 {n_board} + 场景 {n_scene}，其中 {n_with_sec} 场景带 sections）")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    args = parser.parse_args()
    asyncio.run(run(apply=args.apply))
