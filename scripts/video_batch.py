#!/usr/bin/env python3
"""视频跟读批量生产 runner（并发编排器）

把 video_ingest.py 的单集三阶段编排成可并发的批量流水线：

  scan        扫描片源目录 -> tmp/video_batch/plan.json（每集一条：系列/季/集/标题/slug/状态）
  transcribe  按计划**并发**跑阶段1（ASR+翻译，IO 密集，默认 4 并发）
  apply       按计划**串行**跑阶段2（转码+本地入库，CPU/SQLite 写，串行最稳）
  publish     按计划**串行**发布到服务器（scp + 服务器 sqlite3）
  status      查看各批次进度

为什么这样分：
- transcribe 的耗时全在等 ASR（提交->轮询->取结果）和 LLM 翻译，几乎不占 CPU，可放心并发；
- apply/publish 会写同一个 SQLite 文件（本地库 + 服务器库），并发写必然 database is locked，
  且转码本身吃满 CPU，串行反而更快、更可预测；
- 人工校对（浏览器里改句子/时间轴）是真正的瓶颈，脚本只负责把「待校对页」批量备好。

典型用法：
  python scripts/video_batch.py scan                       # 生成/刷新计划
  python scripts/video_batch.py status                     # 看计划（先 review 再跑！）
  python scripts/video_batch.py transcribe --workers 4 --batch ghml-s1
  # 人工：逐个打开 tmp/video_review/<slug>.html 校对并导出 <slug>.reviewed.json
  python scripts/video_batch.py apply --batch ghml-s1
  python scripts/video_batch.py publish --batch ghml-s1
"""
import argparse
import json
import re
import sqlite3
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPTS = REPO / "scripts"
BACKEND = REPO / "backend"
DB_PATH = BACKEND / "ai_learning.db"
REVIEW_DIR = REPO / "tmp" / "video_review"
STATE_DIR = REPO / "tmp" / "video_batch"
PLAN_PATH = STATE_DIR / "plan.json"
LOG_DIR = STATE_DIR / "logs"

SRC = Path("/Users/lixiufeng/Downloads/英文动画片").expanduser()

sys.path.insert(0, str(SCRIPTS))
import video_ingest as vi  # noqa: E402  （复用 parse_meta / slugify / stage2 / publish）

# ============ 批次定义（= 生产计划的可执行形式）============
# 优先级：数值越小越先做。ep_offset 为“加到解析值上”的偏移（跨季连续编号目录用）。
BATCHES = [
    dict(name="ghml-s1", prio=1, root="01、油管频道版带字幕（动画）", series="ghml", season=1,
         heavy_min=8, note="GHML 单集约 6 分钟；Compilation 合辑 10-20 分钟默认跳过"),
    dict(name="duggee-s2", prio=3, root="道奇/02、第二季52集", series="duggee", season=2),
    dict(name="duggee-s3", prio=3, root="道奇/03、第三季52集", series="duggee", season=3),
    dict(name="duggee-s4", prio=3, root="道奇/04、第四季40集", series="duggee", season=4),
    dict(name="peppa-s2", prio=3, root="小猪佩奇/第2季53集", series="peppa", season=2),
    dict(name="peppa-s3", prio=3, root="小猪佩奇/第3季52集", series="peppa", season=3),
    dict(name="peppa-s4", prio=3, root="小猪佩奇/第4季52集", series="peppa", season=4),
    dict(name="peppa-s6", prio=3, root="小猪佩奇/第6季38集", series="peppa", season=6),
    dict(name="peppa-s8", prio=3, root="小猪佩奇/第8季41集", series="peppa", season=8,
         note="子目录 Special Episodes 不扫（特殊篇/一小时合集）"),
    dict(name="peppa-s5", prio=4, root="小猪佩奇/第5季52集部分带英文字幕", series="peppa", season=5,
         note="音轨无语言标签，先抽 1 集试转写确认不是国配"),
    dict(name="peppa-s9", prio=4, root="小猪佩奇/第9季 39集 中文字幕", series="peppa", season=9,
         note="中文标题/中文字幕，先抽 1 集试转写确认是英文人声"),
    dict(name="peppa-s10", prio=4, root="小猪佩奇/第10季 24集 中文字幕", series="peppa", season=10,
         ep_offset=-39, note="文件名集号 40-63 跨季连续，-39 归一到 1-24"),
    dict(name="peppa-s7", prio=5, root="小猪佩奇/第7季52集部分带英文字幕", series="peppa", season=7,
         ep_offset=-226, note="文件名从 227 起连续编号；部分文件无集号需人工补 --episode-no"),
]

VIDEO_EXT = {".mp4", ".mkv", ".rmvb", ".avi", ".flv"}


# ============ 基础工具 ============

def _python():
    """优先用 backend/.venv 解释器（ASR/翻译依赖 httpx）"""
    for p in (BACKEND / ".venv" / "bin" / "python", BACKEND / ".venv" / "bin" / "python3"):
        if p.is_file():
            return str(p)
    return sys.executable


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def load_plan():
    if not PLAN_PATH.is_file():
        raise SystemExit(f"计划不存在：{PLAN_PATH}\n先跑：python scripts/video_batch.py scan")
    return json.loads(PLAN_PATH.read_text(encoding="utf-8"))


def save_plan(plan):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    PLAN_PATH.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")


def db_index():
    """(series, season, episode_no) 与 series|title 两个索引，用于标记冲突/重复"""
    pos, titles = set(), set()
    if not DB_PATH.is_file():
        return pos, titles
    with sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True) as conn:
        rows = conn.execute(
            "SELECT c.series, e.season, e.episode_no, e.title "
            "FROM video_episodes e JOIN video_courses c ON e.course_id=c.id"
        ).fetchall()
    for series, season, no, title in rows:
        pos.add((series, season or 1, no))
        titles.add((series, season or 1, (title or "").strip().lower()))
    return pos, titles


def probe_duration_sec(path):
    try:
        out = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
            capture_output=True, text=True, timeout=30,
        )
        return float(out.stdout.strip() or 0)
    except Exception:
        return 0.0


def _disk_free_gb(cmd, key_idx):
    """跑 df 类命令拿剩余空间（GB）；失败返回 None。key_idx 是 df -k 输出里可用块的列号。"""
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=25)
        parts = (out.stdout or "").split()
        return int(parts[key_idx]) / 1024 / 1024 if len(parts) > key_idx else None
    except Exception:
        return None


def local_free_gb():
    import shutil
    return shutil.disk_usage(REPO).free / 1024**3


def server_free_gb():
    return _disk_free_gb(["ssh", vi.SERVER, "df -k / | tail -1"], 3)


def _check_space(free, need_gb, where, force):
    """容量闸门：不够不跑（或者 --force 穿过）。每集按 30MB 估（540p600k 上限 + 余量）。"""
    print(f"· {where} 剩余 {free:.1f}G，本批需 ≈ {need_gb:.1f}G（含 30% 余量）" if free else f"· {where} 空间未知")
    if free is not None and free < need_gb and not force:
        raise SystemExit(
            f"✗ {where} 空间不足（剩余 {free:.1f}G < 需要 {need_gb:.1f}G）。\n"
            "  选项：缩小 --limit 分批跑 / 清理 uploads/tmp 与 .git.old_* / 扩盘 / --force 强行继续"
        )


# ============ scan：生成计划 ============

def scan(batch_filter=None):
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    pos, titles = db_index()
    plan, seen_slug, seen_pos = [], {}, {}
    batches = [b for b in BATCHES if not batch_filter or b["name"] == batch_filter]
    if batch_filter and not batches:
        raise SystemExit(f"未知批次 {batch_filter}，可选：{', '.join(b['name'] for b in BATCHES)}")

    for b in batches:
        root = SRC / b["root"]
        if not root.is_dir():
            print(f"! 跳过批次 {b['name']}：目录不存在 {root}")
            continue
        files = sorted(
            (p for p in root.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_EXT),
            key=lambda p: p.name,
        )
        print(f"· {b['name']}: {len(files)} 个文件 <- {root}")
        with ThreadPoolExecutor(max_workers=8) as pool:
            durations = list(pool.map(probe_duration_sec, files))

        for f, dur in zip(files, durations):
            season, ep, title = vi.parse_meta(f, b.get("season"), b.get("ep_offset", 0))
            series = b["series"]
            slug = f"{series}_s{season:02d}_{vi.slugify(title)}_{ep:03d}"
            status, note = "pending", b.get("note", "")

            if ep <= 0:   # 文件名无集号，偏移后越界（如佩奇第7季有 22 个文件只有标题）
                status, note = ("unresolved",
                                f"文件名无集号（偏移 {b.get('ep_offset', 0)} 后为 {ep}），需人工排号")
                ep = 1
                slug = f"{series}_s{season:02d}_{vi.slugify(title)}_x"

            if status == "pending" and (series, season, ep) in seen_pos:
                status, note = "conflict", f"与本批 {seen_pos[(series, season, ep)]} 撞同一集号，需人工排号"
            seen_pos[(series, season, ep)] = f.name

            if status == "pending" and slug in seen_slug:
                status, note = "conflict", f"与同批 {seen_slug[slug]} 生成同一 slug（标题重复）"
            seen_slug[slug] = f.name

            heavy_min = b.get("heavy_min")
            if status == "pending" and heavy_min and dur > heavy_min * 60:
                status, note = "heavy", f"{dur/60:.1f} 分钟的长合辑，逐句跟读体验差，默认跳过"
            if status == "pending" and (series, season, ep) in pos:
                status, note = "conflict", "库里已有同季同集号，跑 apply 会覆盖（含学生进度），需人工确认"
            if status == "pending" and (series, title.strip().lower()) in titles:
                status, note = "duplicate", "库里已有同标题剧集（可能是同一集换了集号），默认跳过"

            plan.append({
                "batch": b["name"], "prio": b.get("prio", 9),
                "mp4": str(f), "series": series, "season": season, "episode_no": ep,
                "title": title, "slug": slug, "duration_s": round(dur, 1),
                "status": status, "stage": "planned", "note": note,
            })

    save_plan(plan)
    counts = {}
    for it in plan:
        counts[it["status"]] = counts.get(it["status"], 0) + 1
    print(f"\n计划已写入 {PLAN_PATH}")
    print("  状态分布: " + " / ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    print("  ⚠ 跑之前先 review：conflict/duplicate/heavy/unresolved 默认不会被执行，改成 pending 才会跑。")


# ============ transcribe：并发 ============

def _select(plan, batch=None, series=None, status="pending", stage=None, limit=None):
    out = [it for it in plan
           if (not batch or it["batch"] == batch)
           and (not series or it["series"] == series)
           and (not status or it["status"] == status)
           and (not stage or it["stage"] == stage)]
    out.sort(key=lambda x: (x["prio"], x["batch"], x["season"], x["episode_no"]))
    return out[:limit] if limit else out


def _run_transcribe_one(item, dry_run=False):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    log = LOG_DIR / f"{item['slug']}.transcribe.log"
    cmd = [_python(), str(SCRIPTS / "video_ingest.py"), "transcribe", item["mp4"],
           "--series", item["series"], "--season", str(item["season"]),
           "--episode-no", str(item["episode_no"]), "--episode-title", item["title"]]
    if dry_run:
        return item["slug"], True, " ".join(cmd)
    t0 = time.time()
    with open(log, "w", encoding="utf-8") as fh:
        fh.write("$ " + " ".join(cmd) + "\n\n")
        fh.flush()
        code = subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT).returncode
    return item["slug"], code == 0, (f"{time.time() - t0:.0f}s" if code == 0 else f"失败，见 {log}")


def transcribe(args):
    plan = load_plan()
    todo = _select(plan, args.batch, args.series, status="pending", stage="planned", limit=args.limit)
    if not todo:
        print("没有待转写的条目（status=pending 且 stage=planned）")
        return
    print(f"并发 {args.workers} 开始转写 {len(todo)} 集（ASR+翻译，单集约 2-4 分钟）")
    if args.dry_run:
        for it in todo:
            print("  $ " + _run_transcribe_one(it, dry_run=True)[2])
        return

    lock = threading.Lock()
    done = failed = 0
    by_slug = {it["slug"]: it for it in plan}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(_run_transcribe_one, it): it for it in todo}
        for fut in as_completed(futures):
            slug, ok, info = fut.result()
            with lock:
                item = by_slug[slug]
                item["stage"] = "transcribed" if ok else "failed"
                item["note"] = info if not ok else f"转写完成 {info}，待人工校对"
                item["updated_at"] = _now()
                done += ok
                failed += (not ok)
                save_plan(plan)          # 每集落盘，断点续跑不丢进度
                print(f"  [{'OK' if ok else 'XX'}] {slug}  {info}  ({done + failed}/{len(todo)})")

    print(f"\n完成 {done} 集，失败 {failed} 集。校对页在 {REVIEW_DIR}")
    print("  下一步：逐个打开 <slug>.html 校对 -> 导出 <slug>.reviewed.json -> apply")


# ============ apply / publish：串行 ============

def draft_to_reviewed(it):
    """把 draft 直接转成 reviewed（等同在校对页点『导出 JSON』）。

    用于 --auto-review：质量抽检通过后跳过逐集人工导出。
    噪声句/长句仍由 stage2 的 postprocess 统一清洗，与人工导出的产物等价。
    """
    d = json.loads((REVIEW_DIR / f"{it['slug']}.draft.json").read_text(encoding="utf-8"))
    rev = {k: d[k] for k in ("slug", "course_title", "series", "season", "episode_no", "episode_title") if k in d}
    rev["sentences"] = d.get("sentences", [])
    out = REVIEW_DIR / f"{it['slug']}.reviewed.json"
    out.write_text(json.dumps(rev, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def apply_batch(args):
    plan = load_plan()
    # 先筛出「已导出 reviewed.json」的，再套 --limit；否则 limit 会先截走未校对的集而白跑
    todo = _select(plan, args.batch, args.series, status=None, stage="transcribed", limit=None)
    ready, waiting = [], []
    auto = 0
    for it in todo:
        rv = REVIEW_DIR / f"{it['slug']}.reviewed.json"
        if rv.is_file():
            ready.append(it)
        elif getattr(args, "auto_review", False) and (REVIEW_DIR / f"{it['slug']}.draft.json").is_file():
            draft_to_reviewed(it)
            it["note"] = f"自动导出（未人工校对）{_now()}"
            ready.append(it)
            auto += 1
        else:
            waiting.append(it)
    if auto:
        print(f"· {auto} 集按 --auto-review 自动导出 reviewed.json（未人工校对）")
    if waiting:
        print(f"· {len(waiting)} 集尚未校对（没有 .reviewed.json），本次跳过")
    if args.limit:
        ready = ready[:args.limit]
    if not ready:
        print("没有可入库的集：先在校对页导出 reviewed.json")
        return
    _check_space(local_free_gb(), len(ready) * 0.03, "本地磁盘", args.force)
    print(f"串行入库 {len(ready)} 集（转码 {args.quality}）")
    by_slug = {it["slug"]: it for it in plan}
    ok = 0
    for n, it in enumerate(ready, 1):
        reviewed = REVIEW_DIR / f"{it['slug']}.reviewed.json"
        try:
            vi.stage2(Path(it["mp4"]), reviewed, None, None,
                      quality=args.quality, audio_index=it.get("audio_index"))
            by_slug[it["slug"]].update(stage="applied", note=f"入库于 {_now()}")
            ok += 1
        except SystemExit as e:
            by_slug[it["slug"]].update(stage="failed", note=f"apply 失败：{e}")
        except Exception as e:  # noqa: BLE001
            by_slug[it["slug"]].update(stage="failed", note=f"apply 异常：{e}")
        save_plan(plan)
        print(f"  [{ok}/{n}] {it['slug']}")
    print(f"\n入库完成 {ok}/{len(ready)} 集")


def publish_batch(args):
    plan = load_plan()
    todo = _select(plan, args.batch, args.series, status=None, stage="applied", limit=args.limit)
    if not todo:
        print("没有待发布的集（stage=applied）")
        return
    _check_space(server_free_gb(), len(todo) * 0.03, "服务器", args.force)
    print(f"串行发布 {len(todo)} 集到服务器")
    by_slug = {it["slug"]: it for it in plan}
    ok = 0
    for n, it in enumerate(todo, 1):
        reviewed = REVIEW_DIR / f"{it['slug']}.reviewed.json"
        try:
            vi.publish(reviewed)
            by_slug[it["slug"]].update(stage="published", note=f"发布 {_now()}")
            ok += 1
            if args.prune_local:   # 本地磁盘只有十几 G，发布后删本地副本（封面保留）
                local = BACKEND / "uploads" / "videos" / it["series"] / f"{it['slug']}.mp4"
                if local.is_file():
                    local.unlink()
        except Exception as e:  # noqa: BLE001
            by_slug[it["slug"]].update(stage="failed", note=f"publish 失败：{e}")
        save_plan(plan)
        print(f"  [{ok}/{n}] {it['slug']}")
    print(f"\n发布完成 {ok}/{len(todo)} 集")


# ============ status ============

def show_status(batch=None):
    plan = load_plan()
    if batch:
        plan = [it for it in plan if it["batch"] == batch]
    rows = {}
    for it in plan:
        key = (it["prio"], it["batch"])
        r = rows.setdefault(key, {"total": 0, "pending": 0, "transcribed": 0, "applied": 0,
                                  "published": 0, "failed": 0, "excluded": 0})
        r["total"] += 1
        if it["status"] in ("conflict", "duplicate", "heavy", "unresolved"):
            r["excluded"] += 1
        elif it["stage"] in r:
            r[it["stage"]] += 1
        else:
            r["pending"] += 1
    print(f"{'批次':14s}{'总数':>6s}{'待转写':>8s}{'待校对':>8s}{'已入库':>8s}{'已发布':>8s}{'失败':>6s}{'排除':>6s}")
    for (prio, name), r in sorted(rows.items()):
        print(f"{name:14s}{r['total']:>6d}{r['pending']:>8d}{r['transcribed']:>8d}"
              f"{r['applied']:>8d}{r['published']:>8d}{r['failed']:>6d}{r['excluded']:>6d}")
    tot = {k: sum(r[k] for r in rows.values()) for k in ("total", "excluded")}
    print(f"\n合计 {tot['total']} 集，其中默认排除（conflict/duplicate/heavy）{tot['excluded']} 集")
    print(f"计划文件：{PLAN_PATH}")


def main():
    ap = argparse.ArgumentParser(description="视频跟读批量生产 runner")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan", help="扫描片源生成计划 plan.json")
    p_scan.add_argument("--batch")

    p_tr = sub.add_parser("transcribe", help="并发跑阶段1：ASR+翻译+校对页")
    p_tr.add_argument("--workers", type=int, default=4, help="并发数（默认 4，受 ASR 限流影响别开太大）")
    p_tr.add_argument("--batch")
    p_tr.add_argument("--series")
    p_tr.add_argument("--limit", type=int)
    p_tr.add_argument("--dry-run", action="store_true", dest="dry_run", help="只打印命令不执行")

    p_ap = sub.add_parser("apply", help="串行跑阶段2：转码+本地入库（需先导出 reviewed.json）")
    p_ap.add_argument("--batch")
    p_ap.add_argument("--series")
    p_ap.add_argument("--limit", type=int)
    p_ap.add_argument("--quality", default=vi.DEFAULT_QUALITY, choices=sorted(vi.QUALITY_PRESETS))
    p_ap.add_argument("--force", action="store_true", help="空间不足时仍然继续")
    p_ap.add_argument("--auto-review", action="store_true", dest="auto_review",
                      help="没有 reviewed.json 时直接用 draft 生成（跳过人工校对，噪声句仍由 postprocess 清洗）")

    p_pub = sub.add_parser("publish", help="串行发布到服务器")
    p_pub.add_argument("--batch")
    p_pub.add_argument("--series")
    p_pub.add_argument("--limit", type=int)
    p_pub.add_argument("--force", action="store_true", help="服务器空间不足时仍然继续")
    p_pub.add_argument("--prune-local", action="store_true", dest="prune_local",
                       help="发布成功后删本地转码副本（本地盘只有 14G，必开）")

    p_st = sub.add_parser("status", help="查看各批次进度")
    p_st.add_argument("--batch")

    args = ap.parse_args()
    if args.cmd == "scan":
        scan(args.batch)
    elif args.cmd == "status":
        show_status(args.batch)
    elif args.cmd == "transcribe":
        transcribe(args)
    elif args.cmd == "apply":
        apply_batch(args)
    else:
        publish_batch(args)


if __name__ == "__main__":
    main()
