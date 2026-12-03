import csv
from io import StringIO
from datetime import date
import unittest

from csv_export import transaction_csv
from locale_ui import display, month_caption, normalized_amount, rtl, set_language, translate


class LocalizationTest(unittest.TestCase):
    def tearDown(self):
        set_language("en")

    def test_languages_and_dynamic_text(self):
        self.assertEqual(translate("Overview"), "Overview")
        set_language("ar-EG")
        self.assertTrue(rtl())
        self.assertEqual(month_caption(date(2026, 12, 1)), "ديسمبر 2026")
        words, font = display(translate("Personal balance"))
        self.assertTrue(words)
        self.assertTrue(font.endswith(".ttf"))
        self.assertIn("2", translate("Transactions ({count})", count=2))
        set_language("fr")
        self.assertFalse(rtl())
        self.assertEqual(translate("Overview"), "Vue d’ensemble")
        self.assertEqual(month_caption(date(2026, 12, 1)), "décembre 2026")

    def test_csv_preserves_entered_data(self):
        set_language("fr")
        row = dict(date="2026-12-03", note="فلوس", category="Food", amount=1250,
                   held=1, sender=None, received_ms=None)
        record = next(csv.DictReader(StringIO(transaction_csv([row]).decode("utf-8-sig"))))
        self.assertEqual(record["Description"], "فلوس")
        self.assertEqual(record["Catégorie"], "Alimentation")
        self.assertEqual(record["Montant (EGP)"], "12.50")
        self.assertEqual(normalized_amount("1 234,50"), "1234.50")
        self.assertEqual(normalized_amount("١٬٢٣٤٫٥٠"), "١٢٣٤٫٥٠")
