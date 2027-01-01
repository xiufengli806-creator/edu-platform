#!/usr/bin/env python3
"""Generate Nanjing zhongkao × junior-all scope-binding JSON from knowledge_points.

Mirrors scripts/generate_liaoyuan_scope_bindings.py junior heuristics for
cn-js-nanjing / nanjing-zhongkao-2025-2026. PH/CH hang only if subject KPs exist.
"""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "ai_learning.db"
DOCS = ROOT / "docs" / "policy-profiles"
BACKEND_POLICY = ROOT / "backend" / "data" / "policy"
DOCS_SCOPE = DOCS / "scope-bindings"
BACKEND_SCOPE = BACKEND_POLICY / "scope-bindings"
BACKEND_PROFILES = BACKEND_POLICY / "profiles"

TODAY = date.today().isoformat()
PROFILE_ID = "nanjing-zhongkao-2025-2026"

JUNIOR_LEVEL_RE = re.compile(r"^[七八九]年[上下]")
ACTIVITY_NAME_RE = re.compile(
    r"(生活\s*观察|活动\s*思考|交流\s*表达|观察\s*抽象|运动\s*想象|转化\s*表达|"
    r"数学与我们同行|综合与实践|课题学习|数学活动|"
    r"口语交际|快乐读书吧|语文园地|综合性学习|写字|书法|活动课)"
)

# profile subject_scheme id → (name_zh, knowledge_points.subject code or None)
ZHONGKAO_SCORED = [
    ("chinese", "语文", "ZH"),
    ("math", "数学", "MA"),
    ("english", "英语", "EN"),
    ("physics", "物理", "PH"),
    ("chemistry", "化学", "CH"),
    ("morality_law", "道德与法治", "PO"),
    ("history", "历史", "HI"),
    ("pe", "体育", None),
]
ZHONGKAO_GRADE_ONLY = [
    ("biology", "生物考查", "BI"),
    ("geography", "地理考查", "GE"),
    ("arts_assessment", "艺术素质测评", None),
    ("physics_chem_lab", "物理化学实验操作", None),
    ("comprehensive_eval", "综合素质评价", None),
]

# Accept alternate DB subject codes if present
ALT_SUBJECT_CODES = {
    "PH": ("PH", "PHY", "physics"),
    "CH": ("CH", "CHEM", "chemistry"),
    "PO": ("PO", "politics"),
    "HI": ("HI", "history"),
    "BI": ("BI", "biology"),
    "GE": ("GE", "geography"),
}
JUNIOR_EXTRA = ("PH", "CH", "PO", "HI", "BI", "GE")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn


def load_kps(conn: sqlite3.Connection) -> List[sqlite3.Row]:
    return list(
        conn.execute(
            "SELECT id, subject, grade, name, code, dimension, curriculum, level, unit "
            "FROM knowledge_points ORDER BY subject, grade, code, name"
        )
    )


def infer_grade(row: sqlite3.Row) -> Optional[int]:
    if row["grade"] is not None:
        return int(row["grade"])
    level = row["level"] or ""
    code = row["code"] or ""
    m = re.match(r"^([一二三四五六七八九])年", level)
    if m:
        mapping = {
            "一": 1,
            "二": 2,
            "三": 3,
            "四": 4,
            "五": 5,
            "六": 6,
            "七": 7,
            "八": 8,
            "九": 9,
        }
        return mapping[m.group(1)]
    m2 = re.search(r"-(?:J|P)-([1-9])", code)
    if m2:
        return int(m2.group(1))
    return None


def is_junior(row: sqlite3.Row) -> bool:
    g = infer_grade(row)
    if g is not None and 7 <= g <= 9:
        return True
    level = row["level"] or ""
    code = row["code"] or ""
    if JUNIOR_LEVEL_RE.match(level):
        return True
    if code.startswith("MA-J-") or code.startswith("ZH-J-"):
        return True
    if code.startswith("PH-J-") or code.startswith("CH-J-"):
        return True
    if "-JR-G" in code:
        return True
    return False


def heuristic_scope_tag(row: sqlite3.Row) -> str:
    name = row["name"] or ""
    dim = (row["dimension"] or "").strip()
    code = row["code"] or ""
    subject = row["subject"]

    if ACTIVITY_NAME_RE.search(name):
        return "in_curriculum_not_exam"
    if "口语交际" in name or code.endswith("-O01") or "-O0" in code:
        return "in_curriculum_not_exam"
    if "快乐读书吧" in name or "语文园地" in name:
        return "in_curriculum_not_exam"
    if dim in ("cross_curricular",):
        return "in_curriculum_not_exam"
    if dim == "phonics":
        return "in_curriculum_not_exam"
    if subject in ("BI", "GE"):
        return "in_curriculum_not_exam"
    if dim == "literature":
        return "in_curriculum_not_exam"
    if subject in ("MA", "ZH", "EN", "PH", "CH", "PO", "HI") or subject in JUNIOR_EXTRA:
        if subject in ("BI", "GE"):
            return "in_curriculum_not_exam"
        return "required"
    return "unknown"


def normalize_subject(subject: str) -> str:
    for canon, alts in ALT_SUBJECT_CODES.items():
        if subject in alts:
            return canon
    return subject


def make_binding(row: sqlite3.Row, *, evidence_note: str) -> Dict[str, Any]:
    code = row["code"] or row["id"][:8]
    grade = infer_grade(row)
    tag = heuristic_scope_tag(row)
    subject = normalize_subject(row["subject"])
    binding_id = f"nj-zk-all-{code}".replace(" ", "_")
    return {
        "binding_id": binding_id,
        "profile_id": PROFILE_ID,
        "knowledge_point_id": row["id"],
        "knowledge_point_code": row["code"],
        "knowledge_point_name": row["name"],
        "edition_id": None,
        "subject": subject,
        "grade": grade,
        "scope_tag": tag,
        "demand_level": "unspecified",
        "evidence_doc_ids": [PROFILE_ID],
        "evidence_note": evidence_note,
        "mapping_status": "candidate",
        "updated_at": TODAY,
    }


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def sync_copy(src: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)


def summarize(bindings: List[Dict[str, Any]]) -> Dict[str, Any]:
    by_subject: Dict[str, Counter] = defaultdict(Counter)
    for b in bindings:
        by_subject[b["subject"]][b["scope_tag"]] += 1
    return {subject: dict(tags) for subject, tags in sorted(by_subject.items())}


def subject_in_set(subject: str, codes: Tuple[str, ...]) -> bool:
    return subject in codes


def build_zhongkao(kps: Iterable[sqlite3.Row]) -> Tuple[Dict[str, Any], Dict[str, int]]:
    note = (
        "南京中考 × 初中语数英 + P3 物化道法史生地骨架；"
        "生地默认 in_curriculum_not_exam；主干 → required。mapping_status=candidate。"
    )
    bindings: List[Dict[str, Any]] = []
    seen = set()
    subject_counts: Counter = Counter()

    for row in kps:
        subj = row["subject"]
        include = False
        if subj in ("MA", "ZH") and is_junior(row):
            include = True
        elif subj == "EN":
            include = True
        elif subj in JUNIOR_EXTRA and is_junior(row):
            include = True
        if not include or row["id"] in seen:
            continue
        seen.add(row["id"])
        b = make_binding(row, evidence_note=note)
        bindings.append(b)
        subject_counts[b["subject"]] += 1

    notes = [
        "MA/ZH：grade 7–9 或 code/level 初中册次。",
        "EN：库内无 grade；纳入全部 EN（Power Up + 听力技能等），非严格初中专用，需人工分批确认。",
        f"PH/CH/PO/HI/BI/GE：P3 骨架已挂 "
        f"(PH={subject_counts.get('PH', 0)}, CH={subject_counts.get('CH', 0)}, "
        f"PO={subject_counts.get('PO', 0)}, HI={subject_counts.get('HI', 0)}, "
        f"BI={subject_counts.get('BI', 0)}, GE={subject_counts.get('GE', 0)})。",
        "体育/艺术/实验操作：仍无独立 KP，见缺口表。",
    ]

    meta = {
        "schema_version": 1,
        "scope": {
            "profile_id": PROFILE_ID,
            "label_zh": "南京中考 × 初中全科起步（语数英；物化能挂则挂）",
            "region_id": "cn-js-nanjing",
            "subjects_included": sorted(subject_counts.keys()),
            "notes": notes,
        },
        "bindings": bindings,
        "counts_by_subject_and_scope_tag": summarize(bindings),
        "total_bindings": len(bindings),
    }
    return meta, dict(subject_counts)


def write_gaps(subject_counts: Dict[str, int]) -> Path:
    lines = [
        "# 南京中考 Scope 缺口（W3）",
        "",
        "数据源：`backend/ai_learning.db` → `knowledge_points`。",
        "Profile：`nanjing-zhongkao-2025-2026`（总分 700；draft_unverified）。",
        "已挂科目按库内 KP 统计；无独立 subject 的中考计分/考查科目标为待建。",
        "",
        "## 已挂（库内有 KP）",
        "",
        "| subject | KP 绑定数 | 说明 |",
        "|---|---:|---|",
        f"| MA | {subject_counts.get('MA', 0)} | 初中 G7–9 |",
        f"| ZH | {subject_counts.get('ZH', 0)} | 初中 G7–9 |",
        f"| EN | {subject_counts.get('EN', 0)} | grade 多为 null；全量 EN 启发式纳入（含 Power Up，未必皆初中向） |",
    ]
    if subject_counts.get("PH", 0):
        lines.append(f"| PH | {subject_counts['PH']} | 初中物理节点 |")
    if subject_counts.get("CH", 0):
        lines.append(f"| CH | {subject_counts['CH']} | 初中化学节点 |")
    lines += [
        "",
        "## 中考计分科目 — 无/极少 KP",
        "",
        "| 科目 | profile subject_scheme id | 现状 |",
        "|---|---|---|",
    ]
    for sid, name_zh, code in ZHONGKAO_SCORED:
        if code and subject_counts.get(code, 0) > 0:
            lines.append(
                f"| {name_zh} | `{sid}` | 已挂 {subject_counts[code]} 条（subject=`{code}`） |"
            )
        else:
            lines.append(
                f"| {name_zh} | `{sid}` | **0 KP**（库内无独立 subject）— 待建知识点地图 |"
            )
    lines += [
        "",
        "## 等级/资格考查（不进 700 分总分）",
        "",
        "| 科目 | id | 现状 |",
        "|---|---|---|",
    ]
    for sid, name_zh, code in ZHONGKAO_GRADE_ONLY:
        n = subject_counts.get(code, 0) if code else 0
        if n:
            lines.append(
                f"| {name_zh} | `{sid}` | 已挂 {n} 条（subject=`{code}`，默认 in_curriculum_not_exam） |"
            )
        else:
            lines.append(
                f"| {name_zh} | `{sid}` | **0 KP** — 待建；挂上后建议 scope_tag=`in_curriculum_not_exam` |"
            )
    lines += [
        "",
        "## 官方件仍阻塞",
        "",
        "| 文档 | 状态 |",
        "|---|---|",
        "| 南京市 2026 高中阶段学校考试招生工作意见全文 | **待找官方件** |",
        "| 《2025/2026 南京市中考指南》全书 PDF | **待单独下载**（仅有新闻页快照） |",
        "| 英语听力口语分项分值 | 问答仅给合计 120，拆分待补 |",
        "",
        "## 已采可用来源（科目/分值已核入 Profile）",
        "",
        "- `nanjing-zhongkao-qa-2026` — https://edu.nanjing.gov.cn/njsjyj/202604/t20260427_5830812.html",
        "- `nanjing-zhongkao-policy-2025` — https://www.nanjing.gov.cn/msxx/202504/t20250422_5132956.html",
        "- `nanjing-pe-exam-2026` — https://www.nanjing.gov.cn/msxx/202511/t20251107_5684741.html",
        "",
        "## 备注",
        "",
        "- 体育为现场选项考，产品侧可后置专项 KP。",
        "- EN 需人工按学段分批：Power Up 偏小学，听力技能可服务中考听力口语。",
        "- 本档 bindings 均为 `mapping_status=candidate`。",
        "",
    ]
    DOCS_SCOPE.mkdir(parents=True, exist_ok=True)
    path = DOCS_SCOPE / "_gaps-nanjing-zhongkao.md"
    path.write_text("\n".join(lines), encoding="utf-8")
    return path


def sync_profile() -> None:
    src = DOCS / f"{PROFILE_ID}.json"
    if not src.is_file():
        raise SystemExit(f"missing profile: {src}")
    sync_copy(src, BACKEND_PROFILES / src.name)


def main() -> None:
    sync_profile()
    with connect() as conn:
        kps = load_kps(conn)

    zk, zk_counts = build_zhongkao(kps)
    name = "nanjing-zhongkao-junior-all.json"
    docs_path = DOCS_SCOPE / name
    write_json(docs_path, zk)
    sync_copy(docs_path, BACKEND_SCOPE / name)
    gaps_path = write_gaps(zk_counts)

    sys.path.insert(0, str(ROOT / "backend"))
    from app.services import policy_service as pol

    pol.clear_caches()
    resolved = pol.resolve_profile_for_grade("cn-js-nanjing", grade=8)
    loaded = pol.list_scope_bindings(profile_id=PROFILE_ID)
    report = {
        "profile_synced": PROFILE_ID,
        "scope_file": name,
        "gaps_file": str(gaps_path.relative_to(ROOT)),
        "total_bindings": zk["total_bindings"],
        "by_subject": zk_counts,
        "by_subject_scope_tag": zk["counts_by_subject_and_scope_tag"],
        "policy_service_loaded": len(loaded),
        "resolve_g8": {
            "profile_id": resolved.get("profile_id"),
            "exam_type_id": resolved.get("exam_type_id"),
            "source": resolved.get("source"),
            "status": (resolved.get("profile") or {}).get("status"),
            "total": ((resolved.get("profile") or {}).get("score_scheme") or {}).get(
                "total"
            ),
        },
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
