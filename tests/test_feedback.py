import unittest
from urllib.parse import parse_qs, urlsplit

from feedback import CONTACT_EMAIL, feedback_uri


class FeedbackTest(unittest.TestCase):
    def test_draft_escapes_text_and_keeps_only_expected_fields(self):
        body = "اقتراح & cc=elsewhere@example.com\nÇa marche"
        result = urlsplit(feedback_uri(body, "Budget feedback"))
        self.assertEqual(result.scheme, "mailto")
        self.assertEqual(result.path, CONTACT_EMAIL)
        self.assertEqual(parse_qs(result.query), {"subject": ["Budget feedback"], "body": [body]})

    def test_empty_feedback_is_rejected(self):
        with self.assertRaises(ValueError):
            feedback_uri("   ", "Budget feedback")
