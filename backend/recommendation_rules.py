from __future__ import annotations

import math
from typing import Any

from backend.project_paths import (
    DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY,
    DEFAULT_MIN_EDGE,
    DEFAULT_MIN_RECOMMENDED_PROBABILITY,
)


DEFAULT_DASHBOARD_PREFERENCES = {
    "preferred_sportsbooks": [],
    "hide_unpreferred_books": False,
    "strategy_mode": "balanced",
    "min_edge_pct": DEFAULT_MIN_EDGE,
    "min_probability_pct": DEFAULT_MIN_RECOMMENDED_PROBABILITY,
    "max_implied_probability_pct": DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY,
    "min_american_odds": None,
}

STRATEGY_PROFILES = {
    "balanced": {
        "label": "Balanced",
        "description": "Walk-forward default with calibrated edge, a modest edge cut, and a cap on heavy chalk.",
        "min_edge_pct": DEFAULT_MIN_EDGE,
        "min_probability_pct": DEFAULT_MIN_RECOMMENDED_PROBABILITY,
        "max_implied_probability_pct": DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY,
        "min_american_odds": None,
    },
    "selective": {
        "label": "Selective",
        "description": "Fewer picks by requiring stronger calibrated edge, higher probability, and cleaner pricing.",
        "min_edge_pct": 3.0,
        "min_probability_pct": 62.0,
        "max_implied_probability_pct": DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY,
        "min_american_odds": None,
    },
    "aggressive": {
        "label": "Aggressive",
        "description": "More volume from any positive tuned edge, with lineup and data-quality gates still active.",
        "min_edge_pct": 1.0,
        "min_probability_pct": 50.0,
        "max_implied_probability_pct": 65.0,
        "min_american_odds": -200,
    },
    "custom": {
        "label": "Custom",
        "description": "Use the manually configured thresholds.",
        "min_edge_pct": DEFAULT_MIN_EDGE,
        "min_probability_pct": DEFAULT_MIN_RECOMMENDED_PROBABILITY,
        "max_implied_probability_pct": DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY,
        "min_american_odds": None,
    },
}

LINEUP_SLOT_7_MIN_EDGE = 3.0
LINEUP_SLOT_7_MIN_PROBABILITY = 60.0
LINEUP_SLOT_8_9_MIN_EDGE = 4.0
LINEUP_SLOT_8_9_MIN_PROBABILITY = 60.0
HIGH_CONFIDENCE_PROBABILITY_PCT = 70.0
HIGH_CONFIDENCE_MIN_EDGE_PCT = 3.0
EXTREME_CONFIDENCE_PROBABILITY_PCT = 75.0
EXTREME_CONFIDENCE_MIN_EDGE_PCT = 6.0
HIGH_EDGE_MIN_PROBABILITY_PCT = 52.0
HIGH_EDGE_THRESHOLD_PCT = 6.0
WATCHLIST_EDGE_RELAXATION_PCT = 0.25
WATCHLIST_MIN_EDGE_FLOOR_PCT = 0.50
WATCHLIST_STAKE_MULTIPLIER = 0.50
RADAR_STAKE_MULTIPLIER = 0.25
PORTFOLIO_MAX_OFFICIAL_PER_TEAM_GAME = 3
PORTFOLIO_MAX_OFFICIAL_PER_GAME = 5
PORTFOLIO_THIRD_TEAM_GAME_STAKE_MULTIPLIER = 0.75


def _clean_optional_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(numeric) or math.isinf(numeric):
        return None
    return numeric


def normalize_strategy_mode(value: Any) -> str:
    mode = str(value or "balanced").strip().lower()
    return mode if mode in STRATEGY_PROFILES else "balanced"


def normalize_bet_strategy_mode(value: Any) -> str:
    text_value = str(value or "").strip().lower()
    if not text_value or text_value == "nan":
        return "untracked"
    normalized_value = text_value.replace(" ", "_").replace("-", "_")
    if normalized_value in {*STRATEGY_PROFILES.keys(), "manual", "watchlist", "untracked"}:
        return normalized_value
    return normalized_value


def apply_strategy_profile_defaults(preferences: dict[str, Any]) -> dict[str, Any]:
    normalized = preferences.copy()
    mode = normalize_strategy_mode(normalized.get("strategy_mode"))
    normalized["strategy_mode"] = mode

    if mode != "custom":
        profile = STRATEGY_PROFILES[mode]
        normalized["min_edge_pct"] = profile["min_edge_pct"]
        normalized["min_probability_pct"] = profile["min_probability_pct"]
        normalized["max_implied_probability_pct"] = profile["max_implied_probability_pct"]
        normalized["min_american_odds"] = profile["min_american_odds"]

    return normalized


def strategy_thresholds(preferences: dict[str, Any] | None = None) -> dict[str, Any]:
    normalized = apply_strategy_profile_defaults({**DEFAULT_DASHBOARD_PREFERENCES, **(preferences or {})})
    return {
        "strategy_mode": normalize_strategy_mode(normalized.get("strategy_mode")),
        "min_edge_pct": float(normalized.get("min_edge_pct") or 0),
        "min_probability_pct": float(normalized.get("min_probability_pct") or 0),
        "max_implied_probability_pct": _clean_optional_float(normalized.get("max_implied_probability_pct")),
        "min_american_odds": _clean_optional_float(normalized.get("min_american_odds")),
    }


def overconfidence_block_reason(edge_pct: Any, probability_pct: Any) -> str | None:
    edge = _clean_optional_float(edge_pct)
    probability = _clean_optional_float(probability_pct)
    if edge is None or probability is None:
        return None

    if probability >= EXTREME_CONFIDENCE_PROBABILITY_PCT and edge < EXTREME_CONFIDENCE_MIN_EDGE_PCT:
        return (
            f"{EXTREME_CONFIDENCE_PROBABILITY_PCT:.0f}%+ probability needs "
            f"{EXTREME_CONFIDENCE_MIN_EDGE_PCT:.1f}%+ calibrated edge"
        )
    if probability >= HIGH_CONFIDENCE_PROBABILITY_PCT and edge < HIGH_CONFIDENCE_MIN_EDGE_PCT:
        return (
            f"{HIGH_CONFIDENCE_PROBABILITY_PCT:.0f}%+ probability needs "
            f"{HIGH_CONFIDENCE_MIN_EDGE_PCT:.1f}%+ calibrated edge"
        )
    if edge >= HIGH_EDGE_THRESHOLD_PCT and probability < HIGH_EDGE_MIN_PROBABILITY_PCT:
        return (
            f"{HIGH_EDGE_THRESHOLD_PCT:.1f}%+ edge still needs "
            f"{HIGH_EDGE_MIN_PROBABILITY_PCT:.0f}%+ calibrated probability"
        )
    return None


def watchlist_thresholds(preferences: dict[str, Any] | None = None) -> dict[str, Any]:
    """
    Watchlist is intentionally softer than official recommendation rules.
    It should surface credible near-misses for review without promoting them as picks.
    """
    thresholds = strategy_thresholds(preferences)
    return {
        **thresholds,
        "min_edge_pct": max(
            WATCHLIST_MIN_EDGE_FLOOR_PCT,
            float(thresholds["min_edge_pct"]) - WATCHLIST_EDGE_RELAXATION_PCT,
        ),
        "max_implied_probability_pct": None,
    }


def recommendation_rules_payload() -> dict[str, Any]:
    return {
        "strategy_profiles": STRATEGY_PROFILES,
        "lineup_slot_rules": {
            "slot_7": {
                "min_edge_pct": LINEUP_SLOT_7_MIN_EDGE,
                "min_probability_pct": LINEUP_SLOT_7_MIN_PROBABILITY,
            },
            "slots_8_9": {
                "min_edge_pct": LINEUP_SLOT_8_9_MIN_EDGE,
                "min_probability_pct": LINEUP_SLOT_8_9_MIN_PROBABILITY,
            },
        },
        "watchlist": {
            "edge_relaxation_pct": WATCHLIST_EDGE_RELAXATION_PCT,
            "min_edge_floor_pct": WATCHLIST_MIN_EDGE_FLOOR_PCT,
            "stake_multiplier": WATCHLIST_STAKE_MULTIPLIER,
        },
        "radar": {
            "addable_status": "Green light",
            "stake_multiplier": RADAR_STAKE_MULTIPLIER,
            "description": "Radar rows are tracking rows by default; only green-light radar rows are eligible for bet-slip sizing.",
        },
        "price": {
            "min_american_odds": STRATEGY_PROFILES["balanced"]["min_american_odds"],
            "max_implied_probability_pct": STRATEGY_PROFILES["balanced"]["max_implied_probability_pct"],
            "description": "Official balanced picks cap sportsbook implied probability so heavy chalk stays review-only.",
        },
        "overconfidence": {
            "high_probability_pct": HIGH_CONFIDENCE_PROBABILITY_PCT,
            "high_probability_min_edge_pct": HIGH_CONFIDENCE_MIN_EDGE_PCT,
            "extreme_probability_pct": EXTREME_CONFIDENCE_PROBABILITY_PCT,
            "extreme_probability_min_edge_pct": EXTREME_CONFIDENCE_MIN_EDGE_PCT,
            "high_edge_threshold_pct": HIGH_EDGE_THRESHOLD_PCT,
            "high_edge_min_probability_pct": HIGH_EDGE_MIN_PROBABILITY_PCT,
        },
        "portfolio": {
            "max_official_per_team_game": PORTFOLIO_MAX_OFFICIAL_PER_TEAM_GAME,
            "max_official_per_game": PORTFOLIO_MAX_OFFICIAL_PER_GAME,
            "third_team_game_stake_multiplier": PORTFOLIO_THIRD_TEAM_GAME_STAKE_MULTIPLIER,
            "overflow_tier": "Watchlist",
        },
        "latest_tuning_basis": {
            "report": "reports/latest_walk_forward_strategy_backtest.md",
            "balanced_profile": "Segment-calibrated 75% model / 25% market blend, edge >= 2.0%, probability >= 60%, implied probability <= 62%",
            "selective_profile": "Segment-calibrated 75% model / 25% market blend, edge >= 3.0%, probability >= 62%, implied probability <= 62%",
            "note": "DB-backed checks showed high-probability bands and lower-lineup rows were the main overconfidence risks, so official picks now use calibrated gate metrics plus explicit high-probability safeguards.",
        },
    }
