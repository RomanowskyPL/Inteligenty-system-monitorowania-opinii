import unittest

from presentation import sentiment_summary, shorten_text


class PresentationTests(unittest.TestCase):
    def test_sentiment_summary_includes_all_classes_in_fixed_order(self) -> None:
        summary = sentiment_summary([{"sentyment": "pozytywny"}, {"sentyment": "pozytywny"}, {"sentyment": "negatywny"}])

        self.assertEqual([item["sentyment"] for item in summary], ["pozytywny", "neutralny", "negatywny"])
        self.assertEqual([item["liczba"] for item in summary], [2, 0, 1])
        self.assertEqual(summary[0]["udział"], 2 / 3)

    def test_shorten_text_keeps_short_value_and_shortens_long_value(self) -> None:
        self.assertEqual(shorten_text("krótki tekst"), "krótki tekst")
        self.assertEqual(shorten_text("abcdefgh", maximum_length=5), "abcd…")
