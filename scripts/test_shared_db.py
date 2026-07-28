from pathlib import Path
import sys

from sqlalchemy import text


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from backend.db import engine


def main() -> None:
    with engine.connect() as conn:
        result = conn.execute(text("SELECT current_database(), current_user;"))
        row = result.fetchone()

    print("Shared database connection worked.")
    print(f"Database: {row[0]}")
    print(f"User: {row[1]}")


if __name__ == "__main__":
    main()
