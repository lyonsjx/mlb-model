from __future__ import annotations

import argparse
from pathlib import Path
import math
import shutil
import sys

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPORTS_PATH = PROJECT_ROOT / "reports"

sys.path.append(str(PROJECT_ROOT))

from scripts.create_model_quality_audit import load_evaluation_rows, markdown_table
from scripts.model_lab_utils import (
    DEFAULT_HOLDOUT_START,
    DEFAULT_MODEL_PATH,
    DEFAULT_ODDS_DIR,
    load_historical_model_market_rows,
)


MODEL_WEIGHTS = [round(index / 20, 2) for index in range(21)]
EDGE_THRESHOLDS = [0, 3, 6, 9, 12]
MIN_TRAIN_DATES = 3
DEFAULT_VALIDATION_START = "2026-03-18"


SKIP_REASON_MARKERS = [
    "no historical odds rows",
    "no historical odds",
    "no usable rows",
    "no odds rows",
    "no rows found",
    "no historical odds rows matched",
]

LIVE_ODDS_TRANSIENT_MARKERS = [
    "429",
    "rate limit",
    "rate-limit",
    "cooldown",
    "sportsgameodds",
    "sgo",
]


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

    if "market_probability" not in df.columns:
        df["market_probability"] = pd.to_numeric(df["sportsbook_implied_probability_pct"], errors="coerce") / 100
    else:
        df["market_probability"] = pd.to_numeric(df["market_probability"], errors="coerce")

    df["actual_hit"] = pd.to_numeric(df["actual_hit"], errors="coerce")
    df["unit_profit"] = pd.to_numeric(df["unit_profit"], errors="coerce")

    if "evaluation_date" not in df.columns and "game_date" in df.columns:
        df["evaluation_date"] = df["game_date"]
    df["evaluation_date"] = pd.to_datetime(df["evaluation_date"], errors="coerce")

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


def summarize_blend_weight(df: pd.DataFrame, model_weight: float, split_label: str) -> dict:
    if len(df) == 0:
        return {
            "split": split_label,
            "model_weight": model_weight,
            "market_weight": round(1 - model_weight, 2),
            "rows": 0,
            "hit_rate_pct": None,
            "avg_probability_pct": None,
            "calibration_error_pct": None,
            "brier_score": None,
            "log_loss": None,
            "edge_3_bets": 0,
            "edge_3_roi_pct": None,
            "edge_6_bets": 0,
            "edge_6_roi_pct": None,
        }

    rows = df.copy()
    probability_column = "_blend_probability"
    rows[probability_column] = blend_probability(
        rows["model_probability"],
        rows["market_probability"],
        model_weight,
    )
    probability_summary = summarize_probability_model(
        rows,
        probability_column,
        f"blend_model_weight_{model_weight:.2f}",
    )
    edge_3 = summarize_betting_strategy(rows, probability_column, f"blend_model_weight_{model_weight:.2f}", 3)
    edge_6 = summarize_betting_strategy(rows, probability_column, f"blend_model_weight_{model_weight:.2f}", 6)

    return {
        "split": split_label,
        "model_weight": model_weight,
        "market_weight": round(1 - model_weight, 2),
        "rows": probability_summary["rows"],
        "hit_rate_pct": probability_summary["hit_rate_pct"],
        "avg_probability_pct": probability_summary["avg_probability_pct"],
        "calibration_error_pct": probability_summary["calibration_error_pct"],
        "brier_score": probability_summary["brier_score"],
        "log_loss": probability_summary["log_loss"],
        "edge_3_bets": edge_3["rows"],
        "edge_3_roi_pct": edge_3["roi_pct"],
        "edge_6_bets": edge_6["rows"],
        "edge_6_roi_pct": edge_6["roi_pct"],
    }


def build_blend_weight_validation_summary(
    df: pd.DataFrame,
    validation_start: str = DEFAULT_VALIDATION_START,
    weights: list[float] = MODEL_WEIGHTS,
) -> pd.DataFrame:
    validation_start_ts = pd.Timestamp(validation_start)
    train_df = df[df["evaluation_date"] < validation_start_ts].copy()
    validation_df = df[df["evaluation_date"] >= validation_start_ts].copy()

    rows = []
    for weight in weights:
        rows.append(summarize_blend_weight(train_df, weight, "train"))
        rows.append(summarize_blend_weight(validation_df, weight, "validation"))

    return pd.DataFrame(rows)


def choose_probability_weight(validation_summary_df: pd.DataFrame) -> dict | None:
    validation_rows = validation_summary_df[
        (validation_summary_df["split"] == "validation")
        & (validation_summary_df["rows"] > 0)
        & (validation_summary_df["model_weight"] > 0)
    ].copy()
    if len(validation_rows) == 0:
        return None

    validation_rows["_abs_calibration_error_pct"] = validation_rows["calibration_error_pct"].abs()
    validation_rows = validation_rows.sort_values(
        ["brier_score", "log_loss", "_abs_calibration_error_pct", "model_weight"],
        ascending=[True, True, True, True],
    )
    return validation_rows.iloc[0].drop(labels=["_abs_calibration_error_pct"]).to_dict()


def choose_edge_weight(validation_summary_df: pd.DataFrame, edge_column: str = "edge_3_roi_pct") -> dict | None:
    validation_rows = validation_summary_df[
        (validation_summary_df["split"] == "validation")
        & (validation_summary_df["model_weight"] > 0)
        & (validation_summary_df["edge_3_bets"] >= 30)
    ].copy()
    if len(validation_rows) == 0:
        return None

    validation_rows = validation_rows.sort_values(
        [edge_column, "edge_3_bets", "brier_score"],
        ascending=[False, False, True],
    )
    return validation_rows.iloc[0].to_dict()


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
    validation_weight_df: pd.DataFrame,
    output_csv_path: Path,
    source_label: str,
    model_label: str | None,
    validation_start: str,
) -> list[str]:
    probability_display = probability_df.sort_values("brier_score").copy()
    viable_betting_df = betting_df[betting_df["rows"] > 0].copy()
    betting_display = viable_betting_df.sort_values(["roi_pct", "rows"], ascending=[False, False]).head(20)
    validation_display = validation_weight_df[
        validation_weight_df["split"] == "validation"
    ].sort_values(["brier_score", "log_loss"]).head(15)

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

    probability_weight = choose_probability_weight(validation_weight_df)
    edge_weight = choose_edge_weight(validation_weight_df)
    if probability_weight:
        probability_weight_note = (
            f"Best validation probability blend is **{probability_weight['model_weight']:.2f} model / "
            f"{probability_weight['market_weight']:.2f} market**, with Brier "
            f"**{probability_weight['brier_score']}**."
        )
    else:
        probability_weight_note = "No validation blend weight was available."

    if edge_weight:
        edge_weight_note = (
            f"Best validation edge-3 ROI blend is **{edge_weight['model_weight']:.2f} model / "
            f"{edge_weight['market_weight']:.2f} market**, with **{edge_weight['edge_3_bets']}** bets "
            f"and **{edge_weight['edge_3_roi_pct']}%** ROI."
        )
    else:
        edge_weight_note = "No validation edge blend reached the minimum bet count."

    dates = sorted(source_df["evaluation_date"].dt.date.unique())

    return [
        "# Model vs Market Blend Backtest",
        "",
        "This report compares batter-hit model predictions, sportsbook implied probability, and model/market blend weights.",
        "",
        "## Executive Read",
        "",
        f"- {probability_weight_note}",
        f"- {edge_weight_note}",
        f"- {best_probability_note}",
        f"- {best_betting_note}",
        "- Prefer the probability blend for calibration. Treat ROI rows as directional because historical odds can contain stale or unusually soft prices.",
        "",
        "## Data Scanned",
        "",
        f"- Source: **{source_label}**",
        f"- Model mode: **{model_label or 'saved daily evaluation files'}**",
        f"- Validation start: **{validation_start}**",
        f"- Evaluated odds rows: **{len(source_df)}**",
        f"- Evaluation dates: **{len(dates)}**",
        f"- Date span: **{dates[0].isoformat()} to {dates[-1].isoformat()}**" if dates else "- Date span: **N/A**",
        f"- Output CSV: `{output_csv_path.relative_to(PROJECT_ROOT)}`",
        "",
        "## Validation Blend Weights",
        "",
        markdown_table(validation_display),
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
        "1. Use the validation probability winner as the production blend candidate.",
        "2. Keep edge thresholds separate from blend calibration; a market-heavy blend can be better calibrated while producing fewer edges.",
        "3. Re-run this after each historical odds refresh or model retrain before changing live pick rules.",
        "",
    ]


def copy_latest_report(source_path: Path, latest_path: Path) -> None:
    if source_path.exists():
        shutil.copy2(source_path, latest_path)


def is_skip_reason(error: Exception) -> bool:
    message = str(error).lower()
    return any(marker in message for marker in SKIP_REASON_MARKERS)


def is_live_odds_transient_error(error: Exception) -> bool:
    message = str(error).lower()
    return any(marker in message for marker in LIVE_ODDS_TRANSIENT_MARKERS)


def write_skipped_report(
    *,
    reason: str,
    source_label: str,
    model_label: str | None,
    validation_start: str,
    warnings: list[str] | None = None,
) -> None:
    summary_csv_path = REPORTS_PATH / "model_market_blend_backtest.csv"
    report_md_path = REPORTS_PATH / "model_market_blend_backtest.md"
    latest_report_md_path = REPORTS_PATH / "latest_model_market_blend_backtest.md"

    pd.DataFrame(
        [
            {
                "summary_type": "skipped",
                "source": source_label,
                "model": model_label or "N/A",
                "rows": 0,
                "reason": reason,
            }
        ]
    ).to_csv(summary_csv_path, index=False)

    lines = [
        "# Model vs Market Blend Backtest",
        "",
        "Status: skipped",
        "",
        "## Executive Read",
        "",
        "- No usable rows were available, so the model/market blend backtest was skipped without failing the retrain.",
        f"- Reason: {reason}",
        "",
        "## Data Scanned",
        "",
        f"- Source: **{source_label}**",
        f"- Model mode: **{model_label or 'N/A'}**",
        f"- Validation start: **{validation_start}**",
        "- Evaluated odds rows: **0**",
        f"- Output CSV: `{summary_csv_path.relative_to(PROJECT_ROOT)}`",
    ]

    if warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in warnings)

    report_md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    copy_latest_report(report_md_path, latest_report_md_path)
    print(f"Skipping model-market blend backtest: {reason}")
    print(f"Wrote skip CSV: {summary_csv_path}")
    print(f"Wrote skip report: {report_md_path}")


def load_source_rows(args) -> tuple[pd.DataFrame, str | None, str, list[str]]:
    warnings: list[str] = []
    if args.source == "historical":
        try:
            matched_rows, model_label = load_historical_model_market_rows(
                odds_dir=Path(args.odds_dir),
                model_path=Path(args.model_path),
                holdout_start=args.holdout_start,
                include_live_odds=args.include_live_odds,
                use_current_model=args.use_current_model,
            )
        except Exception as error:
            if args.include_live_odds and is_live_odds_transient_error(error):
                warnings.append(
                    "Live odds were unavailable or rate-limited; retried with saved pregame historical odds only."
                )
                matched_rows, model_label = load_historical_model_market_rows(
                    odds_dir=Path(args.odds_dir),
                    model_path=Path(args.model_path),
                    holdout_start=args.holdout_start,
                    include_live_odds=False,
                    use_current_model=args.use_current_model,
                )
            else:
                raise
        return matched_rows, model_label, "historical_sgo_holdout", warnings

    return load_evaluation_rows(), None, "settled_daily_evaluation_files", warnings


def create_model_market_blend_backtest(args=None) -> None:
    if args is None:
        args = parse_args([])

    REPORTS_PATH.mkdir(exist_ok=True)

    try:
        raw_rows, model_label, source_label, warnings = load_source_rows(args)
    except Exception as error:
        if is_skip_reason(error) or (args.include_live_odds and is_live_odds_transient_error(error)):
            write_skipped_report(
                reason=str(error),
                source_label="historical_sgo_holdout" if args.source == "historical" else "settled_daily_evaluation_files",
                model_label=None,
                validation_start=args.validation_start,
            )
            return
        raise

    if len(raw_rows) == 0:
        write_skipped_report(
            reason="No model/market rows were produced from the selected source.",
            source_label=source_label,
            model_label=model_label,
            validation_start=args.validation_start,
            warnings=warnings,
        )
        return

    source_df = prepare_backtest_rows(raw_rows)
    if len(source_df) == 0:
        write_skipped_report(
            reason="The model/market merge produced zero usable rows after required fields were cleaned.",
            source_label=source_label,
            model_label=model_label,
            validation_start=args.validation_start,
            warnings=warnings,
        )
        return

    source_df = add_blend_columns(source_df)
    if args.source == "evaluation":
        rolling_test_df, daily_rolling_df = rolling_blend_backtest(source_df)
    else:
        rolling_test_df, daily_rolling_df = pd.DataFrame(), pd.DataFrame()
    validation_weight_df = build_blend_weight_validation_summary(
        source_df,
        validation_start=args.validation_start,
    )

    probability_df = build_probability_summary(source_df, rolling_test_df)
    betting_df = build_betting_summary(source_df, rolling_test_df)

    summary_csv_path = REPORTS_PATH / "model_market_blend_backtest.csv"
    report_md_path = REPORTS_PATH / "model_market_blend_backtest.md"
    latest_report_md_path = REPORTS_PATH / "latest_model_market_blend_backtest.md"

    combined_df = pd.concat(
        [
            probability_df.assign(summary_type="probability_accuracy"),
            validation_weight_df.assign(summary_type="validation_blend_weight"),
            daily_rolling_df.assign(summary_type="rolling_daily"),
            betting_df.assign(summary_type="betting_threshold"),
        ],
        ignore_index=True,
        sort=False,
    )
    combined_df.to_csv(summary_csv_path, index=False)

    lines = build_report_lines(
        source_df=source_df,
        probability_df=probability_df,
        daily_rolling_df=daily_rolling_df,
        betting_df=betting_df,
        validation_weight_df=validation_weight_df,
        output_csv_path=summary_csv_path,
        source_label=source_label,
        model_label=model_label,
        validation_start=args.validation_start,
    )
    if warnings:
        lines.extend(["", "## Warnings", ""])
        lines.extend(f"- {warning}" for warning in warnings)
    report_md_path.write_text("\n".join(lines), encoding="utf-8")
    copy_latest_report(report_md_path, latest_report_md_path)

    print(f"Source: {source_label}")
    if model_label:
        print(f"Model mode: {model_label}")
    print(f"Rows: {len(source_df)}")
    print(f"Wrote blend backtest CSV: {summary_csv_path}")
    print(f"Wrote blend backtest report: {report_md_path}")


def parse_args(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["historical", "evaluation"], default="historical")
    parser.add_argument("--odds-dir", default=str(DEFAULT_ODDS_DIR))
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--holdout-start", default=DEFAULT_HOLDOUT_START)
    parser.add_argument("--validation-start", default=DEFAULT_VALIDATION_START)
    parser.add_argument("--include-live-odds", action="store_true")
    parser.add_argument("--use-current-model", action="store_true")
    return parser.parse_args(argv)


if __name__ == "__main__":
    create_model_market_blend_backtest(parse_args())
