import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from ledger import Ledger
from sms_import import parse_payment


class SmsImportTest(unittest.TestCase):
    def test_supported_alerts(self):
        examples = [
            ("InstaPay", "You received EGP 1,250.50", "InstaPay", 125050),
            ("VodafoneCash", "تم خصم ٢٥٫٥٠ جنيه", "Vodafone Cash", -2550),
            ("CIB", "Your card purchase was EGP 80", "CIB", -8000),
        ]
        for sender, body, service, amount in examples:
            with self.subTest(sender=sender):
                payment = parse_payment(sender, body, 1796306400000)
                self.assertEqual((payment.service, payment.amount, payment.sender), (service, amount, sender))

    def test_ignores_sensitive_or_unclear_messages(self):
        for sender, body in (
            ("Unknown", "You received EGP 100"),
            ("InstaPay", "OTP 123456 for EGP 100"),
            ("NBE", "Purchase failed for EGP 100"),
            ("CIB", "Purchase EGP 100. Balance EGP 400"),
            ("VodafoneCash", "You have EGP 100"),
        ):
            with self.subTest(sender=sender, body=body):
                self.assertIsNone(parse_payment(sender, body, 1796306400000))

    def test_reimport_and_delete(self):
        with TemporaryDirectory() as temp:
            ledger = Ledger(Path(temp) / "ledger.sqlite3")
            received = 1796306400000
            payment = parse_payment("InstaPay", "You received EGP 100", received)
            batch = [(1, received, payment)]
            self.assertEqual(ledger.import_sms(batch), 1)
            self.assertEqual(ledger.import_sms(batch), 0)
            rows, balance, _ = ledger.snapshot(payment.day[:7])
            self.assertEqual(balance, 10000)
            self.assertEqual(rows[0]["sender"], "InstaPay")
            self.assertEqual(rows[0]["received_ms"], received)
            ledger.delete(rows[0]["id"])
            self.assertEqual(ledger.import_sms(batch), 0)
            self.assertEqual(ledger.snapshot(payment.day[:7])[1], 0)
