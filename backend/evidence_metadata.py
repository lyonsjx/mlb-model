from __future__ import annotations

from typing import Any


def evidence_metadata_payload() -> dict[str, Any]:
    return {
        "model": {
            "probability": "calibrated/blended batter hit probability from the latest production model artifacts",
            "edge": "blended hit probability minus sportsbook implied probability",
            "segment_calibration": "historical calibration slice by lineup/probability/data-quality buckets when available",
        },
        "statcast": {
            "season": "season-to-date rows before the pick game date",
            "recent": "latest recent-game rolling windows before the pick game date",
            "split": "batter/pitcher handedness split rows before the pick game date",
            "barrel_rate": "barrels divided by tracked batted balls, matching Baseball Savant Barrel%",
            "hard_hit_rate": "95+ mph batted balls divided by tracked batted balls",
        },
    }
