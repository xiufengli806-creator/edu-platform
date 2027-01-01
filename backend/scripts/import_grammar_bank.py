"""导入经内容复核的语法 Markdown 批次；默认只校验，--apply 备份后增量入库。

题目只从 Markdown 末尾 JSON 读取，不在脚本中生成。稳定 ID、禁止覆盖或删除
既有题，避免历史练习引用失效。结构门禁不能证明语义唯一，仍须逐题内容复核。
"""
import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sqlite3
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services.grammar_questions import stem_key
from app.services.question_integrity import audit_question
from app.services.question_authoring import digest, quality_errors
from scripts.sqlite_backup import snapshot

DEFAULT_DB = Path(__file__).resolve().parents[1] / "ai_learning.db"

V2_FIELDS = ("authoring_version", "primary_grammar_topic_code", "anchor_scope", "rule_id",
             "source_rule", "source_section", "micro_skill", "task_type", "family_id",
             "blueprint_id", "micro_batch_id", "distractor_diagnostics", "word_bank")


def validate_v2(conn, batch):
    if batch.get("authoring_version", 1) == 1:
        if any(q.get("authoring_version") for q in batch["questions"]):
            raise ValueError("v2 题目必须使用 v2 批次，不能降级门禁")
        return
    if batch["authoring_version"] != 2:
        raise ValueError("不支持的命题版本")
    slots = batch.get("blueprint", [])
    if not slots or len(slots) != len(batch["questions"]):
        raise ValueError("蓝图题位数量不符")
    indexed = {s["blueprint_id"]: s for s in slots}
    if len(indexed) != len(slots):
        raise ValueError("蓝图编号重复")
    groups = batch.get('micro_batches', [])
    members = [item for group in groups for item in group.get('items', [])]
    if (not groups or any(not 1 <= len(g.get('items', [])) <= 8 for g in groups)
            or len({g['id'] for g in groups}) != len(groups)
            or len(members) != len(set(members)) or set(members) != set(indexed)):
        raise ValueError('微批须为1至8道且不重复覆盖全部题位')
    membership = {item: group['id'] for group in groups for item in group['items']}
    used = set()
    for q in batch["questions"]:
        slot = indexed.get(q.get("blueprint_id"))
        if not slot or q["blueprint_id"] in used:
            raise ValueError("蓝图题位缺失或重复使用")
        used.add(q["blueprint_id"])
        if q.get('micro_batch_id') != membership[q['blueprint_id']]:
            raise ValueError('微批归属不一致')
        for key in ("primary_grammar_topic_code", "question_type", "difficulty", "task_type",
                    "family_id", "rule_id", "source_rule", "source_section"):
            if q.get(key) != slot.get(key) or q.get(key) is None:
                raise ValueError(f"{q['id']}: 蓝图字段不符 {key}")
        code = q["primary_grammar_topic_code"]
        if (q.get("authoring_version") != 2 or q.get("anchor_scope") != "grammar_only"
                or q.get("grammar_topic_codes") != [code] or q.get("quality_review")):
            raise ValueError("v2 须单一主语法考点、仅语法锚点，不得携带审核结果")
        row = conn.execute("SELECT sections FROM grammar_topics WHERE code=? AND level=3 AND enabled=1", (code,)).fetchone()
        sections = json.loads(row[0]) if row else []
        ref = q["source_section"]
        index = ref.get("index") if isinstance(ref, dict) else None
        if type(index) is not int or not 0 <= index < len(sections):
            raise ValueError("讲解来源不存在")
        source = sections[index]
        if ref.get('digest') != digest(source):
            # 修订讲解后，已入库题仍须能按原来源复导入；新题不能借用旧版绕过当前规则。
            qid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"grammar-bank:{batch['batch']}:{q['id']}"))
            saved = conn.execute('SELECT content FROM questions WHERE id=?', (qid,)).fetchone()
            has_archive = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='grammar_section_versions'").fetchone()
            archived = None
            if saved and has_archive and json.loads(saved[0]).get('source_section') == ref:
                archived = conn.execute('SELECT section_json FROM grammar_section_versions WHERE topic_code=? AND section_digest=?',
                                        (code, ref.get('digest'))).fetchone()
            if archived:
                source = json.loads(archived[0])
        if (ref.get("digest") != digest(source) or ref.get("title") != source.get("title")
                or not q["source_rule"] or q["source_rule"] not in source.get("content", "")):
            raise ValueError("讲解来源快照或规则不符，请复核后修订批次")
        rule_id = digest([code, q["source_rule"]])[:20]
        if q["rule_id"] != rule_id or q["family_id"] != f"{rule_id}:{q['task_type']}":
            raise ValueError("规则或家族编号不符")


def read_batch(path):
    blocks = re.findall(r"```json\s*([\s\S]*?)\s*```", Path(path).read_text())
    if not blocks:
        raise ValueError("批次缺少 JSON")
    batch = json.loads(blocks[-1])
    if not batch.get("batch") or not batch.get("review_method") or not batch.get("questions"):
        raise ValueError("批次必须有 batch、review_method 和非空 questions")
    return batch


def validate_batch(conn, batch):
    validate_v2(conn, batch)
    codes = {r[0] for r in conn.execute("SELECT code FROM grammar_topics WHERE level=3 AND enabled=1")}
    known = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT id,content,answer FROM questions")}
    stems = {stem_key(json.loads(c).get("text", "")): qid for qid, (c, _) in known.items()}
    ids, seen, additions = set(), set(), []
    for q in batch["questions"]:
        key = q["id"]
        qid = str(uuid.uuid5(uuid.NAMESPACE_URL, f"grammar-bank:{batch['batch']}:{key}"))
        if key in ids:
            raise ValueError(f"{key}: 批内编号重复")
        ids.add(key)
        links = q.get("grammar_topic_codes")
        if not isinstance(links, list) or not links or not set(links) <= codes:
            raise ValueError(f"{key}: 知识点不存在、未启用或未关联")
        if q.get("question_type") not in {"choice", "judgment", "fill_blank"}:
            raise ValueError(f"{key}: 闯关不支持此题型")
        if q.get("difficulty") not in (1, 2, 3) or q.get("grade") not in range(1, 7):
            raise ValueError(f"{key}: 难度/年级超范围")
        if not q.get("sub_type") or not q.get("tested_rule") or not q.get("section_type"):
            raise ValueError(f"{key}: 缺少题型模板、具体考点或讲解来源类型")
        content = {k: q[k] for k in ("text", "answer", "explanation", "grammar_topic_codes", "sub_type", "tested_rule", "section_type")}
        content.update(domain="grammar", images=[], gen_batch=batch["batch"], batch_item_id=key,
                       review_method=batch["review_method"])
        if q.get("options"):
            content["options"] = q["options"]
        if batch.get("authoring_version") == 2:
            content.update({k: q[k] for k in V2_FIELDS if k in q})
        answer = {"correct": q["answer"], "explanation": q["explanation"]}
        issues = audit_question(q["question_type"], content, answer)
        if batch.get("authoring_version") == 2:
            issues.extend(quality_errors(q["question_type"], content, answer, q["explanation"], strict=True))
        if q["question_type"] == "choice":
            options = content.get("options", {})
            if not isinstance(options, dict) or list(options) != ["A", "B", "C", "D"]:
                issues.append("选项必须为 A/B/C/D 对象")
            elif len({stem_key(v) for v in options.values()}) != 4:
                issues.append("归一化后选项重复")
        if len(q["explanation"].strip()) < 15:
            issues.append("解析过短")
        if issues:
            raise ValueError(f"{key}: {issues}")
        stem = stem_key(content["text"])
        if stem in seen or (stem in stems and stems[stem] != qid):
            raise ValueError(f"{key}: 批内或题库题干重复")
        seen.add(stem)
        if qid in known:
            old_content, old_answer = known[qid]
            old_content = json.loads(old_content)
            old_content.pop("quality_review", None)
            if old_content != content or json.loads(old_answer) != answer:
                raise ValueError(f"{key}: 已入库内容有变化，请新建修订批次，不能覆盖历史题")
        else:
            additions.append((qid, q, content, answer))
    return additions


def pending_quarantines(conn, batch):
    result = []
    for item in batch.get("quarantine", []):
        row = conn.execute("SELECT subject,content,status FROM questions WHERE id=?", (item["id"],)).fetchone()
        if not row:  # 新环境没有此存量题，无需下架
            continue
        if row[0] != "EN" or json.loads(row[1]).get("text") != item["expected_text"]:
            raise ValueError(f"{item['id']}: 待隔离题内容已变化，需重新复核")
        if not item.get("reason") or len(item["reason"]) > 50:
            raise ValueError("隔离原因须为 1~50 字")
        if row[2] in (None, "active"):
            result.append(item)
    return result


def pending_primary_corrections(conn, batch):
    """只修正经逐题复核的旧题分类，保留题干答案和历史ID；不生成内容终审记录。"""
    result = []
    for item in batch.get('primary_corrections', []):
        row = conn.execute('SELECT content FROM questions WHERE id=?', (item['id'],)).fetchone()
        if not row:
            continue
        content = json.loads(row[0])
        code = item['primary']
        if (content.get('grammar_topic_codes') == [code]
                and content.get('primary_grammar_topic_code') == code):
            continue
        if (content.get('text') != item['expected_text']
                or sorted(content.get('grammar_topic_codes', [])) != sorted(item['expected_codes'])
                or content.get('quality_review')):
            raise ValueError('旧题内容或审核状态变化，不能自动修正主考点')
        if not conn.execute('SELECT code FROM grammar_topics WHERE code=? AND enabled=1 AND level=3', (code,)).fetchone():
            raise ValueError('旧题目标主考点不存在')
        content.update(grammar_topic_codes=[code], primary_grammar_topic_code=code,
                       primary_mapping_review=dict(method='assistant_mapping_review_only',
                           previous_codes=item['expected_codes'], reason=item['reason'], batch=batch['batch']))
        result.append((item['id'], content))
    return result


def run(path, db_path=DEFAULT_DB, apply=False, compressed_backup=False):
    batch = read_batch(path)
    db_path = Path(db_path).resolve()
    # mode=rw 避免路径拼错时静默创建空库；默认校验用只读连接。
    with sqlite3.connect(f"{db_path.as_uri()}?mode={'rw' if apply else 'ro'}", uri=True) as conn:
        additions = validate_batch(conn, batch)
        quarantines = pending_quarantines(conn, batch)
        corrections = pending_primary_corrections(conn, batch)
        if not apply or (not additions and not quarantines and not corrections):
            return {"batch": batch["batch"], "validated": len(batch["questions"]), "new": len(additions), "applied": 0,
                    "pending_quarantines": len(quarantines), "pending_primary_corrections": len(corrections)}
        creator = conn.execute("SELECT id FROM users WHERE role IN ('teacher','admin','superadmin') LIMIT 1").fetchone()
        if not creator:
            raise ValueError("没有可用教师账号")
        backup = snapshot(conn, db_path, 'grammar', compressed=compressed_backup)
        # 加锁后再次校验，防止另一导入进程在校验与写入之间插入重复题。
        conn.execute("BEGIN IMMEDIATE")
        additions = validate_batch(conn, batch)
        quarantines = pending_quarantines(conn, batch)
        corrections = pending_primary_corrections(conn, batch)
        now = datetime.utcnow().isoformat()
        for qid, q, content, answer in additions:
            conn.execute("""INSERT INTO questions
                (id,subject,grade,question_type,difficulty,content,answer,analysis,source,status,created_by,created_at,updated_at)
                VALUES (?,'EN',?,?,?,?,?,?,'grammar_curated','pending',?,?,?)""",
                (qid, q["grade"], q["question_type"], q["difficulty"], json.dumps(content, ensure_ascii=False),
                 json.dumps(answer, ensure_ascii=False), q["explanation"], creator[0], now, now))
        for item in quarantines:
            conn.execute("UPDATE questions SET status='disabled',disabled_reason=?,updated_at=? WHERE id=?",
                         (item["reason"], now, item["id"]))
        for qid, content in corrections:
            conn.execute('UPDATE questions SET content=?,updated_at=? WHERE id=?',
                         (json.dumps(content, ensure_ascii=False), now, qid))
        return {"batch": batch["batch"], "validated": len(batch["questions"]), "applied": len(additions),
                "quarantined": len(quarantines), "primary_corrected": len(corrections), "backup": str(backup)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("markdown")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--compress-backup", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.markdown, args.db, args.apply, args.compress_backup), ensure_ascii=False, indent=2))
