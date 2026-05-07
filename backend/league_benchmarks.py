from __future__ import annotations

from datetime import date
from functools import lru_cache
from typing import Any

from sqlalchemy import text

from backend.db import engine
from scripts.statcast_math import (
    at_bat_flag_sql,
    barrel_rate_sql,
    expected_ba_rate_sql,
    expected_slg_rate_sql,
    expected_woba_rate_sql,
    hard_hit_rate_sql,
    hit_flag_sql,
)


DEFAULT_LEAGUE_BENCHMARKS = {
    "battingAverage": 0.243,
    "woba": 0.316,
    "xwoba": 0.316,
    "xba": 0.243,
    "xslg": 0.408,
    "avgEv": 88.6,
    "hardHitRate": 0.37,
    "barrelRate": 0.076,
    "hitGameRate": 0.565,
    "launchAngle": 12.5,
}

BENCHMARK_LABELS = {
    "battingAverage": "Batting AVG",
    "woba": "wOBA",
    "xwoba": "xwOBA",
    "xba": "xBA",
    "xslg": "xSLG",
    "avgEv": "Avg EV",
    "hardHitRate": "Hard-hit %",
    "barrelRate": "Barrel %",
    "hitGameRate": "Hit game rate",
    "launchAngle": "Launch angle",
}


def _target_date(value: str | None = None) -> str:
    return value or date.today().isoformat()


def _season_year(target_date: str) -> int:
    return int(str(target_date)[:4])


@lru_cache(maxsize=16)
def _query_league_benchmarks(target_date: str) -> dict[str, float]:
    season_year = _season_year(target_date)
    query = text(
        f"""
        WITH pa AS (
            SELECT
                game_date,
                game_pk,
                batter,
                events,
                woba_value,
                woba_denom,
                estimated_ba_using_speedangle,
                estimated_slg_using_speedangle,
                estimated_woba_using_speedangle,
                launch_speed,
                launch_angle,
                launch_speed_angle
            FROM raw_statcast
            WHERE game_type = 'R'
              AND game_year = :season_year
              AND CAST(game_date AS date) < CAST(:target_date AS date)
              AND batter IS NOT NULL
              AND events IS NOT NULL
        ),
        batter_games AS (
            SELECT
                game_date,
                game_pk,
                batter,
                MAX(CASE WHEN {hit_flag_sql()} THEN 1 ELSE 0 END) AS had_hit
            FROM pa
            GROUP BY game_date, game_pk, batter
        )
        SELECT
            CASE
                WHEN SUM(CASE WHEN {at_bat_flag_sql()} THEN 1 ELSE 0 END) > 0
                THEN SUM(CASE WHEN {hit_flag_sql()} THEN 1 ELSE 0 END)::numeric
                     / SUM(CASE WHEN {at_bat_flag_sql()} THEN 1 ELSE 0 END)
                ELSE NULL
            END AS batting_average,
            CASE WHEN SUM(woba_denom) > 0 THEN SUM(woba_value)::numeric / SUM(woba_denom) ELSE NULL END AS woba,
            {expected_ba_rate_sql()} AS xba,
            {expected_slg_rate_sql()} AS xslg,
            {expected_woba_rate_sql()} AS xwoba,
            AVG(launch_speed) AS avg_ev,
            AVG(launch_angle) AS launch_angle,
            {hard_hit_rate_sql()} AS hard_hit_rate,
            {barrel_rate_sql()} AS barrel_rate,
            (SELECT AVG(had_hit::numeric) FROM batter_games) AS hit_game_rate
        FROM pa;
        """
    )
    with engine.connect() as conn:
        row = conn.execute(query, {"season_year": season_year, "target_date": target_date}).mappings().one()

    return {
        "battingAverage": float(row["batting_average"]) if row["batting_average"] is not None else DEFAULT_LEAGUE_BENCHMARKS["battingAverage"],
        "woba": float(row["woba"]) if row["woba"] is not None else DEFAULT_LEAGUE_BENCHMARKS["woba"],
        "xwoba": float(row["xwoba"]) if row["xwoba"] is not None else DEFAULT_LEAGUE_BENCHMARKS["xwoba"],
        "xba": float(row["xba"]) if row["xba"] is not None else DEFAULT_LEAGUE_BENCHMARKS["xba"],
        "xslg": float(row["xslg"]) if row["xslg"] is not None else DEFAULT_LEAGUE_BENCHMARKS["xslg"],
        "avgEv": float(row["avg_ev"]) if row["avg_ev"] is not None else DEFAULT_LEAGUE_BENCHMARKS["avgEv"],
        "hardHitRate": float(row["hard_hit_rate"]) if row["hard_hit_rate"] is not None else DEFAULT_LEAGUE_BENCHMARKS["hardHitRate"],
        "barrelRate": float(row["barrel_rate"]) if row["barrel_rate"] is not None else DEFAULT_LEAGUE_BENCHMARKS["barrelRate"],
        "hitGameRate": float(row["hit_game_rate"]) if row["hit_game_rate"] is not None else DEFAULT_LEAGUE_BENCHMARKS["hitGameRate"],
        "launchAngle": float(row["launch_angle"]) if row["launch_angle"] is not None else DEFAULT_LEAGUE_BENCHMARKS["launchAngle"],
    }


def league_benchmarks_payload(target_date: str | None = None) -> dict[str, Any]:
    as_of_date = _target_date(target_date)
    try:
        values = _query_league_benchmarks(as_of_date)
        source = "raw_statcast regular-season rows before as_of_date"
        degraded = False
    except Exception:
        values = DEFAULT_LEAGUE_BENCHMARKS.copy()
        source = "configured fallback benchmarks"
        degraded = True

    return {
        "as_of_date": as_of_date,
        "season_year": _season_year(as_of_date),
        "source": source,
        "degraded": degraded,
        "values": values,
        "labels": BENCHMARK_LABELS,
    }
