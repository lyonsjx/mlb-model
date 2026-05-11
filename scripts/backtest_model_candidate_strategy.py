from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.base import clone
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.backtest_historical_sgo_model_market import (
    DEFAULT_MODEL_PATH,
    DEFAULT_ODDS_DIR,
    join_odds_to_scored_rows,
    load_historical_odds,
    load_matchup_rows,
)
from scripts.model_lab_utils import REPORTS_PATH, markdown_table
from scripts.odds_quality import add_odds_quality_flags
from scripts.walk_forward_strategy_backtest import (
    FIXED_STRATEGIES,
    add_probability_sources,
    bootstrap_cluster_risk,
    evaluate_rule,
    make_walk_forward_folds,
    probability_metrics,
    score_with_model,
    summarize_selection,
)


STRATEGIES = {
    "balanced_live": FIXED_STRATEGIES["current_production"],
    "stricter_edge": FIXED_STRATEGIES["candidate_75_model"],
}


def build_logistic_plain() -> Pipeline:
    return Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("classifier", LogisticRegression(max_iter=1000)),
        ]
    )


def candidate_model_templates(model_bundle: dict[str, Any]) -> dict[str, Any]:
    production_template = model_bundle.get("model") or model_bundle.get("calibrated_model")
    if production_template is None:
        raise ValueError("Model bundle does not contain model/calibrated_model.")
    return {
        "production_hgb": production_template,
        "logistic_plain": build_logistic_plain(),
    }


def selection_key(rows: pd.DataFrame) -> pd.Series:
    columns = [column for column in ["game_date", "game_pk", "batter_id", "market", "line"] if column in rows.columns]
    if not columns:
        return pd.Series([], dtype=str)
    return rows[columns].astype(str).agg("|".join, axis=1)


def shadow_summary_for_rule(selections: dict[tuple[str, str], pd.DataFrame], rule_name: str) -> pd.DataFrame:
    production = selections.get(("production_hgb", rule_name), pd.DataFrame()).copy()
    logistic = selections.get(("logistic_plain", rule_name), pd.DataFrame()).copy()
    if len(production):
        production["_pick_key"] = selection_key(production)
    if len(logistic):
        logistic["_pick_key"] = selection_key(logistic)

    production_keys = set(production["_pick_key"]) if "_pick_key" in production else set()
    logistic_keys = set(logistic["_pick_key"]) if "_pick_key" in logistic else set()
    buckets = {
        "production_all": production,
        "logistic_all": logistic,
        "overlap": logistic[logistic["_pick_key"].isin(production_keys)] if "_pick_key" in logistic else logistic,
        "logistic_only": logistic[~logistic["_pick_key"].isin(production_keys)] if "_pick_key" in logistic else logistic,
        "production_only": production[~production["_pick_key"].isin(logistic_keys)] if "_pick_key" in production else production,
    }
    return pd.DataFrame(
        [
            {
                "rule_name": rule_name,
                "shadow_bucket": bucket,
                **summarize_selection(rows.drop(columns=["_pick_key"], errors="ignore")),
            }
            for bucket, rows in buckets.items()
        ]
    )


def summarize_probability_by_model(test_rows_by_model: dict[str, list[pd.DataFrame]]) -> pd.DataFrame:
    rows = []
    for model_name, frames in test_rows_by_model.items():
        combined = pd.concat(frames, ignore_index=True, sort=False) if frames else pd.DataFrame()
        rows.append({"model_name": model_name, **probability_metrics(combined)})
    return pd.DataFrame(rows)


def summarize_strategy_by_model(selections: dict[tuple[str, str], pd.DataFrame]) -> pd.DataFrame:
    rows = []
    for (model_name, rule_name), selected in selections.items():
        rows.append({"model_name": model_name, "rule_name": rule_name, **summarize_selection(selected)})
    return pd.DataFrame(rows).sort_values(["rule_name", "roi_pct", "bets"], ascending=[True, False, False])


def build_report(
    probability_summary: pd.DataFrame,
    strategy_summary: pd.DataFrame,
    fold_probability: pd.DataFrame,
    fold_strategy: pd.DataFrame,
    risk_summary: pd.DataFrame,
    shadow_summary: pd.DataFrame,
    files: dict[str, Path],
) -> str:
    production_probability = probability_summary[probability_summary["model_name"] == "production_hgb"]
    logistic_probability = probability_summary[probability_summary["model_name"] == "logistic_plain"]
    production_balanced = strategy_summary[
        (strategy_summary["model_name"] == "production_hgb") & (strategy_summary["rule_name"] == "balanced_live")
    ]
    logistic_balanced = strategy_summary[
        (strategy_summary["model_name"] == "logistic_plain") & (strategy_summary["rule_name"] == "balanced_live")
    ]

    def first_value(frame: pd.DataFrame, column: str):
        return frame.iloc[0][column] if len(frame) and column in frame else None

    production_brier = first_value(production_probability, "brier_score")
    logistic_brier = first_value(logistic_probability, "brier_score")
    production_roi = first_value(production_balanced, "roi_pct")
    logistic_roi = first_value(logistic_balanced, "roi_pct")
    production_bets = first_value(production_balanced, "bets")
    logistic_bets = first_value(logistic_balanced, "bets")

    recommendation_lines = []
    if logistic_brier is not None and production_brier is not None and logistic_roi is not None and production_roi is not None:
        if float(logistic_brier) < float(production_brier) and float(logistic_roi) > float(production_roi):
            recommendation_lines = [
                "- Logistic improves both probability quality and balanced-board ROI in this walk-forward strategy test.",
                "- Next move: run a same-day shadow mode before promoting, because a model-family swap changes the pick list.",
            ]
        elif float(logistic_brier) < float(production_brier):
            recommendation_lines = [
                "- Logistic improves probability scoring but does **not** clearly improve the actual betting strategy.",
                "- Next move: keep HGB live and test logistic in shadow mode or candidate-artifact mode before promotion.",
            ]
        else:
            recommendation_lines = [
                "- Logistic does not beat production on the combined model-plus-strategy read.",
                "- Next move: keep production HGB and focus on pricing, calibration, and selection gates.",
            ]
    else:
        recommendation_lines = ["- Recommendation unavailable because one or more comparison rows were missing."]

    lines = [
        "# Model Candidate Strategy Backtest",
        "",
        "This report tests whether candidate model probabilities improve the actual betting board after historical odds, blend weights, price floors, lineup gates, and pick dedupe. It is stricter than a pure Brier-score model audit.",
        "",
        "## Executive Read",
        "",
        f"- Production HGB Brier: **{production_brier}**",
        f"- Logistic Brier: **{logistic_brier}**",
        f"- Balanced production HGB: **{production_bets} bets**, **{production_roi}% ROI**",
        f"- Balanced logistic: **{logistic_bets} bets**, **{logistic_roi}% ROI**",
        "",
        "## Recommendation",
        "",
        *recommendation_lines,
        "",
        "## Probability Summary",
        "",
        markdown_table(probability_summary),
        "",
        "## Strategy Summary",
        "",
        markdown_table(strategy_summary),
        "",
        "## Clustered Risk",
        "",
        markdown_table(risk_summary),
        "",
        "## Shadow Mode",
        "",
        markdown_table(shadow_summary),
        "",
        "## Fold-Level Strategy",
        "",
        markdown_table(fold_strategy),
        "",
        "## Fold-Level Probability",
        "",
        markdown_table(fold_probability),
        "",
        "## Output Files",
        "",
        *[f"- `{path.relative_to(PROJECT_ROOT)}`" for path in files.values()],
        "",
    ]
    return "\n".join(lines)


def run(args) -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    model_bundle = joblib.load(args.model_path)
    feature_columns = list(model_bundle["feature_columns"])
    model_templates = candidate_model_templates(model_bundle)

    matchup_rows = load_matchup_rows(feature_columns)
    matchup_rows["game_date"] = pd.to_datetime(matchup_rows["game_date"], errors="coerce")
    odds = load_historical_odds(Path(args.odds_dir), include_live_odds=args.include_live_odds)
    odds["game_date"] = pd.to_datetime(odds["game_date"], errors="coerce")
    if args.start_date:
        odds = odds[odds["game_date"] >= pd.Timestamp(args.start_date)].copy()
    if args.end_date:
        odds = odds[odds["game_date"] <= pd.Timestamp(args.end_date)].copy()

    odds_dates = sorted(pd.to_datetime(odds["game_date"], errors="coerce").dt.normalize().dropna().unique())
    folds = make_walk_forward_folds(
        odds_dates=[pd.Timestamp(value) for value in odds_dates],
        validation_days=args.validation_days,
        test_days=args.test_days,
        max_folds=args.max_folds,
    )
    if not folds:
        raise ValueError("No walk-forward folds could be created from the historical odds dates.")

    fold_probability_rows = []
    fold_strategy_rows = []
    test_rows_by_model: dict[str, list[pd.DataFrame]] = {model_name: [] for model_name in model_templates}
    selection_frames: dict[tuple[str, str], list[pd.DataFrame]] = {
        (model_name, rule_name): [] for model_name in model_templates for rule_name in STRATEGIES
    }

    for fold in folds:
        train_df = matchup_rows[matchup_rows["game_date"] < fold.validation_start].copy()
        score_window = matchup_rows[
            (matchup_rows["game_date"] >= fold.validation_start)
            & (matchup_rows["game_date"] <= fold.test_end)
        ].copy()
        fold_odds = odds[
            (odds["game_date"] >= fold.validation_start)
            & (odds["game_date"] <= fold.test_end)
        ].copy()
        if len(train_df) < args.min_train_rows or len(score_window) == 0 or len(fold_odds) == 0:
            continue

        for model_name, template in model_templates.items():
            model = clone(template)
            model.fit(train_df[feature_columns], train_df["target_had_hit"].astype(int))
            scored_rows = score_with_model(model, score_window, feature_columns)
            joined = join_odds_to_scored_rows(fold_odds, scored_rows)
            if len(joined) == 0:
                continue
            joined = add_odds_quality_flags(joined)
            joined = add_probability_sources(joined)
            joined["fold"] = fold.fold
            joined["model_name"] = model_name
            joined["game_date"] = pd.to_datetime(joined["game_date"], errors="coerce")
            test_rows = joined[(joined["game_date"] >= fold.test_start) & (joined["game_date"] <= fold.test_end)].copy()
            if len(test_rows) == 0:
                continue

            test_rows_by_model[model_name].append(test_rows)
            fold_probability_rows.append(
                {
                    "fold": fold.fold,
                    "model_name": model_name,
                    "train_rows": len(train_df),
                    "test_range": fold.test_range,
                    "test_joined_rows": len(test_rows),
                    **probability_metrics(test_rows),
                }
            )

            for rule_name, rule in STRATEGIES.items():
                selected, summary = evaluate_rule(test_rows, rule)
                fold_strategy_rows.append(
                    {
                        "fold": fold.fold,
                        "model_name": model_name,
                        "rule_name": rule_name,
                        "test_range": fold.test_range,
                        **summary,
                    }
                )
                if len(selected):
                    selected = selected.copy()
                    selected["model_name"] = model_name
                    selected["rule_name"] = rule_name
                    selected["fold"] = fold.fold
                    selection_frames[(model_name, rule_name)].append(selected)

    selections = {
        key: pd.concat(frames, ignore_index=True, sort=False)
        if frames
        else pd.DataFrame()
        for key, frames in selection_frames.items()
    }
    probability_summary = summarize_probability_by_model(test_rows_by_model)
    strategy_summary = summarize_strategy_by_model(selections)
    fold_probability = pd.DataFrame(fold_probability_rows)
    fold_strategy = pd.DataFrame(fold_strategy_rows)
    risk_summary = pd.DataFrame(
        [
            {
                "model_name": model_name,
                "rule_name": rule_name,
                **bootstrap_cluster_risk(selected, f"{model_name}_{rule_name}", args.bootstrap_iterations, args.random_seed),
            }
            for (model_name, rule_name), selected in selections.items()
        ]
    )
    shadow_summary = pd.concat(
        [shadow_summary_for_rule(selections, rule_name) for rule_name in STRATEGIES],
        ignore_index=True,
        sort=False,
    )
    selected_rows = pd.concat([frame for frame in selections.values() if len(frame)], ignore_index=True, sort=False)

    files = {
        "probability_summary": REPORTS_PATH / "model_candidate_strategy_probability_summary.csv",
        "strategy_summary": REPORTS_PATH / "model_candidate_strategy_summary.csv",
        "fold_probability": REPORTS_PATH / "model_candidate_strategy_fold_probability.csv",
        "fold_strategy": REPORTS_PATH / "model_candidate_strategy_fold_strategy.csv",
        "risk_summary": REPORTS_PATH / "model_candidate_strategy_risk.csv",
        "shadow_summary": REPORTS_PATH / "model_candidate_strategy_shadow.csv",
        "selected_rows": REPORTS_PATH / "model_candidate_strategy_selected_rows.csv",
        "report": REPORTS_PATH / "model_candidate_strategy_backtest.md",
        "latest_report": REPORTS_PATH / "latest_model_candidate_strategy_backtest.md",
        "summary_json": REPORTS_PATH / "model_candidate_strategy_backtest_summary.json",
    }
    probability_summary.to_csv(files["probability_summary"], index=False)
    strategy_summary.to_csv(files["strategy_summary"], index=False)
    fold_probability.to_csv(files["fold_probability"], index=False)
    fold_strategy.to_csv(files["fold_strategy"], index=False)
    risk_summary.to_csv(files["risk_summary"], index=False)
    shadow_summary.to_csv(files["shadow_summary"], index=False)
    selected_rows.to_csv(files["selected_rows"], index=False)

    report = build_report(
        probability_summary=probability_summary,
        strategy_summary=strategy_summary,
        fold_probability=fold_probability,
        fold_strategy=fold_strategy,
        risk_summary=risk_summary,
        shadow_summary=shadow_summary,
        files=files,
    )
    files["report"].write_text(report, encoding="utf-8")
    shutil.copy2(files["report"], files["latest_report"])
    files["summary_json"].write_text(
        json.dumps(
            {
                "folds": int(fold_probability["fold"].nunique()) if len(fold_probability) else 0,
                "probability_summary": probability_summary.to_dict(orient="records"),
                "strategy_summary": strategy_summary.to_dict(orient="records"),
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    print(f"Model candidate strategy folds completed: {fold_probability['fold'].nunique() if len(fold_probability) else 0}")
    print(f"Wrote report: {files['latest_report']}")


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-path", default=str(DEFAULT_MODEL_PATH))
    parser.add_argument("--odds-dir", default=str(DEFAULT_ODDS_DIR))
    parser.add_argument("--start-date", default="2025-03-18")
    parser.add_argument("--end-date", default=None)
    parser.add_argument("--validation-days", type=int, default=28)
    parser.add_argument("--test-days", type=int, default=28)
    parser.add_argument("--max-folds", type=int, default=6)
    parser.add_argument("--min-train-rows", type=int, default=500)
    parser.add_argument("--bootstrap-iterations", type=int, default=1000)
    parser.add_argument("--random-seed", type=int, default=42)
    parser.add_argument("--include-live-odds", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
