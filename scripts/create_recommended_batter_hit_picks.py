from datetime import date
from pathlib import Path
import argparse
from collections import Counter
import shutil
import sys

import pandas as pd

sys.path.append(str(Path(__file__).resolve().parents[1]))

from backend.project_paths import (
    PROJECT_ROOT,
    REPORTS_PATH,
)
from backend.pick_evidence_columns import PICK_DRAWER_CONTEXT_COLUMNS, PICK_EVIDENCE_COLUMNS
from backend.recommendation_rules import (
    EXTREME_CONFIDENCE_MIN_EDGE_PCT,
    EXTREME_CONFIDENCE_PROBABILITY_PCT,
    HIGH_CONFIDENCE_MIN_EDGE_PCT,
    HIGH_CONFIDENCE_PROBABILITY_PCT,
    LINEUP_SLOT_7_MIN_EDGE,
    LINEUP_SLOT_7_MIN_PROBABILITY,
    LINEUP_SLOT_8_9_MIN_EDGE,
    LINEUP_SLOT_8_9_MIN_PROBABILITY,
    PORTFOLIO_MAX_OFFICIAL_PER_GAME,
    PORTFOLIO_MAX_OFFICIAL_PER_TEAM_GAME,
    PORTFOLIO_THIRD_TEAM_GAME_STAKE_MULTIPLIER,
    overconfidence_block_reason,
    strategy_thresholds,
)
from scripts.odds_quality import trusted_odds_mask

project_root = PROJECT_ROOT
reports_path = REPORTS_PATH
DEFAULT_RECOMMENDATION_THRESHOLDS = strategy_thresholds({"strategy_mode": "balanced"})

REQUIRED_COMPLETE_COLUMNS = [
    "missing_batter_features",
    "missing_pitcher_features",
]

PICK_COLUMNS = [
    "game_date",
    "batter_id",
    "batter_name",
    "team",
    "opponent",
    "batting_order",
    "opposing_starting_pitcher_name",
    *PICK_DRAWER_CONTEXT_COLUMNS,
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
    "odds_quality_flag",
    "odds_quality_reason",
    "odds_minutes_before_first_pitch",
    "available_books_count",
    "other_books",
    "portfolio_team_game_pick_number",
    "portfolio_game_pick_number",
    "portfolio_warning",
    "portfolio_stake_multiplier",
    "portfolio_cap_reason",
    *PICK_EVIDENCE_COLUMNS,
]


def format_pct(value):
    if pd.isna(value):
        return "N/A"
    return f"{float(value):.1f}%"


def format_odds(value):
    if pd.isna(value):
        return "N/A"
    value = int(float(value))
    return f"+{value}" if value > 0 else str(value)


def bool_series_is_false(series):
    return series.astype(str).str.lower().isin(["false", "0", "nan", "none", ""])


def markdown_table_from_dataframe(df):
    if len(df) == 0:
        return "No rows found."

    display_df = df.copy().fillna("")
    headers = list(display_df.columns)
    lines = ["| " + " | ".join(headers) + " |"]
    lines.append("| " + " | ".join(["---"] * len(headers)) + " |")

    for _, row in display_df.iterrows():
        values = [str(row[column]).replace("|", "/") for column in headers]
        lines.append("| " + " | ".join(values) + " |")

    return "\n".join(lines)


def copy_latest_report(source_path, latest_path):
    source_path = Path(source_path)
    latest_path = Path(latest_path)

    if not source_path.exists():
        print(f"Latest copy skipped. Source file not found: {source_path}")
        return

    latest_path.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_path, latest_path)
    print(f"Updated latest report: {latest_path}")


def count_csv_rows(path):
    path = Path(path)
    if not path.exists():
        return None

    try:
        return int(len(pd.read_csv(path)))
    except Exception:
        return None


def copy_latest_recommended_reports(
    source_csv_path,
    source_md_path,
    latest_csv_path,
    latest_md_path,
    source_matched_rows=None,
):
    """
    Promotes recommended picks to latest without wiping a non-empty latest slate
    when a later empty odds/model board produces zero qualifying rows.
    """
    source_rows = count_csv_rows(source_csv_path)
    latest_rows = count_csv_rows(latest_csv_path)

    if source_rows and source_rows > 0:
        copy_latest_report(source_csv_path, latest_csv_path)
        copy_latest_report(source_md_path, latest_md_path)
        return

    if source_matched_rows and source_matched_rows > 0:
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


def build_other_books(group, best_index):
    other_rows = group[group.index != best_index].copy()

    if len(other_rows) == 0:
        return ""

    parts = []
    edge_metric_column = gate_edge_column(other_rows)
    for _, row in other_rows.sort_values(edge_metric_column, ascending=False).iterrows():
        parts.append(
            f"{row['sportsbook']} {format_odds(row['american_odds'])} "
            f"edge {format_pct(row.get(edge_metric_column))}"
        )

    return "; ".join(parts)


def normalized_sportsbook_series(df):
    if "sportsbook" not in df.columns:
        return pd.Series([""] * len(df), index=df.index)
    normalized = df["sportsbook"].astype(str).str.strip().str.lower()
    return normalized.replace({"nan": "", "none": ""})


def dedupe_to_best_pick_rows(df):
    group_columns = [
        "game_date",
        "batter_id",
        "batter_name",
        "team",
        "opponent",
        "market",
        "line",
    ]
    available_group_columns = [column for column in group_columns if column in df.columns]
    best_rows = []
    edge_metric_column = gate_edge_column(df)

    for _, group in df.groupby(available_group_columns, dropna=False):
        sorted_group = group.sort_values(edge_metric_column, ascending=False).copy()
        if "sportsbook" in sorted_group.columns:
            sorted_group["_sportsbook_key"] = normalized_sportsbook_series(sorted_group)
            unique_book_group = (
                sorted_group.drop_duplicates(subset=["_sportsbook_key"], keep="first")
                .drop(columns=["_sportsbook_key"])
                .copy()
            )
        else:
            unique_book_group = sorted_group.copy()
        best_index = unique_book_group[edge_metric_column].idxmax()
        best_row = unique_book_group.loc[best_index].copy()
        best_row["available_books_count"] = len(unique_book_group)
        best_row["other_books"] = build_other_books(unique_book_group, best_index)
        best_rows.append(best_row)

    if not best_rows:
        return pd.DataFrame()

    return pd.DataFrame(best_rows).sort_values(edge_metric_column, ascending=False).reset_index(drop=True)


def portfolio_text(value):
    try:
        if pd.isna(value):
            return ""
    except TypeError:
        pass
    return str(value).strip()


def portfolio_team_text(value):
    return portfolio_text(value).upper()


def portfolio_game_key(row, fallback_index):
    game_pk = portfolio_text(row.get("game_pk"))
    if game_pk:
        return f"pk|{game_pk}"

    game_date = portfolio_text(row.get("game_date"))
    team = portfolio_team_text(row.get("team"))
    opponent = portfolio_team_text(row.get("opponent"))
    if game_date and team and opponent:
        return f"date|{game_date}|{'@'.join(sorted([team, opponent]))}"

    return f"row|{fallback_index}"


def portfolio_team_game_key(row, fallback_index):
    game_pk = portfolio_text(row.get("game_pk"))
    team = portfolio_team_text(row.get("team"))
    if game_pk and team:
        return f"pk|{game_pk}|{team}"

    game_date = portfolio_text(row.get("game_date"))
    opponent = portfolio_team_text(row.get("opponent"))
    if game_date and team and opponent:
        return f"date|{game_date}|{team}|{opponent}"

    return f"row|{fallback_index}"


def sort_portfolio_pick_rows(df):
    if len(df) == 0:
        return df.copy()

    ranked_df = df.copy()
    probability_metric_column = gate_probability_column(ranked_df)
    edge_metric_column = gate_edge_column(ranked_df)
    empty_series = pd.Series([pd.NA] * len(ranked_df), index=ranked_df.index)
    ranked_df["_portfolio_sort_edge"] = pd.to_numeric(
        ranked_df.get(edge_metric_column, empty_series),
        errors="coerce",
    ).fillna(-999)
    ranked_df["_portfolio_sort_probability"] = pd.to_numeric(
        ranked_df.get(probability_metric_column, empty_series),
        errors="coerce",
    ).fillna(-999)
    ranked_df["_portfolio_sort_score"] = ranked_df["_portfolio_sort_probability"] + (
        ranked_df["_portfolio_sort_edge"] * 2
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


def apply_portfolio_controls(df):
    if len(df) == 0:
        return df.copy()

    ranked_df = sort_portfolio_pick_rows(df)
    team_game_counts = Counter()
    game_counts = Counter()
    official_rows = []

    for fallback_index, row in ranked_df.iterrows():
        row_copy = row.copy()
        team_game_key = portfolio_team_game_key(row_copy, fallback_index)
        game_key = portfolio_game_key(row_copy, fallback_index)
        next_team_game_count = team_game_counts[team_game_key] + 1
        next_game_count = game_counts[game_key] + 1

        if next_team_game_count > PORTFOLIO_MAX_OFFICIAL_PER_TEAM_GAME:
            continue
        if next_game_count > PORTFOLIO_MAX_OFFICIAL_PER_GAME:
            continue

        row_copy["portfolio_team_game_pick_number"] = next_team_game_count
        row_copy["portfolio_game_pick_number"] = next_game_count
        row_copy["portfolio_warning"] = ""
        row_copy["portfolio_stake_multiplier"] = 1.0
        row_copy["portfolio_cap_reason"] = ""
        if next_team_game_count >= 3:
            row_copy["portfolio_warning"] = "3rd same-team pick"
            row_copy["portfolio_stake_multiplier"] = PORTFOLIO_THIRD_TEAM_GAME_STAKE_MULTIPLIER

        team_game_counts[team_game_key] += 1
        game_counts[game_key] += 1
        official_rows.append(row_copy)

    if not official_rows:
        return ranked_df.iloc[0:0].copy()

    return pd.DataFrame(official_rows).reset_index(drop=True)


def probability_column(df):
    if "blended_hit_probability_pct" in df.columns:
        return "blended_hit_probability_pct"
    return "calibrated_hit_probability_pct"


def gate_probability_column(df):
    if "segment_calibrated_probability_pct" in df.columns:
        return "segment_calibrated_probability_pct"
    return probability_column(df)


def gate_edge_column(df):
    if "segment_calibrated_edge_pct" in df.columns:
        return "segment_calibrated_edge_pct"
    return "model_edge_pct"


def gate_probability_value(row):
    if "segment_calibrated_probability_pct" in row.index:
        return row.get("segment_calibrated_probability_pct")
    if "blended_hit_probability_pct" in row.index:
        return row.get("blended_hit_probability_pct")
    return row.get("calibrated_hit_probability_pct")


def gate_edge_value(row):
    if "segment_calibrated_edge_pct" in row.index:
        return row.get("segment_calibrated_edge_pct")
    return row.get("model_edge_pct")


def lineup_slot_block_reason(row, probability_metric_column=None):
    if "batting_order" not in row.index:
        return None

    batting_order = pd.to_numeric(pd.Series([row.get("batting_order")]), errors="coerce").iloc[0]
    if pd.isna(batting_order):
        return None

    batting_order = int(batting_order)
    edge = pd.to_numeric(pd.Series([gate_edge_value(row)]), errors="coerce").iloc[0]
    probability_source = row.get(probability_metric_column) if probability_metric_column else gate_probability_value(row)
    probability = pd.to_numeric(pd.Series([probability_source]), errors="coerce").iloc[0]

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


def apply_lineup_slot_filters(df, probability_metric_column):
    if len(df) == 0 or "batting_order" not in df.columns:
        return df

    keep_mask = df.apply(
        lambda row: lineup_slot_block_reason(row, probability_metric_column) is None,
        axis=1,
    ).astype(bool)
    return df[
        keep_mask
    ].copy()


def apply_recommended_filters(df, min_edge, min_probability, max_implied_probability, min_american_odds=None):
    filtered_df = df.copy()
    min_probability_column = gate_probability_column(filtered_df)
    edge_metric_column = gate_edge_column(filtered_df)
    filtered_df = filtered_df[filtered_df[edge_metric_column] >= min_edge].copy()
    filtered_df = filtered_df[filtered_df[min_probability_column] >= min_probability].copy()

    if len(filtered_df) == 0:
        return filtered_df

    keep_mask = filtered_df.apply(
        lambda row: overconfidence_block_reason(gate_edge_value(row), gate_probability_value(row)) is None,
        axis=1,
    ).astype(bool)
    filtered_df = filtered_df[
        keep_mask
    ].copy()

    if max_implied_probability is not None:
        filtered_df = filtered_df[
            filtered_df["sportsbook_implied_probability_pct"] <= max_implied_probability
        ].copy()

    if min_american_odds is not None and "american_odds" in filtered_df.columns:
        filtered_df["american_odds"] = pd.to_numeric(filtered_df["american_odds"], errors="coerce")
        filtered_df = filtered_df[filtered_df["american_odds"] >= min_american_odds].copy()

    if "data_quality_flag" in filtered_df.columns:
        filtered_df = filtered_df[
            filtered_df["data_quality_flag"].isin(["complete_matchup", "missing_pitcher_split"])
        ].copy()

    if "event_matchup_matches_prediction" in filtered_df.columns:
        filtered_df = filtered_df[
            filtered_df["event_matchup_matches_prediction"].astype(str).str.lower().isin(["true", "1"])
        ].copy()

    if "odds_quality_flag" in filtered_df.columns:
        filtered_df = filtered_df[trusted_odds_mask(filtered_df)].copy()

    for column in REQUIRED_COMPLETE_COLUMNS:
        if column in filtered_df.columns:
            filtered_df = filtered_df[bool_series_is_false(filtered_df[column])].copy()

    filtered_df = apply_lineup_slot_filters(filtered_df, min_probability_column)

    return filtered_df


def build_recommended_markdown(
    report_date,
    picks_df,
    source_rows,
    min_edge,
    min_probability,
    max_implied_probability,
    min_american_odds=None,
):
    probability_metric_column = gate_probability_column(picks_df)
    edge_metric_column = gate_edge_column(picks_df)
    if probability_metric_column == "segment_calibrated_probability_pct":
        min_probability_label = "segment-calibrated hit probability"
    elif probability_metric_column == "blended_hit_probability_pct":
        min_probability_label = "blended hit probability"
    else:
        min_probability_label = "calibrated hit probability"
    edge_label = "segment-calibrated edge" if edge_metric_column == "segment_calibrated_edge_pct" else "blended edge"
    lines = [
        f"# Recommended Batter Hit Picks — {report_date}",
        "",
        "This report is a stricter subset of the daily batter hit card.",
        "",
        "**Important:** This is still a screening report, not betting advice. Manually review odds, lineup status, weather, and late scratches before using any pick.",
        "",
        "## Filters",
        "",
        f"- Minimum {edge_label}: **{min_edge:.1f}%**",
        f"- Minimum {min_probability_label}: **{min_probability:.1f}%**",
        f"- Maximum sportsbook implied probability: **{format_pct(max_implied_probability) if max_implied_probability is not None else 'None'}**",
        f"- Worst acceptable American odds: **{format_odds(min_american_odds) if min_american_odds is not None else 'None'}**",
        "- `data_quality_flag` is `complete_matchup` or `missing_pitcher_split`",
        "- `event_matchup_matches_prediction == True`",
        "- `odds_quality_flag == fresh_pregame`",
        "- No missing batter or pitcher features",
        "- Pitcher-split features may be missing if the overall matchup still shows a strong edge",
        f"- {HIGH_CONFIDENCE_PROBABILITY_PCT:.0f}%+ probability needs {HIGH_CONFIDENCE_MIN_EDGE_PCT:.1f}%+ calibrated edge",
        f"- {EXTREME_CONFIDENCE_PROBABILITY_PCT:.0f}%+ probability needs {EXTREME_CONFIDENCE_MIN_EDGE_PCT:.1f}%+ calibrated edge",
        f"- Batting 7 needs {LINEUP_SLOT_7_MIN_EDGE:.1f}%+ edge and {LINEUP_SLOT_7_MIN_PROBABILITY:.1f}%+ probability",
        f"- Batting 8-9 needs complete matchup data, {LINEUP_SLOT_8_9_MIN_EDGE:.1f}%+ edge, and {LINEUP_SLOT_8_9_MIN_PROBABILITY:.1f}%+ probability",
        "- One best sportsbook row per batter/market/line",
        f"- Portfolio cap: max {PORTFOLIO_MAX_OFFICIAL_PER_TEAM_GAME} official picks per team/game",
        f"- Portfolio cap: max {PORTFOLIO_MAX_OFFICIAL_PER_GAME} official picks per full game",
        f"- The 3rd same-team pick is marked for {PORTFOLIO_THIRD_TEAM_GAME_STAKE_MULTIPLIER:.0%} stake sizing",
        "",
        "## Run QA",
        "",
        f"- Source matched odds rows: **{source_rows}**",
        f"- Recommended pick rows: **{len(picks_df)}**",
        f"- Sportsbooks represented: **{picks_df['sportsbook'].nunique() if len(picks_df) and 'sportsbook' in picks_df.columns else 0}**",
        f"- Max {edge_label}: **{format_pct(picks_df[edge_metric_column].max()) if len(picks_df) else 'N/A'}**",
        f"- Average {edge_label}: **{format_pct(picks_df[edge_metric_column].mean()) if len(picks_df) else 'N/A'}**",
        f"- Average {min_probability_label}: **{format_pct(picks_df[probability_metric_column].mean()) if len(picks_df) else 'N/A'}**",
        "",
    ]

    if len(picks_df) == 0:
        lines.extend(["## Picks", "", "No recommended picks passed the current filters.", ""])
        return "\n".join(lines)

    display_df = picks_df.copy()
    display_df.insert(0, "rank", range(1, len(display_df) + 1))
    display_df["american_odds_display"] = display_df["american_odds"].apply(format_odds)
    display_df["calibrated_hit_probability_display"] = display_df["calibrated_hit_probability_pct"].apply(format_pct)
    if "blended_hit_probability_pct" in display_df.columns:
        display_df["blended_hit_probability_display"] = display_df["blended_hit_probability_pct"].apply(format_pct)
    display_df["sportsbook_implied_probability_display"] = display_df["sportsbook_implied_probability_pct"].apply(format_pct)
    display_df["model_edge_display"] = display_df["model_edge_pct"].apply(format_pct)
    if "raw_model_edge_pct" in display_df.columns:
        display_df["raw_model_edge_display"] = display_df["raw_model_edge_pct"].apply(format_pct)

    display_columns = [
        "rank",
        "batter_name",
        "team",
        "opponent",
        "batting_order",
        "opposing_starting_pitcher_name",
        "sportsbook",
        "american_odds_display",
        "blended_hit_probability_display",
        "calibrated_hit_probability_display",
        "sportsbook_implied_probability_display",
        "model_edge_display",
        "raw_model_edge_display",
        "available_books_count",
        "portfolio_warning",
        "portfolio_stake_multiplier",
        "odds_quality_flag",
    ]
    display_columns = [column for column in display_columns if column in display_df.columns]
    lines.extend(["## Picks", "", markdown_table_from_dataframe(display_df[display_columns]), ""])

    if "other_books" in picks_df.columns:
        other_books_df = picks_df[["batter_name", "team", "opponent", "sportsbook", "other_books"]].copy()
        other_books_df = other_books_df[other_books_df["other_books"].fillna("") != ""]
        if len(other_books_df) > 0:
            lines.extend(["## Other Available Prices", "", markdown_table_from_dataframe(other_books_df), ""])

    return "\n".join(lines)


def create_recommended_batter_hit_picks(
    report_date,
    min_edge,
    min_probability,
    max_implied_probability,
    min_american_odds=None,
):
    source_path = reports_path / f"batter_hit_predictions_with_odds_{report_date}.csv"

    if not source_path.exists():
        raise FileNotFoundError(f"Could not find source odds report: {source_path}")

    source_df = pd.read_csv(source_path)
    if len(source_df) == 0:
        print(f"Source odds report is empty. Writing empty recommended-picks artifacts: {source_path}")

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
        if column in source_df.columns:
            source_df[column] = pd.to_numeric(source_df[column], errors="coerce")

    filtered_df = apply_recommended_filters(
        df=source_df,
        min_edge=min_edge,
        min_probability=min_probability,
        max_implied_probability=max_implied_probability,
        min_american_odds=min_american_odds,
    )
    picks_df = apply_portfolio_controls(dedupe_to_best_pick_rows(filtered_df))

    if len(picks_df) > 0:
        picks_df = picks_df.reindex(columns=PICK_COLUMNS).copy()
    else:
        picks_df = pd.DataFrame(columns=PICK_COLUMNS)

    output_csv_path = reports_path / f"recommended_batter_hit_picks_{report_date}.csv"
    output_md_path = reports_path / f"recommended_batter_hit_picks_{report_date}.md"
    latest_csv_path = reports_path / "latest_recommended_batter_hit_picks.csv"
    latest_md_path = reports_path / "latest_recommended_batter_hit_picks.md"

    if len(picks_df) == 0:
        print("No recommended picks passed the filters. Writing empty CSV with headers.")
    picks_df.to_csv(output_csv_path, index=False)
    output_md_path.write_text(
        build_recommended_markdown(
            report_date=report_date,
            picks_df=picks_df,
            source_rows=len(source_df),
            min_edge=min_edge,
            min_probability=min_probability,
            max_implied_probability=max_implied_probability,
            min_american_odds=min_american_odds,
        )
    )

    copy_latest_recommended_reports(
        output_csv_path,
        output_md_path,
        latest_csv_path,
        latest_md_path,
        source_matched_rows=len(source_df),
    )

    print(f"Source rows: {len(source_df)}")
    print(f"Filtered rows before best-price dedupe: {len(filtered_df)}")
    print(f"Recommended pick rows: {len(picks_df)}")
    print(f"Saved recommended picks CSV to: {output_csv_path}")
    print(f"Saved recommended picks Markdown to: {output_md_path}")
    print(f"Latest recommended picks CSV: {latest_csv_path}")
    print(f"Latest recommended picks Markdown: {latest_md_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=date.today().strftime("%Y-%m-%d"))
    parser.add_argument("--min-edge", type=float, default=DEFAULT_RECOMMENDATION_THRESHOLDS["min_edge_pct"])
    parser.add_argument("--min-probability", type=float, default=DEFAULT_RECOMMENDATION_THRESHOLDS["min_probability_pct"])
    parser.add_argument("--max-implied-probability", type=float, default=DEFAULT_RECOMMENDATION_THRESHOLDS["max_implied_probability_pct"])
    parser.add_argument("--min-american-odds", type=float, default=DEFAULT_RECOMMENDATION_THRESHOLDS["min_american_odds"])
    args = parser.parse_args()

    create_recommended_batter_hit_picks(
        report_date=args.date,
        min_edge=args.min_edge,
        min_probability=args.min_probability,
        max_implied_probability=args.max_implied_probability,
        min_american_odds=args.min_american_odds,
    )
