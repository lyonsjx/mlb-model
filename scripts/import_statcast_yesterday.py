from datetime import date, timedelta

from import_statcast_by_date import import_statcast_for_date


def import_yesterday():
    """
    Imports Statcast data for yesterday's games.
    """
    yesterday = date.today() - timedelta(days=1)
    yesterday_string = yesterday.strftime("%Y-%m-%d")

    print(f"Importing yesterday's Statcast data: {yesterday_string}")
    import_statcast_for_date(yesterday_string)


if __name__ == "__main__":
    import_yesterday()
