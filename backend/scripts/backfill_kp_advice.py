"""知识点诊断建议（kp_mastery.ai_advice）存量回填脚本

A3 落地后，新的作答事件会在 MasteryService 写回路径里自动刷新建议文案；
但历史已存在的 kp_mastery 行（以及建议模板升级前的行）仍是空文案，
知识画像页打开就是"点击按钮生成个性化学习建议"。本脚本按同一套模板补生成。

用法:
    cd backend && source venv/bin/activate          # 服务器上 venv 目录名就是 venv
    python -m scripts.backfill_kp_advice            # 干跑，只打印将要写多少行
    python -m scripts.backfill_kp_advice --commit   # 真正写入
    python -m scripts.backfill_kp_advice --commit --force   # 已有文案也按最新模板重算

特性:
    - 与线上写回路径共用 MasteryService.build_advice，不会再出现两套口径
    - 幂等：默认跳过 ai_advice 已有且 advice_stat_version 与 total_count 一致的行
    - 干跑默认只统计不落库，可反复执行
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.cognition import KnowledgePointMastery
from app.services.mastery_service import MasteryService


async def backfill(commit: bool, force: bool) -> int:
    """回填建议文案，返回本次处理（已写/待写）的行数"""
    target = "写入" if commit else "待写入(干跑)"
    total = skipped = updated = 0

    async with AsyncSessionLocal() as db:
        result = await db.execute(select(KnowledgePointMastery).order_by(KnowledgePointMastery.updated_at))
        rows = list(result.scalars().all())
        total = len(rows)

        for m in rows:
            # 统计为 0 的行给不出诊断，留空更符合事实
            if not m.total_count:
                skipped += 1
                continue

            fresh = bool(m.ai_advice) and m.advice_stat_version == m.total_count
            if fresh and not force:
                skipped += 1
                continue

            advice = MasteryService.build_advice(m)
            print(f"  [{target}] student={m.student_id[:8]}… kp={m.knowledge_point_id[:8]}… "
                  f"status={m.status} total={m.total_count}")
            print(f"           {advice[:120]}{'…' if len(advice) > 120 else ''}")

            m.ai_advice = advice
            m.advice_stat_version = m.total_count
            updated += 1

        if commit:
            await db.commit()
        else:
            await db.rollback()

    print(f"\n合计 {total} 行：{target} {updated} 行，跳过 {skipped} 行"
          + ("" if commit else "（干跑未落库，加 --commit 生效）"))
    return updated


def main() -> int:
    parser = argparse.ArgumentParser(description="回填 kp_mastery 诊断建议文案")
    parser.add_argument("--commit", action="store_true", help="真正写库（默认干跑）")
    parser.add_argument("--force", action="store_true", help="已有文案也按最新模板重算")
    args = parser.parse_args()

    changed = asyncio.run(backfill(args.commit, args.force))
    if not args.commit and changed:
        print("确认无误后加 --commit 执行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
