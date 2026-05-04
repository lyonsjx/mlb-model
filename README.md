# MLB Batter Hit Model

Local MLB batter-hit prediction pipeline and dashboard.

The project imports Statcast/results data, builds derived batter and pitcher
features, predicts over 0.5 hit probabilities, joins sportsbook odds, writes
daily reports, and exposes the latest outputs through a FastAPI backend and
React dashboard.

## Project Layout

- `scripts/` - data import, feature generation, prediction, odds joining, report generation, and daily workflow scripts.
- `backend/` - shared database configuration and SQLAlchemy engine.
- `webapp/backend/` - FastAPI app for the dashboard and pipeline actions.
- `webapp/frontend/` - Vite/React dashboard.
- `config/` - local dashboard settings, such as bankroll configuration.
- `data/`, `reports/`, `logs/`, `models/` - generated/local runtime artifacts.

Generated artifacts, local logs, model files, virtual environments, node
dependencies, and `.env` secrets are intentionally ignored by git.

## Requirements

Python dependencies are pinned in `requirements.txt`. The project expects a
local `.env` containing the values shown in `.env.example`:

```text
DATABASE_URL=...
THE_ODDS_API_KEY=...
SPORTSGAMEODDS_API_KEY=...
VITE_API_BASE_URL=http://127.0.0.1:8001
```

The checked-in scripts assume the project lives at:

```text
/Users/jameslyons/projects/mlb-model
```

Several automation scripts and dashboard endpoints use `.venv/bin/python`
inside that directory.

## Common Commands

Create or refresh the Python environment:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
```

Run the morning data/results update:

```bash
.venv/bin/python scripts/run_daily_update.py
```

Generate today's batter-hit card and recommended picks with SportsGameOdds:

```bash
.venv/bin/python scripts/run_daily_predictions_with_sgo_odds.py
```

Backfill regular-season Statcast for the previous three completed seasons:

```bash
.venv/bin/python scripts/backfill_statcast_history.py --seasons 2023,2024,2025 --sleep-seconds 1 --rebuild-derived --retrain-model
```

Preview the regular-season backfill without writing data:

```bash
.venv/bin/python scripts/backfill_statcast_history.py --seasons 2023,2024,2025 --dry-run
```

Check pipeline freshness and automation status:

```bash
.venv/bin/python scripts/check_daily_pipeline_status.py
```

Build the production matchup training table for all available game rows:

```bash
.venv/bin/python scripts/create_batter_hit_matchup_training.py
```

Compare the model against sportsbook implied probability and model/market blends:

```bash
.venv/bin/python scripts/backtest_model_market_blends.py --include-live-odds
```

Backtest the historical SportsGameOdds pull against settled batter outcomes with
a pre-holdout model:

```bash
.venv/bin/python scripts/backtest_historical_sgo_model_market.py
```

Probe/backfill historical SportsGameOdds batter-hit odds:

```bash
.venv/bin/python scripts/backfill_sgo_historical_batter_hit_odds.py --date 2025-09-28 --include-live-odds
.venv/bin/python scripts/backfill_sgo_historical_batter_hit_odds.py --seasons 2023,2024,2025 --include-live-odds --sleep-seconds 7
```

Historical SGO rows are final/closing snapshots, so the saved bookmaker entries
are usually no longer marked as currently available. The historical backfill
keeps those unavailable bookmaker rows and stops automatically after repeated
rate-limit responses; rerun it later to resume from existing files.

Run smoke tests:

```bash
.venv/bin/python -m unittest discover -s tests
```

Run the API locally:

```bash
.venv/bin/uvicorn webapp.backend.main:app --reload --port 8001
```

Run the React dashboard:

```bash
cd webapp/frontend
npm install
npm run dev
```

## Daily Workflow

The full daily path is:

1. Import yesterday's Statcast data.
2. Rebuild derived batter/pitcher tables and views.
3. Evaluate yesterday's predictions and update calibration history.
4. Import today's posted lineups.
5. Generate calibrated batter-hit probabilities.
6. Import SportsGameOdds batter-hit odds.
7. Join predictions to odds, calculate edge, and write reports.
8. Create the stricter recommended-picks report.

The latest dashboard files are written under `reports/latest_*`.

## Model Goals

The current model-quality targets are tracked in
[`docs/model_performance_targets.md`](docs/model_performance_targets.md). The
near-term broad-model goal is roughly 63% holdout accuracy with Brier score below
0.230, while keeping calibration and betting-filter quality healthy.

## Scheduled Automation

Two `launchd` jobs are the canonical automation path:

- `com.james.mlb-model.db-update` runs at 8:30 AM and executes `scripts/run_daily_update.py`.
- `com.james.mlb-model.pick-refresh` runs every 15 minutes and executes `scripts/run_if_ready.py`.
- The app backend starts an in-app weekly retrain scheduler on Railway by default. It checks Monday at 9:15 AM America/Toronto time, after the daily update window, and runs `scripts/run_weekly_model_retrain.py` once per week. The script rebuilds derived tables, retrains only when enough new completed-game rows exist, backs up the previous model, refreshes key model-quality reports, and writes `reports/latest_weekly_model_retrain.md`.

`run_if_ready.py` checks lineup readiness before refreshing picks. It keeps per-date state in `logs/lineup_state_YYYY-MM-DD.json`, runs when a game first gets complete posted lineups, retries if a prior lineup-triggered workflow failed, and does one late pregame odds refresh inside 90 minutes of first pitch. When it runs the pick workflow, it calls `scripts/run_daily_predictions_with_sgo_odds.py --skip-db-update` so daytime refreshes do not rebuild the database.

The daily update also syncs `config/bankroll_settings.json` from settled bet-log profit and loss after settlement.

Manual weekly retrain check:

```bash
.venv/bin/python scripts/run_weekly_model_retrain.py
```

Scheduler environment overrides:

- `ENABLE_WEEKLY_MODEL_RETRAIN_SCHEDULER=0` disables the in-app weekly retrain scheduler.
- `WEEKLY_MODEL_RETRAIN_HOUR_LOCAL`, `WEEKLY_MODEL_RETRAIN_MINUTE_LOCAL`, and `WEEKLY_MODEL_RETRAIN_TIMEZONE` adjust the Monday schedule.
- `WEEKLY_MODEL_RETRAIN_CHECK_INTERVAL_SECONDS` controls how often the app checks whether the Monday window is open.

Manual override when you intentionally want to retrain outside the Monday window:

```bash
.venv/bin/python scripts/run_weekly_model_retrain.py --force
```

Check automation health with:

```bash
.venv/bin/python scripts/check_daily_pipeline_status.py
```

This project is a screening and research tool, not betting advice. Manually
review odds, lineup status, weather, and late scratches before acting on any
output.
