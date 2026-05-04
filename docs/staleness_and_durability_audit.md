# Staleness and Durability Audit

This audit tracks generated state that can become stale or disappear after a
Railway redeploy.

## Durable in Postgres

- User bet logs: stored as user-scoped dashboard artifacts.
- User bankroll settings: stored as user-scoped dashboard artifacts.
- User pick states: stored as user-scoped dashboard artifacts.
- Pipeline job history: stored in `pipeline_jobs`.
- Dashboard alerts: stored in `dashboard_alerts`.
- Latest dashboard reports: synced to `dashboard_artifacts`.
- Production model: stored in `dashboard_binary_artifacts` and restored on app startup when the durable copy is newer than the baked-in model.

## Date-Sensitive Views

- Today's Games, Today's lineup coverage, automation health, edge report, recommended picks, and overview game summaries are filtered to the current MLB dashboard date.
- The app uses `America/Toronto` by default for "today" so Railway UTC time does not roll the baseball day early.
- Lineup readiness checks now refresh `latest_lineup_coverage.csv` before deciding whether to run picks, so a "skip" check can no longer leave Saturday coverage visible as today's slate.

## Local Files That Are Caches

These files are still written locally because the pipeline scripts expect files,
but the app treats Postgres as the durable source when available:

- `reports/latest_*.csv`
- `reports/latest_*.md`
- `logs/run_if_ready_log.csv`
- `models/batter_hit_combined_matchup_logistic_regression.joblib`

## Remaining Watch Items

- Historical odds CSVs under `data/historical_sgo_batter_hit_odds` are large research inputs and are not synced as dashboard artifacts.
- Odds snapshots under `data/odds_snapshots` are local CLV inputs. If CLV becomes central to hosted use, move snapshots to a durable table.
- Dated one-off research reports are not all loaded by the dashboard; only the latest dashboard-facing artifacts are synced.
