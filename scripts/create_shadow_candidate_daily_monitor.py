from __future__ import annotations

from pathlib import Path
import argparse
import shutil
import sys

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT))

from scripts.model_lab_utils import REPORTS_PATH, markdown_table


PRODUCTION_MODEL = "production_hgb"
SHADOW_MODEL = "logistic_plain"
DEFAULT_RULE = "balanced_live"


def safe_read_csv(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame()


def pick_key(rows: pd.DataFrame) -> pd.Series:
    columns = [column for column in ["game_date", "game_pk", "batter_id", "market", "line"] if column in rows.columns]
    if not columns:
        return pd.Series([""] * len(rows), index=rows.index)
    return rows[columns].astype(str).agg("|".join, axis=1)


def max_drawdown(values: pd.Series) -> float:
    if len(values) == 0:
        return 0.0
    curve = values.cumsum()
    drawdown = curve.cummax() - curve
    return round(float(drawdown.max()), 2)


def summarize_rows(rows: pd.DataFrame, label: str) -> dict[str, object]:
    if len(rows) == 0:
        return {
            "lane": label,
            "bets": 0,
            "hit_rate_pct": None,
            "unit_profit": None,
            "roi_pct": None,
            "max_drawdown_units": None,
            "worst_day_units": None,
            "avg_bets_per_day": None,
        }

    daily = rows.groupby("game_date", dropna=False).agg(
        bets=("unit_profit", "size"),
        unit_profit=("unit_profit", "sum"),
    )
    return {
        "lane": label,
        "bets": int(len(rows)),
        "hit_rate_pct": round(float(pd.to_numeric(rows["actual_hit"], errors="coerce").mean() * 100), 1),
        "unit_profit": round(float(pd.to_numeric(rows["unit_profit"], errors="coerce").sum()), 2),
        "roi_pct": round(float(pd.to_numeric(rows["unit_profit"], errors="coerce").sum() / len(rows) * 100), 1),
        "max_drawdown_units": max_drawdown(pd.to_numeric(rows["unit_profit"], errors="coerce").fillna(0)),
        "worst_day_units": round(float(daily["unit_profit"].min()), 2) if len(daily) else None,
        "avg_bets_per_day": round(float(daily["bets"].mean()), 1) if len(daily) else None,
    }


def build_daily_monitor(selected_rows: pd.DataFrame, rule_name: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    if len(selected_rows) == 0:
        return pd.DataFrame(), pd.DataFrame()

    rows = selected_rows[selected_rows["rule_name"].astype(str) == rule_name].copy()
    rows["game_date"] = pd.to_datetime(rows["game_date"], errors="coerce").dt.date.astype(str)
    rows["unit_profit"] = pd.to_numeric(rows["unit_profit"], errors="coerce").fillna(0)
    rows["actual_hit"] = pd.to_numeric(rows["actual_hit"], errors="coerce")
    rows["_pick_key"] = pick_key(rows)

    daily_rows = []
    for game_date, day_df in rows.groupby("game_date", dropna=False):
        production_df = day_df[day_df["model_name"] == PRODUCTION_MODEL].copy()
        shadow_df = day_df[day_df["model_name"] == SHADOW_MODEL].copy()
        production_keys = set(production_df["_pick_key"])
        shadow_keys = set(shadow_df["_pick_key"])
        added_df = shadow_df[~shadow_df["_pick_key"].isin(production_keys)]
        dropped_df = production_df[~production_df["_pick_key"].isin(shadow_keys)]
        overlap_df = shadow_df[shadow_df["_pick_key"].isin(production_keys)]

        daily_rows.append(
            {
                "game_date": game_date,
                "production_bets": int(len(production_df)),
                "production_unit_profit": round(float(production_df["unit_profit"].sum()), 2),
                "production_roi_pct": round(float(production_df["unit_profit"].sum() / len(production_df) * 100), 1)
                if len(production_df)
                else None,
                "shadow_bets": int(len(shadow_df)),
                "shadow_unit_profit": round(float(shadow_df["unit_profit"].sum()), 2),
                "shadow_roi_pct": round(float(shadow_df["unit_profit"].sum() / len(shadow_df) * 100), 1)
                if len(shadow_df)
                else None,
                "shadow_adds": int(len(added_df)),
                "shadow_adds_unit_profit": round(float(added_df["unit_profit"].sum()), 2),
                "shadow_drops": int(len(dropped_df)),
                "shadow_drops_unit_profit": round(float(dropped_df["unit_profit"].sum()), 2),
                "overlap_bets": int(len(overlap_df)),
                "overlap_rate_pct": round(float(len(overlap_df) / len(shadow_df) * 100), 1) if len(shadow_df) else None,
            }
        )

    summary_rows = []
    for lane, lane_df in {
        "production_all": rows[rows["model_name"] == PRODUCTION_MODEL],
        "shadow_all": rows[rows["model_name"] == SHADOW_MODEL],
        "shadow_adds": rows[(rows["model_name"] == SHADOW_MODEL) & ~rows["_pick_key"].isin(set(rows[rows["model_name"] == PRODUCTION_MODEL]["_pick_key"]))],
        "production_drops": rows[(rows["model_name"] == PRODUCTION_MODEL) & ~rows["_pick_key"].isin(set(rows[rows["model_name"] == SHADOW_MODEL]["_pick_key"]))],
        "overlap": rows[(rows["model_name"] == SHADOW_MODEL) & rows["_pick_key"].isin(set(rows[rows["model_name"] == PRODUCTION_MODEL]["_pick_key"]))],
    }.items():
        summary_rows.append(summarize_rows(lane_df, lane))

    return pd.DataFrame(daily_rows).sort_values("game_date"), pd.DataFrame(summary_rows)


def promotion_read(summary_df: pd.DataFrame, min_days: int, min_bets: int) -> list[str]:
    if len(summary_df) == 0:
        return ["- Not enough shadow rows to evaluate promotion."]

    production = summary_df[summary_df["lane"] == "production_all"].head(1)
    shadow = summary_df[summary_df["lane"] == "shadow_all"].head(1)
    if len(production) == 0 or len(shadow) == 0:
        return ["- Production and shadow lanes were not both present."]

    production_row = production.iloc[0]
    shadow_row = shadow.iloc[0]
    shadow_bets = int(shadow_row["bets"])
    shadow_roi = float(shadow_row["roi_pct"])
    production_roi = float(production_row["roi_pct"])
    shadow_drawdown = float(shadow_row["max_drawdown_units"])
    production_drawdown = float(production_row["max_drawdown_units"])

    checks = [
        ("bet_count", shadow_bets >= min_bets, f"Shadow has {shadow_bets} bets; target is {min_bets}+."),
        ("roi", shadow_roi > production_roi, f"Shadow ROI {shadow_roi}% vs production {production_roi}%."),
        (
            "drawdown",
            shadow_drawdown <= production_drawdown * 1.5,
            f"Shadow max drawdown {shadow_drawdown}u vs production {production_drawdown}u.",
        ),
    ]
    passed = sum(1 for _, ok, _ in checks if ok)
    lines = [f"- Promotion checks passed: **{passed}/{len(checks)}**."]
    lines.extend([f"- {'PASS' if ok else 'WATCH'} `{name}`: {detail}" for name, ok, detail in checks])
    lines.append(f"- Calendar-day requirement: track at least **{min_days} settled days** before promotion.")
    return lines


def build_report(daily_df: pd.DataFrame, summary_df: pd.DataFrame, rule_name: str, files: dict[str, Path], min_days: int, min_bets: int) -> str:
    recent_daily = daily_df.tail(20) if len(daily_df) else pd.DataFrame()
    return "\n".join(
        [
            "# Shadow Candidate Daily Monitor",
            "",
            "Tracks the production HGB lane against the logistic shadow candidate using historical walk-forward selected rows and the same strategy rule.",
            "",
            "## Executive Read",
            "",
            *promotion_read(summary_df, min_days=min_days, min_bets=min_bets),
            "",
            "## Summary",
            "",
            markdown_table(summary_df),
            "",
            "## Recent Daily Monitor",
            "",
            markdown_table(recent_daily),
            "",
            "## Output Files",
            "",
            *[f"- `{path.relative_to(PROJECT_ROOT)}`" for path in files.values()],
            "",
            f"Rule monitored: **{rule_name}**.",
            "",
        ]
    )


def run(args: argparse.Namespace) -> None:
    REPORTS_PATH.mkdir(parents=True, exist_ok=True)
    selected_rows = safe_read_csv(REPORTS_PATH / "model_candidate_strategy_selected_rows.csv")
    daily_df, summary_df = build_daily_monitor(selected_rows, args.rule_name)

    files = {
        "daily": REPORTS_PATH / "shadow_candidate_daily_monitor.csv",
        "summary": REPORTS_PATH / "shadow_candidate_daily_monitor_summary.csv",
        "report": REPORTS_PATH / "shadow_candidate_daily_monitor.md",
        "latest_report": REPORTS_PATH / "latest_shadow_candidate_daily_monitor.md",
    }
    daily_df.to_csv(files["daily"], index=False)
    summary_df.to_csv(files["summary"], index=False)
    files["report"].write_text(
        build_report(
            daily_df=daily_df,
            summary_df=summary_df,
            rule_name=args.rule_name,
            files=files,
            min_days=args.min_days,
            min_bets=args.min_bets,
        ),
        encoding="utf-8",
    )
    shutil.copy2(files["report"], files["latest_report"])

    print(f"Shadow monitor days: {len(daily_df)}")
    print(f"Wrote report: {files['latest_report']}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rule-name", default=DEFAULT_RULE)
    parser.add_argument("--min-days", type=int, default=7)
    parser.add_argument("--min-bets", type=int, default=150)
    return parser.parse_args()


if __name__ == "__main__":
    run(parse_args())
