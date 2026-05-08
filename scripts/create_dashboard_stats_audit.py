from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import pandas as pd

PROJECT_ROOT_BOOTSTRAP = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT_BOOTSTRAP))

from backend.project_paths import PROJECT_ROOT, REPORTS_PATH


@dataclass(frozen=True)
class StatDisplayContract:
    section: str
    label: str
    column: str
    source: str
    value_type: str
    min_value: float | None = None
    max_value: float | None = None
    fail_if_all_zero: bool = False


STAT_DISPLAY_CONTRACTS: tuple[StatDisplayContract, ...] = (
    StatDisplayContract("Offensive Quality", "Season AVG", "batter_season_batting_avg_before", "batter rolling features", "rate", 0, 1),
    StatDisplayContract("Offensive Quality", "wOBA", "batter_season_woba_before", "Savant season evidence", "rate", 0, 1),
    StatDisplayContract("Offensive Quality", "xwOBA", "batter_season_xwoba_before", "Savant/Statcast expected stats", "rate", 0, 1),
    StatDisplayContract("Contact Profile", "xBA", "batter_season_xba_before", "Savant/Statcast expected stats", "rate", 0, 1),
    StatDisplayContract("Contact Profile", "xSLG", "batter_season_xslg_before", "Savant/Statcast expected stats", "rate", 0, 2),
    StatDisplayContract("Contact Profile", "Avg EV", "batter_season_avg_exit_velocity_before", "Savant exit velocity table", "mph", 40, 130),
    StatDisplayContract("Contact Profile", "Hard-hit %", "batter_season_hard_hit_rate_before", "barrels table, hard-hit per tracked batted ball", "rate", 0, 1),
    StatDisplayContract("Contact Profile", "Barrel %", "batter_season_barrel_rate_before", "barrels table, barrels per tracked batted ball", "rate", 0, 1, True),
    StatDisplayContract("Contact Profile", "Launch angle", "batter_season_avg_launch_angle_before", "Savant exit velocity table", "degrees", -40, 70),
    StatDisplayContract("Pitcher Vulnerability", "xBA allowed", "opp_pitcher_season_xba_allowed_before", "pitcher expected stats", "rate", 0, 1),
    StatDisplayContract("Pitcher Vulnerability", "xwOBA allowed", "opp_pitcher_season_xwoba_allowed_before", "pitcher expected stats", "rate", 0, 1),
    StatDisplayContract("Pitcher Vulnerability", "xSLG allowed", "opp_pitcher_season_xslg_allowed_before", "pitcher expected stats", "rate", 0, 2),
    StatDisplayContract("Pitcher Vulnerability", "Hard-hit allowed", "opp_pitcher_season_hard_hit_rate_allowed_before", "barrels table, hard-hit allowed per tracked batted ball", "rate", 0, 1),
    StatDisplayContract("Pitcher Vulnerability", "Barrel allowed", "opp_pitcher_season_barrel_rate_allowed_before", "barrels table, barrels allowed per tracked batted ball", "rate", 0, 1),
    StatDisplayContract("Pitcher Vulnerability", "Recent xwOBA allowed", "opp_pitcher_last_3_games_xwoba_allowed", "raw Statcast pitcher rolling features", "rate", 0, 1),
    StatDisplayContract("Pitcher Vulnerability", "Split xwOBA allowed", "pitcher_split_xwoba_allowed_before", "raw Statcast pitcher handedness split", "rate", 0, 1),
)


def _status_rank(status: str) -> int:
    return {"pass": 0, "warn": 1, "fail": 2}[status]


def audit_stat_columns(df: pd.DataFrame, contracts: Iterable[StatDisplayContract] = STAT_DISPLAY_CONTRACTS) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []
    total_rows = int(len(df))

    for contract in contracts:
        result: dict[str, object] = {
            "section": contract.section,
            "label": contract.label,
            "column": contract.column,
            "source": contract.source,
            "value_type": contract.value_type,
            "rows": total_rows,
            "non_null_rows": 0,
            "min": None,
            "mean": None,
            "max": None,
            "status": "pass",
            "issue": "",
        }

        if contract.column not in df.columns:
            result["status"] = "fail"
            result["issue"] = "Missing display column"
            results.append(result)
            continue

        values = pd.to_numeric(df[contract.column], errors="coerce")
        non_null = values.dropna()
        result["non_null_rows"] = int(len(non_null))

        if total_rows > 0 and len(non_null) == 0:
            result["status"] = "fail"
            result["issue"] = "Column is fully empty"
            results.append(result)
            continue

        if len(non_null) > 0:
            min_value = float(non_null.min())
            mean_value = float(non_null.mean())
            max_value = float(non_null.max())
            result["min"] = min_value
            result["mean"] = mean_value
            result["max"] = max_value

            issues: list[str] = []
            status = "pass"
            if contract.min_value is not None and min_value < contract.min_value:
                status = "fail"
                issues.append(f"below expected minimum {contract.min_value:g}")
            if contract.max_value is not None and max_value > contract.max_value:
                status = "fail"
                issues.append(f"above expected maximum {contract.max_value:g}")
            if contract.fail_if_all_zero and max_value == 0:
                status = "fail"
                issues.append("all populated values are zero")

            missing_pct = 100 * (1 - (len(non_null) / max(total_rows, 1)))
            if status == "pass" and total_rows > 0 and missing_pct >= 50:
                status = "warn"
                issues.append(f"{missing_pct:.0f}% missing")

            result["status"] = status
            result["issue"] = "; ".join(issues)

        results.append(result)

    return results


def audit_status(results: Iterable[dict[str, object]]) -> str:
    worst = max((_status_rank(str(result.get("status", "fail"))) for result in results), default=2)
    return {0: "PASS", 1: "WARN", 2: "FAIL"}[worst]


def _format_number(value: object) -> str:
    if value is None or pd.isna(value):
        return "-"
    numeric = float(value)
    return f"{numeric:.3f}" if abs(numeric) < 10 else f"{numeric:.1f}"


def write_reports(results: list[dict[str, object]], source_path: Path) -> tuple[Path, Path]:
    REPORTS_PATH.mkdir(exist_ok=True)
    csv_path = REPORTS_PATH / "latest_dashboard_stats_audit.csv"
    md_path = REPORTS_PATH / "latest_dashboard_stats_audit.md"

    pd.DataFrame(results).to_csv(csv_path, index=False)

    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    status = audit_status(results)
    lines = [
        "# Dashboard Stats Audit",
        "",
        f"- Generated at: `{generated_at}`",
        f"- Source CSV: `{source_path.relative_to(PROJECT_ROOT) if source_path.is_relative_to(PROJECT_ROOT) else source_path}`",
        f"- Status: **{status}**",
        "",
        "This checks the stats shown in the pick detail drawer against their expected columns, sources, units, and plausible ranges.",
        "",
        "| Section | Stat | Column | Source | Filled | Min | Mean | Max | Status | Issue |",
        "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]

    for result in results:
        filled = f"{result.get('non_null_rows', 0)}/{result.get('rows', 0)}"
        lines.append(
            "| {section} | {label} | `{column}` | {source} | {filled} | {min} | {mean} | {max} | {status} | {issue} |".format(
                section=result.get("section", ""),
                label=result.get("label", ""),
                column=result.get("column", ""),
                source=result.get("source", ""),
                filled=filled,
                min=_format_number(result.get("min")),
                mean=_format_number(result.get("mean")),
                max=_format_number(result.get("max")),
                status=str(result.get("status", "")).upper(),
                issue=result.get("issue") or "-",
            )
        )

    lines.extend(
        [
            "",
            "Key convention: Barrel% is barrels divided by tracked batted balls, not Barrel/PA.",
        ]
    )
    md_path.write_text("\n".join(lines), encoding="utf-8")

    return csv_path, md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit dashboard stat columns and source conventions.")
    parser.add_argument(
        "--source",
        type=Path,
        default=REPORTS_PATH / "latest_batter_hit_predictions_with_odds.csv",
        help="Prediction/odds CSV used by the dashboard evidence drawer.",
    )
    parser.add_argument("--strict", action="store_true", help="Return non-zero when the audit fails.")
    args = parser.parse_args(argv)

    if not args.source.exists():
        results = [
            {
                "section": "Source",
                "label": "Prediction board",
                "column": str(args.source),
                "source": "latest predictions with odds",
                "value_type": "file",
                "rows": 0,
                "non_null_rows": 0,
                "min": None,
                "mean": None,
                "max": None,
                "status": "fail",
                "issue": "Source CSV is missing",
            }
        ]
    else:
        df = pd.read_csv(args.source)
        results = audit_stat_columns(df)

    csv_path, md_path = write_reports(results, args.source)
    status = audit_status(results)
    print(f"Dashboard stats audit: {status}")
    print(f"CSV: {csv_path.relative_to(PROJECT_ROOT)}")
    print(f"Report: {md_path.relative_to(PROJECT_ROOT)}")

    if args.strict and status == "FAIL":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
