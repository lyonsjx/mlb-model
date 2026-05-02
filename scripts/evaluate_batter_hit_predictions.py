

from datetime import date
from pathlib import Path
import argparse
import math
import os
import shutil

import pandas as pd
from sqlalchemy import create_engine, text


project_root = Path(__file__).resolve().parents[1]
ENV_PATH = project_root / ".env"

RESULT_TABLE_NAME = "game_batter_results"


TEAM_ABBR_FIXES = {
    "ATHLETICS": "ATH",
    "A'S": "ATH",
    "OAK": "ATH",
    "SD": "SDP",
    "SF": "SFG",
    "KC": "KCR",
    "TB": "TBR",
    "WSH": "WSN",
}


def load_env_file():
    """
    Loads key=value pairs from the project .env into os.environ without overwriting existing values.
    """
    if not ENV_PATH.exists():
        return

    with ENV_PATH.open("r") as env_file:
        for line in env_file:
            cleaned = line.strip()

            if not cleaned or cleaned.startswith("#") or "=" not in cleaned:
                continue

            key, value = cleaned.split("=", 1)
            key = key.strip()
            value = value.strip().strip('"').strip("'")

            os.environ.setdefault(key, value)


def get_database_url():
    """
    Reads the database URL from common environment variable names.
    """
    load_env_file()

    database_url = (
        os.getenv("DATABASE_URL")
        or os.getenv("POSTGRES_URL")
        or os.getenv("POSTGRES_DSN")
        or os.getenv("SQLALCHEMY_DATABASE_URL")
    )

    if not database_url:
        raise EnvironmentError(
            "Missing database URL. Expected DATABASE_URL, POSTGRES_URL, POSTGRES_DSN, "
            "or SQLALCHEMY_DATABASE_URL in the environment or .env file."
        )

    return database_url


def normalize_name(value):
    """
    Normalizes player names for joining prediction rows to actual result rows.
    """
    if pd.isna(value):
        return ""

    value = str(value).strip().lower()
    replacements = {
        ".": "",
        ",": "",
        "'": "",
        "’": "",
        "-": " ",
        "  ": " ",
    }

    for old, new in replacements.items():
        value = value.replace(old, new)

    return " ".join(value.split())


def normalize_team(value):
    """
    Normalizes team abbreviations for joins.
    """
    if pd.isna(value):
        return ""

    team = str(value).strip().upper()
    return TEAM_ABBR_FIXES.get(team, team)


# --- Added: normalize_player_id ---
def normalize_player_id(value):
    """
    Normalizes MLBAM/player IDs that may come in as ints, floats, or strings.
    """
    if pd.isna(value):
        return ""

    try:
        return str(int(float(value)))
    except (TypeError, ValueError):
        return str(value).strip()


def find_first_existing_column(columns, candidates):
    """
    Returns the first candidate column found in a DataFrame column list.
    """
    column_lookup = {column.lower(): column for column in columns}

    for candidate in candidates:
        if candidate.lower() in column_lookup:
            return column_lookup[candidate.lower()]

    return None


def load_actual_results(report_date):
    """
    Loads batter game results from the local database.
    """
    database_url = get_database_url()
    engine = create_engine(database_url)

    query = text(f"SELECT * FROM {RESULT_TABLE_NAME} WHERE game_date = :game_date")

    with engine.connect() as connection:
        results_df = pd.read_sql_query(query, connection, params={"game_date": report_date})

    if len(results_df) == 0:
        raise ValueError(
            f"No rows found in {RESULT_TABLE_NAME} for {report_date}. "
            "Run scripts/run_daily_update.py after the games have completed."
        )

    return results_df


def prepare_actual_results(results_df):
    """
    Standardizes actual result columns and derives actual_hit.
    """
    name_column = find_first_existing_column(
        results_df.columns,
        [
            "batter_name",
            "player_name",
            "name",
            "batter",
        ],
    )
    team_column = find_first_existing_column(
        results_df.columns,
        [
            "team",
            "batter_team",
            "batting_team",
            "team_abbr",
        ],
    )
    batter_id_column = find_first_existing_column(
        results_df.columns,
        [
            "batter_id",
            "batter",
            "player_id",
            "mlbam_id",
            "key_mlbam",
        ],
    )
    hits_column = find_first_existing_column(
        results_df.columns,
        [
            "hits",
            "hit_count",
            "batter_hits",
            "total_hits",
            "h",
        ],
    )
    actual_hit_column = find_first_existing_column(
        results_df.columns,
        [
            "actual_hit",
            "got_hit",
            "had_hit",
            "has_hit",
            "hit",
            "did_get_hit",
        ],
    )

    if not name_column:
        raise ValueError(
            "Could not find a player name column in game_batter_results. "
            f"Available columns: {list(results_df.columns)}"
        )

    if not team_column:
        raise ValueError(
            "Could not find a team column in game_batter_results. "
            f"Available columns: {list(results_df.columns)}"
        )

    actual_df = results_df.copy()
    actual_df["join_batter_name"] = actual_df[name_column].apply(normalize_name)
    actual_df["join_team"] = actual_df[team_column].apply(normalize_team)
    actual_df["batter_id"] = actual_df[batter_id_column].apply(normalize_player_id) if batter_id_column else ""

    if hits_column:
        actual_df["actual_hits"] = pd.to_numeric(actual_df[hits_column], errors="coerce").fillna(0)
        actual_df["actual_hit"] = (actual_df["actual_hits"] >= 1).astype(int)
    elif actual_hit_column:
        actual_df["actual_hit"] = pd.to_numeric(actual_df[actual_hit_column], errors="coerce").fillna(0).astype(int)
        actual_df["actual_hits"] = actual_df["actual_hit"]
    else:
        raise ValueError(
            "Could not find a hits or actual-hit column in game_batter_results. "
            f"Available columns: {list(results_df.columns)}"
        )

    keep_columns = [
        "batter_id",
        "join_batter_name",
        "join_team",
        "actual_hits",
        "actual_hit",
    ]

    if batter_id_column:
        return actual_df[keep_columns].drop_duplicates(subset=["batter_id", "join_team"])

    return actual_df[keep_columns].drop_duplicates(subset=["join_batter_name", "join_team"])


# --- Replaced function: merge_predictions_to_actuals ---
def merge_predictions_to_actuals(edge_df, actual_df):
    """
    Matches prediction/odds rows to actual batter results.

    Primary join: MLBAM batter_id + normalized team.
    Secondary join: normalized batter name + normalized team.
    Final fallback: normalized batter name only, but only when that name is unique
    in the actual results for that date.
    """
    edge_df = edge_df.copy()
    actual_df = actual_df.copy()
    edge_df["_edge_row_id"] = range(len(edge_df))

    matched_parts = []

    # 1. Best match: batter_id + team.
    if "batter_id" in edge_df.columns and "batter_id" in actual_df.columns:
        id_source_df = edge_df[edge_df["batter_id"].astype(str).str.len() > 0].copy()

        if len(id_source_df) > 0:
            id_actual_df = actual_df[actual_df["batter_id"].astype(str).str.len() > 0].copy()
            id_merged_df = id_source_df.merge(
                id_actual_df[["batter_id", "join_team", "actual_hits", "actual_hit"]],
                on=["batter_id", "join_team"],
                how="left",
                indicator=True,
            )
            id_matched_df = id_merged_df[id_merged_df["_merge"] == "both"].copy()
            id_matched_df["_merge"] = "id_team"
            matched_parts.append(id_matched_df)

    matched_ids = set()
    if matched_parts:
        matched_ids = set(pd.concat(matched_parts, ignore_index=True)["_edge_row_id"].tolist())

    unmatched_source_df = edge_df[~edge_df["_edge_row_id"].isin(matched_ids)].copy()

    # 2. Fallback: name + team.
    name_team_merged_df = unmatched_source_df.merge(
        actual_df[["join_batter_name", "join_team", "actual_hits", "actual_hit"]],
        on=["join_batter_name", "join_team"],
        how="left",
        indicator=True,
    )
    name_team_matched_df = name_team_merged_df[name_team_merged_df["_merge"] == "both"].copy()
    name_team_matched_df["_merge"] = "name_team"
    matched_parts.append(name_team_matched_df)

    matched_ids.update(name_team_matched_df["_edge_row_id"].tolist())
    still_unmatched_source_df = edge_df[~edge_df["_edge_row_id"].isin(matched_ids)].copy()

    # 3. Final fallback: name only, but only if the actual result name is unique.
    actual_name_counts = actual_df["join_batter_name"].value_counts()
    unique_name_actual_df = actual_df[
        actual_df["join_batter_name"].map(actual_name_counts) == 1
    ].copy()

    name_only_merged_df = still_unmatched_source_df.merge(
        unique_name_actual_df[["join_batter_name", "actual_hits", "actual_hit"]],
        on="join_batter_name",
        how="left",
        indicator=True,
    )
    name_only_matched_df = name_only_merged_df[name_only_merged_df["_merge"] == "both"].copy()
    name_only_matched_df["_merge"] = "fallback_name_only"
    matched_parts.append(name_only_matched_df)

    matched_ids.update(name_only_matched_df["_edge_row_id"].tolist())
    unmatched_output_df = edge_df[~edge_df["_edge_row_id"].isin(matched_ids)].copy()
    unmatched_output_df["_merge"] = "left_only"

    evaluated_df = pd.concat(matched_parts, ignore_index=True, sort=False)

    evaluated_df = evaluated_df.drop(columns=["_edge_row_id"], errors="ignore")
    unmatched_output_df = unmatched_output_df.drop(columns=["_edge_row_id"], errors="ignore")

    return evaluated_df, unmatched_output_df


def american_odds_profit_on_one_unit(american_odds):
    """
    Returns net profit for a winning one-unit bet at American odds.
    """
    odds = int(american_odds)

    if odds > 0:
        return odds / 100

    return 100 / abs(odds)


def calculate_brier_score(probability, actual):
    """
    Calculates Brier score for binary outcomes.
    """
    return ((probability - actual) ** 2).mean()


def calculate_log_loss(probability, actual):
    """
    Calculates binary log loss with clipped probabilities.
    """
    clipped_probability = probability.clip(lower=1e-6, upper=1 - 1e-6)
    return -(
        actual * clipped_probability.apply(math.log)
        + (1 - actual) * (1 - clipped_probability).apply(math.log)
    ).mean()


def summarize_binary_group(df, label):
    """
    Creates one summary dictionary for a set of evaluated rows.
    """
    if len(df) == 0:
        return {
            "section": label,
            "rows": 0,
            "hit_rate_pct": None,
            "average_model_probability_pct": None,
            "average_implied_probability_pct": None,
            "average_edge_pct": None,
            "unit_profit": None,
            "roi_pct": None,
            "brier_score": None,
            "log_loss": None,
        }

    unit_profit = df["unit_profit"].sum()

    return {
        "section": label,
        "rows": len(df),
        "hit_rate_pct": round(df["actual_hit"].mean() * 100, 1),
        "average_model_probability_pct": round(df["calibrated_hit_probability_pct"].mean(), 1),
        "average_implied_probability_pct": round(df["sportsbook_implied_probability_pct"].mean(), 1),
        "average_edge_pct": round(df["model_edge_pct"].mean(), 1),
        "unit_profit": round(unit_profit, 2),
        "roi_pct": round(unit_profit / len(df) * 100, 1),
        "brier_score": round(calculate_brier_score(df["model_probability"], df["actual_hit"]), 4),
        "log_loss": round(calculate_log_loss(df["model_probability"], df["actual_hit"]), 4),
    }


def make_edge_bucket(value):
    """
    Creates simple edge buckets for reporting.
    """
    if value < 0:
        return "negative_edge"
    if value < 3:
        return "0_to_3_pct"
    if value < 6:
        return "3_to_6_pct"
    if value < 9:
        return "6_to_9_pct"
    return "9_pct_plus"


def make_probability_bucket(value):
    """
    Creates simple model probability buckets for reporting.
    """
    if value < 50:
        return "under_50_pct"
    if value < 60:
        return "50_to_60_pct"
    if value < 70:
        return "60_to_70_pct"
    if value < 80:
        return "70_to_80_pct"
    return "80_pct_plus"



# --- Added: dataframe_to_markdown_table ---
def dataframe_to_markdown_table(df):
    """
    Converts a DataFrame to a simple Markdown table without requiring tabulate.
    """
    if len(df) == 0:
        return "No rows found."

    display_df = df.copy()
    display_df = display_df.fillna("")

    headers = list(display_df.columns)
    lines = []
    lines.append("| " + " | ".join(headers) + " |")
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")

    for _, row in display_df.iterrows():
        values = [str(row[column]).replace("|", "/") for column in headers]
        lines.append("| " + " | ".join(values) + " |")

    return "\n".join(lines)


# --- Added: copy_latest_report ---

def copy_latest_report(source_path, latest_path):
    """
    Copies a dated evaluation report to a stable latest-report path.
    """
    source_path = Path(source_path)
    latest_path = Path(latest_path)

    if not source_path.exists():
        print(f"Latest copy skipped. Source file not found: {source_path}")
        return

    latest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_path, latest_path)
    print(f"Updated latest report: {latest_path}")


def load_evaluation_source_rows(report_date, edge_report_path):
    """
    Loads the primary odds edge report and, when available, unions it with the
    recommended picks CSV for the same date so settlement can evaluate all bets
    that may have been logged from the dashboard picks table.
    """
    if not edge_report_path.exists():
        raise FileNotFoundError(
            f"Could not find odds edge report: {edge_report_path}. "
            "Run scripts/run_daily_predictions_with_sgo_odds.py first."
        )

    edge_df = pd.read_csv(edge_report_path)
    if len(edge_df) == 0:
        raise ValueError(f"Odds edge report is empty: {edge_report_path}")

    source_frames = [edge_df]

    recommended_picks_path = project_root / "reports" / f"recommended_batter_hit_picks_{report_date}.csv"
    if recommended_picks_path.exists():
        try:
            recommended_df = pd.read_csv(recommended_picks_path)
        except pd.errors.EmptyDataError:
            recommended_df = pd.DataFrame()

        if len(recommended_df) > 0:
            recommended_df = recommended_df.copy()

            if "market" not in recommended_df.columns:
                recommended_df["market"] = "over_hits"
            else:
                recommended_df["market"] = recommended_df["market"].fillna("over_hits")

            if "line" not in recommended_df.columns:
                recommended_df["line"] = 0.5
            else:
                recommended_df["line"] = pd.to_numeric(recommended_df["line"], errors="coerce").fillna(0.5)

            for column in edge_df.columns:
                if column not in recommended_df.columns:
                    recommended_df[column] = pd.NA

            recommended_df = recommended_df[edge_df.columns.tolist()].copy()
            source_frames.append(recommended_df)

    combined_df = pd.concat(source_frames, ignore_index=True, sort=False)

    dedupe_columns = [
        column
        for column in ["game_date", "batter_id", "team", "opponent", "sportsbook", "market", "line"]
        if column in combined_df.columns
    ]
    if dedupe_columns:
        combined_df = combined_df.drop_duplicates(subset=dedupe_columns, keep="first").copy()

    return combined_df


def make_summary_markdown(report_date, evaluated_df, unmatched_df, summary_rows, output_path):
    """
    Writes a readable Markdown evaluation summary.
    """
    summary_df = pd.DataFrame(summary_rows)

    lines = [
        f"# Batter Hit Prediction Results — {report_date}",
        "",
        "This report compares the saved over 0.5 hit prediction/odds report to actual batter hit results.",
        "",
        "## Overall",
        "",
        f"- Evaluated odds rows: **{len(evaluated_df)}**",
        f"- Unmatched rows: **{len(unmatched_df)}**",
        f"- Unique evaluated batters: **{evaluated_df[['join_batter_name', 'join_team']].drop_duplicates().shape[0] if len(evaluated_df) else 0}**",
        "",
    ]

    if len(summary_df) > 0:
        lines.append("## Summary Metrics")
        lines.append("")
        lines.append(dataframe_to_markdown_table(summary_df))
        lines.append("")

    if len(evaluated_df) > 0:
        positive_edges = evaluated_df[evaluated_df["model_edge_pct"] >= 3].copy()
        best_price_rows = (
            evaluated_df.sort_values("model_edge_pct", ascending=False)
            .drop_duplicates(
                subset=["game_date", "batter_name", "team", "opponent", "market", "line"],
                keep="first",
            )
        )
        best_positive_edges = best_price_rows[best_price_rows["model_edge_pct"] >= 3].copy()

        lines.append("## Positive Edge Results")
        lines.append("")
        lines.append(f"- Positive-edge odds rows, edge >= 3%: **{len(positive_edges)}**")
        lines.append(f"- Positive-edge unique batter rows, edge >= 3%: **{len(best_positive_edges)}**")

        if len(best_positive_edges) > 0:
            lines.append(f"- Unique positive-edge hit rate: **{best_positive_edges['actual_hit'].mean() * 100:.1f}%**")
            lines.append(f"- Unique positive-edge unit profit: **{best_positive_edges['unit_profit'].sum():.2f} units**")
            lines.append(f"- Unique positive-edge ROI: **{best_positive_edges['unit_profit'].sum() / len(best_positive_edges) * 100:.1f}%**")

        lines.append("")

        top_columns = [
            "batter_name",
            "team",
            "opponent",
            "sportsbook",
            "american_odds",
            "model_edge_pct",
            "calibrated_hit_probability_pct",
            "actual_hits",
            "actual_hit",
            "unit_profit",
            "data_quality_flag",
        ]
        lines.append("## Top Evaluated Edges")
        lines.append("")
        lines.append(dataframe_to_markdown_table(best_price_rows.head(20)[top_columns]))
        lines.append("")

    if len(unmatched_df) > 0:
        lines.append("## Unmatched Rows")
        lines.append("")
        lines.append("These prediction/odds rows did not find a matching batter result row. Check names, teams, or whether the player appeared in the game.")
        lines.append("")
        unmatched_columns = [
            "batter_name",
            "team",
            "opponent",
            "sportsbook",
            "american_odds",
            "model_edge_pct",
            "data_quality_flag",
        ]
        available_columns = [column for column in unmatched_columns if column in unmatched_df.columns]
        lines.append(dataframe_to_markdown_table(unmatched_df[available_columns].head(30)))
        lines.append("")

    output_path.write_text("\n".join(lines))


def evaluate_batter_hit_predictions(report_date):
    """
    Evaluates saved batter hit prediction/odds rows against actual game results.
    """
    edge_report_path = project_root / "reports" / f"batter_hit_predictions_with_odds_{report_date}.csv"
    output_csv_path = project_root / "reports" / f"batter_hit_prediction_results_{report_date}.csv"
    output_summary_path = project_root / "reports" / f"batter_hit_prediction_results_summary_{report_date}.md"

    edge_df = load_evaluation_source_rows(report_date, edge_report_path)

    edge_df["join_batter_name"] = edge_df["batter_name"].apply(normalize_name)
    edge_df["join_team"] = edge_df["team"].apply(normalize_team)
    if "batter_id" in edge_df.columns:
        edge_df["batter_id"] = edge_df["batter_id"].apply(normalize_player_id)
    else:
        edge_df["batter_id"] = ""
    edge_df["model_probability"] = edge_df["calibrated_hit_probability_pct"] / 100

    results_df = load_actual_results(report_date)
    actual_df = prepare_actual_results(results_df)

    evaluated_df, unmatched_df = merge_predictions_to_actuals(edge_df, actual_df)

    if len(evaluated_df) == 0:
        print("No prediction/odds rows matched actual results.")
        print()
        print("Sample prediction join keys")
        print("=" * 100)
        print(edge_df[["batter_id", "batter_name", "team", "join_batter_name", "join_team"]].head(25).to_string(index=False))
        print()
        print("Sample actual result join keys")
        print("=" * 100)
        print(actual_df.head(25).to_string(index=False))
        print()
        raise ValueError(
            "No prediction/odds rows matched actual results. "
            "Check game_batter_results columns and team/name normalization."
        )

    evaluated_df["unit_profit"] = evaluated_df.apply(
        lambda row: american_odds_profit_on_one_unit(row["american_odds"])
        if row["actual_hit"] == 1
        else -1,
        axis=1,
    )
    evaluated_df["edge_bucket"] = evaluated_df["model_edge_pct"].apply(make_edge_bucket)
    evaluated_df["model_probability_bucket"] = evaluated_df["calibrated_hit_probability_pct"].apply(make_probability_bucket)

    # Save evaluated rows plus unmatched rows for review.
    output_df = pd.concat([evaluated_df, unmatched_df], ignore_index=True, sort=False)
    output_df = output_df.drop_duplicates().copy()
    output_df.to_csv(output_csv_path, index=False)

    best_price_df = (
        evaluated_df.sort_values("model_edge_pct", ascending=False)
        .drop_duplicates(
            subset=["game_date", "batter_name", "team", "opponent", "market", "line"],
            keep="first",
        )
        .copy()
    )

    summary_rows = [
        summarize_binary_group(evaluated_df, "all_odds_rows"),
        summarize_binary_group(best_price_df, "unique_best_price_rows"),
        summarize_binary_group(best_price_df[best_price_df["model_edge_pct"] >= 3], "unique_edge_3_pct_plus"),
        summarize_binary_group(best_price_df[best_price_df["data_quality_flag"] == "complete_matchup"], "unique_complete_matchup"),
    ]

    edge_bucket_rows = []
    for bucket, bucket_df in best_price_df.groupby("edge_bucket"):
        edge_bucket_rows.append(summarize_binary_group(bucket_df, f"edge_bucket_{bucket}"))

    probability_bucket_rows = []
    for bucket, bucket_df in best_price_df.groupby("model_probability_bucket"):
        probability_bucket_rows.append(summarize_binary_group(bucket_df, f"probability_bucket_{bucket}"))

    summary_rows.extend(edge_bucket_rows)
    summary_rows.extend(probability_bucket_rows)

    make_summary_markdown(
        report_date=report_date,
        evaluated_df=evaluated_df,
        unmatched_df=unmatched_df,
        summary_rows=summary_rows,
        output_path=output_summary_path,
    )

    # --- Added: copy latest reports after make_summary_markdown ---
    latest_csv_path = project_root / "reports" / "latest_batter_hit_prediction_results.csv"
    latest_summary_path = project_root / "reports" / "latest_batter_hit_prediction_results_summary.md"

    copy_latest_report(output_csv_path, latest_csv_path)
    copy_latest_report(output_summary_path, latest_summary_path)

    print(f"Loaded edge report rows: {len(edge_df)}")
    print(f"Loaded actual result rows: {len(actual_df)}")
    print(f"Evaluated matched rows: {len(evaluated_df)}")
    print(f"ID/team matches: {(evaluated_df['_merge'] == 'id_team').sum() if '_merge' in evaluated_df.columns else 'N/A'}")
    print(f"Name/team matches: {(evaluated_df['_merge'] == 'name_team').sum() if '_merge' in evaluated_df.columns else 'N/A'}")
    print(f"Fallback name-only matches: {(evaluated_df['_merge'] == 'fallback_name_only').sum() if '_merge' in evaluated_df.columns else 'N/A'}")
    print(f"Unmatched rows: {len(unmatched_df)}")
    print(f"Saved evaluation CSV to: {output_csv_path}")
    print(f"Saved evaluation summary to: {output_summary_path}")
    print(f"Latest evaluation CSV: {latest_csv_path}")
    print(f"Latest evaluation summary: {latest_summary_path}")
    print()
    print("Summary")
    print("=" * 100)
    print(pd.DataFrame(summary_rows).to_string(index=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Prediction date to evaluate in YYYY-MM-DD format. Defaults to today.",
    )
    args = parser.parse_args()

    evaluate_batter_hit_predictions(args.date)