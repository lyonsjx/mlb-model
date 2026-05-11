import os
from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = PROJECT_ROOT / "data"
REPORTS_PATH = PROJECT_ROOT / "reports"
MODELS_PATH = PROJECT_ROOT / "models"
LOGS_PATH = PROJECT_ROOT / "logs"
CONFIG_PATH = PROJECT_ROOT / "config"
LOCAL_VENV_PYTHON = PROJECT_ROOT / ".venv" / "bin" / "python"
PROJECT_VENV_PYTHON = LOCAL_VENV_PYTHON if LOCAL_VENV_PYTHON.exists() else Path(sys.executable)
PRODUCTION_BATTER_HIT_MODEL_PATH = MODELS_PATH / "batter_hit_combined_matchup_logistic_regression.joblib"
SHADOW_BATTER_HIT_CANDIDATE_MODEL_PATH = MODELS_PATH / "batter_hit_logistic_shadow_candidate.joblib"

DEFAULT_MIN_EDGE = 2.0
DEFAULT_MIN_RECOMMENDED_PROBABILITY = 60.0
DEFAULT_MAX_RECOMMENDED_IMPLIED_PROBABILITY = 62.0


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


MODEL_MARKET_BLEND_MODEL_WEIGHT = _float_env("MODEL_MARKET_BLEND_MODEL_WEIGHT", 0.75)
