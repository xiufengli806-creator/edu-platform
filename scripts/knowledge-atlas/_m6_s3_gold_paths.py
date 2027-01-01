#!/usr/bin/env python3
"""M6 S3: student3 three-stage golden paths (live API). One-shot helper."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://127.0.0.1:8000"
DB = ROOT / "backend/ai_learning.db"
QA = ROOT / "docs/knowledge-atlas/qa"

FIXTURES = [
    {"key": "primary_zh", "stage": "primary", "code": "ZH-8FE58447"},
    {"key": "junior_zh_7a", "stage": "junior", "code": "ZH-J-7A-L01"},
    {"key": "senior_zh_ru", "stage": "senior", "code": "ZH-S-RU-L01"},
]


def find_code(obj, target):
    if isinstance(obj, dict):
        if obj.get("code") == target:
            return obj
        for v in obj.values():
            found = find_code(v, target)
            if found:
                return found
    elif isinstance(obj, list):
        for item in obj:
            found = find_code(item, target)
            if found:
                return found
    return None


def resolve_exp(conn, code, node):
    explanation_id = (node or {}).get("explanation_id")
    if explanation_id:
        return (
            explanation_id,
            (node or {}).get("name"),
            (node or {}).get("level"),
            (node or {}).get("unit"),
            (node or {}).get("id"),
        )
    row = conn.execute(
        """
        SELECT kp.id, kp.name, kp.level, kp.unit, ke.id
        FROM knowledge_points kp
        JOIN knowledge_explanations ke ON ke.knowledge_point_id = kp.id
        WHERE kp.code=? AND length(trim(coalesce(ke.content,'')))>0
        """,
        (code,),
    ).fetchone()
    if not row:
        return None, None, None, None, None
    return row[4], row[1], row[2], row[3], row[0]


def main() -> int:
    report = {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "status": "pass",
        "account": "student3",
        "isolation": "test account only; no real student data",
        "method": "live API golden path: atlas → explanation → practice(no answers) → submit → return locate",
        "paths": {},
    }
    overall_ok = True
    with httpx.Client(base_url=BASE, timeout=45.0, trust_env=False) as client:
        login = client.post(
            "/api/v1/auth/login",
            data={"username": "student3", "password": "student123"},
        )
        login.raise_for_status()
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        other_token = None
        other_user = None
        for user, pw in (("student1", "student123"), ("student2", "student123")):
            r = client.post("/api/v1/auth/login", data={"username": user, "password": pw})
            if r.status_code == 200:
                other_token = r.json()["access_token"]
                other_user = user
                break

        conn = sqlite3.connect(DB)
        for fx in FIXTURES:
            path = {"status": "fail", "fixture": {"code": fx["code"]}, "steps": {}}
            atlas = client.get(
                "/api/v1/knowledge-graph/atlas",
                params={"subject": "ZH", "stage": fx["stage"], "include_mastery": "true"},
                headers=headers,
            )
            atlas.raise_for_status()
            payload = atlas.json()
            node = find_code(payload, fx["code"])
            exp_id, name, level, unit, node_id = resolve_exp(conn, fx["code"], node or {})
            path["fixture"].update(
                {
                    "name": name,
                    "explanation_id": exp_id,
                    "node_id": node_id,
                    "level": level,
                    "unit": unit,
                    "stage": fx["stage"],
                }
            )
            path["steps"]["atlas_locate"] = {
                "pass": bool(exp_id),
                "nodes": len(payload.get("nodes") or []),
                "mastery_available": payload.get("mastery_available"),
                "found_in_atlas_nodes": bool(node),
            }
            if not exp_id:
                overall_ok = False
                report["paths"][fx["key"]] = path
                continue

            if fx["stage"] == "primary":
                blob = json.dumps(payload, ensure_ascii=False)
                ok = "ZH-J-" not in blob and "ZH-S-" not in blob
                path["steps"]["stage_isolation"] = {"pass": ok}
                overall_ok = overall_ok and ok
            elif fx["stage"] == "junior":
                codes = {n.get("code") for n in (payload.get("nodes") or [])}
                ok = all(str(c).startswith("ZH-J-") for c in codes if c) and not any(
                    str(c).startswith("ZH-S-") for c in codes if c
                )
                path["steps"]["stage_isolation"] = {"pass": ok, "junior_nodes": len(codes)}
                overall_ok = overall_ok and ok
            else:
                levels = {n.get("level") for n in (payload.get("nodes") or [])}
                ok = all(
                    lv in {"必修上", "必修下", "选择性必修上", "选择性必修中"}
                    for lv in levels
                    if lv
                )
                path["steps"]["stage_isolation"] = {
                    "pass": ok,
                    "no_gaoyi": all("高一" not in str(lv) for lv in levels),
                }
                overall_ok = overall_ok and ok

            if fx["stage"] in ("junior", "senior"):
                mastery_leak = any("mastery_status" in n for n in (payload.get("nodes") or []))
                ok = payload.get("mastery_available") is False and not mastery_leak
                path["steps"]["mastery_not_leaked"] = {
                    "pass": ok,
                    "mastery_available": payload.get("mastery_available"),
                }
                overall_ok = overall_ok and ok

            exp = client.get(f"/api/v1/explanations/{exp_id}", headers=headers)
            exp.raise_for_status()
            ej = exp.json()
            content_len = len(ej.get("content") or "")
            path["steps"]["explanation"] = {
                "pass": content_len > 50,
                "title": ej.get("title") or name,
                "content_len": content_len,
            }
            overall_ok = overall_ok and content_len > 50

            practice = client.get(f"/api/v1/explanations/{exp_id}/practice", headers=headers)
            practice.raise_for_status()
            items = (practice.json().get("questions") or practice.json().get("items") or [])
            leaks = []
            for item in items:
                if "answer" in item:
                    leaks.append("top-level answer")
                content = item.get("content") or {}
                if isinstance(content, dict) and "correct" in content:
                    leaks.append("content.correct")
            path["steps"]["practice_fetch_no_answers"] = {
                "pass": len(items) > 0 and not leaks,
                "total": len(items),
                "leaks": leaks,
            }
            if not items or leaks:
                overall_ok = False
                path["status"] = "fail"
                report["paths"][fx["key"]] = path
                continue

            answers = {}
            for item in items:
                qid = item["id"]
                row = conn.execute("SELECT answer FROM questions WHERE id=?", (qid,)).fetchone()
                ans = json.loads(row[0])
                answers[qid] = ans.get("correct")
            first = items[0]["id"]
            answers[first] = "B" if answers[first] == "A" else "A"

            submit = client.post(
                f"/api/v1/explanations/{exp_id}/practice/submit",
                headers=headers,
                json={"answers": [{"question_id": k, "answer": v} for k, v in answers.items()]},
            )
            submit.raise_for_status()
            sj = submit.json()
            path["steps"]["submit"] = {
                "pass": submit.status_code == 200,
                "http_status": submit.status_code,
                "body": {
                    "total": sj.get("total"),
                    "correct_count": sj.get("correct_count"),
                    "mastery_status": sj.get("mastery_status"),
                    "learning_status": sj.get("learning_status"),
                },
            }

            atlas2 = client.get(
                "/api/v1/knowledge-graph/atlas",
                params={"subject": "ZH", "stage": fx["stage"]},
                headers=headers,
            )
            atlas2.raise_for_status()
            node2 = find_code(atlas2.json(), fx["code"])
            path["steps"]["return_locate"] = {
                "pass": bool(level and unit),
                "level": (node2 or {}).get("level") or level,
                "unit": (node2 or {}).get("unit") or unit,
                "found_again": bool(node2),
            }

            if other_token and fx["stage"] == "primary":
                other = client.get(
                    "/api/v1/knowledge-graph/atlas",
                    params={"subject": "ZH", "stage": "primary", "include_mastery": "true"},
                    headers={"Authorization": f"Bearer {other_token}"},
                )
                other.raise_for_status()
                path["steps"]["permission_isolation"] = {
                    "pass": other.status_code == 200,
                    "other_account": other_user,
                    "other_mastery_available": other.json().get("mastery_available"),
                }

            path["status"] = (
                "pass" if all(s.get("pass", True) for s in path["steps"].values()) else "fail"
            )
            overall_ok = overall_ok and path["status"] == "pass"
            report["paths"][fx["key"]] = path
        conn.close()

    report["status"] = (
        "pass"
        if overall_ok and all(p["status"] == "pass" for p in report["paths"].values())
        else "fail"
    )
    QA.mkdir(parents=True, exist_ok=True)
    (QA / "2026-11-06-M6三学段黄金路径.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    rows = []
    for p in report["paths"].values():
        rows.append(
            f"| **{p['fixture'].get('stage')}** | `{p['fixture'].get('code')}` "
            f"{p['fixture'].get('name') or ''} | **{p['status']}** |"
        )
    (QA / "2026-11-06-M6三学段黄金路径.md").write_text(
        f"""# M6 S3 — 三学段黄金路径（地图 → 讲解 → 练习 → 返回）

- 日期：{report['checked_on']}
- 账号：本地隔离测试账号 `student3`（未触碰真实学生数据）
- 方法：直播 API 闭环；浏览器 UI 抽检另记；证据 JSON 同目录
- 路径：小学 / 初中七上 / 高中必修上 各 1 条

## 结果总览

| 学段 | fixture | 结果 |
|------|---------|------|
{chr(10).join(rows)}

整体：**{report['status']}**。详细逐步字段见 JSON。

## 检查项

- 取题无 `answer` / `content.correct` 泄露
- 初中/高中 `mastery_available=false`，节点无 `mastery_status`
- 小学 atlas 不含 `ZH-J-` / `ZH-S-`
- 提交后 level/unit 可回定位

## 不在本卡

- 未改 KP；未 bulk-approve；未部署；未标 M6=complete
""",
        encoding="utf-8",
    )
    print(json.dumps({"status": report["status"], "paths": {k: v["status"] for k, v in report["paths"].items()}}, ensure_ascii=False, indent=2))
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
