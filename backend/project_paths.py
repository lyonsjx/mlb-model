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

DEFAULT_MIN_EDGE = 3.0
DEFAULT_MIN_RECOMMENDED_PROBABILITY = 55.0
