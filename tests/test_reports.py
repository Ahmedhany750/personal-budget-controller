import csv
from datetime import date
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from csv_export import transaction_csv
from ledger import Ledger, summarize
from reports import available_money, chart_buckets, period_bounds


class ReportingTest(unittest.TestCase):
    def test_periods_across_boundaries(self):
        anchor = date(2024, 2, 29)
        self.assertEqual(period_bounds(anchor, "Day"), (anchor, anchor))
        self.assertEqual(period_bounds(anchor, "Week"), (date(2024, 2, 26), date(2024, 3, 3)))
        self.assertEqual(period_bounds(anchor, "Month"), (date(2024, 2, 1), anchor))
        self.assertEqual(period_bounds(anchor, "Year"), (date(2024, 1, 1), date(2024, 12, 31)))

    def test_ownership_chart_csv_and_available_balance(self):
        with TemporaryDirectory() as directory:
            ledger = Ledger(Path(directory) / "test.sqlite3")
            ledger.save("2026-12-01", "=Payroll", "Salary", 100000)
            ledger.save("2026-12-02", "Food", "Food", -25000)
            ledger.save("2026-12-02", "Friend", "Other", 50000, held=True)
            end = date(2026, 12, 31)
            start = date(2026, 12, 1)
            rows = ledger.rows_between(start, end)
            self.assertEqual(ledger.balances(end), (75000, 50000))
            self.assertEqual(summarize(rows), (100000, {"Food": 25000}))
            self.assertEqual(chart_buckets(rows, start, end, "Month")[0], ("1-7", 100000, 25000))
            self.assertEqual(available_money(75000, 10000, 20000, 30000), 15000)
            self.assertEqual(available_money(100, 0, 200, 0), 0)
            exported = list(csv.DictReader(StringIO(transaction_csv(rows).decode("utf-8-sig"))))
            self.assertEqual(exported[0]["Ownership"], "Held for others")
            self.assertEqual(exported[-1]["Description"], "'=Payroll")
            self.assertEqual(exported[-1]["Amount (EGP)"], "1000.00")
            ledger.save("2026-12-02", "Friend", "Other", 50000, rows[0]["id"], held=False)
            self.assertEqual(ledger.balances(end), (125000, 0))
