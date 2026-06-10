import unittest
from unittest.mock import Mock, patch

import pandas as pd

from scripts import import_statcast_by_date


class StatcastImportSchemaTest(unittest.TestCase):
    def test_quote_identifier_escapes_double_quotes(self):
        self.assertEqual(import_statcast_by_date.quote_identifier("miss_distance"), '"miss_distance"')
        self.assertEqual(import_statcast_by_date.quote_identifier('odd"name'), '"odd""name"')

    def test_sql_type_for_series_maps_common_statcast_dtypes(self):
        self.assertEqual(
            import_statcast_by_date.sql_type_for_series(pd.Series([1, 2], dtype="int64")),
            "BIGINT",
        )
        self.assertEqual(
            import_statcast_by_date.sql_type_for_series(pd.Series([1.2, None], dtype="float64")),
            "DOUBLE PRECISION",
        )
        self.assertEqual(
            import_statcast_by_date.sql_type_for_series(pd.Series([True, False])),
            "BOOLEAN",
        )
        self.assertEqual(
            import_statcast_by_date.sql_type_for_series(pd.Series(pd.to_datetime(["2026-06-09"]))),
            "TIMESTAMP",
        )
        self.assertEqual(
            import_statcast_by_date.sql_type_for_series(pd.Series(["tracked", None])),
            "TEXT",
        )

    def test_ensure_table_has_columns_adds_new_statcast_fields(self):
        conn = Mock()
        df = pd.DataFrame(
            {
                "game_date": ["2026-06-09"],
                "miss_distance": [8.4],
                'future"field': ["value"],
            }
        )

        with patch.object(import_statcast_by_date, "existing_columns", return_value={"game_date"}):
            import_statcast_by_date.ensure_table_has_columns(conn, "raw_statcast", df)

        executed_sql = [str(call.args[0]) for call in conn.execute.call_args_list]

        self.assertEqual(
            executed_sql,
            [
                'ALTER TABLE "raw_statcast" ADD COLUMN "miss_distance" DOUBLE PRECISION;',
                'ALTER TABLE "raw_statcast" ADD COLUMN "future""field" TEXT;',
            ],
        )


if __name__ == "__main__":
    unittest.main()
