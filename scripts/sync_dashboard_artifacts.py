from pathlib import Path
import sys


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.dashboard_store import upsert_artifact_file
from backend.project_paths import CONFIG_PATH, DATA_PATH, LOGS_PATH, REPORTS_PATH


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
    ("feature_group_backtest_md", "markdown", REPORTS_PATH / "latest_batter_hit_feature_group_backtest.md"),
    ("feature_group_backtest_csv", "csv", REPORTS_PATH / "batter_hit_feature_group_backtest.csv"),
    ("model_market_blend_backtest_md", "markdown", REPORTS_PATH / "latest_model_market_blend_backtest.md"),
    ("model_market_blend_backtest_csv", "csv", REPORTS_PATH / "model_market_blend_backtest.csv"),
    ("historical_sgo_model_market_backtest_md", "markdown", REPORTS_PATH / "latest_historical_sgo_model_market_backtest.md"),
    ("historical_sgo_model_market_backtest_csv", "csv", REPORTS_PATH / "historical_sgo_model_market_backtest.csv"),
    ("lineup_coverage_csv", "csv", REPORTS_PATH / "latest_lineup_coverage.csv"),
    ("lineup_coverage_md", "markdown", REPORTS_PATH / "latest_lineup_coverage.md"),
    ("bet_log_csv", "csv", DATA_PATH / "bet_log.csv"),
    ("bankroll_settings_json", "json", CONFIG_PATH / "bankroll_settings.json"),
    ("run_if_ready_log_csv", "csv", LOGS_PATH / "run_if_ready_log.csv"),
]


def sync_dashboard_artifacts():
    """
    Persists generated dashboard files into Postgres for cloud durability.
    """
    saved_count = 0
    missing_count = 0

    for artifact_key, artifact_type, path in ARTIFACTS:
        if upsert_artifact_file(artifact_key, artifact_type, path):
            saved_count += 1
            print(f"Saved {artifact_key}: {path}")
        else:
            missing_count += 1
            print(f"Missing {artifact_key}: {path}")

    print(f"Dashboard artifact sync complete. Saved: {saved_count}. Missing: {missing_count}.")


if __name__ == "__main__":
    sync_dashboard_artifacts()
