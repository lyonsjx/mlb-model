#!/usr/bin/env bash
set -Eeuo pipefail

APP_ROOT="${APP_ROOT:-/srv/apps/mlb}"
REPO_ROOT="${REPO_ROOT:-${APP_ROOT}/app}"
ENV_FILE="${ENV_FILE:-${REPO_ROOT}/.env.selfhost}"
COMPOSE_FILE="${COMPOSE_FILE:-${REPO_ROOT}/docker-compose.yml}"
BRANCH="${MLB_SELFHOST_BRANCH:-codex/self-host-mlb}"
COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-mlb-model}"

if [[ ! -d "${REPO_ROOT}/.git" && ! -f "${REPO_ROOT}/.git" ]]; then
  echo "Missing git checkout: ${REPO_ROOT}" >&2
  exit 1
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "Missing env file: ${ENV_FILE}" >&2
  exit 1
fi

set -a
# shellcheck disable=SC1090
source "${ENV_FILE}"
set +a

if [[ -z "${GIT_SSH_COMMAND:-}" && -f "${HOME}/.ssh/mlb_model_deploy_key" ]]; then
  export GIT_SSH_COMMAND="ssh -i ${HOME}/.ssh/mlb_model_deploy_key -o IdentitiesOnly=yes"
fi

compose() {
  docker compose \
    --env-file "${ENV_FILE}" \
    -f "${COMPOSE_FILE}" \
    -p "${COMPOSE_PROJECT_NAME}" \
    "$@"
}

cd "${REPO_ROOT}"

if [[ -n "$(git status --short)" && "${ALLOW_DIRTY_DEPLOY:-0}" != "1" ]]; then
  echo "Refusing to deploy with a dirty worktree. Commit/stash changes or set ALLOW_DIRTY_DEPLOY=1." >&2
  git status --short >&2
  exit 1
fi

previous_sha="$(git rev-parse --short HEAD)"
echo "Current commit: ${previous_sha}"
echo "Fetching origin/${BRANCH}"
git fetch origin "${BRANCH}"
git checkout "${BRANCH}"
git pull --ff-only origin "${BRANCH}"
new_sha="$(git rev-parse --short HEAD)"
export GIT_COMMIT_SHA="$(git rev-parse HEAD)"
echo "Deploying commit: ${new_sha}"
echo "Build metadata SHA: ${GIT_COMMIT_SHA}"

echo "Rendering docker compose config"
compose config >/tmp/mlb-compose-config.txt

echo "Building and restarting app container"
compose up -d --build app

health_url="http://127.0.0.1:${APP_HOST_PORT:-8081}/api/health"
echo "Waiting for health: ${health_url}"
for attempt in {1..40}; do
  if curl -fsS "${health_url}" >/tmp/mlb-selfhost-health.json; then
    echo "Health check passed on attempt ${attempt}"
    break
  fi
  if [[ "${attempt}" == "40" ]]; then
    echo "Health check did not pass after 40 attempts" >&2
    compose logs --tail=120 app >&2 || true
    exit 1
  fi
  sleep 3
done

app_container_id="$(compose ps -q app)"
if [[ -n "${app_container_id}" ]]; then
  echo "Waiting for Docker app health"
  for attempt in {1..30}; do
    app_health="$(docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "${app_container_id}")"
    if [[ "${app_health}" == "healthy" || "${app_health}" == "running" ]]; then
      echo "Docker app health is ${app_health}"
      break
    fi
    if [[ "${app_health}" == "unhealthy" ]]; then
      echo "Docker app health is unhealthy" >&2
      compose logs --tail=120 app >&2 || true
      exit 1
    fi
    if [[ "${attempt}" == "30" ]]; then
      echo "Docker app health is still ${app_health}; continuing to doctor for API-level detail" >&2
      break
    fi
    sleep 3
  done
fi

echo "Running quick self-host doctor"
doctor_api_seconds="${SELFHOST_DEPLOY_DOCTOR_MAX_API_SECONDS:-35}"
python3 scripts/selfhost_doctor.py --quick --max-api-seconds "${doctor_api_seconds}"

echo "Self-host deploy complete: ${previous_sha} -> ${new_sha}"
