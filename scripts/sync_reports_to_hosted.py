import os
import sys
from urllib.parse import urlparse


def hosted_database_url() -> str:
    url = (
        os.getenv("RAILWAY_DATABASE_URL")
        or os.getenv("HOSTED_DATABASE_URL")
        or os.getenv("DATABASE_PUBLIC_URL")
    )

    if not url:
        raise SystemExit(
            "Set RAILWAY_DATABASE_URL or HOSTED_DATABASE_URL to your hosted Postgres URL before running this."
        )

    parsed_url = urlparse(url)
    host = parsed_url.hostname or ""
    if host in {"localhost", "127.0.0.1", "::1"} or host.endswith(".local"):
        raise SystemExit(
            "Refusing to sync to a local database. Use your hosted Railway Postgres URL instead."
        )

    return url


def main() -> int:
    os.environ["DATABASE_URL"] = hosted_database_url()

    from sync_dashboard_artifacts import sync_dashboard_artifacts

    sync_dashboard_artifacts(include_user_state=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
