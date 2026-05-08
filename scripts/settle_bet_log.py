from pathlib import Path
import argparse
import sys

import pandas as pd
from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))
data_path = project_root / "data"
reports_path = project_root / "reports"

from backend.db import engine  # noqa: E402

BET_LOG_PATH = data_path / "bet_log.csv"
DEFAULT_RESULTS_PATH = reports_path / "latest_batter_hit_prediction_results.csv"
RESULTS_GLOB_PATTERN = "batter_hit_prediction_results_*.csv"

BET_LOG_COLUMNS = [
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
    "data_quality_flag",
    "batting_order",
    "opposing_starting_pitcher_name",
    "batter_stand",
    "matchup_batter_stand",
    "opposing_starting_pitcher_throws",
    "notes",
]


def normalize_text(value):
    """
    Normalizes text fields for safer matching.
    """
    if pd.isna(value):
        return ""

    return str(value).strip().upper()


def normalize_player_id(value):
    """
    Normalizes player IDs from CSV values.
    """
    if pd.isna(value):
        return ""

    text = str(value).strip()

    if text.endswith(".0"):
        text = text[:-2]

    return text


def normalize_market(value):
    """
    Normalizes market names so bet log rows and evaluated results use the same join key.
    """
    if pd.isna(value):
        return "over_hits"

    text = str(value).strip().lower()
    market_aliases = {
        "": "over_hits",
        "hits": "over_hits",
        "hit": "over_hits",
        "batter_hits": "over_hits",
        "over 0.5 hits": "over_hits",
        "over_hits": "over_hits",
    }
    return market_aliases.get(text, text)



def normalize_date(value):
    """
    Normalizes date-like values to YYYY-MM-DD strings.
    """
    if pd.isna(value):
        return ""

    text = str(value).strip()
    if text == "" or text.lower() == "nan":
        return ""

    try:
        return pd.to_datetime(text, errors="raise").strftime("%Y-%m-%d")
    except Exception:
        return text


def american_odds_profit_on_one_unit(american_odds):
    """
    Returns profit on a 1-unit winning bet at American odds.
    """
    odds = float(american_odds)

    if odds > 0:
        return odds / 100

    return 100 / abs(odds)


def calculate_bet_profit_loss(status, result, american_odds, stake_dollars):
    """
    Calculates profit/loss for a settled bet.
    """
    if status != "Settled":
        return 0.0

    if result == "Win":
        return american_odds_profit_on_one_unit(american_odds) * stake_dollars

    if result == "Loss":
        return -stake_dollars

    if result == "Push/Void":
        return 0.0

    return 0.0


def load_bet_log(bet_log_path=BET_LOG_PATH):
    """
    Loads bet log, creating the expected shape if the file is missing.
    """
    bet_log_path = Path(bet_log_path)

    if not bet_log_path.exists():
        return pd.DataFrame(columns=BET_LOG_COLUMNS)

    bet_log_df = pd.read_csv(bet_log_path)

    for column in BET_LOG_COLUMNS:
        if column not in bet_log_df.columns:
            bet_log_df[column] = None

    return bet_log_df[BET_LOG_COLUMNS].copy()


def load_results(results_path):
    """
    Loads evaluated prediction results.
    """
    results_path = Path(results_path)

    if not results_path.exists():
        raise FileNotFoundError(f"Could not find results file: {results_path}")

    results_df = pd.read_csv(results_path)

    if "actual_hit" not in results_df.columns:
        raise ValueError(f"Results file is missing actual_hit column: {results_path}")

    results_df = results_df[results_df["actual_hit"].notna()].copy()

    if len(results_df) == 0:
        raise ValueError(f"Results file has no evaluated rows: {results_path}")

    return results_df


def load_all_results_files():
    """
    Loads and combines all dated evaluated results files in the reports directory.
    """
    result_paths = sorted(reports_path.glob(RESULTS_GLOB_PATTERN))

    if len(result_paths) == 0:
        raise FileNotFoundError(
            f"Could not find any evaluated results files matching {RESULTS_GLOB_PATTERN} in {reports_path}"
        )

    frames = []
    for path in result_paths:
        try:
            frame = load_results(path)
            frames.append(frame)
        except Exception as exc:
            print(f"Skipping results file {path.name}: {exc}")

    if len(frames) == 0:
        raise ValueError("No usable evaluated results files were found.")

    combined_df = pd.concat(frames, ignore_index=True)
    combined_df = combined_df.drop_duplicates()
    return combined_df


def load_actual_batter_results_for_pending_bets(pending_bets_df):
    """
    Loads source-of-truth batter results for pending bet dates.

    Evaluation reports only include rows that had prediction/odds coverage.
    Manual and watchlist bets still need to settle, so fall back to the
    game_batter_results table when a logged bet has no evaluated-report row.
    """
    if len(pending_bets_df) == 0:
        return pd.DataFrame()

    dates = sorted(
        {
            str(value).strip()
            for value in pending_bets_df["join_game_date"].dropna().unique()
            if str(value).strip()
        }
    )
    if len(dates) == 0:
        return pd.DataFrame()

    frames = []
    query = text(
        """
        SELECT
            game_date,
            batter AS batter_id,
            team,
            opponent,
            'over_hits' AS market,
            0.5 AS line,
            0 AS model_edge_pct,
            had_hit AS actual_hit
        FROM game_batter_results
        WHERE game_date = :game_date;
        """
    )

    with engine.connect() as conn:
        for game_date in dates:
            try:
                frames.append(pd.read_sql_query(query, conn, params={"game_date": game_date}))
            except Exception as exc:
                print(f"Skipping direct actual-result fallback for {game_date}: {exc}")

    if len(frames) == 0:
        return pd.DataFrame()

    actual_results_df = pd.concat(frames, ignore_index=True)
    if len(actual_results_df) == 0:
        return actual_results_df

    print(
        "Loaded direct game_batter_results fallback rows: "
        f"{len(actual_results_df)} across {len(dates)} date(s)"
    )
    return actual_results_df


def prepare_bet_log_for_matching(bet_log_df):
    """
    Adds normalized matching fields to the bet log.
    """
    prepared_df = bet_log_df.copy()

    prepared_df["batter_id"] = prepared_df["batter_id"].apply(normalize_player_id)
    prepared_df["game_date"] = prepared_df["game_date"].apply(normalize_date)
    prepared_df["bet_date"] = prepared_df["bet_date"].apply(normalize_date)
    prepared_df["join_game_date"] = prepared_df["game_date"]
    prepared_df.loc[prepared_df["join_game_date"] == "", "join_game_date"] = prepared_df["bet_date"]
    prepared_df["join_batter_id"] = prepared_df["batter_id"].apply(normalize_player_id)
    prepared_df["join_team"] = prepared_df["team"].apply(normalize_text)
    prepared_df["join_market"] = prepared_df["market"].apply(normalize_market)
    prepared_df["join_line"] = pd.to_numeric(prepared_df["line"], errors="coerce")
    prepared_df.loc[prepared_df["join_line"] == 0, "join_line"] = 0.5

    prepared_df["status"] = prepared_df["status"].fillna("").astype(str).str.strip()
    prepared_df["strategy_mode"] = prepared_df["strategy_mode"].fillna("untracked").astype(str).str.strip().str.lower()

    prepared_df["american_odds"] = pd.to_numeric(prepared_df["american_odds"], errors="coerce").fillna(0)
    prepared_df["stake_units"] = pd.to_numeric(prepared_df["stake_units"], errors="coerce").fillna(0)
    prepared_df["stake_dollars"] = pd.to_numeric(prepared_df["stake_dollars"], errors="coerce").fillna(0)
    prepared_df["profit_loss_dollars"] = pd.to_numeric(
        prepared_df["profit_loss_dollars"],
        errors="coerce",
    ).fillna(0)

    return prepared_df


def prepare_results_for_matching(results_df):
    """
    Adds normalized matching fields to evaluated results.
    """
    prepared_df = results_df.copy()

    prepared_df["batter_id"] = prepared_df["batter_id"].apply(normalize_player_id)
    prepared_df["join_game_date"] = prepared_df["game_date"].apply(normalize_date)
    prepared_df["join_batter_id"] = prepared_df["batter_id"].apply(normalize_player_id)
    prepared_df["join_team"] = prepared_df["team"].apply(normalize_text)
    prepared_df["join_market"] = prepared_df["market"].apply(normalize_market)
    prepared_df["join_line"] = pd.to_numeric(prepared_df["line"], errors="coerce")
    prepared_df.loc[prepared_df["join_line"] == 0, "join_line"] = 0.5
    prepared_df["actual_hit"] = pd.to_numeric(prepared_df["actual_hit"], errors="coerce")

    prepared_df = prepared_df.dropna(
        subset=[
            "join_game_date",
            "join_batter_id",
            "join_team",
            "join_line",
            "actual_hit",
        ]
    )

    prepared_df = prepared_df.sort_values("model_edge_pct", ascending=False).drop_duplicates(
        subset=[
            "join_game_date",
            "join_batter_id",
            "join_team",
            "join_market",
            "join_line",
        ],
        keep="first",
    )

    return prepared_df


def settle_bet_log(results_path=DEFAULT_RESULTS_PATH, dry_run=False, use_all_results=False, bet_log_path=BET_LOG_PATH):
    """
    Settles pending bets when matching evaluated results are available.
    """
    bet_log_path = Path(bet_log_path)
    bet_log_df = load_bet_log(bet_log_path)

    if len(bet_log_df) == 0:
        print(f"Bet log is empty: {bet_log_path}")
        return

    prepared_bets_df = prepare_bet_log_for_matching(bet_log_df)
    prepared_bets_df["bet_log_index"] = prepared_bets_df.index

    pending_mask = prepared_bets_df["status"].str.lower() == "pending"
    pending_bets_df = prepared_bets_df[pending_mask].copy()

    if len(pending_bets_df) == 0:
        print("No pending bets to settle.")
        return

    if use_all_results:
        try:
            results_df = load_all_results_files()
            print(f"Loaded all available evaluated results files matching: {RESULTS_GLOB_PATTERN}")
        except Exception as exc:
            print(f"No evaluated result files loaded: {exc}")
            results_df = pd.DataFrame()
    else:
        try:
            results_df = load_results(results_path)
        except Exception as exc:
            print(f"No evaluated result file loaded: {exc}")
            results_df = pd.DataFrame()

    actual_results_df = load_actual_batter_results_for_pending_bets(pending_bets_df)
    if len(actual_results_df) > 0:
        results_df = pd.concat([results_df, actual_results_df], ignore_index=True, sort=False)

    if len(results_df) == 0:
        print("No evaluated or direct actual results are available yet.")
        print(f"Pending bets checked: {len(pending_bets_df)}")
        return

    prepared_results_df = prepare_results_for_matching(results_df)

    join_columns = [
        "join_game_date",
        "join_batter_id",
        "join_team",
        "join_market",
        "join_line",
    ]

    matched_df = pending_bets_df.merge(
        prepared_results_df[join_columns + ["actual_hit"]],
        on=join_columns,
        how="left",
    )

    matched_actuals = matched_df[matched_df["actual_hit"].notna()].copy()
    unmatched_count = len(pending_bets_df) - len(matched_actuals)

    if len(matched_actuals) == 0:
        print("No pending bets matched evaluated results yet.")
        print(f"Pending bets checked: {len(pending_bets_df)}")
        print("Matching keys checked: game_date/bet_date fallback, batter_id, team, market, line")
        debug_columns = [
            "join_game_date",
            "join_batter_id",
            "join_team",
            "join_market",
            "join_line",
            "batter_name",
            "sportsbook",
        ]
        print("Sample unmatched pending bet keys:")
        sample_unmatched_df = pending_bets_df[debug_columns].head(10).copy()
        print(sample_unmatched_df.to_string(index=False))

        sample_key_df = sample_unmatched_df[["join_game_date", "join_batter_id"]].drop_duplicates().head(3)
        for _, key_row in sample_key_df.iterrows():
            candidate_results_df = prepared_results_df[
                (prepared_results_df["join_game_date"] == key_row["join_game_date"])
                & (prepared_results_df["join_batter_id"] == key_row["join_batter_id"])
            ].copy()

            print("-" * 80)
            print(
                "Candidate evaluated result rows for "
                f"date={key_row['join_game_date']} batter_id={key_row['join_batter_id']}"
            )

            if len(candidate_results_df) == 0:
                print("No evaluated results rows found for this batter/date key.")
                continue

            candidate_debug_columns = [
                "game_date",
                "batter_id",
                "batter_name",
                "team",
                "market",
                "line",
                "actual_hit",
                "join_game_date",
                "join_batter_id",
                "join_team",
                "join_market",
                "join_line",
            ]
            available_candidate_columns = [
                column for column in candidate_debug_columns if column in candidate_results_df.columns
            ]
            print(candidate_results_df[available_candidate_columns].head(10).to_string(index=False))
        return

    updated_bets_df = prepared_bets_df.copy()
    settled_count = 0
    win_count = 0
    loss_count = 0

    for _, matched_row in matched_actuals.iterrows():
        original_index = int(matched_row["bet_log_index"])
        actual_hit = int(matched_row["actual_hit"])
        result = "Win" if actual_hit == 1 else "Loss"
        profit_loss = calculate_bet_profit_loss(
            status="Settled",
            result=result,
            american_odds=matched_row["american_odds"],
            stake_dollars=matched_row["stake_dollars"],
        )

        updated_bets_df.loc[original_index, "status"] = "Settled"
        updated_bets_df.loc[original_index, "result"] = result
        updated_bets_df.loc[original_index, "profit_loss_dollars"] = round(profit_loss, 2)

        settled_count += 1
        if result == "Win":
            win_count += 1
        else:
            loss_count += 1

    output_df = updated_bets_df.drop(columns=["bet_log_index"], errors="ignore")[BET_LOG_COLUMNS].copy()

    print(f"Pending bets checked: {len(pending_bets_df)}")
    print(f"Pending bets settled: {settled_count}")
    print(f"Wins: {win_count}")
    print(f"Losses: {loss_count}")
    print(f"Still pending: {unmatched_count}")

    if dry_run:
        print("Dry run only. Bet log was not updated.")
        return

    output_df.to_csv(bet_log_path, index=False)
    print(f"Saved updated bet log to: {bet_log_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--results-file",
        default=str(DEFAULT_RESULTS_PATH),
        help="Path to evaluated prediction results CSV. Defaults to latest_batter_hit_prediction_results.csv.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Show settlement counts without saving updates.",
    )
    parser.add_argument(
        "--all-results",
        action="store_true",
        help="Settle against all dated batter_hit_prediction_results_*.csv files in reports/ instead of only one results file.",
    )
    parser.add_argument(
        "--bet-log-path",
        default=str(BET_LOG_PATH),
        help="Path to the bet log CSV to settle. Defaults to data/bet_log.csv.",
    )
    args = parser.parse_args()

    settle_bet_log(
        results_path=args.results_file,
        dry_run=args.dry_run,
        use_all_results=args.all_results,
        bet_log_path=args.bet_log_path,
    )
