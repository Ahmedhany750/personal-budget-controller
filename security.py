"""Local PIN verification and persistent retry throttling."""
from contextlib import closing
import hashlib
import hmac
import re
import secrets
import sqlite3
import time
import unicodedata

ITERATIONS = 600_000
MAX_FAILURES = 5
LOCK_SECONDS = 30


def normalized_pin(value):
    return "".join(str(unicodedata.decimal(character)) if character.isdecimal() else character
                   for character in value)


def valid_pin(value):
    return re.fullmatch(r"[0-9]{6}", normalized_pin(value)) is not None


def derive(pin, salt):
    return hashlib.pbkdf2_hmac("sha256", normalized_pin(pin).encode("ascii"), salt, ITERATIONS)


class PinGate:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS pin (
                    id INTEGER PRIMARY KEY CHECK(id=1),
                    salt BLOB NOT NULL, digest BLOB NOT NULL,
                    failures INTEGER NOT NULL DEFAULT 0,
                    retry_after INTEGER NOT NULL DEFAULT 0
                )
            """)

    def enabled(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute("SELECT 1 FROM pin WHERE id=1").fetchone() is not None

    def set_pin(self, pin):
        if not valid_pin(pin):
            raise ValueError("Enter exactly six digits.")
        salt = secrets.token_bytes(32)
        digest = derive(pin, salt)
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("INSERT OR REPLACE INTO pin VALUES(1,?,?,0,0)", (salt, digest))

    def disable(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("DELETE FROM pin WHERE id=1")

    def verify(self, pin, now=None):
        now = int(time.time()) if now is None else now
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT salt,digest,failures,retry_after FROM pin WHERE id=1").fetchone()
            if row is None:
                return False, 0
            salt, digest, failures, retry_after = row
            if retry_after > now:
                return False, retry_after - now
            matched = valid_pin(pin) and hmac.compare_digest(digest, derive(pin, salt))
            if matched:
                db.execute("UPDATE pin SET failures=0,retry_after=0 WHERE id=1")
                return True, 0
            failures += 1
            wait = LOCK_SECONDS if failures >= MAX_FAILURES else 0
            db.execute("UPDATE pin SET failures=?,retry_after=? WHERE id=1",
                       (0 if wait else failures, now + wait if wait else 0))
            return False, wait
