#!/bin/zsh
set -euo pipefail

PROJECT_ROOT="/Users/jameslyons/projects/mlb-model"
PYTHON_BIN="$PROJECT_ROOT/.venv/bin/python"
LOG_DIR="$PROJECT_ROOT/logs"
TARGET_DATE="$(date '+%Y-%m-%d')"
TIMESTAMP="$(date '+%Y-%m-%d_%H-%M-%S')"
LOG_FILE="$LOG_DIR/generate_picks_${TIMESTAMP}.log"
LATEST_LOG="$LOG_DIR/generate_picks_latest.log"

mkdir -p "$LOG_DIR"

{
  echo "============================================================"
  echo "Generate picks started at $(date)"
  echo "Project root: $PROJECT_ROOT"
  echo "Python: $PYTHON_BIN"
  echo "Target date: $TARGET_DATE"
  echo "============================================================"

  cd "$PROJECT_ROOT"

  if [ ! -x "$PYTHON_BIN" ]; then
    echo "ERROR: Python executable not found at $PYTHON_BIN"
    exit 1
  fi

  "$PYTHON_BIN" scripts/import_daily_lineups.py --date "$TARGET_DATE"
  "$PYTHON_BIN" scripts/predict_batter_hit_probs.py --date "$TARGET_DATE"
  "$PYTHON_BIN" scripts/import_batter_hit_odds_api.py --date "$TARGET_DATE"
  "$PYTHON_BIN" scripts/add_odds_to_batter_hit_predictions.py \
    --date "$TARGET_DATE" \
    --odds-file data/batter_hit_odds.csv

  echo "============================================================"
  echo "Generate picks finished at $(date)"
  echo "============================================================"
} 2>&1 | tee "$LOG_FILE"

cp "$LOG_FILE" "$LATEST_LOG"
