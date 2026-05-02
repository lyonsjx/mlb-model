from datetime import date
from pathlib import Path
import argparse
import subprocess
import sys


project_root = Path(__file__).resolve().parents[1]


def run_script(script_path, prediction_date, extra_args=None):
    full_path = project_root / script_path

    command = [
        sys.executable,
        str(full_path),
        "--date",
        prediction_date,
    ]

    if extra_args:
        command.extend(extra_args)

    print("=" * 80)
    print(f"Running {script_path} for {prediction_date}")
    print("=" * 80)

    subprocess.run(
        command,
        cwd=project_root,
        check=True,
    )

    print()


def prediction_report_exists(prediction_date):
    report_path = project_root / "reports" / f"batter_hit_predictions_{prediction_date}.csv"
    return report_path.exists()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Prediction date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--odds-file",
        default="data/batter_hit_odds.csv",
        help="Path where Odds API batter hit odds CSV will be saved.",
    )
    parser.add_argument(
        "--include-live-odds",
        action="store_true",
        help="Include odds updated after game start. By default, only pregame odds are saved.",
    )
    args = parser.parse_args()

    run_script("scripts/import_daily_lineups.py", args.date)
    run_script("scripts/predict_batter_hit_probs.py", args.date)

    if not prediction_report_exists(args.date):
        print("=" * 80)
        print(f"No prediction report was created for {args.date}.")
        print("This usually means posted lineups are not available yet.")
        print("Skipping Odds API import and edge report.")
        print("=" * 80)
        sys.exit(0)

    odds_import_extra_args = [
        "--output-file",
        args.odds_file,
    ]

    if args.include_live_odds:
        odds_import_extra_args.append("--include-live-odds")

    run_script(
        "scripts/import_batter_hit_odds_api.py",
        args.date,
        extra_args=odds_import_extra_args,
    )

    run_script(
        "scripts/add_odds_to_batter_hit_predictions.py",
        args.date,
        extra_args=[
            "--odds-file",
            args.odds_file,
        ],
    )

    print("=" * 80)
    print(f"Daily prediction + API odds workflow finished for {args.date}.")
    print("=" * 80)