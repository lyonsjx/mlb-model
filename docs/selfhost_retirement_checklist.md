# MLB Railway Retirement Checklist

Use this checklist before turning Railway off. The goal is to prove the Linux host is at least as safe, observable, and recoverable as Railway.

## Go/No-Go Gates

- The app is reachable through Tailscale on phone and desktop.
- `docker compose --env-file .env.selfhost ps` shows exactly one `app` container and one `postgres` container.
- `/api/health`, `/api/bet-log`, `/api/performance`, `/api/recommended-picks`, `/api/automation/status`, and `/api/pipeline/status` return cleanly.
- All scheduler flags are enabled in `/srv/apps/mlb/app/.env.selfhost`.
- Fresh lineup, odds, pick, results-catchup, and weekly-retrain jobs can run without Railway.
- Yesterday's bets settle when result rows already exist.
- Nightly backups are enabled and a restore drill passes.
- The deploy script can pull, rebuild, restart, and run the doctor.

## Daily Operator Commands

```bash
cd /srv/apps/mlb/app
python3 scripts/selfhost_doctor.py
docker compose --env-file .env.selfhost ps
docker compose --env-file .env.selfhost logs --tail=120 app
```

## Backup And Restore Proof

Run a backup:

```bash
cd /srv/apps/mlb/app
./scripts/selfhost_backup.sh
```

Prove the newest backup can restore into a temporary database:

```bash
cd /srv/apps/mlb/app
./scripts/selfhost_restore_check.sh
```

The restore check must finish with `Restore check passed`. It does not modify the production database.

## Optional Systemd Monitors

```bash
sudo cp /srv/apps/mlb/app/deploy/selfhost/mlb-selfhost-backup.service /etc/systemd/system/
sudo cp /srv/apps/mlb/app/deploy/selfhost/mlb-selfhost-backup.timer /etc/systemd/system/
sudo cp /srv/apps/mlb/app/deploy/selfhost/mlb-selfhost-doctor.service /etc/systemd/system/
sudo cp /srv/apps/mlb/app/deploy/selfhost/mlb-selfhost-doctor.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now mlb-selfhost-backup.timer
sudo systemctl enable --now mlb-selfhost-doctor.timer
systemctl list-timers 'mlb-selfhost-*'
```

## Repeatable Deploy

```bash
cd /srv/apps/mlb/app
./scripts/selfhost_deploy.sh
```

This refuses dirty local changes, fast-forwards `codex/self-host-mlb`, rebuilds only the MLB app service, waits for health, and runs the quick doctor.

## Shadow Run

For one full slate before deleting Railway:

- Keep Railway available but do not use it as the scheduler owner.
- Use the Linux host dashboard for bet logging and settlement.
- Confirm the lineup scheduler generates/updates the board.
- Confirm SGO object usage stays under the configured daily caps.
- Confirm result catch-up settles the previous slate the next morning.
- Confirm a backup and restore check pass after the slate.

## Railway Shutdown

Only after the shadow run passes:

1. Take one final Railway database dump and keep it under `/srv/apps/backups/mlb/final-railway/`.
2. Confirm `python3 scripts/selfhost_doctor.py` returns no failures.
3. Pause Railway scheduler services/jobs first.
4. Leave the Railway app/database undeleted for several days as a cold fallback.
5. Delete Railway only after multiple self-host backups and at least one restore drill have passed.

## Rollback

If the self-host app has a critical issue during the shadow period:

- Disable self-host scheduler flags and restart the app container.
- Re-enable Railway schedulers.
- Avoid writing bets in both places during the rollback window.
- Once stable, take a fresh dump from the active source before trying another cutover.
