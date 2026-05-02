from datetime import datetime, timedelta
import argparse

from import_statcast_by_date import import_statcast_for_date


def get_dates_in_range(start_date, end_date):
    """
    Creates a list of dates from start_date to end_date, inclusive.
    """
    start = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = datetime.strptime(end_date, "%Y-%m-%d").date()

    if end < start:
        raise ValueError("End date cannot be before start date.")

    dates = []
    current = start

    while current <= end:
        dates.append(current.strftime("%Y-%m-%d"))
        current += timedelta(days=1)

    return dates


def import_statcast_for_range(start_date, end_date):
    """
    Imports Statcast data one day at a time for a date range.
    """
    dates = get_dates_in_range(start_date, end_date)

    print(f"Importing Statcast data from {start_date} to {end_date}")
    print(f"Total dates to import: {len(dates)}")
    print()

    for game_date in dates:
        print("=" * 60)
        import_statcast_for_date(game_date)
        print()

    print("Finished importing date range.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", required=True, help="Start date in YYYY-MM-DD format")
    parser.add_argument("--end", required=True, help="End date in YYYY-MM-DD format")
    args = parser.parse_args()

    import_statcast_for_range(args.start, args.end)
