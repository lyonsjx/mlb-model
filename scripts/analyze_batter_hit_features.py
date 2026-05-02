

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = PROJECT_ROOT / "reports"
DEFAULT_INPUT_PATH = REPORTS_DIR / "latest_batter_hit_prediction_results.csv"
DEFAULT_OUTPUT_PATH = REPORTS_DIR / "feature_analysis_latest.csv"
DEFAULT_MARKDOWN_PATH = REPORTS_DIR / "feature_analysis_latest.md"

TARGET_COLUMN = "actual_hit"
EXCLUDE_COLUMNS = {
    "actual_hit",
    "game_date",
    "batter_id",
    "batter_name",
    "team",
    "opponent",
    "sportsbook",
    "market",
    "data_quality_flag",
    "event_matchup_matches_prediction",
}


def safe_read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Input file not found: {path}")
    return pd.read_csv(path)


def coerce_target(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series.astype(int)
    return pd.to_numeric(series, errors="coerce")


def analyze_numeric_features(df: pd.DataFrame) -> pd.DataFrame:
    if TARGET_COLUMN not in df.columns:
        raise ValueError(f"Required target column not found: {TARGET_COLUMN}")

    target = coerce_target(df[TARGET_COLUMN])
    valid_target_mask = target.notna()
    target = target.loc[valid_target_mask]
    working_df = df.loc[valid_target_mask].copy()

    numeric_candidates = []
    for column in working_df.columns:
        if column in EXCLUDE_COLUMNS:
            continue
        numeric_series = pd.to_numeric(working_df[column], errors="coerce")
        non_null_count = int(numeric_series.notna().sum())
        unique_count = int(numeric_series.nunique(dropna=True))
        if non_null_count == 0 or unique_count <= 1:
            continue
        numeric_candidates.append(column)

    rows = []
    for column in numeric_candidates:
        feature = pd.to_numeric(working_df[column], errors="coerce")
        valid_mask = feature.notna() & target.notna()
        sample_size = int(valid_mask.sum())

        if sample_size < 25:
            continue

        feature_valid = feature.loc[valid_mask]
        target_valid = target.loc[valid_mask]

        correlation = float(feature_valid.corr(target_valid))
        abs_correlation = abs(correlation) if not np.isnan(correlation) else np.nan

        hit_mean = float(feature_valid.loc[target_valid == 1].mean()) if (target_valid == 1).any() else np.nan
        no_hit_mean = float(feature_valid.loc[target_valid == 0].mean()) if (target_valid == 0).any() else np.nan
        mean_gap = hit_mean - no_hit_mean if not np.isnan(hit_mean) and not np.isnan(no_hit_mean) else np.nan

        rows.append(
            {
                "feature": column,
                "sample_size": sample_size,
                "non_null_pct": round(sample_size / len(working_df) * 100, 1),
                "correlation_with_actual_hit": correlation,
                "abs_correlation_with_actual_hit": abs_correlation,
                "mean_when_hit": hit_mean,
                "mean_when_no_hit": no_hit_mean,
                "mean_gap_hit_minus_no_hit": mean_gap,
            }
        )

    if not rows:
        return pd.DataFrame(
            columns=[
                "feature",
                "sample_size",
                "non_null_pct",
                "correlation_with_actual_hit",
                "abs_correlation_with_actual_hit",
                "mean_when_hit",
                "mean_when_no_hit",
                "mean_gap_hit_minus_no_hit",
            ]
        )

    results_df = pd.DataFrame(rows).sort_values(
        by=["abs_correlation_with_actual_hit", "sample_size"],
        ascending=[False, False],
    )
    return results_df.reset_index(drop=True)


def write_markdown_report(results_df: pd.DataFrame, markdown_path: Path, source_path: Path) -> None:
    lines = []
    lines.append("# Batter Hit Feature Analysis")
    lines.append("")
    lines.append(f"Source file: `{source_path}`")
    lines.append("")

    if results_df.empty:
        lines.append("No usable numeric features were found.")
    else:
        lines.append(f"Features analyzed: {len(results_df)}")
        lines.append("")
        lines.append("## Top Features by Absolute Correlation")
        lines.append("")
        lines.append("| Feature | Sample Size | Non-null % | Corr | Abs Corr | Mean When Hit | Mean When No Hit | Gap |")
        lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")

        for _, row in results_df.head(20).iterrows():
            lines.append(
                "| {feature} | {sample_size} | {non_null_pct:.1f}% | {corr:.4f} | {abs_corr:.4f} | {hit_mean:.4f} | {no_hit_mean:.4f} | {gap:.4f} |".format(
                    feature=row["feature"],
                    sample_size=int(row["sample_size"]),
                    non_null_pct=float(row["non_null_pct"]),
                    corr=float(row["correlation_with_actual_hit"]),
                    abs_corr=float(row["abs_correlation_with_actual_hit"]),
                    hit_mean=float(row["mean_when_hit"]),
                    no_hit_mean=float(row["mean_when_no_hit"]),
                    gap=float(row["mean_gap_hit_minus_no_hit"]),
                )
            )

    markdown_path.write_text("\n".join(lines))


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze numeric batter hit model features against actual hit results.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH, help="CSV file containing evaluated batter hit rows.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="Where to save the ranked feature analysis CSV.")
    parser.add_argument("--markdown", type=Path, default=DEFAULT_MARKDOWN_PATH, help="Where to save the markdown summary report.")
    args = parser.parse_args()

    df = safe_read_csv(args.input)
    results_df = analyze_numeric_features(df)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    results_df.to_csv(args.output, index=False)
    write_markdown_report(results_df, args.markdown, args.input)

    print("Saved feature analysis CSV to:", args.output)
    print("Saved feature analysis markdown to:", args.markdown)

    if results_df.empty:
        print("No usable numeric features found.")
        return

    print("\nTop 15 features by absolute correlation")
    print("=" * 100)
    print(
        results_df.head(15)[
            [
                "feature",
                "sample_size",
                "non_null_pct",
                "correlation_with_actual_hit",
                "abs_correlation_with_actual_hit",
                "mean_gap_hit_minus_no_hit",
            ]
        ].to_string(index=False)
    )


if __name__ == "__main__":
    main()