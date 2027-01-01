"""Search curated learning methods using student-described problems."""
import json
from functools import lru_cache
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "learning_methods.json"


@lru_cache(maxsize=1)
def _catalog():
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    spaces = {space["id"]: space for space in catalog["spaces"]}
    works = {work["id"]: work for work in catalog["works"]}
    people = {person["id"]: person for person in catalog["people"]}
    methods = []
    for method in catalog["methods"]:
        work = works[method["clip"]["work_id"]]
        methods.append({
            **method, "work": work, "space": spaces[work["space_id"]],
            "person": people[method["person_id"]],
        })
    return tuple(spaces.values()), tuple(methods), tuple(people.values())


def _matches_checkpoint_type(method: dict, checkpoint_type: str) -> bool:
    """Filter by 卡点类型; methods without applicability.checkpoint_types match all."""
    if not checkpoint_type:
        return True
    applicability = method.get("applicability") or {}
    types = applicability.get("checkpoint_types")
    if not types:
        return True
    return checkpoint_type in types


def search_learning_methods(
    q: str = "",
    *,
    space_id: str = "",
    problem_id: str = "",
    reviewed_only: bool = False,
    checkpoint_type: str = "",
):
    spaces, methods, _ = _catalog()
    terms = q.casefold().split()
    items = []
    for method in methods:
        if space_id and method["space"]["id"] != space_id:
            continue
        if problem_id and method["problem_id"] != problem_id:
            continue
        if reviewed_only and method["work"]["review_status"] != "audio_reviewed":
            continue
        if not _matches_checkpoint_type(method, checkpoint_type):
            continue
        searchable = " ".join((
            method["problem"], method["subject"], method["scenario"], method["case"],
            *method["keywords"],
        )).casefold()
        if all(term in searchable for term in terms):
            items.append(method)
    return {"spaces": spaces, "items": items}


def list_learning_method_people():
    _, methods, people = _catalog()
    return [
        {**person, "methods": [m for m in methods if m["person_id"] == person["id"]]}
        for person in people
    ]


def answer_learning_method_question(question: str, problem_id: str = ""):
    _, methods, _ = _catalog()
    if problem_id:
        matches = [m for m in methods if m["problem_id"] == problem_id]
        if matches:
            return {"status": "answered", "items": matches, "options": []}

    scores = []
    for method in methods:
        phrases = {phrase for phrase in method["question_phrases"] if phrase in question}
        # Overlapping phrases describe the same part of the question.
        score = sum(len(phrase) for phrase in phrases if not any(
            phrase != other and phrase in other for other in phrases
        ))
        if score:
            scores.append((score, method))
    if scores:
        best = max(score for score, _ in scores)
        candidates = [m for score, m in scores if score == best]
        problem_ids = {m["problem_id"] for m in candidates}
        if len(problem_ids) == 1:
            items = [m for m in methods if m["problem_id"] in problem_ids]
            return {"status": "answered", "items": items, "options": []}
    else:
        subject_matches = [m for m in methods if m["subject"] in question]
        candidates = subject_matches or methods

    options = {}
    for method in candidates:
        options.setdefault(method["problem_id"], method["problem"])
    return {
        "status": "clarify", "items": [],
        "options": [{"id": key, "label": label} for key, label in options.items()],
    }
