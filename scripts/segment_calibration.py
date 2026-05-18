from __future__ import annotations

from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SEGMENT_CALIBRATION_MAP_PATH = PROJECT_ROOT / "config" / "segment_calibration_map.csv"

PROBABILITY_BUCKET_BINS = [0, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 1.0]
PROBABILITY_BUCKET_LABELS = ["<45", "45-50", "50-55", "55-60", "60-65", "65-70", "70-75", "75+"]

SEGMENT_COLUMN_LEVELS = [
    ["lineup_bucket", "probability_bucket", "data_quality_bucket"],
    ["lineup_bucket", "probability_bucket"],
    ["probability_bucket", "data_quality_bucket"],
    ["probability_bucket"],
    ["lineup_bucket"],
    [],
]


def lineup_bucket(value) -> str:
    numeric_value = pd.to_numeric(pd.Series([value]), errors="coerce").iloc[0]
    if pd.isna(numeric_value):
        return "unknown"
    if numeric_value <= 3:
        return "top_1_3"
    if numeric_value <= 6:
        return "middle_4_6"
    return "bottom_7_9"


def data_quality_bucket(value) -> str:
    text = "" if pd.isna(value) else str(value).strip().lower()
    if text == "complete_matchup":
        return "complete"
    if text == "":
        return "unknown"
    return "incomplete"


def probability_bucket(probability_pct) -> str:
    value = pd.to_numeric(pd.Series([probability_pct]), errors="coerce").iloc[0]
    if pd.isna(value):
        return "unknown"
    bucket = pd.cut(
        pd.Series([float(value) / 100.0]),
        bins=PROBABILITY_BUCKET_BINS,
        labels=PROBABILITY_BUCKET_LABELS,
        include_lowest=True,
    ).iloc[0]
    return "unknown" if pd.isna(bucket) else str(bucket)


def add_segment_columns(df: pd.DataFrame, probability_column: str = "blended_hit_probability_pct") -> pd.DataFrame:
    rows = df.copy()
    rows["lineup_bucket"] = rows.get("batting_order", pd.Series(index=rows.index, dtype="object")).apply(lineup_bucket)
    rows["data_quality_bucket"] = rows.get("data_quality_flag", pd.Series(index=rows.index, dtype="object")).apply(data_quality_bucket)
    rows["probability_bucket"] = rows.get(probability_column, pd.Series(index=rows.index, dtype="object")).apply(probability_bucket)
    return rows


def segment_key(row: pd.Series, columns: list[str]) -> str:
    if not columns:
        return "global"
    return "|".join(str(row.get(column, "unknown")) for column in columns)


def calibration_scope(columns: list[str]) -> str:
    return "global" if not columns else "+".join(columns)


def build_segment_calibration_map(
    df: pd.DataFrame,
    probability_column: str = "blended_probability_pct",
    actual_column: str = "actual_hit",
    min_rows: int = 500,
) -> pd.DataFrame:
    # Default min_rows raised from 75 to 500 (2026-05): small-sample cells with
    # large adjustments (e.g. bottom_7_9|<45 at 92 rows showing +9.09 pp) were
    # overpowering the live calibration step. With a 500-row floor, fine-grained
    # cells that miss the bar fall back to their parent scope at apply time.
    rows = add_segment_columns(df, probability_column=probability_column)
    rows["_probability"] = pd.to_numeric(rows[probability_column], errors="coerce") / 100.0
    rows["_actual"] = pd.to_numeric(rows[actual_column], errors="coerce")
    rows = rows.dropna(subset=["_probability", "_actual"]).copy()

    output_rows = []
    for columns in SEGMENT_COLUMN_LEVELS:
        scope = calibration_scope(columns)
        if columns:
            grouped = rows.groupby(columns, observed=False, dropna=False)
        else:
            grouped = [("global", rows)]

        for group_key, group_df in grouped:
            if len(group_df) < min_rows and columns:
                continue

            if not columns:
                key = "global"
                values = {}
            else:
                group_values = group_key if isinstance(group_key, tuple) else (group_key,)
                values = dict(zip(columns, group_values))
                key = "|".join(str(value) for value in group_values)

            avg_probability = float(group_df["_probability"].mean())
            actual_rate = float(group_df["_actual"].mean())
            output_rows.append(
                {
                    "scope": scope,
                    "segment_key": key,
                    "segment_columns": ",".join(columns),
                    "lineup_bucket": values.get("lineup_bucket", "any"),
                    "probability_bucket": values.get("probability_bucket", "any"),
                    "data_quality_bucket": values.get("data_quality_bucket", "any"),
                    "rows": int(len(group_df)),
                    "avg_probability_pct": round(avg_probability * 100, 2),
                    "actual_hit_rate_pct": round(actual_rate * 100, 2),
                    "calibration_adjustment_pct": round((actual_rate - avg_probability) * 100, 2),
                }
            )

    return pd.DataFrame(output_rows).sort_values(["scope", "segment_key"]).reset_index(drop=True)


def load_segment_calibration_map(path: Path = DEFAULT_SEGMENT_CALIBRATION_MAP_PATH) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def apply_segment_calibration(
    df: pd.DataFrame,
    calibration_map: pd.DataFrame | None = None,
    probability_column: str = "blended_hit_probability_pct",
    min_rows: int = 500,
    shrink_rows: int = 250,
) -> pd.DataFrame:
    # min_rows raised from 75 to 500 (2026-05): if a segment cell has fewer
    # than min_rows samples in the stored map, the row falls back to a coarser
    # parent scope via SEGMENT_COLUMN_LEVELS. This caps the influence of
    # noisy small-sample buckets on live picks.
    rows = add_segment_columns(df, probability_column=probability_column)
    if calibration_map is None:
        calibration_map = load_segment_calibration_map()

    rows["segment_calibrated_probability_pct"] = pd.to_numeric(rows.get(probability_column), errors="coerce")
    rows["segment_calibration_adjustment_pct"] = 0.0
    rows["segment_calibration_scope"] = "none"
    rows["segment_calibration_sample_size"] = 0
    rows["segment_actual_hit_rate_pct"] = pd.NA

    if calibration_map is None or len(calibration_map) == 0:
        return rows

    map_rows = calibration_map.copy()
    map_rows["rows"] = pd.to_numeric(map_rows["rows"], errors="coerce").fillna(0).astype(int)
    map_rows = map_rows[map_rows["rows"] >= min_rows].copy()
    lookup = {
        (row["scope"], row["segment_key"]): row
        for _, row in map_rows.iterrows()
    }

    for index, row in rows.iterrows():
        matched = None
        matched_scope = "none"
        for columns in SEGMENT_COLUMN_LEVELS:
            scope = calibration_scope(columns)
            key = segment_key(row, columns)
            candidate = lookup.get((scope, key))
            if candidate is not None:
                matched = candidate
                matched_scope = scope
                break

        if matched is None:
            continue

        sample_size = int(matched["rows"])
        shrink = sample_size / (sample_size + shrink_rows)
        adjustment = float(matched["calibration_adjustment_pct"]) * shrink
        base_probability = pd.to_numeric(pd.Series([row.get(probability_column)]), errors="coerce").iloc[0]
        if pd.isna(base_probability):
            continue

        rows.at[index, "segment_calibrated_probability_pct"] = round(min(99.0, max(1.0, base_probability + adjustment)), 1)
        rows.at[index, "segment_calibration_adjustment_pct"] = round(adjustment, 1)
        rows.at[index, "segment_calibration_scope"] = matched_scope
        rows.at[index, "segment_calibration_sample_size"] = sample_size
        rows.at[index, "segment_actual_hit_rate_pct"] = matched["actual_hit_rate_pct"]

    return rows
