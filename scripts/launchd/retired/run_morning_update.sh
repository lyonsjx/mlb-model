

#!/bin/zsh
set -euo pipefail

PROJECT_ROOT="/Users/jameslyons/projects/mlb-model"
PYTHON_BIN="$PROJECT_ROOT/.venv/bin/python"
LOG_DIR="$PROJECT_ROOT/logs"
TIMESTAMP="$(date '+%Y-%m-%d_%H-%M-%S')"
LOG_FILE="$LOG_DIR/morning_update_$TIMESTAMP.log"
LATEST_LOG="$LOG_DIR/morning_update_latest.log"

mkdir -p "$LOG_DIR"

{
  echo "============================================================"
  echo "Morning update started at $(date)"
  echo "Project root: $PROJECT_ROOT"
  echo "Python: $PYTHON_BIN"
  echo "============================================================"

  cd "$PROJECT_ROOT"

  if [ ! -x "$PYTHON_BIN" ]; then
    echo "ERROR: Python executable not found at $PYTHON_BIN"
    exit 1
  fi

  "$PYTHON_BIN" scripts/run_daily_update.py

  echo "============================================================"
  echo "Morning update finished at $(date)"
  echo "============================================================"
} 2>&1 | tee "$LOG_FILE"

cp "$LOG_FILE" "$LATEST_LOG"