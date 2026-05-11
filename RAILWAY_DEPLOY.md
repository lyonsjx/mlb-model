# Railway Deployment

This project can run on Railway as one Docker-backed web service that serves both the FastAPI API and the built React dashboard.

## Services

Create these Railway services in one project:

1. `mlb-dashboard`
   - Source: this GitHub repository
   - Builder: Dockerfile
   - Public domain: enabled
   - Health check path: `/api/health`

2. `Postgres`
   - Use Railway's Postgres template/service.

3. `daily-db-update` cron service
   - Source: same GitHub repository
   - Start command: `python scripts/run_daily_update.py`
   - Cron schedule: `30 12 * * *`
   - This is 8:30 AM ET during daylight saving time.

4. `lineup-pick-refresh` cron service
   - Source: same GitHub repository
   - Start command: `python scripts/run_if_ready.py`
   - Cron schedule: `*/15 * * * *`
   - The runner tracks SportsGameOdds object usage per slate, warns at 70 projected objects, and falls back to cached odds before exceeding 85.
   - Lineup-triggered refreshes request only a tight first-pitch window around the newly usable games instead of the full slate.

Railway cron schedules are UTC.

## Variables

Set these variables on the web service and both cron services:

```text
DATABASE_URL=${{ Postgres.DATABASE_URL }}
THE_ODDS_API_KEY=...
SPORTSGAMEODDS_API_KEY=...
DASHBOARD_USERNAME=admin
DASHBOARD_PASSWORD=use-a-long-random-password
DASHBOARD_SESSION_SECRET=use-another-long-random-value
```

To enable multiple dashboard users, add a JSON map. The legacy username/password above still works and keeps the original bankroll/bet log. Each extra user gets a separate fresh bankroll and bet log:

```text
DASHBOARD_USERS_JSON={"user1":"password1","user2":"password2"}
```

Set this after Railway gives the web service a public domain:

```text
ALLOWED_ORIGINS=https://your-service.up.railway.app
```

Optional SportsGameOdds budget controls:

```text
SGO_DAILY_OBJECT_WARNING_LIMIT=70
SGO_DAILY_OBJECT_HARD_LIMIT=85
SGO_TARGET_WINDOW_PADDING_MINUTES=2
SGO_FINAL_REFRESH_STALE_MINUTES=30
```

Do not set `VITE_API_BASE_URL` for the Railway build. The frontend should call the API on the same origin as the dashboard.

## First Run

After the database is attached and variables are set, run these from the dashboard Pipeline Status page:

- `Run migrations`
- `Run results update`
- `Generate today's picks`

The equivalent terminal commands are:

```bash
python scripts/migrate_database.py
python scripts/run_daily_update.py
python scripts/run_if_ready.py --force
```

The model file `models/batter_hit_combined_matchup_logistic_regression.joblib` must be present in the deployed repo.

The Docker image also seeds recent local `data/` and `reports/` artifacts from `seed/` so the hosted dashboard starts with recent history instead of an empty report directory.

The dashboard persists its latest CSV/Markdown/JSON artifacts into Postgres after daily updates and lineup-triggered pick refreshes. Use `Create backup` on the Pipeline Status page to write a JSON backup of that dashboard state.

## Local Checks

```bash
docker build -t mlb-model-railway .
docker run --rm -p 8000:8000 --env-file .env mlb-model-railway
```

Then open:

```text
http://localhost:8000
http://localhost:8000/api/health
```
