from contextlib import nullcontext
import unittest
from unittest.mock import patch

import database


class FakeCursor:
    def __init__(self) -> None:
        self.rowcount = 3
        self.queries = []

    def __enter__(self) -> "FakeCursor":
        return self

    def __exit__(self, *args: object) -> None:
        pass

    def execute(self, query: object) -> None:
        self.queries.append(query)


class FakeConnection:
    def __init__(self) -> None:
        self.fake_cursor = FakeCursor()

    def cursor(self) -> FakeCursor:
        return self.fake_cursor


class ClearSalesTests(unittest.TestCase):
    def test_deletes_sales_and_disables_sample_data(self) -> None:
        fake_connection = FakeConnection()
        with patch.object(
            database, "connection", return_value=nullcontext(fake_connection)
        ):
            deleted = database.clear_sales({})

        self.assertEqual(deleted, 3)
        self.assertEqual(len(fake_connection.fake_cursor.queries), 2)

        delete_parts = fake_connection.fake_cursor.queries[0].seq
        self.assertEqual(delete_parts[0].string, "DELETE FROM ")
        self.assertEqual(delete_parts[1].string, database.TABLE_NAME)

        state_parts = fake_connection.fake_cursor.queries[1].seq
        self.assertIn("sample_data_disabled = TRUE", state_parts[2].string)


if __name__ == "__main__":
    unittest.main()
