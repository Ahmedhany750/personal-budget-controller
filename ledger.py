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
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    note TEXT NOT NULL,
                    category TEXT NOT NULL,
                    amount INTEGER NOT NULL CHECK (amount != 0)
                );
                CREATE INDEX IF NOT EXISTS transactions_date ON transactions(date);
                CREATE TABLE IF NOT EXISTS sms_imports (
                    sms_id INTEGER NOT NULL,
                    received_ms INTEGER NOT NULL,
                    sender TEXT NOT NULL,
                    service TEXT NOT NULL,
                    transaction_id INTEGER NOT NULL,
                    PRIMARY KEY(sms_id, received_ms)
                );
                CREATE TABLE IF NOT EXISTS goals (
                    id INTEGER PRIMARY KEY,
                    title TEXT NOT NULL,
                    kind TEXT NOT NULL CHECK(kind IN ('Purchase','Investment')),
                    target INTEGER NOT NULL CHECK(target > 0),
                    reserved INTEGER NOT NULL CHECK(reserved >= 0 AND reserved <= target)
                );
                CREATE TABLE IF NOT EXISTS budgets (
                    month TEXT NOT NULL,
                    category TEXT NOT NULL,
                    limit_amount INTEGER NOT NULL CHECK (limit_amount > 0),
                    PRIMARY KEY(month, category)
                );
            """)
            columns = {column[1] for column in db.execute("PRAGMA table_info(transactions)")}
            if "held" not in columns:
                db.execute("ALTER TABLE transactions ADD COLUMN held INTEGER NOT NULL DEFAULT 0 CHECK (held IN (0,1))")

            if "needs_review" not in columns:
                db.execute("ALTER TABLE transactions ADD COLUMN needs_review INTEGER NOT NULL DEFAULT 0 CHECK (needs_review IN (0,1))")
            if "review_note" not in columns:
                db.execute("ALTER TABLE transactions ADD COLUMN review_note TEXT NOT NULL DEFAULT ''")

    def review_entry(self, entry_id, note, flagged):
        note = note.strip()
        if flagged and not note:
            raise ValueError("Enter a comment explaining what is wrong.")
        with closing(sqlite3.connect(self.path)) as db, db:
            result = db.execute("UPDATE transactions SET needs_review=?,review_note=? WHERE id=?",
                                (int(flagged), note, entry_id))
            if result.rowcount != 1:
                raise ValueError("This transaction is no longer available.")

    def save(self, day, note, category, amount, entry_id=None, held=False):
        day = date.fromisoformat(day.strip()).isoformat()
        note = note.strip()
        if not note or not category or not amount:
            raise ValueError("Enter a description, category, and amount.")
        with closing(sqlite3.connect(self.path)) as db, db:
            if entry_id is None:
                db.execute(
                    "INSERT INTO transactions(date,note,category,amount,held) VALUES(?,?,?,?,?)",
                    (day, note, category, amount, int(held)),
                )
            else:
                db.execute(
                    "UPDATE transactions SET date=?,note=?,category=?,amount=?,held=? WHERE id=?",
                    (day, note, category, amount, int(held), entry_id),
                )

    def delete(self, entry_id):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE sms_imports SET transaction_id=-1 WHERE transaction_id=?", (entry_id,))
            db.execute("DELETE FROM transactions WHERE id=?", (entry_id,))

    def set_budget(self, month, category, limit_amount):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute(
                """INSERT INTO budgets VALUES(?,?,?)
                   ON CONFLICT(month,category) DO UPDATE SET limit_amount=excluded.limit_amount""",
                (month, category, limit_amount),
            )

    def import_sms(self, payments):
        imported = 0
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            for sms_id, received_ms, payment in payments:
                exists = db.execute(
                    "SELECT 1 FROM sms_imports WHERE sms_id=? AND received_ms=?",
                    (sms_id, received_ms),
                ).fetchone()
                if exists:
                    continue
                cursor = db.execute(
                    "INSERT INTO transactions(date,note,category,amount) VALUES(?,?,?,?)",
                    (payment.day, payment.service, "Other", payment.amount),
                )
                db.execute(
                    "INSERT INTO sms_imports VALUES(?,?,?,?,?)",
                    (sms_id, received_ms, payment.sender, payment.service, cursor.lastrowid),
                )
                imported += 1
        return imported

    def import_count(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT count(*) FROM sms_imports").fetchone()[0]

    def goals(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return list(db.execute("SELECT * FROM goals ORDER BY id DESC"))

    def save_goal(self, title, kind, target, reserved, goal_id=None):
        title = title.strip()
        if not title:
            raise ValueError("Enter a goal name.")
        if not 0 <= reserved <= target:
            raise ValueError("Reserved money cannot exceed the target.")
        with closing(sqlite3.connect(self.path)) as db, db:
            if goal_id is None:
                db.execute("INSERT INTO goals(title,kind,target,reserved) VALUES(?,?,?,?)",
                           (title, kind, target, reserved))
            else:
                db.execute("UPDATE goals SET title=?,kind=?,target=?,reserved=? WHERE id=?",
                           (title, kind, target, reserved, goal_id))

    def remove_goal(self, goal_id):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM goals WHERE id=?", (goal_id,))

    def snapshot(self, month):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            rows = list(db.execute(
                """SELECT t.*, s.sender, s.received_ms FROM transactions t
                   LEFT JOIN sms_imports s ON s.transaction_id=t.id
                   WHERE substr(t.date,1,7)=? ORDER BY t.date DESC,t.id DESC""", (month,)
            ))
            balance = db.execute("SELECT coalesce(sum(amount),0) FROM transactions WHERE held=0 AND needs_review=0").fetchone()[0]
            limits = list(db.execute(
                "SELECT category,limit_amount FROM budgets WHERE month=? ORDER BY category", (month,)
            ))
        return rows, balance, limits



    def rows_between(self, first, last):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return list(db.execute(
                """SELECT t.*, s.sender, s.received_ms FROM transactions t
                   LEFT JOIN sms_imports s ON s.transaction_id=t.id
                   WHERE t.date BETWEEN ? AND ? ORDER BY t.date DESC,t.id DESC""",
                (first.isoformat(), last.isoformat()),
            ))

    def balances(self, through):
        with closing(sqlite3.connect(self.path)) as db:
            return tuple(db.execute(
                """SELECT coalesce(sum(CASE WHEN held=0 THEN amount END),0),
                          coalesce(sum(CASE WHEN held=1 THEN amount END),0)
                   FROM transactions WHERE date <= ? AND needs_review=0""", (through.isoformat(),)
            ).fetchone())


def summarize(rows):
    income = 0
    expenses = defaultdict(int)
    for row in rows:
        if ("held" in row.keys() and row["held"]) or ("needs_review" in row.keys() and row["needs_review"]):
            continue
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
        and (not query or any(query in row[key].casefold() for key in ("note", "category", "date", "review_note") if key in row.keys()))
    ]
