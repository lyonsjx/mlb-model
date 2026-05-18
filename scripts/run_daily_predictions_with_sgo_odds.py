from datetime import date, datetime, timezone
from pathlib import Path
import argparse
import os
import shutil
import subprocess
import sys

sys.path.append(str(Path(__file__).resolve().parents[1]))

from backend.recommendation_rules import strategy_thresholds
from backend.project_paths import SHADOW_BATTER_HIT_CANDIDATE_MODEL_PATH


project_root = Path(__file__).resolve().parents[1]
python_executable = sys.executable
DEFAULT_SGO_ODDS_CACHE_MINUTES = float(os.getenv("SGO_ODDS_CACHE_MINUTES", "20"))
DEFAULT_SGO_ODDS_CACHE_MIN_COVERAGE_RATIO = float(os.getenv("SGO_ODDS_CACHE_MIN_COVERAGE_RATIO", "0.75"))
DEFAULT_RECOMMENDATION_THRESHOLDS = strategy_thresholds({"strategy_mode": "balanced"})


def run_step(step_name, command):
    """
    Runs one workflow command and stops immediately if the command fails.
    """
    print()
    print("=" * 100)
    print(step_name)
    print("=" * 100)
    print("Command:", " ".join(command))
    print()

    result = subprocess.run(command, cwd=project_root)

    if result.returncode != 0:
        print()
        print(f"Step failed: {step_name}")
        print(f"Exit code: {result.returncode}")
        raise SystemExit(result.returncode)


def copy_latest_report(source_path, latest_path):
    """
    Copies a dated report to a stable latest-report path for easy daily review.
    """
    source_path = Path(source_path)
    latest_path = Path(latest_path)

    if not source_path.exists():
        print(f"Latest copy skipped. Source file not found: {source_path}")
        return

    latest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_path, latest_path)
    print(f"Updated latest report: {latest_path}")


def count_csv_rows(path: Path) -> int | None:
    if not path.exists():
        return None

    try:
        import pandas as pd

        return int(len(pd.read_csv(path)))
    except Exception:
        return None


def copy_latest_recommended_reports(source_csv_path, source_md_path, latest_csv_path, latest_md_path):
    source_rows = count_csv_rows(Path(source_csv_path))
    latest_rows = count_csv_rows(Path(latest_csv_path))

    if source_rows and source_rows > 0:
        copy_latest_report(source_csv_path, latest_csv_path)
        copy_latest_report(source_md_path, latest_md_path)
        return

    if latest_rows and latest_rows > 0:
        print(
            "Latest recommended picks preserved. "
            f"New recommended-picks file has {source_rows or 0} rows; existing latest has {latest_rows} rows."
        )
        return

    copy_latest_report(source_csv_path, latest_csv_path)
    copy_latest_report(source_md_path, latest_md_path)


def is_fresh_file(path: Path, max_age_minutes: float) -> bool:
    if max_age_minutes <= 0 or not path.exists() or path.stat().st_size == 0:
        return False

    modified_at = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
    age_minutes = (datetime.now(timezone.utc) - modified_at).total_seconds() / 60
    return age_minutes <= max_age_minutes


def normalize_team_code(value):
    text = str(value or "").strip().upper()
    aliases = {
        "KC": "KCR",
        "TB": "TBR",
        "SD": "SDP",
        "SF": "SFG",
        "CHW": "CWS",
        "WSH": "WSN",
    }
    return aliases.get(text, text)


def matchup_key(away_team, home_team):
    return f"{normalize_team_code(away_team)}@{normalize_team_code(home_team)}"


def cached_odds_cover_lineup_games(odds_path: Path, prediction_date: str, min_coverage_ratio: float) -> bool:
    if min_coverage_ratio <= 0:
        return True

    try:
        import pandas as pd
    except Exception:
        return True

    lineup_path = project_root / "reports" / f"lineup_coverage_{prediction_date}.csv"
    if not lineup_path.exists() or not odds_path.exists():
        return True

    try:
        lineup_df = pd.read_csv(lineup_path)
        odds_df = pd.read_csv(odds_path)
    except Exception:
        return True

    if len(lineup_df) == 0 or len(odds_df) == 0:
        return len(lineup_df) == 0

    required_columns = {"away_team", "home_team"}
    if not required_columns.issubset(lineup_df.columns) or not required_columns.issubset(odds_df.columns):
        return True

    lineup_matchups = {
        matchup_key(row["away_team"], row["home_team"])
        for _, row in lineup_df.iterrows()
        if str(row.get("game_date", prediction_date)) == str(prediction_date)
    }
    odds_matchups = {
        matchup_key(row["away_team"], row["home_team"])
        for _, row in odds_df.iterrows()
        if str(row.get("game_date", prediction_date)) == str(prediction_date)
    }

    if not lineup_matchups:
        return True

    covered_matchups = lineup_matchups & odds_matchups
    coverage_ratio = len(covered_matchups) / len(lineup_matchups)
    if coverage_ratio >= min_coverage_ratio:
        return True

    print(
        "Cached SportsGameOdds file is fresh but partial. "
        f"Odds cover {len(covered_matchups)}/{len(lineup_matchups)} lineup games "
        f"({coverage_ratio:.0%}); required {min_coverage_ratio:.0%}."
    )
    return False


def run_daily_predictions_with_sgo_odds(
    prediction_date,
    include_live_odds,
    min_edge,
    min_probability,
    max_implied_probability,
    min_american_odds,
    skip_db_update,
    force_odds_refresh=False,
    odds_cache_minutes=DEFAULT_SGO_ODDS_CACHE_MINUTES,
    odds_cache_min_coverage_ratio=DEFAULT_SGO_ODDS_CACHE_MIN_COVERAGE_RATIO,
    use_lineup_bucket_models=False,
    include_shadow_candidate=False,
    shadow_candidate_model_path=SHADOW_BATTER_HIT_CANDIDATE_MODEL_PATH,
    use_cached_sgo_odds_only=False,
    odds_starts_after=None,
    odds_starts_before=None,
):
    """
    Runs the full daily MLB batter hit prediction workflow using SportsGameOdds odds.
    """
    odds_file = f"data/batter_hit_odds_sgo_{prediction_date}.csv"
    if skip_db_update:
        print()
        print("=" * 100)
        print("0. Skipping database update")
        print("=" * 100)
        print("Using existing Statcast data and derived tables.")
    else:
        run_step(
            "0. Update yesterday's Statcast data and rebuild derived tables",
            [
                python_executable,
                "scripts/run_daily_update.py",
            ],
        )

    run_step(
        "1. Import today's MLB lineups",
        [
            python_executable,
            "scripts/import_daily_lineups.py",
            "--date",
            prediction_date,
        ],
    )

    run_step(
        "2. Import today's park and weather context",
        [
            python_executable,
            "scripts/import_game_context.py",
            "--date",
            prediction_date,
        ],
    )

    run_step(
        "3. Import today's batting orders",
        [
            python_executable,
            "scripts/import_game_batting_orders.py",
            "--date",
            prediction_date,
        ],
    )

    predict_command = [
        python_executable,
        "scripts/predict_batter_hit_probs.py",
        "--date",
        prediction_date,
    ]
    if use_lineup_bucket_models:
        predict_command.append("--use-lineup-bucket-models")
    if include_shadow_candidate:
        predict_command.extend(
            [
                "--include-shadow-candidate",
                "--shadow-candidate-model-path",
                str(shadow_candidate_model_path),
            ]
        )

    run_step(
        "4. Generate calibrated batter hit predictions",
        predict_command,
    )

    odds_path = project_root / odds_file
    use_cached_odds = (
        use_cached_sgo_odds_only
        or (
            not force_odds_refresh
            and is_fresh_file(odds_path, odds_cache_minutes)
            and cached_odds_cover_lineup_games(odds_path, prediction_date, odds_cache_min_coverage_ratio)
        )
    )

    if use_cached_odds:
        print()
        print("=" * 100)
        print("5. Reuse cached SportsGameOdds batter hit odds")
        print("=" * 100)
        if use_cached_sgo_odds_only:
            print("SGO object budget mode: using cached odds only; no fresh SGO request will be made.")
            print("SGO_EVENT_OBJECTS_RETURNED=0")
        else:
            print(f"Using fresh odds file: {odds_path}")
            print(f"Cache window: {odds_cache_minutes:g} minutes")
            print("SGO_EVENT_OBJECTS_RETURNED=0")

        if not odds_path.exists():
            print(f"Cached odds file does not exist yet. Writing an empty odds file: {odds_path}")
            odds_path.parent.mkdir(parents=True, exist_ok=True)
            odds_path.write_text(
                "game_date,batter_name,sgo_player_id,team,market,line,american_odds,sportsbook,"
                "home_team,away_team,event_id,commence_time,last_update,is_pregame_odds,"
                "event_started,event_ended,side,sportsbook_implied_probability_pct\n"
            )
    else:
        import_odds_command = [
            python_executable,
            "scripts/import_batter_hit_odds_sgo.py",
            "--date",
            prediction_date,
            "--output-file",
            odds_file,
        ]

        if include_live_odds:
            import_odds_command.append("--include-live-odds")

        if odds_starts_after:
            import_odds_command.extend(["--starts-after", odds_starts_after])

        if odds_starts_before:
            import_odds_command.extend(["--starts-before", odds_starts_before])

        import_odds_command.append("--write-snapshot")

        run_step(
            "5. Import SportsGameOdds batter hit odds",
            import_odds_command,
        )

    run_step(
        "6. Join predictions to over 0.5 hit odds and calculate edge",
        [
            python_executable,
            "scripts/add_odds_to_batter_hit_predictions.py",
            "--date",
            prediction_date,
            "--odds-file",
            odds_file,
        ],
    )

    run_step(
        "7. Create daily batter hit card",
        [
            python_executable,
            "scripts/create_daily_batter_hit_card.py",
            "--date",
            prediction_date,
            "--min-edge",
            str(min_edge),
        ],
    )
    recommended_command = [
        python_executable,
        "scripts/create_recommended_batter_hit_picks.py",
        "--date",
        prediction_date,
        "--min-edge",
        str(min_edge),
        "--min-probability",
        str(min_probability),
    ]
    if max_implied_probability is not None:
        recommended_command.extend(["--max-implied-probability", str(max_implied_probability)])
    if min_american_odds is not None:
        recommended_command.extend(["--min-american-odds", str(min_american_odds)])

    run_step("8. Create recommended batter hit picks", recommended_command)

    if include_shadow_candidate:
        shadow_candidate_report_command = [
            python_executable,
            "scripts/create_shadow_candidate_pick_report.py",
            "--date",
            prediction_date,
            "--min-edge",
            str(min_edge),
            "--min-probability",
            str(min_probability),
        ]
        if max_implied_probability is not None:
            shadow_candidate_report_command.extend(["--max-implied-probability", str(max_implied_probability)])
        if min_american_odds is not None:
            shadow_candidate_report_command.extend(["--min-american-odds", str(min_american_odds)])

        run_step("8b. Create shadow candidate pick comparison", shadow_candidate_report_command)

    dated_edge_report = project_root / "reports" / f"batter_hit_predictions_with_odds_{prediction_date}.csv"
    dated_daily_card = project_root / "reports" / f"daily_batter_hit_card_{prediction_date}.md"
    dated_sgo_quality_report = project_root / "reports" / f"sgo_odds_quality_{prediction_date}.md"
    dated_recommended_picks_csv = project_root / "reports" / f"recommended_batter_hit_picks_{prediction_date}.csv"
    dated_recommended_picks_md = project_root / "reports" / f"recommended_batter_hit_picks_{prediction_date}.md"
    dated_shadow_candidate_picks_csv = project_root / "reports" / f"shadow_candidate_recommended_batter_hit_picks_{prediction_date}.csv"
    dated_shadow_candidate_comparison_md = project_root / "reports" / f"shadow_candidate_pick_comparison_{prediction_date}.md"

    print()
    print("=" * 100)
    print("9. Update latest report shortcuts")
    print("=" * 100)

    copy_latest_report(
        source_path=dated_edge_report,
        latest_path=project_root / "reports" / "latest_batter_hit_predictions_with_odds.csv",
    )
    copy_latest_report(
        source_path=dated_daily_card,
        latest_path=project_root / "reports" / "latest_daily_batter_hit_card.md",
    )
    copy_latest_report(
        source_path=dated_sgo_quality_report,
        latest_path=project_root / "reports" / "latest_sgo_odds_quality.md",
    )
    copy_latest_recommended_reports(
        source_csv_path=dated_recommended_picks_csv,
        source_md_path=dated_recommended_picks_md,
        latest_csv_path=project_root / "reports" / "latest_recommended_batter_hit_picks.csv",
        latest_md_path=project_root / "reports" / "latest_recommended_batter_hit_picks.md",
    )
    if include_shadow_candidate:
        copy_latest_report(
            source_path=dated_shadow_candidate_picks_csv,
            latest_path=project_root / "reports" / "latest_shadow_candidate_recommended_batter_hit_picks.csv",
        )
        copy_latest_report(
            source_path=dated_shadow_candidate_comparison_md,
            latest_path=project_root / "reports" / "latest_shadow_candidate_pick_comparison.md",
        )

    print()
    print("=" * 100)
    print("Latest report shortcuts updated")
    print("=" * 100)
    print(f"Date: {prediction_date}")
    print(f"Odds file: {project_root / odds_file}")
    print("Odds edge report:", dated_edge_report)
    print("Daily card:", dated_daily_card)
    print("SGO quality report:", dated_sgo_quality_report)
    print("Recommended picks CSV:", dated_recommended_picks_csv)
    print("Recommended picks Markdown:", dated_recommended_picks_md)
    if include_shadow_candidate:
        print("Shadow candidate picks CSV:", dated_shadow_candidate_picks_csv)
        print("Shadow candidate comparison Markdown:", dated_shadow_candidate_comparison_md)
    print("Latest edge report:", project_root / "reports" / "latest_batter_hit_predictions_with_odds.csv")
    print("Latest daily card:", project_root / "reports" / "latest_daily_batter_hit_card.md")
    print("Latest SGO quality report:", project_root / "reports" / "latest_sgo_odds_quality.md")
    print("Latest recommended picks CSV:", project_root / "reports" / "latest_recommended_batter_hit_picks.csv")
    print("Latest recommended picks Markdown:", project_root / "reports" / "latest_recommended_batter_hit_picks.md")

    run_step(
        "10. Validate dashboard artifacts",
        [
            python_executable,
            "scripts/validate_dashboard_artifacts.py",
        ],
    )

    run_step(
        "11. Audit dashboard stat sources",
        [
            python_executable,
            "scripts/create_dashboard_stats_audit.py",
        ],
    )

    run_step(
        "11b. Check prediction distribution sanity",
        [
            python_executable,
            "scripts/check_prediction_distribution.py",
            "--date",
            args.date,
        ],
    )

    run_step(
        "12. Persist latest dashboard artifacts to Postgres",
        [
            python_executable,
            "scripts/sync_dashboard_artifacts.py",
        ],
    )

    print()
    print("=" * 100)
    print("Daily workflow complete")
    print("=" * 100)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Prediction date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--include-live-odds",
        action="store_true",
        help="Include odds updated after game start. By default, only pregame odds are saved.",
    )
    parser.add_argument(
        "--skip-db-update",
        action="store_true",
        help="Skip yesterday's Statcast import and derived-table rebuild. Useful for pregame refreshes.",
    )
    parser.add_argument(
        "--min-edge",
        type=float,
        default=DEFAULT_RECOMMENDATION_THRESHOLDS["min_edge_pct"],
        help=f"Minimum model edge percentage for positive-edge card sections. Defaults to {DEFAULT_RECOMMENDATION_THRESHOLDS['min_edge_pct']}.",
    )
    parser.add_argument(
        "--min-probability",
        type=float,
        default=DEFAULT_RECOMMENDATION_THRESHOLDS["min_probability_pct"],
        help=(
            "Minimum blended hit probability percentage for recommended picks. "
            f"Defaults to {DEFAULT_RECOMMENDATION_THRESHOLDS['min_probability_pct']}."
        ),
    )
    parser.add_argument(
        "--max-implied-probability",
        type=float,
        default=DEFAULT_RECOMMENDATION_THRESHOLDS["max_implied_probability_pct"],
        help=(
            "Maximum sportsbook implied probability percentage for recommended picks. "
            f"Defaults to {DEFAULT_RECOMMENDATION_THRESHOLDS['max_implied_probability_pct']}."
        ),
    )
    parser.add_argument(
        "--min-american-odds",
        type=float,
        default=DEFAULT_RECOMMENDATION_THRESHOLDS["min_american_odds"],
        help=(
            "Worst acceptable American odds for recommended picks. "
            f"Defaults to {DEFAULT_RECOMMENDATION_THRESHOLDS['min_american_odds']}."
        ),
    )
    parser.add_argument(
        "--force-odds-refresh",
        action="store_true",
        help="Ignore the local SGO odds cache and request fresh odds.",
    )
    parser.add_argument(
        "--odds-cache-minutes",
        type=float,
        default=DEFAULT_SGO_ODDS_CACHE_MINUTES,
        help="Reuse today's SGO odds file when it is this many minutes old or newer. Defaults to SGO_ODDS_CACHE_MINUTES or 20.",
    )
    parser.add_argument(
        "--odds-cache-min-coverage-ratio",
        type=float,
        default=DEFAULT_SGO_ODDS_CACHE_MIN_COVERAGE_RATIO,
        help="Only reuse cached odds when they cover this share of lineup games. Defaults to SGO_ODDS_CACHE_MIN_COVERAGE_RATIO or 0.75.",
    )
    parser.add_argument(
        "--use-lineup-bucket-models",
        action="store_true",
        default=os.getenv("USE_LINEUP_BUCKET_MODELS", "").strip().lower() in {"1", "true", "yes"},
        help="Use optional top/middle/bottom lineup specialist probabilities. Also enabled by USE_LINEUP_BUCKET_MODELS=true.",
    )
    parser.add_argument(
        "--include-shadow-candidate",
        action="store_true",
        default=os.getenv("INCLUDE_SHADOW_CANDIDATE_MODEL", "").strip().lower() in {"1", "true", "yes"},
        help="Score the shadow candidate model and write a production-vs-shadow pick comparison.",
    )
    parser.add_argument(
        "--shadow-candidate-model-path",
        default=str(SHADOW_BATTER_HIT_CANDIDATE_MODEL_PATH),
        help="Path to the optional shadow candidate model bundle.",
    )
    parser.add_argument(
        "--use-cached-sgo-odds-only",
        action="store_true",
        help="Do not call SportsGameOdds. Regenerate predictions and picks from the current cached odds file.",
    )
    parser.add_argument(
        "--odds-starts-after",
        help="Pass a targeted startsAfter timestamp to the SGO importer.",
    )
    parser.add_argument(
        "--odds-starts-before",
        help="Pass a targeted startsBefore timestamp to the SGO importer.",
    )
    args = parser.parse_args()

    run_daily_predictions_with_sgo_odds(
        prediction_date=args.date,
        include_live_odds=args.include_live_odds,
        min_edge=args.min_edge,
        min_probability=args.min_probability,
        max_implied_probability=args.max_implied_probability,
        min_american_odds=args.min_american_odds,
        skip_db_update=args.skip_db_update,
        force_odds_refresh=args.force_odds_refresh,
        odds_cache_minutes=args.odds_cache_minutes,
        odds_cache_min_coverage_ratio=args.odds_cache_min_coverage_ratio,
        use_lineup_bucket_models=args.use_lineup_bucket_models,
        include_shadow_candidate=args.include_shadow_candidate,
        shadow_candidate_model_path=args.shadow_candidate_model_path,
        use_cached_sgo_odds_only=args.use_cached_sgo_odds_only,
        odds_starts_after=args.odds_starts_after,
        odds_starts_before=args.odds_starts_before,
    )
