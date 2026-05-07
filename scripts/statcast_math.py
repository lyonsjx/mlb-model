from __future__ import annotations


NON_AT_BAT_EVENTS = (
    "walk",
    "intent_walk",
    "hit_by_pitch",
    "sac_bunt",
    "sac_fly",
    "catcher_interf",
)

HIT_EVENTS = ("single", "double", "triple", "home_run")
BARREL_FLAG_SQL = "launch_speed_angle = 6"
HARD_HIT_FLAG_SQL = "launch_speed >= 95"


def sql_list(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{value}'" for value in values)


NON_AT_BAT_EVENTS_SQL = sql_list(NON_AT_BAT_EVENTS)
HIT_EVENTS_SQL = sql_list(HIT_EVENTS)


def at_bat_flag_sql(events_column: str = "events") -> str:
    return f"{events_column} NOT IN ({NON_AT_BAT_EVENTS_SQL})"


def hit_flag_sql(events_column: str = "events") -> str:
    return f"{events_column} IN ({HIT_EVENTS_SQL})"


def total_bases_sql(events_column: str = "events") -> str:
    return f"""CASE
        WHEN {events_column} = 'single' THEN 1.0
        WHEN {events_column} = 'double' THEN 2.0
        WHEN {events_column} = 'triple' THEN 3.0
        WHEN {events_column} = 'home_run' THEN 4.0
        ELSE 0.0
    END"""


def expected_ba_component_sql(
    *,
    events_column: str = "events",
    estimated_ba_column: str = "estimated_ba_using_speedangle",
) -> str:
    return f"""CASE
        WHEN {at_bat_flag_sql(events_column)}
        THEN COALESCE(
            {estimated_ba_column},
            CASE WHEN {hit_flag_sql(events_column)} THEN 1.0 ELSE 0.0 END
        )
        ELSE 0.0
    END"""


def expected_slg_component_sql(
    *,
    events_column: str = "events",
    estimated_slg_column: str = "estimated_slg_using_speedangle",
) -> str:
    return f"""CASE
        WHEN {at_bat_flag_sql(events_column)}
        THEN COALESCE(
            {estimated_slg_column},
            {total_bases_sql(events_column)}
        )
        ELSE 0.0
    END"""


def expected_woba_component_sql(
    *,
    woba_denom_column: str = "woba_denom",
    estimated_woba_column: str = "estimated_woba_using_speedangle",
    woba_value_column: str = "woba_value",
) -> str:
    return f"CASE WHEN {woba_denom_column} > 0 THEN COALESCE({estimated_woba_column}, {woba_value_column}, 0.0) ELSE 0.0 END"


def rate_sql(numerator_sql: str, denominator_sql: str) -> str:
    return f"CASE WHEN {denominator_sql} > 0 THEN {numerator_sql}::numeric / {denominator_sql} ELSE NULL END"


def expected_ba_rate_sql(events_column: str = "events") -> str:
    denominator = f"SUM(CASE WHEN {at_bat_flag_sql(events_column)} THEN 1 ELSE 0 END)"
    return rate_sql(f"SUM({expected_ba_component_sql(events_column=events_column)})", denominator)


def expected_slg_rate_sql(events_column: str = "events") -> str:
    denominator = f"SUM(CASE WHEN {at_bat_flag_sql(events_column)} THEN 1 ELSE 0 END)"
    return rate_sql(f"SUM({expected_slg_component_sql(events_column=events_column)})", denominator)


def expected_woba_rate_sql() -> str:
    denominator = "SUM(CASE WHEN woba_denom > 0 THEN woba_denom ELSE 0 END)"
    return rate_sql(f"SUM({expected_woba_component_sql()})", denominator)


def barrel_rate_sql(launch_speed_column: str = "launch_speed", launch_speed_angle_column: str = "launch_speed_angle") -> str:
    numerator = f"SUM(CASE WHEN {launch_speed_angle_column} = 6 THEN 1 ELSE 0 END)"
    denominator = f"COUNT({launch_speed_column})"
    return rate_sql(numerator, denominator)


def hard_hit_rate_sql(launch_speed_column: str = "launch_speed") -> str:
    numerator = f"SUM(CASE WHEN {launch_speed_column} >= 95 THEN 1 ELSE 0 END)"
    denominator = f"COUNT({launch_speed_column})"
    return rate_sql(numerator, denominator)
