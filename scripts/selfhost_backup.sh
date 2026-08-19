#!/usr/bin/env bash
set -Eeuo pipefail

APP_ROOT="${APP_ROOT:-/srv/apps/mlb}"
REPO_ROOT="${REPO_ROOT:-${APP_ROOT}/app}"
ENV_FILE="${ENV_FILE:-${REPO_ROOT}/.env.selfhost}"
COMPOSE_FILE="${COMPOSE_FILE:-${REPO_ROOT}/docker-compose.yml}"
BACKUP_ROOT="${MLB_BACKUP_ROOT:-/srv/apps/backups/mlb}"
STORAGE_ROOT="${MLB_APP_STORAGE:-${APP_ROOT}/runtime}"
RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-30}"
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
STORAGE_ROOT="${MLB_APP_STORAGE:-${STORAGE_ROOT}}"

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup_dir="${BACKUP_ROOT}/${timestamp}"
mkdir -p "${backup_dir}"

compose() {
  docker compose \
    --env-file "${ENV_FILE}" \
    -f "${COMPOSE_FILE}" \
    -p "${COMPOSE_PROJECT_NAME}" \
    "$@"
}

dump_path="${backup_dir}/mlb_model_${timestamp}.dump"
echo "Writing PostgreSQL custom-format dump: ${dump_path}"
compose exec -T postgres pg_dump -U "${POSTGRES_USER}" -d "${POSTGRES_DB}" -Fc > "${dump_path}"

echo "Verifying dump catalog with pg_restore --list"
compose exec -T postgres pg_restore --list < "${dump_path}" > "${backup_dir}/mlb_model_${timestamp}.dump.list"

artifact_path="${backup_dir}/mlb_runtime_artifacts_${timestamp}.tar.gz"
echo "Archiving persistent runtime directories: ${artifact_path}"
tar -C "${STORAGE_ROOT}" \
  --exclude='postgres' \
  -czf "${artifact_path}" \
  data reports logs models config backups

sha256sum "${dump_path}" "${artifact_path}" > "${backup_dir}/SHA256SUMS"

echo "Pruning backup directories older than ${RETENTION_DAYS} days from ${BACKUP_ROOT}"
find "${BACKUP_ROOT}" -mindepth 1 -maxdepth 1 -type d -mtime "+${RETENTION_DAYS}" -exec rm -rf {} +

if [[ -d "${STORAGE_ROOT}/logs" ]]; then
  echo "Pruning old file logs older than 45 days from ${STORAGE_ROOT}/logs"
  find "${STORAGE_ROOT}/logs" -type f \
    \( -name "*.log" -o -name "*.out" -o -name "*.err" -o -name "*.out.log" -o -name "*.err.log" \) \
    -mtime +45 -delete
fi

echo "Self-host backup complete: ${backup_dir}"
