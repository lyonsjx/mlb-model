from __future__ import annotations

import pandas as pd


DEFAULT_FRESH_PREGAME_MAX_HOURS = 36
DEFAULT_MIN_BOOKS = 3


def parse_bool_series(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().str.lower().isin(["true", "1", "yes", "y"])


def strategy_group_columns(df: pd.DataFrame) -> list[str]:
    columns = [
        "game_date",
        "game_pk",
        "batter_id",
        "join_batter_name",
        "join_team",
        "join_opponent",
        "market",
        "line",
    ]
    return [column for column in columns if column in df.columns]


def add_available_books_count(rows: pd.DataFrame) -> pd.DataFrame:
    output = rows.copy()
    output = output.drop(columns=["available_books_count"], errors="ignore")
    group_columns = strategy_group_columns(output)

    if not group_columns or "sportsbook" not in output.columns:
        output["available_books_count"] = 1
        return output

    book_counts = (
        output.groupby(group_columns, dropna=False)["sportsbook"]
        .nunique()
        .reset_index(name="available_books_count")
    )
    return output.merge(book_counts, how="left", on=group_columns)


def add_odds_quality_flags(
    rows: pd.DataFrame,
    fresh_pregame_max_hours: float = DEFAULT_FRESH_PREGAME_MAX_HOURS,
    min_books: int = DEFAULT_MIN_BOOKS,
) -> pd.DataFrame:
    output = add_available_books_count(rows)

    commence_source = output["commence_time"] if "commence_time" in output.columns else pd.Series(pd.NA, index=output.index)
    last_update_source = output["last_update"] if "last_update" in output.columns else pd.Series(pd.NA, index=output.index)
    commence_time = pd.to_datetime(commence_source, errors="coerce", utc=True)
    last_update = pd.to_datetime(last_update_source, errors="coerce", utc=True)
    output["odds_minutes_before_first_pitch"] = ((commence_time - last_update).dt.total_seconds() / 60).round(1)

    if "is_pregame_odds" in output.columns:
        is_pregame = parse_bool_series(output["is_pregame_odds"])
    else:
        is_pregame = last_update.lt(commence_time)

    missing_timestamp = commence_time.isna() | last_update.isna()
    possible_live = ~missing_timestamp & (~is_pregame | last_update.ge(commence_time))
    stale_pregame = (
        ~missing_timestamp
        & is_pregame
        & output["odds_minutes_before_first_pitch"].gt(float(fresh_pregame_max_hours) * 60)
    )
    thin_market = pd.to_numeric(output["available_books_count"], errors="coerce").fillna(0).lt(min_books)

    output["odds_quality_flag"] = "fresh_pregame"
    output.loc[thin_market, "odds_quality_flag"] = "thin_market"
    output.loc[stale_pregame, "odds_quality_flag"] = "stale_pregame"
    output.loc[possible_live, "odds_quality_flag"] = "possible_live"
    output.loc[missing_timestamp, "odds_quality_flag"] = "missing_timestamp"

    output["odds_quality_reason"] = "Pregame odds with enough book coverage"
    output.loc[thin_market, "odds_quality_reason"] = f"Fewer than {min_books} books for this player price"
    output.loc[stale_pregame, "odds_quality_reason"] = f"Odds last updated more than {fresh_pregame_max_hours:g} hours before first pitch"
    output.loc[possible_live, "odds_quality_reason"] = "Odds update is at or after first pitch"
    output.loc[missing_timestamp, "odds_quality_reason"] = "Missing commence_time or last_update"

    return output


def trusted_odds_mask(rows: pd.DataFrame) -> pd.Series:
    if "odds_quality_flag" not in rows.columns:
        return pd.Series([True] * len(rows), index=rows.index)
    return rows["odds_quality_flag"].astype(str).eq("fresh_pregame")
