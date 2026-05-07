from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

PROJECT_ROOT_BOOTSTRAP = Path(__file__).resolve().parents[1]
sys.path.append(str(PROJECT_ROOT_BOOTSTRAP))

from backend.project_paths import PROJECT_ROOT, REPORTS_PATH
from scripts.artifact_contracts import (
    artifact_validation_passed,
    validate_artifact_contracts,
)


def _format_list(value: object) -> str:
    if not value:
        return "-"
    if isinstance(value, list):
        return ", ".join(str(item) for item in value) if value else "-"
    return str(value)


def write_reports(results: list[dict[str, object]]) -> tuple[str, str]:
    REPORTS_PATH.mkdir(exist_ok=True)
    csv_path = REPORTS_PATH / "latest_artifact_validation.csv"
    md_path = REPORTS_PATH / "latest_artifact_validation.md"

    pd.DataFrame(results).to_csv(csv_path, index=False)

    generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    status = "PASS" if artifact_validation_passed(results) else "FAIL"
    lines = [
        "# Dashboard Artifact Validation",
        "",
        f"- Generated at: `{generated_at}`",
        f"- Status: **{status}**",
        "",
        "| Artifact | Status | Rows | Missing columns | Empty required | Duplicate rows |",
        "| --- | ---: | ---: | --- | --- | ---: |",
    ]
    for result in results:
        lines.append(
            "| {name} | {status} | {rows} | {missing} | {empty} | {duplicates} |".format(
                name=result.get("name"),
                status=str(result.get("status", "")).upper(),
                rows=result.get("rows", 0),
                missing=_format_list(result.get("missing_columns")),
                empty=_format_list(result.get("empty_required_columns")),
                duplicates=result.get("duplicate_rows", 0),
            )
        )
    lines.extend(
        [
            "",
            "Checks cover the CSV contracts used by the dashboard and model evidence drawer: required columns, fully empty required fields, and duplicate market rows.",
        ]
    )
    md_path.write_text("\n".join(lines), encoding="utf-8")

    return str(csv_path.relative_to(PROJECT_ROOT)), str(md_path.relative_to(PROJECT_ROOT))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate dashboard CSV artifacts against lightweight schema contracts.")
    parser.add_argument("--strict", action="store_true", help="Return a non-zero exit code when validation fails.")
    args = parser.parse_args(argv)

    results = validate_artifact_contracts()
    csv_path, md_path = write_reports(results)

    status = "PASS" if artifact_validation_passed(results) else "FAIL"
    print(f"Artifact validation: {status}")
    print(f"CSV: {csv_path}")
    print(f"Report: {md_path}")

    if args.strict and status != "PASS":
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
