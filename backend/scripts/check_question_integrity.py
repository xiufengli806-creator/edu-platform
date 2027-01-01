"""题库完整性盘点与坏题隔离（审计 F09）

把 app/services/question_integrity 的同一套判据用到全库上：

  1) 报告：按科目 / 题型 / 问题分类统计，列出题号样例（默认只读）
  2) --repair-dupes：修「同一干扰项写了两遍」的选择题（去重 + 答案跟着换位）
  3) --quarantine：把结构性坏题标记 status='disabled' + disabled_reason，
     先挡在学生面前之外，人工补全后可手工改回 active
  4) --check：断言「没有带结构问题的 active 题」，用于回归校验

沿用 disable_low_quality_questions.py 的下架约定（不删除、status + disabled_reason），
出题路由已在 math.py / grammar.py / listening.py 等处过滤 status='disabled'。

运行：
  cd backend
  python scripts/check_question_integrity.py                     # 只报告
  python scripts/check_question_integrity.py --json /tmp/q.json  # 报告 + 落 JSON
  python scripts/check_question_integrity.py --repair-dupes --quarantine
  python scripts/check_question_integrity.py --check
"""
import argparse
import collections
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.services.question_integrity import (  # noqa: E402
    ISSUE_LABELS,
    audit_question,
    dedupe_options,
    describe,
    quarantine_reason,
)

DB_PATH = Path(__file__).resolve().parent.parent / "ai_learning.db"

COLUMNS = "id, subject, grade, question_type, source, content, answer, analysis, status, disabled_reason"


def _rows(cur) -> List[tuple]:
    return cur.execute(f"select {COLUMNS} from questions").fetchall()


def scan(cur) -> Dict[str, Any]:
    """逐题跑判据，返回 {'active': [...], 'already_disabled': int, 'stats': {...}}"""
    active_findings: List[Dict[str, Any]] = []
    already_disabled_with_issue = 0
    by_issue: collections.Counter = collections.Counter()
    by_reason: collections.Counter = collections.Counter()
    by_type_issue: collections.Counter = collections.Counter()

    for row in _rows(cur):
        rid, subject, grade, qtype, source, content, answer, analysis, status, reason = row
        issues = audit_question(qtype, content, answer, analysis)
        blocking = [i for i in issues if i != "missing_explanation"]
        if not blocking:
            continue
        if status == "disabled":
            already_disabled_with_issue += 1
            continue
        why = quarantine_reason(qtype, issues, analysis)
        for i in blocking:
            by_issue[i] += 1
            by_type_issue[(subject, qtype, i)] += 1
        if why:
            by_reason[why] += 1
        active_findings.append({
            "id": rid,
            "subject": subject,
            "grade": grade,
            "question_type": qtype,
            "source": source,
            "issues": issues,
            "quarantine_reason": why,
        })
    return {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "stats": {
            "total_questions": cur.execute("select count(*) from questions").fetchone()[0],
            "active_questions": cur.execute(
                "select count(*) from questions where status is null or status != 'disabled'"
            ).fetchone()[0],
            "active_with_blocking_issue": len(active_findings),
            "to_quarantine": sum(1 for f in active_findings if f["quarantine_reason"]),
            "already_disabled_with_issue": already_disabled_with_issue,
            "by_issue": dict(by_issue),
            "by_quarantine_reason": dict(by_reason),
        },
        "findings": active_findings,
    }


def print_report(result: Dict[str, Any]) -> None:
    stats = result["stats"]
    print(f"题库 {stats['total_questions']} 题｜未下架 {stats['active_questions']} 题｜"
          f"其中有结构性问题 {stats['active_with_blocking_issue']} 题｜"
          f"建议下架 {stats['to_quarantine']} 题｜已下架但仍有问题 {stats['already_disabled_with_issue']} 题")
    print("\n按问题分类（不含「缺解析」，缺解析不作下架依据）：")
    for issue, count in sorted(stats["by_issue"].items(), key=lambda kv: -kv[1]):
        print(f"  {count:5d}  {issue}（{ISSUE_LABELS.get(issue, issue)}）")
    print("\n按下架原因：")
    for reason, count in sorted(stats["by_quarantine_reason"].items(), key=lambda kv: -kv[1]):
        print(f"  {count:5d}  {reason}")
    print("\n按科目/题型（前 15 组）：")
    counter = collections.Counter(
        (f["subject"], f["question_type"], tuple(i for i in f["issues"] if i != "missing_explanation"))
        for f in result["findings"]
    )
    for (subject, qtype, issues), count in counter.most_common(15):
        print(f"  {count:5d}  {subject}/{qtype}  {list(issues)}")
    print("\n样例题号（每组前 2 个，供人工复核）：")
    seen: set = set()
    for f in result["findings"]:
        key = (f["subject"], f["question_type"], tuple(f["issues"]))
        if key in seen:
            continue
        seen.add(key)
        same = [x["id"] for x in result["findings"]
                if (x["subject"], x["question_type"], tuple(x["issues"])) == key][:2]
        print(f"  {f['subject']}/{f['question_type']} {list(key[2])} → {same}")


def repair_dupes(cur, write: bool) -> int:
    """重复选项去重（幂等：去重后再跑一遍不会有变化）

    只碰「除了重复选项以外没有其他结构问题」的题：一道题若同时缺答案 / 题干损坏，
    它会被后面的 --quarantine 下架，此时改它的选项没有意义，反而会让人工补全时对不上原库内容。
    """
    fixed = 0
    for rid, qtype, content, answer, analysis in cur.execute(
        "select id, question_type, content, answer, analysis from questions "
        "where question_type='choice' and (status is null or status != 'disabled')"
    ).fetchall():
        try:
            c_raw = json.loads(content) if isinstance(content, str) else content
            a_raw = json.loads(answer) if isinstance(answer, str) else answer
        except (TypeError, json.JSONDecodeError):
            continue
        others = [i for i in audit_question(qtype, content, answer, analysis)
                  if i not in ("duplicate_options", "missing_explanation")]
        if others:
            print(f"· {rid[:8]} 跳过去重（另有问题 {others}，交给隔离处理）")
            continue
        new_c, new_a, changed = dedupe_options(c_raw, a_raw)
        if not changed:
            continue
        fixed += 1
        opts = new_c.get("options")
        print(f"✎ {rid} 选项去重 → {opts}｜答案 {new_a.get('correct')}"
              + ("" if write else "（dry-run）"))
        if write:
            cur.execute(
                "update questions set content=?, answer=?, updated_at=? where id=?",
                (json.dumps(new_c, ensure_ascii=False), json.dumps(new_a, ensure_ascii=False),
                 datetime.now().isoformat(timespec="seconds"), rid),
            )
    return fixed


def quarantine(cur, findings: List[Dict[str, Any]], write: bool) -> int:
    done = 0
    for f in findings:
        reason = f["quarantine_reason"]
        if not reason:
            continue
        print(f"✎ {f['id'][:8]} {f['subject']}/{f['question_type']} 下架：{reason}"
              f"（{describe(f['issues'])}）" + ("" if write else "（dry-run）"))
        done += 1
        if write:
            cur.execute(
                "update questions set status='disabled', disabled_reason=?, updated_at=? where id=?",
                (reason, datetime.now().isoformat(timespec="seconds"), f["id"]),
            )
    return done


def check(cur) -> int:
    """回归断言：不允许存在带结构问题的未下架题"""
    left = []
    for row in _rows(cur):
        rid, subject, _g, qtype, source, content, answer, analysis, status, _r = row
        if status == "disabled":
            continue
        issues = audit_question(qtype, content, answer, analysis)
        blocking = [i for i in issues if i != "missing_explanation"]
        if blocking and quarantine_reason(qtype, issues, analysis):
            left.append((rid[:8], subject, qtype, source, blocking))
    if left:
        print(f"❌ 仍有 {len(left)} 道带结构问题的题在库内可用（会被学生抽到）：")
        for x in left[:15]:
            print("  ", x)
        return 1
    print("✅ 校验通过：没有带结构性问题的可用题目（缺解析题不在此列，需按用途复核）")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repair-dupes", action="store_true", help="修复重复选项的选择题")
    ap.add_argument("--quarantine", action="store_true", help="隔离结构性坏题")
    ap.add_argument("--check", action="store_true", help="只断言库内无结构性坏题")
    ap.add_argument("--apply", action="store_true", help="与 --repair-dupes/--quarantine 配合写库")
    ap.add_argument("--json", metavar="PATH", help="把报告另存为 JSON")
    args = ap.parse_args()

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    print(f"目标库：{DB_PATH}")

    if args.check:
        sys.exit(check(cur))

    if args.repair_dupes:
        n = repair_dupes(cur, args.apply)
        if args.apply:
            conn.commit()
        print(f"\n重复选项修复：{n} 题" + ("" if args.apply else "（dry-run，加 --apply 写库）"))

    result = scan(cur)
    print_report(result)
    if args.json:
        Path(args.json).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n报告已写入 {args.json}")

    if args.quarantine:
        changed = quarantine(cur, result["findings"], args.apply)
        if args.apply:
            conn.commit()
        print(f"\n隔离：{changed} 题" + ("" if args.apply else "（dry-run，加 --apply 写库）"))
        if args.apply:
            sys.exit(check(cur))
    else:
        print("\n（未做写操作；加 --repair-dupes --quarantine --apply 才改库）")


if __name__ == "__main__":
    main()
