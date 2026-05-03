from __future__ import annotations

from pathlib import Path
import math
import shutil
import sys

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORTS_PATH = PROJECT_ROOT / "reports"

sys.path.append(str(PROJECT_ROOT))

from scripts.create_model_quality_audit import load_evaluation_rows, markdown_table


MODEL_WEIGHTS = [0.0, 0.25, 0.5, 0.75, 1.0]
EDGE_THRESHOLDS = [0, 3, 6, 9, 12]
MIN_TRAIN_DATES = 3


def safe_log_loss(probability: pd.Series, actual: pd.Series) -> float:
    clipped_probability = probability.clip(lower=1e-6, upper=1 - 1e-6)
    return -(
        actual * clipped_probability.apply(math.log)
        + (1 - actual) * (1 - clipped_probability).apply(math.log)
    ).mean()


def brier_score(probability: pd.Series, actual: pd.Series) -> float:
    return ((probability - actual) ** 2).mean()


def format_value(value, decimals=1):
    if value is None or pd.isna(value):
        return None
    return round(float(value), decimals)


def blend_probability(model_probability: pd.Series, market_probability: pd.Series, model_weight: float) -> pd.Series:
    return (model_probability * model_weight) + (market_probability * (1 - model_weight))


def prepare_backtest_rows(rows: pd.DataFrame) -> pd.DataFrame:
    df = rows.copy()

    if "model_probability" not in df.columns:
        df["model_probability"] = pd.to_numeric(df["calibrated_hit_probability_pct"], errors="coerce") / 100
    else:
        df["model_probability"] = pd.to_numeric(df["model_probability"], errors="coerce")

    df["market_probability"] = pd.to_numeric(df["sportsbook_implied_probability_pct"], errors="coerce") / 100
    df["actual_hit"] = pd.to_numeric(df["actual_hit"], errors="coerce")
    df["unit_profit"] = pd.to_numeric(df["unit_profit"], errors="coerce")
    df["evaluation_date"] = pd.to_datetime(df["evaluation_date"])

    return df.dropna(
        subset=[
            "evaluation_date",
            "actual_hit",
            "unit_profit",
            "model_probability",
            "market_probability",
        ]
    ).copy()


def add_blend_columns(df: pd.DataFrame, weights: list[float] = MODEL_WEIGHTS) -> pd.DataFrame:
    rows = df.copy()
    for weight in weights:
        column = blend_column_name(weight)
        rows[column] = blend_probability(rows["model_probability"], rows["market_probability"], weight)
    return rows


def blend_column_name(model_weight: float) -> str:
    return f"blend_model_{int(model_weight * 100)}"


def summarize_probability_model(df: pd.DataFrame, probability_column: str, label: str) -> dict:
    if len(df) == 0:
        return {
            "model": label,
            "rows": 0,
            "hit_rate_pct": None,
            "avg_probability_pct": None,
            "calibration_error_pct": None,
            "brier_score": None,
            "log_loss": None,
        }

    actual = df["actual_hit"]
    probability = df[probability_column]
    hit_rate = actual.mean()
    avg_probability = probability.mean()

    return {
        "model": label,
        "rows": len(df),
        "hit_rate_pct": format_value(hit_rate * 100),
        "avg_probability_pct": format_value(avg_probability * 100),
        "calibration_error_pct": format_value((hit_rate - avg_probability) * 100),
        "brier_score": format_value(brier_score(probability, actual), 4),
        "log_loss": format_value(safe_log_loss(probability, actual), 4),
    }


def optimize_blend_weight(train_df: pd.DataFrame, weights: list[float] = MODEL_WEIGHTS) -> float:
    scored_weights = []
    for weight in weights:
        probability = blend_probability(train_df["model_probability"], train_df["market_probability"], weight)
        scored_weights.append((brier_score(probability, train_df["actual_hit"]), weight))

    scored_weights.sort(key=lambda item: (item[0], item[1]))
    return scored_weights[0][1]


def rolling_blend_backtest(df: pd.DataFrame, min_train_dates: int = MIN_TRAIN_DATES) -> tuple[pd.DataFrame, pd.DataFrame]:
    dates = sorted(df["evaluation_date"].dropna().dt.date.unique())
    tested_frames = []
    daily_rows = []

    for index in range(min_train_dates, len(dates)):
        test_date = dates[index]
        train_dates = set(dates[:index])

        train_df = df[df["evaluation_date"].dt.date.isin(train_dates)].copy()
        test_df = df[df["evaluation_date"].dt.date == test_date].copy()
        if len(train_df) == 0 or len(test_df) == 0:
            continue

        weight = optimize_blend_weight(train_df)
        test_df["rolling_blend_probability"] = blend_probability(
            test_df["model_probability"],
            test_df["market_probability"],
            weight,
        )
        test_df["rolling_blend_model_weight"] = weight
        tested_frames.append(test_df)

        model_summary = summarize_probability_model(test_df, "model_probability", "model")
        market_summary = summarize_probability_model(test_df, "market_probability", "market")
        blend_summary = summarize_probability_model(test_df, "rolling_blend_probability", "rolling_blend")

        daily_rows.append(
            {
                "test_date": test_date.isoformat(),
                "train_dates": len(train_dates),
                "rows": len(test_df),
                "chosen_model_weight": weight,
                "model_brier": model_summary["brier_score"],
                "market_brier": market_summary["brier_score"],
                "rolling_blend_brier": blend_summary["brier_score"],
                "model_log_loss": model_summary["log_loss"],
                "market_log_loss": market_summary["log_loss"],
                "rolling_blend_log_loss": blend_summary["log_loss"],
            }
        )

    if tested_frames:
        tested_df = pd.concat(tested_frames, ignore_index=True, sort=False)
    else:
        tested_df = pd.DataFrame()

    return tested_df, pd.DataFrame(daily_rows)


def strategy_group_columns(df: pd.DataFrame) -> list[str]:
    preferred_columns = [
        "evaluation_date",
        "game_date",
        "join_batter_id",
        "join_batter_name",
        "join_team",
        "join_opponent",
        "join_market",
        "join_line",
    ]
    return [column for column in preferred_columns if column in df.columns]


def best_edge_rows(df: pd.DataFrame, probability_column: str) -> pd.DataFrame:
    rows = df.copy()
    rows["_strategy_probability"] = rows[probability_column]
    rows["_strategy_edge_pct"] = (rows["_strategy_probability"] - rows["market_probability"]) * 100

    group_columns = strategy_group_columns(rows)
    return (
        rows.sort_values("_strategy_edge_pct", ascending=False)
        .drop_duplicates(subset=group_columns, keep="first")
        .copy()
    )


def summarize_betting_strategy(df: pd.DataFrame, probability_column: str, label: str, edge_threshold: float) -> dict:
    best_df = best_edge_rows(df, probability_column)
    selected_df = best_df[best_df["_strategy_edge_pct"] >= edge_threshold].copy()

    if len(selected_df) == 0:
        return {
            "strategy": label,
            "edge_threshold_pct": edge_threshold,
            "rows": 0,
            "hit_rate_pct": None,
            "avg_probability_pct": None,
            "avg_implied_probability_pct": None,
            "avg_edge_pct": None,
            "unit_profit": None,
            "roi_pct": None,
        }

    unit_profit = selected_df["unit_profit"].sum()
    return {
        "strategy": label,
        "edge_threshold_pct": edge_threshold,
        "rows": len(selected_df),
        "hit_rate_pct": format_value(selected_df["actual_hit"].mean() * 100),
        "avg_probability_pct": format_value(selected_df["_strategy_probability"].mean() * 100),
        "avg_implied_probability_pct": format_value(selected_df["market_probability"].mean() * 100),
        "avg_edge_pct": format_value(selected_df["_strategy_edge_pct"].mean()),
        "unit_profit": format_value(unit_profit, 2),
        "roi_pct": format_value(unit_profit / len(selected_df) * 100),
    }


def build_probability_summary(df: pd.DataFrame, rolling_test_df: pd.DataFrame) -> pd.DataFrame:
    rows = [
        summarize_probability_model(df, "market_probability", "sportsbook_implied"),
        summarize_probability_model(df, "model_probability", "saved_model_prediction"),
    ]

    for weight in MODEL_WEIGHTS:
        column = blend_column_name(weight)
        rows.append(summarize_probability_model(df, column, f"fixed_blend_model_weight_{weight:.2f}"))

    if len(rolling_test_df) > 0:
        rows.extend(
            [
                summarize_probability_model(rolling_test_df, "market_probability", "rolling_test_sportsbook_implied"),
                summarize_probability_model(rolling_test_df, "model_probability", "rolling_test_saved_model_prediction"),
                summarize_probability_model(rolling_test_df, "rolling_blend_probability", "rolling_test_best_prior_blend"),
            ]
        )

    return pd.DataFrame(rows)


def build_betting_summary(df: pd.DataFrame, rolling_test_df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    strategy_columns = [
        ("saved_model_prediction", "model_probability"),
        ("blend_25_model_75_market", blend_column_name(0.25)),
        ("blend_50_model_50_market", blend_column_name(0.5)),
        ("blend_75_model_25_market", blend_column_name(0.75)),
    ]

    for label, column in strategy_columns:
        for threshold in EDGE_THRESHOLDS:
            rows.append(summarize_betting_strategy(df, column, label, threshold))

    if len(rolling_test_df) > 0:
        for threshold in EDGE_THRESHOLDS:
            rows.append(
                summarize_betting_strategy(
                    rolling_test_df,
                    "rolling_blend_probability",
                    "rolling_best_prior_blend",
                    threshold,
                )
            )

    return pd.DataFrame(rows)


def build_report_lines(
    source_df: pd.DataFrame,
    probability_df: pd.DataFrame,
    daily_rolling_df: pd.DataFrame,
    betting_df: pd.DataFrame,
    output_csv_path: Path,
) -> list[str]:
    probability_display = probability_df.sort_values("brier_score").copy()
    viable_betting_df = betting_df[betting_df["rows"] > 0].copy()
    betting_display = viable_betting_df.sort_values(["roi_pct", "rows"], ascending=[False, False]).head(20)

    if len(probability_display) > 0:
        best_probability_row = probability_display.iloc[0]
        best_probability_note = (
            f"Best probability Brier score is **{best_probability_row['model']}** "
            f"at **{best_probability_row['brier_score']}**."
        )
    else:
        best_probability_note = "No probability rows were available."

    if len(betting_display) > 0:
        best_betting_row = betting_display.iloc[0]
        best_betting_note = (
            f"Best historical ROI row is **{best_betting_row['strategy']}** "
            f"at edge >= **{best_betting_row['edge_threshold_pct']}%**, "
            f"with **{best_betting_row['rows']}** bets and **{best_betting_row['roi_pct']}%** ROI."
        )
    else:
        best_betting_note = "No positive-edge betting rows were available."

    dates = sorted(source_df["evaluation_date"].dt.date.unique())

    return [
        "# Model vs Market Blend Backtest",
        "",
        "This report compares saved batter-hit model predictions, sportsbook implied probability, and simple model/market blends on settled prediction rows.",
        "",
        "## Executive Read",
        "",
        f"- {best_probability_note}",
        f"- {best_betting_note}",
        "- Treat ROI rows as directional until the settled sample is much larger.",
        "",
        "## Data Scanned",
        "",
        f"- Evaluated odds rows: **{len(source_df)}**",
        f"- Evaluation dates: **{len(dates)}**",
        f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
        f"- Output CSV: `{output_csv_path.relative_to(PROJECT_ROOT)}`",
        "",
        "## Probability Accuracy",
        "",
        markdown_table(probability_display),
        "",
        "## Rolling Prior-Date Blend",
        "",
        markdown_table(daily_rolling_df),
        "",
        "## Betting Thresholds",
        "",
        markdown_table(betting_display),
        "",
        "## Next Actions",
        "",
        "1. Keep collecting settled outcomes so rolling blend weights stabilize.",
        "2. If model/market blends beat the pure model, use the blend probability for edge ranking.",
        "3. If high-edge ROI remains weak, raise the recommendation threshold or add segment-specific shrinkage.",
        "",
    ]


def copy_latest_report(source_path: Path, latest_path: Path) -> None:
    if source_path.exists():
        shutil.copy2(source_path, latest_path)


def create_model_market_blend_backtest() -> None:
    REPORTS_PATH.mkdir(exist_ok=True)

    source_df = prepare_backtest_rows(load_evaluation_rows())
    source_df = add_blend_columns(source_df)
    rolling_test_df, daily_rolling_df = rolling_blend_backtest(source_df)

    probability_df = build_probability_summary(source_df, rolling_test_df)
    betting_df = build_betting_summary(source_df, rolling_test_df)

    summary_csv_path = REPORTS_PATH / "model_market_blend_backtest.csv"
    report_md_path = REPORTS_PATH / "model_market_blend_backtest.md"
    latest_report_md_path = REPORTS_PATH / "latest_model_market_blend_backtest.md"

    combined_df = pd.concat(
        [
            probability_df.assign(summary_type="probability_accuracy"),
            daily_rolling_df.assign(summary_type="rolling_daily"),
            betting_df.assign(summary_type="betting_threshold"),
        ],
        ignore_index=True,
        sort=False,
    )
    combined_df.to_csv(summary_csv_path, index=False)

    lines = build_report_lines(source_df, probability_df, daily_rolling_df, betting_df, summary_csv_path)
    report_md_path.write_text("\n".join(lines), encoding="utf-8")
    copy_latest_report(report_md_path, latest_report_md_path)

    print(f"Wrote blend backtest CSV: {summary_csv_path}")
    print(f"Wrote blend backtest report: {report_md_path}")


if __name__ == "__main__":
    create_model_market_blend_backtest()
