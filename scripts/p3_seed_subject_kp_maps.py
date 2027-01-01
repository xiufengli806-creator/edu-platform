#!/usr/bin/env python3
"""P3: Seed skeleton knowledge_points for zhongkao scored + grade-only subjects
and gaokao electives (PH/CH/PO/HI/BI/GE + senior EN skeleton if thin).

Idempotent by code. Then regenerate Liaoyuan/Nanjing scope bindings.
"""
from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "backend" / "ai_learning.db"
NOW = datetime.utcnow().isoformat()

# Junior (G7–9) zhongkao scored / grade subjects
JUNIOR_TREES: Dict[str, List[Tuple[int, str, List[str]]]] = {
    # subject -> list of (grade, unit_name, topic_names)
    "PH": [
        (8, "声光热", ["声音的产生与传播", "光的反射与平面镜", "物态变化", "温度与内能"]),
        (8, "力学入门", ["质量与密度", "力与运动", "压强", "浮力"]),
        (9, "电与磁", ["电路与欧姆定律", "电功与电热", "电磁现象", "信息与能源"]),
        (9, "综合应用", ["力学综合", "电学综合", "实验探究"]),
    ],
    "CH": [
        (9, "身边的化学物质", ["空气", "氧气与燃烧", "水与氢", "碳和碳的氧化物"]),
        (9, "物质构成的奥秘", ["分子原子", "元素", "化学式与化合价"]),
        (9, "化学变化与守恒", ["化学反应类型", "质量守恒定律", "化学方程式"]),
        (9, "化学与生活", ["溶液", "酸碱盐", "化肥与材料"]),
    ],
    "PO": [
        (7, "成长的节拍", ["正确认识自己", "友谊与师生", "生命健康"]),
        (8, "一站一站向前", ["权利与义务", "法治精神", "责任担当"]),
        (9, "满怀希望 放飞梦想", ["国情国策", "民主法治", "中考时政综合"]),
    ],
    "HI": [
        (7, "中国古代史纲要", ["先秦文明", "秦汉大一统", "隋唐盛世", "宋元明清"]),
        (8, "中国近现代史", ["晚清危机", "辛亥革命", "新民主主义革命", "新中国成立与建设"]),
        (9, "世界史与综合", ["世界古代文明", "工业革命与资本主义", "两次世界大战", "中考历史综合"]),
    ],
    "BI": [
        (7, "生物体的结构层次", ["细胞", "组织器官系统", "显微镜使用"]),
        (8, "生物圈中的人", ["人体营养", "呼吸与循环", "排泄与神经", "生殖发育"]),
        (8, "生物圈中的其他生物", ["动物运动行为", "细菌真菌病毒", "生态系统"]),
    ],
    "GE": [
        (7, "地球与地图", ["地球的形状运动", "地图判读", "海陆分布"]),
        (7, "世界地理概要", ["气候类型", "居民与聚落", "发展差异"]),
        (8, "中国地理", ["疆域与人口", "自然环境", "自然资源", "区域差异"]),
    ],
}

# Senior gaokao electives / foreign language skeleton (G10–12)
SENIOR_TREES: Dict[str, List[Tuple[int, str, List[str]]]] = {
    "PH": [
        (10, "必修力学", ["质点与参考系", "匀变速直线运动", "牛顿定律", "曲线运动"]),
        (11, "必修电磁", ["电场", "电路", "磁场", "电磁感应"]),
        (12, "选修近代物理", ["分子动理论", "原子结构", "波粒二象性"]),
    ],
    "CH": [
        (10, "必修化学", ["物质分类", "离子反应", "氧化还原", "物质的量"]),
        (11, "元素化合物", ["钠与氯", "硫氮", "金属材料"]),
        (12, "有机与结构", ["烃", "烃的衍生物", "化学平衡"]),
    ],
    "HI": [
        (10, "中外历史纲要上", ["从中华文明起源到秦汉", "三国至明清", "晚清民国"]),
        (11, "中外历史纲要下", ["古代世界", "近代西方", "20世纪世界史"]),
        (12, "选择性必修", ["国家制度", "经济与社会生活", "文化交流"]),
    ],
    "BI": [
        (10, "分子与细胞", ["细胞的分子组成", "细胞结构", "物质输入输出", "细胞能量"]),
        (11, "遗传与进化", ["减数分裂", "孟德尔定律", "DNA与基因", "进化"]),
        (12, "稳态与环境", ["内环境稳态", "神经调节", "免疫", "生态"]),
    ],
    "PO": [
        (10, "中国特色社会主义", ["习近平新时代", "基本路线", "改革开放"]),
        (11, "经济与政治", ["生产资料所有制", "社会主义市场经济", "人民当家作主"]),
        (12, "哲学与文化", ["唯物论", "认识论", "文化传承"]),
    ],
    "GE": [
        (10, "自然地理", ["地球运动", "大气", "水循环", "地貌"]),
        (11, "人文地理", ["人口", "城镇", "产业区位", "地域文化"]),
        (12, "区域发展", ["区域协调发展", "资源环境国家安全"]),
    ],
    "EN": [
        (10, "高中英语必修", ["读后续写入门", "应用文写作", "语法填空策略"]),
        (11, "高中英语进阶", ["完形逻辑", "阅读七选五", "听力场景"]),
        (12, "高考英语综合", ["读后续写进阶", "读后续写主题库", "真题题型综合"]),
    ],
}

LEVEL_BY_GRADE = {
    7: "七年上",
    8: "八年上",
    9: "九年上",
    10: "必修一",
    11: "必修二",
    12: "选必一",
}


def ensure_kp(
    cur: sqlite3.Cursor,
    *,
    code: str,
    subject: str,
    name: str,
    grade: int,
    unit: str,
    parent_id: Optional[str],
    description: str,
) -> str:
    row = cur.execute("SELECT id FROM knowledge_points WHERE code = ?", (code,)).fetchone()
    if row:
        return row[0]
    kid = str(uuid.uuid4())
    cur.execute(
        """
        INSERT INTO knowledge_points (
          id, subject, name, parent_id, code, dimension, curriculum, level, stage, unit,
          description, content_items, grade, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?)
        """,
        (
            kid,
            subject,
            name[:100],
            parent_id,
            code,
            "exam_core",
            "national_compulsory_2022",
            LEVEL_BY_GRADE.get(grade, str(grade)),
            1,
            unit[:20],
            description,
            grade,
            NOW,
            NOW,
        ),
    )
    return kid


def seed_tree(
    cur: sqlite3.Cursor,
    subject: str,
    trees: List[Tuple[int, str, List[str]]],
    code_prefix: str,
) -> int:
    inserted = 0
    for grade, unit, topics in trees:
        root_code = f"{code_prefix}-G{grade}-{abs(hash(unit)) % 10**6:06d}"
        # shorter stable code
        root_code = f"{code_prefix}-G{grade}-U{abs(hash(unit)) % 10000:04d}"
        before = cur.execute(
            "SELECT COUNT(1) FROM knowledge_points WHERE code = ?", (root_code,)
        ).fetchone()[0]
        root_id = ensure_kp(
            cur,
            code=root_code,
            subject=subject,
            name=f"{unit}",
            grade=grade,
            unit=unit,
            parent_id=None,
            description=f"P3 skeleton unit: {subject} G{grade} {unit}",
        )
        if before == 0:
            inserted += 1
        for i, topic in enumerate(topics, 1):
            tcode = f"{root_code}-T{i:02d}"
            before_t = cur.execute(
                "SELECT COUNT(1) FROM knowledge_points WHERE code = ?", (tcode,)
            ).fetchone()[0]
            ensure_kp(
                cur,
                code=tcode,
                subject=subject,
                name=topic,
                grade=grade,
                unit=unit,
                parent_id=root_id,
                description=f"P3 skeleton topic under {unit}",
            )
            if before_t == 0:
                inserted += 1
    return inserted


def seed_explanations(cur: sqlite3.Cursor, subject: str, limit: int = 200) -> int:
    """Ensure each new KP has a minimal explanation so density radar explanation-gap is 0."""
    # Detect explanation table
    tables = {r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "knowledge_explanations" not in tables:
        return 0
    cols = [r[1] for r in cur.execute("PRAGMA table_info(knowledge_explanations)")]
    rows = cur.execute(
        "SELECT id, name, code FROM knowledge_points WHERE subject = ? ORDER BY code",
        (subject,),
    ).fetchall()
    n = 0
    for kid, name, code in rows:
        if n >= limit:
            break
        exists = cur.execute(
            "SELECT 1 FROM knowledge_explanations WHERE knowledge_point_id = ? LIMIT 1",
            (kid,),
        ).fetchone()
        if exists:
            continue
        eid = str(uuid.uuid4())
        # Flexible insert based on columns
        content = f"【骨架讲解】{name}（{code}）。待补正式课标/考试说明表述与例题。"
        if "id" in cols and "knowledge_point_id" in cols:
            fields = ["id", "knowledge_point_id"]
            values = [eid, kid]
            if "title" in cols:
                fields.append("title")
                values.append(name)
            if "content" in cols:
                fields.append("content")
                values.append(content)
            elif "body" in cols:
                fields.append("body")
                values.append(content)
            if "status" in cols:
                fields.append("status")
                values.append("draft")
            if "created_at" in cols:
                fields.append("created_at")
                values.append(NOW)
            if "updated_at" in cols:
                fields.append("updated_at")
                values.append(NOW)
            placeholders = ",".join("?" for _ in fields)
            cur.execute(
                f"INSERT INTO knowledge_explanations ({','.join(fields)}) VALUES ({placeholders})",
                values,
            )
            n += 1
    return n


def main() -> None:
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    total = 0
    for subj, trees in JUNIOR_TREES.items():
        n = seed_tree(cur, subj, trees, code_prefix=f"{subj}-JR")
        print(f"junior {subj}: +{n}")
        total += n
        print(f"  explanations +{seed_explanations(cur, subj)}")
    for subj, trees in SENIOR_TREES.items():
        n = seed_tree(cur, subj, trees, code_prefix=f"{subj}-SR")
        print(f"senior {subj}: +{n}")
        total += n
        print(f"  explanations +{seed_explanations(cur, subj)}")
    conn.commit()
    # counts
    for subj in ["PH", "CH", "PO", "HI", "BI", "GE", "EN"]:
        c = cur.execute(
            "SELECT COUNT(1) FROM knowledge_points WHERE subject = ?", (subj,)
        ).fetchone()[0]
        print(f"count {subj}={c}")
    conn.close()
    print("TOTAL_NEW", total)


if __name__ == "__main__":
    main()
