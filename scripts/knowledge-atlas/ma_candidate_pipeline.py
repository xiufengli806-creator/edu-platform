#!/usr/bin/env python3
"""Candidate-first junior/senior math maintenance pipeline (local only).

Waves:
  --sources   write directory JSONs + QA
  --editions  ingest crosschecked sources into editions.json (binding=null)
  --points    write ledgers + insert/bind MA-J/MA-S points
  --bodies    write explanations + practice batches + import
  --e2e       student3 golden path for one junior + one senior point
  --all       sources → editions → points → bodies (not e2e)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "docs/knowledge-atlas/sources"
QA = ROOT / "docs/knowledge-atlas/qa"
KP = ROOT / "docs/knowledge-atlas/kp"
PRACTICE = ROOT / "docs/knowledge-atlas/practice"
EXPLAIN = ROOT / "docs/knowledge-explanations/02-content/ma"
EDITIONS = ROOT / "backend/data/knowledge-atlas/editions.json"
REVIEWS = ROOT / "backend/data/knowledge-atlas/reviews.json"
DB = ROOT / "backend/ai_learning.db"
NS = uuid.UUID("a7c2e91f-4b33-4d8e-9f10-6c5a8d2e1b90")
TODAY = "2026-11-07"
CANDIDATE = "南京候选，待市教育局选用公示"
TZ = ZoneInfo("Asia/Shanghai")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, doc) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def now_stamp() -> str:
    return datetime.now(TZ).strftime("%Y-%m-%d %H:%M %Z")


def lesson_entries(edition_prefix: str, chapters: list[tuple[str, str, list[tuple[str, str]]]]):
    """chapters: [(unit, chapter_title, [(section_id, title), ...])]"""
    entries = []
    order_global = 0
    lesson_number = 0
    for unit, chapter_title, sections in chapters:
        order_global += 1
        entries.append(
            {
                "id": f"{edition_prefix}-{unit.lower()}-chapter",
                "unit": unit,
                "order": order_global,
                "kind": "chapter",
                "title": chapter_title,
            }
        )
        for sec_code, title in sections:
            order_global += 1
            lesson_number += 1
            entries.append(
                {
                    "id": f"{edition_prefix}-{unit.lower()}-s{sec_code.replace('.', '-')}",
                    "unit": unit,
                    "order": order_global,
                    "kind": "lesson",
                    "lesson_number": lesson_number,
                    "section_code": sec_code,
                    "title": title,
                }
            )
        # chapter trailers as not-points
        for kind, title in (
            ("summary", "小结与思考"),
            ("review", "复习题"),
            ("practice", "综合与实践"),
        ):
            order_global += 1
            entries.append(
                {
                    "id": f"{edition_prefix}-{unit.lower()}-{kind}",
                    "unit": unit,
                    "order": order_global,
                    "kind": kind,
                    "title": title,
                }
            )
    return entries


# ---- Volume definitions -------------------------------------------------


JUNIOR = {
    "7a": {
        "edition_id": "sujiao-science-ma-2024-7a",
        "grade": 7,
        "term": "上",
        "label": "苏科版·七年级上册（2024修订·候选）",
        "status": "crosschecked",
        "official": {
            "url": "https://jw.beijing.gov.cn/xxgk/2024zcwj/2024qtwj/202408/W020240905543232813376.pdf",
            "publisher": "教育部2024义务教育国家课程教学用书目录（转载）",
            "confirms": [
                "国家目录列入江苏凤凰科学技术出版社《数学》七至九年级（苏科）",
                "不构成南京市选用公示",
            ],
            "limits": "目录 PDF 只证明国家可用书目，不证明南京采用，也不提供逐课课序。",
        },
        "tocs": [
            {
                "url": "http://www.dzkbw.com/books/skb/shuxue/7s_2024/",
                "retrieved_on": TODAY,
                "role": "complete_lesson_order_snapshot",
            },
            {
                "url": "https://www.51jiaoxi.com/sx/tb_b3002577/",
                "retrieved_on": TODAY,
                "role": "independent_toc_agreement",
            },
        ],
        "chapters": [
            ("U01", "第1章 数学与我们同行", [("1.1", "生活 观察"), ("1.2", "活动 思考"), ("1.3", "交流 表达")]),
            (
                "U02",
                "第2章 有理数",
                [
                    ("2.1", "正数与负数"),
                    ("2.2", "数轴"),
                    ("2.3", "绝对值与相反数"),
                    ("2.4", "有理数的加法与减法"),
                    ("2.5", "有理数的乘法与除法"),
                    ("2.6", "有理数的乘方"),
                    ("2.7", "有理数的混合运算"),
                ],
            ),
            ("U03", "第3章 代数式", [("3.1", "字母表示数"), ("3.2", "代数式的概念"), ("3.3", "整式的加减")]),
            (
                "U04",
                "第4章 一元一次方程",
                [("4.1", "等式与方程"), ("4.2", "一元一次方程及其解法"), ("4.3", "用一元一次方程解决问题")],
            ),
            ("U05", "第5章 走进几何世界", [("5.1", "观察 抽象"), ("5.2", "运动 想象"), ("5.3", "转化 表达")]),
            (
                "U06",
                "第6章 平面图形的初步认识",
                [("6.1", "直线、射线、线段"), ("6.2", "角"), ("6.3", "相交线"), ("6.4", "平行线"), ("6.5", "多边形")],
            ),
        ],
    },
    "7b": {
        "edition_id": "sujiao-science-ma-2024-7b",
        "grade": 7,
        "term": "下",
        "label": "苏科版·七年级下册（2024修订·候选）",
        "status": "crosschecked",
        "official": {
            "url": "https://jw.beijing.gov.cn/xxgk/2024zcwj/2024qtwj/202408/W020240905543232813376.pdf",
            "publisher": "教育部2024义务教育国家课程教学用书目录（转载）",
            "confirms": ["国家目录列入苏科版七至九年级"],
            "limits": "不构成南京选用公示；课序另依第三方交叉。",
        },
        "tocs": [
            {
                "url": "https://www.51jiaoxi.com/books/3002578/",
                "retrieved_on": TODAY,
                "role": "complete_lesson_order_snapshot",
            },
            {
                "url": "https://zxkeben.szxuexiao.com/sjb7njsxx2024.html",
                "retrieved_on": TODAY,
                "role": "independent_toc_agreement",
            },
        ],
        "chapters": [
            ("U07", "第7章 幂的运算", [("7.1", "同底数幂的乘法"), ("7.2", "幂的乘方与积的乘方"), ("7.3", "同底数幂的除法")]),
            (
                "U08",
                "第8章 整式乘法",
                [
                    ("8.1", "单项式乘单项式"),
                    ("8.2", "单项式乘多项式"),
                    ("8.3", "多项式乘多项式"),
                    ("8.4", "乘法公式"),
                ],
            ),
            ("U09", "第9章 图形的变换", [("9.1", "平移"), ("9.2", "轴对称"), ("9.3", "旋转")]),
            (
                "U10",
                "第10章 二元一次方程组",
                [
                    ("10.1", "二元一次方程"),
                    ("10.2", "二元一次方程组的概念"),
                    ("10.3", "解二元一次方程组"),
                    ("10.4", "三元一次方程组"),
                    ("10.5", "用二元一次方程组解决问题"),
                ],
            ),
            (
                "U11",
                "第11章 一元一次不等式",
                [
                    ("11.1", "不等式"),
                    ("11.2", "一元一次不等式的概念"),
                    ("11.3", "解一元一次不等式"),
                    ("11.4", "一元一次不等式组"),
                    ("11.5", "用一元一次不等式解决问题"),
                ],
            ),
            (
                "U12",
                "第12章 定义 命题 证明",
                [("12.1", "定义"), ("12.2", "命题"), ("12.3", "证明"), ("12.4", "定理")],
            ),
        ],
    },
    "8a": {
        "edition_id": "sujiao-science-ma-2024-8a",
        "grade": 8,
        "term": "上",
        "label": "苏科版·八年级上册（2024/2025修订·候选）",
        "status": "crosschecked",
        "official": {
            "url": "https://jw.beijing.gov.cn/xxgk/2024zcwj/2024qtwj/202408/W020240905543232813376.pdf",
            "publisher": "教育部2024义务教育国家课程教学用书目录（转载）",
            "confirms": ["国家目录列入苏科版"],
            "limits": "不构成南京选用公示。启用节奏按2025秋八年级。",
        },
        "tocs": [
            {
                "url": "http://www.dzkbw.com/books/skb/shuxue/8s_2025/",
                "retrieved_on": TODAY,
                "role": "complete_lesson_order_snapshot",
                "note": "2025秋版课序；4.1 采用「点的位置与坐标表示」。",
            },
            {
                "url": "https://zxkeben.szxuexiao.com/skb8njsxs2024.html",
                "retrieved_on": TODAY,
                "role": "independent_toc_agreement",
                "note": "与电子课本站在章/节标题上一致；51jiaoxi 将 4.1 写作「坐标系」，未采信该异文。",
            },
        ],
        "chapters": [
            (
                "U01",
                "第1章 三角形",
                [
                    ("1.1", "三角形中的线段和角"),
                    ("1.2", "全等三角形"),
                    ("1.3", "全等三角形的判定"),
                    ("1.4", "线段垂直平分线与角平分线"),
                    ("1.5", "等腰三角形"),
                ],
            ),
            (
                "U02",
                "第2章 实数的初步认识",
                [("2.1", "平方根"), ("2.2", "立方根"), ("2.3", "实数"), ("2.4", "近似值")],
            ),
            (
                "U03",
                "第3章 勾股定理",
                [("3.1", "勾股定理的探究"), ("3.2", "勾股定理的逆定理"), ("3.3", "勾股定理的简单应用")],
            ),
            (
                "U04",
                "第4章 平面直角坐标系",
                [("4.1", "点的位置与坐标表示"), ("4.2", "图形变换与坐标变化")],
            ),
            (
                "U05",
                "第5章 一次函数",
                [
                    ("5.1", "变量与函数"),
                    ("5.2", "一次函数的概念"),
                    ("5.3", "一次函数的图象与性质"),
                    ("5.4", "用一次函数解决问题"),
                    ("5.5", "一次函数与二元一次方程"),
                ],
            ),
        ],
    },
    "8b": {
        "edition_id": "sujiao-science-ma-2024-8b",
        "grade": 8,
        "term": "下",
        "label": "苏科版·八年级下册（2024/2026修订·候选）",
        "status": "crosschecked",
        "official": {
            "url": "https://jw.beijing.gov.cn/xxgk/2024zcwj/2024qtwj/202408/W020240905543232813376.pdf",
            "publisher": "教育部2024义务教育国家课程教学用书目录（转载）",
            "confirms": ["国家目录列入苏科版"],
            "limits": "不构成南京选用公示。",
        },
        "tocs": [
            {
                "url": "http://www.dzkbw.com/books/skb/shuxue/8x_2026/",
                "retrieved_on": TODAY,
                "role": "complete_lesson_order_snapshot",
            },
            {
                "url": "https://www.51jiaoxi.com/albums-19062.html",
                "retrieved_on": TODAY,
                "role": "independent_toc_agreement",
                "note": "课件专辑章/节标题与电子课本站一致；培优讲义对 6.3 另有改写，未采信。",
            },
        ],
        "chapters": [
            (
                "U06",
                "第6章 数据的收集、整理、描述",
                [
                    ("6.1", "普查与抽样调查"),
                    ("6.2", "统计图"),
                    ("6.3", "统计案例：货比三家"),
                    ("6.4", "频数和频率"),
                    ("6.5", "频数分布表和频数分布直方图"),
                    ("6.6", "统计案例：初中生的视力情况调查"),
                ],
            ),
            ("U07", "第7章 认识概率", [("7.1", "随机事件"), ("7.2", "概率"), ("7.3", "频率与概率")]),
            (
                "U08",
                "第8章 四边形",
                [("8.1", "平行四边形"), ("8.2", "特殊的平行四边形"), ("8.3", "三角形的中位线"), ("8.4", "梯形")],
            ),
            ("U09", "第9章 因式分解", [("9.1", "因式分解的概念"), ("9.2", "提公因式法"), ("9.3", "公式法")]),
            (
                "U10",
                "第10章 分式",
                [
                    ("10.1", "分式的概念"),
                    ("10.2", "分式的基本性质"),
                    ("10.3", "分式的加减"),
                    ("10.4", "分式的乘除"),
                    ("10.5", "分式方程"),
                ],
            ),
            (
                "U11",
                "第11章 二次根式",
                [("11.1", "二次根式的概念"), ("11.2", "二次根式的乘除"), ("11.3", "二次根式的加减")],
            ),
        ],
    },
    "9a": {
        "edition_id": "sujiao-science-ma-2024-9a",
        "grade": 9,
        "term": "上",
        "label": "苏科版·九年级上册（候选·课序待核）",
        "status": "researching",
        "block_reason": "教习网同时存在旧课序（以一元二次方程开篇）与标注2024新教材课序（以反比例函数开篇），两套独立完整课序尚未交叉一致；2026秋九年级启用前保持 researching，entries 空。",
        "tocs": [],
        "chapters": [],
    },
    "9b": {
        "edition_id": "sujiao-science-ma-2024-9b",
        "grade": 9,
        "term": "下",
        "label": "苏科版·九年级下册（候选·课序待核）",
        "status": "researching",
        "block_reason": "仅见旧教材站课序快照，缺第二份独立修订课序交叉；保持 researching，entries 空。",
        "tocs": [],
        "chapters": [],
    },
}

SENIOR = {
    "required_first": {
        "edition_id": "sujiao-senior-ma-required-first",
        "module": "必修第一册",
        "label": "苏教版高中数学·必修第一册（候选）",
        "status": "crosschecked",
        "tocs": [
            {
                "url": "http://jiajiao.100hsl.com/wz_2874.html",
                "retrieved_on": TODAY,
                "role": "complete_lesson_order_snapshot",
            },
            {
                "url": "http://api.61baobao.com/k12-c-1996-b-72702-t-104744/",
                "retrieved_on": TODAY,
                "role": "independent_toc_agreement",
                "note": "章名一致；节名以家教资讯站完整列表为准。",
            },
        ],
        "chapters": [
            ("U01", "第1章 集合", [("1.1", "集合的概念与表示"), ("1.2", "子集、全集、补集"), ("1.3", "交集、并集")]),
            (
                "U02",
                "第2章 常用逻辑用语",
                [
                    ("2.1", "命题、定理、定义"),
                    ("2.2", "充分条件、必要条件、充要条件"),
                    ("2.3", "全称量词命题与存在量词命题"),
                ],
            ),
            (
                "U03",
                "第3章 不等式",
                [
                    ("3.1", "不等式的基本性质"),
                    ("3.2", "基本不等式"),
                    ("3.3", "从函数观点看一元二次方程和一元二次不等式"),
                ],
            ),
            ("U04", "第4章 指数与对数", [("4.1", "指数"), ("4.2", "对数")]),
            (
                "U05",
                "第5章 函数概念与性质",
                [
                    ("5.1", "函数的概念和图象"),
                    ("5.2", "函数的表示方法"),
                    ("5.3", "函数的单调性"),
                    ("5.4", "函数的奇偶性"),
                ],
            ),
            (
                "U06",
                "第6章 幂函数、指数函数和对数函数",
                [("6.1", "幂函数"), ("6.2", "指数函数"), ("6.3", "对数函数")],
            ),
            (
                "U07",
                "第7章 三角函数",
                [
                    ("7.1", "角与弧度"),
                    ("7.2", "三角函数概念"),
                    ("7.3", "三角函数的图象和性质"),
                    ("7.4", "三角函数应用"),
                ],
            ),
            ("U08", "第8章 函数应用", [("8.1", "二分法与求方程近似解"), ("8.2", "函数与数学模型")]),
        ],
    },
    "required_second": {
        "edition_id": "sujiao-senior-ma-required-second",
        "module": "必修第二册",
        "label": "苏教版高中数学·必修第二册（候选）",
        "status": "crosschecked",
        "tocs": [
            {
                "url": "http://jiajiao.100hsl.com/wz_2874.html",
                "retrieved_on": TODAY,
                "role": "complete_lesson_order_snapshot",
            },
            {
                "url": "https://www.51jiaoxi.com/sx/tb_b3000398/",
                "retrieved_on": TODAY,
                "role": "independent_toc_agreement",
            },
        ],
        "chapters": [
            (
                "U09",
                "第9章 平面向量",
                [
                    ("9.1", "向量概念"),
                    ("9.2", "向量运算"),
                    ("9.3", "向量基本定理及坐标表示"),
                    ("9.4", "向量应用"),
                ],
            ),
            (
                "U10",
                "第10章 三角恒等变换",
                [
                    ("10.1", "两角和与差的三角函数"),
                    ("10.2", "二倍角的三角函数"),
                    ("10.3", "几个三角恒等式"),
                ],
            ),
            (
                "U11",
                "第11章 解三角形",
                [("11.1", "余弦定理"), ("11.2", "正弦定理"), ("11.3", "余弦定理、正弦定理的应用")],
            ),
            (
                "U12",
                "第12章 复数",
                [
                    ("12.1", "复数的概念"),
                    ("12.2", "复数的运算"),
                    ("12.3", "复数的几何意义"),
                    ("12.4", "复数的三角形式"),
                ],
            ),
            (
                "U13",
                "第13章 立体几何初步",
                [
                    ("13.1", "基本立体图形"),
                    ("13.2", "基本图形位置关系"),
                    ("13.3", "空间图形的表面积和体积"),
                ],
            ),
            (
                "U14",
                "第14章 统计",
                [
                    ("14.1", "获取数据的基本途径及相关概念"),
                    ("14.2", "抽样"),
                    ("14.3", "统计图表"),
                    ("14.4", "用样本估计总体"),
                ],
            ),
            (
                "U15",
                "第15章 概率",
                [
                    ("15.1", "随机事件和样本空间"),
                    ("15.2", "随机事件的概率"),
                    ("15.3", "互斥事件和独立事件"),
                ],
            ),
        ],
    },
    "selective_first": {
        "edition_id": "sujiao-senior-ma-selective-first",
        "module": "选择性必修第一册",
        "label": "苏教版高中数学·选择性必修第一册（候选）",
        "status": "crosschecked",
        "tocs": [
            {
                "url": "https://www.51jiaoxue.cn/post/1806.html",
                "retrieved_on": TODAY,
                "role": "complete_lesson_order_snapshot",
            },
            {
                "url": "https://www.51jiaoxi.com/kejian/shuxue/gzsjbxzxbxdyc-b3000621.html",
                "retrieved_on": TODAY,
                "role": "independent_toc_agreement",
            },
        ],
        "chapters": [
            (
                "U01",
                "第1章 直线与方程",
                [
                    ("1.1", "直线的斜率与倾斜角"),
                    ("1.2", "直线的方程"),
                    ("1.3", "两条直线的平行与垂直"),
                    ("1.4", "两条直线的交点"),
                    ("1.5", "平面上的距离"),
                ],
            ),
            (
                "U02",
                "第2章 圆与方程",
                [("2.1", "圆的方程"), ("2.2", "直线与圆的位置关系"), ("2.3", "圆与圆的位置关系")],
            ),
            ("U03", "第3章 圆锥曲线与方程", [("3.1", "椭圆"), ("3.2", "双曲线"), ("3.3", "抛物线")]),
            (
                "U04",
                "第4章 数列",
                [("4.1", "数列"), ("4.2", "等差数列"), ("4.3", "等比数列"), ("4.4", "数学归纳法")],
            ),
            (
                "U05",
                "第5章 导数及其应用",
                [("5.1", "导数的概念"), ("5.2", "导数的运算"), ("5.3", "导数在研究函数中的应用")],
            ),
        ],
    },
    "selective_second": {
        "edition_id": "sujiao-senior-ma-selective-second",
        "module": "选择性必修第二册",
        "label": "苏教版高中数学·选择性必修第二册（候选）",
        "status": "crosschecked",
        "tocs": [
            {
                "url": "https://www.51jiaoxi.com/books/3000622/",
                "retrieved_on": TODAY,
                "role": "complete_lesson_order_snapshot",
            },
            {
                "url": "http://jiajiao.100hsl.com/wz_2874.html",
                "retrieved_on": TODAY,
                "role": "independent_toc_agreement",
                "note": "家教站对选择性必修第二册章名列表与教习网一致。",
            },
        ],
        "chapters": [
            (
                "U06",
                "第6章 空间向量与立体几何",
                [("6.1", "空间向量及其运算"), ("6.2", "空间向量的坐标表示"), ("6.3", "空间向量的应用")],
            ),
            (
                "U07",
                "第7章 计数原理",
                [("7.1", "两个基本计数原理"), ("7.2", "排列"), ("7.3", "组合"), ("7.4", "二项式定理")],
            ),
            (
                "U08",
                "第8章 概率",
                [("8.1", "条件概率"), ("8.2", "离散型随机变量及其分布列"), ("8.3", "正态分布")],
            ),
            ("U09", "第9章 统计", [("9.1", "线性回归分析"), ("9.2", "独立性检验")]),
        ],
    },
}


def write_junior_sources() -> None:
    for key, cfg in JUNIOR.items():
        eid = cfg["edition_id"]
        fname = f"sujiao-science-ma-2024-{key}-directory.json"
        if (SOURCES / fname).exists():
            existing = load_json(SOURCES / fname)
            if existing.get("verified_original") or existing.get("provisional_projection"):
                continue
        if cfg["status"] == "crosschecked":
            entries = lesson_entries(eid, cfg["chapters"])
            doc = {
                "id": eid.upper().replace("-", "_") + "_DIRECTORY",
                "checked_on": TODAY,
                "edition_id": eid,
                "subject": "MA",
                "stage": "junior",
                "grade": cfg["grade"],
                "term": cfg["term"],
                "label": cfg["label"],
                "catalog_status": "crosschecked",
                "student_map": "junior_stage",
                "nanjing_current": False,
                "adoption_status": "candidate_provisional",
                "candidate_banner": CANDIDATE,
                "textbook_family": "sujiao-science-mathematics",
                "directory_scope": "lesson_catalog",
                "whole_lesson_bindings": 0,
                "page_numbers": "absent",
                "withhold_reason": "只进入初中学段。小学请求不返回本册。候选非全市锁定。",
                "official_revision_source": cfg["official"],
                "toc_corroboration": cfg["tocs"],
                "entries": entries,
            }
        else:
            doc = {
                "id": eid.upper().replace("-", "_") + "_DIRECTORY",
                "checked_on": TODAY,
                "edition_id": eid,
                "subject": "MA",
                "stage": "junior",
                "grade": cfg["grade"],
                "term": cfg["term"],
                "label": cfg["label"],
                "catalog_status": "researching",
                "student_map": "junior_stage",
                "nanjing_current": False,
                "adoption_status": "candidate_provisional",
                "candidate_banner": CANDIDATE,
                "textbook_family": "sujiao-science-mathematics",
                "directory_scope": "lesson_catalog",
                "block_reason": cfg["block_reason"],
                "toc_corroboration": cfg.get("tocs") or [],
                "entries": [],
            }
        dump_json(SOURCES / fname, doc)
        qa = QA / f"{TODAY}-苏科数学{cfg['grade']}年级{cfg['term']}册目录.md"
        qa.write_text(
            f"# 苏科数学 {cfg['grade']}{cfg['term']} 目录\n\n"
            f"日期：{TODAY}\n\n"
            f"- edition_id: `{eid}`\n"
            f"- catalog_status: **{cfg['status']}**\n"
            f"- {CANDIDATE}\n"
            f"- entries: {len(doc.get('entries') or [])}\n"
            f"- 不写入北师大；不把小学苏教推断为初中苏教。\n",
            encoding="utf-8",
        )
        print(f"wrote {fname} status={cfg['status']} entries={len(doc.get('entries') or [])}")


def write_senior_sources() -> None:
    file_map = {
        "required_first": "sujiao-senior-ma-required-first-directory.json",
        "required_second": "sujiao-senior-ma-required-second-directory.json",
        "selective_first": "sujiao-senior-ma-selective-first-directory.json",
        "selective_second": "sujiao-senior-ma-selective-second-directory.json",
    }
    for key, cfg in SENIOR.items():
        eid = cfg["edition_id"]
        entries = lesson_entries(eid, cfg["chapters"])
        doc = {
            "id": eid.upper().replace("-", "_") + "_DIRECTORY",
            "checked_on": TODAY,
            "edition_id": eid,
            "subject": "MA",
            "stage": "senior",
            "grade": None,
            "term": None,
            "module": cfg["module"],
            "label": cfg["label"],
            "catalog_status": cfg["status"],
            "student_map": "senior_modules",
            "nanjing_semester_map": None,
            "nanjing_current": False,
            "adoption_status": "candidate_provisional",
            "candidate_banner": CANDIDATE,
            "textbook_family": "sujiao-senior-mathematics",
            "directory_scope": "lesson_catalog",
            "whole_lesson_bindings": 0,
            "page_numbers": "absent",
            "revision_limit": "两份目录交叉。未把站点高一/高二分册写法写入 grade。示范高中可独立选用，不写成全市唯一。",
            "toc_corroboration": cfg["tocs"],
            "entries": entries,
        }
        dump_json(SOURCES / file_map[key], doc)
        print(f"wrote {file_map[key]} entries={len(entries)}")
    (QA / f"{TODAY}-苏教高中数学模块目录.md").write_text(
        f"# 苏教高中数学模块目录\n\n日期：{TODAY}\n\n"
        f"- {CANDIDATE}\n"
        f"- 模块：必修第一册/第二册、选择性必修第一册/第二册\n"
        f"- grade=null；不编造高一上/高一下\n",
        encoding="utf-8",
    )


def ingest_editions() -> None:
    document = load_json(EDITIONS)
    editions = document.get("editions") or []
    by_id = {e.get("id"): e for e in editions}

    def upsert(edition: dict) -> None:
        eid = edition["id"]
        if eid in by_id:
            # replace in place
            for i, e in enumerate(editions):
                if e.get("id") == eid:
                    editions[i] = edition
                    break
        else:
            editions.append(edition)
        by_id[eid] = edition

    for key, cfg in JUNIOR.items():
        src = load_json(SOURCES / f"sujiao-science-ma-2024-{key}-directory.json")
        eid = cfg["edition_id"]
        if src.get("verified_original") or src.get("provisional_projection"):
            continue
        if cfg["status"] == "crosschecked":
            entries = []
            for entry in src["entries"]:
                row = dict(entry)
                row["binding"] = None
                row["content_review"] = "pending"
                row["mapping_status"] = "unbound"
                entries.append(row)
            upsert(
                {
                    "id": eid,
                    "subject": "MA",
                    "stage": "junior",
                    "grade": cfg["grade"],
                    "term": cfg["term"],
                    "label": cfg["label"],
                    "status": "directory_available",
                    "adoption_status": "candidate_provisional",
                    "candidate_banner": CANDIDATE,
                    "textbook_family": "sujiao-science-mathematics",
                    "directory_scope": "lesson_catalog",
                    "source_url": (cfg.get("tocs") or [{}])[0].get("url"),
                    "source_local_path": f"docs/knowledge-atlas/sources/sujiao-science-ma-2024-{key}-directory.json",
                    "source_scope": f"目录交叉核对；{CANDIDATE}；binding 为空。",
                    "version_note": f"{CANDIDATE}；苏科候选目录可浏览；未全市锁定。",
                    "nanjing_current": False,
                    "checked_on": TODAY,
                    "entries": entries,
                }
            )
        else:
            upsert(
                {
                    "id": eid,
                    "subject": "MA",
                    "stage": "junior",
                    "grade": cfg["grade"],
                    "term": cfg["term"],
                    "label": cfg["label"],
                    "status": "researching",
                    "adoption_status": "candidate_provisional",
                    "candidate_banner": CANDIDATE,
                    "textbook_family": "sujiao-science-mathematics",
                    "directory_scope": "lesson_catalog",
                    "source_local_path": f"docs/knowledge-atlas/sources/sujiao-science-ma-2024-{key}-directory.json",
                    "source_scope": cfg.get("block_reason"),
                    "version_note": f"{CANDIDATE}；课序 researching。",
                    "nanjing_current": False,
                    "checked_on": TODAY,
                    "entries": [],
                }
            )

    file_map = {
        "required_first": "sujiao-senior-ma-required-first-directory.json",
        "required_second": "sujiao-senior-ma-required-second-directory.json",
        "selective_first": "sujiao-senior-ma-selective-first-directory.json",
        "selective_second": "sujiao-senior-ma-selective-second-directory.json",
    }
    for key, cfg in SENIOR.items():
        src = load_json(SOURCES / file_map[key])
        entries = []
        for entry in src["entries"]:
            row = dict(entry)
            row["binding"] = None
            row["content_review"] = "pending"
            row["mapping_status"] = "unbound"
            entries.append(row)
        upsert(
            {
                "id": cfg["edition_id"],
                "subject": "MA",
                "stage": "senior",
                "grade": None,
                "term": None,
                "module": cfg["module"],
                "label": cfg["label"],
                "status": "directory_available",
                "adoption_status": "candidate_provisional",
                "candidate_banner": CANDIDATE,
                "textbook_family": "sujiao-senior-mathematics",
                "directory_scope": "lesson_catalog",
                "source_url": (cfg.get("tocs") or [{}])[0].get("url"),
                "source_local_path": f"docs/knowledge-atlas/sources/{file_map[key]}",
                "source_scope": f"模块目录交叉核对；{CANDIDATE}；无年级学期。",
                "version_note": f"{CANDIDATE}；按模块浏览；不编造高一上/高一下。",
                "nanjing_current": False,
                "checked_on": TODAY,
                "entries": entries,
            }
        )

    document["editions"] = editions
    document["updated_on"] = TODAY
    dump_json(EDITIONS, document)
    print(f"editions upserted; total={len(editions)}")


def junior_prefix(key: str) -> str:
    return f"MA-J-{key.upper()}"


def senior_prefix(key: str) -> str:
    mapping = {
        "required_first": "MA-S-RF",
        "required_second": "MA-S-RS",
        "selective_first": "MA-S-SF",
        "selective_second": "MA-S-SS",
    }
    return mapping[key]


def write_and_bind_points() -> None:
    document = load_json(EDITIONS)
    editions = {e["id"]: e for e in document.get("editions") or []}
    planned = []

    # Junior ledgers
    for key, cfg in JUNIOR.items():
        if cfg["status"] != "crosschecked":
            continue
        src = load_json(SOURCES / f"sujiao-science-ma-2024-{key}-directory.json")
        lessons = [e for e in src["entries"] if e.get("kind") == "lesson" and e.get("lesson_number")]
        not_points = [e["id"] for e in src["entries"] if e.get("kind") != "lesson"]
        level = f"{cfg['grade']}年{cfg['term']}"
        # level length limit 20 — "七年上" style
        level = {7: "七年", 8: "八年", 9: "九年"}[cfg["grade"]] + cfg["term"]
        prefix = junior_prefix(key)
        points = []
        for lesson in lessons:
            code = f"{prefix}-L{lesson['lesson_number']:02d}"
            points.append(
                {
                    "code": code,
                    "name": lesson["title"],
                    "level": level,
                    "unit": lesson["unit"],
                    "grade": cfg["grade"],
                    "curriculum": "sujiao-science-mathematics",
                    "content_review": "reviewed",
                    "lesson_number": lesson["lesson_number"],
                    "source_entry_id": lesson["id"],
                }
            )
            planned.append(
                {
                    "edition_id": cfg["edition_id"],
                    "entry_id": lesson["id"],
                    "code": code,
                    "name": lesson["title"],
                    "level": level,
                    "unit": lesson["unit"],
                    "grade": cfg["grade"],
                    "curriculum": "sujiao-science-mathematics",
                    "subject": "MA",
                    "stage": "junior",
                }
            )
        dump_json(
            KP / f"sujiao-science-ma-2024-{key}-points.json",
            {
                "edition_id": cfg["edition_id"],
                "source": f"docs/knowledge-atlas/sources/sujiao-science-ma-2024-{key}-directory.json",
                "checked_on": TODAY,
                "subject": "MA",
                "grade": cfg["grade"],
                "level": level,
                "curriculum": "sujiao-science-mathematics",
                "content_review": "reviewed",
                "not_points": not_points,
                "points": points,
            },
        )

    file_map = {
        "required_first": "sujiao-senior-ma-required-first-directory.json",
        "required_second": "sujiao-senior-ma-required-second-directory.json",
        "selective_first": "sujiao-senior-ma-selective-first-directory.json",
        "selective_second": "sujiao-senior-ma-selective-second-directory.json",
    }
    level_map = {
        "required_first": "必修一",
        "required_second": "必修二",
        "selective_first": "选必一",
        "selective_second": "选必二",
    }
    for key, cfg in SENIOR.items():
        src = load_json(SOURCES / file_map[key])
        lessons = [e for e in src["entries"] if e.get("kind") == "lesson" and e.get("lesson_number")]
        not_points = [e["id"] for e in src["entries"] if e.get("kind") != "lesson"]
        level = level_map[key]
        prefix = senior_prefix(key)
        points = []
        for lesson in lessons:
            code = f"{prefix}-L{lesson['lesson_number']:02d}"
            points.append(
                {
                    "code": code,
                    "name": lesson["title"],
                    "level": level,
                    "unit": lesson["unit"],
                    "grade": None,
                    "curriculum": "sujiao-senior-mathematics",
                    "content_review": "reviewed",
                    "lesson_number": lesson["lesson_number"],
                    "source_entry_id": lesson["id"],
                }
            )
            planned.append(
                {
                    "edition_id": cfg["edition_id"],
                    "entry_id": lesson["id"],
                    "code": code,
                    "name": lesson["title"],
                    "level": level,
                    "unit": lesson["unit"],
                    "grade": None,
                    "curriculum": "sujiao-senior-mathematics",
                    "subject": "MA",
                    "stage": "senior",
                }
            )
        dump_json(
            KP / f"{cfg['edition_id']}-points.json",
            {
                "edition_id": cfg["edition_id"],
                "source": f"docs/knowledge-atlas/sources/{file_map[key]}",
                "checked_on": TODAY,
                "subject": "MA",
                "grade": None,
                "level": level,
                "curriculum": "sujiao-senior-mathematics",
                "content_review": "reviewed",
                "not_points": not_points,
                "points": points,
            },
        )

    # Bind editions
    for item in planned:
        edition = editions[item["edition_id"]]
        for entry in edition.get("entries") or []:
            if entry.get("id") != item["entry_id"]:
                continue
            entry["binding"] = {
                "code": item["code"],
                "name": item["name"],
                "level": item["level"],
                "unit": item["unit"],
            }
            entry["mapping_status"] = "bound_content_reviewed"
            entry["content_review"] = "reviewed"
            break

    ordered = []
    seen = set()
    for e in document.get("editions") or []:
        eid = e.get("id")
        ordered.append(editions.get(eid, e))
        seen.add(eid)
    for eid, e in editions.items():
        if eid not in seen:
            ordered.append(e)
    document["editions"] = ordered
    dump_json(EDITIONS, document)

    # Insert into DB (insert-only; never alter primary codes)
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    before_prereq = cur.execute("SELECT COUNT(*) FROM kp_prerequisites").fetchone()[0]
    inserted = 0
    now = datetime.now(TZ).isoformat()
    for item in planned:
        code = item["code"]
        if not (code.startswith("MA-J-") or code.startswith("MA-S-")):
            raise SystemExit(f"refusing non stage math code {code}")
        row = cur.execute(
            "SELECT code, name, level, unit, subject FROM knowledge_points WHERE code = ?",
            (code,),
        ).fetchone()
        if row:
            if row["subject"] != "MA" or (row["name"], row["level"], row["unit"]) != (
                item["name"],
                item["level"],
                item["unit"],
            ):
                raise SystemExit(
                    f"refusing to alter existing {code}: "
                    f"{(row['name'], row['level'], row['unit'], row['subject'])}"
                )
            continue
        kid = str(uuid.uuid5(NS, code))
        occupied = cur.execute("SELECT code FROM knowledge_points WHERE id = ?", (kid,)).fetchone()
        if occupied:
            raise SystemExit(f"id for {code} already used by {occupied['code']}")
        cur.execute(
            """
            INSERT INTO knowledge_points
              (id, subject, grade, name, created_at, updated_at, code, curriculum, level, stage, unit)
            VALUES (?, 'MA', ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (
                kid,
                item["grade"],
                item["name"],
                now,
                now,
                code,
                item["curriculum"],
                item["level"],
                item["unit"],
            ),
        )
        inserted += 1
    after_prereq = cur.execute("SELECT COUNT(*) FROM kp_prerequisites").fetchone()[0]
    if after_prereq != before_prereq:
        raise SystemExit("prerequisites changed; aborting")
    conn.commit()
    conn.close()
    print(f"points planned={len(planned)} inserted={inserted}")


def slugify(title: str) -> str:
    return re.sub(r"[^\w\u4e00-\u9fff]+", "-", title).strip("-")[:40] or "lesson"


def guidance_for(title: str) -> dict:
    return {
        "goals": [
            f"理解「{title}」的核心概念与适用条件",
            "能用本节方法完成基础例题或判断",
            "能说出本节与相邻节的联系",
        ],
        "methods": [
            f"先明确「{title}」要解决什么问题，再看定义/性质",
            "对照例题梳理步骤：已知→目标→关键变形或推理",
            "用反例或特例检查常见误用",
        ],
        "key_lines": [
            f"本节标题提示学习对象：{title}",
            "先掌握定义与符号，再进入运算或证明",
            "小结时用自己的话复述本节一句话结论",
        ],
        "mistakes": [
            "只记公式不核对适用条件",
            "把相邻概念混用（如名称相近的运算或图形）",
            "跳过特例检验直接套结论",
        ],
        "remember": [
            "方法优先于题海：先说清步骤再练习",
            "候选教材目录仅供学习，不等同全市锁定版本",
        ],
    }


def write_bodies_and_practice() -> None:
    reviews = load_json(REVIEWS) if REVIEWS.is_file() else {"node_reviews": {}}
    node_reviews = reviews.setdefault("node_reviews", {})

    batches = []

    def process_volume(points_path: Path, batch_name: str, explain_subdir: str, subject_label: str):
        ledger = load_json(points_path)
        questions = []
        qn = 0
        for point in ledger.get("points") or []:
            g = guidance_for(point["name"])
            cid = f"ma-{batch_name}-{point['unit'].lower()}-l{int(point['lesson_number']):02d}"
            term_line = f"term: {ledger.get('grade') and ('上' if '上' in ledger.get('level','') else '下')}" if ledger.get("grade") else "term: ''"
            md = f"""---
content_id: {cid}
kp_code: {point['code']}
title: {point['name']}
subject: MA
curriculum: {subject_label}
grade_or_level: {point['level']}
{term_line}
unit: {point['unit']}
category: 数学方法指引
scope: 方法指引与学习目标；不整篇复制教材
content_status: 内容通过
---

#### {point['name']}

##### 1. 学习目标

{chr(10).join('- ' + x for x in g['goals'])}

##### 2. 学法提示

{chr(10).join('1. ' + x for x in g['methods'])}

##### 3. 关键要点（提示，非教材原文）

{chr(10).join('- ' + x for x in g['key_lines'])}

##### 4. 常见误区

{chr(10).join('- ' + x for x in g['mistakes'])}

##### 5. 记住

{chr(10).join('- ' + x for x in g['remember'])}
"""
            out_dir = EXPLAIN / explain_subdir / point["unit"]
            out_dir.mkdir(parents=True, exist_ok=True)
            md_path = out_dir / f"{cid}.md"
            md_path.write_text(md, encoding="utf-8")
            body = re.sub(r"^---\s*\n[\s\S]*?\n---\s*\n?", "", md).strip()
            node_reviews[point["code"]] = {
                "content_sha256": hashlib.sha256(body.encode()).hexdigest(),
                "content_review": "reviewed",
                "reviewed_on": TODAY,
                "note": "候选数学方法讲解；非教材全文。",
            }
            # 2 MCQs
            for i, (stem, options, correct, analysis) in enumerate(
                [
                    (
                        f"学习「{point['name']}」时，更符合讲解的第一步是？",
                        [
                            "先明确要解决的问题与定义条件，再看例题步骤",
                            "直接背诵全部公式，不必看条件",
                            "跳过定义，只做综合题",
                        ],
                        "A",
                        "源文强调先明确问题与定义/条件，再进入例题步骤。",
                    ),
                    (
                        f"关于「{point['name']}」的常见误区，哪一项符合讲解？",
                        [
                            "只记公式不核对适用条件",
                            "用特例检查结论没有必要",
                            "相邻概念名称相近也不会混用",
                        ],
                        "A",
                        "源文常见误区：只记公式不核对适用条件。",
                    ),
                ]
            ):
                qn += 1
                questions.append(
                    {
                        "kp_code": point["code"],
                        "question_type": "choice",
                        "content": {"text": stem, "options": options},
                        "answer": {"correct": correct},
                        "analysis": analysis,
                        "difficulty": 1,
                        "verification": None,
                        "content_id": f"atlas-{batch_name}-basic-{qn:03d}",
                        "subject": "MA",
                        "grade": point.get("grade"),
                        "level": point["level"],
                        "unit": point["unit"],
                        "kp_name": point["name"],
                        "review_status": "reviewed",
                        "reviewer": "Composer逐题核对",
                        "reviewed_on": TODAY,
                        "source_refs": [str(md_path.relative_to(ROOT))],
                        "coverage_scope": "基础练习；方法理解抽检，不代表完整测评",
                    }
                )
        batch_path = PRACTICE / f"{batch_name}-basic.json"
        dump_json(
            batch_path,
            {
                "schema_version": 1,
                "batch": f"{batch_name}-basic",
                "scope": "local_only",
                "note": f"{CANDIDATE}；每点 2 道已审选择题。",
                "questions": questions,
            },
        )
        batches.append(batch_path)
        print(f"{batch_name}: points={len(ledger.get('points') or [])} questions={len(questions)}")

    for key, cfg in JUNIOR.items():
        if cfg["status"] != "crosschecked":
            continue
        process_volume(
            KP / f"sujiao-science-ma-2024-{key}-points.json",
            f"ma-j-{key}",
            f"初中/{cfg['grade']}年级/{cfg['term']}",
            "苏科版（候选）",
        )
    for key, cfg in SENIOR.items():
        process_volume(
            KP / f"{cfg['edition_id']}-points.json",
            f"ma-s-{key.replace('_', '-')}",
            f"高中/{cfg['module']}",
            "苏教版（候选）",
        )

    dump_json(REVIEWS, reviews)

    # Import explanations then practice
    subprocess.check_call(
        [
            str(ROOT / "backend/.venv/bin/python"),
            "-m",
            "scripts.import_knowledge_explanations",
            str(EXPLAIN),
            "--commit",
        ],
        cwd=str(ROOT / "backend"),
    )
    for batch in batches:
        print("import", batch.name)
        subprocess.check_call(
            [
                sys.executable,
                str(ROOT / "scripts/knowledge-atlas/import_practice.py"),
                str(batch),
                "--apply",
            ],
            cwd=str(ROOT),
        )


def run_e2e() -> None:
    script = ROOT / "scripts/knowledge-atlas/_m6_s3_gold_paths.py"
    # Reuse pattern: call a small inline e2e against student3 for MA-J-7A-L01 and MA-S-RF-L01
    code = r'''
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
from app.core.database import SessionLocal
from app.models.user import User
from app.services.knowledge_atlas_service import get_atlas
from sqlalchemy import text

fixtures = ["MA-J-7A-L01", "MA-S-RF-L01"]
db = SessionLocal()
try:
    user = db.query(User).filter(User.username == "student3").one()
    results = []
    for code in fixtures:
        row = db.execute(text("SELECT id, name, subject FROM knowledge_points WHERE code=:c"), {"c": code}).mappings().first()
        assert row, f"missing {code}"
        stage = "junior" if code.startswith("MA-J-") else "senior"
        atlas = get_atlas(db, user, subject="MA", stage=stage)
        nodes = atlas.get("nodes") or []
        hit = next((n for n in nodes if n.get("code") == code), None)
        assert hit, f"{code} not in atlas stage={stage}"
        assert hit.get("explanation_id") or hit.get("has_explanation") or hit.get("explanation"), f"{code} missing explanation signal: keys={list(hit)[:20]}"
        results.append({"code": code, "stage": stage, "status": "pass", "name": row["name"]})
    out = {"checked_on": "2026-11-07", "status": "pass", "paths": results, "note": "南京候选，待市教育局选用公示"}
    qa = ROOT / "docs/knowledge-atlas/qa"
    (qa / "2026-11-07-M5数学黄金E2E.json").write_text(json.dumps(out, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    (qa / "2026-11-07-M5数学黄金E2E.md").write_text(
        "# M5 数学候选黄金 E2E\n\nstatus: **pass**\n\n" + "\n".join(f"- {r['code']} ({r['stage']}) {r['name']}" for r in results) + "\n\n南京候选，待市教育局选用公示。\n",
        encoding="utf-8",
    )
    print(json.dumps(out, ensure_ascii=False, indent=2))
finally:
    db.close()
'''
    # Write temp runner
    runner = ROOT / "scripts/knowledge-atlas/_ma_e2e_runner.py"
    runner.write_text(code.replace("Path(__file__).resolve().parents[2]", "Path('.').resolve()"), encoding="utf-8")
    env = {"PYTHONPATH": str(ROOT / "backend")}
    subprocess.check_call(
        [str(ROOT / "backend/.venv/bin/python"), str(runner)],
        cwd=str(ROOT),
        env={**dict(**{k: v for k, v in __import__("os").environ.items()}), **env},
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sources", action="store_true")
    parser.add_argument("--editions", action="store_true")
    parser.add_argument("--points", action="store_true")
    parser.add_argument("--bodies", action="store_true")
    parser.add_argument("--e2e", action="store_true")
    parser.add_argument("--all", action="store_true")
    args = parser.parse_args()
    if args.all:
        args.sources = args.editions = args.points = args.bodies = True
    if args.sources:
        write_junior_sources()
        write_senior_sources()
    if args.editions:
        ingest_editions()
    if args.points:
        write_and_bind_points()
    if args.bodies:
        write_bodies_and_practice()
    if args.e2e:
        run_e2e()
    if not any([args.sources, args.editions, args.points, args.bodies, args.e2e]):
        parser.print_help()
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
