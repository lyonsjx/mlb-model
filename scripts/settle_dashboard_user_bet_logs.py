from pathlib import Path
import sys


project_root = Path(__file__).resolve().parents[1]
sys.path.append(str(project_root))

from webapp.backend.main import (  # noqa: E402
    ensure_user_state,
    get_dashboard_users,
    get_legacy_username,
    settle_bet_log_for_user,
)


def dashboard_usernames() -> list[str]:
    """
    Returns configured dashboard users, falling back to the legacy flat-file user.
    """
    usernames = list(get_dashboard_users().keys())
    if not usernames:
        usernames = [get_legacy_username()]

    return list(dict.fromkeys(usernames))


def settle_dashboard_user_bet_logs() -> int:
    failed_users = []

    for username in dashboard_usernames():
        print("=" * 80)
        print(f"Settling bet log for dashboard user: {username}")
        print("=" * 80)

        try:
            ensure_user_state(username)
            result = settle_bet_log_for_user(username, use_all_results=True)
        except Exception as error:
            failed_users.append(username)
            print(f"Failed to settle bet log for {username}: {error}")
            continue

        if result.get("stdout"):
            print(result["stdout"])

        summary = result.get("summary") or {}
        print(
            "Summary: "
            f"{summary.get('logged_bets', 0)} logged, "
            f"{summary.get('pending_bets', 0)} pending, "
            f"{summary.get('settled_bets', 0)} settled"
        )

    if failed_users:
        print("=" * 80)
        print(f"Settlement failed for {len(failed_users)} user(s): {', '.join(failed_users)}")
        print("=" * 80)
        return 1

    print("=" * 80)
    print("Dashboard user bet-log settlement complete.")
    print("=" * 80)
    return 0


if __name__ == "__main__":
    raise SystemExit(settle_dashboard_user_bet_logs())
