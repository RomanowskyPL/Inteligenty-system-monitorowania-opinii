import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

from corpus import prepare_text, unique_rows
from data_fetcher import HackerNewsClient, HackerNewsComment, HackerNewsFetchError, HackerNewsPost, clean_html
from database import Analysis, list_runs, load_run, save_run
from evaluate import metrics
from monitor import POPULAR, RECENT, SPECIFIC, collect
from presentation import export_csv, filter_rows, top_phrases
from sentiment_analyzer import LINEAR_ID, SentimentAnalyzer, SentimentResult, select_result


def example(text="Great fix!", confidence=0.8):
    post = HackerNewsPost(1, "Topic", 3, "url", 1)
    comment = HackerNewsComment(2, 1, 1, "a", text, 12, "link")
    result = SentimentResult("pozytywny", confidence, LINEAR_ID)
    return Analysis(post, [comment], [result])


class StorageTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "db.sqlite"

    def test_history_preserves_original_content_and_prediction(self):
        first = save_run([example()], POPULAR, self.path)
        second = save_run([example("Edited", 0.6)], POPULAR, self.path)
        self.assertEqual([r.id for r in list_runs(self.path)], [second, first])
        self.assertEqual(load_run(first, self.path)[0]["opinia"], "Great fix!")
        self.assertEqual(load_run(first, self.path)[0]["pewność"], 0.8)
        self.assertEqual(load_run(second, self.path)[0]["opinia"], "Edited")

    def test_archive_imported_exactly_once(self):
        save_run([example()], POPULAR, self.path)
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        db.executescript("DROP TABLE observations; DROP TABLE runs; PRAGMA user_version=0;")
        for _ in range(2):
            runs = list_runs(self.path)
            self.assertEqual([(r.source, r.size) for r in runs], [("Archiwum", 1)])
            self.assertEqual(load_run(runs[0].id, self.path)[0]["opinia"], "Great fix!")

    def test_transaction_rolls_back_duplicate_and_bad_score(self):
        for invalid in ([example(), example()], [example(confidence=2)]):
            with self.assertRaises(sqlite3.IntegrityError):
                save_run(invalid, POPULAR, self.path)
            self.assertEqual(list_runs(self.path), [])

    def test_missing_result_rejected(self):
        batch = example()
        batch.results.clear()
        with self.assertRaises(ValueError):
            save_run([batch], POPULAR, self.path)

    def test_offline_end_to_end_and_csv(self):
        batch = example(" =1+1")
        client, model = Mock(), Mock()
        client.fetch_post.return_value = batch.post
        client.fetch_comments.return_value = batch.comments
        model.analyze_many.return_value = batch.results
        run_id = collect(client, model, SPECIFIC, 1, 5, 1, self.path)
        result = load_run(run_id, self.path)
        self.assertEqual(filter_rows(result, 1, "pozytywny", "1+", 80), result)
        self.assertFalse(filter_rows(result, 1, None, "", 85))
        self.assertIn("' =1+1", export_csv(result, LINEAR_ID, "2026").decode("utf-8-sig"))
        self.assertEqual(list_runs(self.path)[0].source, "HN #1")

    def test_partial_download_never_saved(self):
        batch = example()
        client, model = Mock(), Mock()
        client.fetch_active_posts.return_value = [batch.post, batch.post]
        client.fetch_comments.side_effect = [batch.comments, HackerNewsFetchError("offline")]
        model.analyze_many.return_value = batch.results
        with self.assertRaises(HackerNewsFetchError):
            collect(client, model, RECENT, 2, 5, database_path=self.path)
        self.assertEqual(list_runs(self.path), [])
        client.fetch_active_posts.assert_called_with(limit=2, recent=True)


class NetworkTests(unittest.TestCase):
    def test_timeout_and_bad_json_are_distinguished(self):
        session = Mock()
        session.get.return_value.json.side_effect = ValueError()
        client = HackerNewsClient(session=session)
        with self.assertRaisesRegex(HackerNewsFetchError, "JSON"):
            client.fetch_active_posts()
        session.get.side_effect = requests.Timeout()
        with self.assertRaisesRegex(HackerNewsFetchError, "połączenia"):
            client.fetch_active_posts()

    def test_valid_child_survives_deleted_parent_and_cycle(self):
        client = HackerNewsClient()
        items = {
            1: {"id": 1, "type": "story", "kids": [2, 3, 3]},
            2: {"id": 2, "type": "comment", "deleted": True, "kids": [4]},
            3: {"id": 3, "type": "comment", "text": None},
            4: {"id": 4, "type": "comment", "text": "ok", "kids": [2, 4]},
        }
        with patch.object(client, "_get_item", side_effect=items.get):
            self.assertEqual([r.id for r in client.fetch_comments(1)], [4])

    def test_invalid_ids_are_rejected(self):
        with patch.object(HackerNewsClient, "_get_json", return_value=[False, "1"]):
            with self.assertRaises(HackerNewsFetchError):
                HackerNewsClient().fetch_active_posts()

    def test_html_decodes_once_and_preserves_negation(self):
        text = "<p>Not good!</p><script>hidden</script>OK &amp;lt;"
        self.assertEqual(clean_html(text), "Not good! OK &lt;")


class ModelTests(unittest.TestCase):
    def test_binary_and_three_class_decisions(self):
        scores = {"positive": 0.15, "negative": 0.05, "neutral": 0.8}
        self.assertEqual(select_result(scores, "test", False).label, "neutralny")
        binary = select_result(scores, "test", True)
        self.assertAlmostEqual(binary.confidence, 0.75)
        self.assertEqual(binary.label, "pozytywny")

    def test_preprocessing_preserves_case_and_punctuation(self):
        self.assertEqual(prepare_text("@sam NOT good! https://ex.com"), "@user NOT good! http")

    def test_deduplication_across_splits(self):
        self.assertEqual(unique_rows([("AA", "negative"), ("B", "positive"), ("b", "positive")], {"aa"}),
                         [("B", "positive")])

    def test_bigrams_do_not_cross_boundaries(self):
        self.assertEqual(top_phrases(["Good fix. New", "Code"], 2), [("good fix", 1)])

    def test_metrics_matrix_orientation(self):
        report = metrics(["a", "b", "b"], ["a", "a", "b"])
        self.assertEqual(report["matrix"], [[1, 0], [1, 1]])
        self.assertAlmostEqual(report["macro_f1"], 2 / 3, places=4)

    @patch("sentiment_analyzer.training_rows", return_value=[
        ("excellent product", "positive"), ("bad product", "negative"), ("today", "neutral")
    ])
    def test_linear_training_inference_and_validation(self, _):
        model = SentimentAnalyzer(LINEAR_ID)
        self.assertEqual(model.analyze("excellent").label, "pozytywny")
        self.assertEqual(model.analyze("bad").label, "negatywny")
        self.assertEqual(model.analyze_many([]), [])
        with self.assertRaises(ValueError):
            model.analyze("  ")
