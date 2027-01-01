"""清理学习字库中不属于本册教材标准字表的字（旧版教材残留，幂等可重复执行）

背景：
- grade_characters 学习字库早期按旧版教材/补充单元灌入，1-2 年级比 2024 新版教材
  标准字表（textbook_standard_characters）多出 84 字（1上59 / 1下9 / 2上11 / 2下5）。
- 识字学习 → 我的识字本 → 识字闯关 都按年级从字库取字，多出的字会混进该年级生字本，
  识字闯关按年级出题时也会冒出来，和教材生字表对不上。
- 本脚本按教材标准字表对齐：删除本册标准字表之外的字；已被学生生字本记录引用的字
  跳过不删（只提示），避免级联删除已学进度。

用法:
    cd backend && python scripts/clean_grade_characters_to_standard.py           # 只体检（默认，只读）
    cd backend && python scripts/clean_grade_characters_to_standard.py --apply   # 备份后删除
"""
import argparse
import json
import os
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from scripts.sqlite_backup import snapshot

DB_PATH = os.environ.get("DB_PATH") or str(Path(__file__).resolve().parent.parent / "ai_learning.db")
SEMESTER = {"上": "upper", "下": "lower"}


def collect_extras(cur):
    """按教材标准字表找出每册多出的字"""
    books = cur.execute(
        """SELECT t.id, t.grade, t.semester, t.name
           FROM textbooks t
           WHERE t.subject='ZH'
             AND EXISTS (SELECT 1 FROM textbook_standard_characters sc WHERE sc.textbook_id=t.id)
           ORDER BY t.grade, t.semester"""
    ).fetchall()
    plan = []
    for tb_id, grade, sem_cn, tb_name in books:
        sem = SEMESTER.get(sem_cn, sem_cn)
        standard = {
            r[0]
            for r in cur.execute(
                "SELECT character FROM textbook_standard_characters WHERE textbook_id=?",
                (tb_id,),
            )
        }
        rows = cur.execute(
            """SELECT id, character, unit FROM grade_characters
               WHERE grade=? AND semester=? AND (textbook_id=? OR textbook_id IS NULL)""",
            (grade, sem, tb_id),
        ).fetchall()
        extras = [(cid, ch, unit) for cid, ch, unit in rows if ch not in standard]
        if extras:
            plan.append({"textbook": tb_name, "grade": grade, "semester": sem, "extras": extras})
    return plan


def referenced_counts(cur, ids):
    if not ids:
        return {}
    placeholders = ",".join("?" * len(ids))
    return {
        row[0]: row[1]
        for row in cur.execute(
            f"SELECT character_id, COUNT(*) FROM student_character_records "
            f"WHERE character_id IN ({placeholders}) GROUP BY character_id",
            tuple(ids),
        )
    }


def run(db_path=DB_PATH, apply=False):
    db_path = Path(db_path).resolve()
    # mode=rw 避免路径拼错时静默创建空库；默认体检用只读连接。
    with sqlite3.connect(f"{db_path.as_uri()}?mode={'rw' if apply else 'ro'}", uri=True) as conn:
        cur = conn.cursor()
        removable = []
        referenced = []
        for item in collect_extras(cur):
            refs = referenced_counts(cur, [cid for cid, _, _ in item["extras"]])
            keep = [(cid, ch) for cid, ch, _ in item["extras"] if cid in refs]
            drop = [(cid, ch) for cid, ch, _ in item["extras"] if cid not in refs]
            line = f"{item['textbook']}: 标准字表之外多出 {len(item['extras'])} 字"
            if keep:
                line += f"，已被生字本引用 {len(keep)} 字（跳过不删）"
            print(line)
            if drop:
                print("  待清理: " + "".join(ch for _, ch in drop))
            removable.extend(cid for cid, _ in drop)
            for cid, ch in keep:
                referenced.append({"character": ch, "char_id": cid, "records": refs[cid]})

        if not removable:
            print("字库已与教材标准字表对齐，无需清理")
            return {"removed": 0, "skipped_referenced": len(referenced)}

        if not apply:
            print(f"\n体检模式：共 {len(removable)} 字待清理，加 --apply 备份后执行删除")
            return {"pending": len(removable), "skipped_referenced": len(referenced)}

        backup = snapshot(conn, db_path, "grade_chars_standard")
        conn.execute("BEGIN IMMEDIATE")
        conn.executemany("DELETE FROM grade_characters WHERE id=?", [(cid,) for cid in removable])
        conn.commit()
        print(f"\n已删除 {len(removable)} 字；备份: {backup}")
        return {"removed": len(removable), "skipped_referenced": len(referenced), "backup": str(backup)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="备份后真正删除")
    parser.add_argument("--db", default=DB_PATH, help="SQLite 数据库路径")
    args = parser.parse_args()
    print(json.dumps(run(db_path=args.db, apply=args.apply), ensure_ascii=False))
