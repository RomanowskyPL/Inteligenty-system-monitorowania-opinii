import sqlite3
import tempfile
import unittest
from pathlib import Path

from data_fetcher import HackerNewsComment, HackerNewsPost
from database import save_analysis
from sentiment_analyzer import SentimentResult


class DatabaseTests(unittest.TestCase):
    def test_save_analysis_persists_a_comment_and_result(self) -> None:
        post = HackerNewsPost(1, "Tytuł", 5, "https://example.com/post", 1)
        comment = HackerNewsComment(2, 1, 1, "ola", "Tekst", 100, "https://example.com/comment")
        result = SentimentResult("pozytywny", 0.95, "test-model")

        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "opinions.db"
            save_analysis(post, [comment], [result], database_path)
            connection = sqlite3.connect(database_path)
            try:
                stored = connection.execute(
                    "SELECT text, label, confidence FROM comments JOIN sentiment_results ON comments.id = comment_id"
                ).fetchone()
            finally:
                connection.close()

        self.assertEqual(stored, ("Tekst", "pozytywny", 0.95))
