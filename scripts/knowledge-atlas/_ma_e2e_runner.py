#!/usr/bin/env python3
"""student3 golden path for one junior + one senior math candidate point."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://127.0.0.1:8000"
FIXTURES = [
    {"code": "MA-J-7A-L01", "stage": "junior", "subject": "MA"},
    {"code": "MA-S-RF-L01", "stage": "senior", "subject": "MA"},
]
QA = ROOT / "docs/knowledge-atlas/qa"
CANDIDATE = "南京候选，待市教育局选用公示"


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


def run_one(client: httpx.Client, headers: dict, fixture: dict) -> dict:
    code = fixture["code"]
    stage = fixture["stage"]
    atlas = client.get(
        "/api/v1/knowledge-graph/atlas",
        params={"subject": "MA", "stage": stage},
        headers=headers,
    )
    atlas.raise_for_status()
    payload = atlas.json()
    profile = payload.get("curriculum_profile") or {}
    note = str(profile.get("note") or "")
    banner = str(profile.get("candidate_banner") or "")
    if CANDIDATE not in note and CANDIDATE not in banner and profile.get("status") != "candidate_provisional":
        raise SystemExit(f"{stage} curriculum_profile missing candidate mark: {profile}")

    # Primary request must not include grade>=7
    if stage == "junior":
        primary = client.get(
            "/api/v1/knowledge-graph/atlas",
            params={"subject": "MA", "stage": "primary"},
            headers=headers,
        )
        primary.raise_for_status()
        ped = primary.json().get("editions") or []
        for ed in ped:
            g = ed.get("grade")
            if isinstance(g, int) and g >= 7:
                raise SystemExit(f"primary atlas leaked grade>={g} edition {ed.get('id')}")

    node = find_code(payload, code)
    conn = sqlite3.connect(ROOT / "backend/ai_learning.db")
    row = conn.execute(
        "SELECT id, name, level, unit FROM knowledge_points WHERE code=?",
        (code,),
    ).fetchone()
    exp = conn.execute(
        "SELECT id, title, content FROM knowledge_explanations WHERE knowledge_point_id=?",
        (row[0],),
    ).fetchone()
    if not exp:
        raise SystemExit(f"{code} missing explanation")
    explanation_id = exp[0]
    content_len = len(exp[2] or "")

    practice = client.get(
        f"/api/v1/explanations/{explanation_id}/practice",
        headers=headers,
    )
    practice.raise_for_status()
    items = practice.json().get("questions") or practice.json().get("items") or []
    if len(items) < 1:
        raise SystemExit(f"{code} practice empty")
    leaks = []
    answers = {}
    for item in items:
        if "answer" in item:
            leaks.append("top-level answer")
        content = item.get("content") or {}
        if isinstance(content, dict) and "correct" in content:
            leaks.append("content.correct")
        qid = item["id"]
        ans = json.loads(
            conn.execute("SELECT answer FROM questions WHERE id=?", (qid,)).fetchone()[0]
        )
        answers[qid] = ans.get("correct")
    conn.close()
    if leaks:
        raise SystemExit(f"{code} answer leak: {leaks}")

    # Flip first answer wrong for mastery signal, submit full batch
    payload_answers = []
    for item in items:
        qid = item["id"]
        correct = answers[qid]
        chosen = ("B" if correct == "A" else "A") if qid == items[0]["id"] else correct
        payload_answers.append({"question_id": qid, "answer": chosen})
    submit = client.post(
        f"/api/v1/explanations/{explanation_id}/practice/submit",
        headers=headers,
        json={"answers": payload_answers},
    )
    submit.raise_for_status()
    sj = submit.json()

    return {
        "code": code,
        "stage": stage,
        "name": row[1],
        "explanation_id": explanation_id,
        "content_len": content_len,
        "practice_items": len(items),
        "answer_leak": False,
        "submit_status": submit.status_code,
        "submit_body": {
            "total": sj.get("total"),
            "correct_count": sj.get("correct_count"),
            "mastery_status": sj.get("mastery_status"),
        },
        "atlas_hit": bool(node),
        "candidate_note_ok": True,
        "status": "pass",
    }


def main() -> int:
    results = []
    with httpx.Client(base_url=BASE, timeout=40.0) as client:
        login = client.post(
            "/api/v1/auth/login",
            data={"username": "student3", "password": "student123"},
        )
        login.raise_for_status()
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        for fixture in FIXTURES:
            results.append(run_one(client, headers, fixture))

    out = {
        "checked_on": datetime.now(ZoneInfo("Asia/Shanghai")).strftime("%Y-%m-%d %H:%M %Z"),
        "status": "pass",
        "candidate_banner": CANDIDATE,
        "paths": results,
        "note": "Candidate-first math; not city-locked adoption.",
    }
    QA.mkdir(parents=True, exist_ok=True)
    (QA / "2026-11-07-M5数学黄金E2E.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    lines = [
        "# M5 数学候选黄金 E2E",
        "",
        f"日期：{out['checked_on']}",
        "",
        f"status: **{out['status']}**",
        "",
        f"- {CANDIDATE}",
        "- student3：初中一节 + 高中一节（地图→讲解→取题无答案泄漏→提交）",
        "",
    ]
    for r in results:
        lines.append(
            f"- {r['code']} ({r['stage']}) {r['name']} · practice={r['practice_items']} · submit={r['submit_status']}"
        )
    lines.append("")
    (QA / "2026-11-07-M5数学黄金E2E.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
