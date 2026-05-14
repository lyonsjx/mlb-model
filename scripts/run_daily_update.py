from datetime import date, timedelta
from pathlib import Path
import json
import subprocess
import sys

import pandas as pd


project_root = Path(__file__).resolve().parents[1]
config_path = project_root / "config"
data_path = project_root / "data"

REQUIRED_DAILY_SCRIPTS = [
    "scripts/create_import_logs_table.py",
    "scripts/import_statcast_yesterday.py",
    "scripts/rebuild_derived_tables.py",
]


def optional_report_steps():
    return [
        (
            "Updating batter hit evaluation history",
            ["scripts/summarize_batter_hit_evaluation_history.py"],
        ),
        (
            "Updating batter hit calibration report",
            ["scripts/create_batter_hit_calibration_report.py"],
        ),
        (
            "Updating high-confidence calibration report",
            ["scripts/create_high_confidence_calibration_report.py"],
        ),
        (
            "Updating recommendation threshold tuning",
            ["scripts/tune_recommendation_thresholds.py"],
        ),
        (
            "Updating dynamic recommendation gates",
            ["scripts/tune_dynamic_recommendation_gates.py"],
        ),
        (
            "Updating model quality audit",
            ["scripts/create_model_quality_audit.py"],
        ),
        (
            "Updating loss attribution report",
            ["scripts/create_loss_attribution_report.py"],
        ),
        (
            "Updating segmented closing-line value audit",
            ["scripts/create_segmented_clv_audit.py"],
        ),
        (
            "Updating batter hit feature group backtest",
            ["scripts/backtest_batter_hit_feature_groups.py"],
        ),
        (
            "Updating model vs market blend backtest",
            ["scripts/backtest_model_market_blends.py", "--include-live-odds"],
        ),
        (
            "Updating odds quality timing audit",
            ["scripts/create_odds_quality_timing_report.py"],
        ),
        (
            "Updating database storage report",
            ["scripts/create_db_storage_report.py"],
        ),
        (
            "Validating dashboard artifacts",
            ["scripts/validate_dashboard_artifacts.py"],
        ),
        (
            "Auditing dashboard stat sources",
            ["scripts/create_dashboard_stats_audit.py"],
        ),
    ]


def python_command(script_args):
    return [sys.executable, str(project_root / script_args[0]), *script_args[1:]]


def sync_bankroll_from_settled_bets():
    """
    Updates current bankroll from starting bankroll plus settled bet P/L.
    """
    settings_path = config_path / "bankroll_settings.json"
    bet_log_path = data_path / "bet_log.csv"

    if not settings_path.exists():
        print(f"Skipping bankroll sync. Settings file not found: {settings_path}")
        return

    if not bet_log_path.exists():
        print(f"Skipping bankroll sync. Bet log not found: {bet_log_path}")
        return

    settings = json.loads(settings_path.read_text())
    bet_log_df = pd.read_csv(bet_log_path)

    if len(bet_log_df) == 0 or "status" not in bet_log_df.columns or "profit_loss_dollars" not in bet_log_df.columns:
        settled_profit_loss = 0.0
    else:
        settled_df = bet_log_df[bet_log_df["status"] == "Settled"].copy()
        settled_profit_loss = float(pd.to_numeric(settled_df["profit_loss_dollars"], errors="coerce").fillna(0).sum())

    settings["current_bankroll"] = round(float(settings.get("starting_bankroll", 0)) + settled_profit_loss, 2)
    settings_path.write_text(json.dumps(settings, indent=2) + "\n")
    print(f"Synced current bankroll to ${settings['current_bankroll']:.2f} from settled bet P/L.")


def run_optional_step(step_name, command):
    """
    Runs a non-critical daily maintenance step and continues on fresh-deploy gaps.
    """
    print("=" * 80)
    print(step_name)
    print("=" * 80)

    result = subprocess.run(
        command,
        cwd=project_root,
        text=True,
        capture_output=True,
    )

    if result.stdout:
        print(result.stdout)

    if result.returncode == 0:
        return

    if result.stderr:
        print(result.stderr)

    print(f"Skipping optional step after exit code {result.returncode}: {step_name}")


def run_required_script(script_path):
    print("=" * 80)
    print(f"Running {script_path}")
    print("=" * 80)

    subprocess.run(
        python_command([script_path]),
        cwd=project_root,
        check=True,
    )


def main():
    yesterday = (date.today() - timedelta(days=1)).strftime("%Y-%m-%d")
    yesterday_edge_report = project_root / "reports" / f"batter_hit_predictions_with_odds_{yesterday}.csv"

    for script_path in REQUIRED_DAILY_SCRIPTS:
        run_required_script(script_path)

    print("=" * 80)
    print(f"Evaluating yesterday's batter hit predictions: {yesterday}")
    print("=" * 80)

    if yesterday_edge_report.exists():
        run_optional_step(
            f"Evaluating yesterday's batter hit predictions: {yesterday}",
            python_command([
                "scripts/evaluate_batter_hit_predictions.py",
                "--date",
                yesterday,
            ]),
        )
    else:
        print(f"Skipping evaluation. Odds edge report not found: {yesterday_edge_report}")

    print("=" * 80)
    print("Settling dashboard user bet logs")
    print("=" * 80)

    subprocess.run(
        python_command(["scripts/settle_dashboard_user_bet_logs.py"]),
        cwd=project_root,
        check=True,
    )

    for step_name, script_args in optional_report_steps():
        run_optional_step(step_name, python_command(script_args))

    print("=" * 80)
    print("Daily update finished successfully.")
    print("=" * 80)

    run_optional_step(
        "Persisting dashboard artifacts to Postgres",
        python_command(["scripts/sync_dashboard_artifacts.py"]),
    )


if __name__ == "__main__":
    main()
