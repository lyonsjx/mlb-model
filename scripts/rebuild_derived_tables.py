from pathlib import Path
import subprocess
import sys

from sqlalchemy import text



project_root = Path(__file__).resolve().parents[1]

sys.path.append(str(project_root))

from backend.db import engine

views_to_drop = [
    "batter_game_view",
    "pitcher_game_view",
]

print("=" * 80)
print("Dropping dependent views before rebuilding tables")
print("=" * 80)

with engine.begin() as conn:
    for view_name in views_to_drop:
        conn.execute(text(f"DROP VIEW IF EXISTS {view_name};"))
        print(f"Dropped view if it existed: {view_name}")

print()

scripts_to_run = [
    "scripts/create_batter_results_table.py",
    "scripts/create_player_lookup_table.py",
    "scripts/create_batter_results_view.py",
    "scripts/create_batter_hit_training_table.py",
    "scripts/create_batter_rolling_features.py",
    "scripts/create_pitcher_results_table.py",
    "scripts/create_pitcher_results_view.py",
    "scripts/create_pitcher_rolling_features.py",
    "scripts/import_game_context.py",
    "scripts/import_game_batting_orders.py",
    "scripts/create_batter_hit_matchup_training.py",
    "scripts/create_batter_pitcher_split_features.py",
    "scripts/check_database_status.py",
]

for script_path in scripts_to_run:
    full_path = project_root / script_path

    print("=" * 80)
    print(f"Running {script_path}")
    print("=" * 80)

    result = subprocess.run(
        [sys.executable, str(full_path)],
        cwd=project_root,
        check=True,
    )

print("=" * 80)
print("Finished rebuilding derived tables and views.")
print("=" * 80)
