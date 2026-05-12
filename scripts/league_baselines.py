from __future__ import annotations

import pandas as pd
from sqlalchemy import text


LEAGUE_BASELINE_COLUMNS = [
    "league_season_woba_before",
    "league_season_xwoba_before",
]


def load_league_woba_baselines(engine, max_game_date) -> pd.DataFrame:
    """
    Build calendar-date league baselines from raw Statcast rows.

    The returned value for a date only uses games before that date, so it is safe for
    walk-forward training, backtests, and same-day prediction.
    """
    max_date = pd.to_datetime(max_game_date, errors="coerce")
    if pd.isna(max_date):
        return pd.DataFrame(columns=["game_date", *LEAGUE_BASELINE_COLUMNS])

    query = """
    SELECT
        game_date::date AS game_date,
        SUM(CASE WHEN woba_denom > 0 THEN COALESCE(woba_value, 0.0) ELSE 0.0 END) AS woba_num,
        SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0.0 END) AS woba_den,
        SUM(
            CASE
                WHEN woba_denom > 0
                THEN COALESCE(estimated_woba_using_speedangle, woba_value, 0.0)
                ELSE 0.0
            END
        ) AS xwoba_num,
        SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0.0 END) AS xwoba_den
    FROM raw_statcast
    WHERE game_type = 'R'
      AND game_date::date <= :max_game_date
    GROUP BY game_date::date
    ORDER BY game_date::date;
    """

    with engine.connect() as conn:
        daily = pd.read_sql(text(query), conn, params={"max_game_date": max_date.date()})

    if len(daily) == 0:
        return pd.DataFrame(columns=["game_date", *LEAGUE_BASELINE_COLUMNS])

    daily = daily.copy()
    daily["game_date"] = pd.to_datetime(daily["game_date"], errors="coerce").dt.normalize()
    daily = daily.dropna(subset=["game_date"]).sort_values("game_date")

    date_index = pd.date_range(daily["game_date"].min(), max_date.normalize(), freq="D")
    daily = (
        daily.set_index("game_date")
        .reindex(date_index, fill_value=0)
        .rename_axis("game_date")
        .reset_index()
    )
    daily["season"] = daily["game_date"].dt.year
    for column in ["woba_num", "woba_den", "xwoba_num", "xwoba_den"]:
        daily[column] = pd.to_numeric(daily[column], errors="coerce").fillna(0.0)

    grouped = daily.groupby("season", sort=False)
    woba_num_before = grouped["woba_num"].cumsum().groupby(daily["season"]).shift(1)
    woba_den_before = grouped["woba_den"].cumsum().groupby(daily["season"]).shift(1)
    xwoba_num_before = grouped["xwoba_num"].cumsum().groupby(daily["season"]).shift(1)
    xwoba_den_before = grouped["xwoba_den"].cumsum().groupby(daily["season"]).shift(1)

    daily["league_season_woba_before"] = woba_num_before.where(woba_den_before > 0) / woba_den_before.where(woba_den_before > 0)
    daily["league_season_xwoba_before"] = xwoba_num_before.where(xwoba_den_before > 0) / xwoba_den_before.where(xwoba_den_before > 0)

    return daily[["game_date", *LEAGUE_BASELINE_COLUMNS]]


def add_league_woba_baselines(df: pd.DataFrame, engine, game_date_column: str = "game_date") -> pd.DataFrame:
    if len(df) == 0 or game_date_column not in df.columns:
        output = df.copy()
        for column in LEAGUE_BASELINE_COLUMNS:
            if column not in output.columns:
                output[column] = pd.NA
        return output

    output = df.copy()
    output[game_date_column] = pd.to_datetime(output[game_date_column], errors="coerce")
    max_game_date = output[game_date_column].max()
    baselines = load_league_woba_baselines(engine, max_game_date)

    if len(baselines) == 0:
        for column in LEAGUE_BASELINE_COLUMNS:
            if column not in output.columns:
                output[column] = pd.NA
        return output

    join_column = "_league_baseline_game_date"
    output[join_column] = output[game_date_column].dt.normalize()
    merged = output.merge(
        baselines.rename(columns={"game_date": join_column}),
        on=join_column,
        how="left",
        suffixes=("", "_league_baseline"),
    )

    for column in LEAGUE_BASELINE_COLUMNS:
        merged_column = f"{column}_league_baseline"
        if merged_column in merged.columns:
            if column in merged.columns:
                merged[column] = merged[column].combine_first(merged[merged_column])
            else:
                merged[column] = merged[merged_column]
            merged = merged.drop(columns=[merged_column])
        elif column not in merged.columns:
            merged[column] = pd.NA

    return merged.drop(columns=[join_column])
