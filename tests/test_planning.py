from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from ledger import Ledger
from planning import answer, question_plan


class PlanningTest(unittest.TestCase):
    def test_goals_and_ledger_chat(self):
        with TemporaryDirectory() as directory:
            ledger = Ledger(Path(directory) / "test.sqlite3")
            ledger.save_goal("Book", "Purchase", 15000, 5000)
            goal = ledger.goals()[0]
            self.assertEqual((goal["kind"], goal["reserved"]), ("Purchase", 5000))
            ledger.save_goal("Book", "Purchase", 15000, 7500, goal["id"])
            with self.assertRaises(ValueError):
                ledger.save_goal("Laptop", "Purchase", 10000, 12000)
            self.assertEqual(ledger.goals()[0]["reserved"], 7500)
            ledger.save("2026-12-01", "Salary", "Salary", 100000)
            ledger.save("2026-12-02", "Food", "Food", -17000)
            ledger.save("2026-12-02", "Family", "Other", 8000, held=True)
            ledger.save("2026-12-28", "Future", "Food", -6000)
            result = answer(ledger, "this week's expenses", date(2026, 12, 3))
            self.assertEqual((result.mode, result.income, result.expenses, result.held),
                             ("expenses", 100000, 17000, 8000))
            grouped = answer(ledger, "مصاريف أكل وشرب شهر", date(2026, 12, 3),
                             categories={"Food": ("أكل وشرب",)})
            self.assertEqual((grouped.category, grouped.category_total), ("Food", 17000))
            ledger.remove_goal(goal["id"])
            self.assertEqual(ledger.goals(), [])

    def test_chat_recognizes_supported_questions(self):
        self.assertEqual(question_plan("dépenses de la semaine")[:2], ("Week", "expenses"))
        self.assertEqual(question_plan("رصيدي"), ("Month", "balance", None))
        self.assertEqual(question_plan("tell me a joke")[:2], ("Month", "help"))
