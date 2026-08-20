#!/usr/bin/env bash
set -Eeuo pipefail

APP_ROOT="${APP_ROOT:-/srv/apps/mlb}"
REPO_ROOT="${REPO_ROOT:-${APP_ROOT}/app}"
ENV_FILE="${ENV_FILE:-${REPO_ROOT}/.env.selfhost}"
COMPOSE_FILE="${COMPOSE_FILE:-${REPO_ROOT}/docker-compose.yml}"
BACKUP_ROOT="${MLB_BACKUP_ROOT:-/srv/apps/backups/mlb}"
COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-mlb-model}"

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Missing env file: ${ENV_FILE}" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

POSTGRES_USER="${POSTGRES_USER:-mlb_app}"
POSTGRES_DB="${POSTGRES_DB:-mlb_model}"
BACKUP_ROOT="${MLB_BACKUP_ROOT:-${BACKUP_ROOT}}"

compose() {
  docker compose \
    --env-file "${ENV_FILE}" \
    -f "${COMPOSE_FILE}" \
    -p "${COMPOSE_PROJECT_NAME}" \
    "$@"
}

dump_path="${1:-}"
if [[ -z "${dump_path}" ]]; then
  dump_path="$(find "${BACKUP_ROOT}" -mindepth 2 -maxdepth 2 -type f -name "mlb_model_*.dump" -print 2>/dev/null | sort | tail -1)"
fi

if [[ -z "${dump_path}" || ! -f "${dump_path}" ]]; then
  echo "No backup dump found. Run scripts/selfhost_backup.sh first, or pass a dump path." >&2
  exit 1
fi

backup_dir="$(dirname "${dump_path}")"
restore_db="mlb_restore_check_$(date -u +%Y%m%d%H%M%S)"
report_path="${backup_dir}/restore_check_${restore_db}.txt"

cleanup() {
  compose exec -T postgres dropdb -U "${POSTGRES_USER}" --if-exists --force "${restore_db}" >/dev/null 2>&1 || true
}
trap cleanup EXIT

echo "Restore-check dump: ${dump_path}" | tee "${report_path}"
echo "Restore-check temp database: ${restore_db}" | tee -a "${report_path}"

if [[ -f "${backup_dir}/SHA256SUMS" ]]; then
  echo "Verifying backup checksums" | tee -a "${report_path}"
  sha256sum -c "${backup_dir}/SHA256SUMS" | tee -a "${report_path}"
fi

echo "Creating temporary restore database" | tee -a "${report_path}"
compose exec -T postgres createdb -U "${POSTGRES_USER}" "${restore_db}"

echo "Restoring dump into temporary database" | tee -a "${report_path}"
compose exec -T postgres pg_restore \
  -U "${POSTGRES_USER}" \
  --no-owner \
  --no-acl \
  --exit-on-error \
  -d "${restore_db}" \
  < "${dump_path}"

echo "Checking core table counts" | tee -a "${report_path}"
for table_name in \
  raw_statcast \
  player_lookup \
  game_batter_results \
  batter_hit_matchup_training \
  daily_lineups \
  dashboard_artifacts \
  dashboard_binary_artifacts \
  pipeline_jobs
do
  exists="$(compose exec -T postgres psql -U "${POSTGRES_USER}" -d "${restore_db}" -Atc "SELECT to_regclass('${table_name}') IS NOT NULL;")"
  if [[ "${exists}" == "t" ]]; then
    count="$(compose exec -T postgres psql -U "${POSTGRES_USER}" -d "${restore_db}" -Atc "SELECT COUNT(*) FROM \"${table_name}\";")"
    printf "%-36s %12s\n" "${table_name}" "${count}" | tee -a "${report_path}"
  else
    printf "%-36s %12s\n" "${table_name}" "MISSING" | tee -a "${report_path}"
  fi
done

echo "Restore check passed. Report: ${report_path}" | tee -a "${report_path}"
