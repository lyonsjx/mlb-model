from datetime import date
from pathlib import Path
import argparse

import pandas as pd


project_root = Path(__file__).resolve().parents[1]


def format_pct(value):
    """
    Formats a percentage value from the report.
    """
    if pd.isna(value):
        return "N/A"

    return f"{float(value):.1f}%"


def format_number(value, decimals=3):
    """
    Formats a numeric context value.
    """
    if pd.isna(value):
        return "N/A"

    return f"{float(value):.{decimals}f}"


def format_odds(value):
    """
    Formats American odds.
    """
    if pd.isna(value):
        return "N/A"

    value = int(value)

    if value > 0:
        return f"+{value}"

    return str(value)


def summarize_other_books(row):
    """
    Formats the other available sportsbook prices for a deduplicated player row.
    """
    other_books = row.get("other_books")

    if pd.isna(other_books) or other_books == "":
        return "None"

    return other_books


def build_other_books(group, best_index):
    """
    Builds a compact string of non-best sportsbook prices for one player prop.
    The input group should already contain at most one row per sportsbook.
    """
    other_rows = group.drop(index=best_index).copy()

    if len(other_rows) == 0:
        return ""

    parts = []

    for _, other_row in other_rows.sort_values("model_edge_pct", ascending=False).iterrows():
        parts.append(
            f"{format_odds(other_row['american_odds'])} at {other_row['sportsbook']} "
            f"(blend edge {format_pct(other_row.get('model_edge_pct'))})"
        )

    return "; ".join(parts)


def dedupe_to_best_price(df):
    """
    Keeps one row per player/market/line by selecting the best available sportsbook price.
    The full CSV can still keep every sportsbook row; this is only for the Markdown card.

    Some feeds can return more than one row for the same sportsbook/player/line.
    Before selecting the best overall price, keep only that sportsbook's best edge.
    """
    group_columns = [
        "game_date",
        "batter_name",
        "team",
        "opponent",
        "market",
        "line",
    ]

    best_rows = []

    for _, group in df.groupby(group_columns, dropna=False):
        unique_book_group = (
            group.sort_values("model_edge_pct", ascending=False)
            .drop_duplicates(subset=["sportsbook"], keep="first")
            .copy()
        )

        best_index = unique_book_group["model_edge_pct"].idxmax()
        best_row = unique_book_group.loc[best_index].copy()
        best_row["available_books_count"] = len(unique_book_group)
        best_row["other_books"] = build_other_books(unique_book_group, best_index)
        best_rows.append(best_row)

    if not best_rows:
        return pd.DataFrame(columns=list(df.columns) + ["available_books_count", "other_books"])

    return (
        pd.DataFrame(best_rows)
        .sort_values("model_edge_pct", ascending=False)
        .reset_index(drop=True)
    )


# New QA section builder
def build_run_qa_section(report_date, df, card_df, positive_edges, complete_edges, flagged_edges, min_edge):
    """
    Builds a quick QA section for the top of the daily card.
    """
    latest_quality_report = project_root / "reports" / "latest_sgo_odds_quality.md"
    dated_quality_report = project_root / "reports" / f"sgo_odds_quality_{report_date}.md"

    if "event_matchup_matches_prediction" in df.columns:
        event_validation_passed = bool(df["event_matchup_matches_prediction"].fillna(False).all())
        event_validation_text = "passed" if event_validation_passed else "check required"
        event_validation_false_count = int((~df["event_matchup_matches_prediction"].fillna(False)).sum())
    else:
        event_validation_text = "not available"
        event_validation_false_count = "N/A"

    sportsbook_count = df["sportsbook"].nunique() if "sportsbook" in df.columns else "N/A"
    max_edge = card_df["model_edge_pct"].max() if len(card_df) else None

    lines = [
        "## Run QA",
        "",
        f"- Matched odds rows: **{len(df)}**",
        f"- Unique player/market rows shown on card: **{len(card_df)}**",
        f"- Sportsbooks represented: **{sportsbook_count}**",
        f"- Unique rows with blended edge >= {min_edge:.1f}%: **{len(positive_edges)}**",
        f"- Complete-matchup positive edges: **{len(complete_edges)}**",
        f"- Flagged positive edges: **{len(flagged_edges)}**",
        f"- Max blended edge shown: **{format_pct(max_edge)}**",
        f"- Event matchup validation: **{event_validation_text}**",
        f"- Rows failing event matchup validation in final report: **{event_validation_false_count}**",
        f"- Dated SGO quality report: `{dated_quality_report}`",
        f"- Latest SGO quality report: `{latest_quality_report}`",
        "",
    ]

    return "\n".join(lines)


def row_to_markdown(row, rank=None):
    """
    Converts one report row into a readable Markdown bullet.
    """
    prefix = f"{rank}. " if rank is not None else "- "

    matchup = (
        f"{row['team']} vs {row['opponent']}, "
        f"batting {int(row['batting_order'])} vs {row['opposing_starting_pitcher_name']} "
        f"({row['opposing_starting_pitcher_throws']})"
    )

    handedness = (
        f"batter stand {row['batter_stand']}"
        f" / matchup side {row.get('matchup_batter_stand', row['batter_stand'])}"
    )

    return (
        f"{prefix}**{row['batter_name']}** — {matchup}\n"
        f"   - Best price: **{format_odds(row['american_odds'])}** at {row['sportsbook']} | "
        f"Available books: **{int(row.get('available_books_count', 1))}**\n"
        f"   - Blended probability: **{format_pct(row.get('blended_hit_probability_pct'))}** | "
        f"Model: **{format_pct(row['calibrated_hit_probability_pct'])}** | "
        f"Best implied: **{format_pct(row['sportsbook_implied_probability_pct'])}**\n"
        f"   - Blended edge: **{format_pct(row.get('model_edge_pct'))}** | "
        f"Raw model edge: **{format_pct(row.get('raw_model_edge_pct'))}**\n"
        f"   - Quality: `{row['data_quality_flag']}` | {handedness}\n"
        f"   - Other prices: {summarize_other_books(row)}\n"
        f"   - Context: batter season xwOBA {format_number(row['batter_season_xwoba_before'])}, "
        f"last 7 xwOBA {format_number(row['batter_last_7_games_xwoba'])}, "
        f"pitcher season xwOBA allowed {format_number(row['opp_pitcher_season_xwoba_allowed_before'])}, "
        f"pitcher split xwOBA allowed {format_number(row['pitcher_split_xwoba_allowed_before'])}\n"
    )


def section_from_dataframe(title, description, df, max_rows=10):
    """
    Creates a Markdown section from a DataFrame.
    """
    lines = [f"## {title}", "", description, ""]

    if len(df) == 0:
        lines.append("No rows found.")
        lines.append("")
        return "\n".join(lines)

    for rank, (_, row) in enumerate(df.head(max_rows).iterrows(), start=1):
        lines.append(row_to_markdown(row, rank=rank))

    lines.append("")
    return "\n".join(lines)


def create_daily_batter_hit_card(report_date, min_edge):
    """
    Creates a readable Markdown report from the batter hit odds edge CSV.
    """
    input_path = project_root / "reports" / f"batter_hit_predictions_with_odds_{report_date}.csv"

    if not input_path.exists():
        raise FileNotFoundError(
            f"Odds edge report not found: {input_path}. "
            "Run scripts/add_odds_to_batter_hit_predictions.py first."
        )

    df = pd.read_csv(input_path)

    if len(df) == 0:
        print(f"Odds edge report is empty. Writing an empty daily card: {input_path}")

    df = df.sort_values("model_edge_pct", ascending=False).reset_index(drop=True)
    card_df = dedupe_to_best_price(df)

    positive_edges = card_df[card_df["model_edge_pct"] >= min_edge].copy()
    complete_edges = positive_edges[
        positive_edges["data_quality_flag"] == "complete_matchup"
    ].copy()
    flagged_edges = positive_edges[
        positive_edges["data_quality_flag"] != "complete_matchup"
    ].copy()
    negative_edges = card_df[card_df["model_edge_pct"] < 0].sort_values("model_edge_pct").copy()

    output_path = project_root / "reports" / f"daily_batter_hit_card_{report_date}.md"

    lines = [
        f"# Daily Batter Hit Card — {report_date}",
        "",
        "This report ranks batter over 0.5 hit props by blended model/market edge.",
        "",
        "**Important:** This is a screening report, not betting advice. Large edges should be checked manually, especially when the data-quality flag is not `complete_matchup`.",
        "",
        build_run_qa_section(
            report_date=report_date,
            df=df,
            card_df=card_df,
            positive_edges=positive_edges,
            complete_edges=complete_edges,
            flagged_edges=flagged_edges,
            min_edge=min_edge,
        ),
    ]

    lines.append(
        section_from_dataframe(
            title="Best Complete-Matchup Edges",
            description="These are the cleaner rows where the key batter and pitcher context fields are present.",
            df=complete_edges,
            max_rows=12,
        )
    )

    lines.append(
        section_from_dataframe(
            title="High Edge but Flagged",
            description="These rows have positive edge, but at least one key batter/pitcher feature is missing. Treat them as lower confidence.",
            df=flagged_edges,
            max_rows=12,
        )
    )

    lines.append(
        section_from_dataframe(
            title="Most Overpriced by Model",
            description="These props have the largest negative blended edge in the current odds file.",
            df=negative_edges,
            max_rows=10,
        )
    )

    output_path.write_text("\n".join(lines))

    print(f"Created daily batter hit card: {output_path}")
    print(f"Matched odds rows: {len(df)}")
    print(f"Unique player/market rows shown on card: {len(card_df)}")
    print(f"Complete-matchup positive edges: {len(complete_edges)}")
    print(f"Flagged positive edges: {len(flagged_edges)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--date",
        default=date.today().strftime("%Y-%m-%d"),
        help="Report date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--min-edge",
        type=float,
        default=3.0,
        help="Minimum blended edge percentage for positive-edge sections. Defaults to 3.0.",
    )
    args = parser.parse_args()

    create_daily_batter_hit_card(args.date, args.min_edge)
