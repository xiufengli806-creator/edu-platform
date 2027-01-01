"""Prepare one MP3 per curated interview from the local source videos."""

import argparse
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

BACKEND = Path(__file__).resolve().parents[1]
CATALOG = BACKEND / "app/data/interview_profiles.json"
OUTPUT = BACKEND / "data/interview_audio"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Directory containing the original MP4 files")
    args = parser.parse_args()
    works = json.loads(CATALOG.read_text(encoding="utf-8"))["works"]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for work_id in works:
        source = args.source / f"{work_id}.mp4"
        target = OUTPUT / f"{work_id}.mp3"
        if target.is_file() and target.stat().st_size and target.stat().st_mtime >= source.stat().st_mtime:
            continue
        with TemporaryDirectory(dir=OUTPUT) as temp_dir:
            recording = Path(temp_dir) / target.name
            subprocess.run([
                "ffmpeg", "-nostdin", "-v", "error", "-i", str(source),
                "-map", "0:a:0", "-vn", "-ac", "1", "-ar", "24000",
                "-b:a", "48k", "-map_metadata", "-1", str(recording),
            ], check=True)
            recording.replace(target)
    print(f"{len(works)} recordings ready in {OUTPUT}")


if __name__ == "__main__":
    main()
