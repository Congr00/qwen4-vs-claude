"""Tests for expenses.py — run with: python -m unittest"""

import contextlib
import io
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path

import expenses


class ExpensesTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "test_expenses.db")
        self._saved_db = os.environ.get("EXPENSES_DB")
        os.environ["EXPENSES_DB"] = self.db_path
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self._restore_db)

    def _restore_db(self):
        if self._saved_db is None:
            os.environ.pop("EXPENSES_DB", None)
        else:
            os.environ["EXPENSES_DB"] = self._saved_db

    def run_cli(self, *argv):
        """Run the CLI, returning (stdout, stderr, exit_code)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = expenses.main(list(argv))
        return out.getvalue(), err.getvalue(), code

    def fetch_all(self, query="SELECT id, amount_cents, category, note, date FROM expenses"):
        conn = sqlite3.connect(self.db_path)
        try:
            try:
                return conn.execute(query).fetchall()
            except sqlite3.OperationalError:
                # No DB writes ever happened (e.g. validation failed first).
                return []
        finally:
            conn.close()


class TestAdd(ExpensesTestCase):
    def test_add_basic(self):
        out, _, code = self.run_cli("add", "12.50", "food")
        self.assertEqual(code, 0)
        self.assertIn("Added expense 1", out)
        rows = self.fetch_all()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0], (1, 1250, "food", None, rows[0][4]))

    def test_add_with_note_and_date(self):
        self.run_cli("add", "3", "travel", "--note", "taxi", "--date", "2026-01-15")
        self.assertEqual(self.fetch_all(), [(1, 300, "travel", "taxi", "2026-01-15")])

    def test_add_integer_amount(self):
        self.run_cli("add", "7", "misc")
        self.assertEqual(self.fetch_all()[0][1], 700)

    def test_add_two_decimals(self):
        self.run_cli("add", "0.01", "misc")
        self.assertEqual(self.fetch_all()[0][1], 1)


class TestAddValidation(ExpensesTestCase):
    def assert_bad(self, amount, *extra):
        _, err, code = self.run_cli("add", amount, "food", *extra)
        self.assertEqual(code, 2)
        self.assertIn("error:", err)
        self.assertEqual(self.fetch_all(), [])

    def test_negative_amount(self):
        self.assert_bad("-5.00")

    def test_zero_amount(self):
        self.assert_bad("0")

    def test_three_decimals(self):
        self.assert_bad("1.234")

    def test_non_numeric(self):
        self.assert_bad("abc")

    def test_empty_amount(self):
        self.assert_bad("")

    def test_bad_date(self):
        _, err, code = self.run_cli("add", "5", "food", "--date", "2026-13-01")
        self.assertEqual(code, 2)
        self.assertIn("invalid date", err)

    def test_bad_date_format(self):
        _, err, code = self.run_cli("add", "5", "food", "--date", "01-02-2026")
        self.assertEqual(code, 2)
        self.assertIn("invalid date", err)


class TestList(ExpensesTestCase):
    def test_list_empty(self):
        out, _, code = self.run_cli("list")
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "No expenses found.")

    def test_list_shows_rows_sorted(self):
        self.run_cli("add", "5", "food", "--date", "2026-02-01")
        self.run_cli("add", "10", "travel", "--date", "2026-01-15")
        out, _, code = self.run_cli("list")
        self.assertEqual(code, 0)
        lines = out.strip().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("2026-01-15", lines[0])
        self.assertIn("2026-02-01", lines[1])

    def test_list_filter_category(self):
        self.run_cli("add", "5", "food", "--date", "2026-01-01")
        self.run_cli("add", "10", "travel", "--date", "2026-01-02")
        out, _, code = self.run_cli("list", "--category", "food")
        self.assertEqual(code, 0)
        self.assertIn("food", out)
        self.assertNotIn("travel", out)

    def test_list_filter_month(self):
        self.run_cli("add", "5", "food", "--date", "2026-01-31")
        self.run_cli("add", "10", "food", "--date", "2026-02-01")
        out, _, code = self.run_cli("list", "--month", "2026-02")
        self.assertEqual(code, 0)
        self.assertEqual(len(out.strip().splitlines()), 1)
        self.assertIn("10.00", out)

    def test_list_note_displayed(self):
        self.run_cli("add", "5", "food", "--note", "lunch")
        out, _, _ = self.run_cli("list")
        self.assertIn("lunch", out)


class TestReport(ExpensesTestCase):
    def test_report_totals_and_grand_total(self):
        self.run_cli("add", "10.00", "food", "--date", "2026-01-05")
        self.run_cli("add", "2.50", "food", "--date", "2026-01-20")
        self.run_cli("add", "100", "travel", "--date", "2026-01-10")
        self.run_cli("add", "7", "food", "--date", "2026-02-01")  # different month
        out, _, code = self.run_cli("report", "--month", "2026-01")
        self.assertEqual(code, 0)
        self.assertIn("food", out)
        self.assertIn("12.50", out)
        self.assertIn("travel", out)
        self.assertIn("100.00", out)
        self.assertIn("TOTAL", out)
        self.assertIn("112.50", out)
        # categories sorted alphabetically: food before travel
        self.assertLess(out.index("food"), out.index("travel"))

    def test_report_excludes_other_months(self):
        self.run_cli("add", "5", "food", "--date", "2025-12-31")
        out, _, code = self.run_cli("report", "--month", "2026-01")
        self.assertEqual(code, 0)
        self.assertIn("No expenses found", out)

    def test_report_empty_month(self):
        out, _, code = self.run_cli("report", "--month", "2026-03")
        self.assertEqual(code, 0)
        self.assertIn("No expenses found for 2026-03", out)

    def test_report_bad_month(self):
        _, err, code = self.run_cli("report", "--month", "2026-13")
        self.assertEqual(code, 2)
        self.assertIn("invalid month", err)

    def test_report_requires_month(self):
        with self.assertRaises(SystemExit) as ctx:
            with contextlib.redirect_stderr(io.StringIO()):
                expenses.main(["report"])
        self.assertEqual(ctx.exception.code, 2)


class TestDelete(ExpensesTestCase):
    def test_delete_existing(self):
        self.run_cli("add", "5", "food")
        self.run_cli("add", "10", "travel")
        out, _, code = self.run_cli("delete", "1")
        self.assertEqual(code, 0)
        self.assertIn("Deleted expense 1", out)
        rows = self.fetch_all()
        self.assertEqual([r[0] for r in rows], [2])

    def test_delete_missing_id(self):
        _, err, code = self.run_cli("delete", "999")
        self.assertEqual(code, 2)
        self.assertIn("no expense with id 999", err)

    def test_delete_non_integer_id(self):
        with self.assertRaises(SystemExit):
            with contextlib.redirect_stderr(io.StringIO()):
                expenses.main(["delete", "abc"])


class TestDatabasePath(ExpensesTestCase):
    def test_uses_env_var(self):
        self.assertEqual(expenses.get_db_path(), self.db_path)

    def test_defaults_next_to_script(self):
        saved = os.environ.pop("EXPENSES_DB")
        try:
            expected = str(Path(expenses.__file__).resolve().parent / "expenses.db")
            self.assertEqual(expenses.get_db_path(), expected)
        finally:
            os.environ["EXPENSES_DB"] = saved

    def test_creates_db_file_on_first_use(self):
        self.assertFalse(os.path.exists(self.db_path))
        self.run_cli("list")
        self.assertTrue(os.path.exists(self.db_path))


if __name__ == "__main__":
    unittest.main()