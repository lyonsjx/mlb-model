

from pathlib import Path
import base64
import binascii
from collections import Counter
import hashlib
import hmac
from io import StringIO
import json
import os
import re
import secrets
import subprocess
import sys
import threading
import time
import traceback
import unicodedata
import urllib.parse
import urllib.request
import uuid
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator
from sqlalchemy import bindparam, text

sys.path.append(str(Path(__file__).resolve().parents[2]))

from backend.project_paths import (
    CONFIG_PATH,
    DATA_PATH,
    DEFAULT_MIN_EDGE,
    DEFAULT_MIN_RECOMMENDED_PROBABILITY,
    LOGS_PATH,
    MODELS_PATH,
    PROJECT_ROOT,
    PROJECT_VENV_PYTHON,
    REPORTS_PATH,
)
from backend.dashboard_store import (
    get_dashboard_alert_counts,
    get_artifact_status,
    list_dashboard_alerts,
    list_pipeline_job_history,
    mark_running_pipeline_jobs_interrupted,
    mark_dashboard_alerts_read,
    read_artifact_text,
    read_pipeline_job,
    upsert_dashboard_alert,
    upsert_pipeline_job,
    upsert_artifact_file,
    upsert_artifact_text,
)
from backend.db import engine
from backend.evidence_metadata import evidence_metadata_payload
from backend.league_benchmarks import league_benchmarks_payload
from backend.model_artifacts import restore_lineup_bucket_model_artifact, restore_production_model_artifact
from backend.pick_evidence_columns import PICK_EVIDENCE_COLUMNS
from backend.recommendation_rules import (
    DEFAULT_DASHBOARD_PREFERENCES,
    LINEUP_SLOT_7_MIN_EDGE,
    LINEUP_SLOT_7_MIN_PROBABILITY,
    LINEUP_SLOT_8_9_MIN_EDGE,
    LINEUP_SLOT_8_9_MIN_PROBABILITY,
    PORTFOLIO_MAX_OFFICIAL_PER_GAME,
    PORTFOLIO_MAX_OFFICIAL_PER_TEAM_GAME,
    PORTFOLIO_THIRD_TEAM_GAME_STAKE_MULTIPLIER,
    RADAR_STAKE_MULTIPLIER,
    STRATEGY_PROFILES,
    WATCHLIST_STAKE_MULTIPLIER,
    apply_strategy_profile_defaults,
    normalize_bet_strategy_mode,
    normalize_strategy_mode,
    overconfidence_block_reason,
    recommendation_rules_payload,
    strategy_thresholds,
    watchlist_thresholds,
)
from scripts.odds_quality import trusted_odds_mask

BANKROLL_SETTINGS_PATH = CONFIG_PATH / "bankroll_settings.json"
BET_LOG_PATH = DATA_PATH / "bet_log.csv"
FRONTEND_DIST_PATH = PROJECT_ROOT / "webapp" / "frontend" / "dist"
MLB_API_BASE_URL = "https://statsapi.mlb.com/api/v1"
REVALIDATE_FILE_HEADERS = {"Cache-Control": "no-cache, must-revalidate"}

MLB_TEAM_ABBR_BY_ID = {
    108: "LAA",
    109: "AZ",
    110: "BAL",
    111: "BOS",
    112: "CHC",
    113: "CIN",
    114: "CLE",
    115: "COL",
    116: "DET",
    117: "HOU",
    118: "KC",
    119: "LAD",
    120: "WSH",
    121: "NYM",
    133: "ATH",
    134: "PIT",
    135: "SD",
    136: "SEA",
    137: "SF",
    138: "STL",
    139: "TB",
    140: "TEX",
    141: "TOR",
    142: "MIN",
    143: "PHI",
    144: "ATL",
    145: "CWS",
    146: "MIA",
    147: "NYY",
    158: "MIL",
}

MLB_TEAM_ABBR_BY_NAME = {
    "Arizona Diamondbacks": "AZ",
    "Athletics": "ATH",
    "Atlanta Braves": "ATL",
    "Baltimore Orioles": "BAL",
    "Boston Red Sox": "BOS",
    "Chicago Cubs": "CHC",
    "Chicago White Sox": "CWS",
    "Cincinnati Reds": "CIN",
    "Cleveland Guardians": "CLE",
    "Colorado Rockies": "COL",
    "Detroit Tigers": "DET",
    "Houston Astros": "HOU",
    "Kansas City Royals": "KC",
    "Los Angeles Angels": "LAA",
    "Los Angeles Dodgers": "LAD",
    "Miami Marlins": "MIA",
    "Milwaukee Brewers": "MIL",
    "Minnesota Twins": "MIN",
    "New York Mets": "NYM",
    "New York Yankees": "NYY",
    "Philadelphia Phillies": "PHI",
    "Pittsburgh Pirates": "PIT",
    "San Diego Padres": "SD",
    "San Francisco Giants": "SF",
    "Seattle Mariners": "SEA",
    "St. Louis Cardinals": "STL",
    "Tampa Bay Rays": "TB",
    "Texas Rangers": "TEX",
    "Toronto Blue Jays": "TOR",
    "Washington Nationals": "WSH",
}

LATEST_FILES = {
    "recommended_picks_csv": REPORTS_PATH / "latest_recommended_batter_hit_picks.csv",
    "recommended_picks_md": REPORTS_PATH / "latest_recommended_batter_hit_picks.md",
    "daily_card_md": REPORTS_PATH / "latest_daily_batter_hit_card.md",
    "sgo_quality_md": REPORTS_PATH / "latest_sgo_odds_quality.md",
    "edge_report_csv": REPORTS_PATH / "latest_batter_hit_predictions_with_odds.csv",
    "evaluation_summary_md": REPORTS_PATH / "latest_batter_hit_prediction_results_summary.md",
    "evaluation_results_csv": REPORTS_PATH / "latest_batter_hit_prediction_results.csv",
    "evaluation_history_csv": REPORTS_PATH / "latest_batter_hit_evaluation_history.csv",
    "evaluation_history_md": REPORTS_PATH / "latest_batter_hit_evaluation_history_summary.md",
    "calibration_md": REPORTS_PATH / "latest_batter_hit_calibration_report.md",
    "calibration_history_csv": REPORTS_PATH / "batter_hit_calibration_history.csv",
    "model_quality_md": REPORTS_PATH / "latest_model_quality_audit.md",
    "model_quality_summary_csv": REPORTS_PATH / "model_quality_audit_summary.csv",
    "model_granular_audit_md": REPORTS_PATH / "latest_model_granular_audit.md",
    "model_candidate_check_md": REPORTS_PATH / "latest_batter_hit_model_candidate_check.md",
    "model_candidate_strategy_backtest_md": REPORTS_PATH / "latest_model_candidate_strategy_backtest.md",
    "shadow_candidate_training_md": REPORTS_PATH / "latest_shadow_candidate_model_training.md",
    "shadow_candidate_pick_comparison_md": REPORTS_PATH / "latest_shadow_candidate_pick_comparison.md",
    "shadow_candidate_recommended_picks_csv": REPORTS_PATH / "latest_shadow_candidate_recommended_batter_hit_picks.csv",
    "shadow_candidate_daily_monitor_md": REPORTS_PATH / "latest_shadow_candidate_daily_monitor.md",
    "shadow_candidate_daily_monitor_csv": REPORTS_PATH / "shadow_candidate_daily_monitor.csv",
    "shadow_candidate_daily_monitor_summary_csv": REPORTS_PATH / "shadow_candidate_daily_monitor_summary.csv",
    "feature_group_backtest_md": REPORTS_PATH / "latest_batter_hit_feature_group_backtest.md",
    "feature_group_backtest_csv": REPORTS_PATH / "batter_hit_feature_group_backtest.csv",
    "model_market_blend_backtest_md": REPORTS_PATH / "latest_model_market_blend_backtest.md",
    "model_market_blend_backtest_csv": REPORTS_PATH / "model_market_blend_backtest.csv",
    "historical_sgo_model_market_backtest_md": REPORTS_PATH / "latest_historical_sgo_model_market_backtest.md",
    "historical_sgo_model_market_backtest_csv": REPORTS_PATH / "historical_sgo_model_market_backtest.csv",
    "historical_betting_strategy_optimizer_md": REPORTS_PATH / "latest_historical_betting_strategy_optimizer.md",
    "historical_betting_strategy_optimizer_csv": REPORTS_PATH / "historical_betting_strategy_optimizer.csv",
    "historical_segment_calibration_md": REPORTS_PATH / "latest_historical_segment_calibration.md",
    "historical_segment_calibration_csv": REPORTS_PATH / "historical_segment_calibration.csv",
    "high_confidence_calibration_md": REPORTS_PATH / "latest_high_confidence_calibration.md",
    "high_confidence_calibration_csv": REPORTS_PATH / "high_confidence_calibration.csv",
    "recommendation_threshold_tuning_md": REPORTS_PATH / "latest_recommendation_threshold_tuning.md",
    "recommendation_threshold_tuning_csv": REPORTS_PATH / "recommendation_threshold_tuning.csv",
    "walk_forward_strategy_backtest_md": REPORTS_PATH / "latest_walk_forward_strategy_backtest.md",
    "portfolio_rule_tuning_md": REPORTS_PATH / "latest_portfolio_rule_tuning.md",
    "portfolio_rule_tuning_csv": REPORTS_PATH / "portfolio_rule_tuning.csv",
    "portfolio_rule_recommendation_json": REPORTS_PATH / "latest_portfolio_rule_recommendation.json",
    "odds_quality_timing_audit_md": REPORTS_PATH / "latest_odds_quality_timing_audit.md",
    "odds_quality_timing_audit_csv": REPORTS_PATH / "odds_quality_timing_audit.csv",
    "weekly_model_retrain_md": REPORTS_PATH / "latest_weekly_model_retrain.md",
    "weekly_model_retrain_history_csv": REPORTS_PATH / "weekly_model_retrain_history.csv",
    "pa_adjusted_model_backtest_md": REPORTS_PATH / "latest_plate_appearance_adjusted_model_backtest.md",
    "pa_adjusted_model_backtest_csv": REPORTS_PATH / "plate_appearance_adjusted_model_backtest.csv",
    "model_family_comparison_md": REPORTS_PATH / "latest_batter_hit_model_family_comparison.md",
    "model_family_comparison_csv": REPORTS_PATH / "batter_hit_model_family_comparison.csv",
    "lineup_bucket_model_comparison_md": REPORTS_PATH / "latest_lineup_bucket_model_comparison.md",
    "lineup_bucket_model_comparison_csv": REPORTS_PATH / "lineup_bucket_model_comparison.csv",
    "feature_audit_md": REPORTS_PATH / "latest_batter_hit_feature_audit.md",
    "feature_audit_csv": REPORTS_PATH / "batter_hit_feature_audit.csv",
    "closing_line_value_md": REPORTS_PATH / "latest_closing_line_value.md",
    "closing_line_value_csv": REPORTS_PATH / "closing_line_value.csv",
    "loss_attribution_md": REPORTS_PATH / "latest_loss_attribution.md",
    "loss_attribution_daily_csv": REPORTS_PATH / "loss_attribution_daily.csv",
    "loss_attribution_segments_csv": REPORTS_PATH / "loss_attribution_segments.csv",
    "segmented_clv_audit_md": REPORTS_PATH / "latest_segmented_clv_audit.md",
    "segmented_clv_audit_rows_csv": REPORTS_PATH / "segmented_clv_audit_rows.csv",
    "segmented_clv_audit_summary_csv": REPORTS_PATH / "segmented_clv_audit_summary.csv",
    "dynamic_recommendation_gates_md": REPORTS_PATH / "latest_dynamic_recommendation_gates.md",
    "dynamic_recommendation_gates_csv": REPORTS_PATH / "dynamic_recommendation_gates.csv",
    "artifact_validation_md": REPORTS_PATH / "latest_artifact_validation.md",
    "artifact_validation_csv": REPORTS_PATH / "latest_artifact_validation.csv",
    "stats_audit_md": REPORTS_PATH / "latest_dashboard_stats_audit.md",
    "stats_audit_csv": REPORTS_PATH / "latest_dashboard_stats_audit.csv",
    "lineup_coverage_csv": REPORTS_PATH / "latest_lineup_coverage.csv",
}

REPORT_REFRESH_COMMANDS = {
    "model-market-blend": ".venv/bin/python scripts/backtest_model_market_blends.py --include-live-odds",
    "historical-betting-strategies": ".venv/bin/python scripts/backtest_historical_betting_strategies.py",
    "segment-calibration": ".venv/bin/python scripts/create_historical_segment_calibration_report.py --min-rows 200",
    "high-confidence-calibration": ".venv/bin/python scripts/create_high_confidence_calibration_report.py",
    "threshold-tuning": ".venv/bin/python scripts/tune_recommendation_thresholds.py",
    "walk-forward-strategy": ".venv/bin/python scripts/walk_forward_strategy_backtest.py",
    "portfolio-rule-tuning": ".venv/bin/python scripts/tune_portfolio_rules.py",
    "odds-quality-timing": ".venv/bin/python scripts/create_odds_quality_timing_report.py --include-live-odds",
    "pa-adjusted-model": ".venv/bin/python scripts/backtest_plate_appearance_adjusted_model.py",
    "model-family-comparison": ".venv/bin/python scripts/compare_batter_hit_model_families.py",
    "lineup-bucket-models": ".venv/bin/python scripts/compare_lineup_bucket_models.py",
    "feature-audit": ".venv/bin/python scripts/create_batter_hit_feature_audit.py --max-permutation-rows 1000",
    "closing-line-value": ".venv/bin/python scripts/create_closing_line_value_report.py",
    "loss-attribution": ".venv/bin/python scripts/create_loss_attribution_report.py",
    "segmented-clv": ".venv/bin/python scripts/create_segmented_clv_audit.py",
    "dynamic-gates": ".venv/bin/python scripts/tune_dynamic_recommendation_gates.py",
    "shadow-daily-monitor": ".venv/bin/python scripts/create_shadow_candidate_daily_monitor.py",
    "artifact-validation": ".venv/bin/python scripts/validate_dashboard_artifacts.py",
    "stats-audit": ".venv/bin/python scripts/create_dashboard_stats_audit.py",
    "model-granular-audit": ".venv/bin/python scripts/audit_batter_hit_model_granular.py",
    "model-candidate-check": ".venv/bin/python scripts/run_batter_hit_model_candidate_check.py",
    "model-candidate-strategy": ".venv/bin/python scripts/backtest_model_candidate_strategy.py",
    "shadow-candidate-training": ".venv/bin/python scripts/train_batter_hit_shadow_candidate.py",
    "shadow-candidate-picks": ".venv/bin/python scripts/run_daily_predictions_with_sgo_odds.py --skip-db-update --include-shadow-candidate",
}

EVIDENCE_ENRICHMENT_CACHE_TTL_SECONDS = 10 * 60
_evidence_enrichment_cache: dict[str, tuple[float, pd.DataFrame]] = {}
_evidence_enrichment_cache_lock = threading.Lock()

STATIC_ARTIFACT_CACHE_TTL_SECONDS = 15
BET_LOG_ENRICHMENT_CACHE_TTL_SECONDS = 15
PIPELINE_STATUS_CACHE_TTL_SECONDS = 30
MUTABLE_ARTIFACT_KEYS = {
    "bet_log_csv",
    "bankroll_settings_json",
    "dashboard_preferences_json",
    "pick_states_json",
}
_artifact_text_cache: dict[str, tuple[float, str | None]] = {}
_artifact_status_cache: dict[str, tuple[float, dict[str, Any] | None]] = {}
_artifact_cache_lock = threading.Lock()
_local_csv_cache: dict[str, tuple[int, int, pd.DataFrame]] = {}
_local_text_cache: dict[str, tuple[int, int, str]] = {}
_local_file_cache_lock = threading.Lock()
_bet_log_enrichment_cache: dict[str, tuple[float, pd.DataFrame]] = {}
_bet_log_enrichment_cache_lock = threading.Lock()
_pipeline_status_cache: tuple[float, dict[str, Any]] | None = None
_pipeline_status_cache_lock = threading.Lock()

ARTIFACT_KEYS_BY_PATH = {
    str(LATEST_FILES["recommended_picks_csv"]): "recommended_picks_csv",
    str(LATEST_FILES["recommended_picks_md"]): "recommended_picks_md",
    str(LATEST_FILES["daily_card_md"]): "daily_card_md",
    str(LATEST_FILES["sgo_quality_md"]): "sgo_quality_md",
    str(LATEST_FILES["edge_report_csv"]): "edge_report_csv",
    str(LATEST_FILES["evaluation_summary_md"]): "evaluation_summary_md",
    str(LATEST_FILES["evaluation_results_csv"]): "evaluation_results_csv",
    str(LATEST_FILES["evaluation_history_csv"]): "evaluation_history_csv",
    str(LATEST_FILES["evaluation_history_md"]): "evaluation_history_md",
    str(LATEST_FILES["calibration_md"]): "calibration_md",
    str(LATEST_FILES["calibration_history_csv"]): "calibration_history_csv",
    str(LATEST_FILES["model_quality_md"]): "model_quality_md",
    str(LATEST_FILES["model_quality_summary_csv"]): "model_quality_summary_csv",
    str(LATEST_FILES["model_granular_audit_md"]): "model_granular_audit_md",
    str(LATEST_FILES["model_candidate_check_md"]): "model_candidate_check_md",
    str(LATEST_FILES["model_candidate_strategy_backtest_md"]): "model_candidate_strategy_backtest_md",
    str(LATEST_FILES["feature_group_backtest_md"]): "feature_group_backtest_md",
    str(LATEST_FILES["feature_group_backtest_csv"]): "feature_group_backtest_csv",
    str(LATEST_FILES["model_market_blend_backtest_md"]): "model_market_blend_backtest_md",
    str(LATEST_FILES["model_market_blend_backtest_csv"]): "model_market_blend_backtest_csv",
    str(LATEST_FILES["historical_sgo_model_market_backtest_md"]): "historical_sgo_model_market_backtest_md",
    str(LATEST_FILES["historical_sgo_model_market_backtest_csv"]): "historical_sgo_model_market_backtest_csv",
    str(LATEST_FILES["historical_betting_strategy_optimizer_md"]): "historical_betting_strategy_optimizer_md",
    str(LATEST_FILES["historical_betting_strategy_optimizer_csv"]): "historical_betting_strategy_optimizer_csv",
    str(LATEST_FILES["historical_segment_calibration_md"]): "historical_segment_calibration_md",
    str(LATEST_FILES["historical_segment_calibration_csv"]): "historical_segment_calibration_csv",
    str(LATEST_FILES["high_confidence_calibration_md"]): "high_confidence_calibration_md",
    str(LATEST_FILES["high_confidence_calibration_csv"]): "high_confidence_calibration_csv",
    str(LATEST_FILES["recommendation_threshold_tuning_md"]): "recommendation_threshold_tuning_md",
    str(LATEST_FILES["recommendation_threshold_tuning_csv"]): "recommendation_threshold_tuning_csv",
    str(LATEST_FILES["walk_forward_strategy_backtest_md"]): "walk_forward_strategy_backtest_md",
    str(LATEST_FILES["portfolio_rule_tuning_md"]): "portfolio_rule_tuning_md",
    str(LATEST_FILES["portfolio_rule_tuning_csv"]): "portfolio_rule_tuning_csv",
    str(LATEST_FILES["portfolio_rule_recommendation_json"]): "portfolio_rule_recommendation_json",
    str(LATEST_FILES["odds_quality_timing_audit_md"]): "odds_quality_timing_audit_md",
    str(LATEST_FILES["odds_quality_timing_audit_csv"]): "odds_quality_timing_audit_csv",
    str(LATEST_FILES["weekly_model_retrain_md"]): "weekly_model_retrain_md",
    str(LATEST_FILES["weekly_model_retrain_history_csv"]): "weekly_model_retrain_history_csv",
    str(LATEST_FILES["pa_adjusted_model_backtest_md"]): "pa_adjusted_model_backtest_md",
    str(LATEST_FILES["pa_adjusted_model_backtest_csv"]): "pa_adjusted_model_backtest_csv",
    str(LATEST_FILES["model_family_comparison_md"]): "model_family_comparison_md",
    str(LATEST_FILES["model_family_comparison_csv"]): "model_family_comparison_csv",
    str(LATEST_FILES["lineup_bucket_model_comparison_md"]): "lineup_bucket_model_comparison_md",
    str(LATEST_FILES["lineup_bucket_model_comparison_csv"]): "lineup_bucket_model_comparison_csv",
    str(LATEST_FILES["feature_audit_md"]): "feature_audit_md",
    str(LATEST_FILES["feature_audit_csv"]): "feature_audit_csv",
    str(LATEST_FILES["closing_line_value_md"]): "closing_line_value_md",
    str(LATEST_FILES["closing_line_value_csv"]): "closing_line_value_csv",
    str(LATEST_FILES["shadow_candidate_daily_monitor_md"]): "shadow_candidate_daily_monitor_md",
    str(LATEST_FILES["shadow_candidate_daily_monitor_csv"]): "shadow_candidate_daily_monitor_csv",
    str(LATEST_FILES["shadow_candidate_daily_monitor_summary_csv"]): "shadow_candidate_daily_monitor_summary_csv",
    str(LATEST_FILES["loss_attribution_md"]): "loss_attribution_md",
    str(LATEST_FILES["loss_attribution_daily_csv"]): "loss_attribution_daily_csv",
    str(LATEST_FILES["loss_attribution_segments_csv"]): "loss_attribution_segments_csv",
    str(LATEST_FILES["segmented_clv_audit_md"]): "segmented_clv_audit_md",
    str(LATEST_FILES["segmented_clv_audit_rows_csv"]): "segmented_clv_audit_rows_csv",
    str(LATEST_FILES["segmented_clv_audit_summary_csv"]): "segmented_clv_audit_summary_csv",
    str(LATEST_FILES["dynamic_recommendation_gates_md"]): "dynamic_recommendation_gates_md",
    str(LATEST_FILES["dynamic_recommendation_gates_csv"]): "dynamic_recommendation_gates_csv",
    str(LATEST_FILES["artifact_validation_md"]): "artifact_validation_md",
    str(LATEST_FILES["artifact_validation_csv"]): "artifact_validation_csv",
    str(LATEST_FILES["stats_audit_md"]): "stats_audit_md",
    str(LATEST_FILES["stats_audit_csv"]): "stats_audit_csv",
    str(LATEST_FILES["lineup_coverage_csv"]): "lineup_coverage_csv",
    str(REPORTS_PATH / "latest_lineup_coverage.md"): "lineup_coverage_md",
    str(BET_LOG_PATH): "bet_log_csv",
    str(BANKROLL_SETTINGS_PATH): "bankroll_settings_json",
    str(LOGS_PATH / "run_if_ready_log.csv"): "run_if_ready_log_csv",
}

BET_LOG_BASE_COLUMNS = [
    "bet_date",
    "game_date",
    "game_pk",
    "batter_id",
    "batter_name",
    "team",
    "opponent",
    "sportsbook",
    "market",
    "line",
    "american_odds",
    "stake_units",
    "stake_dollars",
    "status",
    "result",
    "profit_loss_dollars",
    "strategy_mode",
]

BET_LOG_MODEL_CONTEXT_COLUMNS = [
    "prediction_model_variant",
    "lineup_bucket_model_used",
    "global_calibrated_hit_probability_pct",
    "global_raw_hit_probability_pct",
    "calibrated_hit_probability_pct",
    "blended_hit_probability_pct",
    "raw_hit_probability_pct",
    "sportsbook_implied_probability_pct",
    "model_edge_pct",
    "raw_model_edge_pct",
    "segment_calibrated_probability_pct",
    "segment_calibrated_edge_pct",
    "segment_calibration_adjustment_pct",
    "segment_calibration_scope",
    "segment_calibration_sample_size",
    "segment_actual_hit_rate_pct",
    "lineup_bucket",
    "probability_bucket",
    "data_quality_bucket",
    "odds_quality_flag",
    "odds_quality_reason",
    "odds_minutes_before_first_pitch",
    "available_books_count",
    "portfolio_warning",
    "portfolio_stake_multiplier",
    "portfolio_cap_reason",
    "shadow_candidate_hit_probability_pct",
    "shadow_candidate_blended_hit_probability_pct",
    "shadow_candidate_model_edge_pct",
    "data_quality_flag",
    "batting_order",
    "opposing_starting_pitcher_name",
    "batter_stand",
    "matchup_batter_stand",
    "opposing_starting_pitcher_throws",
]

BET_LOG_COLUMNS = [
    *BET_LOG_BASE_COLUMNS,
    *BET_LOG_MODEL_CONTEXT_COLUMNS,
    "notes",
]

DEFAULT_BANKROLL_SETTINGS = {
    "starting_bankroll": 1000,
    "current_bankroll": 1000,
    "unit_pct": 1.0,
    "standard_units": 1.0,
    "strong_edge_units": 1.5,
    "strong_edge_threshold_pct": 2.5,
    "max_units_per_pick": 2.0,
}

app = FastAPI(title="MLB Model API")

SESSION_COOKIE_NAME = "mlb_dashboard_session"
SESSION_TTL_SECONDS = 60 * 60 * 24 * 14
PIPELINE_JOBS: dict[str, dict[str, Any]] = {}
PIPELINE_JOBS_LOCK = threading.Lock()
LINEUP_SCHEDULER_LOCK = threading.Lock()
LINEUP_SCHEDULER_STATE: dict[str, Any] = {
    "enabled": False,
    "running": False,
    "interval_seconds": None,
    "last_started_at_utc": None,
    "last_skipped_at_utc": None,
    "last_error": None,
}
WEEKLY_MODEL_RETRAIN_SCHEDULER_LOCK = threading.Lock()
WEEKLY_MODEL_RETRAIN_SCHEDULER_STATE: dict[str, Any] = {
    "model_retrain_enabled": False,
    "model_retrain_running": False,
    "model_retrain_interval_seconds": None,
    "model_retrain_timezone": None,
    "model_retrain_scheduled_time": None,
    "model_retrain_last_started_at_utc": None,
    "model_retrain_last_skipped_at_utc": None,
    "model_retrain_last_run_week": None,
    "model_retrain_last_error": None,
}
RESULTS_CATCHUP_SCHEDULER_LOCK = threading.Lock()
RESULTS_CATCHUP_SCHEDULER_STATE: dict[str, Any] = {
    "results_catchup_enabled": False,
    "results_catchup_running": False,
    "results_catchup_interval_seconds": None,
    "results_catchup_last_started_at_utc": None,
    "results_catchup_last_skipped_at_utc": None,
    "results_catchup_last_error": None,
}
PUBLIC_API_PATHS = {
    "/api/health",
    "/api/auth/status",
    "/api/auth/login",
    "/api/auth/logout",
}


@app.on_event("startup")
def run_startup_migrations():
    if os.getenv("RUN_DB_MIGRATIONS_ON_STARTUP", "1") != "0":
        result = run_project_script("scripts/migrate_database.py")
        if result.returncode != 0:
            print("Startup database migration check failed.")
            print(result.stderr or result.stdout)
            return

    try:
        mark_running_pipeline_jobs_interrupted()
    except Exception as error:
        print(f"Pipeline job cleanup skipped: {error}")

    try:
        restore_result = restore_production_model_artifact()
        print(f"Production model restore check: {restore_result.get('status')}")
    except Exception as error:
        print(f"Production model restore skipped: {error}")

    try:
        restore_result = restore_lineup_bucket_model_artifact()
        print(f"Lineup bucket model restore check: {restore_result.get('status')}")
    except Exception as error:
        print(f"Lineup bucket model restore skipped: {error}")

    maybe_start_lineup_scheduler()
    maybe_start_weekly_model_retrain_scheduler()
    maybe_start_results_catchup_scheduler()


def get_allowed_origins():
    configured_origins = os.getenv("ALLOWED_ORIGINS", "")
    origins = [
        origin.strip()
        for origin in configured_origins.split(",")
        if origin.strip()
    ]

    return origins or [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def auth_is_enabled() -> bool:
    return bool(os.getenv("DASHBOARD_PASSWORD") or os.getenv("DASHBOARD_USERS_JSON"))


def get_legacy_username() -> str:
    return os.getenv("DASHBOARD_USERNAME", "admin")


def get_dashboard_users() -> dict[str, str]:
    users: dict[str, str] = {}
    configured_users = os.getenv("DASHBOARD_USERS_JSON", "").strip()

    if configured_users:
        try:
            parsed_users = json.loads(configured_users)
            if isinstance(parsed_users, dict):
                users.update(
                    {
                        str(username): str(password)
                        for username, password in parsed_users.items()
                        if str(username).strip() and str(password)
                    }
                )
        except json.JSONDecodeError:
            pass

    legacy_password = os.getenv("DASHBOARD_PASSWORD", "")
    if legacy_password:
        users.setdefault(get_legacy_username(), legacy_password)

    return users


def get_session_secret() -> str:
    users_secret = "|".join(f"{username}:{password}" for username, password in sorted(get_dashboard_users().items()))
    return os.getenv("DASHBOARD_SESSION_SECRET") or os.getenv("DASHBOARD_PASSWORD") or users_secret or "dev-session-secret"


def create_session_token(username: str) -> str:
    payload = {
        "username": username,
        "expires_at": int(time.time()) + SESSION_TTL_SECONDS,
    }
    payload_text = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    payload_b64 = base64.urlsafe_b64encode(payload_text.encode("utf-8")).decode("utf-8")
    signature = hmac.new(
        get_session_secret().encode("utf-8"),
        payload_b64.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"{payload_b64}.{signature}"


def read_session_token(token: str | None) -> dict[str, Any] | None:
    if not token or "." not in token:
        return None

    payload_b64, signature = token.rsplit(".", 1)
    expected_signature = hmac.new(
        get_session_secret().encode("utf-8"),
        payload_b64.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    if not secrets.compare_digest(signature, expected_signature):
        return None

    try:
        payload = json.loads(base64.urlsafe_b64decode(payload_b64.encode("utf-8")).decode("utf-8"))
    except (ValueError, json.JSONDecodeError):
        return None

    if int(payload.get("expires_at", 0)) < int(time.time()):
        return None

    return payload


def request_has_valid_session(request: Request) -> bool:
    session_payload = read_session_token(request.cookies.get(SESSION_COOKIE_NAME))
    if session_payload is None:
        return False

    return str(session_payload.get("username", "")) in get_dashboard_users()


def request_has_valid_basic_auth(request: Request) -> bool:
    authorization = request.headers.get("authorization", "")
    if not authorization.lower().startswith("basic "):
        return False

    try:
        token = authorization.split(" ", 1)[1].strip()
        decoded = base64.b64decode(token).decode("utf-8")
        username, password = decoded.split(":", 1)
    except (ValueError, UnicodeDecodeError, binascii.Error):
        return False

    configured_password = get_dashboard_users().get(username)
    if configured_password is None:
        return False

    return secrets.compare_digest(password, configured_password)


def current_username(request: Request | None = None) -> str:
    if not auth_is_enabled():
        return get_legacy_username()

    session_payload = read_session_token(request.cookies.get(SESSION_COOKIE_NAME)) if request else None
    if session_payload and session_payload.get("username"):
        return str(session_payload["username"])

    return get_legacy_username()


def user_slug(username: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", username).strip("._-")
    return slug or "user"


def uses_legacy_user_storage(username: str) -> bool:
    return username == get_legacy_username()


def user_bet_log_path(username: str) -> Path:
    if uses_legacy_user_storage(username):
        return BET_LOG_PATH

    return DATA_PATH / "users" / user_slug(username) / "bet_log.csv"


def user_bankroll_settings_path(username: str) -> Path:
    if uses_legacy_user_storage(username):
        return BANKROLL_SETTINGS_PATH

    return CONFIG_PATH / "users" / user_slug(username) / "bankroll_settings.json"


def user_artifact_key(username: str, artifact_name: str) -> str:
    if uses_legacy_user_storage(username):
        return artifact_name

    return f"user:{user_slug(username)}:{artifact_name}"


def unauthorized_response():
    return Response(
        status_code=401,
        media_type="application/json",
        content=json.dumps({"detail": "Authentication required"}),
    )


@app.middleware("http")
async def basic_auth(request: Request, call_next):
    async def api_response():
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
            response.headers["Pragma"] = "no-cache"
            response.headers["Expires"] = "0"
        return response

    if not auth_is_enabled() or request.method == "OPTIONS":
        return await api_response()

    if request.url.path in PUBLIC_API_PATHS or not request.url.path.startswith("/api/"):
        return await api_response()

    if not (request_has_valid_session(request) or request_has_valid_basic_auth(request)):
        return unauthorized_response()

    return await api_response()

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BankrollSettings(BaseModel):
    starting_bankroll: float
    current_bankroll: float
    unit_pct: float
    standard_units: float
    strong_edge_units: float
    strong_edge_threshold_pct: float
    max_units_per_pick: float


class BetLogRow(BaseModel):
    bet_date: str = ""
    game_date: str = ""
    game_pk: str = ""
    batter_id: str = ""
    batter_name: str = ""
    team: str = ""
    opponent: str = ""
    sportsbook: str = ""
    market: str = "over_hits"
    line: float = 0.5
    american_odds: float = 0
    stake_units: float = 0
    stake_dollars: float = 0
    status: str = "Pending"
    result: str = "Pending"
    profit_loss_dollars: float = 0
    strategy_mode: str = "manual"
    prediction_model_variant: str = ""
    lineup_bucket_model_used: str = ""
    global_calibrated_hit_probability_pct: float | None = None
    global_raw_hit_probability_pct: float | None = None
    calibrated_hit_probability_pct: float | None = None
    blended_hit_probability_pct: float | None = None
    raw_hit_probability_pct: float | None = None
    sportsbook_implied_probability_pct: float | None = None
    model_edge_pct: float | None = None
    raw_model_edge_pct: float | None = None
    data_quality_flag: str = ""
    batting_order: str = ""
    opposing_starting_pitcher_name: str = ""
    batter_stand: str = ""
    matchup_batter_stand: str = ""
    opposing_starting_pitcher_throws: str = ""
    notes: str = ""

    @field_validator(
        "bet_date",
        "game_date",
        "game_pk",
        "batter_id",
        "batter_name",
        "team",
        "opponent",
        "sportsbook",
        "market",
        "status",
        "result",
        "strategy_mode",
        "prediction_model_variant",
        "lineup_bucket_model_used",
        "data_quality_flag",
        "batting_order",
        "opposing_starting_pitcher_name",
        "batter_stand",
        "matchup_batter_stand",
        "opposing_starting_pitcher_throws",
        "notes",
        mode="before",
    )
    @classmethod
    def normalize_optional_text(cls, value):
        if value is None:
            return ""
        try:
            if pd.isna(value):
                return ""
        except TypeError:
            pass
        return str(value)


class BetLogUpdate(BaseModel):
    rows: list[BetLogRow]


class DashboardPreferences(BaseModel):
    preferred_sportsbooks: list[str] = []
    hide_unpreferred_books: bool = False
    strategy_mode: str = "balanced"
    min_edge_pct: float = DEFAULT_MIN_EDGE
    min_probability_pct: float = DEFAULT_MIN_RECOMMENDED_PROBABILITY
    max_implied_probability_pct: float | None = None
    min_american_odds: float | None = None


class PickStateUpdate(BaseModel):
    states: dict[str, str] = {}


class LoginPayload(BaseModel):
    username: str
    password: str


class AlertReadPayload(BaseModel):
    alert_id: str | None = None


def clean_value(value: Any):
    """
    Converts pandas/numpy missing values and non-JSON-safe floats to None.
    """
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass

    return value


def sanitize_for_json(value: Any):
    """
    Recursively converts pandas/numpy missing values to JSON-safe None values.
    """
    if isinstance(value, dict):
        return {key: sanitize_for_json(item) for key, item in value.items()}

    if isinstance(value, list):
        return [sanitize_for_json(item) for item in value]

    return clean_value(value)


def dataframe_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    cleaned_df = df.copy().astype(object)
    cleaned_df = cleaned_df.where(pd.notnull(cleaned_df), None)
    records = cleaned_df.to_dict(orient="records")
    return sanitize_for_json(records)


def artifact_cache_is_enabled(artifact_key: str) -> bool:
    return not artifact_key.startswith("user:") and artifact_key not in MUTABLE_ARTIFACT_KEYS


def invalidate_artifact_cache(artifact_key: str) -> None:
    with _artifact_cache_lock:
        _artifact_text_cache.pop(artifact_key, None)
        _artifact_status_cache.pop(artifact_key, None)


def read_artifact_text_cached(artifact_key: str) -> str | None:
    if not artifact_cache_is_enabled(artifact_key):
        return read_artifact_text(artifact_key)

    now = time.monotonic()
    with _artifact_cache_lock:
        cached = _artifact_text_cache.get(artifact_key)
        if cached and now - cached[0] <= STATIC_ARTIFACT_CACHE_TTL_SECONDS:
            return cached[1]

    content_text = read_artifact_text(artifact_key)
    with _artifact_cache_lock:
        _artifact_text_cache[artifact_key] = (now, content_text)
    return content_text


def get_artifact_status_cached(artifact_key: str) -> dict[str, Any] | None:
    if not artifact_cache_is_enabled(artifact_key):
        return get_artifact_status(artifact_key)

    now = time.monotonic()
    with _artifact_cache_lock:
        cached = _artifact_status_cache.get(artifact_key)
        if cached and now - cached[0] <= STATIC_ARTIFACT_CACHE_TTL_SECONDS:
            return cached[1].copy() if cached[1] is not None else None

    artifact_status = get_artifact_status(artifact_key)
    with _artifact_cache_lock:
        _artifact_status_cache[artifact_key] = (
            now,
            artifact_status.copy() if artifact_status is not None else None,
        )
    return artifact_status


def invalidate_local_file_cache(path: Path) -> None:
    cache_key = str(path)
    with _local_file_cache_lock:
        _local_csv_cache.pop(cache_key, None)
        _local_text_cache.pop(cache_key, None)


def read_local_csv(path: Path) -> pd.DataFrame:
    try:
        stat = path.stat()
    except OSError:
        return pd.DataFrame()

    cache_key = str(path)
    with _local_file_cache_lock:
        cached = _local_csv_cache.get(cache_key)
        if cached and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
            return cached[2].copy()

    try:
        df = pd.read_csv(path)
    except (pd.errors.EmptyDataError, FileNotFoundError):
        df = pd.DataFrame()

    with _local_file_cache_lock:
        _local_csv_cache[cache_key] = (stat.st_mtime_ns, stat.st_size, df.copy())
    return df


def read_local_text(path: Path) -> str:
    try:
        stat = path.stat()
    except OSError:
        return ""

    cache_key = str(path)
    with _local_file_cache_lock:
        cached = _local_text_cache.get(cache_key)
        if cached and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
            return cached[2]

    content = path.read_text()
    with _local_file_cache_lock:
        _local_text_cache[cache_key] = (stat.st_mtime_ns, stat.st_size, content)
    return content


def parse_modified_at(value: Any) -> datetime | None:
    if value is None:
        return None

    if isinstance(value, datetime):
        return value

    try:
        text_value = str(value)
        if text_value.endswith("Z"):
            text_value = text_value[:-1] + "+00:00"
        return datetime.fromisoformat(text_value)
    except (TypeError, ValueError):
        return None


def local_file_modified_at(path: Path) -> datetime | None:
    if not path.exists():
        return None
    try:
        return datetime.fromtimestamp(path.stat().st_mtime).astimezone()
    except OSError:
        return None


def should_prefer_local_csv(path: Path, artifact_key: str) -> bool:
    if os.getenv("RAILWAY_ENVIRONMENT") and artifact_cache_is_enabled(artifact_key):
        return False

    local_modified_at = local_file_modified_at(path)
    if local_modified_at is None:
        return False

    try:
        artifact_status = get_artifact_status_cached(artifact_key)
    except Exception:
        return True

    artifact_modified_at = parse_modified_at((artifact_status or {}).get("modified_at"))
    if artifact_modified_at is None:
        return True

    if artifact_modified_at.tzinfo is None:
        artifact_modified_at = artifact_modified_at.astimezone()

    return local_modified_at > artifact_modified_at


def read_csv(path: Path) -> pd.DataFrame:
    artifact_key = ARTIFACT_KEYS_BY_PATH.get(str(path))
    if artifact_key:
        if should_prefer_local_csv(path, artifact_key):
            local_df = read_local_csv(path)
            if len(local_df) > 0:
                return local_df

        try:
            content_text = read_artifact_text_cached(artifact_key)
            if content_text:
                artifact_df = pd.read_csv(StringIO(content_text))
                if len(artifact_df) > 0:
                    return artifact_df

                local_df = read_local_csv(path)
                if len(local_df) > 0:
                    return local_df

                return artifact_df
        except Exception:
            pass

    return read_local_csv(path)



def read_markdown(path: Path) -> str:
    artifact_key = ARTIFACT_KEYS_BY_PATH.get(str(path))
    if artifact_key:
        try:
            content_text = read_artifact_text_cached(artifact_key)
            if content_text is not None:
                return content_text
        except Exception:
            pass

    return read_local_text(path)


def get_file_status(path: Path) -> dict[str, Any]:
    artifact_key = ARTIFACT_KEYS_BY_PATH.get(str(path))
    if artifact_key:
        try:
            artifact_status = get_artifact_status_cached(artifact_key)
            if artifact_status:
                return artifact_status
        except Exception:
            pass

    if not path.exists():
        return {
            "exists": False,
            "path": str(path),
            "name": path.name,
            "modified_at": None,
            "size_bytes": None,
        }

    stat = path.stat()
    return {
        "exists": True,
        "path": str(path),
        "name": path.name,
        "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        "size_bytes": int(stat.st_size),
    }


def get_file_status_for_user_artifact(username: str, artifact_name: str, path: Path) -> dict[str, Any]:
    try:
        artifact_status = get_artifact_status(user_artifact_key(username, artifact_name))
        if artifact_status:
            return artifact_status
    except Exception:
        pass

    return get_file_status(path)


def summarize_audit_csv(path: Path, label: str) -> dict[str, Any]:
    status_entry = get_file_status(path)
    if not status_entry.get("exists"):
        return {
            "label": label,
            "status": "missing",
            "status_label": "Missing",
            "row_count": 0,
            "pass_count": 0,
            "warn_count": 0,
            "fail_count": 0,
            "issue_count": 0,
            "summary": f"{label} has not run yet.",
            "top_issues": [],
        }

    df = read_csv(path)
    if len(df) == 0 or "status" not in df.columns:
        return {
            "label": label,
            "status": "warn",
            "status_label": "Review",
            "row_count": int(len(df)),
            "pass_count": 0,
            "warn_count": 0,
            "fail_count": 0,
            "issue_count": 1,
            "summary": f"{label} report is present but does not include check status rows.",
            "top_issues": [],
        }

    statuses = df["status"].astype(str).str.lower().str.strip()
    fail_count = int(statuses.eq("fail").sum())
    warn_count = int(statuses.eq("warn").sum())
    pass_count = int(statuses.eq("pass").sum())
    issue_count = fail_count + warn_count
    if fail_count:
        status = "fail"
        status_label = "Fail"
    elif warn_count:
        status = "warn"
        status_label = "Warn"
    else:
        status = "pass"
        status_label = "Pass"

    issue_rows = df[statuses.isin(["fail", "warn"])].head(4)
    top_issues = []
    for _, row in issue_rows.iterrows():
        name = clean_value(row.get("label")) or clean_value(row.get("name")) or clean_value(row.get("column")) or "Check"
        issue = clean_value(row.get("issue")) or clean_value(row.get("missing_columns")) or clean_value(row.get("empty_required_columns")) or "Needs review"
        top_issues.append(
            {
                "label": name,
                "status": str(row.get("status", "")).upper(),
                "issue": issue,
            }
        )

    summary = (
        f"{label}: {status_label.upper()} · {pass_count} pass"
        f"{f', {warn_count} warn' if warn_count else ''}"
        f"{f', {fail_count} fail' if fail_count else ''}"
    )

    return {
        "label": label,
        "status": status,
        "status_label": status_label,
        "row_count": int(len(df)),
        "pass_count": pass_count,
        "warn_count": warn_count,
        "fail_count": fail_count,
        "issue_count": issue_count,
        "summary": summary,
        "top_issues": top_issues,
    }


def dashboard_audit_summaries() -> dict[str, Any]:
    return {
        "stats_audit": summarize_audit_csv(LATEST_FILES["stats_audit_csv"], "Stats audit"),
        "artifact_validation": summarize_audit_csv(LATEST_FILES["artifact_validation_csv"], "Artifact validation"),
    }


def read_bankroll_settings(username: str | None = None) -> dict[str, Any]:
    username = username or get_legacy_username()
    artifact_key = user_artifact_key(username, "bankroll_settings_json")
    settings_path = user_bankroll_settings_path(username)

    try:
        content_text = read_artifact_text(artifact_key)
        if content_text:
            loaded_settings = json.loads(content_text)
            settings = DEFAULT_BANKROLL_SETTINGS.copy()
            settings.update(loaded_settings)
            return settings
    except Exception:
        pass

    if not settings_path.exists():
        return DEFAULT_BANKROLL_SETTINGS.copy()

    try:
        loaded_settings = json.loads(settings_path.read_text())
    except json.JSONDecodeError:
        return DEFAULT_BANKROLL_SETTINGS.copy()

    settings = DEFAULT_BANKROLL_SETTINGS.copy()
    settings.update(loaded_settings)
    return settings


def save_bankroll_settings(settings: dict[str, Any], username: str | None = None) -> None:
    username = username or get_legacy_username()
    settings_path = user_bankroll_settings_path(username)
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    settings_text = json.dumps(settings, indent=2)
    settings_path.write_text(settings_text, encoding="utf-8")
    upsert_artifact_text_safely(
        user_artifact_key(username, "bankroll_settings_json"),
        "json",
        settings_text,
        source_path=settings_path,
    )


def sync_bankroll_from_bet_log(username: str, bet_log_df: pd.DataFrame | None = None) -> dict[str, Any]:
    """
    Recomputes current bankroll from starting bankroll plus settled bet P/L.
    """
    username = username or get_legacy_username()
    settings = read_bankroll_settings(username)
    working_df = normalize_bet_log_df(bet_log_df if bet_log_df is not None else read_bet_log(username))

    if len(working_df) == 0:
        settled_profit_loss = 0.0
    else:
        settled_df = working_df[working_df["status"] == "Settled"].copy()
        settled_profit_loss = float(
            pd.to_numeric(settled_df["profit_loss_dollars"], errors="coerce").fillna(0).sum()
        )

    starting_bankroll = float(settings.get("starting_bankroll", 0) or 0)
    settings["current_bankroll"] = round(starting_bankroll + settled_profit_loss, 2)
    save_bankroll_settings(settings, username)
    return settings


def read_json_artifact(username: str, artifact_name: str, default_value: Any) -> Any:
    try:
        content_text = read_artifact_text(user_artifact_key(username, artifact_name))
        if content_text:
            loaded_value = json.loads(content_text)
            if isinstance(default_value, dict) and isinstance(loaded_value, dict):
                merged_value = default_value.copy()
                merged_value.update(loaded_value)
                return merged_value
            return loaded_value
    except Exception:
        pass

    return default_value.copy() if isinstance(default_value, dict) else default_value


def save_json_artifact(username: str, artifact_name: str, artifact_type: str, value: Any) -> None:
    artifact_key = user_artifact_key(username, artifact_name)
    try:
        upsert_artifact_text(
            artifact_key,
            artifact_type,
            json.dumps(value, indent=2),
            f"postgres://dashboard_artifacts/{artifact_key}",
        )
        invalidate_artifact_cache(artifact_key)
    except Exception:
        pass


def read_dashboard_preferences(username: str) -> dict[str, Any]:
    preferences = read_json_artifact(username, "dashboard_preferences_json", DEFAULT_DASHBOARD_PREFERENCES)
    preferred_books = preferences.get("preferred_sportsbooks", [])
    if not isinstance(preferred_books, list):
        preferred_books = []

    normalized = {
        **DEFAULT_DASHBOARD_PREFERENCES,
        **preferences,
        "preferred_sportsbooks": [str(book) for book in preferred_books if str(book).strip()],
    }
    normalized["strategy_mode"] = normalize_strategy_mode(normalized.get("strategy_mode"))
    return apply_strategy_profile_defaults(normalized)


def save_dashboard_preferences(username: str, preferences: dict[str, Any]) -> None:
    normalized_preferences = {
        **DEFAULT_DASHBOARD_PREFERENCES,
        **preferences,
        "preferred_sportsbooks": [
            str(book).strip()
            for book in preferences.get("preferred_sportsbooks", [])
            if str(book).strip()
        ],
    }
    normalized_preferences["strategy_mode"] = normalize_strategy_mode(normalized_preferences.get("strategy_mode"))
    normalized_preferences = apply_strategy_profile_defaults(normalized_preferences)
    save_json_artifact(username, "dashboard_preferences_json", "json", normalized_preferences)


def read_pick_states(username: str) -> dict[str, str]:
    states = read_json_artifact(username, "pick_states_json", {})
    if not isinstance(states, dict):
        return {}
    return {str(key): str(value) for key, value in states.items()}


def save_pick_states(username: str, states: dict[str, str]) -> None:
    cleaned_states = {
        str(key): str(value)
        for key, value in states.items()
        if str(value) in {"New", "Viewed", "Added", "Skipped", "Odds Moved", "Lineup Changed"}
    }
    save_json_artifact(username, "pick_states_json", "json", cleaned_states)


def read_bet_log(username: str | None = None) -> pd.DataFrame:
    username = username or get_legacy_username()
    bet_log_path = user_bet_log_path(username)
    artifact_key = user_artifact_key(username, "bet_log_csv")

    try:
        content_text = read_artifact_text(artifact_key)
        if content_text:
            df = pd.read_csv(StringIO(content_text))
        else:
            df = pd.DataFrame()
    except Exception:
        if not bet_log_path.exists():
            df = pd.DataFrame()
        else:
            df = read_local_csv(bet_log_path)

    if len(df) == 0:
        return pd.DataFrame(columns=BET_LOG_COLUMNS)

    for column in BET_LOG_COLUMNS:
        if column not in df.columns:
            df[column] = None

    return df[BET_LOG_COLUMNS].copy()


def run_project_script(script_path: str, extra_args: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(PROJECT_VENV_PYTHON), script_path, *(extra_args or [])],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )


def parse_utc_datetime(value: Any) -> datetime | None:
    if value is None or pd.isna(value):
        return None

    try:
        parsed_value = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None

    if parsed_value.tzinfo is None:
        return parsed_value.replace(tzinfo=timezone.utc)
    return parsed_value.astimezone(timezone.utc)


def format_utc_datetime(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def current_mlb_date_string() -> str:
    try:
        mlb_timezone = ZoneInfo(os.getenv("MLB_DASHBOARD_TIMEZONE", "America/Toronto"))
    except ZoneInfoNotFoundError:
        mlb_timezone = ZoneInfo("UTC")
    return datetime.now(mlb_timezone).date().isoformat()


def expected_completed_results_date() -> str:
    try:
        mlb_timezone = ZoneInfo(os.getenv("MLB_DASHBOARD_TIMEZONE", "America/Toronto"))
    except ZoneInfoNotFoundError:
        mlb_timezone = ZoneInfo("UTC")
    return (datetime.now(mlb_timezone).date() - timedelta(days=1)).isoformat()


def database_freshness_payload() -> dict[str, Any]:
    expected_date = expected_completed_results_date()
    query = text(
        """
        SELECT
            (SELECT MAX(CAST(game_date AS date)) FROM raw_statcast) AS raw_statcast_latest_date,
            (SELECT MAX(CAST(game_date AS date)) FROM game_batter_results) AS game_batter_results_latest_date;
        """
    )
    try:
        with engine.connect() as conn:
            row = conn.execute(query).mappings().one()
    except Exception as error:
        return {
            "available": False,
            "expected_completed_results_date": expected_date,
            "status": "unknown",
            "headline": "Database freshness unavailable",
            "detail": friendly_exception_message(error),
            "raw_statcast_latest_date": None,
            "game_batter_results_latest_date": None,
        }

    raw_latest = str(row["raw_statcast_latest_date"]) if row["raw_statcast_latest_date"] else None
    results_latest = str(row["game_batter_results_latest_date"]) if row["game_batter_results_latest_date"] else None
    stale_sources = [
        label
        for label, latest in [
            ("raw Statcast", raw_latest),
            ("batter results", results_latest),
        ]
        if latest is None or latest < expected_date
    ]

    status = "fresh" if not stale_sources else "stale"
    return {
        "available": True,
        "expected_completed_results_date": expected_date,
        "status": status,
        "headline": "Results database is current" if status == "fresh" else "Results database is behind",
        "detail": (
            f"Latest completed slate expected: {expected_date}."
            if status == "fresh"
            else f"{', '.join(stale_sources)} lag the expected completed slate ({expected_date})."
        ),
        "raw_statcast_latest_date": raw_latest,
        "game_batter_results_latest_date": results_latest,
    }


def filter_to_game_date(df: pd.DataFrame, game_date: str | None = None) -> pd.DataFrame:
    if len(df) == 0 or "game_date" not in df.columns:
        return df

    target_date = game_date or current_mlb_date_string()
    return df[df["game_date"].astype(str) == str(target_date)].copy()


EDGE_REPORT_CORE_COLUMNS = [
    "game_date",
    "batter_name",
    "team",
    "opponent",
    "sportsbook",
    "american_odds",
    "sportsbook_implied_probability_pct",
    "calibrated_hit_probability_pct",
    "model_edge_pct",
]


def dataframe_has_columns(df: pd.DataFrame, columns: list[str] | tuple[str, ...]) -> bool:
    return set(columns).issubset(df.columns)


def has_edge_report_core_schema(df: pd.DataFrame) -> bool:
    return dataframe_has_columns(df, EDGE_REPORT_CORE_COLUMNS)


def get_mlb_schedule(game_date: str) -> dict[str, Any]:
    params = urllib.parse.urlencode(
        {
            "sportId": 1,
            "date": game_date,
            "hydrate": "probablePitcher",
        }
    )
    url = f"{MLB_API_BASE_URL}/schedule?{params}"
    with urllib.request.urlopen(url, timeout=15) as response:
        return json.loads(response.read().decode("utf-8"))


def team_abbreviation_from_schedule(team: dict[str, Any]) -> str | None:
    if not isinstance(team, dict):
        return None
    team_id = team.get("id")
    try:
        normalized_team_id = int(team_id)
    except (TypeError, ValueError):
        normalized_team_id = None

    return (
        team.get("abbreviation")
        or team.get("teamCode")
        or team.get("fileCode")
        or MLB_TEAM_ABBR_BY_ID.get(normalized_team_id)
        or MLB_TEAM_ABBR_BY_NAME.get(str(team.get("name") or ""))
    )


def build_schedule_only_lineup_coverage(game_date: str | None = None) -> pd.DataFrame:
    """
    Builds a lineup-coverage-shaped DataFrame from the MLB schedule.
    This keeps schedule views populated even before/while lineup coverage artifacts exist.
    """
    target_date = game_date or current_mlb_date_string()

    try:
        schedule = get_mlb_schedule(target_date)
    except Exception:
        return pd.DataFrame()

    rows: list[dict[str, Any]] = []
    for date_group in schedule.get("dates", []):
        for game in date_group.get("games", []):
            away_team = game.get("teams", {}).get("away", {}).get("team", {})
            home_team = game.get("teams", {}).get("home", {}).get("team", {})
            rows.append(
                {
                    "game_date": target_date,
                    "game_pk": game.get("gamePk"),
                    "first_pitch_time_utc": game.get("gameDate"),
                    "game_status": game.get("status", {}).get("detailedState"),
                    "away_team": team_abbreviation_from_schedule(away_team),
                    "home_team": team_abbreviation_from_schedule(home_team),
                    "venue_name": game.get("venue", {}).get("name"),
                    "away_lineup_posted": False,
                    "home_lineup_posted": False,
                    "any_lineup_posted": False,
                    "both_lineups_posted": False,
                    "posted_lineup_teams_count": 0,
                    "away_batters_imported": 0,
                    "home_batters_imported": 0,
                }
            )

    return pd.DataFrame(rows)


def read_lineup_coverage_for_game_date(game_date: str | None = None) -> pd.DataFrame:
    target_date = game_date or current_mlb_date_string()
    coverage_df = filter_to_game_date(read_csv(LATEST_FILES["lineup_coverage_csv"]), target_date)
    if len(coverage_df) > 0:
        return coverage_df
    return build_schedule_only_lineup_coverage(target_date)


def latest_artifact_date(df: pd.DataFrame) -> str | None:
    if len(df) == 0 or "game_date" not in df.columns:
        return None
    game_dates = df["game_date"].dropna().astype(str)
    if len(game_dates) == 0:
        return None
    return str(game_dates.max())


def pick_identity(row: dict[str, Any]) -> str:
    return "|".join(
        [
            str(row.get("batter_id") or row.get("batter_name") or ""),
            str(row.get("team") or ""),
            str(row.get("opponent") or ""),
            str(row.get("sportsbook") or ""),
            str(row.get("american_odds") or ""),
        ]
    )


def current_pick_snapshot() -> dict[str, Any]:
    try:
        picks_df = read_csv(LATEST_FILES["recommended_picks_csv"])
    except Exception:
        picks_df = pd.DataFrame()

    if len(picks_df) == 0:
        return {
            "count": 0,
            "keys": [],
            "max_edge_pct": None,
            "top_pick": None,
        }

    records = dataframe_to_records(picks_df)
    keys = sorted(pick_identity(record) for record in records)
    max_edge_pct = None
    top_pick = None

    if "model_edge_pct" in picks_df.columns:
        working_df = picks_df.copy()
        working_df["model_edge_pct"] = pd.to_numeric(working_df["model_edge_pct"], errors="coerce")
        if working_df["model_edge_pct"].notna().any():
            top_row = working_df.sort_values("model_edge_pct", ascending=False).iloc[0]
            max_edge_pct = clean_value(top_row.get("model_edge_pct"))
            top_pick = sanitize_for_json(top_row.where(pd.notnull(top_row), None).to_dict())

    return {
        "count": int(len(picks_df)),
        "keys": keys,
        "max_edge_pct": max_edge_pct,
        "top_pick": top_pick,
    }


def add_alert(
    dedupe_key: str,
    alert_type: str,
    severity: str,
    title: str,
    body: str,
    details: dict[str, Any] | None = None,
    source_job_id: str | None = None,
) -> None:
    try:
        upsert_dashboard_alert(
            alert_id=uuid.uuid4().hex,
            dedupe_key=dedupe_key,
            alert_type=alert_type,
            severity=severity,
            title=title,
            body=body,
            details=sanitize_for_json(details or {}),
            source_job_id=source_job_id,
        )
    except Exception:
        pass


def parse_stdout_line(stdout: str, prefix: str) -> str | None:
    for line in stdout.splitlines():
        if line.startswith(prefix):
            return line.removeprefix(prefix).strip()
    return None


def generate_alerts_for_completed_job(job: dict[str, Any]) -> None:
    job_id = job["job_id"]
    stdout = job.get("stdout") or ""
    stderr = job.get("stderr") or ""
    metadata = job.get("metadata") or {}

    if job.get("status") == "failed":
        add_alert(
            dedupe_key=f"job-failed:{job_id}",
            alert_type="automation_failure",
            severity="high",
            title="Pipeline job failed",
            body=f"{job.get('name')} exited with code {job.get('returncode')}.",
            details={
                "job_id": job_id,
                "script_path": job.get("script_path"),
                "stderr_preview": stderr[:1000],
                "stdout_preview": stdout[:1000],
            },
            source_job_id=job_id,
        )
        return

    trigger_type = parse_stdout_line(stdout, "Trigger:")
    reason = parse_stdout_line(stdout, "Reason:")

    if job.get("script_path") == "scripts/run_if_ready.py" and trigger_type in {"NEW_LINEUPS", "LATE_ODDS_REFRESH"}:
        add_alert(
            dedupe_key=f"lineup-trigger:{job_id}:{trigger_type}",
            alert_type="lineup_trigger",
            severity="medium",
            title="Lineup automation ran",
            body=reason or f"Lineup check trigger: {trigger_type}.",
            details={
                "job_id": job_id,
                "trigger_type": trigger_type,
                "reason": reason,
            },
            source_job_id=job_id,
        )

    generates_picks = job.get("script_path") in {
        "scripts/run_daily_predictions_with_sgo_odds.py",
        "scripts/run_if_ready.py",
    }
    if not generates_picks:
        return

    previous_snapshot = metadata.get("previous_pick_snapshot") or {}
    current_snapshot = current_pick_snapshot()
    current_count = int(current_snapshot.get("count") or 0)

    if current_count > 0:
        add_alert(
            dedupe_key=f"picks-generated:{job_id}",
            alert_type="picks_generated",
            severity="medium",
            title="Recommended picks generated",
            body=f"{current_count} recommended pick(s) are available.",
            details={
                "job_id": job_id,
                "pick_count": current_count,
                "max_edge_pct": current_snapshot.get("max_edge_pct"),
            },
            source_job_id=job_id,
        )

    max_edge_pct = current_snapshot.get("max_edge_pct")
    if max_edge_pct is not None and float(max_edge_pct) >= 6:
        top_pick = current_snapshot.get("top_pick") or {}
        add_alert(
            dedupe_key=f"high-edge:{job_id}",
            alert_type="high_edge_pick",
            severity="high",
            title="High-edge pick found",
            body=(
                f"{top_pick.get('batter_name', 'Top pick')} has a "
                f"{float(max_edge_pct):.1f}% model edge."
            ),
            details={
                "job_id": job_id,
                "max_edge_pct": max_edge_pct,
                "top_pick": top_pick,
            },
            source_job_id=job_id,
        )

    previous_keys = set(previous_snapshot.get("keys") or [])
    current_keys = set(current_snapshot.get("keys") or [])
    added_keys = sorted(current_keys - previous_keys)
    removed_keys = sorted(previous_keys - current_keys)

    if previous_keys and (added_keys or removed_keys):
        add_alert(
            dedupe_key=f"pick-changes:{job_id}",
            alert_type="pick_changes",
            severity="medium",
            title="Recommended picks changed",
            body=f"{len(added_keys)} added, {len(removed_keys)} removed after the latest refresh.",
            details={
                "job_id": job_id,
                "added_count": len(added_keys),
                "removed_count": len(removed_keys),
                "added_keys": added_keys[:12],
                "removed_keys": removed_keys[:12],
            },
            source_job_id=job_id,
        )


def get_pipeline_job(job_id: str) -> dict[str, Any] | None:
    with PIPELINE_JOBS_LOCK:
        job = PIPELINE_JOBS.get(job_id)
        if job:
            return job.copy()

    try:
        return read_pipeline_job(job_id)
    except Exception:
        return None


def list_pipeline_jobs() -> list[dict[str, Any]]:
    with PIPELINE_JOBS_LOCK:
        jobs = [job.copy() for job in PIPELINE_JOBS.values()]

    try:
        persisted_jobs = list_pipeline_job_history(limit=10)
    except Exception:
        persisted_jobs = []

    jobs_by_id = {job["job_id"]: job for job in persisted_jobs}
    jobs_by_id.update({job["job_id"]: job for job in jobs})

    return sorted(
        jobs_by_id.values(),
        key=lambda job: str(job.get("started_at_utc") or ""),
        reverse=True,
    )


def start_pipeline_job(
    job_name: str,
    script_path: str,
    extra_args: list[str] | None = None,
    metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    job_id = uuid.uuid4().hex[:12]
    args = extra_args or []
    job_metadata = metadata.copy() if metadata else {}

    if script_path in {"scripts/run_daily_predictions_with_sgo_odds.py", "scripts/run_if_ready.py"}:
        job_metadata["previous_pick_snapshot"] = current_pick_snapshot()

    job = {
        "job_id": job_id,
        "name": job_name,
        "status": "running",
        "script_path": script_path,
        "args": args,
        "metadata": job_metadata,
        "returncode": None,
        "stdout": "",
        "stderr": "",
        "started_at_utc": format_utc_datetime(datetime.now(timezone.utc)),
        "finished_at_utc": None,
    }

    with PIPELINE_JOBS_LOCK:
        PIPELINE_JOBS[job_id] = job
    try:
        upsert_pipeline_job(job)
    except Exception:
        pass

    def run_job():
        result = run_project_script(script_path, args)
        with PIPELINE_JOBS_LOCK:
            current_job = PIPELINE_JOBS[job_id]
            current_job["returncode"] = result.returncode
            current_job["stdout"] = result.stdout
            current_job["stderr"] = result.stderr
            current_job["status"] = "complete" if result.returncode == 0 else "failed"
            current_job["finished_at_utc"] = format_utc_datetime(datetime.now(timezone.utc))
            job_snapshot = current_job.copy()
        try:
            upsert_pipeline_job(job_snapshot)
        except Exception:
            pass
        generate_alerts_for_completed_job(job_snapshot)

    thread = threading.Thread(target=run_job, name=f"pipeline-job-{job_id}", daemon=True)
    thread.start()
    return job.copy()


def env_flag_enabled(name: str, default: bool = False) -> bool:
    value = os.getenv(name)

    if value is None or value == "":
        return default

    return value.strip().lower() in {"1", "true", "yes", "on"}


def app_schedulers_enabled_by_default() -> bool:
    railway_runtime = bool(os.getenv("RAILWAY_ENVIRONMENT") or os.getenv("RAILWAY_PROJECT_ID"))
    return env_flag_enabled("ENABLE_APP_SCHEDULERS", railway_runtime)


def get_lineup_scheduler_interval_seconds() -> int:
    configured_value = os.getenv("LINEUP_CHECK_INTERVAL_SECONDS", "900")

    try:
        interval_seconds = int(configured_value)
    except ValueError:
        interval_seconds = 900

    return max(300, interval_seconds)


def lineup_scheduler_should_run() -> bool:
    default_enabled = app_schedulers_enabled_by_default()
    return env_flag_enabled("ENABLE_LINEUP_SCHEDULER", default_enabled)


def pipeline_job_is_running(script_paths: set[str] | None = None) -> bool:
    with PIPELINE_JOBS_LOCK:
        jobs = list(PIPELINE_JOBS.values())

    for job in jobs:
        if job.get("status") != "running":
            continue
        if script_paths is None or job.get("script_path") in script_paths:
            return True

    return False


def update_lineup_scheduler_state(**updates: Any) -> None:
    with LINEUP_SCHEDULER_LOCK:
        LINEUP_SCHEDULER_STATE.update(updates)


def get_lineup_scheduler_state() -> dict[str, Any]:
    with LINEUP_SCHEDULER_LOCK:
        return LINEUP_SCHEDULER_STATE.copy()


def lineup_scheduler_loop(interval_seconds: int, initial_delay_seconds: int) -> None:
    if initial_delay_seconds > 0:
        time.sleep(initial_delay_seconds)

    watched_scripts = {
        "scripts/run_if_ready.py",
        "scripts/run_daily_predictions_with_sgo_odds.py",
        "scripts/run_daily_update.py",
    }

    while True:
        try:
            if pipeline_job_is_running(watched_scripts):
                update_lineup_scheduler_state(
                    last_skipped_at_utc=format_utc_datetime(datetime.now(timezone.utc)),
                    last_error=None,
                )
            else:
                run_date = current_mlb_date_string()
                job = start_pipeline_job(
                    "Scheduled lineup readiness check",
                    "scripts/run_if_ready.py",
                    ["--date", run_date],
                    {"date": run_date, "scheduled": True},
                )
                update_lineup_scheduler_state(
                    last_started_at_utc=job.get("started_at_utc"),
                    last_error=None,
                )
        except Exception as error:
            update_lineup_scheduler_state(last_error=str(error))

        time.sleep(interval_seconds)


def maybe_start_lineup_scheduler() -> None:
    enabled = lineup_scheduler_should_run()
    interval_seconds = get_lineup_scheduler_interval_seconds()
    update_lineup_scheduler_state(
        enabled=enabled,
        interval_seconds=interval_seconds,
    )

    if not enabled:
        return

    if get_lineup_scheduler_state().get("running"):
        return

    try:
        initial_delay_seconds = int(os.getenv("LINEUP_SCHEDULER_INITIAL_DELAY_SECONDS", "60"))
    except ValueError:
        initial_delay_seconds = 60

    update_lineup_scheduler_state(running=True, last_error=None)
    thread = threading.Thread(
        target=lineup_scheduler_loop,
        args=(interval_seconds, max(0, initial_delay_seconds)),
        name="lineup-readiness-scheduler",
        daemon=True,
    )
    thread.start()


def get_results_catchup_interval_seconds() -> int:
    configured_value = os.getenv("RESULTS_CATCHUP_INTERVAL_SECONDS", "3600")

    try:
        interval_seconds = int(configured_value)
    except ValueError:
        interval_seconds = 3600

    return max(900, interval_seconds)


def results_catchup_should_run() -> bool:
    default_enabled = app_schedulers_enabled_by_default()
    return env_flag_enabled("ENABLE_RESULTS_CATCHUP_SCHEDULER", default_enabled)


def update_results_catchup_scheduler_state(**updates: Any) -> None:
    with RESULTS_CATCHUP_SCHEDULER_LOCK:
        RESULTS_CATCHUP_SCHEDULER_STATE.update(updates)


def get_results_catchup_scheduler_state() -> dict[str, Any]:
    with RESULTS_CATCHUP_SCHEDULER_LOCK:
        return RESULTS_CATCHUP_SCHEDULER_STATE.copy()


def results_catchup_scheduler_loop(interval_seconds: int, initial_delay_seconds: int) -> None:
    if initial_delay_seconds > 0:
        time.sleep(initial_delay_seconds)

    watched_scripts = {
        "scripts/catch_up_missing_results.py",
        "scripts/run_daily_update.py",
        "scripts/rebuild_derived_tables.py",
        "scripts/run_daily_predictions_with_sgo_odds.py",
    }

    while True:
        try:
            if pipeline_job_is_running(watched_scripts):
                update_results_catchup_scheduler_state(
                    results_catchup_last_skipped_at_utc=format_utc_datetime(datetime.now(timezone.utc)),
                    results_catchup_last_error=None,
                )
            else:
                job = start_pipeline_job(
                    "Completed results catch-up",
                    "scripts/catch_up_missing_results.py",
                    ["--only-if-missing-results"],
                    {"scheduled": True},
                )
                update_results_catchup_scheduler_state(
                    results_catchup_last_started_at_utc=job.get("started_at_utc"),
                    results_catchup_last_error=None,
                )
        except Exception as error:
            update_results_catchup_scheduler_state(results_catchup_last_error=str(error))

        time.sleep(interval_seconds)


def maybe_start_results_catchup_scheduler() -> None:
    enabled = results_catchup_should_run()
    interval_seconds = get_results_catchup_interval_seconds()
    update_results_catchup_scheduler_state(
        results_catchup_enabled=enabled,
        results_catchup_interval_seconds=interval_seconds,
    )

    if not enabled:
        return

    if get_results_catchup_scheduler_state().get("results_catchup_running"):
        return

    try:
        initial_delay_seconds = int(os.getenv("RESULTS_CATCHUP_INITIAL_DELAY_SECONDS", "180"))
    except ValueError:
        initial_delay_seconds = 180

    update_results_catchup_scheduler_state(results_catchup_running=True, results_catchup_last_error=None)
    thread = threading.Thread(
        target=results_catchup_scheduler_loop,
        args=(interval_seconds, max(0, initial_delay_seconds)),
        name="completed-results-catchup-scheduler",
        daemon=True,
    )
    thread.start()


def get_weekly_model_retrain_interval_seconds() -> int:
    configured_value = os.getenv("WEEKLY_MODEL_RETRAIN_CHECK_INTERVAL_SECONDS", "600")

    try:
        interval_seconds = int(configured_value)
    except ValueError:
        interval_seconds = 600

    return max(300, interval_seconds)


def weekly_model_retrain_should_run() -> bool:
    default_enabled = app_schedulers_enabled_by_default()
    return env_flag_enabled("ENABLE_WEEKLY_MODEL_RETRAIN_SCHEDULER", default_enabled)


def get_weekly_model_retrain_timezone() -> ZoneInfo:
    configured_timezone = os.getenv("WEEKLY_MODEL_RETRAIN_TIMEZONE", "America/Toronto")
    try:
        return ZoneInfo(configured_timezone)
    except ZoneInfoNotFoundError:
        return ZoneInfo("UTC")


def get_weekly_model_retrain_schedule() -> tuple[int, int, str]:
    configured_hour = os.getenv("WEEKLY_MODEL_RETRAIN_HOUR_LOCAL", "9")
    configured_minute = os.getenv("WEEKLY_MODEL_RETRAIN_MINUTE_LOCAL", "15")
    timezone_name = os.getenv("WEEKLY_MODEL_RETRAIN_TIMEZONE", "America/Toronto")

    try:
        hour = int(configured_hour)
    except ValueError:
        hour = 9

    try:
        minute = int(configured_minute)
    except ValueError:
        minute = 15

    return max(0, min(23, hour)), max(0, min(59, minute)), timezone_name


def model_retrain_week_key(now_local: datetime) -> str:
    iso_year, iso_week, _ = now_local.isocalendar()
    return f"{iso_year}-W{iso_week:02d}"


def weekly_model_retrain_due(
    now_local: datetime,
    last_run_week: str | None,
    scheduled_hour: int,
    scheduled_minute: int,
) -> tuple[bool, str]:
    week_key = model_retrain_week_key(now_local)

    if last_run_week == week_key:
        return False, "Weekly model retrain already started this week."

    if now_local.weekday() != 0:
        return False, "Weekly model retrain only starts on Monday."

    scheduled_time = now_local.replace(
        hour=scheduled_hour,
        minute=scheduled_minute,
        second=0,
        microsecond=0,
    )

    if now_local < scheduled_time:
        return False, f"Waiting until {scheduled_time.strftime('%I:%M %p %Z')}."

    return True, "Weekly model retrain window is open."


def pipeline_history_has_weekly_retrain(week_key: str) -> bool:
    try:
        jobs = list_pipeline_job_history(limit=50)
    except Exception:
        return False

    for job in jobs:
        metadata = job.get("metadata") or {}
        if (
            job.get("script_path") == "scripts/run_weekly_model_retrain.py"
            and metadata.get("scheduled")
            and metadata.get("week") == week_key
        ):
            return True

    return False


def update_weekly_model_retrain_scheduler_state(**updates: Any) -> None:
    with WEEKLY_MODEL_RETRAIN_SCHEDULER_LOCK:
        WEEKLY_MODEL_RETRAIN_SCHEDULER_STATE.update(updates)


def get_weekly_model_retrain_scheduler_state() -> dict[str, Any]:
    with WEEKLY_MODEL_RETRAIN_SCHEDULER_LOCK:
        return WEEKLY_MODEL_RETRAIN_SCHEDULER_STATE.copy()


def weekly_model_retrain_scheduler_loop(interval_seconds: int, initial_delay_seconds: int) -> None:
    if initial_delay_seconds > 0:
        time.sleep(initial_delay_seconds)

    watched_scripts = {
        "scripts/run_weekly_model_retrain.py",
        "scripts/train_batter_hit_matchup_model.py",
        "scripts/rebuild_derived_tables.py",
        "scripts/run_daily_update.py",
    }

    while True:
        try:
            scheduled_hour, scheduled_minute, configured_timezone = get_weekly_model_retrain_schedule()
            local_timezone = get_weekly_model_retrain_timezone()
            now_local = datetime.now(local_timezone)
            week_key = model_retrain_week_key(now_local)
            state = get_weekly_model_retrain_scheduler_state()
            last_run_week = state.get("model_retrain_last_run_week")

            if pipeline_history_has_weekly_retrain(week_key):
                update_weekly_model_retrain_scheduler_state(
                    model_retrain_last_run_week=week_key,
                    model_retrain_last_error=None,
                )
            else:
                due, reason = weekly_model_retrain_due(
                    now_local,
                    str(last_run_week) if last_run_week else None,
                    scheduled_hour,
                    scheduled_minute,
                )

                if not due:
                    update_weekly_model_retrain_scheduler_state(
                        model_retrain_last_skipped_at_utc=format_utc_datetime(datetime.now(timezone.utc)),
                        model_retrain_last_error=None,
                    )
                elif pipeline_job_is_running(watched_scripts):
                    update_weekly_model_retrain_scheduler_state(
                        model_retrain_last_skipped_at_utc=format_utc_datetime(datetime.now(timezone.utc)),
                        model_retrain_last_error="Skipped weekly retrain because another model or data job is running.",
                    )
                else:
                    job = start_pipeline_job(
                        "Scheduled weekly model retrain",
                        "scripts/run_weekly_model_retrain.py",
                        [],
                        {
                            "scheduled": True,
                            "week": week_key,
                            "timezone": configured_timezone,
                            "scheduled_time_local": f"{scheduled_hour:02d}:{scheduled_minute:02d}",
                            "reason": reason,
                        },
                    )
                    update_weekly_model_retrain_scheduler_state(
                        model_retrain_last_started_at_utc=job.get("started_at_utc"),
                        model_retrain_last_run_week=week_key,
                        model_retrain_last_error=None,
                    )
        except Exception as error:
            update_weekly_model_retrain_scheduler_state(model_retrain_last_error=str(error))

        time.sleep(interval_seconds)


def maybe_start_weekly_model_retrain_scheduler() -> None:
    enabled = weekly_model_retrain_should_run()
    interval_seconds = get_weekly_model_retrain_interval_seconds()
    scheduled_hour, scheduled_minute, configured_timezone = get_weekly_model_retrain_schedule()
    update_weekly_model_retrain_scheduler_state(
        model_retrain_enabled=enabled,
        model_retrain_interval_seconds=interval_seconds,
        model_retrain_timezone=configured_timezone,
        model_retrain_scheduled_time=f"Monday {scheduled_hour:02d}:{scheduled_minute:02d}",
    )

    if not enabled:
        return

    if get_weekly_model_retrain_scheduler_state().get("model_retrain_running"):
        return

    try:
        initial_delay_seconds = int(os.getenv("WEEKLY_MODEL_RETRAIN_INITIAL_DELAY_SECONDS", "120"))
    except ValueError:
        initial_delay_seconds = 120

    update_weekly_model_retrain_scheduler_state(model_retrain_running=True, model_retrain_last_error=None)
    thread = threading.Thread(
        target=weekly_model_retrain_scheduler_loop,
        args=(interval_seconds, max(0, initial_delay_seconds)),
        name="weekly-model-retrain-scheduler",
        daemon=True,
    )
    thread.start()


def build_lineup_watch_rows(coverage_df: pd.DataFrame) -> list[dict[str, Any]]:
    if len(coverage_df) == 0:
        return []

    now_utc = datetime.now(timezone.utc)
    watch_rows = []

    for _, row in coverage_df.iterrows():
        first_pitch = parse_utc_datetime(row.get("first_pitch_time_utc"))
        away_posted = bool(row.get("away_lineup_posted"))
        home_posted = bool(row.get("home_lineup_posted"))
        both_posted = away_posted and home_posted
        minutes_to_first_pitch = (
            round((first_pitch - now_utc).total_seconds() / 60)
            if first_pitch
            else None
        )
        watch_window_start = (
            first_pitch - pd.Timedelta(hours=4).to_pytimedelta()
            if first_pitch
            else None
        )
        expected_posting_start = (
            first_pitch - pd.Timedelta(hours=3).to_pytimedelta()
            if first_pitch
            else None
        )
        expected_posting_end = (
            first_pitch - pd.Timedelta(hours=2).to_pytimedelta()
            if first_pitch
            else None
        )

        if both_posted:
            watch_status = "Ready"
            priority = "Complete"
            recommended_action = "Generate picks when odds are current."
        elif minutes_to_first_pitch is None:
            watch_status = "Unknown"
            priority = "Watch"
            recommended_action = "Check schedule data."
        elif minutes_to_first_pitch <= 0:
            watch_status = "Started"
            priority = "Review"
            recommended_action = "Lineups were still incomplete at first pitch."
        elif minutes_to_first_pitch <= 90:
            watch_status = "Urgent"
            priority = "High"
            recommended_action = "Check every 10 minutes until both lineups post."
        elif minutes_to_first_pitch <= 240:
            watch_status = "Lineup window"
            priority = "Medium"
            recommended_action = "Check again in 20 to 30 minutes."
        else:
            watch_status = "Scheduled"
            priority = "Low"
            recommended_action = "Wait until four hours before first pitch."

        watch_rows.append(
            {
                "game_date": clean_value(row.get("game_date")),
                "game_pk": clean_value(row.get("game_pk")),
                "away_team": clean_value(row.get("away_team")),
                "home_team": clean_value(row.get("home_team")),
                "first_pitch_time_utc": format_utc_datetime(first_pitch),
                "minutes_to_first_pitch": minutes_to_first_pitch,
                "watch_window_start_utc": format_utc_datetime(watch_window_start),
                "expected_posting_start_utc": format_utc_datetime(expected_posting_start),
                "expected_posting_end_utc": format_utc_datetime(expected_posting_end),
                "away_lineup_posted": away_posted,
                "home_lineup_posted": home_posted,
                "both_lineups_posted": both_posted,
                "watch_status": watch_status,
                "priority": priority,
                "recommended_action": recommended_action,
            }
        )

    priority_order = {"High": 0, "Medium": 1, "Review": 2, "Low": 3, "Complete": 4, "Watch": 5}
    return sorted(
        watch_rows,
        key=lambda item: (
            priority_order.get(str(item["priority"]), 99),
            item["minutes_to_first_pitch"] if item["minutes_to_first_pitch"] is not None else 99999,
        ),
    )


def deployment_metadata() -> dict[str, Any]:
    environment_name = os.getenv("APP_ENV")
    if not environment_name:
        if env_flag_enabled("SELF_HOSTED"):
            environment_name = "self-hosted"
        elif os.getenv("RAILWAY_ENVIRONMENT"):
            environment_name = "railway"
        else:
            environment_name = "local"

    return {
        "environment": environment_name,
        "project_id": os.getenv("RAILWAY_PROJECT_ID"),
        "service_id": os.getenv("RAILWAY_SERVICE_ID"),
        "service_name": os.getenv("RAILWAY_SERVICE_NAME"),
        "environment_name": os.getenv("RAILWAY_ENVIRONMENT_NAME"),
        "deployment_id": os.getenv("RAILWAY_DEPLOYMENT_ID"),
        "git_commit_sha": os.getenv("RAILWAY_GIT_COMMIT_SHA") or os.getenv("GIT_COMMIT_SHA"),
        "git_branch": os.getenv("RAILWAY_GIT_BRANCH") or os.getenv("GIT_BRANCH"),
        "public_domain": os.getenv("RAILWAY_PUBLIC_DOMAIN") or os.getenv("RAILWAY_STATIC_URL"),
        "configured_builder": "Dockerfile",
        "healthcheck_path": "/api/health",
        "port": os.getenv("PORT"),
        "auth_enabled": auth_is_enabled(),
    }


def durable_artifact_storage_required() -> bool:
    default_required = bool(os.getenv("RAILWAY_ENVIRONMENT") or env_flag_enabled("SELF_HOSTED"))
    return env_flag_enabled("REQUIRE_DURABLE_ARTIFACT_STORAGE", default_required)


def upsert_artifact_text_safely(
    artifact_key: str,
    artifact_type: str,
    content_text: str,
    source_path: Path | None = None,
) -> None:
    try:
        upsert_artifact_text(artifact_key, artifact_type, content_text, source_path=source_path)
        invalidate_artifact_cache(artifact_key)
    except Exception as error:
        if durable_artifact_storage_required():
            raise RuntimeError(f"Could not persist {artifact_key} to durable artifact storage.") from error


def save_bet_log(df: pd.DataFrame, username: str | None = None) -> None:
    username = username or get_legacy_username()
    bet_log_path = user_bet_log_path(username)
    artifact_key = user_artifact_key(username, "bet_log_csv")
    bet_log_path.parent.mkdir(parents=True, exist_ok=True)

    if len(df) == 0:
        empty_df = pd.DataFrame(columns=BET_LOG_COLUMNS)
        csv_text = empty_df.to_csv(index=False)
        bet_log_path.write_text(csv_text, encoding="utf-8")
        invalidate_local_file_cache(bet_log_path)
        clear_bet_log_enrichment_cache()
        upsert_artifact_text_safely(artifact_key, "csv", csv_text, source_path=bet_log_path)
        return

    for column in BET_LOG_COLUMNS:
        if column not in df.columns:
            df[column] = None

    csv_text = df[BET_LOG_COLUMNS].to_csv(index=False)
    bet_log_path.write_text(csv_text, encoding="utf-8")
    invalidate_local_file_cache(bet_log_path)
    clear_bet_log_enrichment_cache()
    upsert_artifact_text_safely(artifact_key, "csv", csv_text, source_path=bet_log_path)


def settle_bet_log_for_user(username: str, use_all_results: bool = True) -> dict[str, Any]:
    """
    Settles one user's artifact-backed bet log and persists the updated log.
    """
    username = username or get_legacy_username()
    bet_log_path = user_bet_log_path(username)

    current_df = normalize_bet_log_df(read_bet_log(username))
    save_bet_log(current_df, username)

    settle_args = ["--bet-log-path", str(bet_log_path)]
    if use_all_results:
        settle_args.append("--all-results")

    result = run_project_script("scripts/settle_bet_log.py", settle_args)
    if result.returncode != 0:
        raise RuntimeError(result.stderr or result.stdout or "Bet settlement failed.")

    if bet_log_path.exists():
        settled_df = normalize_bet_log_df(pd.read_csv(bet_log_path))
    else:
        settled_df = current_df

    # Enrich settled rows with model-context fields (probabilities, edges,
    # lineup_bucket, portfolio rules, opposing pitcher, etc.) so the on-disk
    # CSV is the source of truth for downstream audits.
    settled_df = enrich_bet_log_model_context(settled_df)
    save_bet_log(settled_df, username)
    settings = sync_bankroll_from_bet_log(username, settled_df)

    return {
        "stdout": result.stdout,
        "stderr": result.stderr,
        "summary": summarize_bet_log(settled_df),
        "rows": dataframe_to_records(settled_df),
        "bankroll_settings": settings,
    }


def ensure_user_state(username: str) -> None:
    """
    Creates fresh private bankroll and bet-log files for a newly added dashboard user.
    """
    if uses_legacy_user_storage(username):
        return

    settings_path = user_bankroll_settings_path(username)
    bet_log_path = user_bet_log_path(username)

    if not settings_path.exists():
        try:
            if read_artifact_text(user_artifact_key(username, "bankroll_settings_json")) is None:
                save_bankroll_settings(DEFAULT_BANKROLL_SETTINGS.copy(), username)
        except Exception:
            save_bankroll_settings(DEFAULT_BANKROLL_SETTINGS.copy(), username)

    if not bet_log_path.exists():
        try:
            if read_artifact_text(user_artifact_key(username, "bet_log_csv")) is None:
                save_bet_log(pd.DataFrame(columns=BET_LOG_COLUMNS), username)
        except Exception:
            save_bet_log(pd.DataFrame(columns=BET_LOG_COLUMNS), username)


def american_odds_profit_on_one_unit(american_odds: float) -> float:
    odds = float(american_odds)
    if odds > 0:
        return odds / 100
    if odds < 0:
        return 100 / abs(odds)
    return 0.0


def calculate_bet_profit_loss(status: str, result: str, american_odds: float, stake_dollars: float) -> float:
    if status != "Settled":
        return 0.0
    if result == "Win":
        return american_odds_profit_on_one_unit(american_odds) * stake_dollars
    if result == "Loss":
        return -stake_dollars
    if result == "Push/Void":
        return 0.0
    return 0.0


# --- Normalization helpers for bet log ---
def normalize_market_value(value: Any) -> str:
    text_value = str(value).strip().lower()
    market_aliases = {
        "": "over_hits",
        "hits": "over_hits",
        "hit": "over_hits",
        "batter_hits": "over_hits",
        "over 0.5 hits": "over_hits",
        "over_hits": "over_hits",
    }
    return market_aliases.get(text_value, text_value)


def normalize_date_string(value: Any) -> str:
    text_value = str(value).strip()
    if not text_value or text_value.lower() in {"nan", "nat", "none"}:
        return ""

    if (
        len(text_value) >= 10
        and text_value[4] == "-"
        and text_value[7] == "-"
        and (len(text_value) == 10 or text_value[10] in {" ", "T"})
    ):
        date_prefix = text_value[:10]
        if (
            date_prefix[:4].isdigit()
            and date_prefix[5:7].isdigit()
            and date_prefix[8:10].isdigit()
        ):
            return date_prefix

    try:
        return datetime.fromisoformat(text_value.replace("Z", "+00:00")).date().isoformat()
    except Exception:
        try:
            return pd.to_datetime(text_value, errors="raise").strftime("%Y-%m-%d")
        except Exception:
            return text_value


def normalize_optional_text(value: Any) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except TypeError:
        pass
    text_value = str(value).strip()
    return "" if text_value.lower() == "nan" else text_value


def normalize_bet_log_df(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame(columns=BET_LOG_COLUMNS)

    working_df = df.copy()

    for column in BET_LOG_COLUMNS:
        if column not in working_df.columns:
            working_df[column] = None

    working_df["bet_date"] = working_df["bet_date"].apply(normalize_date_string)
    working_df["game_date"] = working_df["game_date"].apply(normalize_date_string)
    working_df["game_pk"] = (
        pd.to_numeric(working_df["game_pk"], errors="coerce")
        .apply(lambda value: "" if pd.isna(value) else str(int(value)))
    )
    working_df["batter_id"] = (
        pd.to_numeric(working_df["batter_id"], errors="coerce")
        .apply(lambda value: "" if pd.isna(value) else str(int(value)))
    )
    working_df["batter_name"] = working_df["batter_name"].astype(str).str.strip()
    working_df["team"] = working_df["team"].astype(str).str.strip().str.upper()
    working_df["opponent"] = working_df["opponent"].astype(str).str.strip().str.upper()
    working_df["sportsbook"] = working_df["sportsbook"].astype(str).str.strip()
    working_df["market"] = working_df["market"].apply(normalize_market_value)
    for column in [
        "prediction_model_variant",
        "lineup_bucket_model_used",
        "data_quality_flag",
        "batting_order",
        "opposing_starting_pitcher_name",
        "batter_stand",
        "matchup_batter_stand",
        "opposing_starting_pitcher_throws",
        "notes",
    ]:
        working_df[column] = working_df[column].apply(normalize_optional_text)

    for column in ["line", "american_odds", "stake_units", "stake_dollars", "profit_loss_dollars"]:
        working_df[column] = pd.to_numeric(working_df[column], errors="coerce").fillna(0)

    for column in [
        "global_calibrated_hit_probability_pct",
        "global_raw_hit_probability_pct",
        "calibrated_hit_probability_pct",
        "blended_hit_probability_pct",
        "raw_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "model_edge_pct",
        "raw_model_edge_pct",
    ]:
        working_df[column] = pd.to_numeric(working_df[column], errors="coerce")

    working_df["status"] = working_df["status"].astype(str).str.strip().replace({"": "Pending"})
    working_df["result"] = working_df["result"].astype(str).str.strip().replace({"": "Pending"})
    working_df["strategy_mode"] = working_df["strategy_mode"].apply(normalize_bet_strategy_mode)

    working_df.loc[working_df["line"] == 0, "line"] = 0.5
    return working_df[BET_LOG_COLUMNS].copy()


def bet_log_identity_key(row: pd.Series | dict[str, Any]) -> str:
    getter = row.get if isinstance(row, dict) else row.get
    batter_value = clean_value(getter("batter_id")) or clean_value(getter("batter_name")) or ""
    line_value = pd.to_numeric(pd.Series([getter("line")]), errors="coerce").iloc[0]
    odds_value = pd.to_numeric(pd.Series([getter("american_odds")]), errors="coerce").iloc[0]
    return "|".join(
        [
            str(clean_value(getter("game_date")) or ""),
            str(batter_value),
            str(clean_value(getter("team")) or ""),
            str(clean_value(getter("sportsbook")) or ""),
            str(clean_value(getter("market")) or "over_hits"),
            str(0.5 if pd.isna(line_value) or float(line_value) == 0 else float(line_value)),
            str(0 if pd.isna(odds_value) else int(float(odds_value))),
        ]
    )


def bet_log_matchup_key(row: pd.Series | dict[str, Any]) -> str:
    getter = row.get if isinstance(row, dict) else row.get
    batter_value = clean_value(getter("batter_id")) or clean_value(getter("batter_name")) or ""
    line_value = pd.to_numeric(pd.Series([getter("line")]), errors="coerce").iloc[0]
    return "|".join(
        [
            str(clean_value(getter("game_date")) or ""),
            str(batter_value),
            str(clean_value(getter("team")) or ""),
            str(clean_value(getter("opponent")) or ""),
            str(clean_value(getter("market")) or "over_hits"),
            str(0.5 if pd.isna(line_value) or float(line_value) == 0 else float(line_value)),
        ]
    )


def summarize_bet_log(df: pd.DataFrame) -> dict[str, Any]:
    if len(df) == 0:
        return {
            "logged_bets": 0,
            "pending_bets": 0,
            "settled_bets": 0,
            "pending_exposure": 0.0,
            "settled_profit_loss": 0.0,
            "settled_roi_pct": 0.0,
        }

    working_df = df.copy()
    for column in ["stake_dollars", "profit_loss_dollars"]:
        working_df[column] = pd.to_numeric(working_df[column], errors="coerce").fillna(0)

    settled_df = working_df[working_df["status"] == "Settled"].copy()
    pending_df = working_df[working_df["status"] == "Pending"].copy()

    settled_profit_loss = float(settled_df["profit_loss_dollars"].sum())
    settled_staked = float(settled_df["stake_dollars"].sum())
    pending_exposure = float(pending_df["stake_dollars"].sum())
    settled_roi_pct = settled_profit_loss / settled_staked * 100 if settled_staked else 0.0

    return {
        "logged_bets": int(len(working_df)),
        "pending_bets": int(len(pending_df)),
        "settled_bets": int(len(settled_df)),
        "pending_exposure": pending_exposure,
        "settled_profit_loss": settled_profit_loss,
        "settled_roi_pct": settled_roi_pct,
    }


def summarize_group_performance(df: pd.DataFrame, group_column: str) -> list[dict[str, Any]]:
    if len(df) == 0 or group_column not in df.columns:
        return []

    rows = []
    for group_value, group_df in df.groupby(group_column, dropna=False):
        settled_df = group_df[group_df["status"].astype(str) == "Settled"].copy()
        pending_df = group_df[group_df["status"].astype(str) == "Pending"].copy()
        stake_total = float(settled_df["stake_dollars"].sum()) if "stake_dollars" in settled_df.columns else 0.0
        profit_loss = float(settled_df["profit_loss_dollars"].sum()) if "profit_loss_dollars" in settled_df.columns else 0.0
        pending_exposure = float(pending_df["stake_dollars"].sum()) if "stake_dollars" in pending_df.columns else 0.0
        wins = int((settled_df["result"].astype(str) == "Win").sum()) if "result" in settled_df.columns else 0
        settled_count = int(len(settled_df))
        rows.append(
            {
                "group": clean_value(group_value),
                "bets": int(len(group_df)),
                "settled_bets": settled_count,
                "pending_bets": int(len(pending_df)),
                "wins": wins,
                "win_rate_pct": wins / settled_count * 100 if settled_count else None,
                "stake_dollars": stake_total,
                "profit_loss_dollars": profit_loss,
                "roi_pct": profit_loss / stake_total * 100 if stake_total else None,
                "pending_exposure_dollars": pending_exposure,
            }
        )

    return sorted(rows, key=lambda row: row["profit_loss_dollars"] or 0, reverse=True)


def summarize_strategy_performance(df: pd.DataFrame) -> list[dict[str, Any]]:
    if len(df) == 0:
        return []

    working_df = normalize_bet_log_df(df)
    return summarize_group_performance(working_df, "strategy_mode")


def _clean_group_text(value: Any) -> str:
    text_value = str(clean_value(value) or "").strip()
    return "" if text_value.lower() == "nan" else text_value


def _group_date(row: pd.Series | dict[str, Any]) -> str:
    getter = row.get if isinstance(row, dict) else row.get
    return normalize_date_string(getter("game_date")) or normalize_date_string(getter("bet_date")) or "unknown_date"


def _group_team(row: pd.Series | dict[str, Any]) -> str:
    getter = row.get if isinstance(row, dict) else row.get
    return _clean_group_text(getter("team")).upper() or "UNKNOWN"


def _group_opponent(row: pd.Series | dict[str, Any]) -> str:
    getter = row.get if isinstance(row, dict) else row.get
    return _clean_group_text(getter("opponent")).upper() or "UNKNOWN"


def summarize_game_performance(df: pd.DataFrame) -> list[dict[str, Any]]:
    if len(df) == 0:
        return []

    working_df = normalize_bet_log_df(df).copy()
    working_df["_performance_game_group"] = working_df.apply(
        lambda row: f"{_group_date(row)} | {' vs '.join(sorted({_group_team(row), _group_opponent(row)}))}",
        axis=1,
    )
    return summarize_group_performance(working_df, "_performance_game_group")


def summarize_team_game_performance(df: pd.DataFrame) -> list[dict[str, Any]]:
    if len(df) == 0:
        return []

    working_df = normalize_bet_log_df(df).copy()
    working_df["_performance_team_game_group"] = working_df.apply(
        lambda row: f"{_group_date(row)} | {_group_team(row)} vs {_group_opponent(row)}",
        axis=1,
    )
    return summarize_group_performance(working_df, "_performance_team_game_group")


def summarize_strategy_team_performance(df: pd.DataFrame) -> list[dict[str, Any]]:
    if len(df) == 0:
        return []

    working_df = normalize_bet_log_df(df).copy()
    working_df["_performance_strategy_team_group"] = working_df.apply(
        lambda row: f"{_clean_group_text(row.get('strategy_mode')).lower() or 'untracked'} | {_group_team(row)}",
        axis=1,
    )
    return summarize_group_performance(working_df, "_performance_strategy_team_group")


def american_odds_to_implied_probability_pct(value: Any) -> float | None:
    odds = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(odds) or float(odds) == 0:
        return None

    odds = float(odds)
    if odds > 0:
        return 100 / (odds + 100) * 100
    return abs(odds) / (abs(odds) + 100) * 100


def implied_probability_pct_to_american_odds(value: Any) -> int | None:
    implied_probability = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(implied_probability):
        return None

    probability = float(implied_probability) / 100
    if probability <= 0 or probability >= 1:
        return None

    if probability >= 0.5:
        return int(round(-100 * probability / (1 - probability)))
    return int(round(100 * (1 - probability) / probability))


def clv_match_date(row: pd.Series) -> str:
    return normalize_date_string(row.get("game_date")) or normalize_date_string(row.get("bet_date"))


def clv_player_key(row: pd.Series | dict[str, Any]) -> str:
    getter = row.get if isinstance(row, dict) else row.get
    player_id = clean_value(getter("batter_id"))
    if player_id:
        normalized_id = normalized_int_key(player_id)
        if normalized_id:
            return normalized_id
        return str(player_id).strip().lower()
    return str(clean_value(getter("batter_name")) or "").strip().lower()


def prepare_clv_edge_lookup(edge_df: pd.DataFrame) -> pd.DataFrame:
    required_columns = [
        "game_date",
        "batter_id",
        "batter_name",
        "team",
        "sportsbook",
        "market",
        "line",
        "american_odds",
        "sportsbook_implied_probability_pct",
    ]
    if len(edge_df) == 0 or any(column not in edge_df.columns for column in required_columns):
        return pd.DataFrame()

    lookup_df = edge_df.copy()
    lookup_df["_clv_date"] = lookup_df["game_date"].apply(normalize_date_string)
    lookup_df["_clv_player"] = lookup_df.apply(clv_player_key, axis=1)
    lookup_df["_clv_team"] = lookup_df["team"].astype(str).str.strip().str.upper()
    lookup_df["_clv_book"] = lookup_df["sportsbook"].astype(str).str.strip().str.lower()
    lookup_df["_clv_market"] = lookup_df["market"].apply(normalize_market_value)
    lookup_df["_clv_line"] = pd.to_numeric(lookup_df["line"], errors="coerce").round(3)
    lookup_df["american_odds"] = pd.to_numeric(lookup_df["american_odds"], errors="coerce")
    lookup_df["sportsbook_implied_probability_pct"] = pd.to_numeric(
        lookup_df["sportsbook_implied_probability_pct"], errors="coerce"
    )
    lookup_df = lookup_df.dropna(subset=["american_odds", "sportsbook_implied_probability_pct", "_clv_line"])
    return lookup_df


def build_bet_clv_rows(bet_log_df: pd.DataFrame, edge_df: pd.DataFrame) -> pd.DataFrame:
    if len(bet_log_df) == 0:
        return pd.DataFrame()

    bets_df = normalize_bet_log_df(bet_log_df).copy()
    edge_lookup = prepare_clv_edge_lookup(edge_df)
    edge_by_key: dict[tuple[str, str, str, str, str, float], dict[str, Any]] = {}
    if len(edge_lookup) > 0:
        for _, edge_row in edge_lookup.iterrows():
            line_value = pd.to_numeric(pd.Series([edge_row.get("_clv_line")]), errors="coerce").iloc[0]
            if pd.isna(line_value):
                continue
            key = (
                str(edge_row.get("_clv_date") or ""),
                str(edge_row.get("_clv_player") or ""),
                str(edge_row.get("_clv_team") or ""),
                str(edge_row.get("_clv_book") or ""),
                str(edge_row.get("_clv_market") or ""),
                round(float(line_value), 3),
            )
            edge_by_key.setdefault(key, edge_row.to_dict())

    rows = []

    for index, bet in bets_df.iterrows():
        opening_implied = american_odds_to_implied_probability_pct(bet.get("american_odds"))
        match_date = clv_match_date(bet)
        match_line = pd.to_numeric(pd.Series([bet.get("line")]), errors="coerce").iloc[0]
        latest_row: dict[str, Any] = {}
        if not pd.isna(match_line):
            latest_row = edge_by_key.get(
                (
                    match_date,
                    clv_player_key(bet),
                    str(bet.get("team") or "").strip().upper(),
                    str(bet.get("sportsbook") or "").strip().lower(),
                    normalize_market_value(bet.get("market")),
                    round(float(match_line), 3),
                ),
                {},
            )
        latest_implied = clean_value(latest_row.get("sportsbook_implied_probability_pct"))
        clv_value = None
        if opening_implied is not None and latest_implied is not None:
            clv_value = float(latest_implied) - float(opening_implied)

        if clv_value is None:
            clv_status = "No current match"
        elif clv_value > 0.05:
            clv_status = "Beat market"
        elif clv_value < -0.05:
            clv_status = "Moved against"
        else:
            clv_status = "Unchanged"

        rows.append(
            {
                "row_index": int(index),
                "strategy_mode": clean_value(bet.get("strategy_mode")),
                "opening_american_odds": clean_value(bet.get("american_odds")),
                "latest_american_odds": clean_value(latest_row.get("american_odds")),
                "opening_implied_probability_pct": clean_value(opening_implied),
                "latest_implied_probability_pct": clean_value(latest_implied),
                "clv_implied_probability_pct": clean_value(clv_value),
                "positive_clv_for_over": bool(clv_value is not None and clv_value > 0.05),
                "clv_status": clv_status,
                "clv_matched": bool(latest_implied is not None),
            }
        )

    return pd.DataFrame(rows)


def summarize_clv_rows(clv_df: pd.DataFrame) -> dict[str, Any]:
    if len(clv_df) == 0:
        return {
            "tracked_bets": 0,
            "matched_bets": 0,
            "positive_clv_bets": 0,
            "positive_clv_rate_pct": None,
            "avg_clv_implied_probability_pct": None,
        }

    matched_df = clv_df[clv_df["clv_matched"] == True].copy()
    positive_count = int(matched_df["positive_clv_for_over"].sum()) if len(matched_df) else 0
    return {
        "tracked_bets": int(len(clv_df)),
        "matched_bets": int(len(matched_df)),
        "positive_clv_bets": positive_count,
        "positive_clv_rate_pct": positive_count / len(matched_df) * 100 if len(matched_df) else None,
        "avg_clv_implied_probability_pct": float(matched_df["clv_implied_probability_pct"].mean()) if len(matched_df) else None,
    }


def summarize_clv_group(clv_df: pd.DataFrame, group_column: str) -> list[dict[str, Any]]:
    if len(clv_df) == 0 or group_column not in clv_df.columns:
        return []

    rows = []
    for group_value, group_df in clv_df.groupby(group_column, dropna=False):
        matched_df = group_df[group_df["clv_matched"] == True].copy()
        positive_count = int(matched_df["positive_clv_for_over"].sum()) if len(matched_df) else 0
        rows.append(
            {
                "group": clean_value(group_value),
                "bets": int(len(group_df)),
                "matched_bets": int(len(matched_df)),
                "positive_clv_bets": positive_count,
                "positive_clv_rate_pct": positive_count / len(matched_df) * 100 if len(matched_df) else None,
                "avg_clv_implied_probability_pct": float(matched_df["clv_implied_probability_pct"].mean()) if len(matched_df) else None,
            }
        )

    return sorted(rows, key=lambda row: row["avg_clv_implied_probability_pct"] or -999, reverse=True)


def build_bet_detail_rows(
    bet_log_df: pd.DataFrame,
    evaluation_df: pd.DataFrame,
    clv_df: pd.DataFrame | None = None,
) -> list[dict[str, Any]]:
    if len(bet_log_df) == 0:
        return []

    working_bets = normalize_bet_log_df(bet_log_df)
    clv_lookup = clv_df.set_index("row_index") if clv_df is not None and len(clv_df) else pd.DataFrame()
    evaluation_by_full_key: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    evaluation_by_base_key: dict[tuple[str, str, str], dict[str, Any]] = {}
    if len(evaluation_df) > 0:
        evaluation_lookup = evaluation_df.copy()
        for column in ["batter_id", "american_odds"]:
            if column in evaluation_lookup.columns:
                evaluation_lookup[column] = evaluation_lookup[column].astype(str)
        for _, eval_row in evaluation_lookup.iterrows():
            batter_id = str(eval_row.get("batter_id") or "")
            team = str(eval_row.get("team") or "")
            game_date = str(eval_row.get("game_date") or "")
            sportsbook = str(eval_row.get("sportsbook") or "").lower()
            eval_dict = eval_row.to_dict()
            evaluation_by_base_key.setdefault((batter_id, team, game_date), eval_dict)
            evaluation_by_full_key.setdefault((batter_id, team, game_date, sportsbook), eval_dict)

    rows = []
    for index, bet in working_bets.iterrows():
        bet_batter_id = str(bet.get("batter_id") or "")
        bet_team = str(bet.get("team") or "")
        bet_game_date = str(bet.get("game_date") or "")
        bet_sportsbook = str(bet.get("sportsbook") or "").lower()
        eval_row = evaluation_by_full_key.get(
            (bet_batter_id, bet_team, bet_game_date, bet_sportsbook),
            evaluation_by_base_key.get((bet_batter_id, bet_team, bet_game_date), {}),
        )
        clv_row = clv_lookup.loc[index].to_dict() if len(clv_lookup) and index in clv_lookup.index else {}

        def model_value(field: str):
            eval_value = clean_value(eval_row.get(field))
            return eval_value if eval_value is not None else clean_value(bet.get(field))

        rows.append(
            {
                **sanitize_for_json(bet.to_dict()),
                "row_index": int(index),
                "actual_hits": clean_value(eval_row.get("actual_hits")),
                "actual_hit": clean_value(eval_row.get("actual_hit")),
                "model_edge_pct": model_value("model_edge_pct"),
                "raw_model_edge_pct": model_value("raw_model_edge_pct"),
                "calibrated_hit_probability_pct": model_value("calibrated_hit_probability_pct"),
                "blended_hit_probability_pct": model_value("blended_hit_probability_pct"),
                "sportsbook_implied_probability_pct": model_value("sportsbook_implied_probability_pct"),
                "data_quality_flag": model_value("data_quality_flag"),
                "opening_implied_probability_pct": clean_value(clv_row.get("opening_implied_probability_pct")),
                "latest_american_odds": clean_value(clv_row.get("latest_american_odds")),
                "latest_implied_probability_pct": clean_value(clv_row.get("latest_implied_probability_pct")),
                "clv_implied_probability_pct": clean_value(clv_row.get("clv_implied_probability_pct")),
                "clv_status": clean_value(clv_row.get("clv_status")),
                "clv_matched": clean_value(clv_row.get("clv_matched")),
            }
        )

    return rows


def build_performance_payload(username: str) -> dict[str, Any]:
    # Performance is a read-heavy page. Bet-log writers/settlement enrich rows
    # before saving, so avoid re-scanning historical prediction files here.
    bet_log_df = normalize_bet_log_df(read_bet_log(username))
    evaluation_df = read_csv(LATEST_FILES["evaluation_results_csv"])
    evaluation_history_df = read_csv(LATEST_FILES["evaluation_history_csv"])
    edge_df = read_csv(LATEST_FILES["edge_report_csv"])

    if len(bet_log_df) > 0:
        bet_log_df["bet_date"] = bet_log_df["bet_date"].replace("", pd.NA).fillna(bet_log_df["game_date"])
        bet_log_df["stake_dollars"] = pd.to_numeric(bet_log_df["stake_dollars"], errors="coerce").fillna(0)
        bet_log_df["profit_loss_dollars"] = pd.to_numeric(
            bet_log_df["profit_loss_dollars"], errors="coerce"
        ).fillna(0)

    clv_df = build_bet_clv_rows(bet_log_df, edge_df)

    return {
        "summary": summarize_bet_log(bet_log_df),
        "by_day": summarize_group_performance(bet_log_df, "bet_date"),
        "by_book": summarize_group_performance(bet_log_df, "sportsbook"),
        "by_team": summarize_group_performance(bet_log_df, "team"),
        "by_strategy": summarize_strategy_performance(bet_log_df),
        "clv_summary": summarize_clv_rows(clv_df),
        "clv_by_strategy": summarize_clv_group(clv_df, "strategy_mode"),
        "evaluation_history": dataframe_to_records(evaluation_history_df.tail(30)) if len(evaluation_history_df) else [],
        "bet_details": build_bet_detail_rows(bet_log_df, evaluation_df, clv_df),
    }


def add_bet_sizing(picks_df: pd.DataFrame, settings: dict[str, Any]) -> pd.DataFrame:
    if len(picks_df) == 0:
        return picks_df

    sized_df = picks_df.copy()
    unit_size = float(settings["current_bankroll"]) * (float(settings["unit_pct"]) / 100)

    def suggested_units(row: pd.Series):
        edge_pct = row.get("model_edge_pct")
        if pd.isna(edge_pct):
            return 0.0
        if float(edge_pct) >= float(settings["strong_edge_threshold_pct"]):
            base_units = min(float(settings["strong_edge_units"]), float(settings["max_units_per_pick"]))
        else:
            base_units = min(float(settings["standard_units"]), float(settings["max_units_per_pick"]))

        batting_order = pd.to_numeric(pd.Series([row.get("batting_order")]), errors="coerce").iloc[0]
        if pd.isna(batting_order):
            return base_units
        if int(batting_order) == 7:
            return round(base_units * 0.85, 2)
        if int(batting_order) in {8, 9}:
            return round(base_units * 0.70, 2)
        return base_units

    sized_df["suggested_units"] = sized_df.apply(suggested_units, axis=1)
    if "portfolio_stake_multiplier" in sized_df.columns:
        portfolio_multiplier = (
            pd.to_numeric(sized_df["portfolio_stake_multiplier"], errors="coerce")
            .fillna(1.0)
            .clip(lower=0)
        )
        sized_df["suggested_units"] = (sized_df["suggested_units"] * portfolio_multiplier).round(2)
    sized_df["suggested_stake_dollars"] = sized_df["suggested_units"] * unit_size
    return sized_df


def format_american_odds(value: Any) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    odds = int(float(value))
    return f"+{odds}" if odds > 0 else str(odds)


def format_percent(value: Any) -> str:
    if value is None or pd.isna(value):
        return "N/A"
    return f"{float(value):.1f}%"


HIT_EVENTS = {"single", "double", "triple", "home_run"}
NON_AT_BAT_EVENTS = {"walk", "intent_walk", "hit_by_pitch", "sac_bunt", "sac_fly", "catcher_interf"}
EVENT_LABELS = {
    "single": "Single",
    "double": "Double",
    "triple": "Triple",
    "home_run": "Home run",
    "strikeout": "Strikeout",
    "walk": "Walk",
    "intent_walk": "Intentional walk",
    "hit_by_pitch": "Hit by pitch",
    "field_out": "Field out",
    "force_out": "Force out",
    "grounded_into_double_play": "Grounded into double play",
    "double_play": "Double play",
    "sac_fly": "Sac fly",
    "sac_bunt": "Sac bunt",
    "fielders_choice_out": "Fielder's choice",
    "field_error": "Reached on error",
}
EVENT_ABBREVIATIONS = {
    "single": "1B",
    "double": "2B",
    "triple": "3B",
    "home_run": "HR",
    "strikeout": "K",
    "walk": "BB",
    "intent_walk": "IBB",
    "hit_by_pitch": "HBP",
    "field_out": "Out",
    "force_out": "FO",
    "grounded_into_double_play": "GIDP",
    "double_play": "DP",
    "sac_fly": "SF",
    "sac_bunt": "SAC",
    "fielders_choice_out": "FC",
    "field_error": "E",
}


def humanize_statcast_event(value: Any) -> str:
    text_value = str(clean_value(value) or "").strip()
    if not text_value:
        return "Unknown"
    return EVENT_LABELS.get(text_value, text_value.replace("_", " ").title())


def abbreviate_statcast_event(value: Any) -> str:
    text_value = str(clean_value(value) or "").strip()
    if not text_value:
        return "?"
    return EVENT_ABBREVIATIONS.get(text_value, humanize_statcast_event(text_value)[:4])


def inning_label(inning: Any, top_bottom: Any) -> str:
    inning_number = clean_value(inning)
    half = str(clean_value(top_bottom) or "").lower()
    prefix = "Top" if half == "top" else "Bot" if half == "bot" else ""
    return f"{prefix} {inning_number}".strip() if inning_number else "Inning"


def ordinal_inning_text(value: Any) -> str:
    try:
        inning_number = int(float(value))
    except (TypeError, ValueError):
        return "the game"

    suffix = "th"
    if inning_number % 100 not in {11, 12, 13}:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(inning_number % 10, "th")
    return f"the {inning_number}{suffix}"


def hit_event_verb(event: str) -> str:
    return {
        "single": "singled",
        "double": "doubled",
        "triple": "tripled",
        "home_run": "homered",
    }.get(event, humanize_statcast_event(event).lower())


def build_batter_game_story_payload(
    statcast_df: pd.DataFrame,
    bet_result: str | None = None,
    game_pk: str | None = None,
) -> dict[str, Any]:
    if len(statcast_df) == 0:
        return {
            "available": False,
            "status": "pending",
            "headline": "Waiting for Statcast results",
            "summary": "Plate appearances will appear here once Statcast has rows for this game.",
            "plate_appearances": [],
            "spray_points": [],
            "totals": {"plate_appearances": 0, "at_bats": 0, "hits": 0, "total_bases": 0},
            "game_pk": game_pk or "",
            "ambiguous_game": False,
        }

    working_df = statcast_df.copy()
    working_df["events"] = working_df["events"].fillna("").astype(str)
    working_df = working_df[working_df["events"].str.strip() != ""].copy()
    if len(working_df) == 0:
        return build_batter_game_story_payload(pd.DataFrame(), bet_result=bet_result, game_pk=game_pk)

    unique_game_pks = sorted({str(int(value)) for value in pd.to_numeric(working_df.get("game_pk"), errors="coerce").dropna().unique()})
    resolved_game_pk = str(game_pk or (unique_game_pks[0] if len(unique_game_pks) == 1 else ""))
    ambiguous_game = not game_pk and len(unique_game_pks) > 1

    sort_columns = [column for column in ["game_pk", "inning", "at_bat_number", "pitch_number"] if column in working_df.columns]
    if sort_columns:
        working_df = working_df.sort_values(sort_columns)

    plate_appearances = []
    spray_points = []
    total_bases = 0
    hits = 0
    at_bats = 0

    for index, (_, row) in enumerate(working_df.iterrows(), start=1):
        event = str(row.get("events") or "").strip()
        is_hit = event in HIT_EVENTS
        is_at_bat = event not in NON_AT_BAT_EVENTS
        bases = {"single": 1, "double": 2, "triple": 3, "home_run": 4}.get(event, 0)
        hits += 1 if is_hit else 0
        at_bats += 1 if is_at_bat else 0
        total_bases += bases

        launch_speed = pd.to_numeric(pd.Series([row.get("launch_speed")]), errors="coerce").iloc[0]
        launch_angle = pd.to_numeric(pd.Series([row.get("launch_angle")]), errors="coerce").iloc[0]
        hit_distance = pd.to_numeric(pd.Series([row.get("hit_distance_sc")]), errors="coerce").iloc[0]
        hc_x = pd.to_numeric(pd.Series([row.get("hc_x")]), errors="coerce").iloc[0]
        hc_y = pd.to_numeric(pd.Series([row.get("hc_y")]), errors="coerce").iloc[0]
        pa_game_pk = clean_value(row.get("game_pk"))

        plate_appearance = {
            "index": index,
            "game_pk": str(int(pa_game_pk)) if pa_game_pk not in [None, ""] and not pd.isna(pa_game_pk) else "",
            "inning": clean_value(row.get("inning")),
            "inning_half": clean_value(row.get("inning_topbot")),
            "inning_label": inning_label(row.get("inning"), row.get("inning_topbot")),
            "at_bat_number": clean_value(row.get("at_bat_number")),
            "pitch_number": clean_value(row.get("pitch_number")),
            "event": event,
            "result": humanize_statcast_event(event),
            "abbreviation": abbreviate_statcast_event(event),
            "description": humanize_statcast_event(row.get("description")) if clean_value(row.get("description")) else "",
            "is_hit": is_hit,
            "is_at_bat": is_at_bat,
            "total_bases": bases,
            "launch_speed": None if pd.isna(launch_speed) else round(float(launch_speed), 1),
            "launch_angle": None if pd.isna(launch_angle) else round(float(launch_angle), 1),
            "hit_distance": None if pd.isna(hit_distance) else int(round(float(hit_distance))),
            "batted_ball_type": clean_value(row.get("bb_type")),
            "hc_x": None if pd.isna(hc_x) else round(float(hc_x), 1),
            "hc_y": None if pd.isna(hc_y) else round(float(hc_y), 1),
        }
        plate_appearances.append(plate_appearance)

        if not pd.isna(hc_x) and not pd.isna(hc_y):
            spray_points.append(
                {
                    "index": index,
                    "result": plate_appearance["abbreviation"],
                    "is_hit": is_hit,
                    "hc_x": round(float(hc_x), 1),
                    "hc_y": round(float(hc_y), 1),
                    "launch_speed": plate_appearance["launch_speed"],
                    "launch_angle": plate_appearance["launch_angle"],
                }
            )

    first_hit = next((pa for pa in plate_appearances if pa["is_hit"]), None)
    settled_text = f"Settled: {bet_result}." if bet_result and bet_result != "Pending" else ""
    if first_hit:
        summary = (
            f"{settled_text} {hit_event_verb(first_hit['event']).capitalize()} in {ordinal_inning_text(first_hit['inning'])} "
            f"and finished {hits}-for-{at_bats}."
        ).strip()
    elif at_bats > 0:
        summary = f"{settled_text} Finished 0-for-{at_bats} with no recorded hit.".strip()
    else:
        summary = f"{settled_text} Reached base without an official at-bat.".strip()

    return {
        "available": True,
        "status": "complete",
        "headline": "Game Story",
        "summary": summary,
        "plate_appearances": plate_appearances,
        "spray_points": spray_points,
        "totals": {
            "plate_appearances": len(plate_appearances),
            "at_bats": at_bats,
            "hits": hits,
            "total_bases": total_bases,
        },
        "game_pk": resolved_game_pk,
        "ambiguous_game": ambiguous_game,
        "candidate_game_pks": unique_game_pks,
    }


def resolve_batter_game_pk(
    game_date: str,
    batter_id: str,
    team: str | None = None,
    opponent: str | None = None,
) -> str:
    conditions = ["game_date::text = :game_date", "batter_id = :batter_id"]
    params: dict[str, Any] = {"game_date": game_date, "batter_id": int(batter_id)}

    if team:
        conditions.append("UPPER(team) = :team")
        params["team"] = str(team).upper()
    if opponent:
        conditions.append("UPPER(opponent) = :opponent")
        params["opponent"] = str(opponent).upper()

    query = text(
        f"""
        SELECT DISTINCT game_pk
        FROM daily_lineups
        WHERE {' AND '.join(conditions)}
          AND game_pk IS NOT NULL
        ORDER BY game_pk;
        """
    )
    try:
        with engine.connect() as conn:
            rows = conn.execute(query, params).fetchall()
    except Exception:
        return ""

    if len(rows) == 1:
        return str(int(rows[0].game_pk))
    return ""


def load_batter_statcast_rows(
    game_date: str,
    batter_id: str,
    game_pk: str | None = None,
    team: str | None = None,
    opponent: str | None = None,
) -> tuple[pd.DataFrame, str]:
    resolved_game_pk = str(game_pk or "").strip()
    if not resolved_game_pk:
        resolved_game_pk = resolve_batter_game_pk(game_date, batter_id, team, opponent)

    params: dict[str, Any] = {"batter_id": int(batter_id)}
    if resolved_game_pk:
        where_clause = "game_pk = :game_pk"
        params["game_pk"] = int(resolved_game_pk)
    else:
        where_clause = "game_date::text = :game_date"
        params["game_date"] = game_date

    query = text(
        f"""
        SELECT
            game_date,
            game_pk,
            inning,
            inning_topbot,
            at_bat_number,
            pitch_number,
            batter,
            pitcher,
            player_name,
            events,
            description,
            launch_speed,
            launch_angle,
            hit_distance_sc,
            hc_x,
            hc_y,
            bb_type
        FROM raw_statcast
        WHERE batter = :batter_id
          AND events IS NOT NULL
          AND {where_clause}
        ORDER BY game_pk, inning, at_bat_number, pitch_number;
        """
    )

    with engine.connect() as conn:
        rows = pd.read_sql_query(query, conn, params=params)

    return rows, resolved_game_pk


def load_game_ballpark_context(game_pk: str | int | None) -> dict[str, Any] | None:
    normalized_game_pk = str(game_pk or "").strip()
    if not normalized_game_pk:
        return None

    try:
        numeric_game_pk = int(float(normalized_game_pk))
    except ValueError:
        return None

    query = text(
        """
        SELECT
            game_pk,
            home_team,
            away_team,
            venue_name,
            left_line_ft,
            left_center_ft,
            center_ft,
            right_center_ft,
            right_line_ft
        FROM game_context_features
        WHERE game_pk = :game_pk
        LIMIT 1;
        """
    )

    try:
        with engine.connect() as conn:
            row = conn.execute(query, {"game_pk": numeric_game_pk}).mappings().first()
    except Exception:
        return None

    if not row:
        return None

    dimensions = {
        "left_line_ft": clean_value(row.get("left_line_ft")),
        "left_center_ft": clean_value(row.get("left_center_ft")),
        "center_ft": clean_value(row.get("center_ft")),
        "right_center_ft": clean_value(row.get("right_center_ft")),
        "right_line_ft": clean_value(row.get("right_line_ft")),
    }

    return {
        "game_pk": str(numeric_game_pk),
        "home_team": clean_value(row.get("home_team")),
        "away_team": clean_value(row.get("away_team")),
        "venue_name": clean_value(row.get("venue_name")),
        "dimensions": dimensions,
    }


def load_lineup_game_context(game_pks: list[Any]) -> dict[str, dict[str, Any]]:
    normalized_game_pks: list[int] = []
    for game_pk in game_pks:
        try:
            normalized_game_pks.append(int(float(str(game_pk))))
        except (TypeError, ValueError):
            continue

    if not normalized_game_pks:
        return {}

    query = text(
        """
        SELECT
            game_pk,
            venue_name,
            weather_condition,
            temperature_f,
            wind_text,
            wind_speed_mph
        FROM game_context_features
        WHERE game_pk = :game_pk
        LIMIT 1;
        """
    )

    context_by_game_pk: dict[str, dict[str, Any]] = {}
    try:
        with engine.connect() as conn:
            for game_pk in normalized_game_pks:
                row = conn.execute(query, {"game_pk": game_pk}).mappings().first()
                if not row:
                    continue
                context_by_game_pk[str(game_pk)] = {
                    "venue_name": clean_value(row.get("venue_name")),
                    "weather_condition": clean_value(row.get("weather_condition")),
                    "temperature_f": clean_value(row.get("temperature_f")),
                    "wind_text": clean_value(row.get("wind_text")),
                    "wind_speed_mph": clean_value(row.get("wind_speed_mph")),
                }
    except Exception:
        return {}

    return context_by_game_pk


def load_bet_model_context_frames(normalized_date: str) -> list[pd.DataFrame]:
    source_paths = [
        REPORTS_PATH / f"batter_hit_predictions_with_odds_{normalized_date}.csv",
        REPORTS_PATH / f"recommended_batter_hit_picks_{normalized_date}.csv",
        REPORTS_PATH / f"batter_hit_prediction_results_{normalized_date}.csv",
        REPORTS_PATH / f"batter_hit_predictions_{normalized_date}.csv",
        LATEST_FILES["edge_report_csv"],
        LATEST_FILES["recommended_picks_csv"],
        LATEST_FILES["evaluation_results_csv"],
    ]
    seen_paths: set[str] = set()
    source_frames = []
    for source_path in source_paths:
        source_key = str(source_path)
        if source_key in seen_paths:
            continue
        seen_paths.add(source_key)
        source_frames.append(read_csv(source_path))
    return source_frames


BET_MODEL_CONTEXT_LOOKUP_FIELDS = [
    "prediction_model_variant",
    "lineup_bucket_model_used",
    "global_calibrated_hit_probability_pct",
    "global_raw_hit_probability_pct",
    "calibrated_hit_probability_pct",
    "blended_hit_probability_pct",
    "raw_hit_probability_pct",
    "sportsbook_implied_probability_pct",
    "model_edge_pct",
    "raw_model_edge_pct",
    "segment_calibrated_probability_pct",
    "segment_calibrated_edge_pct",
    "segment_calibration_adjustment_pct",
    "segment_calibration_scope",
    "segment_calibration_sample_size",
    "segment_actual_hit_rate_pct",
    "lineup_bucket",
    "probability_bucket",
    "data_quality_bucket",
    "odds_quality_flag",
    "odds_quality_reason",
    "odds_minutes_before_first_pitch",
    "available_books_count",
    "portfolio_warning",
    "portfolio_stake_multiplier",
    "portfolio_cap_reason",
    "shadow_candidate_hit_probability_pct",
    "shadow_candidate_blended_hit_probability_pct",
    "shadow_candidate_model_edge_pct",
    "data_quality_flag",
    "batting_order",
    "opposing_starting_pitcher_name",
    "batter_stand",
    "matchup_batter_stand",
    "opposing_starting_pitcher_throws",
    "sportsbook",
    "american_odds",
    "actual_hits",
    "actual_hit",
]


def prepare_bet_model_context_frames(source_frames: list[pd.DataFrame]) -> list[pd.DataFrame]:
    prepared_frames = []
    for source_df in source_frames:
        if len(source_df) == 0 or not {"game_date", "batter_id"}.issubset(source_df.columns):
            continue

        working_df = source_df.copy()
        working_df["_context_date"] = working_df["game_date"].apply(normalize_date_string)
        working_df["_context_batter_key"] = working_df["batter_id"].apply(
            lambda value: clv_player_key({"batter_id": value})
        )
        if "model_edge_pct" in working_df.columns:
            working_df["model_edge_pct"] = pd.to_numeric(working_df["model_edge_pct"], errors="coerce")
            working_df = working_df.sort_values("model_edge_pct", ascending=False)
        prepared_frames.append(working_df)
    return prepared_frames


def find_bet_model_context_from_prepared_frames(
    prepared_frames: list[pd.DataFrame],
    game_date: str,
    batter_id: str,
    team: str | None = None,
    opponent: str | None = None,
    sportsbook: str | None = None,
) -> dict[str, Any] | None:
    normalized_date = normalize_date_string(game_date)
    target_batter_key = clv_player_key({"batter_id": batter_id})

    for source_df in prepared_frames:
        mask = (
            source_df["_context_date"].astype(str).eq(str(normalized_date))
            & source_df["_context_batter_key"].eq(target_batter_key)
        )
        if team and "team" in source_df.columns:
            mask &= source_df["team"].astype(str).str.upper().eq(str(team).upper())
        if opponent and "opponent" in source_df.columns:
            mask &= source_df["opponent"].astype(str).str.upper().eq(str(opponent).upper())

        matched_df = source_df[mask]
        if len(matched_df) == 0:
            continue

        if sportsbook and "sportsbook" in matched_df.columns:
            book_df = matched_df[
                matched_df["sportsbook"].astype(str).str.lower().eq(str(sportsbook).lower())
            ]
            if len(book_df) > 0:
                matched_df = book_df

        row = matched_df.iloc[0]
        return sanitize_for_json(
            {field: clean_value(row.get(field)) for field in BET_MODEL_CONTEXT_LOOKUP_FIELDS if field in matched_df.columns}
        )

    return None


def find_bet_model_context(
    game_date: str,
    batter_id: str,
    team: str | None = None,
    opponent: str | None = None,
    sportsbook: str | None = None,
    source_frames: list[pd.DataFrame] | None = None,
) -> dict[str, Any] | None:
    normalized_date = normalize_date_string(game_date)
    if source_frames is None:
        source_frames = load_bet_model_context_frames(normalized_date)

    for source_df in source_frames:
        if len(source_df) == 0 or not {"game_date", "batter_id"}.issubset(source_df.columns):
            continue

        working_df = source_df.copy()
        working_df["_context_batter_key"] = working_df["batter_id"].apply(lambda value: clv_player_key({"batter_id": value}))
        target_batter_key = clv_player_key({"batter_id": batter_id})
        mask = (
            working_df["game_date"].astype(str).eq(str(normalized_date))
            & working_df["_context_batter_key"].eq(target_batter_key)
        )
        if team and "team" in working_df.columns:
            mask &= working_df["team"].astype(str).str.upper().eq(str(team).upper())
        if opponent and "opponent" in working_df.columns:
            mask &= working_df["opponent"].astype(str).str.upper().eq(str(opponent).upper())

        matched_df = working_df[mask].copy()
        if len(matched_df) == 0:
            continue

        if sportsbook and "sportsbook" in matched_df.columns:
            book_df = matched_df[
                matched_df["sportsbook"].astype(str).str.lower().eq(str(sportsbook).lower())
            ].copy()
            if len(book_df) > 0:
                matched_df = book_df

        sort_column = "model_edge_pct" if "model_edge_pct" in matched_df.columns else None
        if sort_column:
            matched_df[sort_column] = pd.to_numeric(matched_df[sort_column], errors="coerce")
            matched_df = matched_df.sort_values(sort_column, ascending=False)

        row = matched_df.iloc[0]
        return sanitize_for_json(
            {field: clean_value(row.get(field)) for field in BET_MODEL_CONTEXT_LOOKUP_FIELDS if field in matched_df.columns}
        )

    return None


def humanize_context_label(value: Any) -> str:
    text_value = str(clean_value(value) or "").strip()
    if not text_value:
        return "Unknown"
    known_labels = {
        "missing_batter_history": "Batter history missing",
        "missing_pitcher_history": "Pitcher history missing",
        "missing_pitcher_history_and_split": "Pitcher history + split data missing",
        "missing_batter_history_and_split": "Batter history + split data missing",
        "complete": "Complete",
        "complete_matchup": "Complete matchup",
    }
    if text_value in known_labels:
        return known_labels[text_value]
    return re.sub(r"\b\w", lambda match: match.group(0).upper(), text_value.replace("_", " ").replace(" and ", " & "))


def numeric_json_value(value: Any) -> float | None:
    numeric = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(numeric):
        return None
    return float(numeric)


def build_review_check(label: str, value: Any, status: str, detail: str) -> dict[str, Any]:
    return {
        "label": label,
        "value": clean_value(value),
        "status": status,
        "detail": detail,
    }


def build_batter_bet_review_context(
    payload: dict[str, Any],
    model_context: dict[str, Any] | None,
    *,
    american_odds: Any = None,
    market: Any = None,
    line: Any = None,
    result: str | None = None,
) -> dict[str, Any] | None:
    plate_appearances = payload.get("plate_appearances") or []
    totals = payload.get("totals") or {}
    has_story = bool(payload.get("available")) or bool(plate_appearances)
    if not has_story and not model_context:
        return None

    context = model_context or {}
    opening_odds = numeric_json_value(american_odds) or numeric_json_value(context.get("american_odds"))
    latest_odds = numeric_json_value(context.get("american_odds"))
    opening_implied = american_odds_to_implied_probability_pct(opening_odds)
    latest_implied = numeric_json_value(context.get("sportsbook_implied_probability_pct"))
    if latest_implied is None:
        latest_implied = american_odds_to_implied_probability_pct(latest_odds)

    clv_value = None
    if opening_implied is not None and latest_implied is not None:
        clv_value = float(latest_implied) - float(opening_implied)

    if clv_value is None:
        price_status = "No line match"
        price_summary = "No comparable market snapshot is available for this bet."
        price_tone = "neutral"
    elif clv_value > 0.05:
        price_status = "Beat market"
        price_summary = "The later market was more expensive than the price we logged."
        price_tone = "good"
    elif clv_value < -0.05:
        price_status = "Moved against"
        price_summary = "The later market offered a better price than the one we logged."
        price_tone = "bad"
    else:
        price_status = "Held price"
        price_summary = "The logged price was basically in line with the later market."
        price_tone = "neutral"

    batted_balls = [
        pa
        for pa in plate_appearances
        if numeric_json_value(pa.get("launch_speed")) is not None or numeric_json_value(pa.get("launch_angle")) is not None
    ]
    exit_velocities = [numeric_json_value(pa.get("launch_speed")) for pa in batted_balls]
    exit_velocities = [value for value in exit_velocities if value is not None]
    launch_angles = [numeric_json_value(pa.get("launch_angle")) for pa in batted_balls]
    launch_angles = [value for value in launch_angles if value is not None]
    hard_hit_balls = [value for value in exit_velocities if value >= 95]
    avg_exit_velocity = round(float(sum(exit_velocities) / len(exit_velocities)), 1) if exit_velocities else None
    avg_launch_angle = round(float(sum(launch_angles) / len(launch_angles)), 1) if launch_angles else None
    hard_hit_rate = round(float(len(hard_hit_balls) / len(exit_velocities) * 100), 1) if exit_velocities else None
    actual_hits = numeric_json_value(totals.get("hits")) or 0
    at_bats = numeric_json_value(totals.get("at_bats")) or 0

    if actual_hits > 0:
        outcome_status = "Hit cashed"
        outcome_summary = f"Finished {int(actual_hits)}-for-{int(at_bats)}."
        outcome_tone = "good"
    elif avg_exit_velocity is not None and avg_exit_velocity >= 91:
        outcome_status = "Good contact, no hit"
        outcome_summary = "The result missed, but the batted-ball quality was playable."
        outcome_tone = "neutral"
    elif at_bats > 0:
        outcome_status = "Quiet game"
        outcome_summary = f"Finished 0-for-{int(at_bats)} with limited hit result."
        outcome_tone = "bad"
    else:
        outcome_status = "No official at-bat"
        outcome_summary = "The bet did not get a clean at-bat sample yet."
        outcome_tone = "neutral"

    model_edge = numeric_json_value(context.get("model_edge_pct"))
    probability = (
        numeric_json_value(context.get("blended_hit_probability_pct"))
        or numeric_json_value(context.get("calibrated_hit_probability_pct"))
        or numeric_json_value(context.get("global_calibrated_hit_probability_pct"))
    )
    implied = numeric_json_value(context.get("sportsbook_implied_probability_pct"))
    segment_adjustment = numeric_json_value(context.get("segment_calibration_adjustment_pct"))
    batting_order = clean_value(context.get("batting_order"))
    pitcher_name = clean_value(context.get("opposing_starting_pitcher_name"))
    data_quality = clean_value(context.get("data_quality_flag"))

    if model_edge is None:
        model_status = "Model snapshot missing"
        model_summary = "This bet does not have enough saved model context to grade the process."
        model_tone = "neutral"
    elif model_edge >= 1.5 and probability and probability >= 58:
        model_status = "Process fit"
        model_summary = "The logged bet cleared the main probability and edge checks."
        model_tone = "good"
    elif model_edge >= 0:
        model_status = "Thin edge"
        model_summary = "The model liked it, but the cushion over market was not huge."
        model_tone = "neutral"
    else:
        model_status = "Price looked wrong"
        model_summary = "The saved market price was above the model's hit chance."
        model_tone = "bad"

    checks = [
        build_review_check(
            "Batting order",
            batting_order or "Unknown",
            "pass" if numeric_json_value(batting_order) is not None else "warn",
            "Known lineup spot at the time of the model read." if numeric_json_value(batting_order) is not None else "Lineup spot was missing from the saved snapshot.",
        ),
        build_review_check(
            "Opposing starter",
            pitcher_name or "Unknown",
            "pass" if pitcher_name else "warn",
            "Starter was attached to the saved matchup." if pitcher_name else "Starter context was missing or could not be joined.",
        ),
        build_review_check(
            "Input quality",
            humanize_context_label(data_quality),
            "pass" if str(data_quality or "").lower() in {"complete", "complete_matchup"} else "warn",
            "Full matchup inputs were available." if str(data_quality or "").lower() in {"complete", "complete_matchup"} else "One or more model inputs were partial.",
        ),
        build_review_check(
            "Market move",
            price_status,
            "pass" if price_tone == "good" else "fail" if price_tone == "bad" else "warn",
            price_summary,
        ),
        build_review_check(
            "Contact read",
            outcome_status,
            "pass" if outcome_tone == "good" else "fail" if outcome_tone == "bad" else "warn",
            outcome_summary,
        ),
    ]

    return sanitize_for_json(
        {
            "price": {
                "status": price_status,
                "tone": price_tone,
                "summary": price_summary,
                "opening_american_odds": clean_value(opening_odds),
                "latest_american_odds": clean_value(latest_odds),
                "opening_implied_probability_pct": clean_value(opening_implied),
                "latest_implied_probability_pct": clean_value(latest_implied),
                "clv_implied_probability_pct": clean_value(clv_value),
                "market": clean_value(market),
                "line": clean_value(line),
            },
            "outcome": {
                "status": outcome_status,
                "tone": outcome_tone,
                "summary": outcome_summary,
                "result": clean_value(result),
                "plate_appearances": clean_value(totals.get("plate_appearances")),
                "at_bats": clean_value(totals.get("at_bats")),
                "hits": clean_value(totals.get("hits")),
                "batted_balls": len(batted_balls),
                "hard_hit_balls": len(hard_hit_balls),
                "avg_exit_velocity": clean_value(avg_exit_velocity),
                "avg_launch_angle": clean_value(avg_launch_angle),
                "hard_hit_rate_pct": clean_value(hard_hit_rate),
            },
            "model": {
                "status": model_status,
                "tone": model_tone,
                "summary": model_summary,
                "probability_pct": clean_value(probability),
                "market_implied_probability_pct": clean_value(implied),
                "edge_pct": clean_value(model_edge),
                "segment_adjustment_pct": clean_value(segment_adjustment),
                "segment_scope": clean_value(context.get("segment_calibration_scope")),
                "lineup_bucket": clean_value(context.get("lineup_bucket")),
                "probability_bucket": clean_value(context.get("probability_bucket")),
                "data_quality_flag": clean_value(data_quality),
                "prediction_model_variant": clean_value(context.get("prediction_model_variant")),
            },
            "checks": checks,
        }
    )


def bet_row_has_model_context(row: pd.Series) -> bool:
    for column in [
        "calibrated_hit_probability_pct",
        "blended_hit_probability_pct",
        "sportsbook_implied_probability_pct",
        "model_edge_pct",
        "batting_order",
        "opposing_starting_pitcher_name",
        "data_quality_flag",
    ]:
        value = clean_value(row.get(column))
        if value not in (None, ""):
            return True
    return False


def bet_log_enrichment_cache_key(df: pd.DataFrame) -> str:
    hash_df = df.copy().astype(str)
    row_hashes = pd.util.hash_pandas_object(hash_df, index=True)
    digest = hashlib.sha256(row_hashes.values.tobytes()).hexdigest()
    return f"{len(df)}|{digest}"


def get_cached_bet_log_enrichment(cache_key: str) -> pd.DataFrame | None:
    now = time.monotonic()
    with _bet_log_enrichment_cache_lock:
        cached = _bet_log_enrichment_cache.get(cache_key)
        if not cached:
            return None
        cached_at, cached_df = cached
        if now - cached_at > BET_LOG_ENRICHMENT_CACHE_TTL_SECONDS:
            _bet_log_enrichment_cache.pop(cache_key, None)
            return None
        return cached_df.copy()


def set_cached_bet_log_enrichment(cache_key: str, df: pd.DataFrame) -> None:
    with _bet_log_enrichment_cache_lock:
        if len(_bet_log_enrichment_cache) >= 8:
            oldest_key = min(
                _bet_log_enrichment_cache,
                key=lambda key: _bet_log_enrichment_cache[key][0],
            )
            _bet_log_enrichment_cache.pop(oldest_key, None)
        _bet_log_enrichment_cache[cache_key] = (time.monotonic(), df.copy())


def clear_bet_log_enrichment_cache() -> None:
    with _bet_log_enrichment_cache_lock:
        _bet_log_enrichment_cache.clear()


def _row_missing_context_columns(row: pd.Series, columns: list[str]) -> list[str]:
    """
    Returns the subset of model-context columns that are unfilled on this row.
    Empty list means the row already has every desired field populated.
    """
    missing: list[str] = []
    for column in columns:
        value = clean_value(row.get(column))
        if value in (None, ""):
            missing.append(column)
    return missing


def enrich_bet_log_model_context(bet_log_df: pd.DataFrame) -> pd.DataFrame:
    """
    Fills missing model-context fields on each bet row by looking up the
    matching prediction in reports/batter_hit_predictions_with_odds_<date>.csv
    (and fall-back files).

    Semantics: rows are NOT skipped just because they have some context. We
    always look up the source and fill columns that are currently null/empty
    on the row, preserving any values already present. This avoids the
    "partial fill wins forever" trap where a row enriched mid-pipeline-tick
    against a not-yet-segment-calibrated CSV would never get topped up later.
    Rows whose model-context columns are all already populated short-circuit
    before the source-frame load.
    """
    if len(bet_log_df) == 0:
        return normalize_bet_log_df(bet_log_df)

    normalized_df = normalize_bet_log_df(bet_log_df)
    cache_key = bet_log_enrichment_cache_key(normalized_df)
    cached_enrichment = get_cached_bet_log_enrichment(cache_key)
    if cached_enrichment is not None:
        return cached_enrichment

    enriched_df = normalized_df.copy().astype(object)
    source_frames_by_date: dict[str, list[pd.DataFrame]] = {}
    context_columns = list(BET_LOG_MODEL_CONTEXT_COLUMNS)
    for index, row in enriched_df.iterrows():
        missing_columns = _row_missing_context_columns(row, context_columns)
        if not missing_columns:
            continue

        lookup_date = normalize_date_string(row.get("game_date")) or normalize_date_string(row.get("bet_date"))
        batter_id = str(clean_value(row.get("batter_id")) or "").strip()
        if not lookup_date or not batter_id:
            continue

        if lookup_date not in source_frames_by_date:
            source_frames_by_date[lookup_date] = prepare_bet_model_context_frames(
                load_bet_model_context_frames(lookup_date)
            )

        context = find_bet_model_context_from_prepared_frames(
            source_frames_by_date[lookup_date],
            lookup_date,
            batter_id,
            team=clean_value(row.get("team")),
            opponent=clean_value(row.get("opponent")),
            sportsbook=clean_value(row.get("sportsbook")),
        )
        if not context:
            continue

        for column in missing_columns:
            if column not in context:
                continue
            value = context[column]
            if value in (None, ""):
                continue
            enriched_df.at[index, column] = value

    enriched_df = normalize_bet_log_df(enriched_df)
    set_cached_bet_log_enrichment(cache_key, enriched_df)
    return enriched_df


def pick_identity_key(row: pd.Series | dict[str, Any]) -> str:
    getter = row.get if isinstance(row, dict) else row.get
    return "|".join(
        [
            str(clean_value(getter("game_date")) or ""),
            str(clean_value(getter("batter_id")) or clean_value(getter("batter_name")) or ""),
            str(clean_value(getter("team")) or ""),
            str(clean_value(getter("opponent")) or ""),
            str(clean_value(getter("sportsbook")) or ""),
            str(clean_value(getter("american_odds")) or ""),
        ]
    )


def add_pick_workflow_status(
    picks_df: pd.DataFrame,
    bet_log_df: pd.DataFrame,
    pick_states: dict[str, str],
    file_status_payload: dict[str, Any] | None = None,
) -> pd.DataFrame:
    if len(picks_df) == 0:
        return picks_df

    working_df = picks_df.copy()
    added_keys = set()

    if len(bet_log_df) > 0:
        for _, row in bet_log_df.iterrows():
            added_keys.add(
                "|".join(
                    [
                        str(clean_value(row.get("game_date")) or ""),
                        str(clean_value(row.get("batter_id")) or clean_value(row.get("batter_name")) or ""),
                        str(clean_value(row.get("team")) or ""),
                        str(clean_value(row.get("opponent")) or ""),
                        str(clean_value(row.get("sportsbook")) or ""),
                        str(clean_value(row.get("american_odds")) or ""),
                    ]
                )
            )

    lineup_newer_than_picks = False
    if file_status_payload:
        picks_updated = file_status_payload.get("recommended_picks_csv", {}).get("modified_at")
        lineup_updated = file_status_payload.get("lineup_coverage_csv", {}).get("modified_at")
        try:
            lineup_newer_than_picks = bool(
                picks_updated
                and lineup_updated
                and datetime.fromisoformat(str(lineup_updated)) > datetime.fromisoformat(str(picks_updated))
            )
        except ValueError:
            lineup_newer_than_picks = False

    statuses = []
    impact_statuses = []
    keys = []
    for _, row in working_df.iterrows():
        key = pick_identity_key(row)
        keys.append(key)
        status = pick_states.get(key, "New")
        if key in added_keys:
            status = "Added"
        if lineup_newer_than_picks and status not in {"Added", "Skipped"}:
            status = "Lineup Changed"
        statuses.append(status)
        impact_statuses.append("Review lineup refresh" if lineup_newer_than_picks else "Current")

    working_df["pick_key"] = keys
    working_df["workflow_status"] = statuses
    working_df["lineup_impact_status"] = impact_statuses
    return working_df


def strategy_other_books(group: pd.DataFrame, best_index) -> str:
    other_rows = group[group.index != best_index].copy()
    if len(other_rows) == 0:
        return ""

    parts = []
    other_rows["_gate_edge_pct"] = gate_edge_series(other_rows)
    for _, row in other_rows.sort_values("_gate_edge_pct", ascending=False).iterrows():
        parts.append(
            f"{row.get('sportsbook')} {format_american_odds(row.get('american_odds'))} "
            f"edge {format_percent(row.get('_gate_edge_pct'))}"
        )
    return "; ".join(parts)


PICK_PORTFOLIO_COLUMNS = [
    "portfolio_team_game_pick_number",
    "portfolio_game_pick_number",
    "portfolio_warning",
    "portfolio_stake_multiplier",
    "portfolio_cap_reason",
]


def dedupe_strategy_pick_rows(candidate_df: pd.DataFrame) -> pd.DataFrame:
    if len(candidate_df) == 0:
        return candidate_df.copy()
    if "model_edge_pct" not in candidate_df.columns:
        return candidate_df.iloc[0:0].copy()
    working_df = candidate_df.copy()
    working_df["_gate_edge_pct"] = gate_edge_series(working_df)

    group_columns = [
        "game_date",
        "batter_id",
        "batter_name",
        "team",
        "opponent",
        "market",
        "line",
    ]
    available_group_columns = [column for column in group_columns if column in working_df.columns]
    if not available_group_columns:
        return working_df.sort_values("_gate_edge_pct", ascending=False).drop(columns=["_gate_edge_pct"]).copy()

    best_rows = []
    for _, group in working_df.groupby(available_group_columns, dropna=False):
        if "sportsbook" in group.columns:
            sorted_group = group.sort_values("_gate_edge_pct", ascending=False).copy()
            sorted_group["_sportsbook_key"] = normalized_sportsbook_series(sorted_group)
            unique_book_group = (
                sorted_group.drop_duplicates(subset=["_sportsbook_key"], keep="first")
                .drop(columns=["_sportsbook_key"])
                .copy()
            )
        else:
            unique_book_group = group.sort_values("_gate_edge_pct", ascending=False).copy()

        best_index = unique_book_group["_gate_edge_pct"].idxmax()
        best_row = unique_book_group.loc[best_index].copy()
        best_row["available_books_count"] = len(unique_book_group)
        best_row["other_books"] = strategy_other_books(unique_book_group, best_index)
        best_row["recommendation_tier"] = "Recommended"
        best_rows.append(best_row)

    if not best_rows:
        return pd.DataFrame()

    return (
        pd.DataFrame(best_rows)
        .sort_values("_gate_edge_pct", ascending=False)
        .drop(columns=["_gate_edge_pct"], errors="ignore")
        .reset_index(drop=True)
    )


def portfolio_text(value: Any) -> str:
    cleaned_value = clean_value(value)
    if cleaned_value is None:
        return ""
    return str(cleaned_value).strip()


def portfolio_team_text(value: Any) -> str:
    return portfolio_text(value).upper()


def portfolio_matchup_label(row: pd.Series) -> str:
    team = portfolio_team_text(row.get("team"))
    opponent = portfolio_team_text(row.get("opponent"))
    if team and opponent:
        return f"{team} vs {opponent}"
    if team:
        return team
    return "same team/game"


def portfolio_game_key(row: pd.Series, fallback_index: int) -> str:
    game_pk = portfolio_text(row.get("game_pk"))
    if game_pk:
        return f"pk|{game_pk}"

    game_date = portfolio_text(row.get("game_date"))
    team = portfolio_team_text(row.get("team"))
    opponent = portfolio_team_text(row.get("opponent"))
    if game_date and team and opponent:
        return f"date|{game_date}|{'@'.join(sorted([team, opponent]))}"

    return f"row|{fallback_index}"


def portfolio_team_game_key(row: pd.Series, fallback_index: int) -> str:
    game_pk = portfolio_text(row.get("game_pk"))
    team = portfolio_team_text(row.get("team"))
    if game_pk and team:
        return f"pk|{game_pk}|{team}"

    game_date = portfolio_text(row.get("game_date"))
    opponent = portfolio_team_text(row.get("opponent"))
    if game_date and team and opponent:
        return f"date|{game_date}|{team}|{opponent}"

    return f"row|{fallback_index}"


def portfolio_empty_like(picks_df: pd.DataFrame) -> pd.DataFrame:
    empty_df = picks_df.iloc[0:0].copy()
    for column in PICK_PORTFOLIO_COLUMNS:
        if column not in empty_df.columns:
            empty_df[column] = pd.Series(dtype=object)
    return empty_df


def sort_portfolio_pick_rows(picks_df: pd.DataFrame) -> pd.DataFrame:
    if len(picks_df) == 0:
        return picks_df.copy()

    ranked_df = picks_df.copy()
    empty_series = pd.Series([pd.NA] * len(ranked_df), index=ranked_df.index)
    ranked_df["_portfolio_sort_edge"] = gate_edge_series(ranked_df).fillna(-999)
    ranked_df["_portfolio_sort_probability"] = gate_probability_series(ranked_df).fillna(-999)
    ranked_df["_portfolio_sort_score"] = (
        ranked_df["_portfolio_sort_probability"] + (ranked_df["_portfolio_sort_edge"] * 2)
    )
    ranked_df["_portfolio_sort_implied"] = pd.to_numeric(
        ranked_df.get("sportsbook_implied_probability_pct", empty_series),
        errors="coerce",
    ).fillna(999)

    return (
        ranked_df.sort_values(
            [
                "_portfolio_sort_score",
                "_portfolio_sort_probability",
                "_portfolio_sort_edge",
                "_portfolio_sort_implied",
            ],
            ascending=[False, False, False, True],
        )
        .drop(
            columns=[
                "_portfolio_sort_score",
                "_portfolio_sort_edge",
                "_portfolio_sort_probability",
                "_portfolio_sort_implied",
            ]
        )
        .reset_index(drop=True)
    )


def apply_pick_portfolio_controls(
    picks_df: pd.DataFrame,
    max_per_team_game: int = PORTFOLIO_MAX_OFFICIAL_PER_TEAM_GAME,
    max_per_game: int = PORTFOLIO_MAX_OFFICIAL_PER_GAME,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    if len(picks_df) == 0:
        empty_df = portfolio_empty_like(picks_df)
        return empty_df, empty_df.copy()

    ranked_df = sort_portfolio_pick_rows(picks_df)
    team_game_counts: Counter[str] = Counter()
    game_counts: Counter[str] = Counter()
    official_rows = []
    overflow_rows = []

    for fallback_index, row in ranked_df.iterrows():
        row_copy = row.copy()
        team_game_key = portfolio_team_game_key(row_copy, fallback_index)
        game_key = portfolio_game_key(row_copy, fallback_index)
        next_team_game_count = team_game_counts[team_game_key] + 1
        next_game_count = game_counts[game_key] + 1
        matchup_label = portfolio_matchup_label(row_copy)

        row_copy["portfolio_team_game_pick_number"] = next_team_game_count
        row_copy["portfolio_game_pick_number"] = next_game_count
        row_copy["portfolio_stake_multiplier"] = 1.0
        row_copy["portfolio_warning"] = ""
        row_copy["portfolio_cap_reason"] = ""

        if next_team_game_count > max_per_team_game:
            row_copy["recommendation_tier"] = "Watchlist"
            row_copy["portfolio_warning"] = "Portfolio overflow"
            row_copy["portfolio_stake_multiplier"] = WATCHLIST_STAKE_MULTIPLIER
            row_copy["portfolio_cap_reason"] = f"Portfolio cap: already {max_per_team_game} official picks from {matchup_label}"
            row_copy["watchlist_reason"] = f"Portfolio cap: 4th+ hitter from {matchup_label}"
            overflow_rows.append(row_copy)
            continue

        if next_game_count > max_per_game:
            row_copy["recommendation_tier"] = "Watchlist"
            row_copy["portfolio_warning"] = "Portfolio overflow"
            row_copy["portfolio_stake_multiplier"] = WATCHLIST_STAKE_MULTIPLIER
            row_copy["portfolio_cap_reason"] = f"Portfolio cap: already {max_per_game} official picks in this game"
            row_copy["watchlist_reason"] = "Portfolio cap: 6th+ hitter from the same game"
            overflow_rows.append(row_copy)
            continue

        if next_team_game_count >= 3 and max_per_team_game >= 3:
            row_copy["portfolio_warning"] = "3rd same-team pick"
            row_copy["portfolio_stake_multiplier"] = PORTFOLIO_THIRD_TEAM_GAME_STAKE_MULTIPLIER

        team_game_counts[team_game_key] += 1
        game_counts[game_key] += 1
        row_copy["recommendation_tier"] = "Recommended"
        official_rows.append(row_copy)

    official_df = pd.DataFrame(official_rows) if official_rows else portfolio_empty_like(ranked_df)
    overflow_df = pd.DataFrame(overflow_rows) if overflow_rows else portfolio_empty_like(ranked_df)
    return official_df.reset_index(drop=True), overflow_df.reset_index(drop=True)


def build_strategy_recommendation_portfolio(
    edge_df: pd.DataFrame,
    preferences: dict[str, Any],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    candidate_df = build_recommendation_candidate_df(edge_df, preferences)
    deduped_df = dedupe_strategy_pick_rows(candidate_df)
    official_df, overflow_df = apply_pick_portfolio_controls(deduped_df)
    thresholds = strategy_thresholds(preferences)
    for output_df in [official_df, overflow_df]:
        if len(output_df) > 0:
            output_df["strategy_mode"] = thresholds["strategy_mode"]
    return official_df, overflow_df


def build_strategy_recommendation_rows(edge_df: pd.DataFrame, preferences: dict[str, Any]) -> pd.DataFrame:
    output_df, _ = build_strategy_recommendation_portfolio(edge_df, preferences)
    return output_df


def ensure_pick_strategy_mode(picks_df: pd.DataFrame, preferences: dict[str, Any]) -> pd.DataFrame:
    if len(picks_df) == 0:
        return picks_df

    working_df = picks_df.copy()
    if "strategy_mode" not in working_df.columns:
        working_df["strategy_mode"] = strategy_thresholds(preferences)["strategy_mode"]
    else:
        working_df["strategy_mode"] = working_df["strategy_mode"].apply(
            lambda value: normalize_bet_strategy_mode(value)
            if normalize_bet_strategy_mode(value) != "untracked"
            else strategy_thresholds(preferences)["strategy_mode"]
        )
    return working_df


def pick_evidence_payload(row: pd.Series) -> dict[str, Any]:
    return {column: clean_value(row.get(column)) for column in PICK_EVIDENCE_COLUMNS if column in row.index}


def normalized_int_values(series: pd.Series) -> list[int]:
    if series is None:
        return []
    values = pd.to_numeric(series, errors="coerce").dropna().astype(int).unique().tolist()
    return [int(value) for value in values]


def normalized_int_key(value: Any) -> str | None:
    try:
        if value is None or pd.isna(value):
            return None
        return str(int(float(value)))
    except (TypeError, ValueError):
        return None


def normalized_text_values(series: pd.Series) -> list[str]:
    if series is None:
        return []
    values = []
    seen = set()
    for value in series.dropna().astype(str):
        normalized = value.strip().lower()
        if not normalized or normalized in seen:
            continue
        seen.add(normalized)
        values.append(normalized)
    return values


def evidence_enrichment_cache_key(df: pd.DataFrame, target_date: str) -> str:
    hash_df = df.copy().astype(str)
    row_hashes = pd.util.hash_pandas_object(hash_df, index=True)
    digest = hashlib.sha256(row_hashes.values.tobytes()).hexdigest()
    return f"{target_date}|{len(df)}|{digest}"


def get_cached_evidence_enrichment(cache_key: str) -> pd.DataFrame | None:
    now = time.monotonic()
    with _evidence_enrichment_cache_lock:
        cached = _evidence_enrichment_cache.get(cache_key)
        if not cached:
            return None
        cached_at, cached_df = cached
        if now - cached_at > EVIDENCE_ENRICHMENT_CACHE_TTL_SECONDS:
            _evidence_enrichment_cache.pop(cache_key, None)
            return None
        return cached_df.copy()


def set_cached_evidence_enrichment(cache_key: str, df: pd.DataFrame):
    with _evidence_enrichment_cache_lock:
        if len(_evidence_enrichment_cache) >= 4:
            oldest_key = min(
                _evidence_enrichment_cache,
                key=lambda key: _evidence_enrichment_cache[key][0],
            )
            _evidence_enrichment_cache.pop(oldest_key, None)
        _evidence_enrichment_cache[cache_key] = (time.monotonic(), df.copy())


def statcast_player_name_lookup_values(names: list[str]) -> list[str]:
    values = []
    seen = set()
    for name in names:
        normalized = str(name).strip().lower()
        if not normalized:
            continue
        candidates = [normalized]
        if "," not in normalized:
            parts = normalized.split()
            if len(parts) >= 2:
                candidates.append(f"{parts[-1]}, {' '.join(parts[:-1])}")
        for candidate in candidates:
            if candidate and candidate not in seen:
                seen.add(candidate)
                values.append(candidate)
    return values


def normalize_player_name_key(value: Any) -> str | None:
    if value is None or pd.isna(value):
        return None
    text = str(value).strip().lower()
    if not text:
        return None
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def savant_name_to_full_name_key(value: Any) -> str | None:
    text = normalize_player_name_key(value)
    if not text:
        return None
    if "," not in str(value):
        return text
    last, first = [part.strip() for part in str(value).split(",", 1)]
    return normalize_player_name_key(f"{first} {last}")


def merge_evidence_stats(df: pd.DataFrame, stats_df: pd.DataFrame, key_column: str, stats_columns: list[str]) -> pd.DataFrame:
    if len(df) == 0 or len(stats_df) == 0 or key_column not in df.columns or key_column not in stats_df.columns:
        return df

    working = df.copy()
    stats = stats_df[[key_column, *[column for column in stats_columns if column in stats_df.columns]]].copy()
    if key_column.endswith("_id") or key_column == "batter_id":
        working[key_column] = pd.to_numeric(working[key_column], errors="coerce").astype("Int64").astype(str)
        stats[key_column] = pd.to_numeric(stats[key_column], errors="coerce").astype("Int64").astype(str)
    else:
        working[key_column] = working[key_column].astype(str)
        stats[key_column] = stats[key_column].astype(str)
    merged = working.merge(stats, on=key_column, how="left", suffixes=("", "__fresh"))
    for column in stats_columns:
        fresh_column = f"{column}__fresh"
        if fresh_column not in merged.columns:
            continue
        if column in merged.columns:
            merged[column] = merged[fresh_column].combine_first(merged[column])
        else:
            merged[column] = merged[fresh_column]
        merged = merged.drop(columns=[fresh_column])
    return merged


def merge_evidence_stats_by_name(
    df: pd.DataFrame,
    stats_df: pd.DataFrame,
    row_name_column: str,
    stats_name_column: str,
    stats_columns: list[str],
) -> pd.DataFrame:
    if (
        len(df) == 0
        or len(stats_df) == 0
        or row_name_column not in df.columns
        or stats_name_column not in stats_df.columns
    ):
        return df

    working = df.copy()
    stats = stats_df[[stats_name_column, *[column for column in stats_columns if column in stats_df.columns]]].copy()
    working["__player_name_key"] = working[row_name_column].apply(normalize_player_name_key)
    stats["__player_name_key"] = stats[stats_name_column].apply(normalize_player_name_key)
    stats = stats.dropna(subset=["__player_name_key"]).drop_duplicates("__player_name_key")
    merged = working.merge(
        stats.drop(columns=[stats_name_column]),
        on="__player_name_key",
        how="left",
        suffixes=("", "__fresh"),
    )
    for column in stats_columns:
        fresh_column = f"{column}__fresh"
        if fresh_column not in merged.columns:
            continue
        if column in merged.columns:
            merged[column] = merged[column].combine_first(merged[fresh_column])
        else:
            merged[column] = merged[fresh_column]
        merged = merged.drop(columns=[fresh_column])
    return merged.drop(columns=["__player_name_key"], errors="ignore")


def filter_stats_to_matching_row_names(
    rows_df: pd.DataFrame,
    stats_df: pd.DataFrame,
    row_key_column: str,
    row_name_column: str,
    stats_key_column: str,
    stats_name_column: str,
) -> pd.DataFrame:
    if (
        len(rows_df) == 0
        or len(stats_df) == 0
        or row_key_column not in rows_df.columns
        or row_name_column not in rows_df.columns
        or stats_key_column not in stats_df.columns
        or stats_name_column not in stats_df.columns
    ):
        return stats_df

    row_keys = rows_df[[row_key_column, row_name_column]].copy()
    row_keys["__key"] = row_keys[row_key_column].apply(normalized_int_key)
    row_keys["__row_name_key"] = row_keys[row_name_column].apply(normalize_player_name_key)
    key_to_name = (
        row_keys.dropna(subset=["__key", "__row_name_key"])
        .drop_duplicates("__key")
        .set_index("__key")["__row_name_key"]
        .to_dict()
    )
    if not key_to_name:
        return stats_df

    stats = stats_df.copy()
    stats["__key"] = stats[stats_key_column].apply(normalized_int_key)
    stats["__row_name_key"] = stats["__key"].map(key_to_name)
    stats["__stats_name_key"] = stats[stats_name_column].apply(normalize_player_name_key)
    keep = (
        stats["__row_name_key"].isna()
        | stats["__stats_name_key"].isna()
        | (stats["__row_name_key"] == stats["__stats_name_key"])
    )
    return stats.loc[keep].drop(columns=["__key", "__row_name_key", "__stats_name_key"], errors="ignore")


def numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    if column not in df.columns:
        return pd.Series([pd.NA] * len(df), index=df.index)
    return pd.to_numeric(df[column], errors="coerce")


def recompute_data_quality_flag(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return df

    working = df.copy()
    if "data_quality_flag" not in working.columns:
        working["data_quality_flag"] = pd.NA

    batter_ok = numeric_column(working, "batter_season_batting_avg_before").notna()
    pitcher_ok = numeric_column(working, "opp_pitcher_season_xwoba_allowed_before").notna()
    pitcher_split_ok = numeric_column(working, "pitcher_split_xwoba_allowed_before").notna()
    batter_split_ok = numeric_column(working, "batter_split_xwoba_before").notna()

    complete = batter_ok & pitcher_ok & pitcher_split_ok & batter_split_ok
    pitcher_history_only = batter_ok & pitcher_ok & ~(pitcher_split_ok & batter_split_ok)
    missing_pitcher = batter_ok & ~pitcher_ok
    missing_batter = ~batter_ok

    working.loc[complete, "data_quality_flag"] = "complete_matchup"
    working.loc[pitcher_history_only, "data_quality_flag"] = "missing_pitcher_split"
    working.loc[missing_pitcher, "data_quality_flag"] = "missing_pitcher_history_and_split"
    working.loc[missing_batter, "data_quality_flag"] = "missing_batter_history"
    working["data_quality_bucket"] = working["data_quality_flag"].apply(
        lambda value: "complete" if value == "complete_matchup" else "incomplete"
    )
    return working


BatterEvidenceColumns = [
    "batter_season_at_bats_before",
    "batter_season_hits_before",
    "batter_season_batting_avg_before",
    "batter_season_woba_before",
    "batter_season_xba_before",
    "batter_season_xslg_before",
    "batter_season_xwoba_before",
    "batter_season_hard_hit_rate_before",
    "batter_season_barrel_rate_before",
    "batter_season_avg_exit_velocity_before",
    "batter_season_avg_launch_angle_before",
    "batter_last_7_games_hit_rate",
    "batter_last_14_games_hit_rate",
]

PitcherEvidenceColumns = [
    "opp_pitcher_season_batting_avg_allowed_before",
    "opp_pitcher_season_woba_allowed_before",
    "opp_pitcher_season_xba_allowed_before",
    "opp_pitcher_season_xslg_allowed_before",
    "opp_pitcher_season_xwoba_allowed_before",
    "opp_pitcher_season_hard_hit_rate_allowed_before",
    "opp_pitcher_season_barrel_rate_allowed_before",
    "opp_pitcher_season_avg_exit_velocity_allowed_before",
    "opp_pitcher_season_avg_launch_angle_allowed_before",
    "opp_pitcher_last_3_games_xba_allowed",
    "opp_pitcher_last_3_games_xslg_allowed",
    "opp_pitcher_last_3_games_xwoba_allowed",
    "opp_pitcher_last_3_games_hard_hit_rate_allowed",
    "opp_pitcher_last_3_games_barrel_rate_allowed",
    "pitcher_split_xba_allowed_before",
    "pitcher_split_xslg_allowed_before",
    "pitcher_split_xwoba_allowed_before",
    "pitcher_split_hard_hit_rate_allowed_before",
    "pitcher_split_barrel_rate_allowed_before",
]

BatterSavantSeasonColumns = [
    "batter_season_batting_avg_before",
    "batter_season_woba_before",
    "batter_season_xba_before",
    "batter_season_xslg_before",
    "batter_season_xwoba_before",
    "batter_season_hard_hit_rate_before",
    "batter_season_barrel_rate_before",
    "batter_season_avg_exit_velocity_before",
    "batter_season_avg_launch_angle_before",
]

PitcherSavantSeasonColumns = [
    "opp_pitcher_season_batting_avg_allowed_before",
    "opp_pitcher_season_woba_allowed_before",
    "opp_pitcher_season_xba_allowed_before",
    "opp_pitcher_season_xslg_allowed_before",
    "opp_pitcher_season_xwoba_allowed_before",
    "opp_pitcher_season_hard_hit_rate_allowed_before",
    "opp_pitcher_season_barrel_rate_allowed_before",
    "opp_pitcher_season_avg_exit_velocity_allowed_before",
    "opp_pitcher_season_avg_launch_angle_allowed_before",
]


def clear_evidence_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    working = df.copy()
    for column in columns:
        if column in working.columns:
            working[column] = pd.NA
    return working


def parse_baseball_decimal(value: Any) -> float | None:
    if value is None:
        return None
    text_value = str(value).strip()
    if not text_value or text_value in {"-.--", ".---", "---"}:
        return None
    if text_value.startswith("."):
        text_value = f"0{text_value}"
    try:
        return float(text_value)
    except ValueError:
        return None


def fetch_official_batter_season_stats(batter_ids: list[int], season_year: int) -> pd.DataFrame:
    if not batter_ids:
        return pd.DataFrame()

    params = urllib.parse.urlencode(
        {
            "personIds": ",".join(str(player_id) for player_id in batter_ids),
            "hydrate": f"stats(group=[hitting],type=[season],season={season_year})",
        }
    )
    url = f"{MLB_API_BASE_URL}/people?{params}"

    try:
        with urllib.request.urlopen(url, timeout=15) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception:
        print("Official batter season stat enrichment failed.")
        print(traceback.format_exc())
        return pd.DataFrame()

    rows = []
    for person in payload.get("people", []):
        splits = (person.get("stats") or [{}])[0].get("splits") or []
        if not splits:
            continue
        stat = splits[0].get("stat") or {}
        rows.append(
            {
                "batter_id": str(person.get("id")),
                "official_batter_name": normalize_player_name_key(person.get("fullName")),
                "batter_season_at_bats_before": stat.get("atBats"),
                "batter_season_hits_before": stat.get("hits"),
                "batter_season_batting_avg_before": parse_baseball_decimal(stat.get("avg")),
            }
        )

    return pd.DataFrame(rows)


def select_existing_columns(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    return df[[column for column in columns if column in df.columns]].copy()


def savant_percentage_rate(
    df: pd.DataFrame,
    source_columns: list[str],
    numerator_column: str | None = None,
    denominator_column: str | None = None,
) -> pd.Series:
    """
    Returns a decimal rate from Savant percentage columns.

    Savant exposes both Barrel % and Barrel/PA in nearby columns. The drawer
    wants batted-ball Barrel %, so callers should pass only BBE-based columns
    or a barrels / batted-ball denominator fallback.
    """
    result = pd.Series(pd.NA, index=df.index, dtype="Float64")
    for column in source_columns:
        if column not in df.columns:
            continue
        values = pd.to_numeric(df[column], errors="coerce") / 100
        result = result.combine_first(values)

    if numerator_column and denominator_column and {numerator_column, denominator_column}.issubset(df.columns):
        numerator = pd.to_numeric(df[numerator_column], errors="coerce")
        denominator = pd.to_numeric(df[denominator_column], errors="coerce")
        fallback = numerator.where(denominator > 0) / denominator.where(denominator > 0)
        result = result.combine_first(fallback)

    return result


@lru_cache(maxsize=1)
def pybaseball_statcast_functions():
    from pybaseball import (
        statcast_batter_exitvelo_barrels,
        statcast_batter_expected_stats,
        statcast_pitcher_exitvelo_barrels,
        statcast_pitcher_expected_stats,
    )

    return {
        "statcast_batter_exitvelo_barrels": statcast_batter_exitvelo_barrels,
        "statcast_batter_expected_stats": statcast_batter_expected_stats,
        "statcast_pitcher_exitvelo_barrels": statcast_pitcher_exitvelo_barrels,
        "statcast_pitcher_expected_stats": statcast_pitcher_expected_stats,
    }


@lru_cache(maxsize=4)
def fetch_savant_batter_season_evidence(season_year: int) -> pd.DataFrame:
    try:
        pybaseball_functions = pybaseball_statcast_functions()
        statcast_batter_expected_stats = pybaseball_functions["statcast_batter_expected_stats"]
        statcast_batter_exitvelo_barrels = pybaseball_functions["statcast_batter_exitvelo_barrels"]
        expected_df = statcast_batter_expected_stats(season_year, 1)
        contact_df = statcast_batter_exitvelo_barrels(season_year, 1)
    except Exception:
        print("Savant batter season evidence enrichment failed.")
        print(traceback.format_exc())
        return pd.DataFrame()

    if len(expected_df) == 0:
        return pd.DataFrame()

    expected = expected_df.rename(
        columns={
            "player_id": "batter_id",
            "last_name, first_name": "savant_batter_name",
            "ba": "batter_season_batting_avg_before",
            "woba": "batter_season_woba_before",
            "est_ba": "batter_season_xba_before",
            "est_slg": "batter_season_xslg_before",
            "est_woba": "batter_season_xwoba_before",
        }
    )
    expected["batter_id"] = expected["batter_id"].apply(normalized_int_key)
    expected = select_existing_columns(
        expected,
        [
            "batter_id",
            "savant_batter_name",
            "batter_season_batting_avg_before",
            "batter_season_woba_before",
            "batter_season_xba_before",
            "batter_season_xslg_before",
            "batter_season_xwoba_before",
        ],
    )

    if len(contact_df) == 0:
        return expected

    contact = contact_df.rename(
        columns={
            "player_id": "batter_id",
            "last_name, first_name": "savant_batter_name",
            "avg_hit_speed": "batter_season_avg_exit_velocity_before",
            "avg_hit_angle": "batter_season_avg_launch_angle_before",
        }
    )
    contact["batter_id"] = contact["batter_id"].apply(normalized_int_key)
    contact["batter_season_hard_hit_rate_before"] = savant_percentage_rate(
        contact_df,
        ["hard_hit_percent", "ev95percent"],
        "ev95plus",
        "attempts",
    )
    contact["batter_season_barrel_rate_before"] = savant_percentage_rate(
        contact_df,
        ["barrel_batted_rate", "brl_percent"],
        "barrels",
        "attempts",
    )
    contact = select_existing_columns(
        contact,
        [
            "batter_id",
            "savant_batter_name",
            "batter_season_avg_exit_velocity_before",
            "batter_season_avg_launch_angle_before",
            "batter_season_hard_hit_rate_before",
            "batter_season_barrel_rate_before",
        ],
    )

    merged = expected.merge(contact, on="batter_id", how="left", suffixes=("", "__contact"))
    if "savant_batter_name__contact" in merged.columns:
        merged["savant_batter_name"] = merged["savant_batter_name"].combine_first(merged["savant_batter_name__contact"])
        merged = merged.drop(columns=["savant_batter_name__contact"])
    merged["savant_batter_name"] = merged["savant_batter_name"].apply(savant_name_to_full_name_key)
    return merged


@lru_cache(maxsize=4)
def fetch_savant_pitcher_season_evidence(season_year: int) -> pd.DataFrame:
    try:
        pybaseball_functions = pybaseball_statcast_functions()
        statcast_pitcher_expected_stats = pybaseball_functions["statcast_pitcher_expected_stats"]
        statcast_pitcher_exitvelo_barrels = pybaseball_functions["statcast_pitcher_exitvelo_barrels"]
        expected_df = statcast_pitcher_expected_stats(season_year, 1)
        contact_df = statcast_pitcher_exitvelo_barrels(season_year, 1)
    except Exception:
        print("Savant pitcher season evidence enrichment failed.")
        print(traceback.format_exc())
        return pd.DataFrame()

    if len(expected_df) == 0:
        return pd.DataFrame()

    expected = expected_df.rename(
        columns={
            "player_id": "pitcher_id",
            "last_name, first_name": "savant_pitcher_name",
            "ba": "opp_pitcher_season_batting_avg_allowed_before",
            "woba": "opp_pitcher_season_woba_allowed_before",
            "est_ba": "opp_pitcher_season_xba_allowed_before",
            "est_slg": "opp_pitcher_season_xslg_allowed_before",
            "est_woba": "opp_pitcher_season_xwoba_allowed_before",
        }
    )
    expected["pitcher_id"] = expected["pitcher_id"].apply(normalized_int_key)
    expected = select_existing_columns(
        expected,
        [
            "pitcher_id",
            "savant_pitcher_name",
            "opp_pitcher_season_batting_avg_allowed_before",
            "opp_pitcher_season_woba_allowed_before",
            "opp_pitcher_season_xba_allowed_before",
            "opp_pitcher_season_xslg_allowed_before",
            "opp_pitcher_season_xwoba_allowed_before",
        ],
    )

    if len(contact_df) == 0:
        return expected

    contact = contact_df.rename(
        columns={
            "player_id": "pitcher_id",
            "last_name, first_name": "savant_pitcher_name",
            "avg_hit_speed": "opp_pitcher_season_avg_exit_velocity_allowed_before",
            "avg_hit_angle": "opp_pitcher_season_avg_launch_angle_allowed_before",
        }
    )
    contact["pitcher_id"] = contact["pitcher_id"].apply(normalized_int_key)
    contact["opp_pitcher_season_hard_hit_rate_allowed_before"] = savant_percentage_rate(
        contact_df,
        ["hard_hit_percent", "ev95percent"],
        "ev95plus",
        "attempts",
    )
    contact["opp_pitcher_season_barrel_rate_allowed_before"] = savant_percentage_rate(
        contact_df,
        ["barrel_batted_rate", "brl_percent"],
        "barrels",
        "attempts",
    )
    contact = select_existing_columns(
        contact,
        [
            "pitcher_id",
            "savant_pitcher_name",
            "opp_pitcher_season_avg_exit_velocity_allowed_before",
            "opp_pitcher_season_avg_launch_angle_allowed_before",
            "opp_pitcher_season_hard_hit_rate_allowed_before",
            "opp_pitcher_season_barrel_rate_allowed_before",
        ],
    )

    merged = expected.merge(contact, on="pitcher_id", how="left", suffixes=("", "__contact"))
    if "savant_pitcher_name__contact" in merged.columns:
        merged["savant_pitcher_name"] = merged["savant_pitcher_name"].combine_first(merged["savant_pitcher_name__contact"])
        merged = merged.drop(columns=["savant_pitcher_name__contact"])
    merged["savant_pitcher_name"] = merged["savant_pitcher_name"].apply(savant_name_to_full_name_key)
    return merged


def enrich_pick_evidence_from_statcast(df: pd.DataFrame, game_date: str | None = None) -> pd.DataFrame:
    """
    Recomputes drawer-facing evidence from regular-season Statcast rows.

    Prediction CSVs are artifact-backed and can lag after deploys or pipeline
    retries. The drawer should still show trustworthy season evidence, so these
    display fields are rebuilt from raw_statcast through the last completed game
    before the target slate.
    """
    if len(df) == 0:
        return df

    target_date = game_date
    if not target_date and "game_date" in df.columns:
        date_values = df["game_date"].dropna().astype(str)
        if len(date_values) > 0:
            target_date = date_values.max()
    target_date = target_date or current_mlb_date_string()
    season_year = int(str(target_date)[:4])

    working = df.copy()
    batter_ids = normalized_int_values(working.get("batter_id", pd.Series(dtype=object)))
    pitcher_ids = normalized_int_values(working.get("opposing_starting_pitcher_id", pd.Series(dtype=object)))
    pitcher_names = normalized_text_values(working.get("opposing_starting_pitcher_name", pd.Series(dtype=object)))
    cache_key = evidence_enrichment_cache_key(working, target_date)
    cached_enrichment = get_cached_evidence_enrichment(cache_key)
    if cached_enrichment is not None:
        return cached_enrichment

    if batter_ids:
        working = clear_evidence_columns(working, BatterEvidenceColumns)
        batter_query = text(
            """
            WITH pa AS (
                SELECT
                    batter::text AS batter_id,
                    game_date,
                    game_pk,
                    events,
                    woba_value,
                    woba_denom,
                    estimated_ba_using_speedangle,
                    estimated_slg_using_speedangle,
                    estimated_woba_using_speedangle,
                    bb_type,
                    launch_speed,
                    launch_angle,
                    launch_speed_angle,
                    description,
                    zone
                FROM raw_statcast
                WHERE game_type = 'R'
                  AND game_year = :season_year
                  AND CAST(game_date AS date) < CAST(:target_date AS date)
                  AND batter IN :batter_ids
                  AND events IS NOT NULL
            ),
            batter_games AS (
                SELECT
                    batter_id,
                    game_date,
                    game_pk,
                    SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) AS at_bats,
                    SUM(CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1 ELSE 0 END) AS hits,
                    SUM(CASE WHEN events = 'strikeout' THEN 1 ELSE 0 END) AS strikeouts,
                    SUM(CASE WHEN events IN ('walk', 'intent_walk') THEN 1 ELSE 0 END) AS walks,
                    CASE WHEN SUM(CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1 ELSE 0 END) > 0 THEN 1 ELSE 0 END AS had_hit
                FROM pa
                GROUP BY batter_id, game_date, game_pk
            ),
            recent_games AS (
                SELECT
                    *,
                    ROW_NUMBER() OVER (PARTITION BY batter_id ORDER BY game_date DESC, game_pk DESC) AS recent_order
                FROM batter_games
            ),
            recent_stats AS (
                SELECT
                    batter_id,
                    AVG(CASE WHEN recent_order <= 7 THEN had_hit::numeric ELSE NULL END) AS batter_last_7_games_hit_rate,
                    AVG(CASE WHEN recent_order <= 14 THEN had_hit::numeric ELSE NULL END) AS batter_last_14_games_hit_rate
                FROM recent_games
                GROUP BY batter_id
            ),
            season_stats AS (
                SELECT
                    batter_id,
                    SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) AS batter_season_at_bats_before,
                    SUM(CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1 ELSE 0 END) AS batter_season_hits_before,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1 ELSE 0 END)::numeric
                             / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS batter_season_batting_avg_before,
                    CASE WHEN SUM(woba_denom) > 0 THEN SUM(woba_value)::numeric / SUM(woba_denom) ELSE NULL END AS batter_season_woba_before,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_ba_using_speedangle,
                                    CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1.0 ELSE 0.0 END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS batter_season_xba_before,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_slg_using_speedangle,
                                    CASE
                                        WHEN events = 'single' THEN 1.0
                                        WHEN events = 'double' THEN 2.0
                                        WHEN events = 'triple' THEN 3.0
                                        WHEN events = 'home_run' THEN 4.0
                                        ELSE 0.0
                                    END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS batter_season_xslg_before,
                    CASE
                        WHEN SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) > 0
                        THEN SUM(CASE WHEN woba_denom > 0 THEN COALESCE(estimated_woba_using_speedangle, woba_value, 0.0) ELSE 0.0 END)::numeric
                             / SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END)
                        ELSE NULL
                    END AS batter_season_xwoba_before,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS batter_season_hard_hit_rate_before,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS batter_season_barrel_rate_before,
                    AVG(launch_speed) AS batter_season_avg_exit_velocity_before,
                    AVG(launch_angle) AS batter_season_avg_launch_angle_before
                FROM pa
                GROUP BY batter_id
            )
            SELECT
                s.*,
                r.batter_last_7_games_hit_rate,
                r.batter_last_14_games_hit_rate
            FROM season_stats s
            LEFT JOIN recent_stats r ON s.batter_id = r.batter_id
            """
        ).bindparams(bindparam("batter_ids", expanding=True))
        try:
            with engine.connect() as conn:
                batter_stats = pd.read_sql(
                    batter_query,
                    conn,
                    params={"season_year": season_year, "target_date": target_date, "batter_ids": batter_ids},
                )
        except Exception:
            print("Batter evidence enrichment failed.")
            print(traceback.format_exc())
            batter_stats = pd.DataFrame()
        if len(batter_stats) > 0:
            working = merge_evidence_stats(
                working,
                batter_stats,
                "batter_id",
                BatterEvidenceColumns,
            )
        savant_batter_stats = fetch_savant_batter_season_evidence(season_year)
        if len(savant_batter_stats) > 0:
            working = clear_evidence_columns(working, BatterSavantSeasonColumns)
            id_safe_savant_batter_stats = filter_stats_to_matching_row_names(
                working,
                savant_batter_stats,
                "batter_id",
                "batter_name",
                "batter_id",
                "savant_batter_name",
            )
            working = merge_evidence_stats(
                working,
                id_safe_savant_batter_stats,
                "batter_id",
                BatterSavantSeasonColumns,
            )
            working = merge_evidence_stats_by_name(
                working,
                savant_batter_stats,
                "batter_name",
                "savant_batter_name",
                BatterSavantSeasonColumns,
            )
        official_batter_stats = fetch_official_batter_season_stats(batter_ids, season_year)
        if len(official_batter_stats) > 0:
            id_safe_official_batter_stats = filter_stats_to_matching_row_names(
                working,
                official_batter_stats,
                "batter_id",
                "batter_name",
                "batter_id",
                "official_batter_name",
            )
            working = merge_evidence_stats(
                working,
                id_safe_official_batter_stats,
                "batter_id",
                [
                    "batter_season_at_bats_before",
                    "batter_season_hits_before",
                    "batter_season_batting_avg_before",
                ],
            )

    if pitcher_ids:
        working = clear_evidence_columns(working, PitcherEvidenceColumns)
        pitcher_query = text(
            """
            WITH pa AS (
                SELECT
                    pitcher::text AS pitcher_id,
                    stand AS batter_stand,
                    game_date,
                    game_pk,
                    events,
                    woba_value,
                    woba_denom,
                    estimated_ba_using_speedangle,
                    estimated_slg_using_speedangle,
                    estimated_woba_using_speedangle,
                    bb_type,
                    launch_speed,
                    launch_angle,
                    launch_speed_angle
                FROM raw_statcast
                WHERE game_type = 'R'
                  AND game_year = :season_year
                  AND CAST(game_date AS date) < CAST(:target_date AS date)
                  AND pitcher IN :pitcher_ids
                  AND pitcher IS NOT NULL
                  AND events IS NOT NULL
            ),
            pitcher_games AS (
                SELECT
                    pitcher_id,
                    game_date,
                    game_pk,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_ba_using_speedangle,
                                    CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1.0 ELSE 0.0 END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS game_xba_allowed,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_slg_using_speedangle,
                                    CASE
                                        WHEN events = 'single' THEN 1.0
                                        WHEN events = 'double' THEN 2.0
                                        WHEN events = 'triple' THEN 3.0
                                        WHEN events = 'home_run' THEN 4.0
                                        ELSE 0.0
                                    END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS game_xslg_allowed,
                    CASE
                        WHEN SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) > 0
                        THEN SUM(CASE WHEN woba_denom > 0 THEN COALESCE(estimated_woba_using_speedangle, woba_value, 0.0) ELSE 0.0 END)::numeric
                             / SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END)
                        ELSE NULL
                    END AS game_xwoba_allowed,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS game_hard_hit_rate_allowed,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS game_barrel_rate_allowed,
                    SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) AS game_xstat_at_bats_allowed,
                    SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) AS game_xwoba_denom_allowed,
                    COUNT(launch_speed) AS game_batted_balls_allowed,
                    SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END) AS game_hard_hit_balls_allowed,
                    SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END) AS game_barrels_allowed
                FROM pa
                GROUP BY pitcher_id, game_date, game_pk
            ),
            recent_games AS (
                SELECT
                    *,
                    ROW_NUMBER() OVER (PARTITION BY pitcher_id ORDER BY game_date DESC, game_pk DESC) AS recent_order
                FROM pitcher_games
            ),
            season_stats AS (
                SELECT
                    pitcher_id,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1 ELSE 0 END)::numeric
                             / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_season_batting_avg_allowed_before,
                    CASE WHEN SUM(woba_denom) > 0 THEN SUM(woba_value)::numeric / SUM(woba_denom) ELSE NULL END AS opp_pitcher_season_woba_allowed_before,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_ba_using_speedangle,
                                    CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1.0 ELSE 0.0 END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_season_xba_allowed_before,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_slg_using_speedangle,
                                    CASE
                                        WHEN events = 'single' THEN 1.0
                                        WHEN events = 'double' THEN 2.0
                                        WHEN events = 'triple' THEN 3.0
                                        WHEN events = 'home_run' THEN 4.0
                                        ELSE 0.0
                                    END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_season_xslg_allowed_before,
                    CASE
                        WHEN SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) > 0
                        THEN SUM(CASE WHEN woba_denom > 0 THEN COALESCE(estimated_woba_using_speedangle, woba_value, 0.0) ELSE 0.0 END)::numeric
                             / SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_season_xwoba_allowed_before,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS opp_pitcher_season_hard_hit_rate_allowed_before,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS opp_pitcher_season_barrel_rate_allowed_before,
                    AVG(launch_speed) AS opp_pitcher_season_avg_exit_velocity_allowed_before,
                    AVG(launch_angle) AS opp_pitcher_season_avg_launch_angle_allowed_before
                FROM pa
                GROUP BY pitcher_id
            ),
            recent_stats AS (
                SELECT
                    pitcher_id,
                    CASE
                        WHEN SUM(CASE WHEN recent_order <= 3 THEN game_xstat_at_bats_allowed ELSE 0 END) > 0
                        THEN SUM(CASE WHEN recent_order <= 3 THEN game_xba_allowed * game_xstat_at_bats_allowed ELSE 0 END)::numeric
                             / SUM(CASE WHEN recent_order <= 3 THEN game_xstat_at_bats_allowed ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_last_3_games_xba_allowed,
                    CASE
                        WHEN SUM(CASE WHEN recent_order <= 3 THEN game_xstat_at_bats_allowed ELSE 0 END) > 0
                        THEN SUM(CASE WHEN recent_order <= 3 THEN game_xslg_allowed * game_xstat_at_bats_allowed ELSE 0 END)::numeric
                             / SUM(CASE WHEN recent_order <= 3 THEN game_xstat_at_bats_allowed ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_last_3_games_xslg_allowed,
                    CASE
                        WHEN SUM(CASE WHEN recent_order <= 3 THEN game_xwoba_denom_allowed ELSE 0 END) > 0
                        THEN SUM(CASE WHEN recent_order <= 3 THEN game_xwoba_allowed * game_xwoba_denom_allowed ELSE 0 END)::numeric
                             / SUM(CASE WHEN recent_order <= 3 THEN game_xwoba_denom_allowed ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_last_3_games_xwoba_allowed,
                    CASE
                        WHEN SUM(CASE WHEN recent_order <= 3 THEN game_batted_balls_allowed ELSE 0 END) > 0
                        THEN SUM(CASE WHEN recent_order <= 3 THEN game_hard_hit_balls_allowed ELSE 0 END)::numeric
                             / SUM(CASE WHEN recent_order <= 3 THEN game_batted_balls_allowed ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_last_3_games_hard_hit_rate_allowed,
                    CASE
                        WHEN SUM(CASE WHEN recent_order <= 3 THEN game_batted_balls_allowed ELSE 0 END) > 0
                        THEN SUM(CASE WHEN recent_order <= 3 THEN game_barrels_allowed ELSE 0 END)::numeric
                             / SUM(CASE WHEN recent_order <= 3 THEN game_batted_balls_allowed ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_last_3_games_barrel_rate_allowed
                FROM recent_games
                GROUP BY pitcher_id
            ),
            split_stats AS (
                SELECT
                    pitcher_id,
                    batter_stand,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_ba_using_speedangle,
                                    CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1.0 ELSE 0.0 END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS pitcher_split_xba_allowed_before,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_slg_using_speedangle,
                                    CASE
                                        WHEN events = 'single' THEN 1.0
                                        WHEN events = 'double' THEN 2.0
                                        WHEN events = 'triple' THEN 3.0
                                        WHEN events = 'home_run' THEN 4.0
                                        ELSE 0.0
                                    END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS pitcher_split_xslg_allowed_before,
                    CASE
                        WHEN SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) > 0
                        THEN SUM(CASE WHEN woba_denom > 0 THEN COALESCE(estimated_woba_using_speedangle, woba_value, 0.0) ELSE 0.0 END)::numeric
                             / SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END)
                        ELSE NULL
                    END AS pitcher_split_xwoba_allowed_before,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS pitcher_split_hard_hit_rate_allowed_before,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS pitcher_split_barrel_rate_allowed_before
                FROM pa
                GROUP BY pitcher_id, batter_stand
            )
            SELECT
                s.*,
                r.opp_pitcher_last_3_games_xba_allowed,
                r.opp_pitcher_last_3_games_xslg_allowed,
                r.opp_pitcher_last_3_games_xwoba_allowed,
                r.opp_pitcher_last_3_games_hard_hit_rate_allowed,
                r.opp_pitcher_last_3_games_barrel_rate_allowed,
                sp.batter_stand AS matchup_batter_stand,
                sp.pitcher_split_xba_allowed_before,
                sp.pitcher_split_xslg_allowed_before,
                sp.pitcher_split_xwoba_allowed_before,
                sp.pitcher_split_hard_hit_rate_allowed_before,
                sp.pitcher_split_barrel_rate_allowed_before
            FROM season_stats s
            LEFT JOIN recent_stats r ON s.pitcher_id = r.pitcher_id
            LEFT JOIN split_stats sp ON s.pitcher_id = sp.pitcher_id
            """
        ).bindparams(bindparam("pitcher_ids", expanding=True))
        try:
            with engine.connect() as conn:
                pitcher_stats = pd.read_sql(
                    pitcher_query,
                    conn,
                    params={"season_year": season_year, "target_date": target_date, "pitcher_ids": pitcher_ids},
                )
        except Exception:
            print("Pitcher evidence enrichment failed.")
            print(traceback.format_exc())
            pitcher_stats = pd.DataFrame()

        if len(pitcher_stats) > 0:
            working["pitcher_id"] = (
                working.get("opposing_starting_pitcher_id", pd.Series(dtype=object))
                .apply(normalized_int_key)
            )
            if "matchup_batter_stand" not in working.columns:
                working["matchup_batter_stand"] = pd.NA
            fallback_stand = working.get("batter_stand", pd.Series([pd.NA] * len(working), index=working.index)).astype(str).str.upper()
            pitcher_throws = working.get(
                "opposing_starting_pitcher_throws",
                pd.Series([pd.NA] * len(working), index=working.index),
            ).astype(str).str.upper()
            computed_stand = fallback_stand.copy()
            computed_stand = computed_stand.mask((fallback_stand == "S") & (pitcher_throws == "R"), "L")
            computed_stand = computed_stand.mask((fallback_stand == "S") & (pitcher_throws == "L"), "R")
            existing_stand = working["matchup_batter_stand"].astype(str).str.upper()
            working["matchup_batter_stand"] = existing_stand.where(existing_stand.isin(["L", "R"]), computed_stand)
            pitcher_stats["pitcher_id"] = pitcher_stats["pitcher_id"].apply(normalized_int_key)
            pitcher_stats["matchup_batter_stand"] = pitcher_stats["matchup_batter_stand"].astype(str).str.upper()
            merged = working.merge(
                pitcher_stats[["pitcher_id", "matchup_batter_stand", *PitcherEvidenceColumns]],
                on=["pitcher_id", "matchup_batter_stand"],
                how="left",
                suffixes=("", "__fresh"),
            )
            for column in PitcherEvidenceColumns:
                fresh_column = f"{column}__fresh"
                if fresh_column not in merged.columns:
                    continue
                if column in merged.columns:
                    merged[column] = merged[fresh_column].combine_first(merged[column])
                else:
                    merged[column] = merged[fresh_column]
                merged = merged.drop(columns=[fresh_column])
            working = merged.drop(columns=["pitcher_id"], errors="ignore")

        savant_pitcher_stats = fetch_savant_pitcher_season_evidence(season_year)
        if len(savant_pitcher_stats) > 0:
            working = clear_evidence_columns(working, PitcherSavantSeasonColumns)
            working["pitcher_id"] = (
                working.get("opposing_starting_pitcher_id", pd.Series(dtype=object))
                .apply(normalized_int_key)
            )
            id_safe_savant_pitcher_stats = filter_stats_to_matching_row_names(
                working,
                savant_pitcher_stats,
                "pitcher_id",
                "opposing_starting_pitcher_name",
                "pitcher_id",
                "savant_pitcher_name",
            )
            merged = working.merge(
                id_safe_savant_pitcher_stats[["pitcher_id", *PitcherSavantSeasonColumns]],
                on="pitcher_id",
                how="left",
                suffixes=("", "__fresh"),
            )
            for column in PitcherSavantSeasonColumns:
                fresh_column = f"{column}__fresh"
                if fresh_column not in merged.columns:
                    continue
                if column in merged.columns:
                    merged[column] = merged[fresh_column].combine_first(merged[column])
                else:
                    merged[column] = merged[fresh_column]
                merged = merged.drop(columns=[fresh_column])
            working = merged.drop(columns=["pitcher_id"], errors="ignore")
            working = merge_evidence_stats_by_name(
                working,
                savant_pitcher_stats,
                "opposing_starting_pitcher_name",
                "savant_pitcher_name",
                PitcherSavantSeasonColumns,
            )

    if pitcher_names:
        if not pitcher_ids:
            working = clear_evidence_columns(working, PitcherEvidenceColumns)

        pitcher_name_query = text(
            """
            WITH pa AS (
                SELECT
                    CASE
                        WHEN position(',' in player_name) > 0
                        THEN lower(trim(split_part(player_name, ',', 2)) || ' ' || trim(split_part(player_name, ',', 1)))
                        ELSE lower(trim(player_name))
                    END AS pitcher_key,
                    stand AS batter_stand,
                    game_date,
                    game_pk,
                    events,
                    woba_value,
                    woba_denom,
                    estimated_ba_using_speedangle,
                    estimated_slg_using_speedangle,
                    estimated_woba_using_speedangle,
                    launch_speed,
                    launch_angle,
                    launch_speed_angle
                FROM raw_statcast
                WHERE game_type = 'R'
                  AND game_year = :season_year
                  AND CAST(game_date AS date) < CAST(:target_date AS date)
                  AND (
                      lower(trim(player_name)) IN :statcast_pitcher_names
                      OR (
                          CASE
                              WHEN position(',' in player_name) > 0
                              THEN lower(trim(split_part(player_name, ',', 2)) || ' ' || trim(split_part(player_name, ',', 1)))
                              ELSE lower(trim(player_name))
                          END
                      ) IN :pitcher_names
                  )
                  AND pitcher IS NOT NULL
                  AND events IS NOT NULL
            ),
            pitcher_games AS (
                SELECT
                    pitcher_key,
                    game_date,
                    game_pk,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_ba_using_speedangle,
                                    CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1.0 ELSE 0.0 END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS game_xba_allowed,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_slg_using_speedangle,
                                    CASE
                                        WHEN events = 'single' THEN 1.0
                                        WHEN events = 'double' THEN 2.0
                                        WHEN events = 'triple' THEN 3.0
                                        WHEN events = 'home_run' THEN 4.0
                                        ELSE 0.0
                                    END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS game_xslg_allowed,
                    CASE
                        WHEN SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) > 0
                        THEN SUM(CASE WHEN woba_denom > 0 THEN COALESCE(estimated_woba_using_speedangle, woba_value, 0.0) ELSE 0.0 END)::numeric
                             / SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END)
                        ELSE NULL
                    END AS game_xwoba_allowed,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS game_hard_hit_rate_allowed,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS game_barrel_rate_allowed,
                    SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) AS game_xstat_at_bats_allowed,
                    SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) AS game_xwoba_denom_allowed,
                    COUNT(launch_speed) AS game_batted_balls_allowed,
                    SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END) AS game_hard_hit_balls_allowed,
                    SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END) AS game_barrels_allowed
                FROM pa
                GROUP BY pitcher_key, game_date, game_pk
            ),
            recent_games AS (
                SELECT
                    *,
                    ROW_NUMBER() OVER (PARTITION BY pitcher_key ORDER BY game_date DESC, game_pk DESC) AS recent_order
                FROM pitcher_games
            ),
            season_stats AS (
                SELECT
                    pitcher_key,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1 ELSE 0 END)::numeric
                             / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_season_batting_avg_allowed_before,
                    CASE WHEN SUM(woba_denom) > 0 THEN SUM(woba_value)::numeric / SUM(woba_denom) ELSE NULL END AS opp_pitcher_season_woba_allowed_before,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_ba_using_speedangle,
                                    CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1.0 ELSE 0.0 END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_season_xba_allowed_before,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_slg_using_speedangle,
                                    CASE
                                        WHEN events = 'single' THEN 1.0
                                        WHEN events = 'double' THEN 2.0
                                        WHEN events = 'triple' THEN 3.0
                                        WHEN events = 'home_run' THEN 4.0
                                        ELSE 0.0
                                    END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_season_xslg_allowed_before,
                    CASE
                        WHEN SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) > 0
                        THEN SUM(CASE WHEN woba_denom > 0 THEN COALESCE(estimated_woba_using_speedangle, woba_value, 0.0) ELSE 0.0 END)::numeric
                             / SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_season_xwoba_allowed_before,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS opp_pitcher_season_hard_hit_rate_allowed_before,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS opp_pitcher_season_barrel_rate_allowed_before,
                    AVG(launch_speed) AS opp_pitcher_season_avg_exit_velocity_allowed_before,
                    AVG(launch_angle) AS opp_pitcher_season_avg_launch_angle_allowed_before
                FROM pa
                GROUP BY pitcher_key
            ),
            recent_stats AS (
                SELECT
                    pitcher_key,
                    CASE
                        WHEN SUM(CASE WHEN recent_order <= 3 THEN game_xstat_at_bats_allowed ELSE 0 END) > 0
                        THEN SUM(CASE WHEN recent_order <= 3 THEN game_xba_allowed * game_xstat_at_bats_allowed ELSE 0 END)::numeric
                             / SUM(CASE WHEN recent_order <= 3 THEN game_xstat_at_bats_allowed ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_last_3_games_xba_allowed,
                    CASE
                        WHEN SUM(CASE WHEN recent_order <= 3 THEN game_xstat_at_bats_allowed ELSE 0 END) > 0
                        THEN SUM(CASE WHEN recent_order <= 3 THEN game_xslg_allowed * game_xstat_at_bats_allowed ELSE 0 END)::numeric
                             / SUM(CASE WHEN recent_order <= 3 THEN game_xstat_at_bats_allowed ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_last_3_games_xslg_allowed,
                    CASE
                        WHEN SUM(CASE WHEN recent_order <= 3 THEN game_xwoba_denom_allowed ELSE 0 END) > 0
                        THEN SUM(CASE WHEN recent_order <= 3 THEN game_xwoba_allowed * game_xwoba_denom_allowed ELSE 0 END)::numeric
                             / SUM(CASE WHEN recent_order <= 3 THEN game_xwoba_denom_allowed ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_last_3_games_xwoba_allowed,
                    CASE
                        WHEN SUM(CASE WHEN recent_order <= 3 THEN game_batted_balls_allowed ELSE 0 END) > 0
                        THEN SUM(CASE WHEN recent_order <= 3 THEN game_hard_hit_balls_allowed ELSE 0 END)::numeric
                             / SUM(CASE WHEN recent_order <= 3 THEN game_batted_balls_allowed ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_last_3_games_hard_hit_rate_allowed,
                    CASE
                        WHEN SUM(CASE WHEN recent_order <= 3 THEN game_batted_balls_allowed ELSE 0 END) > 0
                        THEN SUM(CASE WHEN recent_order <= 3 THEN game_barrels_allowed ELSE 0 END)::numeric
                             / SUM(CASE WHEN recent_order <= 3 THEN game_batted_balls_allowed ELSE 0 END)
                        ELSE NULL
                    END AS opp_pitcher_last_3_games_barrel_rate_allowed
                FROM recent_games
                GROUP BY pitcher_key
            ),
            split_stats AS (
                SELECT
                    pitcher_key,
                    batter_stand,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_ba_using_speedangle,
                                    CASE WHEN events IN ('single', 'double', 'triple', 'home_run') THEN 1.0 ELSE 0.0 END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS pitcher_split_xba_allowed_before,
                    CASE
                        WHEN SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END) > 0
                        THEN SUM(
                            CASE
                                WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf')
                                THEN COALESCE(
                                    estimated_slg_using_speedangle,
                                    CASE
                                        WHEN events = 'single' THEN 1.0
                                        WHEN events = 'double' THEN 2.0
                                        WHEN events = 'triple' THEN 3.0
                                        WHEN events = 'home_run' THEN 4.0
                                        ELSE 0.0
                                    END
                                )
                                ELSE 0.0
                            END
                        )::numeric / SUM(CASE WHEN events NOT IN ('walk', 'intent_walk', 'hit_by_pitch', 'sac_bunt', 'sac_fly', 'catcher_interf') THEN 1 ELSE 0 END)
                        ELSE NULL
                    END AS pitcher_split_xslg_allowed_before,
                    CASE
                        WHEN SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END) > 0
                        THEN SUM(CASE WHEN woba_denom > 0 THEN COALESCE(estimated_woba_using_speedangle, woba_value, 0.0) ELSE 0.0 END)::numeric
                             / SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END)
                        ELSE NULL
                    END AS pitcher_split_xwoba_allowed_before,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed >= 95 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS pitcher_split_hard_hit_rate_allowed_before,
                    CASE WHEN COUNT(launch_speed) > 0 THEN SUM(CASE WHEN launch_speed_angle = 6 THEN 1 ELSE 0 END)::numeric / COUNT(launch_speed) ELSE NULL END AS pitcher_split_barrel_rate_allowed_before
                FROM pa
                GROUP BY pitcher_key, batter_stand
            )
            SELECT
                s.*,
                r.opp_pitcher_last_3_games_xba_allowed,
                r.opp_pitcher_last_3_games_xslg_allowed,
                r.opp_pitcher_last_3_games_xwoba_allowed,
                r.opp_pitcher_last_3_games_hard_hit_rate_allowed,
                r.opp_pitcher_last_3_games_barrel_rate_allowed,
                sp.batter_stand AS matchup_batter_stand,
                sp.pitcher_split_xba_allowed_before,
                sp.pitcher_split_xslg_allowed_before,
                sp.pitcher_split_xwoba_allowed_before,
                sp.pitcher_split_hard_hit_rate_allowed_before,
                sp.pitcher_split_barrel_rate_allowed_before
            FROM season_stats s
            LEFT JOIN recent_stats r ON s.pitcher_key = r.pitcher_key
            LEFT JOIN split_stats sp ON s.pitcher_key = sp.pitcher_key
            """
        ).bindparams(
            bindparam("pitcher_names", expanding=True),
            bindparam("statcast_pitcher_names", expanding=True),
        )
        try:
            statcast_pitcher_names = statcast_player_name_lookup_values(pitcher_names)
            with engine.connect() as conn:
                pitcher_name_stats = pd.read_sql(
                    pitcher_name_query,
                    conn,
                    params={
                        "season_year": season_year,
                        "target_date": target_date,
                        "pitcher_names": pitcher_names,
                        "statcast_pitcher_names": statcast_pitcher_names,
                    },
                )
        except Exception:
            print("Pitcher name evidence enrichment failed.")
            print(traceback.format_exc())
            pitcher_name_stats = pd.DataFrame()

        if len(pitcher_name_stats) > 0:
            if "matchup_batter_stand" not in working.columns:
                working["matchup_batter_stand"] = pd.NA
            fallback_stand = working.get("batter_stand", pd.Series([pd.NA] * len(working), index=working.index)).astype(str).str.upper()
            pitcher_throws = working.get(
                "opposing_starting_pitcher_throws",
                pd.Series([pd.NA] * len(working), index=working.index),
            ).astype(str).str.upper()
            computed_stand = fallback_stand.copy()
            computed_stand = computed_stand.mask((fallback_stand == "S") & (pitcher_throws == "R"), "L")
            computed_stand = computed_stand.mask((fallback_stand == "S") & (pitcher_throws == "L"), "R")
            existing_stand = working["matchup_batter_stand"].astype(str).str.upper()
            working["matchup_batter_stand"] = existing_stand.where(existing_stand.isin(["L", "R"]), computed_stand)
            working["pitcher_key"] = (
                working.get("opposing_starting_pitcher_name", pd.Series(dtype=object))
                .astype(str)
                .str.strip()
                .str.lower()
            )
            pitcher_name_stats["pitcher_key"] = pitcher_name_stats["pitcher_key"].astype(str)
            pitcher_name_stats["matchup_batter_stand"] = pitcher_name_stats["matchup_batter_stand"].astype(str).str.upper()
            merged = working.merge(
                pitcher_name_stats[["pitcher_key", "matchup_batter_stand", *PitcherEvidenceColumns]],
                on=["pitcher_key", "matchup_batter_stand"],
                how="left",
                suffixes=("", "__fresh"),
            )
            for column in PitcherEvidenceColumns:
                fresh_column = f"{column}__fresh"
                if fresh_column not in merged.columns:
                    continue
                if column in merged.columns:
                    merged[column] = merged[fresh_column].combine_first(merged[column])
                else:
                    merged[column] = merged[fresh_column]
                merged = merged.drop(columns=[fresh_column])
            working = merged.drop(columns=["pitcher_key"], errors="ignore")

        savant_pitcher_stats = fetch_savant_pitcher_season_evidence(season_year)
        if len(savant_pitcher_stats) > 0:
            working = clear_evidence_columns(working, PitcherSavantSeasonColumns)
            working = merge_evidence_stats_by_name(
                working,
                savant_pitcher_stats,
                "opposing_starting_pitcher_name",
                "savant_pitcher_name",
                PitcherSavantSeasonColumns,
            )

    working = recompute_data_quality_flag(working)
    set_cached_evidence_enrichment(cache_key, working)
    return working


def build_watchlist_rows(edge_df: pd.DataFrame, username: str, preferences: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    watch_df = build_watchlist_candidate_df(edge_df, preferences)
    if len(watch_df) == 0:
        return []

    settings = read_bankroll_settings(username)
    if "portfolio_stake_multiplier" in watch_df.columns:
        existing_multiplier = pd.to_numeric(watch_df["portfolio_stake_multiplier"], errors="coerce")
        watch_df["portfolio_stake_multiplier"] = existing_multiplier.fillna(WATCHLIST_STAKE_MULTIPLIER).clip(
            upper=WATCHLIST_STAKE_MULTIPLIER
        )
    else:
        watch_df["portfolio_stake_multiplier"] = WATCHLIST_STAKE_MULTIPLIER
    watch_df = add_bet_sizing(watch_df, settings)

    for column in ["game_date", "batter_id", "batter_name", "team", "opponent", "market", "line"]:
        if column not in watch_df.columns:
            watch_df[column] = pd.NA

    best_rows = []
    for _, group in watch_df.groupby(
        ["game_date", "batter_id", "batter_name", "team", "opponent", "market", "line"],
        dropna=False,
    ):
        best_row = group.sort_values("model_edge_pct", ascending=False).iloc[0].copy()
        best_row["watchlist_reason"] = row_recommendation_block_reason(best_row, preferences) or "Manual review"
        best_row["recommendation_tier"] = "Watchlist"
        best_row["strategy_mode"] = strategy_thresholds(preferences)["strategy_mode"]
        best_rows.append(best_row)

    if not best_rows:
        return []

    output_df = pd.DataFrame(best_rows).sort_values("model_edge_pct", ascending=False)
    output_df["watchlist_source"] = "current"
    available_columns = [
        "game_date",
        "batter_id",
        "batter_name",
        "team",
        "opponent",
        "batting_order",
        "opposing_starting_pitcher_name",
        "batter_stand",
        "matchup_batter_stand",
        "opposing_starting_pitcher_throws",
        "market",
        "line",
        "sportsbook",
        "american_odds",
        "sportsbook_implied_probability_pct",
        "prediction_model_variant",
        "lineup_bucket_model_used",
        "global_calibrated_hit_probability_pct",
        "global_raw_hit_probability_pct",
        "calibrated_hit_probability_pct",
        "blended_hit_probability_pct",
        "raw_hit_probability_pct",
        "raw_model_edge_pct",
        "model_edge_pct",
        "segment_calibrated_probability_pct",
        "segment_calibrated_edge_pct",
        "segment_calibration_adjustment_pct",
        "segment_calibration_scope",
        "segment_calibration_sample_size",
        "segment_actual_hit_rate_pct",
        "lineup_bucket",
        "probability_bucket",
        "data_quality_bucket",
        "data_quality_flag",
        "event_matchup_matches_prediction",
        *PICK_EVIDENCE_COLUMNS,
        *PICK_PORTFOLIO_COLUMNS,
        "suggested_units",
        "suggested_stake_dollars",
        "watchlist_reason",
        "recommendation_tier",
        "watchlist_source",
        "pick_key",
        "workflow_status",
        "lineup_impact_status",
    ]
    output_df = add_pick_workflow_status(
        output_df,
        read_bet_log(username),
        read_pick_states(username),
        get_current_file_statuses(username),
    )
    return dataframe_to_records(output_df[[column for column in available_columns if column in output_df.columns]])


def latest_game_dates(edge_df: pd.DataFrame) -> set[str]:
    if len(edge_df) == 0 or "game_date" not in edge_df.columns:
        return set()

    game_dates = edge_df["game_date"].dropna().astype(str)
    if len(game_dates) == 0:
        return set()

    return {game_dates.max()}


def build_watchlist_rows_with_fallback(edge_df: pd.DataFrame, username: str, preferences: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    current_rows = build_watchlist_rows(edge_df, username, preferences)
    if current_rows:
        return current_rows

    target_dates = latest_game_dates(edge_df)
    if not target_dates:
        return []

    fallback_frames = []
    for fallback_df in read_recent_edge_report_files():
        if len(fallback_df) == 0 or "game_date" not in fallback_df.columns:
            continue
        same_date_df = fallback_df[fallback_df["game_date"].astype(str).isin(target_dates)].copy()
        if len(same_date_df) > 0:
            fallback_frames.append(same_date_df)

    if not fallback_frames:
        return []

    fallback_df = pd.concat(fallback_frames, ignore_index=True)
    fallback_rows = build_watchlist_rows(fallback_df, username, preferences)
    for row in fallback_rows:
        row["watchlist_source"] = "recent_same_date_snapshot"
    return fallback_rows


def build_player_options(*source_dfs: pd.DataFrame) -> list[dict[str, Any]]:
    dataframes = [df for df in source_dfs if len(df) > 0 and {"batter_id", "batter_name"}.issubset(df.columns)]
    if not dataframes:
        return []

    working_df = pd.concat(dataframes, ignore_index=True).copy()
    for column in ["game_date", "batter_id", "batter_name", "team", "opponent"]:
        if column not in working_df.columns:
            working_df[column] = pd.NA

    working_df["batter_name"] = working_df["batter_name"].astype(str).str.strip()
    working_df = working_df[working_df["batter_name"] != ""].copy()
    if len(working_df) == 0:
        return []

    working_df = working_df.sort_values(["game_date", "batter_name"], ascending=[False, True])
    option_rows = []
    seen = set()
    for _, row in working_df.iterrows():
        player_id = clean_value(row.get("batter_id"))
        player_name = clean_value(row.get("batter_name"))
        key = str(player_id or player_name).lower()
        if key in seen:
            continue
        seen.add(key)
        option_rows.append(
            {
                "batter_id": player_id,
                "batter_name": player_name,
                "team": clean_value(row.get("team")),
                "opponent": clean_value(row.get("opponent")),
                "game_date": clean_value(row.get("game_date")),
            }
        )

    return option_rows


def read_recent_edge_report_files(limit: int = 30) -> list[pd.DataFrame]:
    dataframes = []
    report_paths = [
        *sorted(REPORTS_PATH.glob("batter_hit_predictions_with_odds_*.csv"), reverse=True)[:limit],
        *sorted(REPORTS_PATH.glob("batter_hit_predictions_*.csv"), reverse=True)[:limit],
    ]
    for path in report_paths:
        try:
            dataframes.append(read_local_csv(path))
        except Exception:
            pass
    return dataframes


def read_edge_report_for_game_date(game_date: str | None = None) -> pd.DataFrame:
    target_date = game_date or current_mlb_date_string()
    latest_df = filter_to_game_date(read_csv(LATEST_FILES["edge_report_csv"]), target_date)
    if len(latest_df) > 0 and has_edge_report_core_schema(latest_df):
        return latest_df

    fallback_frames = []
    for fallback_df in read_recent_edge_report_files():
        same_date_df = filter_to_game_date(fallback_df, target_date)
        if len(same_date_df) > 0 and has_edge_report_core_schema(same_date_df):
            fallback_frames.append(same_date_df)

    if not fallback_frames:
        if has_edge_report_core_schema(latest_df):
            return latest_df
        return pd.DataFrame(columns=EDGE_REPORT_CORE_COLUMNS)

    fallback_df = pd.concat(fallback_frames, ignore_index=True)
    fallback_df = fallback_df.drop_duplicates()
    return fallback_df.reset_index(drop=True)


def get_current_file_statuses(username: str) -> dict[str, Any]:
    statuses = {
        "recommended_picks_csv": get_file_status(LATEST_FILES["recommended_picks_csv"]),
        "edge_report_csv": get_file_status(LATEST_FILES["edge_report_csv"]),
        "lineup_coverage_csv": get_file_status(LATEST_FILES["lineup_coverage_csv"]),
        "bet_log_csv": get_file_status_for_user_artifact(username, "bet_log_csv", user_bet_log_path(username)),
    }
    return statuses


def build_first_pitch_lookup(coverage_df: pd.DataFrame) -> dict[str, Any]:
    if len(coverage_df) == 0:
        return {}

    required_columns = {"away_team", "home_team", "first_pitch_time_utc"}
    if not required_columns.issubset(coverage_df.columns):
        return {}

    lookup = {}
    for _, row in coverage_df.iterrows():
        away_team = str(row["away_team"])
        home_team = str(row["home_team"])
        first_pitch_time = clean_value(row["first_pitch_time_utc"])
        lookup[f"{away_team} vs {home_team}"] = first_pitch_time
        lookup[f"{home_team} vs {away_team}"] = first_pitch_time
    return lookup


def bool_series_is_false(series: pd.Series) -> pd.Series:
    return series.astype(str).str.lower().isin(["false", "0", "nan", "none", ""])


def normalized_sportsbook_series(df: pd.DataFrame) -> pd.Series:
    if "sportsbook" not in df.columns:
        return pd.Series([""] * len(df), index=df.index)
    normalized = df["sportsbook"].astype(str).str.strip().str.lower()
    return normalized.replace({"nan": "", "none": ""})


def data_quality_label(value: Any) -> str | None:
    if pd.isna(value):
        return None

    data_quality = str(value or "").strip()
    if not data_quality:
        return None

    labels = {
        "complete_matchup": "Complete matchup",
        "missing_batter_history": "Missing batter history",
        "missing_pitcher_history": "Missing pitcher history",
        "missing_pitcher_split": "Missing pitcher handedness split",
        "missing_pitcher_history_and_split": "Missing pitcher history and handedness split",
        "incomplete_matchup": "Incomplete matchup data",
    }
    return labels.get(data_quality, data_quality.replace("_", " ").title())


def radar_identity(row: pd.Series | dict[str, Any]) -> str:
    getter = row.get if isinstance(row, dict) else row.get
    return "|".join(
        [
            str(clean_value(getter("game_date")) or ""),
            str(clean_value(getter("batter_id")) or clean_value(getter("batter_name")) or ""),
            str(clean_value(getter("team")) or ""),
            str(clean_value(getter("opponent")) or ""),
            str(clean_value(getter("market")) or ""),
            str(clean_value(getter("line")) or ""),
        ]
    )


def build_pick_radar_rows(edge_df: pd.DataFrame, preferences: dict[str, Any] | None = None, limit: int = 24) -> list[dict[str, Any]]:
    if len(edge_df) == 0:
        return []

    required_columns = {"game_date", "batter_name", "team", "opponent", "sportsbook", "american_odds"}
    if not required_columns.issubset(edge_df.columns):
        return []

    thresholds = strategy_thresholds(preferences)
    working_df = edge_df.copy()
    for column in [
        "american_odds",
        "sportsbook_implied_probability_pct",
        "prediction_model_variant",
        "lineup_bucket_model_used",
        "global_calibrated_hit_probability_pct",
        "global_raw_hit_probability_pct",
        "calibrated_hit_probability_pct",
        "blended_hit_probability_pct",
        "raw_hit_probability_pct",
        "raw_model_edge_pct",
        "model_edge_pct",
        "segment_calibrated_probability_pct",
        "segment_calibrated_edge_pct",
        "line",
    ]:
        if column in working_df.columns:
            working_df[column] = pd.to_numeric(working_df[column], errors="coerce")

    if "odds_quality_flag" in working_df.columns:
        working_df = working_df[trusted_odds_mask(working_df)].copy()
        if len(working_df) == 0:
            return []

    display_probability_column = preferred_probability_column(working_df)
    recommended_df = build_recommendation_candidate_df(working_df, preferences)
    recommended_keys = {radar_identity(row) for _, row in recommended_df.iterrows()}

    group_columns = [
        column
        for column in ["game_date", "batter_id", "batter_name", "team", "opponent", "market", "line"]
        if column in working_df.columns
    ]
    rows = []

    for _, group in working_df.groupby(group_columns, dropna=False):
        sortable_group = group.copy()
        sortable_group["_sort_edge"] = gate_edge_series(sortable_group)
        sortable_group["_sort_implied"] = pd.to_numeric(
            sortable_group.get("sportsbook_implied_probability_pct"),
            errors="coerce",
        )
        best_row = sortable_group.sort_values(["_sort_edge", "_sort_implied"], ascending=[False, True]).iloc[0]

        model_probability = pd.to_numeric(pd.Series([gate_probability_value(best_row)]), errors="coerce").iloc[0]
        implied_probability = pd.to_numeric(pd.Series([best_row.get("sportsbook_implied_probability_pct")]), errors="coerce").iloc[0]
        edge = pd.to_numeric(pd.Series([gate_edge_value(best_row)]), errors="coerce").iloc[0]

        target_implied_probability = None
        target_american_odds = None
        if not pd.isna(model_probability):
            target_implied_probability = max(1, min(99, float(model_probability) - float(thresholds["min_edge_pct"])))
            max_implied_probability = thresholds.get("max_implied_probability_pct")
            if max_implied_probability is not None:
                target_implied_probability = min(target_implied_probability, float(max_implied_probability))
            min_american_odds = thresholds.get("min_american_odds")
            if min_american_odds is not None:
                price_floor_implied_probability = american_odds_to_implied_probability_pct(min_american_odds)
                if price_floor_implied_probability is not None:
                    target_implied_probability = min(target_implied_probability, price_floor_implied_probability)
            target_american_odds = implied_probability_pct_to_american_odds(target_implied_probability)

        blocker = row_recommendation_block_reason(best_row, preferences)
        row_key = radar_identity(best_row)

        if row_key in recommended_keys and blocker is None:
            radar_status = "Green light"
            radar_reason = "Qualifies as a recommended pick at the current best price."
            status_priority = 0
        elif blocker and (
            "Edge below" in blocker
            or "Implied probability above" in blocker
            or "Price worse than" in blocker
        ):
            radar_status = "Wait for price"
            radar_reason = blocker
            status_priority = 1
        elif blocker:
            radar_status = "Watch"
            radar_reason = blocker
            status_priority = 2
        else:
            radar_status = "Green light"
            radar_reason = "Passes the current pick rules."
            status_priority = 0

        if "sportsbook" in sortable_group.columns:
            book_count = int(normalized_sportsbook_series(sortable_group).nunique())
        else:
            book_count = 0
        best_book = clean_value(best_row.get("sportsbook"))
        best_odds = clean_value(best_row.get("american_odds"))
        worst_row = sortable_group.sort_values("_sort_implied", ascending=False).iloc[0]
        worst_book = clean_value(worst_row.get("sportsbook"))
        worst_odds = clean_value(worst_row.get("american_odds"))
        implied_spread = None
        if sortable_group["_sort_implied"].notna().any():
            implied_spread = float(sortable_group["_sort_implied"].max() - sortable_group["_sort_implied"].min())

        if target_american_odds is None:
            price_target = "No target price yet"
        elif not pd.isna(implied_probability) and float(implied_probability) <= float(target_implied_probability):
            price_target = f"Playable at {format_american_odds(best_odds)} or better"
        else:
            price_target = f"Bet if price reaches {format_american_odds(target_american_odds)} or better"

        row_payload = {
            "game_date": clean_value(best_row.get("game_date")),
            "batter_id": clean_value(best_row.get("batter_id")),
            "batter_name": clean_value(best_row.get("batter_name")),
            "team": clean_value(best_row.get("team")),
            "opponent": clean_value(best_row.get("opponent")),
            "market": clean_value(best_row.get("market")) or "over_hits",
            "line": clean_value(best_row.get("line")) or 0.5,
            "batting_order": clean_value(best_row.get("batting_order")),
            "opposing_starting_pitcher_name": clean_value(best_row.get("opposing_starting_pitcher_name")),
            "batter_stand": clean_value(best_row.get("batter_stand")),
            "matchup_batter_stand": clean_value(best_row.get("matchup_batter_stand")),
            "opposing_starting_pitcher_throws": clean_value(best_row.get("opposing_starting_pitcher_throws")),
            "radar_status": radar_status,
            "radar_reason": radar_reason,
            "status_priority": status_priority,
            "price_target": price_target,
            "target_american_odds": target_american_odds,
            "target_implied_probability_pct": clean_value(target_implied_probability),
            "sportsbook": best_book,
            "american_odds": best_odds,
            "sportsbook_implied_probability_pct": clean_value(implied_probability),
            "calibrated_hit_probability_pct": clean_value(best_row.get("calibrated_hit_probability_pct")),
            "blended_hit_probability_pct": clean_value(best_row.get(display_probability_column)),
            "raw_hit_probability_pct": clean_value(best_row.get("raw_hit_probability_pct")),
            "raw_model_edge_pct": clean_value(best_row.get("raw_model_edge_pct")),
            "model_edge_pct": clean_value(best_row.get("model_edge_pct")),
            "segment_calibrated_probability_pct": clean_value(best_row.get("segment_calibrated_probability_pct")),
            "segment_calibrated_edge_pct": clean_value(best_row.get("segment_calibrated_edge_pct")),
            "segment_calibration_adjustment_pct": clean_value(best_row.get("segment_calibration_adjustment_pct")),
            "segment_calibration_scope": clean_value(best_row.get("segment_calibration_scope")),
            "segment_calibration_sample_size": clean_value(best_row.get("segment_calibration_sample_size")),
            "segment_actual_hit_rate_pct": clean_value(best_row.get("segment_actual_hit_rate_pct")),
            "lineup_bucket": clean_value(best_row.get("lineup_bucket")),
            "probability_bucket": clean_value(best_row.get("probability_bucket")),
            "data_quality_bucket": clean_value(best_row.get("data_quality_bucket")),
            "data_quality_flag": clean_value(best_row.get("data_quality_flag")),
            "event_matchup_matches_prediction": clean_value(best_row.get("event_matchup_matches_prediction")),
            "available_books_count": book_count,
            "best_book": best_book,
            "best_odds": best_odds,
            "worst_book": worst_book,
            "worst_odds": worst_odds,
            "book_implied_spread_pct": clean_value(implied_spread),
        }
        row_payload.update(pick_evidence_payload(best_row))
        rows.append(row_payload)

    radar_df = pd.DataFrame(rows)
    if len(radar_df) == 0:
        return []

    radar_df["status_priority"] = pd.to_numeric(radar_df["status_priority"], errors="coerce").fillna(99)
    radar_df["model_edge_pct"] = pd.to_numeric(radar_df["model_edge_pct"], errors="coerce")
    radar_df["blended_hit_probability_pct"] = pd.to_numeric(radar_df["blended_hit_probability_pct"], errors="coerce")
    radar_df = radar_df.sort_values(
        ["status_priority", "model_edge_pct", "blended_hit_probability_pct"],
        ascending=[True, False, False],
    ).head(limit)

    return dataframe_to_records(radar_df.drop(columns=["status_priority"], errors="ignore"))


def build_pick_radar_bet_rows(
    edge_df: pd.DataFrame,
    username: str,
    preferences: dict[str, Any] | None = None,
    radar_rows: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    radar_rows = radar_rows if radar_rows is not None else build_pick_radar_rows(edge_df, preferences)
    if not radar_rows:
        return []

    radar_df = pd.DataFrame(radar_rows)
    if "radar_status" not in radar_df.columns or "model_edge_pct" not in radar_df.columns:
        return []
    radar_df["_gate_edge_pct"] = gate_edge_series(radar_df)
    thresholds = strategy_thresholds(preferences)
    radar_df = radar_df[
        (radar_df["radar_status"].astype(str).str.lower() == "green light")
        & (radar_df["_gate_edge_pct"] >= float(thresholds["min_edge_pct"]))
    ].copy()
    if len(radar_df) == 0:
        return []

    radar_df["portfolio_stake_multiplier"] = RADAR_STAKE_MULTIPLIER
    settings = read_bankroll_settings(username)
    radar_df = add_bet_sizing(radar_df, settings)
    radar_df["recommendation_tier"] = "Radar"
    radar_df["strategy_mode"] = "radar"
    radar_df["watchlist_reason"] = radar_df.apply(
        lambda row: " | ".join(
            [
                value
                for value in [
                    f"Radar: {clean_value(row.get('radar_status')) or 'Watch'}",
                    clean_value(row.get("radar_reason")),
                    clean_value(row.get("price_target")),
                ]
                if value
            ]
        ),
        axis=1,
    )

    radar_df = add_pick_workflow_status(
        radar_df,
        read_bet_log(username),
        read_pick_states(username),
        get_current_file_statuses(username),
    )

    available_columns = [
        "game_date",
        "batter_id",
        "batter_name",
        "team",
        "opponent",
        "batting_order",
        "opposing_starting_pitcher_name",
        "batter_stand",
        "matchup_batter_stand",
        "opposing_starting_pitcher_throws",
        "market",
        "line",
        "sportsbook",
        "american_odds",
        "sportsbook_implied_probability_pct",
        "calibrated_hit_probability_pct",
        "blended_hit_probability_pct",
        "raw_hit_probability_pct",
        "raw_model_edge_pct",
        "model_edge_pct",
        "segment_calibrated_probability_pct",
        "segment_calibrated_edge_pct",
        "segment_calibration_adjustment_pct",
        "segment_calibration_scope",
        "segment_calibration_sample_size",
        "segment_actual_hit_rate_pct",
        "lineup_bucket",
        "probability_bucket",
        "data_quality_bucket",
        "data_quality_flag",
        "event_matchup_matches_prediction",
        *PICK_EVIDENCE_COLUMNS,
        "available_books_count",
        "portfolio_stake_multiplier",
        "suggested_units",
        "suggested_stake_dollars",
        "watchlist_reason",
        "recommendation_tier",
        "strategy_mode",
        "radar_status",
        "radar_reason",
        "price_target",
        "target_american_odds",
        "target_implied_probability_pct",
        "best_book",
        "best_odds",
        "worst_book",
        "worst_odds",
        "book_implied_spread_pct",
        "pick_key",
        "workflow_status",
        "lineup_impact_status",
    ]
    return dataframe_to_records(radar_df[[column for column in available_columns if column in radar_df.columns]])


def preferred_probability_column(df: pd.DataFrame) -> str:
    if "blended_hit_probability_pct" in df.columns:
        return "blended_hit_probability_pct"
    return "calibrated_hit_probability_pct"


def preferred_probability_value(row: pd.Series):
    return first_numeric_row_value(
        row,
        [
            "blended_hit_probability_pct",
            "calibrated_hit_probability_pct",
        ],
    )


def gate_probability_column(df: pd.DataFrame) -> str:
    if (
        "segment_calibrated_probability_pct" in df.columns
        and pd.to_numeric(df["segment_calibrated_probability_pct"], errors="coerce").notna().any()
    ):
        return "segment_calibrated_probability_pct"
    return preferred_probability_column(df)


def gate_edge_column(df: pd.DataFrame) -> str:
    if (
        "segment_calibrated_edge_pct" in df.columns
        and pd.to_numeric(df["segment_calibrated_edge_pct"], errors="coerce").notna().any()
    ):
        return "segment_calibrated_edge_pct"
    return "model_edge_pct"


def coalesced_numeric_series(df: pd.DataFrame, columns: list[str]) -> pd.Series:
    result = pd.Series(pd.NA, index=df.index, dtype="Float64")
    for column in columns:
        if column not in df.columns:
            continue
        values = pd.to_numeric(df[column], errors="coerce")
        result = result.combine_first(values)
    return result


def gate_probability_series(df: pd.DataFrame) -> pd.Series:
    return coalesced_numeric_series(
        df,
        [
            "segment_calibrated_probability_pct",
            "blended_hit_probability_pct",
            "calibrated_hit_probability_pct",
        ],
    )


def gate_edge_series(df: pd.DataFrame) -> pd.Series:
    return coalesced_numeric_series(df, ["segment_calibrated_edge_pct", "model_edge_pct"])


def first_numeric_row_value(row: pd.Series, columns: list[str]) -> float | None:
    for column in columns:
        if column not in row.index:
            continue
        numeric = pd.to_numeric(pd.Series([row.get(column)]), errors="coerce").iloc[0]
        if not pd.isna(numeric):
            return float(numeric)
    return None


def gate_probability_value(row: pd.Series):
    return first_numeric_row_value(
        row,
        [
            "segment_calibrated_probability_pct",
            "blended_hit_probability_pct",
            "calibrated_hit_probability_pct",
        ],
    )


def gate_edge_value(row: pd.Series):
    return first_numeric_row_value(row, ["segment_calibrated_edge_pct", "model_edge_pct"])


def lineup_slot_block_reason(row: pd.Series) -> str | None:
    if "batting_order" not in row.index:
        return None

    batting_order = pd.to_numeric(pd.Series([row.get("batting_order")]), errors="coerce").iloc[0]
    if pd.isna(batting_order):
        return None

    batting_order = int(batting_order)
    edge = pd.to_numeric(pd.Series([gate_edge_value(row)]), errors="coerce").iloc[0]
    probability = pd.to_numeric(pd.Series([gate_probability_value(row)]), errors="coerce").iloc[0]

    if batting_order == 7:
        if (
            pd.isna(edge)
            or float(edge) < LINEUP_SLOT_7_MIN_EDGE
            or pd.isna(probability)
            or float(probability) < LINEUP_SLOT_7_MIN_PROBABILITY
        ):
            return (
                f"Batting 7 needs {LINEUP_SLOT_7_MIN_EDGE:.1f}%+ edge "
                f"and {LINEUP_SLOT_7_MIN_PROBABILITY:.1f}%+ probability"
            )

    if batting_order in {8, 9}:
        data_quality = str(row.get("data_quality_flag", "")).strip()
        if data_quality and data_quality != "complete_matchup":
            return "Batting 8-9 needs complete matchup data"
        if pd.isna(edge) or float(edge) < LINEUP_SLOT_8_9_MIN_EDGE:
            return f"Batting 8-9 needs {LINEUP_SLOT_8_9_MIN_EDGE:.1f}%+ edge"
        if pd.isna(probability) or float(probability) < LINEUP_SLOT_8_9_MIN_PROBABILITY:
            return f"Batting 8-9 needs {LINEUP_SLOT_8_9_MIN_PROBABILITY:.1f}%+ probability"

    return None


def apply_lineup_slot_filters(candidate_df: pd.DataFrame) -> pd.DataFrame:
    if len(candidate_df) == 0 or "batting_order" not in candidate_df.columns:
        return candidate_df

    return candidate_df[
        candidate_df.apply(lambda row: lineup_slot_block_reason(row) is None, axis=1)
    ].copy()


def build_recommendation_candidate_df(edge_df: pd.DataFrame, preferences: dict[str, Any] | None = None) -> pd.DataFrame:
    if len(edge_df) == 0:
        return edge_df.copy()
    if "model_edge_pct" not in edge_df.columns:
        return edge_df.iloc[0:0].copy()

    thresholds = strategy_thresholds(preferences)
    candidate_df = edge_df.copy()
    for column in [
        "model_edge_pct",
        "raw_model_edge_pct",
        "calibrated_hit_probability_pct",
        "blended_hit_probability_pct",
        "segment_calibrated_probability_pct",
        "segment_calibrated_edge_pct",
        "sportsbook_implied_probability_pct",
        "american_odds",
    ]:
        if column in candidate_df.columns:
            candidate_df[column] = pd.to_numeric(candidate_df[column], errors="coerce")

    candidate_df = candidate_df[gate_edge_series(candidate_df) >= thresholds["min_edge_pct"]].copy()

    candidate_df = candidate_df[gate_probability_series(candidate_df) >= thresholds["min_probability_pct"]].copy()

    candidate_df = candidate_df[
        candidate_df.apply(
            lambda row: overconfidence_block_reason(gate_edge_value(row), gate_probability_value(row)) is None,
            axis=1,
        )
    ].copy()

    max_implied_probability = thresholds.get("max_implied_probability_pct")
    if max_implied_probability is not None and "sportsbook_implied_probability_pct" in candidate_df.columns:
        candidate_df = candidate_df[
            candidate_df["sportsbook_implied_probability_pct"] <= float(max_implied_probability)
        ].copy()

    min_american_odds = thresholds.get("min_american_odds")
    if min_american_odds is not None and "american_odds" in candidate_df.columns:
        candidate_df = candidate_df[candidate_df["american_odds"] >= float(min_american_odds)].copy()

    if "odds_quality_flag" in candidate_df.columns:
        candidate_df = candidate_df[trusted_odds_mask(candidate_df)].copy()

    if "data_quality_flag" in candidate_df.columns:
        candidate_df = candidate_df[
            candidate_df["data_quality_flag"].isin(["complete_matchup", "missing_pitcher_split"])
        ].copy()

    if "event_matchup_matches_prediction" in candidate_df.columns:
        candidate_df = candidate_df[
            candidate_df["event_matchup_matches_prediction"].astype(str).str.lower().isin(["true", "1"])
        ].copy()

    for column in ["missing_batter_features", "missing_pitcher_features"]:
        if column in candidate_df.columns:
            candidate_df = candidate_df[bool_series_is_false(candidate_df[column])].copy()

    candidate_df = apply_lineup_slot_filters(candidate_df)

    return candidate_df


def build_watchlist_candidate_df(edge_df: pd.DataFrame, preferences: dict[str, Any] | None = None) -> pd.DataFrame:
    if len(edge_df) == 0:
        return edge_df.copy()

    if not {"model_edge_pct", "sportsbook", "american_odds"}.issubset(edge_df.columns):
        return edge_df.iloc[0:0].copy()

    thresholds = watchlist_thresholds(preferences)
    watch_df = edge_df.copy()
    for column in [
        "model_edge_pct",
        "raw_model_edge_pct",
        "calibrated_hit_probability_pct",
        "blended_hit_probability_pct",
        "segment_calibrated_probability_pct",
        "segment_calibrated_edge_pct",
        "sportsbook_implied_probability_pct",
        "american_odds",
    ]:
        if column in watch_df.columns:
            watch_df[column] = pd.to_numeric(watch_df[column], errors="coerce")

    watch_df = watch_df[gate_edge_series(watch_df) >= thresholds["min_edge_pct"]].copy()

    watch_df = watch_df[gate_probability_series(watch_df) >= thresholds["min_probability_pct"]].copy()

    if "event_matchup_matches_prediction" in watch_df.columns:
        watch_df = watch_df[
            watch_df["event_matchup_matches_prediction"].astype(str).str.lower().isin(["true", "1"])
        ].copy()

    if "odds_quality_flag" in watch_df.columns:
        watch_df = watch_df[trusted_odds_mask(watch_df)].copy()

    qualified_df = build_recommendation_candidate_df(watch_df, preferences)
    if len(qualified_df) > 0 and {"game_date", "batter_id", "sportsbook", "american_odds"}.issubset(watch_df.columns):
        qualified_keys = set(
            qualified_df[["game_date", "batter_id", "sportsbook", "american_odds"]]
            .astype(str)
            .agg("|".join, axis=1)
            .tolist()
        )
        watch_df["_watch_key"] = (
            watch_df[["game_date", "batter_id", "sportsbook", "american_odds"]]
            .astype(str)
            .agg("|".join, axis=1)
        )
        watch_df = watch_df[~watch_df["_watch_key"].isin(qualified_keys)].drop(columns=["_watch_key"]).copy()

    return watch_df


def row_recommendation_block_reason(row: pd.Series, preferences: dict[str, Any] | None = None) -> str | None:
    thresholds = strategy_thresholds(preferences)
    edge = pd.to_numeric(pd.Series([gate_edge_value(row)]), errors="coerce").iloc[0]
    if pd.isna(edge) or float(edge) < thresholds["min_edge_pct"]:
        return f"Edge below {thresholds['min_edge_pct']:.1f}%"

    probability = pd.to_numeric(pd.Series([gate_probability_value(row)]), errors="coerce").iloc[0]
    if pd.isna(probability) or float(probability) < thresholds["min_probability_pct"]:
        return f"Calibrated probability below {thresholds['min_probability_pct']:.0f}%"

    max_implied_probability = thresholds.get("max_implied_probability_pct")
    implied_probability = pd.to_numeric(pd.Series([row.get("sportsbook_implied_probability_pct")]), errors="coerce").iloc[0]
    if (
        max_implied_probability is not None
        and not pd.isna(implied_probability)
        and float(implied_probability) > float(max_implied_probability)
    ):
        return f"Implied probability above {float(max_implied_probability):.0f}%"

    min_american_odds = thresholds.get("min_american_odds")
    american_odds = pd.to_numeric(pd.Series([row.get("american_odds")]), errors="coerce").iloc[0]
    if min_american_odds is not None:
        if pd.isna(american_odds):
            return "Price missing"
        if float(american_odds) < float(min_american_odds):
            return f"Price worse than {format_american_odds(min_american_odds)}"

    confidence_block = overconfidence_block_reason(edge, probability)
    if confidence_block:
        return confidence_block

    if "odds_quality_flag" in row.index and not trusted_odds_mask(pd.DataFrame([row])).iloc[0]:
        return "Odds are not fresh pregame"

    event_match = str(row.get("event_matchup_matches_prediction", "")).strip().lower()
    if event_match and event_match not in {"true", "1"}:
        return "Odds event does not match prediction"

    for column, label in [
        ("missing_batter_features", "Missing batter history"),
        ("missing_pitcher_features", "Missing pitcher history"),
    ]:
        if column in row.index and not bool_series_is_false(pd.Series([row.get(column)])).iloc[0]:
            return label

    data_quality = str(row.get("data_quality_flag", "")).strip()
    if data_quality and data_quality not in {"complete_matchup", "missing_pitcher_split"}:
        return data_quality_label(data_quality)

    lineup_block = lineup_slot_block_reason(row)
    if lineup_block:
        return lineup_block

    return None


def build_game_blocker_rows(edge_df: pd.DataFrame, limit: int = 5, preferences: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    if len(edge_df) == 0:
        return []

    working_df = edge_df.copy()
    for column in [
        "model_edge_pct",
        "raw_model_edge_pct",
        "calibrated_hit_probability_pct",
        "blended_hit_probability_pct",
        "segment_calibrated_probability_pct",
        "segment_calibrated_edge_pct",
        "sportsbook_implied_probability_pct",
        "american_odds",
    ]:
        if column in working_df.columns:
            working_df[column] = pd.to_numeric(working_df[column], errors="coerce")

    working_df["_gate_edge_pct"] = gate_edge_series(working_df)
    working_df = working_df.sort_values("_gate_edge_pct", ascending=False)

    rows = []
    for _, row in working_df.head(limit).iterrows():
        rows.append(
            {
                "batter_id": clean_value(row.get("batter_id")),
                "batter_name": clean_value(row.get("batter_name")),
                "team": clean_value(row.get("team")),
                "opponent": clean_value(row.get("opponent")),
                "sportsbook": clean_value(row.get("sportsbook")),
                "american_odds": clean_value(row.get("american_odds")),
                "calibrated_hit_probability_pct": clean_value(row.get("calibrated_hit_probability_pct")),
                "blended_hit_probability_pct": clean_value(row.get("blended_hit_probability_pct")),
                "sportsbook_implied_probability_pct": clean_value(row.get("sportsbook_implied_probability_pct")),
                "model_edge_pct": clean_value(row.get("model_edge_pct")),
                "raw_model_edge_pct": clean_value(row.get("raw_model_edge_pct")),
                "data_quality_flag": clean_value(row.get("data_quality_flag")),
                "block_reason": row_recommendation_block_reason(row, preferences) or "Passes recommendation rules",
            }
        )

    return rows


def read_prediction_rows_for_coverage_dates(coverage_df: pd.DataFrame) -> pd.DataFrame:
    """
    Reads dated model prediction reports for the dates present in lineup coverage.
    """
    if len(coverage_df) == 0 or "game_date" not in coverage_df.columns:
        return pd.DataFrame()

    prediction_frames = []
    for game_date in sorted(coverage_df["game_date"].dropna().astype(str).unique().tolist()):
        prediction_path = REPORTS_PATH / f"batter_hit_predictions_{game_date}.csv"
        prediction_df = read_csv(prediction_path)
        if len(prediction_df) > 0:
            prediction_frames.append(prediction_df)

    if not prediction_frames:
        return pd.DataFrame()

    return pd.concat(prediction_frames, ignore_index=True)


def dataframe_has_matched_odds(df: pd.DataFrame) -> bool:
    for column in ["sportsbook", "american_odds", "sportsbook_implied_probability_pct"]:
        if column not in df.columns:
            continue
        values = df[column].dropna().astype(str).str.strip()
        if values.replace({"nan": "", "None": "", "null": ""}).ne("").any():
            return True
    return False


def recommendation_block_reason(edge_df: pd.DataFrame, preferences: dict[str, Any] | None = None) -> str | None:
    if len(edge_df) == 0:
        return None

    thresholds = strategy_thresholds(preferences)
    working_df = edge_df.copy()
    for column in [
        "model_edge_pct",
        "raw_model_edge_pct",
        "calibrated_hit_probability_pct",
        "blended_hit_probability_pct",
        "segment_calibrated_probability_pct",
        "segment_calibrated_edge_pct",
        "sportsbook_implied_probability_pct",
        "american_odds",
    ]:
        if column in working_df.columns:
            working_df[column] = pd.to_numeric(working_df[column], errors="coerce")

    if "model_edge_pct" not in working_df.columns:
        if not dataframe_has_matched_odds(working_df):
            return "No matched odds available"
        return "Missing edge values"

    if working_df["model_edge_pct"].notna().sum() == 0 and not dataframe_has_matched_odds(working_df):
        return "No matched odds available"

    positive_edge_df = working_df[gate_edge_series(working_df) >= thresholds["min_edge_pct"]].copy()
    if len(positive_edge_df) == 0:
        return f"No bets at {thresholds['min_edge_pct']:.1f}%+ edge"

    probability_df = positive_edge_df[
        gate_probability_series(positive_edge_df) >= thresholds["min_probability_pct"]
    ].copy()
    if len(probability_df) == 0:
        return f"High-edge bets below {thresholds['min_probability_pct']:.0f}% calibrated probability"

    confidence_df = probability_df[
        probability_df.apply(
            lambda row: overconfidence_block_reason(gate_edge_value(row), gate_probability_value(row)) is None,
            axis=1,
        )
    ].copy()
    if len(confidence_df) == 0:
        ranked_probability_df = probability_df.copy()
        ranked_probability_df["_gate_edge_pct"] = gate_edge_series(ranked_probability_df)
        top_row = ranked_probability_df.sort_values("_gate_edge_pct", ascending=False).iloc[0]
        return overconfidence_block_reason(gate_edge_value(top_row), gate_probability_value(top_row)) or "High-confidence rows need more edge cushion"

    max_implied_probability = thresholds.get("max_implied_probability_pct")
    if max_implied_probability is not None and "sportsbook_implied_probability_pct" in confidence_df.columns:
        implied_df = confidence_df[
            confidence_df["sportsbook_implied_probability_pct"] <= float(max_implied_probability)
        ].copy()
        if len(implied_df) == 0:
            return f"High-edge bets above {float(max_implied_probability):.0f}% implied probability"
    else:
        implied_df = confidence_df

    min_american_odds = thresholds.get("min_american_odds")
    if min_american_odds is not None and "american_odds" in implied_df.columns:
        price_df = implied_df[implied_df["american_odds"] >= float(min_american_odds)].copy()
        if len(price_df) == 0:
            return f"High-edge bets priced worse than {format_american_odds(min_american_odds)}"
    else:
        price_df = implied_df

    if "odds_quality_flag" in price_df.columns:
        odds_quality_df = price_df[trusted_odds_mask(price_df)].copy()
        if len(odds_quality_df) == 0:
            return "High-edge bets need fresh pregame odds"
    else:
        odds_quality_df = price_df

    if "data_quality_flag" in odds_quality_df.columns:
        quality_df = odds_quality_df[
            odds_quality_df["data_quality_flag"].isin(["complete_matchup", "missing_pitcher_split"])
        ].copy()
        if len(quality_df) == 0:
            top_quality = odds_quality_df["data_quality_flag"].value_counts(dropna=False).index[0]
            quality_label = data_quality_label(top_quality) or "incomplete matchup data"
            return f"High-edge bets need review: {quality_label}"
    else:
        quality_df = odds_quality_df

    if "event_matchup_matches_prediction" in quality_df.columns:
        event_match_df = quality_df[
            quality_df["event_matchup_matches_prediction"].astype(str).str.lower().isin(["true", "1"])
        ].copy()
        if len(event_match_df) == 0:
            return "High-edge bets do not match the predicted event matchup"
    else:
        event_match_df = quality_df

    for column, label in [
        ("missing_batter_features", "Missing batter history"),
        ("missing_pitcher_features", "Missing pitcher history"),
    ]:
        if column in event_match_df.columns:
            complete_df = event_match_df[bool_series_is_false(event_match_df[column])].copy()
            if len(complete_df) == 0:
                return label
            event_match_df = complete_df

    lineup_df = apply_lineup_slot_filters(event_match_df)
    if len(lineup_df) == 0:
        ranked_event_match_df = event_match_df.copy()
        ranked_event_match_df["_gate_edge_pct"] = gate_edge_series(ranked_event_match_df)
        top_row = ranked_event_match_df.sort_values("_gate_edge_pct", ascending=False).iloc[0]
        return lineup_slot_block_reason(top_row) or "Lower-order lineup slot needs a stronger edge"

    return None


def pick_blocker_summary(edge_df: pd.DataFrame, preferences: dict[str, Any] | None = None, limit: int = 5) -> list[dict[str, Any]]:
    if len(edge_df) == 0:
        return []

    reasons = Counter()
    for _, row in edge_df.iterrows():
        reason = row_recommendation_block_reason(row, preferences) or "Passes recommendation rules"
        reasons[reason] += 1

    return [
        {
            "reason": reason,
            "count": int(count),
        }
        for reason, count in reasons.most_common(limit)
    ]


PICK_BOARD_REQUIRED_COLUMNS = [
    "game_date",
    "batter_name",
    "team",
    "opponent",
    "sportsbook",
    "american_odds",
    "model_edge_pct",
]

PICK_BOARD_RECOMMENDATION_COLUMNS = [
    "model_edge_pct",
    "sportsbook_implied_probability_pct",
    "calibrated_hit_probability_pct",
]


def pick_board_has_core_schema(edge_df: pd.DataFrame) -> bool:
    return dataframe_has_columns(edge_df, PICK_BOARD_REQUIRED_COLUMNS) and dataframe_has_columns(edge_df, PICK_BOARD_RECOMMENDATION_COLUMNS)


def pick_board_diagnostic(
    status: str,
    label: str,
    detail: str,
    action: str | None = None,
    count: int | None = None,
) -> dict[str, Any]:
    payload = {
        "status": status,
        "label": label,
        "detail": detail,
    }
    if action:
        payload["action"] = action
    if count is not None:
        payload["count"] = int(count)
    return payload


def friendly_exception_message(error: Exception) -> str:
    if isinstance(error, KeyError):
        missing_key = str(error).strip("'\"")
        return f"Required field `{missing_key}` is missing from the generated artifact."
    return str(error) or error.__class__.__name__


def pick_board_schema_diagnostics(
    edge_df: pd.DataFrame,
    picks_df: pd.DataFrame,
    file_statuses: dict[str, Any] | None = None,
    pre_book_filter_recommended_count: int | None = None,
) -> list[dict[str, Any]]:
    diagnostics: list[dict[str, Any]] = []
    file_statuses = file_statuses or {}
    edge_status = file_statuses.get("edge_report_csv") or {}
    picks_status = file_statuses.get("recommended_picks_csv") or {}
    pre_book_count = int(pre_book_filter_recommended_count or len(picks_df))

    if not edge_status.get("exists"):
        diagnostics.append(
            pick_board_diagnostic(
                "fail",
                "Odds/model board",
                "The current model-plus-odds artifact is missing.",
                "Run the lineup pick refresh after odds and lineups are available.",
            )
        )
    elif len(edge_df) == 0:
        diagnostics.append(
            pick_board_diagnostic(
                "warn",
                "Odds/model board",
                "The artifact exists, but there are no current rows for this MLB date.",
                "Check lineup coverage and odds matching before generating picks.",
            )
        )
    else:
        diagnostics.append(
            pick_board_diagnostic(
                "pass",
                "Odds/model board",
                f"{len(edge_df):,} current row(s) are available for scoring.",
                count=len(edge_df),
            )
        )

    missing_required = [column for column in PICK_BOARD_REQUIRED_COLUMNS if column not in edge_df.columns]
    if not missing_required:
        diagnostics.append(
            pick_board_diagnostic(
                "pass",
                "Board schema",
                "Required display and pricing columns are present.",
            )
        )
    elif len(edge_df) > 0 or len(edge_df.columns) > 0:
        diagnostics.append(
            pick_board_diagnostic(
                "fail",
                "Board schema",
                "Missing required column(s): " + ", ".join(missing_required),
                "Regenerate the model/odds report before using the board.",
            )
        )

    missing_recommendation = [column for column in PICK_BOARD_RECOMMENDATION_COLUMNS if column not in edge_df.columns]
    if missing_recommendation and (len(edge_df) > 0 or len(edge_df.columns) > 0):
        diagnostics.append(
            pick_board_diagnostic(
                "fail",
                "Recommendation gates",
                "Missing gate column(s): " + ", ".join(missing_recommendation),
                "The board cannot explain recommendation buckets until these columns are rebuilt.",
            )
        )
    elif len(edge_df) > 0 and "model_edge_pct" in edge_df.columns:
        scored_rows = int(pd.to_numeric(edge_df["model_edge_pct"], errors="coerce").notna().sum())
        diagnostics.append(
            pick_board_diagnostic(
                "pass" if scored_rows > 0 else "fail",
                "Recommendation gates",
                f"{scored_rows:,} row(s) have numeric edge values.",
                None if scored_rows > 0 else "Check odds matching and model blend generation.",
                count=scored_rows,
            )
        )

    if pre_book_count > 0 and len(picks_df) == 0:
        diagnostics.append(
            pick_board_diagnostic(
                "warn",
                "Sportsbook filter",
                f"{pre_book_count:,} official row(s) qualified before preferred-book filtering.",
                "Reset book preferences or disable preferred-book hiding to see them.",
                count=pre_book_count,
            )
        )
    elif len(picks_df) > 0:
        diagnostics.append(
            pick_board_diagnostic(
                "pass",
                "Official picks",
                f"{len(picks_df):,} row(s) passed every current recommendation gate.",
                count=len(picks_df),
            )
        )

    if picks_status.get("exists") and picks_status.get("modified_at"):
        diagnostics.append(
            pick_board_diagnostic(
                "pass",
                "Saved picks artifact",
                f"Latest saved board updated at {picks_status.get('modified_at')}.",
            )
        )

    return diagnostics


def build_pick_board_explainer(
    edge_df: pd.DataFrame,
    picks_df: pd.DataFrame,
    preferences: dict[str, Any] | None = None,
    watchlist_count: int = 0,
    radar_bet_count: int = 0,
    pre_book_filter_recommended_count: int | None = None,
    file_statuses: dict[str, Any] | None = None,
) -> dict[str, Any]:
    thresholds = strategy_thresholds(preferences)
    total_edge_rows = int(len(edge_df))
    recommended_count = int(len(picks_df))
    pre_book_count = int(pre_book_filter_recommended_count or recommended_count)
    diagnostics = pick_board_schema_diagnostics(edge_df, picks_df, file_statuses, pre_book_count)

    if total_edge_rows == 0:
        return {
            "status": "waiting",
            "headline": "No matched odds board loaded",
            "detail": "The app has no current model-plus-odds rows to score. Run the lineup/odds workflow after lineups post.",
            "rows_evaluated": 0,
            "recommended_count": recommended_count,
            "watchlist_count": int(watchlist_count),
            "radar_bet_count": int(radar_bet_count),
            "strategy_mode": thresholds["strategy_mode"],
            "blockers": [],
            "top_edge_rows": [],
            "diagnostics": diagnostics,
        }

    if recommended_count > 0:
        return {
            "status": "ready",
            "headline": "Official plays are available",
            "detail": "At least one row passed the current price, model, data, and lineup gates.",
            "rows_evaluated": total_edge_rows,
            "recommended_count": recommended_count,
            "watchlist_count": int(watchlist_count),
            "radar_bet_count": int(radar_bet_count),
            "strategy_mode": thresholds["strategy_mode"],
            "blockers": pick_blocker_summary(edge_df, preferences),
            "top_edge_rows": build_game_blocker_rows(edge_df, limit=6, preferences=preferences),
            "diagnostics": diagnostics,
        }

    if pre_book_count > 0:
        headline = "Qualifying rows are hidden by book preference"
        detail = "The model found playable rows, but the current sportsbook preference filter removed them from the official board."
        status = "filtered"
    else:
        board_blocker = recommendation_block_reason(edge_df, preferences) or "No rows passed every recommendation gate"
        headline = "No official plays passed the current rules"
        detail = board_blocker
        status = "blocked"
    display_detail = detail
    if status == "blocked":
        display_detail = (
            f"{total_edge_rows:,} row(s) were scored, but none cleared the current "
            f"{thresholds['strategy_mode']} gates. Main blocker: {detail}."
        )

    return {
        "status": status,
        "headline": headline,
        "detail": detail,
        "display_detail": display_detail,
        "rows_evaluated": total_edge_rows,
        "recommended_count": recommended_count,
        "watchlist_count": int(watchlist_count),
        "radar_bet_count": int(radar_bet_count),
        "strategy_mode": thresholds["strategy_mode"],
        "blockers": pick_blocker_summary(edge_df, preferences),
        "top_edge_rows": build_game_blocker_rows(edge_df, limit=6, preferences=preferences),
        "diagnostics": diagnostics,
    }


def pick_board_scan_status() -> dict[str, Any]:
    """
    Returns the lineup/pick-board scheduler timing for empty-board context.
    """
    state = get_lineup_scheduler_state()
    interval_seconds = int(state.get("interval_seconds") or get_lineup_scheduler_interval_seconds())
    last_started = parse_utc_datetime(state.get("last_started_at_utc"))
    last_skipped = parse_utc_datetime(state.get("last_skipped_at_utc"))
    scan_times = [value for value in [last_started, last_skipped] if value is not None]
    last_scan = max(scan_times) if scan_times else None
    now_utc = datetime.now(timezone.utc)
    next_scan = None
    seconds_until_next = None

    if state.get("enabled") and state.get("running") and last_scan is not None:
        next_scan = last_scan + timedelta(seconds=interval_seconds)
        while next_scan < now_utc:
            next_scan += timedelta(seconds=interval_seconds)
        seconds_until_next = int(max(0, (next_scan - now_utc).total_seconds()))

    return {
        "enabled": bool(state.get("enabled")),
        "running": bool(state.get("running")),
        "interval_seconds": interval_seconds,
        "last_scan_at_utc": format_utc_datetime(last_scan),
        "next_scan_at_utc": format_utc_datetime(next_scan),
        "seconds_until_next_scan": seconds_until_next,
        "last_error": state.get("last_error"),
    }


def build_games_summary(
    edge_df: pd.DataFrame,
    picks_df: pd.DataFrame,
    coverage_df: pd.DataFrame | None = None,
    preferences: dict[str, Any] | None = None,
    predictions_df: pd.DataFrame | None = None,
) -> list[dict[str, Any]]:
    if (
        (coverage_df is None or len(coverage_df) == 0)
        and (len(edge_df) == 0 or "team" not in edge_df.columns or "opponent" not in edge_df.columns)
    ):
        return []

    edge_working_df = edge_df.copy()
    if len(edge_working_df) > 0 and "team" in edge_working_df.columns and "opponent" in edge_working_df.columns:
        edge_working_df["matchup"] = edge_working_df["team"].astype(str) + " vs " + edge_working_df["opponent"].astype(str)
    if "matchup" not in edge_working_df.columns:
        edge_working_df = pd.DataFrame(columns=["matchup"])

    if coverage_df is not None and len(coverage_df) > 0 and "game_date" in coverage_df.columns and "game_date" in edge_working_df.columns:
        coverage_dates = set(coverage_df["game_date"].dropna().astype(str))
        edge_working_df = edge_working_df[edge_working_df["game_date"].astype(str).isin(coverage_dates)].copy()

    if len(picks_df) > 0 and "team" in picks_df.columns and "opponent" in picks_df.columns:
        picks_working_df = picks_df.copy()
        if (
            coverage_df is not None
            and len(coverage_df) > 0
            and "game_date" in coverage_df.columns
            and "game_date" in picks_working_df.columns
        ):
            coverage_dates = set(coverage_df["game_date"].dropna().astype(str))
            picks_working_df = picks_working_df[picks_working_df["game_date"].astype(str).isin(coverage_dates)].copy()

        picks_working_df["matchup"] = picks_working_df["team"].astype(str) + " vs " + picks_working_df["opponent"].astype(str)
    else:
        picks_working_df = pd.DataFrame(columns=["matchup"])

    if predictions_df is not None and len(predictions_df) > 0 and {"team", "opponent"}.issubset(predictions_df.columns):
        predictions_working_df = predictions_df.copy()
        predictions_working_df["matchup"] = predictions_working_df["team"].astype(str) + " vs " + predictions_working_df["opponent"].astype(str)
    else:
        predictions_working_df = pd.DataFrame(columns=["matchup"])

    def game_readiness(coverage_row, prediction_rows, edge_rows, pick_rows):
        away_posted = bool(coverage_row.get("away_lineup_posted"))
        home_posted = bool(coverage_row.get("home_lineup_posted"))
        both_posted = away_posted and home_posted
        any_posted = away_posted or home_posted

        if not any_posted:
            return "Waiting for lineups", "No official batting order has been imported for either team."

        if not both_posted:
            missing_side = "away" if not away_posted else "home"
            return "Partial lineups", f"The {missing_side} lineup is still missing."

        if prediction_rows == 0 and edge_rows == 0:
            return "Lineups imported", "Both lineups are in. Waiting for model predictions and matched odds."

        if prediction_rows > 0 and edge_rows == 0:
            return "Predictions ready", "The model has prediction rows, but odds have not matched yet."

        if edge_rows > 0 and pick_rows > 0:
            return "Picks available", "Lineups, predictions, odds, and recommendation rules are all complete."

        if edge_rows > 0:
            return "No qualifying picks", "Odds are matched, but no bets passed the recommendation rules."

        return "Review", "The game needs a manual pipeline review."

    if (
        coverage_df is not None
        and len(coverage_df) > 0
        and {"away_team", "home_team"}.issubset(coverage_df.columns)
    ):
        rows = []

        for _, coverage_row in coverage_df.iterrows():
            away_team = str(coverage_row["away_team"])
            home_team = str(coverage_row["home_team"])
            matchup_keys = {
                f"{away_team} vs {home_team}",
                f"{home_team} vs {away_team}",
            }
            matchup_edge_df = edge_working_df[edge_working_df["matchup"].isin(matchup_keys)].copy()
            matchup_picks_df = picks_working_df[picks_working_df["matchup"].isin(matchup_keys)].copy()
            matchup_predictions_df = predictions_working_df[predictions_working_df["matchup"].isin(matchup_keys)].copy()
            candidate_df = build_recommendation_candidate_df(matchup_edge_df, preferences)
            watchlist_df = build_watchlist_candidate_df(matchup_edge_df, preferences)
            readiness_status, readiness_detail = game_readiness(
                coverage_row,
                prediction_rows=len(matchup_predictions_df),
                edge_rows=len(matchup_edge_df),
                pick_rows=len(matchup_picks_df),
            )

            rows.append(
                {
                    "matchup": f"{away_team} vs {home_team}",
                    "readiness_status": readiness_status,
                    "readiness_detail": readiness_detail,
                    "recommended_picks": int(len(matchup_picks_df)),
                    "recommendation_candidate_rows": int(len(candidate_df)),
                    "watchlist_rows": int(len(watchlist_df)),
                    "recommendation_block_reason": recommendation_block_reason(matchup_edge_df, preferences)
                    if len(matchup_picks_df) == 0
                    else None,
                    "top_edge_rows": build_game_blocker_rows(matchup_edge_df, preferences=preferences),
                    "edge_rows": int(len(matchup_edge_df)),
                    "prediction_rows": int(len(matchup_predictions_df)),
                    "odds_matched_rows": int(len(matchup_edge_df)),
                    "first_pitch_time_utc": clean_value(coverage_row.get("first_pitch_time_utc")),
                    "max_edge_pct": clean_value(matchup_edge_df["model_edge_pct"].max())
                    if "model_edge_pct" in matchup_edge_df.columns
                    else None,
                    "avg_edge_pct": clean_value(matchup_edge_df["model_edge_pct"].mean())
                    if "model_edge_pct" in matchup_edge_df.columns
                    else None,
                }
            )

        return rows

    first_pitch_lookup = build_first_pitch_lookup(coverage_df) if coverage_df is not None else {}
    rows = []
    for matchup in sorted(edge_working_df["matchup"].dropna().unique().tolist()):
        matchup_edge_df = edge_working_df[edge_working_df["matchup"] == matchup].copy()
        matchup_picks_df = picks_working_df[picks_working_df["matchup"] == matchup].copy()
        candidate_df = build_recommendation_candidate_df(matchup_edge_df, preferences)
        watchlist_df = build_watchlist_candidate_df(matchup_edge_df, preferences)
        matchup_predictions_df = predictions_working_df[predictions_working_df["matchup"] == matchup].copy()
        rows.append(
            {
                "matchup": matchup,
                "readiness_status": "Picks available" if len(matchup_picks_df) else "No qualifying picks",
                "readiness_detail": "Built from available prediction/odds rows.",
                "recommended_picks": int(len(matchup_picks_df)),
                "recommendation_candidate_rows": int(len(candidate_df)),
                "watchlist_rows": int(len(watchlist_df)),
                "recommendation_block_reason": recommendation_block_reason(matchup_edge_df, preferences)
                if len(matchup_picks_df) == 0
                else None,
                "top_edge_rows": build_game_blocker_rows(matchup_edge_df, preferences=preferences),
                "edge_rows": int(len(matchup_edge_df)),
                "prediction_rows": int(len(matchup_predictions_df)),
                "odds_matched_rows": int(len(matchup_edge_df)),
                "first_pitch_time_utc": first_pitch_lookup.get(matchup),
                "max_edge_pct": clean_value(matchup_edge_df["model_edge_pct"].max()) if "model_edge_pct" in matchup_edge_df.columns else None,
                "avg_edge_pct": clean_value(matchup_edge_df["model_edge_pct"].mean()) if "model_edge_pct" in matchup_edge_df.columns else None,
            }
        )
    return rows


def basic_games_summary_from_coverage(coverage_df: pd.DataFrame | None, error: Exception | None = None) -> list[dict[str, Any]]:
    """
    Builds a small coverage-only summary when richer game scoring cannot render.
    """
    if coverage_df is None or len(coverage_df) == 0 or not {"away_team", "home_team"}.issubset(coverage_df.columns):
        return []

    rows = []
    error_detail = friendly_exception_message(error) if error is not None else None
    for _, coverage_row in coverage_df.iterrows():
        away_team = str(coverage_row.get("away_team") or "Away")
        home_team = str(coverage_row.get("home_team") or "Home")
        away_posted = bool(coverage_row.get("away_lineup_posted"))
        home_posted = bool(coverage_row.get("home_lineup_posted"))
        both_posted = away_posted and home_posted
        any_posted = away_posted or home_posted

        if both_posted:
            readiness_status = "Lineups imported"
            readiness_detail = "Both lineups are in. Game scoring is being refreshed."
        elif any_posted:
            readiness_status = "Partial lineups"
            readiness_detail = "One lineup is still missing."
        else:
            readiness_status = "Waiting for lineups"
            readiness_detail = "No official batting order has been imported yet."

        if error_detail:
            readiness_detail = f"{readiness_detail} Summary fallback: {error_detail}"

        rows.append(
            {
                "matchup": f"{away_team} vs {home_team}",
                "readiness_status": readiness_status,
                "readiness_detail": readiness_detail,
                "recommended_picks": 0,
                "recommendation_candidate_rows": 0,
                "watchlist_rows": 0,
                "recommendation_block_reason": None,
                "top_edge_rows": [],
                "edge_rows": 0,
                "prediction_rows": 0,
                "odds_matched_rows": 0,
                "first_pitch_time_utc": clean_value(coverage_row.get("first_pitch_time_utc")),
                "max_edge_pct": None,
                "avg_edge_pct": None,
            }
        )

    return rows


def safe_games_summary(
    edge_df: pd.DataFrame,
    picks_df: pd.DataFrame,
    coverage_df: pd.DataFrame | None = None,
    preferences: dict[str, Any] | None = None,
    predictions_df: pd.DataFrame | None = None,
) -> list[dict[str, Any]]:
    try:
        return sanitize_for_json(build_games_summary(edge_df, picks_df, coverage_df, preferences, predictions_df))
    except Exception as error:
        print(f"Game summary fallback used: {error}")
        return sanitize_for_json(basic_games_summary_from_coverage(coverage_df, error))


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "project_root": str(PROJECT_ROOT),
        "deployment": deployment_metadata(),
    }


@app.get("/api/deployment")
def deployment():
    return deployment_metadata()


@app.get("/api/auth/status")
def auth_status(request: Request):
    session_payload = read_session_token(request.cookies.get(SESSION_COOKIE_NAME))
    return {
        "auth_required": auth_is_enabled(),
        "authenticated": (not auth_is_enabled()) or session_payload is not None,
        "username": session_payload.get("username") if session_payload else None,
    }


@app.post("/api/auth/login")
def login(payload: LoginPayload):
    dashboard_users = get_dashboard_users()
    expected_password = dashboard_users.get(payload.username)

    password_matches = (
        expected_password is not None
        and secrets.compare_digest(payload.password, expected_password)
    )

    if not auth_is_enabled() or not password_matches:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    ensure_user_state(payload.username)

    response = Response(
        media_type="application/json",
        content=json.dumps({"status": "authenticated", "username": payload.username}),
    )
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=create_session_token(payload.username),
        httponly=True,
        samesite="lax",
        max_age=SESSION_TTL_SECONDS,
        path="/",
    )
    return response


@app.post("/api/auth/logout")
def logout():
    response = Response(
        media_type="application/json",
        content=json.dumps({"status": "logged_out"}),
    )
    response.delete_cookie(SESSION_COOKIE_NAME, path="/")
    return response


@app.get("/api/recommended-picks")
def recommended_picks(request: Request = None):
    try:
        return build_recommended_picks_payload(request)
    except Exception as error:
        print("Recommended picks payload failed.")
        print(traceback.format_exc())
        try:
            preferences = read_dashboard_preferences(current_username(request))
            strategy = strategy_thresholds(preferences)
        except Exception:
            strategy = strategy_thresholds(DEFAULT_DASHBOARD_PREFERENCES)

        return {
            "rows": [],
            "watchlist_rows": [],
            "radar_rows": [],
            "radar_bet_rows": [],
            "board_explainer": {
                "status": "error",
                "headline": "Pick board could not load",
                "detail": friendly_exception_message(error),
                "rows_evaluated": 0,
                "recommended_count": 0,
                "watchlist_count": 0,
                "radar_bet_count": 0,
                "strategy_mode": strategy["strategy_mode"],
                "blockers": [],
                "top_edge_rows": [],
                "diagnostics": [
                    pick_board_diagnostic(
                        "fail",
                        "API payload",
                        friendly_exception_message(error),
                        "Open Pipeline Status and check the latest pick-generation job.",
                    )
                ],
            },
            "strategy": strategy,
            "recommendation_rules": recommendation_rules_payload(),
            "league_benchmarks": league_benchmarks_payload(),
            "evidence_metadata": evidence_metadata_payload(),
            "scan_status": pick_board_scan_status(),
            "error": friendly_exception_message(error),
            "degraded": True,
        }


def pick_record_identity(row: dict[str, Any]) -> str:
    player_key = row.get("batter_id") or row.get("batter_name") or ""
    return "|".join(
        [
            str(clean_value(row.get("game_date")) or ""),
            str(clean_value(player_key) or "").lower(),
            str(clean_value(row.get("team")) or "").upper(),
            str(clean_value(row.get("opponent")) or "").upper(),
            str(clean_value(row.get("sportsbook")) or "").lower(),
            str(clean_value(row.get("market")) or "over_hits").lower(),
            str(clean_value(row.get("line")) or "0.5"),
            str(clean_value(row.get("american_odds")) or ""),
        ]
    )


def pick_context_identity(row: dict[str, Any]) -> str:
    player_key = row.get("batter_id") or row.get("batter_name") or ""
    line_value = clean_value(row.get("line"))
    try:
        line_key = f"{float(line_value):.2f}" if line_value not in (None, "") else ""
    except (TypeError, ValueError):
        line_key = str(line_value or "").strip()

    return "|".join(
        [
            str(clean_value(row.get("game_date")) or "").strip(),
            str(clean_value(player_key) or "").strip().lower(),
            str(clean_value(row.get("team")) or "").strip().upper(),
            str(clean_value(row.get("opponent")) or "").strip().upper(),
            str(clean_value(row.get("market")) or "over_hits").strip().lower(),
            line_key,
        ]
    )


def filter_pick_records_excluding_contexts(
    records: list[dict[str, Any]],
    excluded_contexts: set[str],
) -> list[dict[str, Any]]:
    output_rows = []
    seen_contexts = set(excluded_contexts)
    for row in records:
        context_key = pick_context_identity(row)
        if context_key in seen_contexts:
            continue
        seen_contexts.add(context_key)
        output_rows.append(row)
    return output_rows


def merge_pick_records(*record_groups: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged_rows = []
    seen_keys = set()
    for records in record_groups:
        for row in records:
            key = pick_record_identity(row)
            if key in seen_keys:
                continue
            seen_keys.add(key)
            merged_rows.append(row)
    return merged_rows


def current_recommended_pick_artifact_df() -> pd.DataFrame:
    return filter_to_game_date(read_csv(LATEST_FILES["recommended_picks_csv"]))


def build_recommended_picks_payload(request: Request = None):
    username = current_username(request)
    settings = read_bankroll_settings(username)
    preferences = read_dashboard_preferences(username)
    pick_states = read_pick_states(username)
    bet_log_df = read_bet_log(username)
    file_statuses = get_current_file_statuses(username)
    edge_df = read_edge_report_for_game_date()
    fallback_picks_df = current_recommended_pick_artifact_df()
    if (len(edge_df) == 0 or not pick_board_has_core_schema(edge_df)) and len(fallback_picks_df) > 0:
        edge_df = fallback_picks_df.copy()
    edge_df = enrich_pick_evidence_from_statcast(edge_df)
    picks_df, portfolio_overflow_df = build_strategy_recommendation_portfolio(edge_df, preferences)
    if len(picks_df) == 0 and len(edge_df) == 0:
        if len(fallback_picks_df) > 0:
            picks_df, portfolio_overflow_df = build_strategy_recommendation_portfolio(fallback_picks_df, preferences)
    picks_df = ensure_pick_strategy_mode(picks_df, preferences)
    portfolio_overflow_df = ensure_pick_strategy_mode(portfolio_overflow_df, preferences)
    picks_df = add_bet_sizing(picks_df, settings)
    portfolio_overflow_df = add_bet_sizing(portfolio_overflow_df, settings)
    picks_df = add_pick_workflow_status(
        picks_df,
        bet_log_df,
        pick_states,
        file_statuses,
    )
    portfolio_overflow_df = add_pick_workflow_status(
        portfolio_overflow_df,
        bet_log_df,
        pick_states,
        file_statuses,
    )
    pre_book_filter_recommended_count = int(len(picks_df))

    preferred_books = preferences.get("preferred_sportsbooks", [])
    if preferences.get("hide_unpreferred_books") and preferred_books and "sportsbook" in picks_df.columns:
        normalized_books = {str(book).lower() for book in preferred_books}
        picks_df = picks_df[picks_df["sportsbook"].astype(str).str.lower().isin(normalized_books)].copy()

    pick_rows = dataframe_to_records(picks_df)
    official_contexts = {pick_context_identity(row) for row in pick_rows}

    watchlist_rows = build_watchlist_rows_with_fallback(edge_df, username, preferences)
    if len(portfolio_overflow_df) > 0:
        watchlist_rows = merge_pick_records(dataframe_to_records(portfolio_overflow_df), watchlist_rows)
    watchlist_rows = filter_pick_records_excluding_contexts(watchlist_rows, official_contexts)

    secondary_contexts = official_contexts | {pick_context_identity(row) for row in watchlist_rows}
    radar_rows = build_pick_radar_rows(edge_df, preferences)
    radar_bet_rows = build_pick_radar_bet_rows(edge_df, username, preferences, radar_rows)
    radar_bet_rows = filter_pick_records_excluding_contexts(radar_bet_rows, secondary_contexts)
    benchmark_target_date = current_mlb_date_string()
    if "game_date" in edge_df.columns:
        game_dates = edge_df["game_date"].dropna()
        if len(game_dates) > 0:
            benchmark_target_date = str(game_dates.iloc[0])

    return {
        "rows": pick_rows,
        "watchlist_rows": watchlist_rows,
        "radar_rows": radar_rows,
        "radar_bet_rows": radar_bet_rows,
        "board_explainer": build_pick_board_explainer(
            edge_df,
            picks_df,
            preferences,
            watchlist_count=len(watchlist_rows),
            radar_bet_count=len(radar_bet_rows),
            pre_book_filter_recommended_count=pre_book_filter_recommended_count,
            file_statuses=file_statuses,
        ),
        "strategy": strategy_thresholds(preferences),
        "recommendation_rules": recommendation_rules_payload(),
        "league_benchmarks": league_benchmarks_payload(benchmark_target_date),
        "evidence_metadata": evidence_metadata_payload(),
        "scan_status": pick_board_scan_status(),
    }


@app.get("/api/league-benchmarks")
def league_benchmarks(target_date: str | None = None):
    return league_benchmarks_payload(target_date)


@app.get("/api/preferences")
def preferences(request: Request = None):
    username = current_username(request)
    return {
        "preferences": read_dashboard_preferences(username),
        "available_sportsbooks": sorted(
            [
                str(book)
                for book in read_csv(LATEST_FILES["edge_report_csv"]).get("sportsbook", pd.Series(dtype=str)).dropna().unique().tolist()
            ]
        ),
        "strategy_profiles": STRATEGY_PROFILES,
        "recommendation_rules": recommendation_rules_payload(),
        "password_management": "Logins are controlled by Railway environment variables.",
    }


@app.put("/api/preferences")
def update_preferences(payload: DashboardPreferences, request: Request = None):
    username = current_username(request)
    save_dashboard_preferences(username, payload.model_dump())
    return {"status": "saved", "preferences": read_dashboard_preferences(username)}


@app.get("/api/pick-states")
def pick_states(request: Request = None):
    return {"states": read_pick_states(current_username(request))}


@app.put("/api/pick-states")
def update_pick_states(payload: PickStateUpdate, request: Request = None):
    username = current_username(request)
    save_pick_states(username, payload.states)
    return {"status": "saved", "states": read_pick_states(username)}


@app.get("/api/performance")
def performance(request: Request = None):
    return build_performance_payload(current_username(request))


@app.get("/api/edge-report")
def edge_report():
    edge_df = read_edge_report_for_game_date()
    return {"rows": dataframe_to_records(edge_df)}


@app.get("/api/player-options")
def player_options():
    edge_df = read_csv(LATEST_FILES["edge_report_csv"])
    return {"rows": build_player_options(edge_df, *read_recent_edge_report_files())}



@app.get("/api/todays-games")
def todays_games(request: Request = None):
    username = current_username(request)
    preferences = read_dashboard_preferences(username)
    today = current_mlb_date_string()
    edge_df_raw = read_csv(LATEST_FILES["edge_report_csv"])
    coverage_df_raw = read_csv(LATEST_FILES["lineup_coverage_csv"])
    edge_df = read_edge_report_for_game_date(today)
    picks_df = build_strategy_recommendation_rows(edge_df, preferences)
    if len(picks_df) == 0 and len(edge_df) == 0:
        picks_df = filter_to_game_date(read_csv(LATEST_FILES["recommended_picks_csv"]), today)
    picks_df = ensure_pick_strategy_mode(picks_df, preferences)
    coverage_df = read_lineup_coverage_for_game_date(today)
    predictions_df = read_prediction_rows_for_coverage_dates(coverage_df)
    payload = {
        "summary": safe_games_summary(edge_df, picks_df, coverage_df, preferences, predictions_df),
        "recommended_picks": dataframe_to_records(picks_df),
        "watchlist_rows": build_watchlist_rows_with_fallback(edge_df, username, preferences),
        "edge_rows": dataframe_to_records(edge_df),
        "strategy": strategy_thresholds(preferences),
        "today": today,
        "source_dates": {
            "lineup_coverage": latest_artifact_date(coverage_df_raw),
            "edge_report": latest_artifact_date(edge_df_raw),
        },
    }
    return sanitize_for_json(payload)



# New endpoint for lineup coverage
@app.get("/api/lineup-coverage")
def lineup_coverage():
    coverage_df = read_lineup_coverage_for_game_date()

    if len(coverage_df) == 0:
        return {
            "available": False,
            "summary": {
                "total_games": 0,
                "games_with_both_lineups": 0,
                "games_with_any_lineup": 0,
                "posted_team_lineups": 0,
                "total_team_lineups": 0,
                "missing_team_lineups": 0,
                "imported_batters": 0,
            },
            "rows": [],
        }

    bool_columns = [
        "away_lineup_posted",
        "home_lineup_posted",
        "any_lineup_posted",
        "both_lineups_posted",
    ]

    for column in bool_columns:
        if column in coverage_df.columns:
            coverage_df[column] = coverage_df[column].astype(bool)

    total_games = int(len(coverage_df))
    games_with_both_lineups = int(coverage_df["both_lineups_posted"].sum()) if "both_lineups_posted" in coverage_df.columns else 0
    games_with_any_lineup = int(coverage_df["any_lineup_posted"].sum()) if "any_lineup_posted" in coverage_df.columns else 0
    posted_team_lineups = int(coverage_df["posted_lineup_teams_count"].sum()) if "posted_lineup_teams_count" in coverage_df.columns else 0
    total_team_lineups = total_games * 2
    missing_team_lineups = total_team_lineups - posted_team_lineups

    imported_batters = 0
    if "away_batters_imported" in coverage_df.columns:
        imported_batters += int(pd.to_numeric(coverage_df["away_batters_imported"], errors="coerce").fillna(0).sum())
    if "home_batters_imported" in coverage_df.columns:
        imported_batters += int(pd.to_numeric(coverage_df["home_batters_imported"], errors="coerce").fillna(0).sum())

    if "game_pk" in coverage_df.columns:
        game_context = load_lineup_game_context(coverage_df["game_pk"].dropna().tolist())
        if game_context:
            def context_key(game_pk):
                try:
                    return str(int(float(str(game_pk))))
                except (TypeError, ValueError):
                    return ""

            for context_column in [
                "venue_name",
                "weather_condition",
                "temperature_f",
                "wind_text",
                "wind_speed_mph",
            ]:
                coverage_df[context_column] = coverage_df["game_pk"].apply(
                    lambda game_pk: game_context.get(context_key(game_pk), {}).get(context_column)
                )

    return {
        "available": True,
        "summary": {
            "total_games": total_games,
            "games_with_both_lineups": games_with_both_lineups,
            "games_with_any_lineup": games_with_any_lineup,
            "posted_team_lineups": posted_team_lineups,
            "total_team_lineups": total_team_lineups,
            "missing_team_lineups": missing_team_lineups,
            "imported_batters": imported_batters,
        },
        "rows": dataframe_to_records(coverage_df),
    }


@app.get("/api/lineup-watch")
def lineup_watch():
    coverage_df = read_lineup_coverage_for_game_date()
    rows = build_lineup_watch_rows(coverage_df)
    open_rows = [row for row in rows if not row["both_lineups_posted"]]
    high_priority_rows = [row for row in rows if row["priority"] in {"High", "Medium", "Review"}]

    next_check_minutes = None
    if any(row["priority"] == "High" for row in rows):
        next_check_minutes = 10
    elif any(row["priority"] == "Medium" for row in rows):
        next_check_minutes = 25
    elif open_rows:
        next_check_minutes = 60

    return {
        "available": len(coverage_df) > 0,
        "now_utc": format_utc_datetime(datetime.now(timezone.utc)),
        "summary": {
            "games_monitored": len(rows),
            "games_ready": len([row for row in rows if row["both_lineups_posted"]]),
            "games_open": len(open_rows),
            "high_priority_games": len(high_priority_rows),
            "next_check_minutes": next_check_minutes,
        },
        "rows": rows,
    }


# File status endpoint
@app.get("/api/file-status")
def file_status(request: Request = None):
    username = current_username(request)
    tracked_files = {
        "recommended_picks_csv": LATEST_FILES["recommended_picks_csv"],
        "edge_report_csv": LATEST_FILES["edge_report_csv"],
        "daily_card_md": LATEST_FILES["daily_card_md"],
        "sgo_quality_md": LATEST_FILES["sgo_quality_md"],
        "evaluation_results_csv": LATEST_FILES["evaluation_results_csv"],
        "evaluation_history_csv": LATEST_FILES["evaluation_history_csv"],
        "calibration_md": LATEST_FILES["calibration_md"],
        "model_quality_md": LATEST_FILES["model_quality_md"],
        "model_quality_summary_csv": LATEST_FILES["model_quality_summary_csv"],
        "feature_group_backtest_md": LATEST_FILES["feature_group_backtest_md"],
        "feature_group_backtest_csv": LATEST_FILES["feature_group_backtest_csv"],
        "weekly_model_retrain_md": LATEST_FILES["weekly_model_retrain_md"],
        "weekly_model_retrain_history_csv": LATEST_FILES["weekly_model_retrain_history_csv"],
        "shadow_candidate_daily_monitor_md": LATEST_FILES["shadow_candidate_daily_monitor_md"],
        "loss_attribution_md": LATEST_FILES["loss_attribution_md"],
        "segmented_clv_audit_md": LATEST_FILES["segmented_clv_audit_md"],
        "dynamic_recommendation_gates_md": LATEST_FILES["dynamic_recommendation_gates_md"],
        "production_model_joblib": MODELS_PATH / "batter_hit_combined_matchup_logistic_regression.joblib",
        "lineup_bucket_model_joblib": MODELS_PATH / "batter_hit_lineup_bucket_specialists.joblib",
        "artifact_validation_md": LATEST_FILES["artifact_validation_md"],
        "artifact_validation_csv": LATEST_FILES["artifact_validation_csv"],
        "stats_audit_md": LATEST_FILES["stats_audit_md"],
        "stats_audit_csv": LATEST_FILES["stats_audit_csv"],
        "lineup_coverage_csv": LATEST_FILES["lineup_coverage_csv"],
        "bet_log_csv": user_bet_log_path(username),
        "bankroll_settings_json": user_bankroll_settings_path(username),
        "run_if_ready_log_csv": LOGS_PATH / "run_if_ready_log.csv",
    }

    statuses = {key: get_file_status(path) for key, path in tracked_files.items()}
    statuses["bet_log_csv"] = get_file_status_for_user_artifact(username, "bet_log_csv", user_bet_log_path(username))
    statuses["bankroll_settings_json"] = get_file_status_for_user_artifact(
        username,
        "bankroll_settings_json",
        user_bankroll_settings_path(username),
    )

    return {
        "files": statuses,
        "audits": dashboard_audit_summaries(),
        "database_freshness": database_freshness_payload(),
    }


@app.get("/api/alerts")
def alerts(include_read: bool = True):
    return {
        "summary": get_dashboard_alert_counts(),
        "alerts": list_dashboard_alerts(limit=30, include_read=include_read),
    }


@app.post("/api/alerts/read")
def mark_alerts_read(payload: AlertReadPayload | None = None):
    mark_dashboard_alerts_read(payload.alert_id if payload else None)
    return {
        "status": "saved",
        "summary": get_dashboard_alert_counts(),
        "alerts": list_dashboard_alerts(limit=30, include_read=True),
    }


def build_automation_timeline(run_log_df: pd.DataFrame, scheduler_state: dict[str, Any]) -> list[dict[str, Any]]:
    coverage_df = filter_to_game_date(read_csv(LATEST_FILES["lineup_coverage_csv"]))
    edge_df = filter_to_game_date(read_csv(LATEST_FILES["edge_report_csv"]))
    picks_df = filter_to_game_date(read_csv(LATEST_FILES["recommended_picks_csv"]))
    if len(edge_df) > 0 and pick_board_has_core_schema(edge_df):
        try:
            picks_df = build_strategy_recommendation_rows(edge_df, read_dashboard_preferences(get_legacy_username()))
        except Exception:
            pass

    coverage_status = get_file_status(LATEST_FILES["lineup_coverage_csv"])
    edge_status = get_file_status(LATEST_FILES["edge_report_csv"])
    picks_status = get_file_status(LATEST_FILES["recommended_picks_csv"])

    latest_check = {}
    latest_workflow = {}

    if len(run_log_df) > 0:
        working_df = run_log_df.copy()
        if "checked_at_utc" in working_df.columns:
            working_df["checked_at_utc_sort"] = pd.to_datetime(
                working_df["checked_at_utc"],
                errors="coerce",
                utc=True,
            )
            working_df = working_df.sort_values("checked_at_utc_sort", ascending=False)

        latest_check = working_df.iloc[0].to_dict()

        if "workflow_status" in working_df.columns:
            workflow_df = working_df[working_df["workflow_status"].notna()].copy()
            if len(workflow_df) > 0:
                latest_workflow = workflow_df.iloc[0].to_dict()

    imported_batters = 0
    games_with_both_lineups = 0
    total_games = 0
    if len(coverage_df) > 0:
        total_games = int(len(coverage_df))
        if "both_lineups_posted" in coverage_df.columns:
            games_with_both_lineups = int(coverage_df["both_lineups_posted"].astype(bool).sum())
        for column in ["away_batters_imported", "home_batters_imported"]:
            if column in coverage_df.columns:
                imported_batters += int(pd.to_numeric(coverage_df[column], errors="coerce").fillna(0).sum())

    edge_rows = int(len(edge_df))
    pick_rows = int(len(picks_df))
    latest_workflow_status = clean_value(latest_workflow.get("workflow_status"))

    prediction_status = "complete" if edge_rows > 0 else "waiting"
    if latest_workflow_status == "failed":
        prediction_status = "failed"

    pick_status = "complete" if pick_rows > 0 else "waiting"
    if edge_rows > 0 and pick_rows == 0:
        pick_status = "review"
    if latest_workflow_status == "failed":
        pick_status = "failed"

    return sanitize_for_json(
        [
            {
                "key": "scheduler",
                "label": "Cloud scheduler",
                "status": "complete" if scheduler_state.get("enabled") and scheduler_state.get("running") else "waiting",
                "timestamp": scheduler_state.get("last_started_at_utc"),
                "detail": f"Every {int((scheduler_state.get('interval_seconds') or 0) / 60)} minutes"
                if scheduler_state.get("interval_seconds")
                else "Scheduler is not enabled.",
                "count": None,
            },
            {
                "key": "lineup_check",
                "label": "Lineup check",
                "status": "complete" if latest_check else "waiting",
                "timestamp": clean_value(latest_check.get("checked_at_utc")),
                "detail": clean_value(latest_check.get("reason")) or "No lineup checks logged yet.",
                "count": clean_value(latest_check.get("posted_lineup_games")),
            },
            {
                "key": "lineup_import",
                "label": "Lineups imported",
                "status": "complete" if imported_batters > 0 else "waiting",
                "timestamp": coverage_status.get("modified_at"),
                "detail": f"{games_with_both_lineups}/{total_games} games have both lineups.",
                "count": imported_batters,
            },
            {
                "key": "predictions_odds",
                "label": "Predictions and odds",
                "status": prediction_status,
                "timestamp": edge_status.get("modified_at"),
                "detail": "Predictions have been matched to sportsbook odds."
                if edge_rows > 0
                else clean_value(latest_workflow.get("workflow_error")) or "Waiting for the next successful pick refresh.",
                "count": edge_rows,
            },
            {
                "key": "recommended_picks",
                "label": "Recommended picks",
                "status": pick_status,
                "timestamp": picks_status.get("modified_at"),
                "detail": "Recommended picks are available."
                if pick_rows > 0
                else "No bets passed the current recommendation rules yet.",
                "count": pick_rows,
            },
        ]
    )


def minutes_since_utc(value: Any) -> int | None:
    parsed_value = parse_utc_datetime(value)
    if parsed_value is None:
        return None

    return max(0, int((datetime.now(timezone.utc) - parsed_value).total_seconds() // 60))


def build_automation_health(run_log_df: pd.DataFrame, scheduler_state: dict[str, Any]) -> dict[str, Any]:
    coverage_df = filter_to_game_date(read_csv(LATEST_FILES["lineup_coverage_csv"]))
    watch_rows = build_lineup_watch_rows(coverage_df)
    active_watch_rows = [
        row
        for row in watch_rows
        if row.get("priority") in {"High", "Medium", "Review"}
    ]
    open_active_rows = [
        row
        for row in active_watch_rows
        if not row.get("both_lineups_posted")
    ]

    latest_check = {}
    latest_workflow = {}
    if len(run_log_df) > 0:
        working_df = run_log_df.copy()
        if "checked_at_utc" in working_df.columns:
            working_df["checked_at_utc_sort"] = pd.to_datetime(
                working_df["checked_at_utc"],
                errors="coerce",
                utc=True,
            )
            working_df = working_df.sort_values("checked_at_utc_sort", ascending=False)
        latest_check = working_df.iloc[0].to_dict()

        if "workflow_status" in working_df.columns:
            workflow_df = working_df[working_df["workflow_status"].notna()].copy()
            if len(workflow_df) > 0:
                latest_workflow = workflow_df.iloc[0].to_dict()

    warnings = []
    deployment_environment = deployment_metadata().get("environment")
    scheduler_enabled = bool(scheduler_state.get("enabled"))
    scheduler_running = bool(scheduler_state.get("running"))

    if deployment_environment == "railway" and open_active_rows and not (scheduler_enabled and scheduler_running):
        warnings.append(
            {
                "severity": "high",
                "title": "Cloud scheduler is off",
                "body": "Games are inside the lineup window, but Railway is not reporting an active lineup scheduler.",
            }
        )

    last_checked_age_minutes = minutes_since_utc(latest_check.get("checked_at_utc"))
    if open_active_rows and (last_checked_age_minutes is None or last_checked_age_minutes > 25):
        warnings.append(
            {
                "severity": "high",
                "title": "Lineup checks look stale",
                "body": "Games are waiting for lineups, but the latest lineup check is more than 25 minutes old.",
            }
        )

    lineup_updated_at = get_file_status(LATEST_FILES["lineup_coverage_csv"]).get("modified_at")
    edge_updated_at = get_file_status(LATEST_FILES["edge_report_csv"]).get("modified_at")
    lineup_updated_dt = parse_utc_datetime(lineup_updated_at)
    edge_updated_dt = parse_utc_datetime(edge_updated_at)
    lineup_is_materially_newer_than_edge_board = bool(
        lineup_updated_dt
        and (
            edge_updated_dt is None
            or (lineup_updated_dt - edge_updated_dt).total_seconds() > 60
        )
    )
    if lineup_is_materially_newer_than_edge_board:
        warnings.append(
            {
                "severity": "medium",
                "title": "Board needs refresh",
                "body": "Lineup coverage is newer than the model/odds board.",
            }
        )

    if str(latest_workflow.get("workflow_status") or "").lower() == "failed":
        warnings.append(
            {
                "severity": "high",
                "title": "Latest pick refresh failed",
                "body": clean_value(latest_workflow.get("workflow_error")) or "The last lineup-triggered pick refresh did not complete.",
            }
        )

    if scheduler_state.get("last_error"):
        warnings.append(
            {
                "severity": "high",
                "title": "Scheduler error",
                "body": str(scheduler_state.get("last_error")),
            }
        )

    status = "healthy"
    if any(warning["severity"] == "high" for warning in warnings):
        status = "danger"
    elif warnings:
        status = "warning"

    if status == "healthy":
        headline = "Automation looks healthy"
        message = "Lineup checks, pick refreshes, and app data are in sync."
    elif status == "danger":
        headline = "Automation needs attention"
        message = warnings[0]["body"]
    else:
        headline = "Automation should be reviewed"
        message = warnings[0]["body"]

    return sanitize_for_json(
        {
            "status": status,
            "headline": headline,
            "message": message,
            "warnings": warnings,
            "last_checked_age_minutes": last_checked_age_minutes,
            "open_active_games": len(open_active_rows),
            "active_watch_games": len(active_watch_rows),
        }
    )


@app.get("/api/automation/status")
def automation_status():
    run_log_df = read_csv(LOGS_PATH / "run_if_ready_log.csv")
    scheduler_state = get_lineup_scheduler_state()
    model_retrain_scheduler_state = get_weekly_model_retrain_scheduler_state()
    results_catchup_scheduler_state = get_results_catchup_scheduler_state()
    timeline = build_automation_timeline(run_log_df, scheduler_state)
    health = build_automation_health(run_log_df, scheduler_state)

    if len(run_log_df) == 0:
        return {
            "available": False,
            "summary": {
                "checks_logged": 0,
                "runs_logged": 0,
                "skips_logged": 0,
                "last_checked_at_utc": None,
                "last_run_at_utc": None,
                "last_decision": None,
                "last_reason": None,
                "last_trigger_type": None,
                "last_workflow_status": None,
                "last_workflow_completed_at_utc": None,
                "last_edge_rows": None,
                "last_recommended_picks": None,
                "workflow_success_runs": 0,
                "workflow_failed_runs": 0,
                **scheduler_state,
                **model_retrain_scheduler_state,
                **results_catchup_scheduler_state,
            },
            "recent_checks": [],
            "timeline": timeline,
            "health": health,
        }

    working_df = run_log_df.copy()
    if "checked_at_utc" in working_df.columns:
        working_df["checked_at_utc_sort"] = pd.to_datetime(
            working_df["checked_at_utc"],
            errors="coerce",
            utc=True,
        )
        working_df = working_df.sort_values("checked_at_utc_sort", ascending=False)

    last_row = working_df.iloc[0].to_dict()
    run_rows = working_df[working_df["decision"].astype(str).str.upper() == "RUN"].copy() if "decision" in working_df.columns else pd.DataFrame()
    workflow_rows = (
        working_df[working_df["workflow_status"].notna()].copy()
        if "workflow_status" in working_df.columns
        else pd.DataFrame()
    )
    workflow_success_rows = (
        workflow_rows[workflow_rows["workflow_status"].astype(str).str.lower() == "complete"].copy()
        if len(workflow_rows)
        else pd.DataFrame()
    )
    workflow_failed_rows = (
        workflow_rows[workflow_rows["workflow_status"].astype(str).str.lower() == "failed"].copy()
        if len(workflow_rows)
        else pd.DataFrame()
    )
    last_workflow_row = workflow_rows.iloc[0].to_dict() if len(workflow_rows) else {}

    def clean_int(value: Any) -> int | None:
        value = clean_value(value)
        if value is None:
            return None
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return None

    return {
        "available": True,
        "summary": sanitize_for_json(
            {
                "checks_logged": int(len(working_df)),
                "runs_logged": int(len(run_rows)),
                "skips_logged": int(len(working_df) - len(run_rows)),
                "last_checked_at_utc": clean_value(last_row.get("checked_at_utc")),
                "last_run_at_utc": clean_value(run_rows.iloc[0].get("checked_at_utc")) if len(run_rows) else None,
                "last_decision": clean_value(last_row.get("decision")),
                "last_reason": clean_value(last_row.get("reason")),
                "last_trigger_type": clean_value(last_row.get("trigger_type")),
                "last_workflow_status": clean_value(last_workflow_row.get("workflow_status")),
                "last_workflow_completed_at_utc": clean_value(last_workflow_row.get("workflow_completed_at_utc")),
                "last_edge_rows": clean_int(last_workflow_row.get("edge_rows")),
                "last_recommended_picks": clean_int(last_workflow_row.get("recommended_picks")),
                "workflow_success_runs": int(len(workflow_success_rows)),
                "workflow_failed_runs": int(len(workflow_failed_rows)),
                **scheduler_state,
                **model_retrain_scheduler_state,
                **results_catchup_scheduler_state,
            }
        ),
        "recent_checks": dataframe_to_records(
            working_df.drop(columns=["checked_at_utc_sort"], errors="ignore").head(8)
        ),
        "timeline": timeline,
        "health": health,
    }


def build_bankroll_payload(username: str) -> dict[str, Any]:
    settings = read_bankroll_settings(username)
    starting_bankroll = float(settings["starting_bankroll"])
    current_bankroll = float(settings["current_bankroll"])
    unit_size = current_bankroll * (float(settings["unit_pct"]) / 100)
    profit_loss = current_bankroll - starting_bankroll
    roi_pct = profit_loss / starting_bankroll * 100 if starting_bankroll else 0.0
    return {
        "settings": settings,
        "metrics": {
            "unit_size_dollars": unit_size,
            "profit_loss_dollars": profit_loss,
            "roi_pct": roi_pct,
        },
    }


@app.get("/api/bankroll")
def bankroll(request: Request = None):
    return build_bankroll_payload(current_username(request))


@app.put("/api/bankroll")
def update_bankroll(settings: BankrollSettings, request: Request = None):
    save_bankroll_settings(settings.model_dump(), current_username(request))
    return {"status": "saved", "settings": settings.model_dump()}


@app.get("/api/bet-log")
def bet_log(request: Request = None):
    # Keep routine page loads cheap. Bet-log writes, settlement, and the
    # backfill script enrich rows before persistence; doing historical context
    # lookup on every GET is too expensive for self-hosted hardware.
    df = normalize_bet_log_df(read_bet_log(current_username(request)))
    return {
        "summary": summarize_bet_log(df),
        "rows": dataframe_to_records(df),
    }


@app.get("/api/batter-game-story")
def batter_game_story(
    game_date: str,
    batter_id: str,
    game_pk: str = "",
    team: str = "",
    opponent: str = "",
    sportsbook: str = "",
    market: str = "",
    line: str = "",
    american_odds: str = "",
    result: str = "",
):
    normalized_date = normalize_date_string(game_date)
    normalized_batter_id = str(clean_value(batter_id) or "").strip()
    if not normalized_date or not normalized_batter_id:
        raise HTTPException(status_code=400, detail="game_date and batter_id are required")

    try:
        statcast_df, resolved_game_pk = load_batter_statcast_rows(
            normalized_date,
            normalized_batter_id,
            game_pk=game_pk,
            team=team,
            opponent=opponent,
        )
        payload = build_batter_game_story_payload(
            statcast_df,
            bet_result=result,
            game_pk=resolved_game_pk or game_pk,
        )
        ballpark = load_game_ballpark_context(payload.get("game_pk") or resolved_game_pk or game_pk)
        if ballpark:
            payload["ballpark"] = ballpark

        model_context = find_bet_model_context(
            normalized_date,
            normalized_batter_id,
            team=team,
            opponent=opponent,
            sportsbook=sportsbook,
        )
        return payload | {
            "model_context": model_context,
            "bet_review": build_batter_bet_review_context(
                payload,
                model_context,
                american_odds=american_odds,
                market=market,
                line=line,
                result=result,
            ),
        }
    except Exception as exc:
        return {
            "available": False,
            "status": "unavailable",
            "headline": "Statcast unavailable",
            "summary": "The game story could not be loaded from Statcast yet.",
            "detail": str(exc),
            "plate_appearances": [],
            "spray_points": [],
            "totals": {"plate_appearances": 0, "at_bats": 0, "hits": 0, "total_bases": 0},
            "game_pk": game_pk or "",
            "ambiguous_game": False,
            "model_context": None,
            "bet_review": None,
        }


@app.put("/api/bet-log")
def update_bet_log(payload: BetLogUpdate, request: Request = None):
    username = current_username(request)
    df = pd.DataFrame([row.model_dump() for row in payload.rows])

    if len(df) == 0:
        empty_df = pd.DataFrame(columns=BET_LOG_COLUMNS)
        save_bet_log(empty_df, username)
        return {
            "status": "saved",
            "summary": summarize_bet_log(empty_df),
            "rows": dataframe_to_records(empty_df),
        }

    df = normalize_bet_log_df(df)

    df["profit_loss_dollars"] = df.apply(
        lambda row: calculate_bet_profit_loss(
            status=row["status"],
            result=row["result"],
            american_odds=row["american_odds"],
            stake_dollars=row["stake_dollars"],
        ),
        axis=1,
    )

    # Enrich with model-context fields before persisting so the on-disk CSV
    # is the source of truth for downstream audits (loss attribution, CLV,
    # model quality, etc. read the file directly, not the API).
    df = enrich_bet_log_model_context(df)
    save_bet_log(df, username)
    return {"status": "saved", "summary": summarize_bet_log(df), "rows": dataframe_to_records(df)}


@app.post("/api/bet-log/add")
def add_bets(payload: BetLogUpdate, request: Request = None):
    username = current_username(request)
    existing_df = normalize_bet_log_df(read_bet_log(username))
    new_df = normalize_bet_log_df(pd.DataFrame([row.model_dump() for row in payload.rows]))

    existing_keys = {bet_log_matchup_key(row) for _, row in existing_df.iterrows()}
    rows_to_add = []
    skipped_duplicate_rows = 0
    for _, row in new_df.iterrows():
        row_key = bet_log_matchup_key(row)
        if row_key in existing_keys:
            skipped_duplicate_rows += 1
            continue
        existing_keys.add(row_key)
        rows_to_add.append(row)

    filtered_new_df = pd.DataFrame(rows_to_add, columns=BET_LOG_COLUMNS)
    # Keep the interactive add path fast: only newly added rows need model
    # context before persistence. Full-log top-up belongs to PUT, settlement,
    # and the explicit backfill script; doing it here makes mobile bet slips
    # wait on hundreds of historical rows.
    filtered_new_df = enrich_bet_log_model_context(filtered_new_df)
    combined_df = normalize_bet_log_df(pd.concat([existing_df, filtered_new_df], ignore_index=True))
    save_bet_log(combined_df, username)
    return {
        "status": "saved",
        "summary": summarize_bet_log(combined_df),
        "rows": dataframe_to_records(combined_df),
        "added_rows": int(len(filtered_new_df)),
        "skipped_duplicate_rows": int(skipped_duplicate_rows),
    }


@app.post("/api/bet-log/settle")
def settle_bets(request: Request = None):
    username = current_username(request)
    try:
        result = settle_bet_log_for_user(username)
    except RuntimeError as error:
        raise HTTPException(status_code=500, detail=str(error))

    return {
        "status": "settled",
        "output": result["stdout"],
        "summary": result["summary"],
        "rows": result["rows"],
        "bankroll_settings": result["bankroll_settings"],
    }


# --- Inserted pipeline endpoints ---

@app.post("/api/pipeline/generate-picks")
def generate_picks(target_date: str | None = None):
    run_date = target_date or date.today().strftime("%Y-%m-%d")

    job = start_pipeline_job(
        "Generate today's picks",
        "scripts/run_daily_predictions_with_sgo_odds.py",
        [
            "--date",
            run_date,
            "--skip-db-update",
        ],
        {"date": run_date, "skip_db_update": True},
    )

    return {
        "status": "started",
        "date": run_date,
        "job": job,
    }


@app.post("/api/pipeline/check-lineups")
def check_lineups(target_date: str | None = None, force: bool = False):
    run_date = target_date or date.today().strftime("%Y-%m-%d")
    extra_args = ["--date", run_date]

    if force:
        extra_args.append("--force")

    job = start_pipeline_job(
        "Refresh lineups" if force else "Check lineups",
        "scripts/run_if_ready.py",
        extra_args,
        {"date": run_date, "force": force},
    )

    return {
        "status": "started",
        "date": run_date,
        "force": force,
        "job": job,
    }


@app.post("/api/pipeline/run-daily-update")
def run_daily_update():
    job = start_pipeline_job(
        "Update results",
        "scripts/run_daily_update.py",
    )

    return {
        "status": "started",
        "job": job,
    }


@app.post("/api/pipeline/run-weekly-model-retrain")
def run_weekly_model_retrain(force: bool = False):
    extra_args = ["--force"] if force else []
    job = start_pipeline_job(
        "Weekly model retrain",
        "scripts/run_weekly_model_retrain.py",
        extra_args,
        {"force": force},
    )

    return {
        "status": "started",
        "force": force,
        "job": job,
    }


@app.get("/api/data/statcast-history-health")
def statcast_history_health(target_date: str | None = None):
    run_date = target_date or current_mlb_date_string()
    season_year = int(str(run_date)[:4])

    query = text(
        """
        SELECT
            COUNT(*) AS total_rows,
            MIN(CAST(game_date AS date)) AS first_game_date,
            MAX(CAST(game_date AS date)) AS latest_game_date,
            COUNT(*) FILTER (WHERE game_year = :season_year) AS season_rows,
            COUNT(DISTINCT CAST(game_date AS date)) FILTER (WHERE game_year = :season_year) AS season_game_dates,
            COUNT(*) FILTER (WHERE game_year = :season_year AND game_type = 'R') AS regular_season_rows,
            COUNT(DISTINCT CAST(game_date AS date)) FILTER (WHERE game_year = :season_year AND game_type = 'R') AS regular_season_game_dates
        FROM raw_statcast;
        """
    )

    try:
        with engine.connect() as conn:
            row = conn.execute(query, {"season_year": season_year}).mappings().one()
    except Exception as error:
        raise HTTPException(status_code=500, detail=str(error)) from error

    return {
        "target_date": run_date,
        "season_year": season_year,
        "total_rows": int(row["total_rows"] or 0),
        "first_game_date": str(row["first_game_date"]) if row["first_game_date"] else None,
        "latest_game_date": str(row["latest_game_date"]) if row["latest_game_date"] else None,
        "season_rows": int(row["season_rows"] or 0),
        "season_game_dates": int(row["season_game_dates"] or 0),
        "regular_season_rows": int(row["regular_season_rows"] or 0),
        "regular_season_game_dates": int(row["regular_season_game_dates"] or 0),
    }


@app.post("/api/pipeline/backfill-current-season-statcast")
def backfill_current_season_statcast(
    max_dates: int | None = None,
    rebuild_derived: bool = True,
    retrain_model: bool = False,
    force: bool = False,
):
    run_date = current_mlb_date_string()
    season_year = int(run_date[:4])
    extra_args = [
        "--seasons",
        str(season_year),
        "--sleep-seconds",
        "1",
    ]

    if max_dates is not None:
        if max_dates <= 0:
            raise HTTPException(status_code=400, detail="max_dates must be greater than zero.")
        extra_args.extend(["--max-dates", str(max_dates)])

    if force:
        extra_args.append("--force")

    if rebuild_derived:
        extra_args.append("--rebuild-derived")

    if retrain_model:
        extra_args.append("--retrain-model")

    job = start_pipeline_job(
        "Backfill current-season Statcast",
        "scripts/backfill_statcast_history.py",
        extra_args,
        {
            "season_year": season_year,
            "max_dates": max_dates,
            "rebuild_derived": rebuild_derived,
            "retrain_model": retrain_model,
            "force": force,
        },
    )

    return {
        "status": "started",
        "season_year": season_year,
        "job": job,
    }


@app.post("/api/pipeline/backfill-statcast-seasons")
def backfill_statcast_seasons(
    seasons: str,
    max_dates: int | None = None,
    sleep_seconds: float = 1.0,
    rebuild_derived: bool = False,
    retrain_model: bool = False,
    force: bool = False,
):
    """
    Backfill any historical season(s) of Statcast into raw_statcast.

    The default `backfill-current-season-statcast` endpoint only handles the
    current year. Use this endpoint to load 2023, 2024, etc. by passing a
    comma-separated `seasons` query parameter (e.g. `seasons=2023,2024,2025`).

    `rebuild_derived` defaults to False here because callers usually want to
    sequence multiple seasons and only rebuild once at the end.
    """
    raw_seasons = (seasons or "").strip()
    if not raw_seasons:
        raise HTTPException(status_code=400, detail="seasons query parameter is required.")

    parsed_seasons: list[int] = []
    for token in raw_seasons.split(","):
        token = token.strip()
        if not token:
            continue
        try:
            year = int(token)
        except ValueError:
            raise HTTPException(status_code=400, detail=f"Invalid season: {token!r}")
        if year < 2008 or year > 2100:
            raise HTTPException(status_code=400, detail=f"Season {year} out of plausible range.")
        parsed_seasons.append(year)
    if not parsed_seasons:
        raise HTTPException(status_code=400, detail="No valid seasons parsed.")

    if sleep_seconds <= 0:
        raise HTTPException(status_code=400, detail="sleep_seconds must be greater than zero.")

    canonical_seasons = ",".join(str(year) for year in sorted(set(parsed_seasons)))
    extra_args = [
        "--seasons",
        canonical_seasons,
        "--sleep-seconds",
        str(sleep_seconds),
    ]

    if max_dates is not None:
        if max_dates <= 0:
            raise HTTPException(status_code=400, detail="max_dates must be greater than zero.")
        extra_args.extend(["--max-dates", str(max_dates)])

    if force:
        extra_args.append("--force")
    if rebuild_derived:
        extra_args.append("--rebuild-derived")
    if retrain_model:
        extra_args.append("--retrain-model")

    job = start_pipeline_job(
        f"Backfill Statcast seasons {canonical_seasons}",
        "scripts/backfill_statcast_history.py",
        extra_args,
        {
            "seasons": canonical_seasons,
            "max_dates": max_dates,
            "sleep_seconds": sleep_seconds,
            "rebuild_derived": rebuild_derived,
            "retrain_model": retrain_model,
            "force": force,
        },
    )

    return {
        "status": "started",
        "seasons": canonical_seasons,
        "job": job,
    }


UPLOAD_MODEL_KIND_PATHS = {
    "production": "models/batter_hit_combined_matchup_logistic_regression.joblib",
    "lineup_bucket": "models/batter_hit_lineup_bucket_specialists.joblib",
}


@app.post("/api/pipeline/upload-model")
async def upload_model(
    kind: str = Form(...),
    file: UploadFile = File(...),
):
    """
    Accept a trained joblib bundle from a Mac-side training run and install it
    as Railway's production artifact. Writes to models/<filename>.joblib AND
    persists into dashboard_binary_artifacts so it survives redeploys.

    `kind` must be one of: production, lineup_bucket.

    Predict scripts read the local joblib on every run, so the new model
    takes effect on the next pipeline tick — no app restart required.
    """
    if kind not in UPLOAD_MODEL_KIND_PATHS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid kind {kind!r}. Must be one of {list(UPLOAD_MODEL_KIND_PATHS)}.",
        )

    relative_path = UPLOAD_MODEL_KIND_PATHS[kind]
    target_path = PROJECT_ROOT / relative_path

    # Read upload bytes
    body = await file.read()
    if not body:
        raise HTTPException(status_code=400, detail="Empty file body.")

    # Sanity check: try to load with joblib, confirm bundle has expected keys
    import io
    import joblib  # local import — joblib is in requirements.txt

    try:
        bundle = joblib.load(io.BytesIO(body))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"Could not load joblib bundle: {exc}")

    if not isinstance(bundle, dict):
        raise HTTPException(status_code=400, detail="Uploaded artifact is not a dict bundle.")

    expected_keys = (
        {"feature_columns", "target_column", "metadata"}
        if kind == "production"
        else {"global_model", "bucket_models", "feature_columns", "metadata"}
    )
    missing = expected_keys - set(bundle.keys())
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"Bundle missing required keys: {sorted(missing)}",
        )

    metadata = bundle.get("metadata") or {}

    # Persist to disk first (predict scripts read this directly)
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_bytes(body)

    # Persist to dashboard_binary_artifacts so it survives redeploys.
    # Import lazily so a Postgres outage doesn't block the disk write.
    persist_result: dict[str, Any] = {"persist_status": "skipped"}
    try:
        from backend.model_artifacts import (
            persist_lineup_bucket_model_artifact,
            persist_production_model_artifact,
        )

        if kind == "production":
            persist_result = persist_production_model_artifact(target_path) or {}
        else:
            persist_result = persist_lineup_bucket_model_artifact(target_path) or {}
    except Exception as exc:  # noqa: BLE001
        persist_result = {"persist_status": "failed", "error": str(exc)}

    return {
        "status": "uploaded",
        "kind": kind,
        "path": str(target_path.relative_to(PROJECT_ROOT)),
        "size_bytes": len(body),
        "metadata": {
            "model_family": metadata.get("model_family"),
            "calibration_method": metadata.get("calibration_method"),
            "training_row_count": metadata.get("training_row_count"),
            "training_max_game_date": metadata.get("training_max_game_date"),
            "holdout_brier_score": metadata.get("holdout_brier_score"),
            "holdout_accuracy": metadata.get("holdout_accuracy"),
            "trained_at_utc": metadata.get("trained_at_utc"),
        },
        "persist_to_binary_artifacts": persist_result,
    }


@app.post("/api/pipeline/trim-raw-statcast")
def trim_raw_statcast(keep_from: str = "2024-01-01", dry_run: bool = False):
    """
    Drop rebuildable derived tables, delete raw_statcast rows older than
    keep_from (ISO date), then VACUUM. Used to recover disk after a
    multi-season backfill that exceeds the Postgres storage limit.
    """
    extra_args = ["--keep-from", keep_from]
    if dry_run:
        extra_args.append("--dry-run")
    job = start_pipeline_job(
        f"Trim raw_statcast (keep_from={keep_from}{', dry-run' if dry_run else ''})",
        "scripts/trim_raw_statcast.py",
        extra_args,
        {"keep_from": keep_from, "dry_run": dry_run},
    )
    return {
        "status": "started",
        "keep_from": keep_from,
        "dry_run": dry_run,
        "job": job,
    }


@app.post("/api/pipeline/run-migrations")
def run_migrations():
    job = start_pipeline_job(
        "Run database maintenance",
        "scripts/migrate_database.py",
    )

    return {
        "status": "started",
        "job": job,
    }


@app.post("/api/pipeline/create-backup")
def create_backup():
    job = start_pipeline_job(
        "Create backup",
        "scripts/backup_dashboard_state.py",
    )

    return {
        "status": "started",
        "job": job,
    }


@app.post("/api/pipeline/sync-reports")
def sync_reports():
    job = start_pipeline_job(
        "Sync reports",
        "scripts/sync_dashboard_artifacts.py",
        [],
        {"include_user_state": False},
    )

    return {
        "status": "started",
        "job": job,
    }


@app.get("/api/pipeline/jobs")
def pipeline_jobs():
    return {
        "jobs": list_pipeline_jobs()[:10],
    }


@app.get("/api/pipeline/jobs/{job_id}")
def pipeline_job(job_id: str):
    job = get_pipeline_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Pipeline job not found")
    return job


@app.post("/api/bankroll/sync-from-bets")
def sync_bankroll_from_bets(request: Request = None):
    username = current_username(request)
    settings = read_bankroll_settings(username)
    bet_log_df = read_bet_log(username)
    summary = summarize_bet_log(bet_log_df)
    settings["current_bankroll"] = float(settings["starting_bankroll"]) + float(summary["settled_profit_loss"])
    save_bankroll_settings(settings, username)
    return {"status": "synced", "settings": settings, "bet_summary": summary}


@app.get("/api/reports/{report_name}")
def report_markdown(report_name: str):
    allowed_reports = {
        "recommended-picks": LATEST_FILES["recommended_picks_md"],
        "daily-card": LATEST_FILES["daily_card_md"],
        "sgo-quality": LATEST_FILES["sgo_quality_md"],
        "evaluation-summary": LATEST_FILES["evaluation_summary_md"],
        "evaluation-history": LATEST_FILES["evaluation_history_md"],
        "calibration": LATEST_FILES["calibration_md"],
        "model-quality": LATEST_FILES["model_quality_md"],
        "model-granular-audit": LATEST_FILES["model_granular_audit_md"],
        "model-candidate-check": LATEST_FILES["model_candidate_check_md"],
        "model-candidate-strategy": LATEST_FILES["model_candidate_strategy_backtest_md"],
        "shadow-candidate-training": LATEST_FILES["shadow_candidate_training_md"],
        "shadow-candidate-picks": LATEST_FILES["shadow_candidate_pick_comparison_md"],
        "shadow-daily-monitor": LATEST_FILES["shadow_candidate_daily_monitor_md"],
        "feature-backtest": LATEST_FILES["feature_group_backtest_md"],
        "model-market-blend": LATEST_FILES["model_market_blend_backtest_md"],
        "historical-sgo-model-market": LATEST_FILES["historical_sgo_model_market_backtest_md"],
        "historical-betting-strategies": LATEST_FILES["historical_betting_strategy_optimizer_md"],
        "segment-calibration": LATEST_FILES["historical_segment_calibration_md"],
        "high-confidence-calibration": LATEST_FILES["high_confidence_calibration_md"],
        "threshold-tuning": LATEST_FILES["recommendation_threshold_tuning_md"],
        "walk-forward-strategy": LATEST_FILES["walk_forward_strategy_backtest_md"],
        "portfolio-rule-tuning": LATEST_FILES["portfolio_rule_tuning_md"],
        "odds-quality-timing": LATEST_FILES["odds_quality_timing_audit_md"],
        "weekly-model-retrain": LATEST_FILES["weekly_model_retrain_md"],
        "pa-adjusted-model": LATEST_FILES["pa_adjusted_model_backtest_md"],
        "model-family-comparison": LATEST_FILES["model_family_comparison_md"],
        "lineup-bucket-models": LATEST_FILES["lineup_bucket_model_comparison_md"],
        "feature-audit": LATEST_FILES["feature_audit_md"],
        "closing-line-value": LATEST_FILES["closing_line_value_md"],
        "loss-attribution": LATEST_FILES["loss_attribution_md"],
        "segmented-clv": LATEST_FILES["segmented_clv_audit_md"],
        "dynamic-gates": LATEST_FILES["dynamic_recommendation_gates_md"],
        "artifact-validation": LATEST_FILES["artifact_validation_md"],
        "stats-audit": LATEST_FILES["stats_audit_md"],
    }
    if report_name not in allowed_reports:
        raise HTTPException(status_code=404, detail="Unknown report")

    markdown = read_markdown(allowed_reports[report_name])
    if not str(markdown or "").strip():
        command = REPORT_REFRESH_COMMANDS.get(report_name)
        fallback_lines = [
            "# Report Not Generated Yet",
            "",
            "This report slot exists in the app, but no generated markdown artifact is available yet.",
        ]
        if command:
            fallback_lines.extend(
                [
                    "",
                    "Generate it from the project root with:",
                    "",
                    f"```bash\n{command}\n.venv/bin/python scripts/sync_dashboard_artifacts.py\n```",
                    "",
                    "If you generated it locally and need it visible in the hosted app, sync reports to Railway with:",
                    "",
                    "```bash\nRAILWAY_DATABASE_URL=\"...\" .venv/bin/python scripts/sync_reports_to_hosted.py\n```",
                ]
            )
        markdown = "\n".join(fallback_lines)

    return {"name": report_name, "markdown": markdown}


@app.get("/api/overview")
def overview(request: Request = None):
    username = current_username(request)
    settings = read_bankroll_settings(username)
    preferences = read_dashboard_preferences(username)
    edge_df = filter_to_game_date(read_csv(LATEST_FILES["edge_report_csv"]))
    picks_df = build_strategy_recommendation_rows(edge_df, preferences)
    if len(picks_df) == 0 and len(edge_df) == 0:
        picks_df = filter_to_game_date(read_csv(LATEST_FILES["recommended_picks_csv"]))
    picks_df = ensure_pick_strategy_mode(picks_df, preferences)
    picks_df = add_bet_sizing(picks_df, settings)
    calibration_df = read_csv(LATEST_FILES["calibration_history_csv"])
    coverage_df = read_lineup_coverage_for_game_date()
    predictions_df = read_prediction_rows_for_coverage_dates(coverage_df)
    bet_log_df = read_bet_log(username)

    calibration_summary = None
    if len(calibration_df) > 0 and "summary_type" in calibration_df.columns and "section" in calibration_df.columns:
        filtered_df = calibration_df[
            (calibration_df["summary_type"] == "overall")
            & (calibration_df["section"] == "unique_best_price_rows")
        ].copy()
        if len(filtered_df) > 0:
            calibration_summary = sanitize_for_json(filtered_df.iloc[0].where(pd.notnull(filtered_df.iloc[0]), None).to_dict())

    payload = {
        "recommended_picks_count": int(len(picks_df)),
        "max_edge_pct": sanitize_for_json(clean_value(picks_df["model_edge_pct"].max())) if len(picks_df) and "model_edge_pct" in picks_df.columns else None,
        "avg_edge_pct": sanitize_for_json(clean_value(picks_df["model_edge_pct"].mean())) if len(picks_df) and "model_edge_pct" in picks_df.columns else None,
        "top_picks": dataframe_to_records(picks_df.sort_values("model_edge_pct", ascending=False).head(6)) if len(picks_df) else [],
        "games_summary": safe_games_summary(edge_df, picks_df, coverage_df, preferences, predictions_df),
        "bet_summary": summarize_bet_log(bet_log_df),
        "bankroll": build_bankroll_payload(username),
        "calibration_summary": calibration_summary,
    }
    return sanitize_for_json(payload)


def clear_pipeline_status_cache() -> None:
    global _pipeline_status_cache

    with _pipeline_status_cache_lock:
        _pipeline_status_cache = None


def build_pipeline_status_payload() -> dict[str, Any]:
    result = subprocess.run(
        [str(PROJECT_VENV_PYTHON), "scripts/check_daily_pipeline_status.py"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )
    return {
        "returncode": result.returncode,
        "healthy": result.returncode == 0 and "Status: healthy" in result.stdout,
        "stdout": result.stdout,
        "stderr": result.stderr,
        "checked_at_utc": format_utc_datetime(datetime.now(timezone.utc)),
    }


def get_pipeline_status_payload(force: bool = False) -> dict[str, Any]:
    global _pipeline_status_cache

    now = time.monotonic()
    with _pipeline_status_cache_lock:
        if (
            not force
            and _pipeline_status_cache is not None
            and now - _pipeline_status_cache[0] <= PIPELINE_STATUS_CACHE_TTL_SECONDS
        ):
            return _pipeline_status_cache[1].copy()

    payload = build_pipeline_status_payload()
    with _pipeline_status_cache_lock:
        _pipeline_status_cache = (now, payload.copy())
    return payload


@app.get("/api/pipeline/status")
def pipeline_status(force: bool = False):
    return get_pipeline_status_payload(force=force)


if (FRONTEND_DIST_PATH / "assets").exists():
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_DIST_PATH / "assets"),
        name="assets",
    )


@app.get("/")
def serve_frontend_index():
    index_path = FRONTEND_DIST_PATH / "index.html"

    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend build not found")

    return FileResponse(index_path, headers=REVALIDATE_FILE_HEADERS)


@app.get("/favicon.svg")
def serve_favicon():
    favicon_path = FRONTEND_DIST_PATH / "favicon.svg"

    if not favicon_path.exists():
        raise HTTPException(status_code=404, detail="Favicon not found")

    return FileResponse(
        favicon_path,
        media_type="image/svg+xml",
        headers=REVALIDATE_FILE_HEADERS,
    )


@app.get("/mlb-logo.svg")
def serve_mlb_logo():
    logo_path = FRONTEND_DIST_PATH / "mlb-logo.svg"

    if not logo_path.exists():
        raise HTTPException(status_code=404, detail="MLB logo not found")

    return FileResponse(
        logo_path,
        media_type="image/svg+xml",
        headers=REVALIDATE_FILE_HEADERS,
    )


@app.get("/manifest.webmanifest")
def serve_manifest():
    manifest_path = FRONTEND_DIST_PATH / "manifest.webmanifest"

    if not manifest_path.exists():
        raise HTTPException(status_code=404, detail="Manifest not found")

    return FileResponse(
        manifest_path,
        media_type="application/manifest+json",
        headers=REVALIDATE_FILE_HEADERS,
    )


@app.get("/sw.js")
def serve_service_worker():
    service_worker_path = FRONTEND_DIST_PATH / "sw.js"

    if not service_worker_path.exists():
        raise HTTPException(status_code=404, detail="Service worker not found")

    return FileResponse(
        service_worker_path,
        media_type="application/javascript",
        headers=REVALIDATE_FILE_HEADERS,
    )


@app.get("/{full_path:path}")
def serve_frontend_route(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API route not found")

    index_path = FRONTEND_DIST_PATH / "index.html"

    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend build not found")

    return FileResponse(index_path, headers=REVALIDATE_FILE_HEADERS)
