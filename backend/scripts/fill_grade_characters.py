"""按标准字表补齐学习字库（幂等可重复执行）

背景：学习字库 grade_characters 字量远少于课标（实测仅 233 字），识字学习页能学的字
远少于教材要求。本脚本以已导入的标准字表为准，为缺失的字建字卡。

两种模式：
  默认（AI 模式）：调 AI 生成完整详情（拼音/笔画/部首/结构/组词/释义/例句），质量高但每 15 字约 25 秒
  --skeleton（骨架模式）：不调 AI，秒级把缺失的字全部入库（详情留空），
                       让字量立即完整；详情随后用 --details 后台补
  --details：只为已入库但详情为空的字补全详情（配合骨架模式使用）

用法:
    cd backend
    python scripts/fill_grade_characters.py --all --skeleton              # 先铺满字量（秒级）
    nohup python scripts/fill_grade_characters.py --all --details &        # 后台慢慢补详情（默认4并发）
    python scripts/fill_grade_characters.py --all --details --workers 6    # 提高并发加速
    python scripts/fill_grade_characters.py --grade 1 --semester upper     # 单册 AI 完整补齐
    python scripts/fill_grade_characters.py --all --details --limit 60      # 限量补详情

特性:
    - 幂等：只补 grade_characters 里没有的字 / 只补详情空的字，可重复执行
    - 分批：每批 15 字，单批失败不中断整体
    - 并发：--details 模式支持 --workers N 并发调 AI（默认 4），显著提速
    - 校验：写库前检查拼音/结构等字段合法性，非法项跳过并报告
"""
import argparse
import asyncio
import json
import re
import sys
import uuid
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import httpx
from sqlalchemy import select, text

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.character import GradeCharacter

BATCH_SIZE = 15
VALID_STRUCTURES = {"独体", "左右", "上下", "半包围", "全包围", "品字形", "左中右", "上中下"}
SEMESTER_TO_TEXTBOOK = {"upper": "上", "lower": "下"}

SYSTEM_PROMPT = (
    "你是一位资深小学语文教师，熟悉部编版教材与《现代汉语词典》规范。"
    "请严格按要求的 JSON 格式输出，不要输出任何多余说明。"
)


def build_prompt(chars: list, grade: int, semester: str) -> str:
    sem_label = "上册" if semester == "upper" else "下册"
    char_line = "、".join(chars)
    return f"""请为部编版小学语文{grade}年级{sem_label}的这些生字，各生成一份完整的字卡信息。

生字：{char_line}

每个字需要提供：
1. pinyin：带声调的拼音（如 tiān）。多音字取本册教材中最常用的读音
2. stroke_count：笔画数（整数，须准确）
3. radical：部首（单个汉字或偏旁，如 木、氵、亻）
4. structure：字形结构，只能是以下之一：独体、左右、上下、半包围、全包围、品字形、左中右、上中下
5. words：2个常用组词，须是{grade}年级学生能理解的词
6. meaning：20字以内的释义，用小学生听得懂的话
7. sentence：15字以内的例句，必须包含这个字，贴近孩子生活

严格按下面的 JSON 数组格式输出，元素顺序与上面生字顺序一致：

[
  {{"character": "天", "pinyin": "tiān", "stroke_count": 4, "radical": "大", "structure": "独体", "words": ["天空", "天气"], "meaning": "头顶上的空间，也指一日", "sentence": "今天的天空特别蓝。"}}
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
        for value in data.values():
            if isinstance(value, list):
                return value
        raise ValueError("返回的 JSON 对象中未找到数组")
    if not isinstance(data, list):
        raise ValueError("返回格式不是 JSON 数组")
    return data


async def call_ai(prompt: str) -> str:
    async with httpx.AsyncClient(timeout=180.0) as client:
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
                "temperature": 0.2,
                "max_tokens": 4000,
            },
        )
    if response.status_code != 200:
        raise ValueError(f"AI API 调用失败: {response.status_code} - {response.text[:200]}")
    return response.json()["choices"][0]["message"]["content"]


def validate(item: dict, expect_chars: set) -> tuple:
    """校验单条 AI 生成结果，返回 (是否合法, 原因)"""
    ch = str(item.get("character", "")).strip()
    if len(ch) != 1 or not ("\u4e00" <= ch <= "\u9fff"):
        return False, f"character 非单个汉字: {ch!r}"
    if ch not in expect_chars:
        return False, f"{ch} 不在本批请求的字中（AI 串字）"
    if not re.fullmatch(r"[a-zàáâãäāǎèéêēěìíîīǐòóôōǒùúûūǔüǖǘǚǜńňǹˊˇ]+", str(item.get("pinyin", "")).strip().lower()):
        return False, f"{ch} 拼音格式异常: {item.get('pinyin')!r}"
    stroke = item.get("stroke_count")
    if not isinstance(stroke, int) or not (1 <= stroke <= 30):
        return False, f"{ch} 笔画数异常: {stroke!r}"
    if str(item.get("structure", "")).strip() not in VALID_STRUCTURES:
        return False, f"{ch} 结构非法: {item.get('structure')!r}"
    words = item.get("words") or []
    if not isinstance(words, list) or len(words) < 1:
        return False, f"{ch} 组词缺失"
    return True, ""


async def get_missing_chars(db, grade: int, semester: str) -> list:
    """标准字表中、学习字库尚无的字（按教材顺序）"""
    tb_semester = SEMESTER_TO_TEXTBOOK[semester]
    rows = await db.execute(text("""
        SELECT sc.character, sc.order_index, sc.is_required_write, sc.textbook_id
        FROM textbook_standard_characters sc
        JOIN textbooks t ON t.id = sc.textbook_id
        WHERE t.subject='ZH' AND t.grade=:g AND t.semester=:s
          AND sc.character NOT IN (
              SELECT character FROM grade_characters WHERE grade=:g AND semester=:sem
          )
        ORDER BY sc.order_index
    """), {"g": grade, "s": tb_semester, "sem": semester})
    return [dict(zip(("character", "order_index", "is_required_write", "textbook_id"), r)) for r in rows.all()]


async def fill(grade: int, semester: str, dry_run: bool, limit: int) -> int:
    async with AsyncSessionLocal() as db:
        missing = await get_missing_chars(db, grade, semester)
        if not missing:
            print(f"   {grade}年级{'上' if semester == 'upper' else '下'}册: 无缺失字 ✓")
            return 0
        if limit > 0:
            missing = missing[:limit]

        # 已有字的最大 order_index，新字接在后面
        max_idx_row = await db.execute(text(
            "SELECT COALESCE(MAX(order_index), 0) FROM grade_characters WHERE grade=:g AND semester=:s"
        ), {"g": grade, "s": semester})
        next_idx = (max_idx_row.scalar() or 0) + 1

        batches = [missing[i:i + BATCH_SIZE] for i in range(0, len(missing), BATCH_SIZE)]
        if dry_run:
            batches = batches[:1]
        print(f"   {grade}年级{'上' if semester == 'upper' else '下'}册: 待补 {len(missing)} 字，共 {len(batches)} 批")

        added = failed = 0
        for bi, batch in enumerate(batches, 1):
            chars = [b["character"] for b in batch]
            info_map = {b["character"]: b for b in batch}
            try:
                content = await call_ai(build_prompt(chars, grade, semester))
                items = parse_ai_json(content)
            except Exception as exc:
                print(f"      批次 {bi}/{len(batches)} AI 调用/解析失败，跳过: {exc}")
                failed += len(batch)
                continue

            batch_added = 0
            for item in items:
                ok, reason = validate(item, set(chars))
                if not ok:
                    print(f"      ⚠️ 跳过: {reason}")
                    failed += 1
                    continue
                ch = item["character"].strip()
                src = info_map[ch]
                if dry_run:
                    print(f"      [试跑] {ch} {item['pinyin']} {item['stroke_count']}画 "
                          f"{item['radical']} {item['structure']} {item['words']} | {item['meaning']}")
                    batch_added += 1
                    continue
                db.add(GradeCharacter(
                    id=str(uuid.uuid4()),
                    grade=grade,
                    semester=semester,
                    unit=f"补充{(next_idx + batch_added) // 50 + 1}",
                    character=ch,
                    pinyin=item["pinyin"].strip(),
                    stroke_count=item["stroke_count"],
                    radical=str(item["radical"]).strip(),
                    structure=str(item["structure"]).strip(),
                    words=json.dumps(item["words"][:2], ensure_ascii=False),
                    order_index=next_idx + batch_added,
                    is_required=1 if src["is_required_write"] else 1,
                    textbook_id=src["textbook_id"],
                    meaning=str(item.get("meaning", "")).strip()[:200],
                    example_sentence=str(item.get("sentence", "")).strip(),
                    created_at=datetime.utcnow(),
                ))
                batch_added += 1

            if not dry_run and batch_added:
                await db.commit()
                next_idx += batch_added
            added += batch_added
            print(f"      批次 {bi}/{len(batches)}: {'试跑' if dry_run else '已写入'} {batch_added} 字")

        print(f"   小计: {'试跑' if dry_run else '新增'} {added} 字，跳过/失败 {failed} 字")
        return added


async def fill_skeleton(grade: int, semester: str, limit: int) -> int:
    """骨架模式：不调 AI，把标准字表中缺失的字直接入库（详情留空，后续 --details 补）"""
    async with AsyncSessionLocal() as db:
        missing = await get_missing_chars(db, grade, semester)
        label = f"{grade}年级{'上' if semester == 'upper' else '下'}册"
        if not missing:
            print(f"   {label}: 无缺失字 ✓")
            return 0
        if limit > 0:
            missing = missing[:limit]

        max_idx_row = await db.execute(text(
            "SELECT COALESCE(MAX(order_index), 0) FROM grade_characters WHERE grade=:g AND semester=:s"
        ), {"g": grade, "s": semester})
        next_idx = (max_idx_row.scalar() or 0) + 1

        for offset, src in enumerate(missing):
            db.add(GradeCharacter(
                id=str(uuid.uuid4()),
                grade=grade,
                semester=semester,
                unit=f"补充{(next_idx + offset) // 50 + 1}",
                character=src["character"],
                order_index=next_idx + offset,
                is_required=1,
                textbook_id=src["textbook_id"],
                created_at=datetime.utcnow(),
            ))
        await db.commit()
        print(f"   {label}: 已入库 {len(missing)} 字骨架（详情待补）")
        return len(missing)


async def _process_detail_batch(
    sem: asyncio.Semaphore,
    batch: list,
    grade: int,
    semester: str,
    dry_run: bool,
    batch_index: int,
    total_batches: int,
) -> tuple:
    """并发处理单个详情批次，返回 (完成数, 失败数)"""
    async with sem:
        chars = [c.character for c in batch]
        obj_map = {c.character: c for c in batch}
        try:
            items = parse_ai_json(await call_ai(build_prompt(chars, grade, semester)))
        except Exception as exc:
            print(f"      批次 {batch_index}/{total_batches} AI 调用/解析失败，跳过: {exc}")
            return 0, len(batch)

        batch_done = 0
        batch_failed = 0
        for item in items:
            ok, reason = validate(item, set(chars))
            if not ok:
                print(f"      ⚠️ 跳过: {reason}")
                batch_failed += 1
                continue
            obj = obj_map[item["character"].strip()]
            if dry_run:
                print(f"      [试跑] {obj.character} {item['pinyin']} {item['stroke_count']}画 "
                      f"{item['radical']} {item['structure']} | {item['meaning']}")
                batch_done += 1
                continue
            obj.pinyin = item["pinyin"].strip()
            obj.stroke_count = item["stroke_count"]
            obj.radical = str(item["radical"]).strip()
            obj.structure = str(item["structure"]).strip()
            obj.words = json.dumps(item["words"][:2], ensure_ascii=False)
            obj.meaning = str(item.get("meaning", "")).strip()[:200]
            obj.example_sentence = str(item.get("sentence", "")).strip()
            batch_done += 1

        if not dry_run and batch_done:
            # 每个并发批次用独立 session 提交，避免跨协程 session 冲突
            async with AsyncSessionLocal() as db:
                for c in batch:
                    merged = await db.merge(c)
                await db.commit()
        label = "试跑" if dry_run else "已补全"
        print(f"      批次 {batch_index}/{total_batches}: {label} {batch_done} 字")
        return batch_done, batch_failed


async def fill_details(grade: int, semester: str, dry_run: bool, limit: int, workers: int) -> int:
    """详情模式：为已入库但拼音为空的字补全字卡详情（支持多并发）"""
    label = f"{grade}年级{'上' if semester == 'upper' else '下'}册"
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(GradeCharacter)
            .where(
                GradeCharacter.grade == grade,
                GradeCharacter.semester == semester,
                (GradeCharacter.pinyin.is_(None)) | (GradeCharacter.pinyin == ""),
            )
            .order_by(GradeCharacter.order_index)
        )
        pending = list(result.scalars().all())
        if not pending:
            print(f"   {label}: 详情已齐 ✓")
            return 0
        if limit > 0:
            pending = pending[:limit]

        batches = [pending[i:i + BATCH_SIZE] for i in range(0, len(pending), BATCH_SIZE)]
        if dry_run:
            batches = batches[:1]
        print(f"   {label}: 待补详情 {len(pending)} 字，共 {len(batches)} 批（并发 {workers}）")

        sem = asyncio.Semaphore(workers)
        tasks = [
            _process_detail_batch(sem, batch, grade, semester, dry_run, bi, len(batches))
            for bi, batch in enumerate(batches, 1)
        ]
        results = await asyncio.gather(*tasks)
        done = sum(r[0] for r in results)
        failed = sum(r[1] for r in results)

        print(f"   小计: {'试跑' if dry_run else '补全'} {done} 字，跳过/失败 {failed} 字")
        return done


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--grade", type=int, default=1)
    parser.add_argument("--semester", choices=["upper", "lower"], default="upper")
    parser.add_argument("--all", action="store_true", help="全部已导入标准字表的册次（1-3 年级六册）")
    parser.add_argument("--skeleton", action="store_true", help="骨架模式：不调 AI，秒级铺满字量（详情留空）")
    parser.add_argument("--details", action="store_true", help="只为详情为空的字补全详情")
    parser.add_argument("--dry-run", action="store_true", help="只试跑1批，不写库")
    parser.add_argument("--limit", type=int, default=0, help="限制处理字数")
    parser.add_argument("--workers", type=int, default=4, help="并发调 AI 的协程数（默认 4）")
    args = parser.parse_args()

    need_ai = not args.skeleton
    if need_ai and not settings.AI_API_KEY:
        print("❌ AI_API_KEY 未配置，请先在 backend/.env 中设置")
        return 1

    plan = (
        [(g, s) for g in (1, 2, 3) for s in ("upper", "lower")]
        if args.all else [(args.grade, args.semester)]
    )
    mode = "骨架入库" if args.skeleton else ("补全详情" if args.details else "完整补齐")
    print(f"按标准字表{mode}{'（试跑）' if args.dry_run else ''}")
    total = 0
    for grade, semester in plan:
        if args.skeleton:
            total += await fill_skeleton(grade, semester, args.limit)
        elif args.details:
            total += await fill_details(grade, semester, args.dry_run, args.limit, args.workers)
        else:
            total += await fill(grade, semester, args.dry_run, args.limit)

    # 最终分布（含详情完成度）
    async with AsyncSessionLocal() as db:
        rows = await db.execute(text("""
            SELECT grade, semester, COUNT(*) AS total,
                   SUM(CASE WHEN pinyin IS NULL OR pinyin='' THEN 1 ELSE 0 END) AS no_detail
            FROM grade_characters GROUP BY grade, semester ORDER BY grade, semester
        """))
        print("\n学习字库分布:")
        for g, s, cnt, no_detail in rows.all():
            tail = f"，其中 {no_detail} 字待补详情" if no_detail else "，详情已齐"
            print(f"   {g}年级{'上' if s == 'upper' else '下'}册: {cnt} 字{tail}")
    print(f"\n本次{'试跑' if args.dry_run else '处理'} {total} 字")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
