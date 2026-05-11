from pathlib import Path
import argparse
import csv
from io import StringIO
import sys


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.dashboard_store import read_artifact_text, upsert_artifact_file
from backend.model_artifacts import (
    LINEUP_BUCKET_MODEL_PATH,
    PRODUCTION_MODEL_PATH,
    persist_lineup_bucket_model_artifact,
    persist_production_model_artifact,
)
from backend.project_paths import CONFIG_PATH, DATA_PATH, LOGS_PATH, REPORTS_PATH
from scripts.artifact_contracts import ARTIFACT_CONTRACTS


ARTIFACTS = [
    ("recommended_picks_csv", "csv", REPORTS_PATH / "latest_recommended_batter_hit_picks.csv"),
    ("recommended_picks_md", "markdown", REPORTS_PATH / "latest_recommended_batter_hit_picks.md"),
    ("daily_card_md", "markdown", REPORTS_PATH / "latest_daily_batter_hit_card.md"),
    ("sgo_quality_md", "markdown", REPORTS_PATH / "latest_sgo_odds_quality.md"),
    ("edge_report_csv", "csv", REPORTS_PATH / "latest_batter_hit_predictions_with_odds.csv"),
    ("evaluation_summary_md", "markdown", REPORTS_PATH / "latest_batter_hit_prediction_results_summary.md"),
    ("evaluation_results_csv", "csv", REPORTS_PATH / "latest_batter_hit_prediction_results.csv"),
    ("evaluation_history_csv", "csv", REPORTS_PATH / "latest_batter_hit_evaluation_history.csv"),
    ("evaluation_history_md", "markdown", REPORTS_PATH / "latest_batter_hit_evaluation_history_summary.md"),
    ("calibration_md", "markdown", REPORTS_PATH / "latest_batter_hit_calibration_report.md"),
    ("calibration_history_csv", "csv", REPORTS_PATH / "batter_hit_calibration_history.csv"),
    ("model_quality_md", "markdown", REPORTS_PATH / "latest_model_quality_audit.md"),
    ("model_quality_summary_csv", "csv", REPORTS_PATH / "model_quality_audit_summary.csv"),
    ("model_granular_audit_md", "markdown", REPORTS_PATH / "latest_model_granular_audit.md"),
    ("model_candidate_check_md", "markdown", REPORTS_PATH / "latest_batter_hit_model_candidate_check.md"),
    ("model_candidate_strategy_backtest_md", "markdown", REPORTS_PATH / "latest_model_candidate_strategy_backtest.md"),
    ("shadow_candidate_training_md", "markdown", REPORTS_PATH / "latest_shadow_candidate_model_training.md"),
    ("shadow_candidate_pick_comparison_md", "markdown", REPORTS_PATH / "latest_shadow_candidate_pick_comparison.md"),
    ("shadow_candidate_recommended_picks_csv", "csv", REPORTS_PATH / "latest_shadow_candidate_recommended_batter_hit_picks.csv"),
    ("shadow_candidate_daily_monitor_md", "markdown", REPORTS_PATH / "latest_shadow_candidate_daily_monitor.md"),
    ("shadow_candidate_daily_monitor_csv", "csv", REPORTS_PATH / "shadow_candidate_daily_monitor.csv"),
    ("shadow_candidate_daily_monitor_summary_csv", "csv", REPORTS_PATH / "shadow_candidate_daily_monitor_summary.csv"),
    ("feature_group_backtest_md", "markdown", REPORTS_PATH / "latest_batter_hit_feature_group_backtest.md"),
    ("feature_group_backtest_csv", "csv", REPORTS_PATH / "batter_hit_feature_group_backtest.csv"),
    ("model_market_blend_backtest_md", "markdown", REPORTS_PATH / "latest_model_market_blend_backtest.md"),
    ("model_market_blend_backtest_csv", "csv", REPORTS_PATH / "model_market_blend_backtest.csv"),
    ("historical_sgo_model_market_backtest_md", "markdown", REPORTS_PATH / "latest_historical_sgo_model_market_backtest.md"),
    ("historical_sgo_model_market_backtest_csv", "csv", REPORTS_PATH / "historical_sgo_model_market_backtest.csv"),
    ("historical_betting_strategy_optimizer_md", "markdown", REPORTS_PATH / "latest_historical_betting_strategy_optimizer.md"),
    ("historical_betting_strategy_optimizer_csv", "csv", REPORTS_PATH / "historical_betting_strategy_optimizer.csv"),
    ("historical_segment_calibration_md", "markdown", REPORTS_PATH / "latest_historical_segment_calibration.md"),
    ("historical_segment_calibration_csv", "csv", REPORTS_PATH / "historical_segment_calibration.csv"),
    ("high_confidence_calibration_md", "markdown", REPORTS_PATH / "latest_high_confidence_calibration.md"),
    ("high_confidence_calibration_csv", "csv", REPORTS_PATH / "high_confidence_calibration.csv"),
    ("recommendation_threshold_tuning_md", "markdown", REPORTS_PATH / "latest_recommendation_threshold_tuning.md"),
    ("recommendation_threshold_tuning_csv", "csv", REPORTS_PATH / "recommendation_threshold_tuning.csv"),
    ("walk_forward_strategy_backtest_md", "markdown", REPORTS_PATH / "latest_walk_forward_strategy_backtest.md"),
    ("portfolio_rule_tuning_md", "markdown", REPORTS_PATH / "latest_portfolio_rule_tuning.md"),
    ("portfolio_rule_tuning_csv", "csv", REPORTS_PATH / "portfolio_rule_tuning.csv"),
    ("portfolio_rule_recommendation_json", "json", REPORTS_PATH / "latest_portfolio_rule_recommendation.json"),
    ("odds_quality_timing_audit_md", "markdown", REPORTS_PATH / "latest_odds_quality_timing_audit.md"),
    ("odds_quality_timing_audit_csv", "csv", REPORTS_PATH / "odds_quality_timing_audit.csv"),
    ("weekly_model_retrain_md", "markdown", REPORTS_PATH / "latest_weekly_model_retrain.md"),
    ("weekly_model_retrain_history_csv", "csv", REPORTS_PATH / "weekly_model_retrain_history.csv"),
    ("pa_adjusted_model_backtest_md", "markdown", REPORTS_PATH / "latest_plate_appearance_adjusted_model_backtest.md"),
    ("pa_adjusted_model_backtest_csv", "csv", REPORTS_PATH / "plate_appearance_adjusted_model_backtest.csv"),
    ("model_family_comparison_md", "markdown", REPORTS_PATH / "latest_batter_hit_model_family_comparison.md"),
    ("model_family_comparison_csv", "csv", REPORTS_PATH / "batter_hit_model_family_comparison.csv"),
    ("lineup_bucket_model_comparison_md", "markdown", REPORTS_PATH / "latest_lineup_bucket_model_comparison.md"),
    ("lineup_bucket_model_comparison_csv", "csv", REPORTS_PATH / "lineup_bucket_model_comparison.csv"),
    ("feature_audit_md", "markdown", REPORTS_PATH / "latest_batter_hit_feature_audit.md"),
    ("feature_audit_csv", "csv", REPORTS_PATH / "batter_hit_feature_audit.csv"),
    ("closing_line_value_md", "markdown", REPORTS_PATH / "latest_closing_line_value.md"),
    ("closing_line_value_csv", "csv", REPORTS_PATH / "closing_line_value.csv"),
    ("loss_attribution_md", "markdown", REPORTS_PATH / "latest_loss_attribution.md"),
    ("loss_attribution_daily_csv", "csv", REPORTS_PATH / "loss_attribution_daily.csv"),
    ("loss_attribution_segments_csv", "csv", REPORTS_PATH / "loss_attribution_segments.csv"),
    ("segmented_clv_audit_md", "markdown", REPORTS_PATH / "latest_segmented_clv_audit.md"),
    ("segmented_clv_audit_rows_csv", "csv", REPORTS_PATH / "segmented_clv_audit_rows.csv"),
    ("segmented_clv_audit_summary_csv", "csv", REPORTS_PATH / "segmented_clv_audit_summary.csv"),
    ("dynamic_recommendation_gates_md", "markdown", REPORTS_PATH / "latest_dynamic_recommendation_gates.md"),
    ("dynamic_recommendation_gates_csv", "csv", REPORTS_PATH / "dynamic_recommendation_gates.csv"),
    ("artifact_validation_md", "markdown", REPORTS_PATH / "latest_artifact_validation.md"),
    ("artifact_validation_csv", "csv", REPORTS_PATH / "latest_artifact_validation.csv"),
    ("stats_audit_md", "markdown", REPORTS_PATH / "latest_dashboard_stats_audit.md"),
    ("stats_audit_csv", "csv", REPORTS_PATH / "latest_dashboard_stats_audit.csv"),
    ("lineup_coverage_csv", "csv", REPORTS_PATH / "latest_lineup_coverage.csv"),
    ("lineup_coverage_md", "markdown", REPORTS_PATH / "latest_lineup_coverage.md"),
    ("run_if_ready_log_csv", "csv", LOGS_PATH / "run_if_ready_log.csv"),
]

REQUIRED_ARTIFACT_KEYS = {
    "recommended_picks_csv",
    "recommended_picks_md",
    "daily_card_md",
    "sgo_quality_md",
    "edge_report_csv",
    "lineup_coverage_csv",
    "lineup_coverage_md",
}

MUTABLE_USER_STATE_ARTIFACTS = [
    ("bet_log_csv", "csv", DATA_PATH / "bet_log.csv"),
    ("bankroll_settings_json", "json", CONFIG_PATH / "bankroll_settings.json"),
]

PRESERVE_ON_EMPTY_CSV_ARTIFACT_KEYS = {
    "recommended_picks_csv": REPORTS_PATH / "latest_recommended_batter_hit_picks.csv",
    "edge_report_csv": REPORTS_PATH / "latest_batter_hit_predictions_with_odds.csv",
}
PRESERVE_WITH_RECOMMENDED_CSV_ARTIFACT_KEYS = {"recommended_picks_md"}
RECOMMENDED_PICK_CSV_ARTIFACT_KEY = "recommended_picks_csv"
RECOMMENDED_PICK_CSV_PATH = REPORTS_PATH / "latest_recommended_batter_hit_picks.csv"


def is_required_artifact(artifact_key):
    return artifact_key in REQUIRED_ARTIFACT_KEYS


def csv_data_row_count(content_text):
    if not content_text:
        return 0

    reader = csv.reader(StringIO(content_text))
    try:
        next(reader)
    except StopIteration:
        return 0

    return sum(1 for row in reader if any(str(cell).strip() for cell in row))


def local_csv_data_row_count(path):
    path = Path(path)
    if not path.exists():
        return 0
    return csv_data_row_count(path.read_text(encoding="utf-8"))


def stored_csv_data_row_count(artifact_key):
    try:
        return csv_data_row_count(read_artifact_text(artifact_key))
    except Exception:
        return 0


def artifact_contract_for_path(path):
    path = Path(path)
    for contract in ARTIFACT_CONTRACTS:
        if Path(contract.path) == path:
            return contract
    return None


def csv_header_columns(content_text):
    if not content_text:
        return []

    reader = csv.reader(StringIO(content_text))
    try:
        return [str(column).strip() for column in next(reader)]
    except StopIteration:
        return []


def local_csv_matches_current_contract(path):
    contract = artifact_contract_for_path(path)
    if contract is None:
        return True

    path = Path(path)
    if not path.exists():
        return False

    header_columns = set(csv_header_columns(path.read_text(encoding="utf-8")))
    missing_columns = [column for column in contract.required_columns if column not in header_columns]
    if missing_columns:
        print(
            "Local dashboard artifact does not match the current schema; "
            f"not saving {path.name}. Missing columns: {', '.join(missing_columns)}"
        )
        return False

    return True


def stored_csv_matches_current_contract(artifact_key, path):
    contract = artifact_contract_for_path(path)
    if contract is None:
        return True

    try:
        content_text = read_artifact_text(artifact_key)
    except Exception:
        return False

    header_columns = set(csv_header_columns(content_text))
    missing_columns = [column for column in contract.required_columns if column not in header_columns]
    if missing_columns:
        print(
            "Stored dashboard artifact does not match the current schema; "
            f"replacing {artifact_key}. Missing columns: {', '.join(missing_columns)}"
        )
        return False

    return True


def should_preserve_existing_artifact(artifact_key):
    if artifact_key in PRESERVE_ON_EMPTY_CSV_ARTIFACT_KEYS:
        artifact_path = PRESERVE_ON_EMPTY_CSV_ARTIFACT_KEYS[artifact_key]
        local_rows = local_csv_data_row_count(artifact_path)
        if local_rows > 0:
            return (
                not local_csv_matches_current_contract(artifact_path)
                and stored_csv_data_row_count(artifact_key) > 0
                and stored_csv_matches_current_contract(artifact_key, artifact_path)
            )

        return (
            stored_csv_data_row_count(artifact_key) > 0
            and stored_csv_matches_current_contract(artifact_key, artifact_path)
        )

    if artifact_key not in PRESERVE_WITH_RECOMMENDED_CSV_ARTIFACT_KEYS:
        return False

    local_rows = local_csv_data_row_count(RECOMMENDED_PICK_CSV_PATH)
    if local_rows > 0:
        return False

    return (
        stored_csv_data_row_count(RECOMMENDED_PICK_CSV_ARTIFACT_KEY) > 0
        and stored_csv_matches_current_contract(RECOMMENDED_PICK_CSV_ARTIFACT_KEY, RECOMMENDED_PICK_CSV_PATH)
    )


def format_optional_artifact_summary(artifact_keys):
    if not artifact_keys:
        return ""

    preview_limit = 8
    preview = ", ".join(artifact_keys[:preview_limit])
    remaining_count = len(artifact_keys) - preview_limit
    if remaining_count > 0:
        preview = f"{preview}, and {remaining_count} more"

    return f"Optional artifacts unavailable for this run: {len(artifact_keys)} ({preview})."


def sync_dashboard_artifacts(include_user_state=False):
    """
    Persists generated dashboard files into Postgres for cloud durability.

    Bet logs and bankroll settings are live user state, not generated reports.
    They are intentionally skipped by default so report generation cannot
    overwrite artifact-backed user data with stale local files.
    """
    saved_count = 0
    preserved_count = 0
    required_missing = []
    optional_unavailable = []
    artifacts = [*ARTIFACTS]

    if include_user_state:
        artifacts.extend(MUTABLE_USER_STATE_ARTIFACTS)
    else:
        skipped_keys = ", ".join(artifact_key for artifact_key, _, _ in MUTABLE_USER_STATE_ARTIFACTS)
        print(f"Skipped mutable user state artifacts: {skipped_keys}")

    for artifact_key, artifact_type, path in artifacts:
        if should_preserve_existing_artifact(artifact_key):
            preserved_count += 1
            print(
                "Preserved existing dashboard artifact. "
                f"Local latest CSV is empty or invalid: {artifact_key}"
            )
            continue

        if artifact_type == "csv" and path.exists() and not local_csv_matches_current_contract(path):
            if is_required_artifact(artifact_key):
                required_missing.append(artifact_key)
            else:
                optional_unavailable.append(artifact_key)
            print(f"Skipped invalid local CSV artifact: {artifact_key}")
            continue

        if upsert_artifact_file(artifact_key, artifact_type, path):
            saved_count += 1
            print(f"Saved {artifact_key}: {path}")
        elif is_required_artifact(artifact_key):
            required_missing.append(artifact_key)
            print(f"Missing required {artifact_key}: {path}")
        else:
            optional_unavailable.append(artifact_key)

    if PRODUCTION_MODEL_PATH.exists():
        artifact_result = persist_production_model_artifact(PRODUCTION_MODEL_PATH)
        saved_count += 1
        print(
            "Saved production_model_joblib: "
            f"{PRODUCTION_MODEL_PATH} ({artifact_result['size_bytes']} bytes)"
        )
    else:
        required_missing.append("production_model_joblib")
        print(f"Missing production_model_joblib: {PRODUCTION_MODEL_PATH}")

    if LINEUP_BUCKET_MODEL_PATH.exists():
        artifact_result = persist_lineup_bucket_model_artifact(LINEUP_BUCKET_MODEL_PATH)
        saved_count += 1
        print(
            "Saved lineup_bucket_model_joblib: "
            f"{LINEUP_BUCKET_MODEL_PATH} ({artifact_result['size_bytes']} bytes)"
        )
    else:
        optional_unavailable.append("lineup_bucket_model_joblib")

    optional_summary = format_optional_artifact_summary(optional_unavailable)
    if optional_summary:
        print(optional_summary)

    print(
        "Dashboard artifact sync complete. "
        f"Saved: {saved_count}. "
        f"Preserved: {preserved_count}. "
        f"Required missing: {len(required_missing)}. "
        f"Optional unavailable: {len(optional_unavailable)}."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--include-user-state",
        action="store_true",
        help="Also sync legacy bet log and bankroll files. Use only for intentional one-time migrations.",
    )
    args = parser.parse_args()

    sync_dashboard_artifacts(include_user_state=args.include_user_state)
