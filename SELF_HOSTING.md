# Self-Hosting the MLB Picks App

This guide migrates the current Railway deployment to the Linux server that already hosts the Fitness Tracker. The MLB app must remain isolated under `/srv/apps/mlb` and must not modify `/srv/apps/fitness`, Fitness containers, Fitness volumes, Fitness database credentials, Fitness backups, or existing Tailscale Serve configuration. This is a migration path, not a rewrite: the FastAPI app, React static build, model scripts, prediction workflow, reports, and scheduler behavior stay the same.

## Architecture

- `postgres`: local PostgreSQL 18 container with no published host port. Match or exceed the Railway Postgres major version before restoring a Railway dump.
- `app`: one FastAPI/Uvicorn container that also serves the built React dashboard from `webapp/frontend/dist`.
- External access: Tailscale Serve on the Linux host proxies HTTPS to the chosen MLB loopback port, for example `127.0.0.1:8081`.
- No router port forwarding, public IP, public DNS, public database listener, Caddy, or Nginx required.
- Restart policy: both containers use `restart: unless-stopped`.
- Scheduler ownership: the Compose app service runs one container and one Uvicorn process. The in-process schedulers are controlled by env vars and must not be horizontally scaled.

## Fitness Coexistence Rules

- Do not reinstall, reset, prune, or broadly alter Docker.
- Do not touch `/srv/apps/fitness` or `/srv/apps/backups/fitness`.
- Do not reuse Fitness PostgreSQL credentials, volumes, containers, networks, or env files.
- Do not bind MLB to a host port until current listening ports are inspected.
- Do not expose MLB Postgres on the host.
- Do not run `tailscale down`, `tailscale serve reset`, or any command that replaces the existing Fitness Serve config.
- Do not enable MLB production schedulers while Railway is still running production MLB scheduler jobs.

## What Was Inspected

- `Dockerfile`: multi-stage build. Node builds `webapp/frontend`, Python installs `requirements.txt`, copies the repo and frontend `dist`, then starts `uvicorn webapp.backend.main:app`.
- FastAPI startup: `webapp/backend/main.py` runs `scripts/migrate_database.py`, restores model joblibs from `dashboard_binary_artifacts`, interrupts stale running pipeline jobs, and starts configured scheduler threads.
- Static frontend: FastAPI mounts `/assets` and serves `/`, app routes, `favicon.svg`, `mlb-logo.svg`, `manifest.webmanifest`, and `sw.js` from `webapp/frontend/dist`.
- Database config: `backend/config.py` requires `DATABASE_URL`; `backend/db.py` creates a SQLAlchemy engine. The driver is `psycopg2` through `postgresql+psycopg2://...`.
- Migrations: `scripts/migrate_database.py` creates/updates app-owned durable tables and tracks `schema_migrations`.
- Scheduler architecture: app startup starts lineup readiness, results catch-up, and weekly retrain scheduler loops. Each loop checks in-memory pipeline-job state before launching job threads; startup marks interrupted jobs in Postgres after crashes.
- Railway-specific defaults: scheduler defaults still preserve Railway behavior, but self-hosting controls them explicitly with `ENABLE_*_SCHEDULER`. Keep them `false` during initial validation; set them `true` only during controlled scheduler cutover.
- Auth: dashboard cookie/basic auth uses `DASHBOARD_PASSWORD` or `DASHBOARD_USERS_JSON`; set `DASHBOARD_SESSION_SECRET` for stable cookies.
- Health endpoint: `/api/health`.
- CORS: `ALLOWED_ORIGINS`.
- Ports: the container listens on `PORT=8000`; Compose binds it to a host loopback port chosen after inspecting the server, defaulting to `127.0.0.1:8081`.

## Persistent Storage

The Compose file bind-mounts:

- PostgreSQL is persisted in the Compose-managed `postgres_data` Docker volume for the `mlb-model` project. This keeps the Postgres 18 layout isolated from host bind-mount edge cases.
- `data/`: odds CSVs, bet logs, user bet state, SGO/lineup state inputs.
- `reports/`: generated prediction, recommendation, evaluation, calibration, and audit artifacts.
- `logs/`: scheduler state, run ledgers, command logs.
- `models/`: production model joblibs and backups. Production model bundles are also persisted in Postgres `dashboard_binary_artifacts`.
- `config/`: bankroll settings, segment calibration map, and user config.
- `backups/`: app-generated dashboard-state JSON backups.

Runtime-only Python/React caches are not persisted. Frontend build output remains inside the Docker image.

## Prerequisites

Install on the Linux host:

- Docker Engine with the Compose plugin.
- Tailscale.
- PostgreSQL client tools on the host are useful for `pg_dump` and `pg_restore` verification. You can also use the `postgres` container for `pg_restore --list`.
- Git.

Check:

```bash
docker --version
docker compose version
tailscale version
pg_dump --version
```

## Directory Setup

Use this layout:

```text
/srv/apps/mlb/app/        # git clone
/srv/apps/mlb/runtime/    # bind-mounted app/Postgres runtime data
/srv/apps/backups/mlb/    # nightly backups
```

The first server command should be the non-destructive inspection block from the migration operator. Do not create directories until that output confirms the existing Fitness layout, free disk, Tailscale Serve state, and available loopback ports.

After inspection, the MLB layout will be:

```bash
sudo mkdir -p /srv/apps/mlb/runtime/{postgres,data,reports,logs,models,config,backups} /srv/apps/backups/mlb
```

Clone and prepare:

```bash
sudo chown -R "$USER":"$USER" /srv/apps/mlb /srv/apps/backups/mlb
git clone https://github.com/lyonsjx/mlb-model.git /srv/apps/mlb/app
cd /srv/apps/mlb/app
cp .env.selfhost.example .env.selfhost
```

Before the first app start, seed bind-mounted directories that would otherwise mask files baked into the image:

```bash
cp -a models/. /srv/apps/mlb/runtime/models/
cp -a config/. /srv/apps/mlb/runtime/config/
```

Edit `.env.selfhost` and replace all placeholders.

## Environment Configuration

Required values:

- `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`
- `DATABASE_URL=postgresql+psycopg2://POSTGRES_USER:POSTGRES_PASSWORD@postgres:5432/POSTGRES_DB`
- `SPORTSGAMEODDS_API_KEY`
- `THE_ODDS_API_KEY`
- `DASHBOARD_USERNAME`
- `DASHBOARD_PASSWORD`
- `DASHBOARD_SESSION_SECRET`
- `ALLOWED_ORIGINS`
- `SELF_HOSTED=true`
- `RUN_DB_MIGRATIONS_ON_STARTUP=1`
- `REQUIRE_DURABLE_ARTIFACT_STORAGE=true`
- Initial validation while Railway is still live:
  - `ENABLE_APP_SCHEDULERS=false`
  - `ENABLE_LINEUP_SCHEDULER=false`
  - `ENABLE_RESULTS_CATCHUP_SCHEDULER=false`
  - `ENABLE_WEEKLY_MODEL_RETRAIN_SCHEDULER=false`
- Scheduler cutover after the final Railway dump/restore:
  - `ENABLE_APP_SCHEDULERS=true`
  - `ENABLE_LINEUP_SCHEDULER=true`
  - `ENABLE_RESULTS_CATCHUP_SCHEDULER=true`
  - `ENABLE_WEEKLY_MODEL_RETRAIN_SCHEDULER=true`

Do not commit `.env.selfhost`.

## Build and Start Local PostgreSQL

From `/srv/apps/mlb/app`:

```bash
docker compose --env-file .env.selfhost build
docker compose --env-file .env.selfhost up -d postgres
docker compose --env-file .env.selfhost ps
```

Postgres should show `healthy`.

## Initial Railway Database Export

Do not alter Railway during the test migration. Use the external Railway Postgres URL, not a private internal URL.

On your Mac or the Linux host:

```bash
mkdir -p /srv/apps/backups/mlb/migration-test
pg_dump "$RAILWAY_DATABASE_URL" -Fc -f /srv/apps/backups/mlb/migration-test/mlb_model_initial.dump
pg_restore --list /srv/apps/backups/mlb/migration-test/mlb_model_initial.dump > /srv/apps/backups/mlb/migration-test/mlb_model_initial.dump.list
test -s /srv/apps/backups/mlb/migration-test/mlb_model_initial.dump
```

This is read-only against Railway.

## Restore the Dump Locally

From `/srv/apps/mlb/app`:

```bash
docker compose --env-file .env.selfhost exec -T postgres \
  pg_restore --clean --if-exists --no-owner --no-acl \
  -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  < /srv/apps/backups/mlb/migration-test/mlb_model_initial.dump
```

If the shell does not have `POSTGRES_USER` and `POSTGRES_DB` exported, source the env file first:

```bash
set -a
. ./.env.selfhost
set +a
```

Run app migrations against the restored DB:

```bash
docker compose --env-file .env.selfhost run --rm app python scripts/migrate_database.py
```

## Self-Host Doctor

The doctor script checks the pieces that matter after cutover: env flags, Docker health, disk space, backup recency, and core API endpoints.

Quick check:

```bash
cd /srv/apps/mlb/app
python3 scripts/selfhost_doctor.py --quick
```

Full check, including the heavier performance endpoint:

```bash
cd /srv/apps/mlb/app
python3 scripts/selfhost_doctor.py
```

The script exits non-zero only on failures. Warnings are meant for things that deserve attention but may be acceptable during a shadow run, such as disabled scheduler flags before final cutover.

## Data Verification

Verify important app tables locally:

```bash
docker compose --env-file .env.selfhost run --rm app python scripts/selfhost_verify_database.py
```

Compare Railway counts to local counts:

```bash
docker compose --env-file .env.selfhost run --rm \
  -e RAILWAY_DATABASE_URL="$RAILWAY_DATABASE_URL" \
  app python scripts/selfhost_verify_database.py
```

Important tables checked by the helper:

- `raw_statcast`
- `player_lookup`
- `game_batter_results`
- `game_pitcher_results`
- `batter_rolling_features`
- `pitcher_rolling_features`
- `batter_pitcher_split_features`
- `batter_hit_training`
- `batter_hit_matchup_training`
- `daily_lineups`
- `game_context_features`
- `game_batting_orders`
- `import_logs`
- `schema_migrations`
- `dashboard_artifacts`
- `dashboard_binary_artifacts`
- `pipeline_jobs`
- `dashboard_alerts`

Also verify model binary artifacts:

```bash
docker compose --env-file .env.selfhost exec postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  -c "select artifact_key, artifact_type, size_bytes, updated_at from dashboard_binary_artifacts order by updated_at desc;"
```

## Start the App

```bash
docker compose --env-file .env.selfhost up -d app
docker compose --env-file .env.selfhost ps
curl -fsS "http://127.0.0.1:${APP_HOST_PORT:-8081}/api/health" | python3 -m json.tool
```

The health response should show `environment: self-hosted`.

## Outbound API Access

Do not run this stack with an egress-blocking Docker network. The app and scheduled jobs need outbound HTTPS access to:

- SportsGameOdds API
- The Odds API
- MLB Stats API at `statsapi.mlb.com`
- pybaseball/Statcast data sources used by the existing import scripts

The provided Compose file uses Docker's normal bridge networking and does not restrict outbound traffic.

## Scheduler Verification

Because the scheduler loops live inside the app process, keep one app container and do not run Uvicorn reload mode or multiple Uvicorn workers.

Check scheduler state:

```bash
curl -u "$DASHBOARD_USERNAME:$DASHBOARD_PASSWORD" -fsS \
  "http://127.0.0.1:${APP_HOST_PORT:-8081}/api/pipeline/status" | python3 -m json.tool
```

Expected during initial validation while Railway is live:

- lineup scheduler disabled
- result catch-up disabled
- weekly model retrain disabled
- no duplicate app replicas in `docker compose ps`

Expected after scheduler cutover:

- lineup scheduler enabled/running
- result catch-up enabled/running
- weekly model retrain enabled with Monday 09:15 America/Toronto unless overridden
- no duplicate app replicas in `docker compose ps`

If you intentionally need multiple web containers later, split schedulers into a separate single-replica service first.

## Dashboard Verification

Before Railway shutdown, verify:

- Dashboard loads from `http://127.0.0.1:${APP_HOST_PORT:-8081}`.
- Login works.
- Historical performance/bankroll pages load.
- Current predictions and recommended-picks board load.
- Odds data is present when a board exists.
- Manual bet add/edit/save works.
- Bet settlement writes persist after container restart.
- Model artifacts are restored or present in `/app/models`.
- Lineup scheduler starts a check.
- Results catch-up scheduler can run.
- Weekly retrain scheduler is enabled and not duplicated.
- Reports persist under `/srv/apps/mlb/runtime/reports`.
- Container recreation preserves `data`, `reports`, `logs`, `models`, `config`, `backups`.
- Host reboot preserves all data.
- Tailscale remote access works from Mac and phone.
- Nightly backup creates a valid dump and artifact archive.

## Tailscale Serve

Tailscale runs on the host, not inside Compose.

First inspect the existing Fitness Serve configuration:

```bash
tailscale serve status
```

Do not run `tailscale serve reset`. After inspection, add MLB without replacing Fitness. The exact command depends on the installed Tailscale version and current Fitness config.

Important app constraint: the current MLB React/FastAPI app expects to run at web root because assets and API calls use root paths like `/assets`, `/api`, `/sw.js`, and `/manifest.webmanifest`. If Fitness already owns the root of the existing Tailscale HTTPS endpoint, prefer a separate Tailscale Serve endpoint/service/hostname if the installed Tailscale version supports it. A path such as `/mlb` should be used only after confirming path forwarding will not break root-relative assets and API routes, or after adding app base-path support.

No router ports or public DNS are needed.

## Nightly Backups

The backup script creates:

- custom-format Postgres dump
- `pg_restore --list` dump catalog
- tarball of runtime artifacts except the live Postgres data directory
- SHA256 checksums
- approximate 30-day backup retention
- conservative file-log pruning for old `*.log`, `*.out`, and `*.err` files

Manual run:

```bash
cd /srv/apps/mlb/app
./scripts/selfhost_backup.sh
```

Non-destructive restore drill against the newest backup:

```bash
cd /srv/apps/mlb/app
./scripts/selfhost_restore_check.sh
```

That command restores the dump into a temporary database, checks core table counts, then drops the temporary database. It does not modify the production database.

Install the systemd timer:

```bash
sudo cp deploy/selfhost/mlb-selfhost-backup.service /etc/systemd/system/
sudo cp deploy/selfhost/mlb-selfhost-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now mlb-selfhost-backup.timer
systemctl list-timers mlb-selfhost-backup.timer
```

Backups land under `/srv/apps/backups/mlb/YYYYMMDDTHHMMSSZ/`.

Optional health timer:

```bash
sudo cp deploy/selfhost/mlb-selfhost-doctor.service /etc/systemd/system/
sudo cp deploy/selfhost/mlb-selfhost-doctor.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now mlb-selfhost-doctor.timer
systemctl list-timers mlb-selfhost-doctor.timer
```

The health timer writes to systemd logs. Check it with:

```bash
journalctl -u mlb-selfhost-doctor.service -n 120 --no-pager
```

## Restore From a Self-Hosted Backup

Stop the app but keep Postgres running:

```bash
cd /srv/apps/mlb/app
docker compose --env-file .env.selfhost stop app
```

Restore a DB dump:

```bash
set -a
. ./.env.selfhost
set +a

docker compose --env-file .env.selfhost exec -T postgres \
  pg_restore --clean --if-exists --no-owner --no-acl \
  -U "$POSTGRES_USER" -d "$POSTGRES_DB" \
  < /srv/apps/backups/mlb/YYYYMMDDTHHMMSSZ/mlb_model_YYYYMMDDTHHMMSSZ.dump
```

Restore runtime artifacts:

```bash
tar -C "$MLB_APP_STORAGE" -xzf /srv/apps/backups/mlb/YYYYMMDDTHHMMSSZ/mlb_runtime_artifacts_YYYYMMDDTHHMMSSZ.tar.gz
```

Run migrations and restart:

```bash
docker compose --env-file .env.selfhost run --rm app python scripts/migrate_database.py
docker compose --env-file .env.selfhost up -d app
curl -fsS "http://127.0.0.1:${APP_HOST_PORT:-8081}/api/health"
```

## Reboot Test

```bash
sudo reboot
```

After reconnecting:

```bash
cd /srv/apps/mlb/app
docker compose --env-file .env.selfhost ps
curl -fsS "http://127.0.0.1:${APP_HOST_PORT:-8081}/api/health"
tailscale serve status
```

The app and Postgres should be running because of `restart: unless-stopped`.

## Final Railway Cutover

Use this only after the initial self-hosted test passes.

1. Keep Railway live while testing the initial dump locally.
2. Pick a quiet window between slate refreshes.
3. Confirm local MLB `.env.selfhost` still has all scheduler flags set to `false`.
4. Temporarily prevent new writes on Railway: avoid manual bet edits and pause/disable Railway scheduler triggers if you are ready to cut over.
5. Take a final Railway dump:

   ```bash
   pg_dump "$RAILWAY_DATABASE_URL" -Fc -f /srv/apps/backups/mlb/final_cutover.dump
   pg_restore --list /srv/apps/backups/mlb/final_cutover.dump > /srv/apps/backups/mlb/final_cutover.dump.list
   ```

6. Restore the final dump locally with `--clean --if-exists --no-owner --no-acl`.
7. Run `scripts/migrate_database.py`.
8. Start the self-host app with schedulers still disabled.
9. Verify dashboard, auth, board, bet log, reports, model metadata, and Tailscale access.
10. Enable local scheduler flags in `.env.selfhost`:

   ```text
   ENABLE_APP_SCHEDULERS=true
   ENABLE_LINEUP_SCHEDULER=true
   ENABLE_RESULTS_CATCHUP_SCHEDULER=true
   ENABLE_WEEKLY_MODEL_RETRAIN_SCHEDULER=true
   ```

11. Restart the MLB app container only:

   ```bash
   docker compose --env-file .env.selfhost up -d app
   ```

12. Verify exactly one app container and one scheduler owner with `docker compose ps` and `/api/pipeline/status`.
13. Run one backup and verify `pg_restore --list` succeeds.
14. Only after self-host is healthy, disable the Railway service/schedulers.

Do not delete the Railway project until several days of self-hosted operation and backups have been verified.

## Useful Commands

```bash
# App logs
docker compose --env-file .env.selfhost logs -f app

# Postgres logs
docker compose --env-file .env.selfhost logs -f postgres

# Run daily update manually
docker compose --env-file .env.selfhost exec app python scripts/run_daily_update.py

# Run lineup/pick readiness manually
docker compose --env-file .env.selfhost exec app python scripts/run_if_ready.py

# Generate picks manually
docker compose --env-file .env.selfhost exec app python scripts/run_daily_predictions_with_sgo_odds.py --skip-db-update

# Run weekly retrain manually
docker compose --env-file .env.selfhost exec app python scripts/run_weekly_model_retrain.py --force

# Sync latest reports into Postgres artifacts
docker compose --env-file .env.selfhost exec app python scripts/sync_dashboard_artifacts.py --include-user-state
```

## Repeatable Self-Host Deploys

After pushing to `codex/self-host-mlb`, deploy from the Linux host with:

```bash
cd /srv/apps/mlb/app
./scripts/selfhost_deploy.sh
```

The deploy helper refuses a dirty worktree, fast-forwards the branch, stamps the Docker build with the current git SHA, rebuilds the app container, waits for `/api/health`, and runs the quick self-host doctor with a longer first-request timeout for cold API caches. It only operates inside `/srv/apps/mlb/app` and does not touch the Fitness app.

## Railway Retirement Readiness

Use [docs/selfhost_retirement_checklist.md](docs/selfhost_retirement_checklist.md) before shutting Railway down. The short version: pass the doctor, prove a backup restore, shadow one full slate on the Linux host, then pause Railway schedulers before deleting anything.
