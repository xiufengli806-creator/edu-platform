#!/usr/bin/env python3
"""Generate Liaoyuan zhongkao / gaokao / primary scope-binding JSON from knowledge_points."""
from __future__ import annotations

import json
import re
import shutil
import sqlite3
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

PRIMARY_LEVEL_RE = re.compile(r"^[一二三四五六]年[上下]")
JUNIOR_LEVEL_RE = re.compile(r"^[七八九]年[上下]")
SENIOR_LEVEL_RE = re.compile(
    r"^(必修[一二上下]?|选必[一二]|选择性必修[上中下])"
)

ACTIVITY_NAME_RE = re.compile(
    r"(生活\s*观察|活动\s*思考|交流\s*表达|观察\s*抽象|运动\s*想象|转化\s*表达|"
    r"数学与我们同行|综合与实践|课题学习|数学活动|"
    r"口语交际|快乐读书吧|语文园地|综合性学习|写字|书法|活动课)"
)

ZHONGKAO_SCORED = [
    ("chinese", "语文", "ZH"),
    ("math", "数学", "MA"),
    ("english", "英语", "EN"),
    ("physics", "物理", "PH"),
    ("chemistry", "化学", "CH"),
    ("morality_law", "道德与法治", "PO"),
    ("history", "历史", "HI"),
    ("pe", "体育与健康", None),
]
ZHONGKAO_GRADE_ONLY = [
    ("biology", "生物学", "BI"),
    ("geography", "地理", "GE"),
]
GAOKAO_SUBJECTS = [
    ("chinese", "语文", "ZH"),
    ("math", "数学", "MA"),
    ("foreign_language", "外语", "EN"),
    ("physics", "物理", "PH"),
    ("history", "历史", "HI"),
    ("chemistry", "化学", "CH"),
    ("biology", "生物", "BI"),
    ("politics", "思想政治", "PO"),
    ("geography", "地理", "GE"),
]
JUNIOR_NEW = ("PH", "CH", "PO", "HI", "BI", "GE")
SENIOR_NEW = ("PH", "CH", "PO", "HI", "BI", "GE", "EN")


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
    # senior: map 必修/选必 loosely to 10–12
    if SENIOR_LEVEL_RE.match(level) or (code.startswith("MA-S-") or code.startswith("ZH-S-")):
        if "选" in level or "-S-S" in code or "选择性" in level:
            return 12
        if "必修二" in level or "必修下" in level or "-RD" in code or "-RL" in code:
            return 11
        return 10
    return None


def is_primary(row: sqlite3.Row) -> bool:
    g = infer_grade(row)
    if g is not None and 1 <= g <= 6:
        return True
    level = row["level"] or ""
    code = row["code"] or ""
    if PRIMARY_LEVEL_RE.match(level):
        return True
    if re.search(r"-P-[1-6]", code) or re.search(r"-ATLAS-.*-[1-6]", code):
        return True
    # EN Power Up is elementary-oriented curriculum
    if row["subject"] == "EN" and (row["curriculum"] or "").startswith("Power Up"):
        return True
    if row["subject"] == "EN" and (row["level"] or "").startswith("PU"):
        return True
    return False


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
    if re.search(r"-(JR|J)-G?[789]", code) or "-JR-G" in code:
        return True
    return False


def is_senior(row: sqlite3.Row) -> bool:
    g = infer_grade(row)
    if g is not None and 10 <= g <= 12:
        return True
    level = row["level"] or ""
    code = row["code"] or ""
    curriculum = row["curriculum"] or ""
    if SENIOR_LEVEL_RE.match(level):
        return True
    if code.startswith("MA-S-") or code.startswith("ZH-S-"):
        return True
    if "-SR-G" in code or re.search(r"-SR-G(10|11|12)", code):
        return True
    if "senior" in curriculum.lower() or "高中" in curriculum:
        return True
    return False


def heuristic_scope_tag(row: sqlite3.Row, *, stage: str) -> str:
    name = row["name"] or ""
    dim = (row["dimension"] or "").strip()
    code = row["code"] or ""
    subject = row["subject"]

    if ACTIVITY_NAME_RE.search(name):
        return "in_curriculum_not_exam"
    if "口语交际" in name or code.endswith("-O01") or "-O0" in code:
        return "in_curriculum_not_exam"
    if "快乐读书吧" in name:
        return "in_curriculum_not_exam"
    if "语文园地" in name:
        return "in_curriculum_not_exam"
    if dim in ("cross_curricular",):
        return "in_curriculum_not_exam"
    if dim == "phonics" and stage != "primary":
        # phonics mostly primary; keep as curriculum support for junior/senior
        return "in_curriculum_not_exam"
    if dim == "literature" and stage == "junior":
        return "in_curriculum_not_exam"

    # MA activity/process nodes often short spaced names in junior atlas
    if subject == "MA" and stage == "junior" and " " in name and len(name) <= 8:
        # already covered by ACTIVITY_NAME_RE mostly; leftover short activity-ish
        if not re.search(r"[数方程函几统概率不等]", name):
            return "unknown"

    # Grade-only zhongkao subjects (生地): curriculum but not scored until 市招 confirms
    if stage == "junior" and subject in ("BI", "GE"):
        return "in_curriculum_not_exam"

    if subject in ("MA", "ZH", "EN", "PH", "CH", "PO", "HI", "BI", "GE"):
        return "required"

    return "unknown"


def make_binding(
    row: sqlite3.Row,
    *,
    profile_id: str,
    prefix: str,
    stage: str,
    evidence_note: str,
) -> Dict[str, Any]:
    code = row["code"] or row["id"][:8]
    grade = infer_grade(row)
    tag = heuristic_scope_tag(row, stage=stage)
    binding_id = f"{prefix}-{code}".replace(" ", "_")
    return {
        "binding_id": binding_id,
        "profile_id": profile_id,
        "knowledge_point_id": row["id"],
        "knowledge_point_code": row["code"],
        "knowledge_point_name": row["name"],
        "edition_id": None,
        "subject": row["subject"],
        "grade": grade,
        "scope_tag": tag,
        "demand_level": "unspecified",
        "evidence_doc_ids": [profile_id],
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
    return {
        subject: dict(tags) for subject, tags in sorted(by_subject.items())
    }


def build_zhongkao(kps: Iterable[sqlite3.Row]) -> Tuple[Dict[str, Any], Dict[str, int]]:
    profile_id = "liaoyuan-zhongkao-2025-2026"
    note = (
        "启发式映射：初中语数英 + P3 物化道法史生地骨架；"
        "生地默认 in_curriculum_not_exam；活动/口语 → in_curriculum_not_exam；"
        "主干 → required。待对照考试说明后 confirmed。"
    )
    bindings: List[Dict[str, Any]] = []
    seen = set()
    subject_counts: Counter = Counter()

    for row in kps:
        include = False
        stage = "junior"
        if row["subject"] in ("MA", "ZH") and is_junior(row):
            include = True
        elif row["subject"] in JUNIOR_NEW and is_junior(row):
            include = True
        elif row["subject"] == "EN":
            # grade null: include all EN with note (junior-oriented best-effort)
            include = True
            stage = "junior"
        if not include:
            continue
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        b = make_binding(
            row,
            profile_id=profile_id,
            prefix="ly-zk-all",
            stage=stage,
            evidence_note=note,
        )
        bindings.append(b)
        subject_counts[row["subject"]] += 1

    meta = {
        "schema_version": 1,
        "scope": {
            "profile_id": profile_id,
            "label_zh": "辽源中考 × 初中全科（库内能挂尽挂）",
            "subjects_included": sorted(subject_counts.keys()),
            "notes": [
                "MA/ZH：grade 7–9 或 code/level 初中册次。",
                "EN：库内无 grade；纳入全部 EN（Power Up + 听力技能等），非严格初中专用，需人工分批确认。",
                "PH/CH/PO/HI/BI/GE：P3 课标骨架 KP（*-JR-*）；生地默认 in_curriculum_not_exam。",
                "体育：仍无独立 KP，见 _gaps-liaoyuan-zhongkao.md。",
            ],
        },
        "bindings": bindings,
        "counts_by_subject_and_scope_tag": summarize(bindings),
        "total_bindings": len(bindings),
    }
    return meta, dict(subject_counts)


def build_gaokao(kps: Iterable[sqlite3.Row]) -> Tuple[Dict[str, Any], Dict[str, int]]:
    profile_id = "liaoyuan-gaokao-2025-2026"
    note = (
        "启发式映射：高中语数主干 + P3 外语/首选再选骨架（*-SR-*）；"
        "mapping_status=candidate，待对照考试说明 confirmed。"
    )
    bindings: List[Dict[str, Any]] = []
    seen = set()
    subject_counts: Counter = Counter()

    for row in kps:
        if not is_senior(row):
            continue
        if row["subject"] not in ("MA", "ZH") and row["subject"] not in SENIOR_NEW:
            continue
        # For EN: only include senior skeleton (EN-SR-*), not Power Up elementary
        if row["subject"] == "EN" and not (row["code"] or "").startswith("EN-SR-"):
            continue
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        b = make_binding(
            row,
            profile_id=profile_id,
            prefix="ly-gk-all",
            stage="senior",
            evidence_note=note,
        )
        bindings.append(b)
        subject_counts[row["subject"]] += 1

    meta = {
        "schema_version": 1,
        "scope": {
            "profile_id": profile_id,
            "label_zh": "辽源高考 × 高中全科（库内主干）",
            "subjects_included": sorted(subject_counts.keys()),
            "notes": [
                "MA：sujiao-senior-mathematics / MA-S-* / 必修·选必 level。",
                "ZH：pep-unified-chinese 高中册 / ZH-S-* / 必修·选择性必修。",
                "EN/PH/CH/HI/BI/PO/GE：P3 高中骨架 *-SR-*。",
            ],
        },
        "bindings": bindings,
        "counts_by_subject_and_scope_tag": summarize(bindings),
        "total_bindings": len(bindings),
    }
    return meta, dict(subject_counts)


def build_primary(kps: Iterable[sqlite3.Row]) -> Tuple[Dict[str, Any], Dict[str, int]]:
    profile_id = "liaoyuan-primary-curriculum-2025-2026"
    note = (
        "W1.5 启发式映射：小学语数英课标考点（G1–6 / 一至六年级册次 / EN Power Up）；"
        "口语交际、园地、跨学科活动 → in_curriculum_not_exam；其余主干 → required。"
    )
    bindings: List[Dict[str, Any]] = []
    seen = set()
    subject_counts: Counter = Counter()

    for row in kps:
        if not is_primary(row):
            continue
        # Keep EN Power Up; for MA/ZH prefer primary grade/level and skip pure junior/senior
        if row["subject"] != "EN" and (is_junior(row) or is_senior(row)):
            g = infer_grade(row)
            level = row["level"] or ""
            if not (
                (g is not None and 1 <= g <= 6) or PRIMARY_LEVEL_RE.match(level)
            ):
                continue
        if row["id"] in seen:
            continue
        seen.add(row["id"])
        b = make_binding(
            row,
            profile_id=profile_id,
            prefix="ly-pri-all",
            stage="primary",
            evidence_note=note,
        )
        bindings.append(b)
        subject_counts[row["subject"]] += 1

    meta = {
        "schema_version": 1,
        "scope": {
            "profile_id": profile_id,
            "label_zh": "辽源小学全科课标考点",
            "subjects_included": sorted(subject_counts.keys()),
            "notes": [
                "MA/ZH：grade 1–6 或 level 一至六年级册次。",
                "EN：Power Up（PU0–PU4）及听力技能节点（grade null），按小学课标向纳入。",
                "科学/道德与法治等：库内无独立 subject，见缺口说明。",
            ],
        },
        "bindings": bindings,
        "counts_by_subject_and_scope_tag": summarize(bindings),
        "total_bindings": len(bindings),
    }
    return meta, dict(subject_counts)


def write_gaps_zhongkao(subject_counts: Dict[str, int]) -> None:
    lines = [
        "# 辽源中考 Scope 缺口（W1.3）",
        "",
        "数据源：`backend/ai_learning.db` → `knowledge_points`。",
        "已挂科目按库内 KP 统计；无独立 subject 的中考计分/考查科目标为待建。",
        "",
        "## 已挂（库内有 KP）",
        "",
        "| subject | KP 绑定数 | 说明 |",
        "|---|---:|---|",
        f"| MA | {subject_counts.get('MA', 0)} | 初中 G7–9 |",
        f"| ZH | {subject_counts.get('ZH', 0)} | 初中 G7–9 |",
        f"| EN | {subject_counts.get('EN', 0)} | grade 多为 null；全量 EN 启发式纳入（含 Power Up，未必皆初中向） |",
        f"| PH | {subject_counts.get('PH', 0)} | P3 初中物理骨架 |",
        f"| CH | {subject_counts.get('CH', 0)} | P3 初中化学骨架 |",
        f"| PO | {subject_counts.get('PO', 0)} | P3 道德与法治骨架 |",
        f"| HI | {subject_counts.get('HI', 0)} | P3 历史骨架 |",
        f"| BI | {subject_counts.get('BI', 0)} | P3 生物骨架（默认课内非考点） |",
        f"| GE | {subject_counts.get('GE', 0)} | P3 地理骨架（默认课内非考点） |",
        "",
        "## 中考计分科目覆盖",
        "",
        "| 科目 | profile subject_scheme id | 现状 |",
        "|---|---|---|",
    ]
    for sid, name_zh, code in ZHONGKAO_SCORED:
        if code and subject_counts.get(code, 0) > 0:
            lines.append(f"| {name_zh} | `{sid}` | 已挂 {subject_counts[code]} 条（subject=`{code}`） |")
        else:
            lines.append(f"| {name_zh} | `{sid}` | **0 KP**（库内无独立 subject）— 待建知识点地图 |")
    lines += [
        "",
        "## 等级/资格考查（是否进总分待市招）",
        "",
        "| 科目 | id | 现状 |",
        "|---|---|---|",
    ]
    for sid, name_zh, code in ZHONGKAO_GRADE_ONLY:
        n = subject_counts.get(code, 0) if code else 0
        if n:
            lines.append(
                f"| {name_zh} | `{sid}` | 已挂 {n} 条（subject=`{code}`，scope 默认 in_curriculum_not_exam） |"
            )
        else:
            lines.append(
                f"| {name_zh} | `{sid}` | **0 KP** — 待建；挂上后建议 scope_tag=`in_curriculum_not_exam` |"
            )
    lines += [
        "",
        "## 备注",
        "",
        "- 体育与健康多为过程性/现场考，产品侧可后置专项 KP。",
        "- EN 需人工按学段分批：Power Up 偏小学，听力技能可服务中考听力。",
        "- P3 骨架为课标向占位，细目与官方考试说明对齐后升 confirmed。",
        "",
    ]
    DOCS_SCOPE.mkdir(parents=True, exist_ok=True)
    (DOCS_SCOPE / "_gaps-liaoyuan-zhongkao.md").write_text("\n".join(lines), encoding="utf-8")


def write_gaps_gaokao(subject_counts: Dict[str, int]) -> None:
    lines = [
        "# 辽源高考 Scope 缺口（W1.4）",
        "",
        "数据源：`backend/ai_learning.db` → `knowledge_points`。",
        "高中节点判定：grade 10–12 / `MA-S-*`·`ZH-S-*` / 必修·选必 level / senior·高中 curriculum。",
        "",
        "## 已挂（库内有高中 KP）",
        "",
        "| subject | KP 绑定数 | 说明 |",
        "|---|---:|---|",
        f"| MA | {subject_counts.get('MA', 0)} | 苏教高中数学必修/选必 |",
        f"| ZH | {subject_counts.get('ZH', 0)} | 统编高中语文必修/选择性必修 |",
        f"| EN | {subject_counts.get('EN', 0)} | P3 高中英语骨架 EN-SR-* |",
        f"| PH | {subject_counts.get('PH', 0)} | P3 首选物理骨架 |",
        f"| HI | {subject_counts.get('HI', 0)} | P3 首选历史骨架 |",
        f"| CH | {subject_counts.get('CH', 0)} | P3 再选化学骨架 |",
        f"| BI | {subject_counts.get('BI', 0)} | P3 再选生物骨架 |",
        f"| PO | {subject_counts.get('PO', 0)} | P3 再选政治骨架 |",
        f"| GE | {subject_counts.get('GE', 0)} | P3 再选地理骨架 |",
        "",
        "## 3+1+2 科目覆盖",
        "",
        "| 科目 | scheme id | 角色 | 现状 |",
        "|---|---|---|---|",
    ]
    roles = {
        "chinese": "必考",
        "math": "必考",
        "foreign_language": "必考",
        "physics": "首选之一",
        "history": "首选之一",
        "chemistry": "再选",
        "biology": "再选",
        "politics": "再选",
        "geography": "再选",
    }
    for sid, name_zh, code in GAOKAO_SUBJECTS:
        role = roles.get(sid, "")
        if code and subject_counts.get(code, 0) > 0:
            lines.append(
                f"| {name_zh} | `{sid}` | {role} | 已挂 {subject_counts[code]} 条（subject=`{code}`） |"
            )
        else:
            lines.append(
                f"| {name_zh} | `{sid}` | {role} | **0 高中 KP** — 待建；EN 仅有 Power Up/听力（偏中小学），未纳入本档 |"
            )
    lines += [
        "",
        "## 备注",
        "",
        "- 本档 bindings 均为 `mapping_status=candidate`，待省考试说明终核。",
        "- 外语听力/笔试分项、首选/再选赋分细则见 Profile draft，不在本缺口表展开。",
        "",
    ]
    (DOCS_SCOPE / "_gaps-liaoyuan-gaokao.md").write_text("\n".join(lines), encoding="utf-8")


def write_primary_profile() -> Path:
    profile = {
        "profile_id": "liaoyuan-primary-curriculum-2025-2026",
        "region_id": "cn-jl-liaoyuan",
        "year_id": "2025-2026",
        "exam_type_id": "curriculum_mastery",
        "status": "draft",
        "inherits_from_profile_id": None,
        "subject_scheme": {
            "model": "compulsory_education_curriculum_2022",
            "label_zh": "义务教育课标掌握（辽源小学路径；非升学统考）",
            "scored_subjects": [
                {"id": "chinese", "name_zh": "语文", "role": "compulsory"},
                {"id": "math", "name_zh": "数学", "role": "compulsory"},
                {"id": "english", "name_zh": "英语", "role": "compulsory"},
            ],
            "also_in_curriculum": [
                {"id": "morality_law", "name_zh": "道德与法治", "notes": "库内暂无独立 KP"},
                {"id": "science", "name_zh": "科学", "notes": "库内暂无独立 KP"},
                {"id": "pe", "name_zh": "体育与健康"},
                {"id": "art", "name_zh": "艺术"},
            ],
            "notes": "依据义务教育课程方案与课程标准（2022）组织主路径；地方考查/期末以校为本，本档强调课标掌握而非中考计分。",
        },
        "score_scheme": {
            "total": None,
            "unit": "mastery",
            "notes": "非升学统考总分；用课标掌握度/形成性评价，不设录取总分。",
            "subjects": [
                {"id": "chinese", "max": None},
                {"id": "math", "max": None},
                {"id": "english", "max": None},
            ],
        },
        "schedule_notes": "随学期教学进度；无统一省级小学「升学考」日程。",
        "textbook_editions": [],
        "source_doc_ids": ["curriculum-2022-compulsory-education"],
        "source_files": [],
        "change_summary": "W1.5 首版 draft：小学语数英课标掌握档 + Scope 全科能挂尽挂。",
        "verification_status": "draft_unverified",
        "verified_by": None,
        "verified_at": None,
        "published_at": None,
        "published_by": None,
        "drafted_at": TODAY,
        "cites_national_principles": ["curriculum-2022-anchor", "proposition-by-curriculum"],
        "notes": "产品小学路径用；active 前可补地方小学质量监测口径。exam_type_id=curriculum_mastery（亦可用 grade_exam 做学段考对照）。",
    }
    path = DOCS / "liaoyuan-primary-curriculum-2025-2026.json"
    write_json(path, profile)
    sync_copy(path, BACKEND_PROFILES / path.name)
    return path


def ensure_exam_type_curriculum_mastery() -> None:
    regions_path = BACKEND_POLICY / "regions.json"
    data = json.loads(regions_path.read_text(encoding="utf-8"))
    types = data.get("exam_types") or []
    ids = {t.get("exam_type_id") for t in types}
    if "curriculum_mastery" not in ids:
        types.append(
            {"exam_type_id": "curriculum_mastery", "label_zh": "课标掌握（小学/非升学统考）"}
        )
        data["exam_types"] = types
        regions_path.write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


def main() -> None:
    ensure_exam_type_curriculum_mastery()
    write_primary_profile()

    with connect() as conn:
        kps = load_kps(conn)

    zk, zk_counts = build_zhongkao(kps)
    gk, gk_counts = build_gaokao(kps)
    pri, pri_counts = build_primary(kps)

    files = {
        "liaoyuan-zhongkao-junior-all.json": zk,
        "liaoyuan-gaokao-senior-all.json": gk,
        "liaoyuan-primary-all.json": pri,
    }
    for name, data in files.items():
        docs_path = DOCS_SCOPE / name
        write_json(docs_path, data)
        sync_copy(docs_path, BACKEND_SCOPE / name)

    write_gaps_zhongkao(zk_counts)
    write_gaps_gaokao(gk_counts)

    # Verify policy_service glob load
    import sys

    sys.path.insert(0, str(ROOT / "backend"))
    from app.services import policy_service as pol

    pol.clear_caches()
    report = {
        "zhongkao": {
            "file": "liaoyuan-zhongkao-junior-all.json",
            "total": zk["total_bindings"],
            "by_subject_scope_tag": zk["counts_by_subject_and_scope_tag"],
            "loaded": len(pol.list_scope_bindings(profile_id="liaoyuan-zhongkao-2025-2026")),
        },
        "gaokao": {
            "file": "liaoyuan-gaokao-senior-all.json",
            "total": gk["total_bindings"],
            "by_subject_scope_tag": gk["counts_by_subject_and_scope_tag"],
            "loaded": len(pol.list_scope_bindings(profile_id="liaoyuan-gaokao-2025-2026")),
        },
        "primary": {
            "file": "liaoyuan-primary-all.json",
            "total": pri["total_bindings"],
            "by_subject_scope_tag": pri["counts_by_subject_and_scope_tag"],
            "loaded": len(
                pol.list_scope_bindings(profile_id="liaoyuan-primary-curriculum-2025-2026")
            ),
            "profile_loaded": pol.get_profile("liaoyuan-primary-curriculum-2025-2026")
            is not None,
        },
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
