"""知识讲解批量 AI 生成脚本

背景：knowledge_explanations 表为空，导致「错题→看讲解」「3A复盘→去重学」
「知识图谱点节点→看讲解」几处入口全部点不出内容。本脚本为知识点批量生成真实
AI 讲解（复用 explanations 路由里已有的提示词与解析逻辑，不重复造轮子）。

用法:
    cd backend && source venv/bin/activate
    python -m scripts.generate_explanations --dry-run              # 试跑2个，不写库
    python -m scripts.generate_explanations --linked-only          # 只为"有题目关联"的知识点生成（推荐）
    python -m scripts.generate_explanations --subject MA --limit 20
    python -m scripts.generate_explanations --mode complete        # 生成模式 basic/complete/exam

优先级说明：
    --linked-only 只处理已被题目关联的知识点，这些是学生实际会答错、
    会点进来看讲解的知识点，投入产出比最高。

特性：幂等（默认跳过已有讲解的知识点）、并发受控、单个失败不中断。
"""
import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select, func

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.explanation import KnowledgeExplanation
from app.models.knowledge_point import KnowledgePoint
from app.models.question import QuestionKnowledgePoint

# 复用路由中已实现的真实 AI 生成逻辑（含提示词构建、调用、解析、失败回退）
from app.api.routers.explanations import _generate_explanation_with_ai

CONCURRENCY = 3  # 并发调用数，过高易触发限流


async def generate_one(semaphore, kp, mode):
    """生成单个知识点的讲解，返回 (kp, payload, error)"""
    async with semaphore:
        try:
            payload = await _generate_explanation_with_ai(kp, mode)
            return kp, payload, None
        except Exception as exc:
            return kp, None, str(exc)


def is_template_fallback(payload, kp) -> bool:
    """识别是否回退到了模板生成（模板内容里必然含这句固定话术）"""
    content = str(payload.get("content") or "")
    return f"理解{kp.name}的基本概念" in content


async def run(dry_run=False, limit=0, subject=None, mode="complete", linked_only=False, force=False):
    if not settings.AI_API_KEY:
        print("❌ AI_API_KEY 未配置，请先在 backend/.env 中设置")
        return 1

    async with AsyncSessionLocal() as db:
        query = select(KnowledgePoint)

        if not force:
            has_explanation = select(KnowledgeExplanation.knowledge_point_id)
            query = query.where(KnowledgePoint.id.notin_(has_explanation))

        if linked_only:
            linked = select(QuestionKnowledgePoint.knowledge_point_id).distinct()
            query = query.where(KnowledgePoint.id.in_(linked))

        if subject:
            query = query.where(KnowledgePoint.subject == subject)

        result = await db.execute(query.order_by(KnowledgePoint.subject, KnowledgePoint.code))
        pending = list(result.scalars().all())

        if limit > 0:
            pending = pending[:limit]

        if not pending:
            print("✅ 没有待生成的知识点（已有讲解的会自动跳过，用 --force 可强制重生成）")
            return 0

        if dry_run:
            pending = pending[:2]

        scope = "已关联题目的知识点" if linked_only else "全部知识点"
        print(f"待生成 {len(pending)} 个{scope}（模式 {mode}，并发 {CONCURRENCY}）"
              f"{'  ※试跑，仅处理2个且不写库' if dry_run else ''}")

        semaphore = asyncio.Semaphore(CONCURRENCY)
        created = 0
        fallback = 0
        failed = []

        # 分批处理，每批提交一次，避免长事务
        batch_size = CONCURRENCY * 4
        for start in range(0, len(pending), batch_size):
            batch = pending[start:start + batch_size]
            results = await asyncio.gather(
                *(generate_one(semaphore, kp, mode) for kp in batch)
            )

            for kp, payload, error in results:
                if error or not payload:
                    print(f"   ⚠️ {kp.name}：{error}")
                    failed.append(kp.code or kp.name)
                    continue

                if is_template_fallback(payload, kp):
                    fallback += 1
                    print(f"   ⚠️ {kp.name}：AI 调用失败已回退模板，本次跳过不入库")
                    failed.append(kp.code or kp.name)
                    continue

                if dry_run:
                    print(f"\n--- {kp.code} {kp.name} ---")
                    print(f"  概要: {payload.get('summary')}")
                    print(f"  正文前120字: {str(payload.get('content'))[:120].replace(chr(10), ' ')}")
                    print(f"  要点 {len(payload.get('key_points') or [])} 个 / "
                          f"示例 {len(payload.get('examples') or [])} 个 / "
                          f"常见错误 {len(payload.get('common_mistakes') or [])} 个")
                    created += 1
                    continue

                existing = await db.execute(
                    select(KnowledgeExplanation).where(
                        KnowledgeExplanation.knowledge_point_id == kp.id
                    )
                )
                explanation = existing.scalar_one_or_none()

                if explanation:
                    for key, value in payload.items():
                        if value is not None:
                            setattr(explanation, key, value)
                    explanation.ai_generated = True
                else:
                    db.add(KnowledgeExplanation(
                        knowledge_point_id=kp.id,
                        title=kp.name,
                        ai_generated=True,
                        **payload,
                    ))
                created += 1

            if not dry_run:
                await db.commit()
                print(f"   ✅ 已写入 {min(start + batch_size, len(pending))}/{len(pending)}")

        print("\n" + "=" * 48)
        print(f"完成：{created} 个讲解已生成" + ("（试跑未写库）" if dry_run else ""))
        if fallback:
            print(f"AI 调用失败回退模板：{fallback} 个（未入库，可重跑）")
        if failed:
            print(f"失败列表（重跑会自动重试）：{failed[:20]}"
                  f"{' ...' if len(failed) > 20 else ''}")

        if not dry_run:
            total = (await db.execute(select(func.count(KnowledgeExplanation.id)))).scalar() or 0
            kp_total = (await db.execute(select(func.count(KnowledgePoint.id)))).scalar() or 0
            print(f"当前讲解覆盖：{total}/{kp_total} 个知识点")
        print("=" * 48)

    return 0


def main():
    parser = argparse.ArgumentParser(description="知识讲解批量 AI 生成")
    parser.add_argument("--dry-run", action="store_true", help="仅试跑 2 个，不写库")
    parser.add_argument("--limit", type=int, default=0, help="最多处理多少个（0=不限）")
    parser.add_argument("--subject", type=str, default=None, help="学科过滤：EN/MA/ZH")
    parser.add_argument("--mode", type=str, default="complete",
                        choices=["basic", "complete", "exam"], help="生成模式")
    parser.add_argument("--linked-only", action="store_true",
                        help="只为已被题目关联的知识点生成（推荐，投入产出比最高）")
    parser.add_argument("--force", action="store_true", help="强制重新生成（含已有讲解的）")
    args = parser.parse_args()

    sys.exit(asyncio.run(run(
        dry_run=args.dry_run, limit=args.limit, subject=args.subject,
        mode=args.mode, linked_only=args.linked_only, force=args.force,
    )))


if __name__ == "__main__":
    main()
