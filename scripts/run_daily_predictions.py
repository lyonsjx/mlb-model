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


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Prediction date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--odds-file",
        default=None,
        help="Optional path to odds CSV. If provided, the odds edge report will also be created.",
    )
    parser.add_argument(
        "--use-lineup-bucket-models",
        action="store_true",
        help="Use optional top/middle/bottom lineup specialist probabilities.",
    )
    args = parser.parse_args()

    scripts_to_run = [
        "scripts/import_daily_lineups.py",
        "scripts/import_game_context.py",
        "scripts/import_game_batting_orders.py",
        "scripts/predict_batter_hit_probs.py",
    ]

    for script_path in scripts_to_run:
        extra_args = ["--use-lineup-bucket-models"] if script_path.endswith("predict_batter_hit_probs.py") and args.use_lineup_bucket_models else None
        run_script(script_path, args.date, extra_args=extra_args)

    if args.odds_file:
        run_script(
            "scripts/add_odds_to_batter_hit_predictions.py",
            args.date,
            extra_args=["--odds-file", args.odds_file],
        )

    print("=" * 80)
    print(f"Daily prediction workflow finished for {args.date}.")
    print("=" * 80)
