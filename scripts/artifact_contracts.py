from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import pandas as pd

from backend.pick_evidence_columns import PICK_DRAWER_CONTEXT_COLUMNS, PICK_EVIDENCE_COLUMNS
from backend.project_paths import REPORTS_PATH


@dataclass(frozen=True)
class ArtifactContract:
    name: str
    path: Path
    required_columns: tuple[str, ...]
    duplicate_key_columns: tuple[str, ...] = ()
    nullable_required_columns: tuple[str, ...] = ()


ARTIFACT_CONTRACTS: tuple[ArtifactContract, ...] = (
    ArtifactContract(
        name="Prediction board with odds",
        path=REPORTS_PATH / "latest_batter_hit_predictions_with_odds.csv",
        required_columns=(
            "game_date",
            "batter_id",
            "batter_name",
            "team",
            "opponent",
            "sportsbook",
            "market",
            "line",
            "american_odds",
            "sportsbook_implied_probability_pct",
            "calibrated_hit_probability_pct",
            "blended_hit_probability_pct",
            "model_edge_pct",
            "odds_quality_flag",
            "data_quality_flag",
            "batting_order",
            "batter_season_xba_before",
            "batter_season_xslg_before",
            "batter_season_xwoba_before",
            "batter_season_hard_hit_rate_before",
            "batter_season_barrel_rate_before",
            "opp_pitcher_season_xba_allowed_before",
            "opp_pitcher_season_xslg_allowed_before",
            "opp_pitcher_season_xwoba_allowed_before",
            "opp_pitcher_season_hard_hit_rate_allowed_before",
            "opp_pitcher_season_barrel_rate_allowed_before",
            "pitcher_split_xwoba_allowed_before",
            "event_matchup_matches_prediction",
        ),
        duplicate_key_columns=(
            "game_date",
            "batter_id",
            "team",
            "sportsbook",
            "market",
            "line",
            "american_odds",
        ),
        nullable_required_columns=(
            "batter_id",
            "batting_order",
            "pitcher_split_xwoba_allowed_before",
        ),
    ),
    ArtifactContract(
        name="Recommended picks",
        path=REPORTS_PATH / "latest_recommended_batter_hit_picks.csv",
        required_columns=(
            "game_date",
            "batter_id",
            "batter_name",
            "team",
            "opponent",
            "batting_order",
            "opposing_starting_pitcher_name",
            *PICK_DRAWER_CONTEXT_COLUMNS,
            "sportsbook",
            "american_odds",
            "sportsbook_implied_probability_pct",
            "calibrated_hit_probability_pct",
            "blended_hit_probability_pct",
            "model_edge_pct",
            "data_quality_flag",
            "odds_quality_flag",
            "available_books_count",
            *PICK_EVIDENCE_COLUMNS,
        ),
        duplicate_key_columns=(
            "game_date",
            "batter_id",
            "team",
            "sportsbook",
            "american_odds",
        ),
        nullable_required_columns=("batter_id", "batting_order", "opposing_starting_pitcher_name"),
    ),
    ArtifactContract(
        name="Base prediction card",
        path=REPORTS_PATH / "latest_batter_hit_predictions.csv",
        required_columns=(
            "game_date",
            "batter_name",
            "team",
            "opponent",
            "calibrated_hit_probability_pct",
            "raw_hit_probability_pct",
            "batter_season_xwoba_before",
            "opp_pitcher_season_xwoba_allowed_before",
        ),
        duplicate_key_columns=("game_date", "batter_name", "team", "opponent"),
        nullable_required_columns=(
            "batter_season_xwoba_before",
            "opp_pitcher_season_xwoba_allowed_before",
        ),
    ),
)


def _missing_columns(df: pd.DataFrame, columns: Iterable[str]) -> list[str]:
    available = set(df.columns)
    return [column for column in columns if column not in available]


def validate_artifact_contract(contract: ArtifactContract) -> dict[str, object]:
    result: dict[str, object] = {
        "name": contract.name,
        "path": str(contract.path),
        "exists": contract.path.exists(),
        "rows": 0,
        "columns": 0,
        "missing_columns": [],
        "empty_required_columns": [],
        "duplicate_rows": 0,
        "status": "pass",
    }

    if not contract.path.exists():
        result["status"] = "fail"
        result["missing_columns"] = list(contract.required_columns)
        return result

    try:
        df = pd.read_csv(contract.path)
    except Exception as exc:
        result["status"] = "fail"
        result["read_error"] = str(exc)
        return result

    result["rows"] = int(len(df))
    result["columns"] = int(len(df.columns))

    missing_columns = _missing_columns(df, contract.required_columns)
    result["missing_columns"] = missing_columns

    empty_required_columns: list[str] = []
    if len(df) > 0:
        for column in contract.required_columns:
            if column in df.columns and column not in contract.nullable_required_columns:
                if df[column].isna().all() or df[column].astype(str).str.strip().replace({"nan": ""}).eq("").all():
                    empty_required_columns.append(column)
    result["empty_required_columns"] = empty_required_columns

    duplicate_key_columns = [column for column in contract.duplicate_key_columns if column in df.columns]
    if duplicate_key_columns and len(df) > 0:
        result["duplicate_rows"] = int(df.duplicated(subset=duplicate_key_columns, keep=False).sum())

    if missing_columns or empty_required_columns or int(result["duplicate_rows"]) > 0:
        result["status"] = "fail"

    return result


def validate_artifact_contracts(
    contracts: Iterable[ArtifactContract] = ARTIFACT_CONTRACTS,
) -> list[dict[str, object]]:
    return [validate_artifact_contract(contract) for contract in contracts]


def artifact_validation_passed(results: Iterable[dict[str, object]]) -> bool:
    return all(result.get("status") == "pass" for result in results)
