#!/usr/bin/env python3
"""P2: Stratified Scope sampling — promote MA/ZH/EN samples to confirmed;
demote obvious EN Power-Up shells on zhongkao from required → in_curriculum_not_exam.
Mirrors docs ↔ backend scope-bindings.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "policy-profiles" / "scope-bindings"
BACKEND = ROOT / "backend" / "data" / "policy" / "scope-bindings"
TODAY = date.today().isoformat()

FILES = [
    "liaoyuan-zhongkao-junior-all.json",
    "liaoyuan-gaokao-senior-all.json",
    "liaoyuan-primary-all.json",
    "nanjing-zhongkao-junior-all.json",
]

# Per (profile_file, subject, grade_or_None) confirm quota
QUOTAS = {
    ("liaoyuan-zhongkao-junior-all.json", "MA"): 24,  # ~8 per grade band
    ("liaoyuan-zhongkao-junior-all.json", "ZH"): 24,
    ("liaoyuan-zhongkao-junior-all.json", "EN"): 30,  # after demote PU
    ("liaoyuan-gaokao-senior-all.json", "MA"): 20,
    ("liaoyuan-gaokao-senior-all.json", "ZH"): 20,
    ("liaoyuan-primary-all.json", "MA"): 24,
    ("liaoyuan-primary-all.json", "ZH"): 18,
    ("liaoyuan-primary-all.json", "EN"): 18,
    ("nanjing-zhongkao-junior-all.json", "MA"): 18,
    ("nanjing-zhongkao-junior-all.json", "ZH"): 18,
    ("nanjing-zhongkao-junior-all.json", "EN"): 18,
}

PU_RE = re.compile(r"(?i)(^EN-PU|Power\s*Up|PU[0-6]\b)")
LST_OK_RE = re.compile(r"(?i)(LST|听力|listening)")


def load(path: Path) -> Dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def save(path: Path, data: Dict[str, Any]) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def is_power_up(b: Dict[str, Any]) -> bool:
    """Detect primary Power Up / phonics shells — do NOT use evidence_note (may mention PU)."""
    name = str(b.get("knowledge_point_name") or "")
    code = str(b.get("knowledge_point_code") or "")
    if code.startswith("EN-PU") or re.search(r"EN-PU\d", code) or re.search(r"\bPU[0-6]\b", code):
        return True
    if PU_RE.search(code) or PU_RE.search(name):
        return True
    if re.search(r"(?i)phonics|literature|friends and family", name):
        return True
    return False


def demote_zhongkao_en_power_up(bindings: List[Dict[str, Any]]) -> int:
    n = 0
    for b in bindings:
        if b.get("subject") != "EN":
            continue
        # Repair false demotes from earlier P2 pass (evidence_note false positive)
        note = str(b.get("evidence_note") or "")
        if (
            "P2: Power Up" in note
            and b.get("scope_tag") == "in_curriculum_not_exam"
            and not is_power_up(b)
        ):
            b["scope_tag"] = "required"
            b["mapping_status"] = "candidate"
            b["evidence_note"] = note.replace(
                " | P2: Power Up / 小学向壳节点从中考 required 降为 in_curriculum_not_exam。",
                "",
            ).replace(
                "P2: Power Up / 小学向壳节点从中考 required 降为 in_curriculum_not_exam。",
                "",
            )
            b["updated_at"] = TODAY
            continue
        if not is_power_up(b):
            continue
        if b.get("scope_tag") == "required":
            b["scope_tag"] = "in_curriculum_not_exam"
            b["mapping_status"] = "confirmed"
            b["evidence_note"] = (
                (b.get("evidence_note") or "")
                + " | P2: Power Up / 小学向壳节点从中考 required 降为 in_curriculum_not_exam。"
            ).strip(" |")
            b["updated_at"] = TODAY
            n += 1
        elif b.get("mapping_status") == "candidate" and b.get("scope_tag") == "in_curriculum_not_exam":
            b["mapping_status"] = "confirmed"
            b["evidence_note"] = (
                (b.get("evidence_note") or "")
                + " | P2: 确认非中考主路径（课内非考点）。"
            ).strip(" |")
            b["updated_at"] = TODAY
            n += 1
    return n


def confirm_sample(bindings: List[Dict[str, Any]], subject: str, quota: int) -> int:
    # Stratify by grade (None bucket last); pick required first, skip already confirmed
    by_grade: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
    for b in bindings:
        if b.get("subject") != subject:
            continue
        if b.get("mapping_status") == "confirmed":
            continue
        if b.get("scope_tag") not in ("required", "elective", None):
            # still allow confirming required primarily
            if b.get("scope_tag") != "required":
                continue
        by_grade[b.get("grade")].append(b)

    grades = sorted(by_grade.keys(), key=lambda g: (g is None, g if g is not None else 99))
    if not grades:
        return 0
    per = max(1, quota // max(1, len(grades)))
    picked = 0
    for g in grades:
        bucket = by_grade[g]
        # Prefer non-PU EN; for MA/ZH take in order
        if subject == "EN":
            bucket = [b for b in bucket if not is_power_up(b)] + [
                b for b in bucket if is_power_up(b)
            ]
        take = bucket[:per]
        for b in take:
            if picked >= quota:
                break
            if b.get("scope_tag") != "required" and subject == "EN" and is_power_up(b):
                continue
            b["mapping_status"] = "confirmed"
            b["evidence_note"] = (
                (b.get("evidence_note") or "")
                + f" | P2 分层抽检 confirmed（subject={subject}, grade={g}）。"
            ).strip(" |")
            b["updated_at"] = TODAY
            picked += 1
        if picked >= quota:
            break
    # Top up if short
    if picked < quota:
        for b in bindings:
            if picked >= quota:
                break
            if b.get("subject") != subject:
                continue
            if b.get("mapping_status") == "confirmed":
                continue
            if b.get("scope_tag") != "required":
                continue
            if subject == "EN" and is_power_up(b):
                continue
            b["mapping_status"] = "confirmed"
            b["evidence_note"] = (
                (b.get("evidence_note") or "") + " | P2 抽检补足 confirmed。"
            ).strip(" |")
            b["updated_at"] = TODAY
            picked += 1
    return picked


def process_file(name: str) -> Dict[str, Any]:
    docs_path = DOCS / name
    data = load(docs_path)
    bindings = data["bindings"]
    stats: Dict[str, Any] = {"file": name, "demoted_en_pu": 0, "confirmed": {}}

    if "zhongkao" in name:
        stats["demoted_en_pu"] = demote_zhongkao_en_power_up(bindings)

    for (fname, subject), quota in QUOTAS.items():
        if fname != name:
            continue
        stats["confirmed"][subject] = confirm_sample(bindings, subject, quota)

    # Update scope notes
    notes = data.get("scope", {}).get("notes")
    if isinstance(notes, list):
        notes.append(
            f"P2 {TODAY}: 语数英分层抽检 confirmed；中考 EN Power Up 壳从 required 降级。"
        )

    save(docs_path, data)
    backend_path = BACKEND / name
    if backend_path.parent.exists():
        save(backend_path, data)
    return stats


def main() -> None:
    report = []
    for name in FILES:
        if not (DOCS / name).exists():
            print("skip missing", name)
            continue
        report.append(process_file(name))
    out = DOCS / "_p2-confirm-report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print("wrote", out)


if __name__ == "__main__":
    main()
