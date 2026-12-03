from datetime import date
import unittest

from voice_entry import parse_draft


class VoiceEntryTest(unittest.TestCase):
    def test_english(self):
        draft = parse_draft("Spent 120 EGP on groceries yesterday", date(2026, 12, 3))
        self.assertEqual((draft.description, draft.amount, draft.kind, draft.day),
                         ("groceries", "120.00", "Expense", date(2026, 12, 2)))

    def test_egyptian_arabic(self):
        draft = parse_draft("دفعت ٢٥٫٥٠ جنيه على المواصلات امبارح", date(2026, 12, 3))
        self.assertEqual((draft.description, draft.amount, draft.kind, draft.day),
                         ("المواصلات", "25.50", "Expense", date(2026, 12, 2)))

    def test_french(self):
        draft = parse_draft("J’ai reçu 350,50 livres égyptiennes pour freelance hier", date(2026, 12, 3))
        self.assertEqual((draft.description, draft.amount, draft.kind, draft.day),
                         ("freelance", "350.50", "Income", date(2026, 12, 2)))

    def test_ambiguous_draft_leaves_unknowns_unfilled(self):
        draft = parse_draft("Received EGP 50 and paid EGP 25")
        self.assertIsNone(draft.amount)
        self.assertIsNone(draft.kind)
