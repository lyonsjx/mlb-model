# MLB Batter-Hit Model — System Overview

**Last audited:** 2026-05-17

This is a single, comprehensive map of the entire project — what every directory does, what every important script does, how the daily and weekly automation flows, what the FastAPI backend exposes, what the React frontend renders, what's in the database, and how the deploy works. It is intended to be the document you read first if you have to come back to this project after time away or hand it to someone new.

The repo is a private, single-operator MLB batter-hit (over 0.5 hits) prediction and betting-screening system. It pulls Statcast and MLB Stats API data into Postgres, builds derived feature tables, trains a gradient-boosting probability model, joins predictions to live SportsGameOdds (SGO) prop odds, applies segment calibration and portfolio rules, and surfaces recommended picks through a React dashboard backed by FastAPI. It is described in the README as a screening/research tool, not betting advice.

---

## 1. Top-level layout

```
/Users/jameslyons/projects/mlb-model/
├── backend/                      shared library (db, config, dashboard store, rules)
├── scripts/                      94 scripts: import, build, train, predict, audit, backtest
├── webapp/
│   ├── backend/main.py           FastAPI app (one 8500-line module)
│   └── frontend/                 Vite + React 19 + TypeScript SPA
├── config/                       bankroll_settings.json, segment_calibration_map.csv
├── data/                         daily SGO odds CSVs, bet_log.csv, historical odds, snapshots
├── reports/                      377 dated + 53 latest_* generated reports
├── models/                       8 .joblib model artifacts + backups/
├── logs/                         daily run logs + lineup_state_*.json + run_if_ready_log.csv
├── tests/                        20 unittest modules, ~600 assertions
├── docs/                         model_performance_targets.md, staleness_and_durability_audit.md, this file
├── notebooks/                    research notebooks (gitignored)
├── seed/                         seed data + reports shipped in the Docker image
├── backups/                      JSON snapshots of DB dashboard state
├── dashboard.py                  LEGACY Streamlit dashboard (local dev only, not deployed)
├── Dockerfile                    Node 22 build of frontend + Python 3.12 runtime for FastAPI
├── RAILWAY_DEPLOY.md             4-service Railway deploy spec
├── railway.json                  Railway builder/healthcheck/restart policy
├── requirements.txt              fastapi 0.136, pandas 3.0, sklearn 1.8, sqlalchemy 2.0, …
├── .env / .env.example           DATABASE_URL, THE_ODDS_API_KEY, SPORTSGAMEODDS_API_KEY, …
└── README.md
```

The shared library `backend/` is reused by both the FastAPI app and the standalone scripts, so any change to bankroll/calibration/rule logic propagates everywhere.

---

## 2. The shared backend/ library

Eight modules; the internal dependency order is `config → db → dashboard_store → model_artifacts`; `project_paths → recommendation_rules`; `db → league_benchmarks`. Two modules (`evidence_metadata`, `pick_evidence_columns`) are pure constants.

- **`config.py`** — loads `.env` and exposes `DATABASE_URL`. Raises at import if missing.
- **`db.py`** — single SQLAlchemy `engine = create_engine(DATABASE_URL)`. Imported by ~30 scripts and the FastAPI app.
- **`project_paths.py`** — repo-rooted `Path` constants (`PROJECT_ROOT`, `DATA_PATH`, `REPORTS_PATH`, `MODELS_PATH`, `LOGS_PATH`, `CONFIG_PATH`), `LOCAL_VENV_PYTHON`/`PROJECT_VENV_PYTHON`, `PRODUCTION_BATTER_HIT_MODEL_PATH` (= `models/batter_hit_combined_matchup_logistic_regression.joblib`), `SHADOW_BATTER_HIT_CANDIDATE_MODEL_PATH`, default thresholds (`DEFAULT_MIN_EDGE=2.0`, `DEFAULT_MIN_RECOMMENDED_PROBABILITY=60.0`, `DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY=62.0`), and the env-driven `MODEL_MARKET_BLEND_MODEL_WEIGHT` (default `0.75`).
- **`dashboard_store.py`** — Postgres-backed durable storage for the dashboard. Manages four tables: `dashboard_artifacts` (text), `dashboard_binary_artifacts` (bytea, used for model joblib persistence), `pipeline_jobs`, `dashboard_alerts`. Public helpers: `upsert_artifact_text/file`, `read_artifact_text`, `get_artifact_status`, `upsert_binary_artifact`, `read_binary_artifact`, pipeline-job CRUD, alert CRUD with dedupe-keyed upserts.
- **`model_artifacts.py`** — bridges local `.joblib` files and `dashboard_binary_artifacts`. On startup, `restore_production_model_artifact()` + `restore_lineup_bucket_model_artifact()` reload the durable model into the running container if the local file is missing or older. On train, the trainer calls `persist_production_model_artifact(...)` to push the new bundle back into Postgres. Freshness is compared via `metadata["trained_at_utc"]` and `metadata["training_max_game_date"]`.
- **`evidence_metadata.py`** — `evidence_metadata_payload()` returns hard-coded human-readable definitions for fields shown in the pick detail drawer (probability, edge, segment_calibration, season/recent statcast, barrel_rate, hard_hit_rate).
- **`league_benchmarks.py`** — `league_benchmarks_payload(target_date)` queries `raw_statcast` for league-average BA/wOBA/xwOBA/xBA/xSLG/EV/hard-hit/barrel/hit-game-rate/launch-angle as of a date. LRU-cached. Used to render dashboard "league" comparison rows. Has hard-coded fallback defaults for degraded mode.
- **`pick_evidence_columns.py`** — `PICK_EVIDENCE_COLUMNS` is a 109-column ordered whitelist of the feature columns attached to every recommended pick row (so the pick drawer can render the model's evidence). `PICK_DRAWER_CONTEXT_COLUMNS` adds three handedness context columns.
- **`recommendation_rules.py`** — single source of truth for portfolio policy. Defines four strategy profiles (`balanced`, `selective`, `aggressive`, `custom`), lineup-slot gates (slots 7/8/9 need higher edge floors), high-confidence gates, watchlist relaxation thresholds, radar stake multipliers, portfolio caps (`PORTFOLIO_MAX_OFFICIAL_PER_TEAM_GAME=3`, `PORTFOLIO_MAX_OFFICIAL_PER_GAME=5`, `PORTFOLIO_THIRD_TEAM_GAME_STAKE_MULTIPLIER=0.75`), and the overconfidence-guard (`overconfidence_block_reason`). `recommendation_rules_payload()` is the JSON the dashboard reads.

---

## 3. Scripts directory (94 files) — by role

### 3.1 Data ingestion

- **Statcast** — `import_statcast_by_date.py` (one day → `raw_statcast`), `import_statcast_range.py` (loops), `import_statcast_yesterday.py` (daily cron), `import_statcast_sample.py` (smoke), `backfill_statcast_history.py` (multi-season backfill with `import_logs` skip).
- **MLB Stats API** — `import_game_context.py` (venue elevation/dimensions, roof/turf, weather → `game_context_features`), `import_game_batting_orders.py` (boxscore lineups → `game_batting_orders`), `import_daily_lineups.py` (pre-game probable starters + batter handedness → `daily_lineups`, the **inference driver table**).
- **Lookup** — `create_player_lookup_table.py` uses `pybaseball.playerid_reverse_lookup` to map MLBAM IDs to names + key_fangraphs + key_bbref.
- **Odds** — `import_batter_hit_odds_sgo.py` (SportsGameOdds, `oddID=batting_hits-PLAYER_ID-game-ou-over`, writes `data/batter_hit_odds_sgo_{date}.csv`), `import_batter_hit_odds_api.py` (The Odds API alternative), `backfill_sgo_historical_batter_hit_odds.py` (multi-season backfill of historical SGO into `data/historical_sgo_batter_hit_odds/`).

### 3.2 Derived tables (the feature factory)

Built in this order by `rebuild_derived_tables.py`:

1. `create_batter_results_table.py` → `game_batter_results` (per-batter-game outcome row).
2. `create_player_lookup_table.py` → `player_lookup`.
3. `create_batter_results_view.py` → `batter_game_view` (results + names).
4. `create_batter_hit_training_table.py` → `batter_hit_training` (adds `target_had_hit` etc.).
5. `create_batter_rolling_features.py` → `batter_rolling_features` (~70 columns of `season_*_before` and `last_7/14_games_*` rolling rates with leak-safe window functions).
6. `create_pitcher_results_table.py` → `game_pitcher_results`.
7. `create_pitcher_results_view.py` → `pitcher_game_view`.
8. `create_pitcher_rolling_features.py` → `pitcher_rolling_features` (mirror of batter side: season + `last_3/5_games_*` allowed).
9. `import_game_context.py` and `import_game_batting_orders.py` (re-run).
10. `create_batter_hit_matchup_training.py` → `batter_hit_matchup_training` (the central wide table: joins rolling batter + rolling pitcher + game context + handedness CTEs).
11. `create_batter_pitcher_split_features.py` → `batter_pitcher_split_features` (handedness-split features for both sides using `ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING` for leak-safety).
12. `check_database_status.py` (preflight).

In-memory Python feature additions applied during both train and predict (gated by `--include-*` flags or what the loaded bundle expects):

- `model_feature_engineering.add_expected_stat_delta_features` — 15 expected-minus-actual regression-pressure deltas (e.g. `expected_delta_batter_season_xwoba_minus_woba`).
- `model_feature_engineering.add_park_weather_interaction_features` — 28 engineered park × weather × batter/pitcher interaction columns.
- `model_feature_engineering.add_league_adjusted_woba_features` — league-adjusted wOBA features built on top of `league_baselines.add_league_woba_baselines`.

### 3.3 Training scripts

- **`train_batter_hit_matchup_model.py`** — the production trainer. Pulls a wide SELECT from `batter_hit_matchup_training m LEFT JOIN batter_pitcher_split_features s`, builds a feature whitelist with toggles for contact-profile / expected-stat-deltas / league-adjusted-wOBA / park-weather interactions, target `target_had_hit`. `--model-family` ∈ {`hist_gradient_boosting` (default), `logistic_regression`}. For HGB it builds `SimpleImputer(median) → HistGradientBoosting`; for LR it builds `SimpleImputer → StandardScaler → CalibratedClassifierCV(LR, method='sigmoid', cv=5)`. Splits 75/25 by time, evaluates baseline/uncalibrated/calibrated, prints calibration buckets, then **refits on all rows** for production. Output bundle `{model, calibrated_model, feature_columns, target_column, model_family, metadata}` saved to `models/batter_hit_combined_matchup_logistic_regression.joblib` (the filename is legacy; the artifact is actually HGB by default). Pushes the bundle into Postgres via `persist_production_model_artifact`.
- **`train_lineup_bucket_models.py`** + helper `lineup_bucket_models.py` — three lineup-position specialists (`top_1_3`, `middle_4_6`, `bottom_7_9`) plus a global fallback, using the same feature columns as production. Bundle `{global_model, bucket_models, feature_columns, target_column, metadata}` → `models/batter_hit_lineup_bucket_specialists.joblib`.
- **`train_batter_hit_shadow_candidate.py`** — plain (uncalibrated) `LogisticRegression(max_iter=1000)` on the same features, dropped in `models/batter_hit_logistic_shadow_candidate.joblib` for parallel scoring during the daily run.
- **`train_batter_hit_model.py`** (legacy) — trains an LR baseline from the CSV-side feature table `reports/batter_hit_feature_table_latest.csv` (built by `build_batter_hit_feature_table.py`). Output: `batter_hit_logistic_regression_feature_table.joblib`.

### 3.4 Prediction

- **`predict_batter_hit_probs.py`** — the inference entrypoint. Loads the production bundle. Runs a ~700-line SQL query that joins `daily_lineups` (the driver) with `game_context_features`, the latest row of `batter_rolling_features` per player, the latest row of `pitcher_rolling_features` per starter, the latest matching `batter_pitcher_split_features` rows by handedness (including switch-hitter logic), and a `league_context` CTE for league-wide wOBA/xwOBA cumulatives. Then in Python it appends expected-stat deltas / park-weather interactions / league-adjusted wOBA as needed to match `bundle["feature_columns"]`, scores both `model.predict_proba` (raw) and `calibrated_model.predict_proba` (calibrated). Optional overlays: `--use-lineup-bucket-models` swaps in `predict_with_lineup_bucket_bundle`; `--include-shadow-candidate` scores the shadow model alongside. Writes `reports/batter_hit_predictions_{date}.csv` (~180 columns).
- **`add_odds_to_batter_hit_predictions.py`** — joins predictions to the day's SGO odds CSV; normalizes team aliases via a large `TEAM_ABBR_FIXES` table and batter names via `normalize_name`; applies `odds_quality.add_odds_quality_flags`; applies `segment_calibration.apply_segment_calibration` (post-hoc shrink using `config/segment_calibration_map.csv`); blends model and market using `MODEL_MARKET_BLEND_MODEL_WEIGHT` (default 0.75). Writes `reports/batter_hit_predictions_with_odds_{date}.csv` (188 columns).
- **`create_daily_batter_hit_card.py`** — produces the human-readable `reports/daily_batter_hit_card_{date}.md`.
- **`create_recommended_batter_hit_picks.py`** — applies all the rules from `recommendation_rules.py` (edge floor, probability floor, max implied prob, min American odds, lineup-slot edge bonuses, overconfidence guard, portfolio caps). Writes `reports/recommended_batter_hit_picks_{date}.{csv,md}` (150 columns).
- **`create_shadow_candidate_pick_report.py`** — same filter machinery applied to the shadow candidate's probabilities; outputs a side-by-side comparison.

### 3.5 Calibration and post-hoc adjustment

- **`segment_calibration.py`** — library defining buckets (`lineup_bucket`, `data_quality_bucket`, 8-bin `probability_bucket`) and `build_segment_calibration_map` / `apply_segment_calibration` (most-specific-scope-down-to-global with `min_rows` floor and shrinkage).
- **`create_segment_calibration_map.py`** — refreshes `config/segment_calibration_map.csv` from historical model+market rows.
- **`create_batter_hit_calibration_report.py`** — reliability table by 10 probability buckets.
- **`create_high_confidence_calibration_report.py`** — tail-only reliability for ≥55% buckets across raw / blended / market sources.
- **`create_historical_segment_calibration_report.py`** — calibration by sportsbook × probability × edge × odds × batter stand × pitcher throws × matchup side × batter experience.

### 3.6 Backtests, audits, and reports (the analytics layer)

These are not invoked in real-time picks; they are nightly + weekly research outputs that drive policy.

- **Feature health** — `backtest_batter_hit_feature_groups.py` (marginal value of feature bundles), `backtest_batting_order_feature.py` (with/without/shuffled placebo), `create_batter_hit_feature_audit.py` (permutation importance grouped into batter_recent/season, pitcher_recent/season, splits, handedness), `audit_batter_hit_model_granular.py` (random-fold vs time-split CV + permutation importance + LR coefficients + feature coverage), `analyze_batter_hit_features.py` (univariate correlation with `actual_hit`).
- **Betting strategy edge** — `backtest_historical_betting_strategies.py` (threshold sweep), `backtest_historical_sgo_model_market.py` (retrains LR holdout vs SGO), `backtest_model_market_blends.py` (blend weight sweep), `walk_forward_strategy_backtest.py` (rolling validation/test folds, clustered-risk bootstrap, timing-window sensitivity, leakage audits, shadow comparison), `backtest_model_candidate_strategy.py` (shadow-vs-production gate).
- **Model selection** — `compare_batter_hit_model_families.py` (dummy/LR/RF/GB/HGB), `compare_lineup_bucket_models.py` (global vs bucket specialists), `backtest_plate_appearance_adjusted_model.py` (with `expected_pa` features), `run_batter_hit_model_candidate_check.py` (CV-based candidate gate).
- **Market quality / CLV** — `create_closing_line_value_report.py` (open vs close from snapshots), `create_segmented_clv_audit.py` (CLV by segment using bet_log + snapshots), `create_odds_quality_timing_report.py` (ROI by minutes-before-first-pitch bucket).
- **Drawdown attribution** — `create_loss_attribution_report.py` (daily + segmented).
- **Operational** — `create_model_quality_audit.py` (top-line rollup), `summarize_batter_hit_evaluation_history.py` (per-date Brier/log-loss/calibration trend), `create_dashboard_stats_audit.py` (validate every dashboard tile against a `StatDisplayContract`), `create_db_storage_report.py` (Postgres bloat — gates `rebuild_derived_tables`), `validate_dashboard_artifacts.py` (artifact contract checker).
- **Shadow monitoring** — `create_shadow_candidate_daily_monitor.py` (tracks rolling ROI/hit-rate/drawdown of shadow vs production picks).

Almost every reporting script writes both a dated artifact and a `latest_<name>.md` mirror (via `model_lab_utils.write_report`) so the dashboard has stable paths.

### 3.7 Operational utilities

- **`backup_dashboard_state.py`** — snapshots `dashboard_artifacts` + `pipeline_jobs` + `dashboard_alerts` + `config/bankroll_settings.json` + `data/bet_log.csv` into `backups/dashboard_state_*.json`.
- **`migrate_database.py`** — runs the eight checked-in migrations (`20260502_001` … `20260504_001`).
- **`sync_dashboard_artifacts.py`** — pushes the latest CSV/MD artifacts into Postgres for durable serving by the FastAPI app.
- **`settle_bet_log.py`** — settles open bets in `data/bet_log.csv` against actual results; called by the daily update and on demand from the API.
- **`settle_dashboard_user_bet_logs.py`** — multi-user settlement.

### 3.8 Orchestrators (the daily and weekly drivers)

- **`run_daily_update.py`** (morning, required steps + ~15 optional reports)
- **`run_daily_predictions_with_sgo_odds.py`** (predictions + odds + picks)
- **`run_if_ready.py`** (every-15-min readiness-gated trigger)
- **`run_weekly_model_retrain.py`** (Monday retrain + post-retrain audits)
- **`check_daily_pipeline_status.py`** (launchd + log + latest-files health check)
- **`check_daily_mlb_readiness.py`** (standalone MLB API + Odds API snapshot)

Detailed in §6 below.

---

## 4. Models on disk (`models/`)

| Artifact | Trained by | Family | Production role |
|---|---|---|---|
| `batter_hit_combined_matchup_logistic_regression.joblib` (772 KB, 147 features) | `train_batter_hit_matchup_model.py` (HGB default; filename is legacy) | HistGradientBoostingClassifier inside SimpleImputer pipeline | **PRODUCTION** — loaded by `predict_batter_hit_probs.py` |
| `batter_hit_lineup_bucket_specialists.joblib` (2.0 MB, 147 features) | `train_lineup_bucket_models.py` | Dict bundle: global HGB + per-bucket (`top_1_3`/`middle_4_6`/`bottom_7_9`) HGBs | **PRODUCTION** overlay when `--use-lineup-bucket-models` is set |
| `batter_hit_logistic_shadow_candidate.joblib` (18.5 KB, 147 features) | `train_batter_hit_shadow_candidate.py` | Plain LogisticRegression(max_iter=1000) | **SHADOW** — scored alongside but never gates picks |
| `batter_hit_logistic_regression_feature_table.joblib` (6.8 KB, 42 features) | `train_batter_hit_model.py` | Calibrated LR on CSV feature table | Diagnostic / parallel-track only |
| `batter_hit_logistic_regression.joblib` (4.6 KB) | older variant | LR pipeline | Legacy baseline |
| `batter_hit_matchup_logistic_regression.joblib` (10.6 KB, 75 features) | older variant of matchup trainer | LR pipeline | Legacy |
| `batter_hit_split_matchup_logistic_regression.joblib` (6.8 KB, 43 features) | older variant | LR pipeline | Legacy splits-only model |
| `backups/batter_hit_combined_matchup_logistic_regression_*.joblib` | retrain script | (rotated production) | Rollback only |

Only the two **production** artifacts are allowlisted in `.gitignore`; everything else stays local.

Auxiliary calibration assets:
- `config/segment_calibration_map.csv` — produced by `create_segment_calibration_map.py`, consumed by `add_odds_to_batter_hit_predictions.py`. The post-hoc shrinkage layer applied on top of the model's calibrated probability before edge calculation.

---

## 5. Database (Postgres)

`DATABASE_URL` resolves to a local Postgres on the developer's Mac (`postgresql+psycopg2://jameslyons@localhost:5432/mlb_db`). The current snapshot is **~2.78 GB** total. Live row counts could not be queried from the sandbox, but table sizes from the latest `reports/latest_db_storage_report.csv`:

### 5.1 Raw input (2,161 MB — 78% of DB)
- **`raw_statcast`** (2,161 MB) — pybaseball Statcast pull, multi-season; per-day import via `pandas.to_sql(append)` after delete-by-date.

### 5.2 Per-game results
- **`game_batter_results`** (31 MB) — per (game_date, game_pk, batter, team, opponent) with PA/AB/hits/HR/etc. and `had_hit`/`had_2_plus_hits`/`had_home_run`/`had_walk`/`had_strikeout` flags.
- **`game_pitcher_results`** (14 MB) — pitcher equivalent, with `had_4..7_plus_strikeouts` targets.
- **`batter_game_view`**, **`pitcher_game_view`** — views adding names.

### 5.3 Lookup & training base
- **`player_lookup`** (0.16 MB, ~947 rows) — MLBAM ↔ FanGraphs ↔ BBRef.
- **`batter_hit_training`** (34 MB) — `batter_game_view` with renamed `target_*` labels.

### 5.4 Rolling/season feature tables
- **`batter_rolling_features`** (122 MB) — ~70 cols: `season_*_before` cumulatives + `last_7/14_games_*` rates (xBA/xSLG/xwOBA, hard-hit, barrel, batted-ball mix, plate discipline, EV, LA).
- **`pitcher_rolling_features`** (51 MB) — mirror of batter side: `season_*_allowed_before`, `last_3/5_games_*`, K-prop streaks.
- **`batter_pitcher_split_features`** (94 MB) — handedness splits both sides with leak-safe windows.

### 5.5 Game context & lineups
- **`game_context_features`** (3 MB) — park + weather + venue. PK `game_pk`.
- **`game_batting_orders`** (37 MB) — boxscore-derived batting orders, PK `(game_pk, team, player_id, batting_order_raw)`.
- **`daily_lineups`** (1.4 MB) — pre-game lineups feeding the inference query.

### 5.6 The central modeling table
- **`batter_hit_matchup_training`** (213 MB) — wide join of rolling-batter + rolling-pitcher + game-context + handedness CTEs + `target_had_hit`. This is what `train_batter_hit_matchup_model.py` reads.

### 5.7 Dashboard / pipeline state
- **`dashboard_artifacts`** (2 MB) — text CSV/MD payloads.
- **`dashboard_binary_artifacts`** (3.4 MB) — bytea blobs (production model joblibs).
- **`pipeline_jobs`** (50 KB) — job ledger with stdout/stderr/returncode.
- **`dashboard_alerts`** (80 KB) — dedupe-keyed alert feed.
- **`schema_migrations`** (30 KB) — 8 entries.

### 5.8 Operational
- **`import_logs`** (0.16 MB) — every import writes a row.

**Critical architectural note:** predictions, odds rows, and recommended picks are **CSV-first**. There is no `batter_hit_predictions` or `recommended_picks` table. The history of record lives in `reports/batter_hit_predictions_with_odds_{date}.csv`, `reports/recommended_batter_hit_picks_{date}.csv`, etc. The DB only persists raw inputs, derived feature tables, dashboard artifact mirrors, and pipeline/alert/migration state. The FastAPI app reads from local `reports/` files first and falls back to the durable `dashboard_artifacts` Postgres mirror when running on Railway where the file system is ephemeral.

---

## 6. Daily and weekly automation

Two macOS `launchd` jobs run locally:

- `com.james.mlb-model.db-update` — fires once a day after wake (~8:25 AM local), runs `scripts/run_daily_update.py`.
- `com.james.mlb-model.pick-refresh` — fires every 15 minutes, runs `scripts/run_if_ready.py`.

On Railway, two cron services replace those plus the FastAPI process runs two in-app `threading.Thread` schedulers (`lineup-readiness-scheduler` at 15-min cadence, `weekly-model-retrain-scheduler` checking every 10 min for the Monday 09:15 America/Toronto window).

### 6.1 `run_daily_update.py` — morning DB refresh

No CLI args. Steps:

1. Required: `create_import_logs_table.py` → `import_statcast_yesterday.py` → `rebuild_derived_tables.py` (all `check=True`).
2. If `reports/batter_hit_predictions_with_odds_{yesterday}.csv` exists, run `evaluate_batter_hit_predictions.py --date {yesterday}` (writes a results CSV with `actual_hit`, `_merge`, `unit_profit`, `edge_bucket`).
3. Required: `settle_dashboard_user_bet_logs.py`.
4. Optional sweep (~15 steps via `optional_report_steps()`, captured-output, never raises): eval history → calibration report → high-confidence calibration → threshold tuning → dynamic recommendation gates → portfolio rule tuning → model quality audit → loss attribution → segmented CLV audit → feature-group backtest → `backtest_model_market_blends.py --include-live-odds` → odds quality timing → DB storage → dashboard artifact validation → dashboard stats audit.
5. Final: `sync_dashboard_artifacts.py`.

### 6.2 `run_if_ready.py` — every-15-min lineup-gated trigger

Argparse: `--date`, `--force`. Steps:

1. Load `logs/lineup_state_{date}.json`.
2. Hit MLB Stats API for schedule + boxscores; classify every game into `WAIT_FOR_PROBABLES` / `WAIT_FOR_LINEUPS` / `WATCH_LINEUP_WINDOW` (≤240 min to first pitch) / `MAIN_LINEUP_WINDOW` (≤120 min) / `URGENT_LINEUP_WINDOW` (≤90 min) / `LINEUPS_POSTED` / `LINEUPS_POSTED_LATE_ODDS_WINDOW` (≤90 min, needs refresh) / `GAME_STARTED`.
3. Always run `import_daily_lineups.py --date`.
4. Decide RUN vs SKIP. RUN triggers: `--force`; or `NEW_LINEUPS` (a game's batting orders just completed and pick workflow hasn't been done yet); or `LATE_ODDS_REFRESH` (game is inside 90 min of first pitch, posted-lineup, and current odds are older than `SGO_FINAL_REFRESH_STALE_MINUTES`).
5. Compute a tight `startsAfter`/`startsBefore` SGO window padded by `SGO_TARGET_WINDOW_PADDING_MINUTES`.
6. Check SGO object budget against `SGO_DAILY_OBJECT_WARNING_LIMIT=70` and `SGO_DAILY_OBJECT_HARD_LIMIT=85`. Hard stop forces `--use-cached-sgo-odds-only`.
7. If SKIP: write log row, save state, sync dashboard, return.
8. If RUN: shell out to `run_daily_predictions_with_sgo_odds.py --date {date} --skip-db-update [...]`. On 429 (`http 429` / `rate limit exceeded` in stderr): write `sgo_rate_limited_until_utc = now + SGO_RATE_LIMIT_COOLDOWN_MINUTES` (default 15) into state and re-raise.
9. On success: parse `SGO_EVENT_OBJECTS_RETURNED=N` from stdout, record budget consumption, summarize edge-rows + recommended-pick counts.
10. Append to `logs/run_if_ready_log.csv`, stamp `lineup_workflow_completed_at_utc` / `late_odds_refresh_completed_at_utc` per game, sync dashboard.

### 6.3 `run_daily_predictions_with_sgo_odds.py` — the pick workflow

Argparse: `--date`, `--include-live-odds`, `--skip-db-update`, threshold overrides, `--force-odds-refresh`, `--odds-cache-minutes` (env `SGO_ODDS_CACHE_MINUTES`, default 20), `--odds-cache-min-coverage-ratio` (env `SGO_ODDS_CACHE_MIN_COVERAGE_RATIO`, default 0.75), `--use-lineup-bucket-models` (env `USE_LINEUP_BUCKET_MODELS`), `--include-shadow-candidate` (env `INCLUDE_SHADOW_CANDIDATE_MODEL`), `--use-cached-sgo-odds-only`, `--odds-starts-after/before`. Steps:

0. Unless `--skip-db-update`: `run_daily_update.py`.
1. `import_daily_lineups.py --date`.
2. `import_game_context.py --date`.
3. `import_game_batting_orders.py --date`.
4. `predict_batter_hit_probs.py --date` (+ optional `--use-lineup-bucket-models` / `--include-shadow-candidate`).
5. Decide cached-vs-fresh SGO odds (`cached_odds_cover_lineup_games` cross-checks `reports/lineup_coverage_{date}.csv` matchup keys). If fetch needed: `import_batter_hit_odds_sgo.py` with the targeted window; otherwise reuse the cached CSV.
6. `add_odds_to_batter_hit_predictions.py --date --odds-file ...`.
7. `create_daily_batter_hit_card.py --date --min-edge`.
8. `create_recommended_batter_hit_picks.py --date --min-edge --min-probability [--max-implied-probability] [--min-american-odds]`.
8b. Optional `create_shadow_candidate_pick_report.py`.
9. `copy_latest_report` for every dated artifact (with a "don't overwrite populated latest with empty" guard for recommended picks).
10. `validate_dashboard_artifacts.py`.
11. `create_dashboard_stats_audit.py`.
12. `sync_dashboard_artifacts.py`.

Hard-fails on any non-zero subprocess return.

### 6.4 `run_weekly_model_retrain.py` — Monday-gated retrain

Argparse: `--today`, `--force`, `--min-new-rows` (default 1000), `--model-family` (default `hist_gradient_boosting`), `--skip-derived-rebuild`, `--skip-post-reports`. Steps:

1. Load existing model metadata. If not Monday and not `--force`: write `skipped`, exit 0.
2. Unless `--skip-derived-rebuild`: run `rebuild_derived_tables.py`.
3. Query `batter_hit_matchup_training` for total + new rows since `training_max_game_date`.
4. `should_retrain()` — false if not Monday or `new_rows_since_model < min_new_rows`.
5. If retraining: back up the joblib to `models/backups/{stem}_{timestamp}.joblib`, run `train_batter_hit_matchup_model.py --model-family`, then `train_lineup_bucket_models.py --model-family`.
6. Run nine post-retrain audits: `compare_lineup_bucket_models`, `backtest_model_market_blends`, `tune_portfolio_rules`, `backtest_model_candidate_strategy`, `create_shadow_candidate_daily_monitor`, `tune_dynamic_recommendation_gates`, `create_loss_attribution_report`, `create_segmented_clv_audit`, `create_model_quality_audit`.
7. Write `reports/latest_weekly_model_retrain.md` + append `reports/weekly_model_retrain_history.csv`.
8. `sync_dashboard_artifacts.py`.
9. On any exception: restore backup, write `failed` report, exit 1.

### 6.5 End-to-end narrative

At ~8:25 AM the Mac wakes; `db-update` launches `run_daily_update.py`, which imports yesterday's Statcast, rebuilds derived feature tables, evaluates yesterday's picks against actuals, settles user bet logs, and runs the optional audit sweep. Once the DB is fresh, the every-15-min `pick-refresh` launchd job invokes `run_if_ready.py`. Each tick it builds an MLB readiness table, runs the daily-lineups importer, and decides RUN vs SKIP. When at least one game has newly-complete batting orders or needs a late-pregame odds refresh inside 90 min of first pitch, it computes a tight SGO window, checks budget (≤70 warn / ≤85 hard stop), and shells out to `run_daily_predictions_with_sgo_odds.py --skip-db-update`. That script imports lineups/context/batting orders, scores `predict_batter_hit_probs.py`, decides cached-vs-fresh SGO, joins odds, computes blended/segment-calibrated edges, writes the daily card and recommended picks (with portfolio caps), and syncs dashboard artifacts. On a 429 it logs a 15-min cooldown into state so the next tick skips. On Monday at 09:15 America/Toronto, the in-app weekly retrain scheduler (on Railway) runs `run_weekly_model_retrain.py`, gated on ≥1000 new training rows; on failure it restores the previous model joblib.

---

## 7. FastAPI backend (`webapp/backend/main.py`)

A single 8,500-line module — no router/service/schema split. Inside `webapp/backend/`:

- `main.py` — the whole app
- `requirements.txt` — `fastapi`, `uvicorn[standard]`, `pandas`, `pydantic` (runtime adds on top of the project's requirements.txt)
- `.venv/` — Python 3.14 local venv (Mac dev)

### 7.1 Startup

`@app.on_event("startup")` calls `run_startup_migrations()`:

1. `scripts/migrate_database.py` via `run_project_script` (unless `RUN_DB_MIGRATIONS_ON_STARTUP=0`).
2. `mark_running_pipeline_jobs_interrupted()` — clears stuck jobs.
3. `restore_production_model_artifact()` — restores the production model joblib from `dashboard_binary_artifacts` if local copy is missing/older.
4. `restore_lineup_bucket_model_artifact()`.
5. `maybe_start_lineup_scheduler()` — starts the 15-min lineup-readiness thread (auto-on under Railway).
6. `maybe_start_weekly_model_retrain_scheduler()` — starts the weekly retrain thread (auto-on under Railway).

### 7.2 Middleware

- `basic_auth` HTTP middleware: adds aggressive no-cache headers to every `/api/*` response and gates non-public paths on a session cookie or HTTP Basic auth. OPTIONS always allowed; public: `/api/health`, `/api/auth/status`, `/api/auth/login`, `/api/auth/logout`.
- CORS allowed origins from `ALLOWED_ORIGINS` (default `http://localhost:5173`, `http://127.0.0.1:5173`), `allow_credentials=True`.

### 7.3 Auth

Cookie sessions with HMAC-SHA256 signature. Secret resolution order: `DASHBOARD_SESSION_SECRET` → `DASHBOARD_PASSWORD` → derived → `"dev-session-secret"`. Cookie `mlb_dashboard_session`, httponly, samesite=lax, 14-day TTL. Users come from `DASHBOARD_USERS_JSON` (multi-user dict) or the legacy single `DASHBOARD_USERNAME`/`DASHBOARD_PASSWORD`. Per-user storage lives under `data/users/<slug>/bet_log.csv` and `config/users/<slug>/bankroll_settings.json` (legacy user keeps the root-level files). Two per-user copies exist today (`coreyjazz`, `sheaf9`), both at the default $1,000 starting bankroll.

### 7.4 Schedulers (all in-process `threading.Thread` daemons)

1. **Lineup readiness** — `LINEUP_CHECK_INTERVAL_SECONDS` default 900s (min 300), first delay 60s. Skips if `run_if_ready`/`run_daily_predictions_with_sgo_odds`/`run_daily_update` is already running; else launches `scripts/run_if_ready.py --date <today>` as a pipeline job.
2. **Weekly model retrain** — `WEEKLY_MODEL_RETRAIN_TIMEZONE` (default `America/Toronto`), Monday at 09:15 local; check interval 600s. ISO-week dedup; skips if any retrain/derived-rebuild/daily-update is in flight.
3. **Per-job worker threads** — `start_pipeline_job()` spawns one `threading.Thread` per job, calls `subprocess.run([PROJECT_VENV_PYTHON, script, ...], cwd=PROJECT_ROOT, capture_output=True)`, writes status back to in-memory `PIPELINE_JOBS` + `dashboard_store` via `upsert_pipeline_job`, then `generate_alerts_for_completed_job(...)`.

Multiple TTL caches behind `threading.Lock`: evidence enrichment (10 min), artifact text/status (15 s), bet-log enrichment (15 s), pipeline status (30 s).

### 7.5 Routes (complete inventory)

**Meta / auth**

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Liveness + project_root + deployment |
| GET | `/api/deployment` | Railway/git metadata |
| GET | `/api/auth/status` | Session check |
| POST | `/api/auth/login` | Issue cookie |
| POST | `/api/auth/logout` | Clear cookie |

**Dashboard reads**

| Path | Purpose |
|---|---|
| GET `/api/recommended-picks` | Pick board: Official + Watchlist + Radar + Radar Bets + strategy + benchmarks + rules |
| GET `/api/league-benchmarks` | League-wide stats baseline |
| GET `/api/preferences` | Dashboard prefs + sportsbook list + strategy profiles |
| PUT `/api/preferences` | Save prefs |
| GET `/api/pick-states` | Saved per-pick UI state |
| PUT `/api/pick-states` | Save pick state |
| GET `/api/performance` | Performance report |
| GET `/api/edge-report` | Predictions × odds rows |
| GET `/api/player-options` | Player dropdown options |
| GET `/api/todays-games` | Summary + picks + watchlist + edge rows |
| GET `/api/lineup-coverage` | Game lineup status |
| GET `/api/lineup-watch` | Priority-sorted lineup watch |
| GET `/api/file-status` | mtimes/sizes/freshness |
| GET `/api/alerts` | Dashboard alerts |
| POST `/api/alerts/read` | Mark alerts read |
| GET `/api/automation/status` | Scheduler health timeline |
| GET `/api/overview` | Aggregate top-level dashboard view |
| GET `/api/reports/{report_name}` | Allowlisted markdown report fetch |
| GET `/api/batter-game-story` | PA-level Statcast + bet review |

**Bankroll & bet log**

| Path | Purpose |
|---|---|
| GET / PUT `/api/bankroll` | Get/save bankroll settings |
| POST `/api/bankroll/sync-from-bets` | Recalc current_bankroll from settled P&L |
| GET / PUT `/api/bet-log` | Read/replace bet history |
| POST `/api/bet-log/add` | Append with dedup |
| POST `/api/bet-log/settle` | Run `scripts/settle_bet_log.py` |

**Pipeline actions** (each launches a subprocess as a pipeline job)

| Path | Script | Args |
|---|---|---|
| POST `/api/pipeline/generate-picks` | `run_daily_predictions_with_sgo_odds.py` | `--date <date> --skip-db-update` |
| POST `/api/pipeline/check-lineups` | `run_if_ready.py` | `--date <date> [--force]` |
| POST `/api/pipeline/run-daily-update` | `run_daily_update.py` | – |
| POST `/api/pipeline/run-weekly-model-retrain` | `run_weekly_model_retrain.py` | `[--force]` |
| POST `/api/pipeline/backfill-current-season-statcast` | `backfill_statcast_history.py` | `--seasons <year> --sleep-seconds 1 [--max-dates N] [--force] [--rebuild-derived] [--retrain-model]` |
| POST `/api/pipeline/run-migrations` | `migrate_database.py` | – |
| POST `/api/pipeline/create-backup` | `backup_dashboard_state.py` | – |
| POST `/api/pipeline/sync-reports` | `sync_dashboard_artifacts.py` | – |
| GET `/api/pipeline/status` | `check_daily_pipeline_status.py` | runs inline, 30 s cached |
| GET `/api/pipeline/jobs` | – | in-memory + DB top-10 |
| GET `/api/pipeline/jobs/{job_id}` | – | single job |
| GET `/api/data/statcast-history-health` | – | SQL against `raw_statcast` |

**SPA static fallback** — `index.html` for `/` and any non-`/api/*` path; mounts `webapp/frontend/dist/assets`.

### 7.6 Environment variables (FastAPI)

`RUN_DB_MIGRATIONS_ON_STARTUP`, `ALLOWED_ORIGINS`, `DASHBOARD_PASSWORD`, `DASHBOARD_USERS_JSON`, `DASHBOARD_USERNAME`, `DASHBOARD_SESSION_SECRET`, `MLB_DASHBOARD_TIMEZONE` (default `America/Toronto`), `LINEUP_CHECK_INTERVAL_SECONDS` (900), `LINEUP_SCHEDULER_INITIAL_DELAY_SECONDS` (60), `ENABLE_LINEUP_SCHEDULER` (auto-on under Railway), `WEEKLY_MODEL_RETRAIN_CHECK_INTERVAL_SECONDS` (600), `WEEKLY_MODEL_RETRAIN_INITIAL_DELAY_SECONDS` (120), `WEEKLY_MODEL_RETRAIN_TIMEZONE` (`America/Toronto`), `WEEKLY_MODEL_RETRAIN_HOUR_LOCAL` (9), `WEEKLY_MODEL_RETRAIN_MINUTE_LOCAL` (15), `ENABLE_WEEKLY_MODEL_RETRAIN_SCHEDULER`, Railway-injected (`RAILWAY_ENVIRONMENT`, `RAILWAY_GIT_COMMIT_SHA`, etc.), `PORT`.

---

## 8. React frontend (`webapp/frontend/`)

Vite 8 + React 19 + TypeScript SPA. Deliberately minimal — `lucide-react` for icons is the only third-party UI library; **no router, no Redux/Zustand, no React Query, no charting library**. All charts are hand-rolled SVG/CSS in the page components.

### 8.1 Stack

- React 19 (StrictMode root in `main.tsx`)
- Vite 8 with `@vitejs/plugin-react`; `envDir: '../..'` so `.env*` is shared with the backend
- TypeScript ~6.0 targeting `es2023`
- ESLint 10 with typescript-eslint, react-hooks, react-refresh
- PWA-capable: `public/manifest.webmanifest` + `/sw.js` registered only in production builds

### 8.2 Pages (no URL routing — `activePage` state + sidebar)

| `PageKey` | Component | Content |
|---|---|---|
| `overview` | `OverviewPage.tsx` | Today's schedule cards, lineup readiness, bankroll/ROI metric tiles, top picks preview, league benchmarks |
| `recommended-picks` | `RecommendedPicksPage.tsx` | Tabbed pick board (Recommended / Watchlist / Radar Bets / Radar Targets), opens `PickDetailDrawer` |
| `performance` | `PerformancePage.tsx` | Tabbed segments (strategy/book/team/date), CLV summary, ROI tables, paginated bet-detail audit |
| `todays-games` | `TodaysGamesPage.tsx` | Per-game readiness: matchup, first pitch, venue, weather, lineup flags |
| `bankroll` | `BankrollPage.tsx` | Bankroll editor, hand-rolled SVG P&L sparkline, exposure by strategy/book, stake bucket breakdown |
| `bet-tracking` | `BetTrackingPage.tsx` | Add/settle/delete bets, smart slip mode, player picker, line/odds editor |
| `reports` | `ReportsPage.tsx` | Markdown viewer for ~36 catalog reports |
| `settings` | `SettingsPage.tsx` | Preferred books, strategy mode, edge/probability thresholds |
| `pipeline-status` | inline in `App.tsx` | Pipeline buttons (update, retrain, check lineups, etc.), active job card, recent jobs table |

All pages except pipeline-status are `React.lazy()`-loaded with Suspense.

### 8.3 Components & libs

Shared components in `src/components/`: `Sidebar`, `PageHeader`, `MetricCard`, `PickCard`, `PickDetailDrawer`, `BetDetailDrawer` (with spray chart on real MLB stadium SVG paths from `src/data/mlbStadiumPaths.ts`), `GameDrilldownDrawer`, `AlertsPanel`, `AutomationStatusPanel`, `AutomationHealthBanner`, `LineupWatchPanel`, `DataFreshnessPanel`, `ToastStack`, `LoginPage`, `PlayerHeadshot`, `TeamBadge`, `PlayerIdentity`, `BrandLogo`, `EmptyState`.

`src/lib/`: `api.ts` (fetch wrapper with `credentials: 'include'` and 25 s AbortController timeout), `formatters.ts` (currency/percent/odds/datetime), `pickConfidence.ts`, `pickRows.ts`, `teamLogos.ts`, `playerHeadshots.ts`. `src/types/dashboard.ts` is one ~867-line file with every backend payload type.

### 8.4 API client

No axios, no React Query. Single `apiFetch(path, init)` in `src/lib/api.ts`:

```ts
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? ''
const DEFAULT_API_TIMEOUT_MS = Number(import.meta.env.VITE_API_TIMEOUT_MS ?? 25_000)
// fetch(API_BASE_URL + path, { credentials: 'include', signal })
```

On Railway, `VITE_API_BASE_URL` is empty (same-origin); the dev-server config (port 5173) talks to `http://127.0.0.1:8001` via the `.env` value.

### 8.5 State & refresh

All state lives in `App.tsx` `useState` hooks (~24 of them) and is passed down as props. There is no context, reducer, or external store. Cross-cutting in-flight guards use `useRef`. A polling refresh runs `setInterval(refreshQuietly, 90_000)` plus `focus` + `visibilitychange` listeners — but quiet refresh is suppressed when the user is on bet-tracking / bankroll / settings or focused in an input.

### 8.6 Build / dev

Scripts: `npm run dev` (Vite, port 5173), `npm run build` (`tsc -b && vite build`), `npm run preview`, `npm run lint` (ESLint).

Env: `VITE_API_BASE_URL` (default empty), `VITE_API_TIMEOUT_MS` (25000).

---

## 9. Standalone Streamlit dashboard (`dashboard.py`)

A legacy 1,560-line single-file Streamlit dashboard at the repo root. It is the **only** file in the repo that imports `streamlit`, and `streamlit` is **not** in `requirements.txt`, so it can't run in the Railway container. It's a local-only sanity-check tool.

It shares the bet-log schema and bankroll JSON format with the production app, reads from the same local `reports/latest_*` files, and has nine pages (Daily Overview, Recommended Picks, Today's Games, Bankroll & Bet Sizing, Bet Tracking, Calibration, Reports, CSV Data, Pipeline Status). It has been superseded by the React + FastAPI stack, which has substantially more sophisticated strategy machinery (selective/balanced/aggressive profiles, portfolio rules with team-game multipliers, pick radar, watchlist, segment-calibrated gating, durable Postgres state).

---

## 10. Configuration

- **`config/bankroll_settings.json`** — single-user bankroll (`starting_bankroll: 1000`, `current_bankroll: 1091.98`, `unit_pct: 1.0`, `standard_units: 1.0`, `strong_edge_units: 1.5`, `strong_edge_threshold_pct: 6.0`, `max_units_per_pick: 2.0`). Synced from settled P&L by the daily update.
- **`config/users/{slug}/bankroll_settings.json`** — per-user copies for additional dashboard accounts. Two exist (`coreyjazz`, `sheaf9`), both at default starting bankroll.
- **`config/segment_calibration_map.csv`** — post-hoc calibration table. Global row covers 53,339 backtest rows showing 61.21% mean predicted probability vs. 60.45% actual (calibration adjustment −0.76 pp). Per-bucket rows show slight over-confidence in top-of-order high-probability buckets (e.g. `top_1_3|70-75` adjustment −4.93 pp).

All of `config/users/` and root `bankroll_settings.json` are gitignored — generated per environment.

---

## 11. Tests

20 unittest modules in `tests/` with no `conftest.py`. Coverage map:

- **`test_project_smoke.py`** — biggest module. Smoke-tests FastAPI: `health()`, latest report files exist & are non-empty, schema preservation of `PICK_EVIDENCE_COLUMNS`, read_csv cache, Railway artifact fallback, `recommended_picks`/`overview`/`file_status`/`report_markdown`, weekly retrain scheduling, batter game-story payload, dashboard artifact sync.
- **`test_model_artifacts.py`** — `durable_model_is_newer`, legacy bundle loading.
- **`test_lineup_bucket_models.py`** — bucket assignment, `predict_with_lineup_bucket_bundle` fallback, `summarize_scored`.
- **`test_segment_calibration.py`** — bucket math, shrinkage-blended `apply_segment_calibration`.
- **`test_strategy_modes.py`** — strategy profiles, watchlist relaxation, pick radar, portfolio caps, 75%+ probability cushion (6%+ edge needed), end-to-end `build_recommended_picks_payload`.
- **`test_model_market_blends.py`** — `blend_probability`, `optimize_blend_weight` (sometimes picks 0 = pure market), historical SGO join.
- **`test_model_quality_audit.py`** — `mark_recommended_rows`, `best_price_rows`, `summarize_rows` calibration error + ROI.
- **`test_model_lab_utils.py`** — `best_edge_rows`, `apply_strategy_filters`, `kelly_fraction` with caps, CLV math.
- **`test_clv_tracking.py`** — `american_odds_to_implied_probability_pct`, `build_bet_clv_rows`, `summarize_clv_group`.
- **`test_odds_quality.py`** — `add_odds_quality_flags` (fresh_pregame, thin_market, possible_live).
- **`test_odds_and_recommendations.py`** — odds helpers, team alias normalization (`OAK→ATH`, `CHW→CWS`), `apply_recommended_filters`, `dedupe_to_best_pick_rows`, end-to-end empty-pipeline workflow.
- **`test_threshold_and_calibration_reports.py`** — `build_high_confidence_calibration`, `apply_rule`, portfolio rule application, drawdown summary, `choose_recommended_rule` minimum 2.5pp ROI improvement.
- **`test_feature_group_backtest.py`** — `select_feature_groups`, `rolling_date_folds`, baseline.
- **`test_pipeline_contracts.py`** — `barrel_rate_sql` uses `launch_speed_angle = 6` with batted-ball denominator, `validate_artifact_contract`, `audit_stat_columns`.
- **`test_savant_evidence.py`** — barrel-rate fallback ordering, SQL feature-builder assertions (no raw `AVG(estimated_*)`), `enrich_pick_evidence_from_statcast`.
- **`test_performance_exposure.py`** — bet-log aggregation.
- **`test_run_if_ready.py`** — readiness state machine, SGO object budget, 429-cooldown detection.
- **`test_statcast_backfill.py`** — `build_backfill_plan` skip-loaded/no-data dates.
- **`test_historical_sgo_backfill.py`** — SGO odds parsing, late-game-after-midnight handling, cached-pregame merge.
- **`test_model_feature_engineering.py`** — `add_park_weather_interaction_features`, `add_expected_stat_delta_features`, `add_league_adjusted_woba_features`.
- **`test_daily_update_workflow.py`** — `optional_report_steps()` ordering.
- **`test_weekly_model_retrain.py`** — `should_retrain` gates, post-retrain command ordering.
- **`test_loss_attribution.py`** — `add_segments`.

**Coverage gaps:** no tests for the SQL training-data builders themselves (only their SQL string contents are asserted), no end-to-end training-then-predict integration test, no test for the Postgres migration script, no React frontend tests, and no test for the binary artifact upload/restore round-trip.

Run with: `.venv/bin/python -m unittest discover -s tests`.

---

## 12. Deployment

### 12.1 Local dev

```bash
.venv/bin/uvicorn webapp.backend.main:app --reload --port 8001
cd webapp/frontend && npm install && npm run dev   # port 5173
```

Daily automation runs via two `launchd` jobs loaded into the user's `~/Library/LaunchAgents`:

- `com.james.mlb-model.db-update` — daily ~8:25 AM after wake, runs `run_daily_update.py`
- `com.james.mlb-model.pick-refresh` — every 15 min, runs `run_if_ready.py` (plist checked in at `scripts/launchd/com.james.mlb-model.pick-refresh.plist`)

(Retired plists kept in `scripts/launchd/retired/`: `com.james.mlb-model.sgo-noon.plist`, `com.jameslyons.mlb-model.generate-picks.plist`, `com.jameslyons.mlb-model.morning-update.plist`, plus shell wrappers `run_generate_picks.sh` and `run_morning_update.sh`. Only the `db-update` and `pick-refresh` jobs are currently active.)

### 12.2 Docker

Two-stage build:

1. **Stage 1 (`node:22-slim`)** — `npm ci` + `npm run build` in `webapp/frontend`, producing `dist/`.
2. **Stage 2 (`python:3.12-slim`)** — install `requirements.txt`, copy the repo, copy the built React bundle into `webapp/frontend/dist`, seed `seed/data/.` → `data/` and `seed/reports/.` → `reports/` if present.

Runtime command: `uvicorn webapp.backend.main:app --host 0.0.0.0 --port ${PORT:-8000}`. `GIT_COMMIT_SHA` is wired as a build arg.

### 12.3 Railway (per `RAILWAY_DEPLOY.md`)

Four services:

1. **`mlb-dashboard`** — Dockerfile build, public domain, `/api/health` healthcheck, restart on failure (max 10). Hosts both FastAPI and the static React bundle on the same origin.
2. **Postgres** — durable for `dashboard_artifacts`, `dashboard_binary_artifacts`, `pipeline_jobs`, `dashboard_alerts`, `schema_migrations`, plus all raw + derived tables.
3. **`daily-db-update`** cron — `30 12 * * *` UTC (8:30 AM ET DST), runs `python scripts/run_daily_update.py`.
4. **`lineup-pick-refresh`** cron — `*/15 * * * *`, runs `python scripts/run_if_ready.py` with SGO object-budget guardrails.

Required env: `DATABASE_URL`, `THE_ODDS_API_KEY`, `SPORTSGAMEODDS_API_KEY`, `DASHBOARD_USERNAME`/`DASHBOARD_PASSWORD`, `DASHBOARD_SESSION_SECRET`, optional `DASHBOARD_USERS_JSON`, `ALLOWED_ORIGINS`, four SGO budget knobs (`SGO_DAILY_OBJECT_WARNING_LIMIT`, `SGO_DAILY_OBJECT_HARD_LIMIT`, `SGO_TARGET_WINDOW_PADDING_MINUTES`, `SGO_FINAL_REFRESH_STALE_MINUTES`, `SGO_RATE_LIMIT_COOLDOWN_MINUTES`).

The deployed `batter_hit_combined_matchup_logistic_regression.joblib` and `batter_hit_lineup_bucket_specialists.joblib` are the only model files in the Docker image; everything else in `models/` is local-only. The image seeds `seed/data` and `seed/reports` so a fresh container can serve a usable dashboard before the first daily pipeline run.

### 12.4 Durability (per `docs/staleness_and_durability_audit.md`)

What survives a Railway redeploy:

- User bet logs, bankroll settings, pick states — durable in Postgres (`dashboard_artifacts` text + per-user paths).
- Pipeline job history + dashboard alerts — durable in Postgres.
- Latest dashboard CSV/MD reports — durable via `dashboard_artifacts` (synced by `sync_dashboard_artifacts.py`).
- Production model joblib — durable via `dashboard_binary_artifacts`, restored on startup when the durable copy is newer.

Date-sensitive views (Today's Games, lineup coverage, automation health, edge report, recommended picks) filter to the current MLB dashboard date in `America/Toronto` so Railway UTC doesn't roll the baseball day early.

Local-cache files (`reports/latest_*.csv/md`, `logs/run_if_ready_log.csv`, the production `.joblib`) are still written locally because pipeline scripts expect files, but Postgres is the durable source.

Watch items called out in the audit: large historical SGO odds CSVs and odds snapshots aren't synced as dashboard artifacts; dated one-off research reports aren't loaded by the dashboard.

---

## 13. Reports and data artifacts

### 13.1 `reports/` (377 dated + 53 `latest_*` files)

The `latest_*` family is the dashboard's source of truth. Most important:

- `latest_batter_hit_predictions_with_odds.csv` — 188 columns × N rows (84 rows on 2026-05-17). One row per (batter × sportsbook × market × line). Carries identity, park/weather, handedness, model probabilities (`global_calibrated_hit_probability_pct`, `global_raw_hit_probability_pct`, `shadow_candidate_*`, `calibrated`, `blended`, `raw`, `segment_calibrated`), market fields (`american_odds`, `line`, `sportsbook_implied_probability_pct`, `commence_time`, `last_update`, `is_pregame_odds`, `event_started/ended`, `odds_quality_flag`, `odds_minutes_before_first_pitch`), bucketing (`lineup_bucket`, `probability_bucket`, `data_quality_bucket`, `data_quality_flag`, `missing_*_features`), and the full feature snapshot + `expected_delta_*` engineered features.
- `latest_recommended_batter_hit_picks.csv` — 150 cols. Adds `portfolio_team_game_pick_number`, `portfolio_warning`, `portfolio_stake_multiplier`. **On 2026-05-17 there are 0 recommended picks** (filters cleared everything).
- `latest_daily_batter_hit_card.md` — human-readable card.
- `latest_recommended_batter_hit_picks.md` — explains the strict filters applied.
- `latest_batter_hit_prediction_results.csv` — predictions joined to settled outcomes (`actual_hits`, `actual_hit`, `_merge`, `unit_profit`, `edge_bucket`, `model_probability_bucket`).
- `latest_batter_hit_evaluation_history.csv` — 22-day rolling history with Brier/log-loss/calibration/ROI per day.
- `batter_hit_feature_table_latest.csv` — 223-column feature snapshot for audits.
- `latest_db_storage_report.csv` / `.md` — 19 tables with bytes/MB. Current DB size: **2,778 MB**.
- `latest_dashboard_stats_audit.csv` — section/label QA for every dashboard tile.
- `latest_artifact_validation.csv` — exists/rows/columns/missing/duplicate checks on the three main CSVs.
- `latest_weekly_model_retrain.md` — last Monday retrain report.

Other major `latest_*` families: calibration (`latest_batter_hit_calibration_report.md`, `latest_high_confidence_calibration.md`, `latest_historical_segment_calibration.md`), backtests (`latest_model_market_blend_backtest.md`, `latest_historical_betting_strategy_optimizer.md`, `latest_walk_forward_strategy_backtest.md`, `latest_model_candidate_strategy_backtest.md`, `latest_batter_hit_feature_group_backtest.md`, `latest_batting_order_feature_backtest.md`, `latest_plate_appearance_adjusted_model_backtest.md`, `latest_historical_sgo_model_market_backtest.md`), CLV (`latest_closing_line_value.md`, `latest_segmented_clv_audit.md`, `latest_odds_quality_timing_audit.md`), audits (`latest_model_quality_audit.md`, `latest_model_granular_audit.md`, `latest_batter_hit_feature_audit.md`, `latest_batter_hit_evaluation_history_summary.md`), shadow (`latest_shadow_candidate_recommended_batter_hit_picks.csv`, `latest_shadow_candidate_pick_comparison.md`, `latest_shadow_candidate_daily_monitor.md`), and attribution (`latest_loss_attribution.md`).

### 13.2 `data/`

Daily SGO CSVs (~22 files, 2026-04-26 → 2026-05-17). 18 columns: `game_date, batter_name, sgo_player_id, team, market (over_hits), line (0.5), american_odds, sportsbook, home_team, away_team, event_id, commence_time, last_update, is_pregame_odds, event_started, event_ended, side (over), sportsbook_implied_probability_pct`. Books seen for 2026-05-17: BetMGM, Bovada, Caesars, DraftKings, ESPN Bet, FanDuel.

`data/historical_sgo_batter_hit_odds/` — 370 daily files (mostly empty placeholders for off-season dates).
`data/odds_snapshots/` — 196 timestamped intraday snapshots for CLV.
`data/bet_log.csv` — 38 data rows × **53 columns** including full model context per bet (probabilities, edges, segment calibration scope/adjustment, lineup bucket, portfolio warning/multiplier, shadow candidate fields, data-quality flag, batting order, opposing pitcher, handedness).
`data/users/<slug>/bet_log.csv` — per-user bet logs.

### 13.3 `logs/` (54 files)

- **Daily run logs** with `_YYYY-MM-DD_HH-MM-SS.log` + sibling `_latest.log`:
  - `generate_picks_*` (11 files) — output of the recommended-picks shell pipeline.
  - `morning_update_*` (5 files) — output of the daily Statcast/lineup/derived-table refresh.
- **Backtest/audit logs** — `closing_line_value_*`, `feature_audit_*`, `feature_group_backtest_*`, `historical_betting_strategies_*`, `historical_segment_calibration_*`, `historical_sgo_model_market_*`, `model_family_comparison_*`, `model_market_blends_*`, `model_quality_audit_*`, `sync_dashboard_artifacts_*`.
- **launchd stdout/stderr split logs** — `launchd_generate_picks_stdout/stderr.log`, `pick_refresh.out/err.log`, `db_update.out/err.log`, `sgo_noon.out/err.log`.
- **`logs/lineup_state_YYYY-MM-DD.json`** (16 files) — per-day state machine for `run_if_ready.py`: per `game_pk` it records `lineups_posted`, `probable_pitchers_posted`, `first_lineups_completed_at_utc`, `lineup_workflow_completed_at_utc`, `late_odds_refresh_completed_at_utc`, `last_seen_at_utc`, `recommended_action`, plus a daily `sgo_object_budget` sub-ledger.
- **`logs/run_if_ready_log.csv`** (1,371 rows) — append-only audit of every 15-min check tick: `checked_at_utc, game_date, decision (RUN|SKIP), reason, scheduled_games, posted_lineup_games, run_now_games, check_soon_games, trigger_type, newly_complete_games, lineup_triggered_games, late_odds_refresh_games, late_odds_window_games, urgent_lineup_window_games, workflow_status, workflow_completed_at_utc, edge_rows, recommended_picks, workflow_error, sgo_budget_*`.

---

## 14. Model performance targets (from `docs/model_performance_targets.md`)

Current production benchmark (HGB on full feature set: batter history + pitcher history + matchup splits + game context + actual batting order):

- Holdout accuracy: **61.46%**
- Brier score: **0.2331**
- Log loss: **0.6585**

Target bands:
- 58–60% basic
- 60–62% solid (current)
- 62–64% very strong
- 65%+ likely only for narrow subsets

Stated goal: 63% accuracy, Brier <0.230, log loss <0.650, while keeping calibration and betting-filter quality healthy.

Promotion rule for new models: Brier or log-loss improvement on time-based validation, no calibration damage in high-probability buckets, daily pipeline still works, tests pass.

Betting-quality targets focus on Brier/log loss, calibration in high-confidence buckets, positive CLV on logged bets, positive ROI on settled recommendations, and fewer high-edge rows later attributed to stale/missing data.

---

## 15. Open caveats and watch-items

1. **Predictions/odds/picks are CSV-first.** History of record lives on disk in `reports/`. The Postgres `dashboard_artifacts` table is only a mirror for serving from Railway where the file system is ephemeral. If you ever want to query "all picks ever made" in SQL, you'll need to build a loader.
2. **`schema_migrations` only tracks 8 entries.** Most tables are created on demand by `create_*.py`/`import_*.py` scripts using `IF NOT EXISTS` or `DROP+CREATE AS SELECT` rather than the migration framework. So schema diffs across environments are not fully captured.
3. **The production model filename is misleading.** `batter_hit_combined_matchup_logistic_regression.joblib` is actually `HistGradientBoostingClassifier` by default — the LR name is legacy.
4. **`dashboard.py` is unmaintained.** Local-only Streamlit dashboard. Streamlit isn't in `requirements.txt`. It still works for quick sanity checks but isn't the deployed product.
5. **No frontend tests.** The React app has zero test coverage. All tests are Python.
6. **No end-to-end training→predict integration test.** Each layer is unit-tested, but the cross-layer contract is only validated by daily pipeline runs.
7. **Historical SGO odds files and intraday snapshots aren't synced to `dashboard_artifacts`.** They're ephemeral on Railway. If you redeploy, you lose them.
8. **The current segment calibration map shrinks top-of-order high-probability buckets by up to ~5 pp.** Worth re-deriving after each retrain to keep the post-hoc layer consistent with the new model.

---

## 16. Quick commands

```bash
# Morning DB refresh
.venv/bin/python scripts/run_daily_update.py

# Today's batter-hit card + recommended picks
.venv/bin/python scripts/run_daily_predictions_with_sgo_odds.py

# Backfill multi-season Statcast + rebuild + retrain
.venv/bin/python scripts/backfill_statcast_history.py --seasons 2023,2024,2025 --sleep-seconds 1 --rebuild-derived --retrain-model

# Pipeline + automation health
.venv/bin/python scripts/check_daily_pipeline_status.py

# Backtest vs market + blends
.venv/bin/python scripts/backtest_model_market_blends.py --include-live-odds

# Settle yesterday's bet log + sync bankroll
.venv/bin/python scripts/settle_bet_log.py

# Tests
.venv/bin/python -m unittest discover -s tests

# API locally
.venv/bin/uvicorn webapp.backend.main:app --reload --port 8001

# React dashboard locally
cd webapp/frontend && npm install && npm run dev
```
