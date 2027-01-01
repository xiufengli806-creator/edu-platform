"""
测试试卷拍照 OCR 识别与题库入库流程（临时测试脚本）
- 逐张识别 uploads/test-ocr 下的试卷照片
- 调用阿里云精细结构化切题 + 大模型生成答案
- 输出结构化结果与控制台分析

用法: cd backend && .venv/bin/python scripts/test_paper_ocr_import.py
"""
import asyncio
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.paper_ocr_service import PaperOCRService

UPLOAD_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEST_DIR = os.path.join(UPLOAD_DIR, "uploads", "test-ocr")
REPORT_PATH = "/tmp/ocr_import_report.json"

TYPE_CN = {
    "choice": "选择题",
    "fill_blank": "填空题",
    "calculation": "计算题",
    "short_answer": "简答题",
    "true_false": "判断题",
    "essay": "作文题",
    "unknown": "未知",
}


def summarize_question(q: dict) -> dict:
    """提取单题摘要（避免输出冗长）"""
    text = q.get("question_text", "") or ""
    if len(text) > 120:
        text = text[:120] + "…"
    return {
        "num": q.get("question_number"),
        "type": q.get("question_type"),
        "text": text,
        "options": q.get("options", [])[:4],
        "sub_count": len(q.get("sub_questions", []) or []),
        "confidence": round(q.get("confidence", 0) or 0, 3),
        "ai_answer": (q.get("ai_answer", "") or "")[:60],
        "ai_analysis": (q.get("ai_analysis", "") or "")[:80],
        "difficulty": q.get("difficulty"),
        "knowledge_points": q.get("knowledge_points", []),
    }


async def main():
    service = PaperOCRService()
    files = sorted(
        f for f in os.listdir(TEST_DIR)
        if f.lower().endswith((".jpg", ".jpeg", ".png"))
    )
    print(f"发现 {len(files)} 张试卷照片\n")
    report = {"files": [], "summary": {}}

    total_questions = 0
    ocr_fail = 0
    ai_missing = 0
    ai_total = 0

    for f in files:
        print("=" * 64)
        print(f"📄 处理: {f}")
        t0 = time.time()
        url = f"test-ocr/{f}"
        try:
            result = await service.process_paper([url], subject=None)
        except Exception as e:
            print(f"  ❌ 处理异常: {e}")
            continue
        cost = time.time() - t0

        structured = result.get("ocr_structured") or {}
        questions = structured.get("questions") or []
        parts = structured.get("parts") or []
        ai_questions = result.get("ai_questions") or []

        ok_questions = [q for q in questions if "OCR识别失败" not in q.get("question_text", "")]
        failed = len(questions) - len(ok_questions)

        print(f"  耗时 {cost:.1f}s | OCR题目 {len(questions)}（失败 {failed}）| 大题结构 {len(parts)}")
        for p in parts:
            print(f"    [大题{ p.get('part_number') }] { p.get('part_title') }（{ p.get('question_count') }题）")
        for q in ai_questions:
            num = q.get("question_number")
            qtype = TYPE_CN.get(q.get("question_type"), q.get("question_type"))
            text = (q.get("question_text") or "")[:60]
            ans = (q.get("ai_answer") or "").strip()
            kp = q.get("knowledge_points") or []
            ai_total += 1
            if not ans or "AI" in ans or "未能" in ans:
                ai_missing += 1
                mark = "❌"
            else:
                mark = "✅"
            print(f"    {mark} #{num} [{qtype}] {text} | 答案:{ans[:40]} | 难度:{q.get('difficulty')} | 知识点:{kp}")

        total_questions += len(questions)
        if failed:
            ocr_fail += failed

        report["files"].append({
            "file": f,
            "cost_seconds": round(cost, 1),
            "parts": parts,
            "questions": [summarize_question(q) for q in ai_questions],
        })

    # 汇总
    report["summary"] = {
        "total_files": len(files),
        "total_questions": total_questions,
        "ocr_failed_questions": ocr_fail,
        "ai_questions_total": ai_total,
        "ai_missing_answers": ai_missing,
    }
    with open(REPORT_PATH, "w", encoding="utf-8") as fp:
        json.dump(report, fp, ensure_ascii=False, indent=2)

    print("\n" + "=" * 64)
    print("📊 汇总")
    print(f"  文件数: {len(files)}")
    print(f"  OCR 识别题目总数: {total_questions}（失败 {ocr_fail}）")
    print(f"  AI 生成答案: {ai_total - ai_missing}/{ai_total} 题")
    print(f"  详细报告已保存: {REPORT_PATH}")


if __name__ == "__main__":
    asyncio.run(main())
