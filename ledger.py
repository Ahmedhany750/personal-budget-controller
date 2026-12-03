"""SQLite storage and exact EGP arithmetic."""
from contextlib import closing
from datetime import date
from decimal import Decimal, InvalidOperation
import sqlite3
from collections import defaultdict


def piastres(text):
    try:
        amount = Decimal(text.strip().replace("٫", "."))
        if not amount.is_finite() or not 0 < amount <= 999_999_999:
            raise ValueError("Enter a positive EGP amount.")
        units = amount * 100
        if units != units.to_integral_value():
            raise ValueError("Use at most two decimal places.")
        return int(units)
    except InvalidOperation as error:
        raise ValueError("Enter a valid EGP amount.") from error


class Ledger:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(self.path)) as db, db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY,
                    date TEXT NOT NULL,
                    note TEXT NOT NULL,
                    category TEXT NOT NULL,
                    amount INTEGER NOT NULL CHECK (amount != 0)
                );
                CREATE INDEX IF NOT EXISTS transactions_date ON transactions(date);
                CREATE TABLE IF NOT EXISTS budgets (
                    month TEXT NOT NULL,
                    category TEXT NOT NULL,
                    limit_amount INTEGER NOT NULL CHECK (limit_amount > 0),
                    PRIMARY KEY(month, category)
                );
            """)

    def save(self, day, note, category, amount, entry_id=None):
        day = date.fromisoformat(day.strip()).isoformat()
        note = note.strip()
        if not note or not category or not amount:
            raise ValueError("Enter a description, category, and amount.")
        with closing(sqlite3.connect(self.path)) as db, db:
            if entry_id is None:
                db.execute(
                    "INSERT INTO transactions(date,note,category,amount) VALUES(?,?,?,?)",
                    (day, note, category, amount),
                )
            else:
                db.execute(
                    "UPDATE transactions SET date=?,note=?,category=?,amount=? WHERE id=?",
                    (day, note, category, amount, entry_id),
                )

    def delete(self, entry_id):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM transactions WHERE id=?", (entry_id,))

    def set_budget(self, month, category, limit_amount):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                """INSERT INTO budgets VALUES(?,?,?)
                   ON CONFLICT(month,category) DO UPDATE SET limit_amount=excluded.limit_amount""",
                (month, category, limit_amount),
            )

    def snapshot(self, month):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            rows = list(db.execute(
                """SELECT * FROM transactions WHERE substr(date,1,7)=?
                   ORDER BY date DESC,id DESC""", (month,)
            ))
            balance = db.execute("SELECT coalesce(sum(amount),0) FROM transactions").fetchone()[0]
            limits = list(db.execute(
                "SELECT category,limit_amount FROM budgets WHERE month=? ORDER BY category", (month,)
            ))
        return rows, balance, limits



def summarize(rows):
    income = 0
    expenses = defaultdict(int)
    for row in rows:
        if row["amount"] > 0:
            income += row["amount"]
        else:
            expenses[row["category"]] -= row["amount"]
    return income, dict(sorted(expenses.items(), key=lambda item: (-item[1], item[0])))


def filter_history(rows, query="", category="All categories", direction="All types"):
    query = query.strip().casefold()
    return [
        row for row in rows
        if (category == "All categories" or row["category"] == category)
        and (direction == "All types" or (row["amount"] > 0) == (direction == "Income"))
        and (not query or any(query in row[key].casefold() for key in ("note", "category", "date")))
    ]
