"""Curated interview profiles and source recordings for the learning methods library."""

import json
from functools import lru_cache
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@lru_cache(maxsize=1)
def interview_catalog():
    data = json.loads((DATA_DIR / "interview_profiles.json").read_text(encoding="utf-8"))
    return {person["id"]: person for person in data["people"]}, data["works"]


def list_interview_profiles():
    people, _ = interview_catalog()
    return [
        {
            "id": person["id"],
            "name": person["name"],
            "summary": (person["portrait"][0]["text"] if person["portrait"] else person["entries"][0]["body"][:100]),
            "intake_status": person.get("intake_status"),
        }
        for person in people.values()
    ]


def interview_profile(profile_id: str):
    people, _ = interview_catalog()
    return people.get(profile_id)


def interview_excerpt(profile_id: str, entry_id: str, source_index: int):
    people, works = interview_catalog()
    person = people.get(profile_id)
    if person is None:
        return None
    for entry in person["entries"]:
        if entry["id"] == entry_id and 0 <= source_index < len(entry["sources"]):
            source = entry["sources"][source_index]
            work_id = source["work_id"]
            return {
                **source,
                "title": entry["title"],
                "original_url": f"https://www.douyin.com/video/{work_id}",
                "segments": [
                    segment for segment in works[work_id]["segments"]
                    if segment["start"] < source["end"] and segment["end"] > source["start"]
                ],
            }
    return None


def interview_audio(work_id: str):
    _, works = interview_catalog()
    if work_id not in works:
        return None
    path = DATA_DIR.parents[1] / "data" / "interview_audio" / f"{work_id}.mp3"
    return path if path.is_file() else None
