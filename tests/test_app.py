import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

import database
from data_fetcher import HackerNewsClient, HackerNewsComment, HackerNewsPost
from sentiment_analyzer import LINEAR_ID, SentimentAnalyzer, SentimentResult


class AppTests(unittest.TestCase):
    def test_measurement_filters_and_history(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.db"
            with (
                patch("database.list_runs", wraps=lambda: original_list(path)),
                patch("database.load_run", wraps=lambda i: original_load(i, path)),
                patch("monitor.save_run", wraps=lambda batches, source, _: database.save_run(batches, source, path)),
                patch.object(HackerNewsClient, "fetch_active_posts", return_value=[
                    HackerNewsPost(1, "Topic", 3, "url", 1)
                ]),
                patch.object(HackerNewsClient, "fetch_comments", return_value=[
                    HackerNewsComment(2, 1, 1, "Author", "Excellent", 1, "link")
                ]),
                patch.object(SentimentAnalyzer, "__init__", return_value=None),
                patch.object(SentimentAnalyzer, "analyze_many", return_value=[
                    SentimentResult("pozytywny", 0.9, LINEAR_ID)
                ]),
            ):
                app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "advanced.py"), default_timeout=45).run()
                self.assertFalse(app.exception)
                self.assertFalse(app.metric)
                app.button[0].click().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.metric[0].value, "1 / 1")
                app.text_input[0].set_value("absent").run()
                self.assertFalse(app.metric)
                app.button[0].click().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.selectbox(key="run").value, 2)
                app.selectbox(key="run").select(1).run()
                self.assertFalse(app.exception)
                self.assertEqual(app.selectbox(key="run").value, 1)


original_load = database.load_run
original_list = database.list_runs
