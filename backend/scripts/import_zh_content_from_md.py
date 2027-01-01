"""语文「讲解 + 习题」MD 导入脚本（一年上试点，人工确认后入库）

用途:
  解析 docs/语文/一年上/*.md 文末的 ```json 代码块（explanations + questions），
  按知识点 name（subject=ZH, level=一年上）匹配写入：
    - knowledge_explanations（讲解，一对一 upsert：已存在则更新）
    - questions（习题，subject=ZH, grade 从 level 推算）
    - question_knowledge_points（题目↔知识点关联）

设计（对齐英语 import_*_from_md 路子）:
  - 事实源是 MD，本脚本不写死任何内容、不触碰后台 AI 接口
  - 幂等：重复执行不会重复插题（按 content.text 去重）；讲解按 kp_id upsert
  - 默认 dry-run，--commit 才真正写库；写库前自动备份 ai_learning.db

用法:
  cd backend
  python -m scripts.import_zh_content_from_md <md文件路径>            # 预览
  python -m scripts.import_zh_content_from_md <md文件路径> --commit   # 入库
"""
import argparse
import json
import re
import shutil
import sqlite3
import sys
import uuid
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "ai_learning.db"
ADMIN_ID = "dbf9c358-a787-44ea-aa22-517e8d4a3c9e"  # users.role=admin
SUBJECT = "ZH"
LEVEL = "一年上"
GRADE = 1

# 讲解表中需要 JSON 序列化的数组字段
_JSON_FIELDS = ["sections", "key_points", "common_mistakes", "examples",
                "exam_analysis", "teaching_tips", "prerequisites", "extensions",
                "learning_objectives"]


def now():
    return datetime.utcnow().isoformat()


def extract_json_block(md_path: Path) -> dict:
    text = md_path.read_text(encoding="utf-8")
    # 抓最后一个 ```json ... ``` 代码块（正文里可能有其它示例块）
    blocks = re.findall(r"```json\s*([\s\S]*?)```", text)
    if not blocks:
        raise ValueError(f"未在 {md_path.name} 找到 ```json 代码块")
    return json.loads(blocks[-1])


def load_kp_map(conn) -> dict:
    """name -> kp_id （限 subject/level）"""
    rows = conn.execute(
        "SELECT name, id FROM knowledge_points WHERE subject=? AND level=?",
        (SUBJECT, LEVEL),
    ).fetchall()
    return {name.strip(): kp_id for name, kp_id in rows}


def import_explanations(conn, data, kp_map, dry_run) -> tuple:
    created, updated, missing = 0, 0, []
    for exp in data.get("explanations", []):
        kp_name = exp.get("kp", "").strip()
        kp_id = kp_map.get(kp_name)
        if not kp_id:
            missing.append(kp_name)
            continue
        payload = {
            "knowledge_point_id": kp_id,
            "title": exp.get("title") or kp_name,
            "summary": exp.get("summary"),
            "content": exp.get("content"),
            "difficulty_level": exp.get("difficulty_level", "基础"),
            "estimated_time": exp.get("estimated_time", 5),
            "ai_generated": 0,
            "updated_at": now(),
        }
        for f in _JSON_FIELDS:
            if f in exp:
                payload[f] = json.dumps(exp[f], ensure_ascii=False)
        existing = conn.execute(
            "SELECT id FROM knowledge_explanations WHERE knowledge_point_id=?",
            (kp_id,),
        ).fetchone()
        if dry_run:
            created += existing is None
            updated += existing is not None
            continue
        if existing:
            sets = ", ".join(f"{k}=?" for k in payload)
            conn.execute(
                f"UPDATE knowledge_explanations SET {sets} WHERE id=?",
                (*payload.values(), existing[0]),
            )
            updated += 1
        else:
            exp_id = str(uuid.uuid4())
            cols = ", ".join(payload)
            marks = ", ".join("?" for _ in payload)
            conn.execute(
                f"INSERT INTO knowledge_explanations (id, {cols}, created_at, created_by) "
                f"VALUES (?, {marks}, ?, ?)",
                (exp_id, *payload.values(), now(), ADMIN_ID),
            )
            created += 1
    return created, updated, missing


def import_questions(conn, data, kp_map, dry_run) -> tuple:
    inserted, skipped, missing = 0, 0, []
    for q in data.get("questions", []):
        kp_name = q.get("kp", "").strip()
        kp_id = kp_map.get(kp_name)
        if not kp_id:
            missing.append(kp_name)
            continue
        content = json.dumps(q.get("content", {}), ensure_ascii=False)
        # 去重：同知识点下相同题干跳过
        dup = conn.execute(
            "SELECT q.id FROM questions q "
            "JOIN question_knowledge_points qkp ON qkp.question_id=q.id "
            "WHERE qkp.knowledge_point_id=? AND q.content=?",
            (kp_id, content),
        ).fetchone()
        if dup:
            skipped += 1
            continue
        qid = str(uuid.uuid4())
        # 答案归一化：QuestionResponse.answer 要求 correct 字段；
        # 填空题/问答题若 MD 只给了 text/value，自动补 correct，避免列表接口 500
        answer = dict(q.get("answer", {}))
        if "correct" not in answer:
            answer["correct"] = answer.get("value") or answer.get("text") or ""
        if dry_run:
            inserted += 1
            continue
        conn.execute(
            "INSERT INTO questions (id, subject, grade, question_type, difficulty, "
            "content, answer, analysis, source, created_by, created_at, updated_at, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')",
            (qid, SUBJECT, GRADE, q.get("question_type", "choice"),
             q.get("difficulty", 2), content,
             json.dumps(answer, ensure_ascii=False),
             q.get("analysis"), "md:语文一年上", ADMIN_ID, now(), now()),
        )
        conn.execute(
            "INSERT INTO question_knowledge_points (id, question_id, knowledge_point_id, "
            "is_primary, weight, created_at) VALUES (?, ?, ?, 1, 5, ?)",
            (str(uuid.uuid4()), qid, kp_id, now()),
        )
        inserted += 1
    return inserted, skipped, missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("md", help="MD 文件路径")
    ap.add_argument("--commit", action="store_true", help="真正写库（默认 dry-run）")
    args = ap.parse_args()

    md_path = Path(args.md)
    if not md_path.exists():
        print(f"❌ 文件不存在: {md_path}")
        sys.exit(1)

    data = extract_json_block(md_path)
    n_exp = len(data.get("explanations", []))
    n_que = len(data.get("questions", []))
    dry_run = not args.commit

    print("=" * 60)
    print(f"  {md_path.name}  讲解 {n_exp} 篇 / 习题 {n_que} 题")
    print(f"  模式: {'DRY-RUN（预览，不写库）' if dry_run else 'COMMIT（写库）'}")
    print("=" * 60)

    conn = sqlite3.connect(DB_PATH)
    kp_map = load_kp_map(conn)
    print(f"库内 {SUBJECT}/{LEVEL} 知识点 {len(kp_map)} 个")

    if args.commit:
        bak = DB_PATH.with_suffix(f".db.bak_zhcontent_{datetime.now():%m%d_%H%M%S}")
        shutil.copy2(DB_PATH, bak)
        print(f"已备份 -> {bak.name}")

    ec, eu, em = import_explanations(conn, data, kp_map, dry_run)
    qc, qs, qm = import_questions(conn, data, kp_map, dry_run)

    print(f"\n讲解: 新建 {ec} / 更新 {eu}；习题: 新增 {qc} / 去重跳过 {qs}")
    if em or qm:
        print(f"\n⚠️  未匹配到知识点(请核对 name 是否逐字一致):")
        for name in sorted(set(em + qm)):
            print(f"    - {name}")

    if args.commit:
        conn.commit()
        print("\n✅ 已提交写库")
    else:
        print("\n（DRY-RUN 未写库，确认后加 --commit）")
    conn.close()


if __name__ == "__main__":
    main()
