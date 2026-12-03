from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from security import PinGate


class PinTest(unittest.TestCase):
    def test_retry_limit_persists_across_reopen(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "security.sqlite3"
            gate = PinGate(path)
            self.assertFalse(gate.enabled())
            gate.set_pin("684291")
            self.assertTrue(gate.enabled())
            for _ in range(4):
                self.assertEqual(gate.verify("000000", now=100), (False, 0))
            self.assertEqual(gate.verify("000000", now=100), (False, 30))
            reopened = PinGate(path)
            self.assertEqual(reopened.verify("684291", now=115), (False, 15))
            self.assertEqual(reopened.verify("٦٨٤٢٩١", now=130), (True, 0))
            self.assertNotIn(b"684291", path.read_bytes())
            reopened.set_pin("593416")
            self.assertEqual(reopened.verify("684291", now=131), (False, 0))
            self.assertEqual(reopened.verify("593416", now=131), (True, 0))
            reopened.disable()
            self.assertFalse(gate.enabled())

    def test_invalid_pin_rejected(self):
        with TemporaryDirectory() as directory:
            gate = PinGate(Path(directory) / "security.sqlite3")
            for pin in ("12345", "1234567", "12ab56", ""):
                with self.subTest(pin=pin), self.assertRaises(ValueError):
                    gate.set_pin(pin)
