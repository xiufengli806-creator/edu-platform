#!/usr/bin/env python3
"""Volume body gate wrapper for senior_ru."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from m5_volume_configs import VOLUMES
from m5_volume_gate_lib import main_for

if __name__ == "__main__":
    raise SystemExit(main_for(VOLUMES["senior_ru"]))
