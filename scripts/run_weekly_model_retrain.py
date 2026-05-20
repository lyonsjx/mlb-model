from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
import argparse
import csv
import shutil
import subprocess
import sys

import joblib
from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine
from backend.project_paths import MODELS_PATH, PROJECT_VENV_PYTHON, REPORTS_PATH


DEFAULT_MODEL_PATH = MODELS_PATH / "batter_hit_combined_matchup_logistic_regression.joblib"
LATEST_REPORT_PATH = REPORTS_PATH / "latest_weekly_model_retrain.md"
HISTORY_CSV_PATH = REPORTS_PATH / "weekly_model_retrain_history.csv"


def post_retrain_report_commands(model_family: str) -> list[tuple[str, str, list[str]]]:
    return [
        (
            "Lineup bucket model comparison",
            "scripts/compare_lineup_bucket_models.py",
            ["--model-family", model_family],
        ),
        (
            "Model-market blend backtest",
            "scripts/backtest_model_market_blends.py",
            ["--include-live-odds"],
        ),
        (
            "Portfolio rule tuning",
            "scripts/tune_portfolio_rules.py",
            [],
        ),
        (
            "Model candidate strategy backtest",
            "scripts/backtest_model_candidate_strategy.py",
            [],
        ),
        (
            "Shadow candidate daily monitor",
            "scripts/create_shadow_candidate_daily_monitor.py",
            [],
        ),
        (
            "Dynamic recommendation gates",
            "scripts/tune_dynamic_recommendation_gates.py",
            [],
        ),
        (
            "Loss attribution",
            "scripts/create_loss_attribution_report.py",
            [],
        ),
        (
            "Segmented closing line value audit",
            "scripts/create_segmented_clv_audit.py",
            [],
        ),
        (
            "Model quality audit",
            "scripts/create_model_quality_audit.py",
            [],
        ),
    ]


@dataclass
class TrainingStatus:
    total_rows: int
    first_game_date: str | None
    latest_game_date: str | None
    distinct_game_dates: int
    new_rows_since_model: int
    new_dates_since_model: int


def parse_iso_date(value: str | None) -> date:
    if value:
        return date.fromisoformat(value)
    return date.today()


def is_monday(run_date: date) -> bool:
    return run_date.weekday() == 0


def load_model_metadata(model_path: Path = DEFAULT_MODEL_PATH) -> dict:
    if not model_path.exists():
        return {}

    try:
        bundle = joblib.load(model_path)
    except Exception:
        return {}

    if not isinstance(bundle, dict):
        return {}

    metadata = bundle.get("metadata")
    return metadata if isinstance(metadata, dict) else {}


def model_training_max_date(metadata: dict) -> str | None:
    value = metadata.get("training_max_game_date")
    return str(value) if value else None


def read_training_status(last_training_date: str | None) -> TrainingStatus:
    with engine.connect() as conn:
        overall_row = conn.execute(
            text(
                """
                SELECT
                    COUNT(*) AS total_rows,
                    MIN(game_date) AS first_game_date,
                    MAX(game_date) AS latest_game_date,
                    COUNT(DISTINCT game_date) AS distinct_game_dates
                FROM batter_hit_matchup_training
                WHERE target_had_hit IS NOT NULL;
                """
            )
        ).mappings().one()

        if last_training_date:
            new_row = conn.execute(
                text(
                    """
                    SELECT
                        COUNT(*) AS new_rows_since_model,
                        COUNT(DISTINCT game_date) AS new_dates_since_model
                    FROM batter_hit_matchup_training
                    WHERE target_had_hit IS NOT NULL
                      AND game_date > :last_training_date;
                    """
                ),
                {"last_training_date": last_training_date},
            ).mappings().one()
        else:
            new_row = {
                "new_rows_since_model": overall_row["total_rows"],
                "new_dates_since_model": overall_row["distinct_game_dates"],
            }

    return TrainingStatus(
        total_rows=int(overall_row["total_rows"] or 0),
        first_game_date=str(overall_row["first_game_date"]) if overall_row["first_game_date"] else None,
        latest_game_date=str(overall_row["latest_game_date"]) if overall_row["latest_game_date"] else None,
        distinct_game_dates=int(overall_row["distinct_game_dates"] or 0),
        new_rows_since_model=int(new_row["new_rows_since_model"] or 0),
        new_dates_since_model=int(new_row["new_dates_since_model"] or 0),
    )


def should_retrain(
    run_date: date,
    force: bool,
    status: TrainingStatus,
    min_new_rows: int,
) -> tuple[bool, str]:
    if force:
        return True, "Manual force run requested."

    if not is_monday(run_date):
        return False, "Weekly retraining only runs automatically on Mondays."

    if status.new_rows_since_model < min_new_rows:
        return (
            False,
            f"Only {status.new_rows_since_model} new completed batter-game rows since the saved model.",
        )

    return True, f"{status.new_rows_since_model} new completed batter-game rows are ready."


def run_python_script(script_path: str, args: list[str] | None = None) -> subprocess.CompletedProcess[str]:
    command = [str(PROJECT_VENV_PYTHON), script_path, *(args or [])]
    print("=" * 80)
    print("Running " + " ".join(command))
    print("=" * 80)
    result = subprocess.run(
        command,
        cwd=project_root,
        capture_output=True,
        text=True,
    )

    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(result.stderr)

    if result.returncode != 0:
        raise subprocess.CalledProcessError(
            result.returncode,
            command,
            output=result.stdout,
            stderr=result.stderr,
        )

    return result


def called_process_error_message(error: subprocess.CalledProcessError) -> str:
    lines = [str(error)]
    if error.stderr:
        lines.extend(["", "stderr:", error.stderr.strip()])
    if error.output:
        lines.extend(["", "stdout:", str(error.output).strip()])
    return "\n".join(lines).strip()


def run_post_retrain_reports(
    post_report_commands: list[tuple[str, str, list[str]]],
) -> list[tuple[str, str, str]]:
    failures: list[tuple[str, str, str]] = []

    for step_name, script_path, script_args in post_report_commands:
        try:
            run_python_script(script_path, script_args)
        except subprocess.CalledProcessError as error:
            message = called_process_error_message(error)
            failures.append((step_name, script_path, message))
            print(f"WARN: post-retrain step failed (continuing): {step_name}: {error}")

    return failures


def backup_model(model_path: Path = DEFAULT_MODEL_PATH) -> Path | None:
    if not model_path.exists():
        return None

    backup_dir = MODELS_PATH / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = backup_dir / f"{model_path.stem}_{timestamp}{model_path.suffix}"
    shutil.copy2(model_path, backup_path)
    return backup_path


def restore_model_backup(backup_path: Path | None, model_path: Path = DEFAULT_MODEL_PATH) -> None:
    if backup_path and backup_path.exists():
        shutil.copy2(backup_path, model_path)


def write_report(
    *,
    run_date: date,
    status_label: str,
    reason: str,
    training_status: TrainingStatus | None,
    previous_metadata: dict,
    backup_path: Path | None,
    post_report_commands: list[tuple[str, str, list[str]]] | None = None,
    post_report_failures: list[tuple[str, str, str]] | None = None,
    error_message: str | None = None,
) -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    trained_at = datetime.now(timezone.utc).isoformat()
    previous_training_date = model_training_max_date(previous_metadata) or "Unknown"

    lines = [
        "# Weekly Model Retrain",
        "",
        f"- Status: {status_label}",
        f"- Run date: {run_date.isoformat()}",
        f"- Finished at UTC: {trained_at}",
        f"- Reason: {reason}",
        f"- Previous model trained through: {previous_training_date}",
    ]

    if training_status:
        lines.extend(
            [
                f"- Training rows available: {training_status.total_rows}",
                f"- Training date range: {training_status.first_game_date} to {training_status.latest_game_date}",
                f"- New rows since saved model: {training_status.new_rows_since_model}",
                f"- New game dates since saved model: {training_status.new_dates_since_model}",
            ]
        )

    if backup_path:
        lines.append(f"- Backup model: {backup_path}")

    if post_report_commands:
        lines.extend(["", "## Scheduled Post-Retrain Reports", ""])
        for step_name, script_path, script_args in post_report_commands:
            command = " ".join([script_path, *script_args]).strip()
            lines.append(f"- {step_name}: `{command}`")
        lines.append("- Dashboard artifact sync: `scripts/sync_dashboard_artifacts.py`")

    latest_metadata = load_model_metadata()
    if latest_metadata:
        lines.extend(
            [
                "",
                "## Current Model Metadata",
                "",
                f"- Model family: {latest_metadata.get('model_family', 'Unknown')}",
                f"- Calibration method: {latest_metadata.get('calibration_method', 'Unknown')}",
                f"- Trained through: {latest_metadata.get('training_max_game_date', 'Unknown')}",
                f"- Training rows: {latest_metadata.get('training_row_count', 'Unknown')}",
                f"- Holdout accuracy: {format_metric(latest_metadata.get('holdout_accuracy'))}",
                f"- Holdout Brier score: {format_metric(latest_metadata.get('holdout_brier_score'))}",
                f"- Holdout log loss: {format_metric(latest_metadata.get('holdout_log_loss'))}",
            ]
        )

    if error_message or post_report_failures:
        lines.extend(["", "## Errors", ""])

    if error_message:
        lines.extend(["### Training failure", "", error_message.strip(), ""])

    if post_report_failures:
        for step_name, script_path, failure_message in post_report_failures:
            lines.extend(
                [
                    f"### {step_name}",
                    "",
                    f"- Script: `{script_path}`",
                    "",
                    "```text",
                    failure_message.strip(),
                    "```",
                    "",
                ]
            )

    LATEST_REPORT_PATH.write_text("\n".join(lines) + "\n")
    append_history_row(run_date, status_label, reason, training_status, previous_training_date, latest_metadata)


def format_metric(value) -> str:
    if value is None:
        return "Unknown"
    try:
        return f"{float(value):.4f}"
    except (TypeError, ValueError):
        return str(value)


def append_history_row(
    run_date: date,
    status_label: str,
    reason: str,
    training_status: TrainingStatus | None,
    previous_training_date: str,
    latest_metadata: dict,
) -> None:
    fieldnames = [
        "finished_at_utc",
        "run_date",
        "status",
        "reason",
        "previous_training_max_game_date",
        "current_training_max_game_date",
        "training_rows",
        "new_rows_since_previous_model",
        "holdout_accuracy",
        "holdout_brier_score",
        "holdout_log_loss",
    ]
    file_exists = HISTORY_CSV_PATH.exists()

    with HISTORY_CSV_PATH.open("a", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        if not file_exists:
            writer.writeheader()
        writer.writerow(
            {
                "finished_at_utc": datetime.now(timezone.utc).isoformat(),
                "run_date": run_date.isoformat(),
                "status": status_label,
                "reason": reason,
                "previous_training_max_game_date": previous_training_date,
                "current_training_max_game_date": latest_metadata.get("training_max_game_date"),
                "training_rows": latest_metadata.get("training_row_count"),
                "new_rows_since_previous_model": training_status.new_rows_since_model if training_status else None,
                "holdout_accuracy": latest_metadata.get("holdout_accuracy"),
                "holdout_brier_score": latest_metadata.get("holdout_brier_score"),
                "holdout_log_loss": latest_metadata.get("holdout_log_loss"),
            }
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--today", default=None, help="Override today's date for testing, YYYY-MM-DD.")
    parser.add_argument("--force", action="store_true", help="Run even when it is not Monday or not enough rows changed.")
    parser.add_argument("--min-new-rows", type=int, default=1000)
    parser.add_argument(
        "--model-family",
        choices=["hist_gradient_boosting", "logistic_regression"],
        default="logistic_regression",
        help=(
            "Production model family for the weekly retrain. Default flipped "
            "from hist_gradient_boosting to logistic_regression on 2026-05 "
            "based on candidate-strategy and walk-forward backtests "
            "(logistic +3.4 ROI points, lower drawdown)."
        ),
    )
    parser.add_argument(
        "--calibration-method",
        choices=["isotonic", "sigmoid", "none"],
        default="isotonic",
        help=(
            "Probability calibration applied on top of the base classifier "
            "(default: isotonic). Passed through to "
            "train_batter_hit_matchup_model.py and train_lineup_bucket_models.py."
        ),
    )
    parser.add_argument("--skip-derived-rebuild", action="store_true")
    parser.add_argument("--skip-post-reports", action="store_true")
    args = parser.parse_args()

    run_date = parse_iso_date(args.today)
    previous_metadata = load_model_metadata()
    backup_path = None
    post_report_commands: list[tuple[str, str, list[str]]] = []
    post_report_failures: list[tuple[str, str, str]] = []
    training_status: TrainingStatus | None = None

    if not args.force and not is_monday(run_date):
        reason = "Weekly retraining only runs automatically on Mondays."
        print(f"Skipping weekly model retrain: {reason}")
        write_report(
            run_date=run_date,
            status_label="skipped",
            reason=reason,
            training_status=None,
            previous_metadata=previous_metadata,
            backup_path=None,
        )
        return 0

    try:
        if not args.skip_derived_rebuild:
            run_python_script("scripts/rebuild_derived_tables.py")

        last_training_date = model_training_max_date(previous_metadata)
        training_status = read_training_status(last_training_date)
        retrain, reason = should_retrain(run_date, args.force, training_status, args.min_new_rows)

        if not retrain:
            print(f"Skipping weekly model retrain: {reason}")
            write_report(
                run_date=run_date,
                status_label="skipped",
                reason=reason,
                training_status=training_status,
                previous_metadata=previous_metadata,
                backup_path=None,
            )
            return 0

        backup_path = backup_model()
        run_python_script(
            "scripts/train_batter_hit_matchup_model.py",
            [
                "--model-family", args.model_family,
                "--calibration-method", args.calibration_method,
            ],
        )
        run_python_script(
            "scripts/train_lineup_bucket_models.py",
            [
                "--model-family", args.model_family,
                "--calibration-method", args.calibration_method,
            ],
        )
    except Exception as exc:
        restore_model_backup(backup_path)
        error_message = str(exc)
        write_report(
            run_date=run_date,
            status_label="failed",
            reason="Weekly retrain failed; previous model was restored.",
            training_status=training_status,
            previous_metadata=previous_metadata,
            backup_path=backup_path,
            error_message=error_message,
        )
        print(error_message, file=sys.stderr)
        return 1

    if not args.skip_post_reports:
        post_report_commands = post_retrain_report_commands(args.model_family)
        post_report_failures = run_post_retrain_reports(post_report_commands)

    status_label = "partial_success" if post_report_failures else "trained"
    write_report(
        run_date=run_date,
        status_label=status_label,
        reason=reason,
        training_status=training_status,
        previous_metadata=previous_metadata,
        backup_path=backup_path,
        post_report_commands=post_report_commands,
        post_report_failures=post_report_failures,
    )
    if not args.skip_post_reports:
        try:
            run_python_script("scripts/sync_dashboard_artifacts.py")
        except subprocess.CalledProcessError as error:
            sync_failure = ("Dashboard artifact sync", "scripts/sync_dashboard_artifacts.py", called_process_error_message(error))
            post_report_failures.append(sync_failure)
            status_label = "partial_success"
            write_report(
                run_date=run_date,
                status_label=status_label,
                reason=reason,
                training_status=training_status,
                previous_metadata=previous_metadata,
                backup_path=backup_path,
                post_report_commands=post_report_commands,
                post_report_failures=post_report_failures,
            )
            print(f"WARN: post-retrain artifact sync failed (continuing): {error}")

    print(f"Weekly retrain report written to: {LATEST_REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
