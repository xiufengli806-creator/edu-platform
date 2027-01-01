"""三科「纯文字知识讲解」导入脚本（02-content/*.md front-matter 事实源，人工确认后入库）

用途:
  解析 docs/knowledge-explanations/02-content/**/*.md 的 YAML front-matter（元数据）
  与正文（学生可读内容），按 subject + level + 知识点标题匹配写入 knowledge_explanations。

设计（沿用 import_zh_content_from_md.py 的成熟约定，纯文字讲解不含题）:
  - 事实源是 Markdown，脚本不写死内容、不触碰后台 AI 接口
  - 绑定优先级：front-matter 的 kp_code（显式、可校验，方案第五节映射优先）
                > subject + level + 标题归一（兜底，友好标题常不等于点名，命中率低属正常）
  - 讲解与知识点一对一（knowledge_point_id UNIQUE）：已存在则更新，不新建第二条
  - 幂等：同文件重复执行不产生重复；dry-run 默认，--commit 才写库并先自动备份
  - 未绑定（无 kp_code 且标题未命中 / kp_code 在库中不存在）仅报告为"待人工挂接"
    或"代码无效"，绝不自动 INSERT knowledge_points
    （方案第五节：拆分/新建需先形成映射与迁移方案，不直接造点、不虚配）

用法:
  cd backend
  python -m scripts.import_knowledge_explanations <md路径 或 目录>            # 预览
  python -m scripts.import_knowledge_explanations <路径> --commit             # 入库
  python -m scripts.import_knowledge_explanations <路径> --only-pass          # 仅内容通过状态
"""
import argparse
import json
import re
import shutil
import sqlite3
import sys
import unicodedata
import uuid
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
DB_PATH = Path(__file__).resolve().parent.parent / "ai_learning.db"
ADMIN_ID = "dbf9c358-a787-44ea-aa22-517e8d4a3c9e"  # users.role=admin


def now():
    return datetime.now(timezone.utc).isoformat()


def norm_title(t):
    t = unicodedata.normalize("NFC", t or "")
    t = re.sub(r"[（(][^（）()]*[）)]", "", t)
    t = re.sub(r"[\s《》“”\"'·．.。，,、；;：:！!？?／/―—–\-\u3000]", "", t)
    return t.lower()


def parse_md(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    m = re.match(r"^---\s*\n([\s\S]*?)\n---\s*\n?", text)
    if not m:
        raise ValueError(f"{path.name} 缺少 YAML front-matter")
    meta = {}
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.split("#", 1)[0].strip()
    body = text[m.end():].strip()
    meta["_body"] = body
    meta["_path"] = str(path)
    return meta


def load_kp(conn, subject, level):
    """归一标题 -> (kp_id, name)；限 subject+level"""
    rows = conn.execute(
        "SELECT id, name, unit, code FROM knowledge_points WHERE subject=? AND level IS ?",
        (subject, level if level else None),
    ).fetchall()
    return {norm_title(name): (kp_id, name, unit, code) for kp_id, name, unit, code in rows}


def kp_by_code(conn, code):
    """按 front-matter 显式 kp_code 定位知识点 -> (id, name) 或 None"""
    row = conn.execute(
        "SELECT id, name FROM knowledge_points WHERE code=?", (code,)
    ).fetchone()
    return row if row else None


def derive_summary(meta, body):
    if meta.get("summary"):
        return meta["summary"]
    # 取正文首个成句的段落作摘要：跳过标题、列表、表格行、引用与分隔线，
    # 优先跳过"XX："这类引子行（只作兜底），并去掉列表卡不渲染的粗体星号
    fallback = None
    for ln in body.splitlines():
        s = ln.strip()
        if not s or s[0] in "#-|>" or set(s) <= set("-*:_ "):
            continue
        s = re.sub(r"\*{1,2}", "", s).strip()
        if len(re.findall(r"[\u4e00-\u9fff]", s)) < 6:
            continue
        if re.match(r"^\d+\s*[.、)）]", s):
            continue
        if fallback is None:
            fallback = s
        if not s.endswith(("：", ":")):
            return (s[:80] + "…") if len(s) > 80 else s
    return fallback or meta.get("title")


def upsert_explanation(conn, kp_id, meta, dry_run):
    body = meta["_body"]
    payload = {
        "knowledge_point_id": kp_id,
        "title": meta.get("title"),
        "summary": derive_summary(meta, body),
        "content": body,
        "difficulty_level": "基础",
        "estimated_time": 5,
        "ai_generated": 0,
        "updated_at": now(),
    }
    existing = conn.execute(
        "SELECT id FROM knowledge_explanations WHERE knowledge_point_id=?", (kp_id,)
    ).fetchone()
    if dry_run:
        return ("create" if existing is None else "update")
    if existing:
        sets = ", ".join(f"{k}=?" for k in payload)
        conn.execute(f"UPDATE knowledge_explanations SET {sets} WHERE id=?",
                     (*payload.values(), existing[0]))
        return "update"
    exp_id = str(uuid.uuid4())
    cols = ", ".join(payload)
    marks = ", ".join("?" for _ in payload)
    conn.execute(
        f"INSERT INTO knowledge_explanations (id, {cols}, created_at, created_by) "
        f"VALUES (?, {marks}, ?, ?)",
        (exp_id, *payload.values(), now(), ADMIN_ID),
    )
    return "create"


def collect_files(target: Path):
    if target.is_file():
        return [target]
    return sorted(target.rglob("*.md"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target", help="md 文件或 02-content 目录")
    ap.add_argument("--commit", action="store_true", help="真正写库（默认 dry-run）")
    ap.add_argument("--only-pass", action="store_true", help="仅处理 content_status=内容通过")
    args = ap.parse_args()

    target = Path(args.target)
    if not target.exists():
        print(f"❌ 路径不存在: {target}")
        sys.exit(1)
    files = collect_files(target)
    dry_run = not args.commit

    print("=" * 64)
    print(f"  文件 {len(files)} 个  模式: {'DRY-RUN（不写库）' if dry_run else 'COMMIT（写库）'}")
    print("=" * 64)

    conn = sqlite3.connect(f"file:{DB_PATH}?mode={'ro' if dry_run else 'rw'}", uri=True)
    if args.commit:
        conn = sqlite3.connect(DB_PATH)
        bak = DB_PATH.with_name(f"ai_learning.db.bak_kexp_{datetime.now():%m%d_%H%M%S_%f}")
        shutil.copy2(DB_PATH, bak)
        print(f"已备份 -> {bak.name}")

    kp_cache = {}
    stat = {"create": 0, "update": 0, "skip_status": 0}
    unmatched = []      # 无 kp_code 且标题未命中 -> 待人工挂接
    bad_code = []       # kp_code 在库中不存在 -> 代码无效
    for f in files:
        try:
            meta = parse_md(f)
        except ValueError as e:
            print(f"  跳过: {e}")
            continue
        if args.only_pass and meta.get("content_status") != "内容通过":
            stat["skip_status"] += 1
            continue
        subject = meta.get("subject")
        level = meta.get("grade_or_level")
        code = meta.get("kp_code")
        hit = None
        if code:
            ck = ("code", code)
            if ck not in kp_cache:
                kp_cache[ck] = kp_by_code(conn, code)
            hit = kp_cache[ck]
            if hit is None:
                bad_code.append((meta.get("content_id"), code, meta.get("title")))
                continue
        else:
            key = (subject, level)
            if key not in kp_cache:
                kp_cache[key] = load_kp(conn, subject, level)
            t = kp_cache[key].get(norm_title(meta.get("title")))
            hit = (t[0], t[1]) if t else None
            if hit is None:
                unmatched.append((meta.get("content_id"), subject, level, meta.get("title")))
                continue
        kp_id, kp_name = hit[0], hit[1]
        action = upsert_explanation(conn, kp_id, meta, dry_run)
        stat[action] += 1
        via = "code" if code else "title"
        print(f"  [{action}/{via}] {subject}/{level} 《{meta.get('title')}》 -> {kp_name}")

    print(f"\n讲解: 新建 {stat['create']} / 更新 {stat['update']}"
          + (f" / 按状态跳过 {stat['skip_status']}" if args.only_pass else ""))
    if bad_code:
        print(f"\n❌ kp_code 在库中不存在 {len(bad_code)} 条（需核对代码或先建点，未写库）:")
        for cid, code, title in bad_code:
            print(f"    - kp_code={code}  {title}  ({cid})")
    if unmatched:
        print(f"\n⚠️  待人工挂接 {len(unmatched)} 条（无 kp_code 且标题未命中，不自动建点）:")
        for cid, subj, lv, title in unmatched:
            print(f"    - [{subj}/{lv}] {title}  ({cid})")

    if args.commit:
        conn.commit()
        print("\n✅ 已提交写库")
    else:
        print("\n（DRY-RUN 未写库，确认后加 --commit）")
    conn.close()


if __name__ == "__main__":
    main()
