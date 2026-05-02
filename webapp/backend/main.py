

from pathlib import Path
import base64
import json
import os
import secrets
import subprocess
import sys
from datetime import date, datetime
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

sys.path.append(str(Path(__file__).resolve().parents[2]))

from backend.project_paths import (
    CONFIG_PATH,
    DATA_PATH,
    PROJECT_ROOT,
    PROJECT_VENV_PYTHON,
    REPORTS_PATH,
)

BANKROLL_SETTINGS_PATH = CONFIG_PATH / "bankroll_settings.json"
BET_LOG_PATH = DATA_PATH / "bet_log.csv"
FRONTEND_DIST_PATH = PROJECT_ROOT / "webapp" / "frontend" / "dist"

LATEST_FILES = {
    "recommended_picks_csv": REPORTS_PATH / "latest_recommended_batter_hit_picks.csv",
    "recommended_picks_md": REPORTS_PATH / "latest_recommended_batter_hit_picks.md",
    "daily_card_md": REPORTS_PATH / "latest_daily_batter_hit_card.md",
    "sgo_quality_md": REPORTS_PATH / "latest_sgo_odds_quality.md",
    "edge_report_csv": REPORTS_PATH / "latest_batter_hit_predictions_with_odds.csv",
    "evaluation_summary_md": REPORTS_PATH / "latest_batter_hit_prediction_results_summary.md",
    "evaluation_results_csv": REPORTS_PATH / "latest_batter_hit_prediction_results.csv",
    "evaluation_history_csv": REPORTS_PATH / "latest_batter_hit_evaluation_history.csv",
    "evaluation_history_md": REPORTS_PATH / "latest_batter_hit_evaluation_history_summary.md",
    "calibration_md": REPORTS_PATH / "latest_batter_hit_calibration_report.md",
    "calibration_history_csv": REPORTS_PATH / "batter_hit_calibration_history.csv",
    "lineup_coverage_csv": REPORTS_PATH / "latest_lineup_coverage.csv",
}

BET_LOG_COLUMNS = [
    "bet_date",
    "game_date",
    "batter_id",
    "batter_name",
    "team",
    "opponent",
    "sportsbook",
    "market",
    "line",
    "american_odds",
    "stake_units",
    "stake_dollars",
    "status",
    "result",
    "profit_loss_dollars",
    "notes",
]

DEFAULT_BANKROLL_SETTINGS = {
    "starting_bankroll": 1000,
    "current_bankroll": 1000,
    "unit_pct": 1.0,
    "standard_units": 1.0,
    "strong_edge_units": 1.5,
    "strong_edge_threshold_pct": 6.0,
    "max_units_per_pick": 2.0,
}


app = FastAPI(title="MLB Model API")


def get_allowed_origins():
    configured_origins = os.getenv("ALLOWED_ORIGINS", "")
    origins = [
        origin.strip()
        for origin in configured_origins.split(",")
        if origin.strip()
    ]

    return origins or [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


def unauthorized_response():
    return Response(
        status_code=401,
        headers={"WWW-Authenticate": 'Basic realm="MLB Model"'},
        content="Authentication required",
    )


@app.middleware("http")
async def basic_auth(request: Request, call_next):
    dashboard_password = os.getenv("DASHBOARD_PASSWORD")

    if not dashboard_password or request.url.path == "/api/health":
        return await call_next(request)

    authorization = request.headers.get("Authorization", "")

    if not authorization.startswith("Basic "):
        return unauthorized_response()

    try:
        decoded_credentials = base64.b64decode(authorization.removeprefix("Basic ")).decode("utf-8")
        username, password = decoded_credentials.split(":", 1)
    except (ValueError, UnicodeDecodeError):
        return unauthorized_response()

    expected_username = os.getenv("DASHBOARD_USERNAME", "admin")
    username_matches = secrets.compare_digest(username, expected_username)
    password_matches = secrets.compare_digest(password, dashboard_password)

    if not username_matches or not password_matches:
        return unauthorized_response()

    return await call_next(request)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_allowed_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class BankrollSettings(BaseModel):
    starting_bankroll: float
    current_bankroll: float
    unit_pct: float
    standard_units: float
    strong_edge_units: float
    strong_edge_threshold_pct: float
    max_units_per_pick: float


class BetLogRow(BaseModel):
    bet_date: str = ""
    game_date: str = ""
    batter_id: str = ""
    batter_name: str = ""
    team: str = ""
    opponent: str = ""
    sportsbook: str = ""
    market: str = "over_hits"
    line: float = 0.5
    american_odds: float = 0
    stake_units: float = 0
    stake_dollars: float = 0
    status: str = "Pending"
    result: str = "Pending"
    profit_loss_dollars: float = 0
    notes: str = ""


class BetLogUpdate(BaseModel):
    rows: list[BetLogRow]


def clean_value(value: Any):
    """
    Converts pandas/numpy missing values and non-JSON-safe floats to None.
    """
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass

    return value


def sanitize_for_json(value: Any):
    """
    Recursively converts pandas/numpy missing values to JSON-safe None values.
    """
    if isinstance(value, dict):
        return {key: sanitize_for_json(item) for key, item in value.items()}

    if isinstance(value, list):
        return [sanitize_for_json(item) for item in value]

    return clean_value(value)


def dataframe_to_records(df: pd.DataFrame) -> list[dict[str, Any]]:
    cleaned_df = df.copy().astype(object)
    cleaned_df = cleaned_df.where(pd.notnull(cleaned_df), None)
    records = cleaned_df.to_dict(orient="records")
    return sanitize_for_json(records)


def read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path)



def read_markdown(path: Path) -> str:
    if not path.exists():
        return ""
    return path.read_text()


def get_file_status(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {
            "exists": False,
            "path": str(path),
            "name": path.name,
            "modified_at": None,
            "size_bytes": None,
        }

    stat = path.stat()
    return {
        "exists": True,
        "path": str(path),
        "name": path.name,
        "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
        "size_bytes": int(stat.st_size),
    }


def read_bankroll_settings() -> dict[str, Any]:
    if not BANKROLL_SETTINGS_PATH.exists():
        return DEFAULT_BANKROLL_SETTINGS.copy()

    try:
        loaded_settings = json.loads(BANKROLL_SETTINGS_PATH.read_text())
    except json.JSONDecodeError:
        return DEFAULT_BANKROLL_SETTINGS.copy()

    settings = DEFAULT_BANKROLL_SETTINGS.copy()
    settings.update(loaded_settings)
    return settings


def save_bankroll_settings(settings: dict[str, Any]) -> None:
    CONFIG_PATH.mkdir(parents=True, exist_ok=True)
    BANKROLL_SETTINGS_PATH.write_text(json.dumps(settings, indent=2))


def read_bet_log() -> pd.DataFrame:
    if not BET_LOG_PATH.exists():
        return pd.DataFrame(columns=BET_LOG_COLUMNS)

    df = pd.read_csv(BET_LOG_PATH)

    for column in BET_LOG_COLUMNS:
        if column not in df.columns:
            df[column] = None

    return df[BET_LOG_COLUMNS].copy()


def save_bet_log(df: pd.DataFrame) -> None:
    DATA_PATH.mkdir(parents=True, exist_ok=True)

    if len(df) == 0:
        empty_df = pd.DataFrame(columns=BET_LOG_COLUMNS)
        empty_df.to_csv(BET_LOG_PATH, index=False)
        return

    for column in BET_LOG_COLUMNS:
        if column not in df.columns:
            df[column] = None

    df[BET_LOG_COLUMNS].to_csv(BET_LOG_PATH, index=False)


def american_odds_profit_on_one_unit(american_odds: float) -> float:
    odds = float(american_odds)
    if odds > 0:
        return odds / 100
    if odds < 0:
        return 100 / abs(odds)
    return 0.0


def calculate_bet_profit_loss(status: str, result: str, american_odds: float, stake_dollars: float) -> float:
    if status != "Settled":
        return 0.0
    if result == "Win":
        return american_odds_profit_on_one_unit(american_odds) * stake_dollars
    if result == "Loss":
        return -stake_dollars
    if result == "Push/Void":
        return 0.0
    return 0.0


# --- Normalization helpers for bet log ---
def normalize_market_value(value: Any) -> str:
    text_value = str(value).strip().lower()
    market_aliases = {
        "": "over_hits",
        "hits": "over_hits",
        "hit": "over_hits",
        "batter_hits": "over_hits",
        "over 0.5 hits": "over_hits",
        "over_hits": "over_hits",
    }
    return market_aliases.get(text_value, text_value)


def normalize_date_string(value: Any) -> str:
    text_value = str(value).strip()
    if not text_value or text_value.lower() == "nan":
        return ""
    try:
        return pd.to_datetime(text_value, errors="raise").strftime("%Y-%m-%d")
    except Exception:
        return text_value


def normalize_bet_log_df(df: pd.DataFrame) -> pd.DataFrame:
    if len(df) == 0:
        return pd.DataFrame(columns=BET_LOG_COLUMNS)

    working_df = df.copy()

    for column in BET_LOG_COLUMNS:
        if column not in working_df.columns:
            working_df[column] = None

    working_df["bet_date"] = working_df["bet_date"].apply(normalize_date_string)
    working_df["game_date"] = working_df["game_date"].apply(normalize_date_string)
    working_df["batter_id"] = (
        pd.to_numeric(working_df["batter_id"], errors="coerce")
        .apply(lambda value: "" if pd.isna(value) else str(int(value)))
    )
    working_df["batter_name"] = working_df["batter_name"].astype(str).str.strip()
    working_df["team"] = working_df["team"].astype(str).str.strip().str.upper()
    working_df["opponent"] = working_df["opponent"].astype(str).str.strip().str.upper()
    working_df["sportsbook"] = working_df["sportsbook"].astype(str).str.strip()
    working_df["market"] = working_df["market"].apply(normalize_market_value)
    working_df["notes"] = working_df["notes"].astype(str).str.strip()

    for column in ["line", "american_odds", "stake_units", "stake_dollars", "profit_loss_dollars"]:
        working_df[column] = pd.to_numeric(working_df[column], errors="coerce").fillna(0)

    working_df["status"] = working_df["status"].astype(str).str.strip().replace({"": "Pending"})
    working_df["result"] = working_df["result"].astype(str).str.strip().replace({"": "Pending"})

    working_df.loc[working_df["line"] == 0, "line"] = 0.5
    return working_df[BET_LOG_COLUMNS].copy()


def summarize_bet_log(df: pd.DataFrame) -> dict[str, Any]:
    if len(df) == 0:
        return {
            "logged_bets": 0,
            "pending_bets": 0,
            "settled_bets": 0,
            "pending_exposure": 0.0,
            "settled_profit_loss": 0.0,
            "settled_roi_pct": 0.0,
        }

    working_df = df.copy()
    for column in ["stake_dollars", "profit_loss_dollars"]:
        working_df[column] = pd.to_numeric(working_df[column], errors="coerce").fillna(0)

    settled_df = working_df[working_df["status"] == "Settled"].copy()
    pending_df = working_df[working_df["status"] == "Pending"].copy()

    settled_profit_loss = float(settled_df["profit_loss_dollars"].sum())
    settled_staked = float(settled_df["stake_dollars"].sum())
    pending_exposure = float(pending_df["stake_dollars"].sum())
    settled_roi_pct = settled_profit_loss / settled_staked * 100 if settled_staked else 0.0

    return {
        "logged_bets": int(len(working_df)),
        "pending_bets": int(len(pending_df)),
        "settled_bets": int(len(settled_df)),
        "pending_exposure": pending_exposure,
        "settled_profit_loss": settled_profit_loss,
        "settled_roi_pct": settled_roi_pct,
    }


def add_bet_sizing(picks_df: pd.DataFrame, settings: dict[str, Any]) -> pd.DataFrame:
    if len(picks_df) == 0:
        return picks_df

    sized_df = picks_df.copy()
    unit_size = float(settings["current_bankroll"]) * (float(settings["unit_pct"]) / 100)

    def suggested_units(edge_pct):
        if pd.isna(edge_pct):
            return 0.0
        if float(edge_pct) >= float(settings["strong_edge_threshold_pct"]):
            return min(float(settings["strong_edge_units"]), float(settings["max_units_per_pick"]))
        return min(float(settings["standard_units"]), float(settings["max_units_per_pick"]))

    sized_df["suggested_units"] = sized_df["model_edge_pct"].apply(suggested_units)
    sized_df["suggested_stake_dollars"] = sized_df["suggested_units"] * unit_size
    return sized_df


def build_first_pitch_lookup(coverage_df: pd.DataFrame) -> dict[str, Any]:
    if len(coverage_df) == 0:
        return {}

    required_columns = {"away_team", "home_team", "first_pitch_time_utc"}
    if not required_columns.issubset(coverage_df.columns):
        return {}

    lookup = {}
    for _, row in coverage_df.iterrows():
        away_team = str(row["away_team"])
        home_team = str(row["home_team"])
        first_pitch_time = clean_value(row["first_pitch_time_utc"])
        lookup[f"{away_team} vs {home_team}"] = first_pitch_time
        lookup[f"{home_team} vs {away_team}"] = first_pitch_time
    return lookup


def build_games_summary(
    edge_df: pd.DataFrame,
    picks_df: pd.DataFrame,
    coverage_df: pd.DataFrame | None = None,
) -> list[dict[str, Any]]:
    if len(edge_df) == 0 or "team" not in edge_df.columns or "opponent" not in edge_df.columns:
        return []

    edge_working_df = edge_df.copy()
    if (
        coverage_df is not None
        and len(coverage_df) > 0
        and "game_date" in coverage_df.columns
        and "game_date" in edge_working_df.columns
    ):
        coverage_dates = set(coverage_df["game_date"].dropna().astype(str))
        edge_working_df = edge_working_df[edge_working_df["game_date"].astype(str).isin(coverage_dates)].copy()

    edge_working_df["matchup"] = edge_working_df["team"].astype(str) + " vs " + edge_working_df["opponent"].astype(str)

    if len(picks_df) > 0 and "team" in picks_df.columns and "opponent" in picks_df.columns:
        picks_working_df = picks_df.copy()
        if (
            coverage_df is not None
            and len(coverage_df) > 0
            and "game_date" in coverage_df.columns
            and "game_date" in picks_working_df.columns
        ):
            coverage_dates = set(coverage_df["game_date"].dropna().astype(str))
            picks_working_df = picks_working_df[picks_working_df["game_date"].astype(str).isin(coverage_dates)].copy()

        picks_working_df["matchup"] = picks_working_df["team"].astype(str) + " vs " + picks_working_df["opponent"].astype(str)
    else:
        picks_working_df = pd.DataFrame(columns=["matchup"])

    if (
        coverage_df is not None
        and len(coverage_df) > 0
        and {"away_team", "home_team"}.issubset(coverage_df.columns)
    ):
        rows = []

        for _, coverage_row in coverage_df.iterrows():
            away_team = str(coverage_row["away_team"])
            home_team = str(coverage_row["home_team"])
            matchup_keys = {
                f"{away_team} vs {home_team}",
                f"{home_team} vs {away_team}",
            }
            matchup_edge_df = edge_working_df[edge_working_df["matchup"].isin(matchup_keys)].copy()
            matchup_picks_df = picks_working_df[picks_working_df["matchup"].isin(matchup_keys)].copy()

            if len(matchup_edge_df) == 0 and len(matchup_picks_df) == 0:
                continue

            rows.append(
                {
                    "matchup": f"{away_team} vs {home_team}",
                    "recommended_picks": int(len(matchup_picks_df)),
                    "edge_rows": int(len(matchup_edge_df)),
                    "first_pitch_time_utc": clean_value(coverage_row.get("first_pitch_time_utc")),
                    "max_edge_pct": clean_value(matchup_edge_df["model_edge_pct"].max())
                    if "model_edge_pct" in matchup_edge_df.columns
                    else None,
                    "avg_edge_pct": clean_value(matchup_edge_df["model_edge_pct"].mean())
                    if "model_edge_pct" in matchup_edge_df.columns
                    else None,
                }
            )

        return rows

    first_pitch_lookup = build_first_pitch_lookup(coverage_df) if coverage_df is not None else {}
    rows = []
    for matchup in sorted(edge_working_df["matchup"].dropna().unique().tolist()):
        matchup_edge_df = edge_working_df[edge_working_df["matchup"] == matchup].copy()
        matchup_picks_df = picks_working_df[picks_working_df["matchup"] == matchup].copy()
        rows.append(
            {
                "matchup": matchup,
                "recommended_picks": int(len(matchup_picks_df)),
                "edge_rows": int(len(matchup_edge_df)),
                "first_pitch_time_utc": first_pitch_lookup.get(matchup),
                "max_edge_pct": clean_value(matchup_edge_df["model_edge_pct"].max()) if "model_edge_pct" in matchup_edge_df.columns else None,
                "avg_edge_pct": clean_value(matchup_edge_df["model_edge_pct"].mean()) if "model_edge_pct" in matchup_edge_df.columns else None,
            }
        )
    return rows


@app.get("/api/health")
def health():
    return {"status": "ok", "project_root": str(PROJECT_ROOT)}


@app.get("/api/recommended-picks")
def recommended_picks():
    settings = read_bankroll_settings()
    picks_df = read_csv(LATEST_FILES["recommended_picks_csv"])
    picks_df = add_bet_sizing(picks_df, settings)
    return {"rows": dataframe_to_records(picks_df)}


@app.get("/api/edge-report")
def edge_report():
    edge_df = read_csv(LATEST_FILES["edge_report_csv"])
    return {"rows": dataframe_to_records(edge_df)}



@app.get("/api/todays-games")
def todays_games():
    picks_df = read_csv(LATEST_FILES["recommended_picks_csv"])
    edge_df = read_csv(LATEST_FILES["edge_report_csv"])
    coverage_df = read_csv(LATEST_FILES["lineup_coverage_csv"])
    return {
        "summary": build_games_summary(edge_df, picks_df, coverage_df),
        "recommended_picks": dataframe_to_records(picks_df),
        "edge_rows": dataframe_to_records(edge_df),
    }



# New endpoint for lineup coverage
@app.get("/api/lineup-coverage")
def lineup_coverage():
    coverage_df = read_csv(LATEST_FILES["lineup_coverage_csv"])

    if len(coverage_df) == 0:
        return {
            "available": False,
            "summary": {
                "total_games": 0,
                "games_with_both_lineups": 0,
                "games_with_any_lineup": 0,
                "posted_team_lineups": 0,
                "total_team_lineups": 0,
                "missing_team_lineups": 0,
                "imported_batters": 0,
            },
            "rows": [],
        }

    bool_columns = [
        "away_lineup_posted",
        "home_lineup_posted",
        "any_lineup_posted",
        "both_lineups_posted",
    ]

    for column in bool_columns:
        if column in coverage_df.columns:
            coverage_df[column] = coverage_df[column].astype(bool)

    total_games = int(len(coverage_df))
    games_with_both_lineups = int(coverage_df["both_lineups_posted"].sum()) if "both_lineups_posted" in coverage_df.columns else 0
    games_with_any_lineup = int(coverage_df["any_lineup_posted"].sum()) if "any_lineup_posted" in coverage_df.columns else 0
    posted_team_lineups = int(coverage_df["posted_lineup_teams_count"].sum()) if "posted_lineup_teams_count" in coverage_df.columns else 0
    total_team_lineups = total_games * 2
    missing_team_lineups = total_team_lineups - posted_team_lineups

    imported_batters = 0
    if "away_batters_imported" in coverage_df.columns:
        imported_batters += int(pd.to_numeric(coverage_df["away_batters_imported"], errors="coerce").fillna(0).sum())
    if "home_batters_imported" in coverage_df.columns:
        imported_batters += int(pd.to_numeric(coverage_df["home_batters_imported"], errors="coerce").fillna(0).sum())

    return {
        "available": True,
        "summary": {
            "total_games": total_games,
            "games_with_both_lineups": games_with_both_lineups,
            "games_with_any_lineup": games_with_any_lineup,
            "posted_team_lineups": posted_team_lineups,
            "total_team_lineups": total_team_lineups,
            "missing_team_lineups": missing_team_lineups,
            "imported_batters": imported_batters,
        },
        "rows": dataframe_to_records(coverage_df),
    }


# File status endpoint
@app.get("/api/file-status")
def file_status():
    tracked_files = {
        "recommended_picks_csv": LATEST_FILES["recommended_picks_csv"],
        "edge_report_csv": LATEST_FILES["edge_report_csv"],
        "daily_card_md": LATEST_FILES["daily_card_md"],
        "sgo_quality_md": LATEST_FILES["sgo_quality_md"],
        "evaluation_results_csv": LATEST_FILES["evaluation_results_csv"],
        "evaluation_history_csv": LATEST_FILES["evaluation_history_csv"],
        "calibration_md": LATEST_FILES["calibration_md"],
        "lineup_coverage_csv": LATEST_FILES["lineup_coverage_csv"],
        "bet_log_csv": BET_LOG_PATH,
        "bankroll_settings_json": BANKROLL_SETTINGS_PATH,
    }

    statuses = {key: get_file_status(path) for key, path in tracked_files.items()}

    return {
        "files": statuses,
    }


@app.get("/api/bankroll")
def bankroll():
    settings = read_bankroll_settings()
    starting_bankroll = float(settings["starting_bankroll"])
    current_bankroll = float(settings["current_bankroll"])
    unit_size = current_bankroll * (float(settings["unit_pct"]) / 100)
    profit_loss = current_bankroll - starting_bankroll
    roi_pct = profit_loss / starting_bankroll * 100 if starting_bankroll else 0.0
    return {
        "settings": settings,
        "metrics": {
            "unit_size_dollars": unit_size,
            "profit_loss_dollars": profit_loss,
            "roi_pct": roi_pct,
        },
    }


@app.put("/api/bankroll")
def update_bankroll(settings: BankrollSettings):
    save_bankroll_settings(settings.model_dump())
    return {"status": "saved", "settings": settings.model_dump()}


@app.get("/api/bet-log")
def bet_log():
    df = read_bet_log()
    return {
        "summary": summarize_bet_log(df),
        "rows": dataframe_to_records(df),
    }


@app.put("/api/bet-log")
def update_bet_log(payload: BetLogUpdate):
    df = pd.DataFrame([row.model_dump() for row in payload.rows])

    if len(df) == 0:
        empty_df = pd.DataFrame(columns=BET_LOG_COLUMNS)
        save_bet_log(empty_df)
        return {
            "status": "saved",
            "summary": summarize_bet_log(empty_df),
            "rows": dataframe_to_records(empty_df),
        }

    df = normalize_bet_log_df(df)

    df["profit_loss_dollars"] = df.apply(
        lambda row: calculate_bet_profit_loss(
            status=row["status"],
            result=row["result"],
            american_odds=row["american_odds"],
            stake_dollars=row["stake_dollars"],
        ),
        axis=1,
    )

    save_bet_log(df)
    return {"status": "saved", "summary": summarize_bet_log(df), "rows": dataframe_to_records(df)}


@app.post("/api/bet-log/add")
def add_bets(payload: BetLogUpdate):
    existing_df = normalize_bet_log_df(read_bet_log())
    new_df = normalize_bet_log_df(pd.DataFrame([row.model_dump() for row in payload.rows]))
    combined_df = normalize_bet_log_df(pd.concat([existing_df, new_df], ignore_index=True))
    save_bet_log(combined_df)
    return {"status": "saved", "summary": summarize_bet_log(combined_df), "rows": dataframe_to_records(combined_df)}


@app.post("/api/bet-log/settle")
def settle_bets():
    result = subprocess.run(
        [str(PROJECT_VENV_PYTHON), "scripts/settle_bet_log.py"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise HTTPException(status_code=500, detail=result.stderr or result.stdout)
    df = read_bet_log()
    return {"status": "settled", "output": result.stdout, "summary": summarize_bet_log(df), "rows": dataframe_to_records(df)}


# --- Inserted pipeline endpoints ---

@app.post("/api/pipeline/generate-picks")
def generate_picks(target_date: str | None = None):
    run_date = target_date or date.today().strftime("%Y-%m-%d")

    result = subprocess.run(
        [
            str(PROJECT_VENV_PYTHON),
            "scripts/run_daily_predictions_with_sgo_odds.py",
            "--date",
            run_date,
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise HTTPException(status_code=500, detail=result.stderr or result.stdout)

    return {
        "status": "complete",
        "date": run_date,
        "output": result.stdout,
    }


@app.post("/api/pipeline/run-daily-update")
def run_daily_update():
    result = subprocess.run(
        [str(PROJECT_VENV_PYTHON), "scripts/run_daily_update.py"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )

    if result.returncode != 0:
        raise HTTPException(status_code=500, detail=result.stderr or result.stdout)

    return {
        "status": "complete",
        "output": result.stdout,
    }


@app.post("/api/bankroll/sync-from-bets")
def sync_bankroll_from_bets():
    settings = read_bankroll_settings()
    bet_log_df = read_bet_log()
    summary = summarize_bet_log(bet_log_df)
    settings["current_bankroll"] = float(settings["starting_bankroll"]) + float(summary["settled_profit_loss"])
    save_bankroll_settings(settings)
    return {"status": "synced", "settings": settings, "bet_summary": summary}


@app.get("/api/reports/{report_name}")
def report_markdown(report_name: str):
    allowed_reports = {
        "recommended-picks": LATEST_FILES["recommended_picks_md"],
        "daily-card": LATEST_FILES["daily_card_md"],
        "sgo-quality": LATEST_FILES["sgo_quality_md"],
        "evaluation-summary": LATEST_FILES["evaluation_summary_md"],
        "evaluation-history": LATEST_FILES["evaluation_history_md"],
        "calibration": LATEST_FILES["calibration_md"],
    }
    if report_name not in allowed_reports:
        raise HTTPException(status_code=404, detail="Unknown report")
    return {"name": report_name, "markdown": read_markdown(allowed_reports[report_name])}


@app.get("/api/overview")
def overview():
    settings = read_bankroll_settings()
    picks_df = add_bet_sizing(read_csv(LATEST_FILES["recommended_picks_csv"]), settings)
    edge_df = read_csv(LATEST_FILES["edge_report_csv"])
    calibration_df = read_csv(LATEST_FILES["calibration_history_csv"])
    coverage_df = read_csv(LATEST_FILES["lineup_coverage_csv"])
    bet_log_df = read_bet_log()

    calibration_summary = None
    if len(calibration_df) > 0 and "summary_type" in calibration_df.columns and "section" in calibration_df.columns:
        filtered_df = calibration_df[
            (calibration_df["summary_type"] == "overall")
            & (calibration_df["section"] == "unique_best_price_rows")
        ].copy()
        if len(filtered_df) > 0:
            calibration_summary = sanitize_for_json(filtered_df.iloc[0].where(pd.notnull(filtered_df.iloc[0]), None).to_dict())

    return {
        "recommended_picks_count": int(len(picks_df)),
        "max_edge_pct": sanitize_for_json(clean_value(picks_df["model_edge_pct"].max())) if len(picks_df) and "model_edge_pct" in picks_df.columns else None,
        "avg_edge_pct": sanitize_for_json(clean_value(picks_df["model_edge_pct"].mean())) if len(picks_df) and "model_edge_pct" in picks_df.columns else None,
        "top_picks": dataframe_to_records(picks_df.sort_values("model_edge_pct", ascending=False).head(6)) if len(picks_df) else [],
        "games_summary": build_games_summary(edge_df, picks_df, coverage_df),
        "bet_summary": summarize_bet_log(bet_log_df),
        "bankroll": bankroll(),
        "calibration_summary": calibration_summary,
    }


@app.get("/api/pipeline/status")
def pipeline_status():
    result = subprocess.run(
        [str(PROJECT_VENV_PYTHON), "scripts/check_daily_pipeline_status.py"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
    )
    return {
        "returncode": result.returncode,
        "healthy": result.returncode == 0 and "Status: healthy" in result.stdout,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


if (FRONTEND_DIST_PATH / "assets").exists():
    app.mount(
        "/assets",
        StaticFiles(directory=FRONTEND_DIST_PATH / "assets"),
        name="assets",
    )


@app.get("/")
def serve_frontend_index():
    index_path = FRONTEND_DIST_PATH / "index.html"

    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend build not found")

    return FileResponse(index_path)


@app.get("/{full_path:path}")
def serve_frontend_route(full_path: str):
    if full_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="API route not found")

    index_path = FRONTEND_DIST_PATH / "index.html"

    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend build not found")

    return FileResponse(index_path)
