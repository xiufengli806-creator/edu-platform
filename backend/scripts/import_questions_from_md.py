"""
放量通用导入脚本：解析「批次 md」文末 JSON → 双关联入库

设计（对齐《设计规范》§十 铁律）：
  - md 是唯一事实源：题目内容全部来自 md 末尾的 ```json 代码块，本脚本不内嵌任何题目。
  - 双关联：
      主 = question_knowledge_points → knowledge_points（按 knowledge_point_code 解析；为 null 则不建主链，
           即 noun_05「只挂 grammar」的题——进语法闯关、不进随手练）
      辅 = content.grammar_topic_codes（语法闯关 grammar.py 用）
  - content 契约同 seed_noun02_demo：内联 answer/explanation，options 数组转 {A,B,C,D} 对象。
  - source 取自 md 的 meta.source（放量约定 template_generate）。
  - 已入库批次禁止删除重建，使用新修订批次保留历史引用；新题先进入 pending。
  - 安全：默认 dry-run；--apply 才写库。导入前请手动备份 ai_learning.db。

md 的 JSON 结构：
  {"batch": "...", "source": "...", "questions": [
     {"leaf","grammar_topic_codes":[..],"knowledge_point_code":..|"null",
      "domain","sub_type","grade","difficulty","question_type",
      "text","options":[..]|null,"answer","explanation"} ]}

运行:
  cd backend
  python scripts/import_questions_from_md.py "../docs/questions/放量-名词线-批次1.md"           # dry-run
  python scripts/import_questions_from_md.py "../docs/questions/放量-名词线-批次1.md" --apply    # 写库
"""
import argparse
import json
import re
import sqlite3
import sys
import uuid
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.question_authoring import quality_errors

DB_PATH = "ai_learning.db"


def _extract_json(md_path: str) -> dict:
    with open(md_path, "r", encoding="utf-8") as f:
        md = f.read()
    blocks = re.findall(r"```json\s*([\s\S]*?)\s*```", md)
    if not blocks:
        print("❌ md 中未找到 ```json 代码块"); sys.exit(1)
    return json.loads(blocks[-1])  # 取最后一个 json 块为机读数据


def _opts(arr):
    obj = {}
    for item in arr or []:
        m = re.match(r"^([A-Z])[.、)\s]\s*(.*)$", item, re.S)
        if m:
            obj[m.group(1)] = m.group(2).strip()
        else:
            obj[item] = item
    return obj


def _build_content(q, batch):
    content = {
        "text": q["text"],
        "answer": q["answer"],
        "explanation": q["explanation"],
        "sub_type": q.get("sub_type"),
        "domain": q.get("domain"),
        "grammar_topic_codes": q.get("grammar_topic_codes") or [],
        "dialogue_topic_codes": q.get("dialogue_topic_codes") or [],
        "knowledge_point_code": q.get("knowledge_point_code"),
        "gen_batch": batch,          # 幂等清除标记
        "images": q.get("images", []),
    }
    if q.get("options"):
        content["options"] = _opts(q["options"])
    if q.get("audio_text"):
        content["audio_text"] = q["audio_text"]
        content["audio_plays"] = q.get("audio_plays", 2)
    return content


def run(md_path: str, apply: bool):
    meta = _extract_json(md_path)
    batch = meta.get("batch", "?")
    source = meta.get("source", "template_generate")
    questions = meta.get("questions", [])
    print(f"📄 {md_path}")
    print(f"批次={batch} | source={source} | 题数={len(questions)}")

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    teacher_id = cur.execute(
        "SELECT id FROM users WHERE role IN ('teacher','admin','superadmin') LIMIT 1").fetchone()
    teacher_id = teacher_id[0] if teacher_id else None
    if not teacher_id:
        print("❌ 未找到教师用户"); sys.exit(1)

    # 预解析主锚 + 校验，任何 knowledge_point_code 解析失败都中止（不放脏数据进库）
    kp_cache, n_dual, n_grammar_only = {}, 0, 0
    valid_codes = {r[0] for r in cur.execute("SELECT code FROM grammar_topics WHERE level=3 AND enabled=1")}
    for q in questions:
        content = _build_content(q, batch)
        issues = quality_errors(q["question_type"], content, {"correct": q.get("answer")}, q.get("explanation"))
        if not set(q.get("grammar_topic_codes") or []) <= valid_codes:
            issues.append("语法知识点编码不存在或未启用")
        if issues:
            raise ValueError(f"题目未通过质量门禁：{issues}")
        code = q.get("knowledge_point_code")
        if code:
            if code not in kp_cache:
                row = cur.execute("SELECT id FROM knowledge_points WHERE code=?", (code,)).fetchone()
                kp_cache[code] = row[0] if row else None
            if not kp_cache[code]:
                print(f"❌ 主锚解析失败: knowledge_point_code 不存在 → {code}"); sys.exit(1)
            n_dual += 1
        else:
            n_grammar_only += 1
    print(f"双挂(有PU主锚)={n_dual} | 仅grammar(无PU,不进随手练)={n_grammar_only}")

    old = cur.execute("SELECT COUNT(*) FROM questions WHERE source=? AND json_extract(content,'$.gen_batch')=?",
                      (source, batch)).fetchone()[0]
    if old:
        raise ValueError("本批已经入库，禁止删题重建历史引用；请使用 import_grammar_bank.py 或新修订批次")
    if not apply:
        print("[dry-run] 校验通过，未写库；新题将进入待审区。")
        conn.close()
        return
    backup_path = str(Path(DB_PATH).with_name(Path(DB_PATH).name + '.bak_before_pending_import_' + datetime.now().strftime('%Y%m%d_%H%M%S_%f')))
    with sqlite3.connect(backup_path) as backup:
        conn.backup(backup)

    now = datetime.utcnow().isoformat()
    n_q = n_link = 0
    for q in questions:
        qid = str(uuid.uuid4())
        content = _build_content(q, batch)
        answer_col = {"correct": q["answer"], "explanation": q["explanation"]}
        cur.execute("""
            INSERT INTO questions (id, subject, grade, question_type, difficulty, content, answer,
                                   created_by, created_at, updated_at, source, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending')
        """, (qid, "EN", q.get("grade"), q["question_type"], q.get("difficulty", 1),
              json.dumps(content, ensure_ascii=False), json.dumps(answer_col, ensure_ascii=False),
              teacher_id, now, now, source))
        n_q += 1
        kp_id = kp_cache.get(q.get("knowledge_point_code"))
        if kp_id:
            cur.execute("""
                INSERT INTO question_knowledge_points (id, question_id, knowledge_point_id, is_primary, weight, created_at)
                VALUES (?, ?, ?, 1, 5, ?)
            """, (str(uuid.uuid4()), qid, kp_id, now))
            n_link += 1

    conn.commit()
    conn.close()
    print(f"✅ 导入 {n_q} 题 + 建立 {n_link} 条 PU 主关联（source={source}）")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("md_path")
    ap.add_argument("--apply", action="store_true", help="正式写库（默认 dry-run）")
    args = ap.parse_args()
    run(args.md_path, apply=args.apply)
