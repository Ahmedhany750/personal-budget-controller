from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ledger import Ledger, filter_history, piastres, summarize


class LedgerTest(unittest.TestCase):
    def test_persistence_months_edits_and_budgets(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "test.sqlite3"
            ledger = Ledger(path)
            ledger.save("2026-12-01", "Pay", "Salary", piastres("100"))
            ledger.save("2026-12-02", "Lunch", "Food", -piastres("25.50"))
            ledger.save("2026-11-30", "Train", "Transport", -piastres("10"))
            ledger.set_budget("2026-12", "Food", piastres("50"))
            reopened = Ledger(path)
            rows, balance, limits = reopened.snapshot("2026-12")
            self.assertEqual([row["note"] for row in rows], ["Lunch", "Pay"])
            self.assertEqual(balance, 6450)
            self.assertEqual(limits[0]["limit_amount"] + rows[0]["amount"], 2450)
            reopened.save("2026-12-02", "Lunch", "Food", -2000, rows[0]["id"])
            self.assertEqual(reopened.snapshot("2026-12")[1], 7000)
            reopened.delete(rows[0]["id"])
            self.assertEqual(reopened.snapshot("2026-12")[1], 9000)

    def test_currency_rejects_invalid_amounts(self):
        self.assertEqual(piastres("٢٥٫٥٠"), 2550)
        for invalid in ("0", "-1", "0.001", "NaN", "Infinity", "coffee"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                piastres(invalid)


    def test_reporting_and_combined_history_filters(self):
        rows = [
            {"note": "LUNCH", "category": "Food", "date": "2026-12-02", "amount": -3500},
            {"note": "Groceries", "category": "Food", "date": "2026-12-01", "amount": -6500},
            {"note": "Taxi", "category": "Transport", "date": "2026-12-01", "amount": -2000},
            {"note": "Lunch refund", "category": "Food", "date": "2026-12-01", "amount": 500},
        ]
        income, spending = summarize(rows)
        self.assertEqual(income, 500)
        self.assertEqual(list(spending.items()), [("Food", 10000), ("Transport", 2000)])
        self.assertEqual(filter_history(rows, " lunch ", "Food", "Expense"), rows[:1])
        self.assertEqual(filter_history(rows, direction="Income"), rows[-1:])
        self.assertEqual(filter_history(rows, "2026-12-01"), rows[1:])
