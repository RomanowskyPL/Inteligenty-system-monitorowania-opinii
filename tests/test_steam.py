import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests
from streamlit.testing.v1 import AppTest

from steam_model import SteamModel
from steam_monitor import Measurement, analyze, latest, save
from steam_reviews import GAMES, Review, SteamError, fetch_reviews, parse_review

APP_ID = 1091500
APP = Path(__file__).resolve().parents[1] / "app.py"


def item(i):
    return {"recommendationid": str(i), "language": "english", "review": f"Review {i}",
            "timestamp_created": 1000, "voted_up": i % 2 == 0}


def response(items, cursor=None):
    result = Mock(status_code=200)
    result.json.return_value = {"response": {"reviews": items, "cursor": cursor}}
    return result


class SteamApiTests(unittest.TestCase):
    def test_pagination_and_deduplication(self):
        session = Mock()
        session.get.side_effect = [
            response([item(1), item(1), item(2) | {"review": "  REVIEW 1 "},
                      item(3) | {"review": ""}, item(4) | {"language": "polish"}], "a+b"),
            response([item(i) for i in range(5, 54)]),
        ]
        rows = fetch_reviews(session, APP_ID, 50)
        self.assertEqual(len(rows), 50)
        self.assertEqual(rows[1].id, "5")
        params = json.loads(session.get.call_args.kwargs["params"]["input_json"])
        self.assertEqual(params["cursor"], "a+b")
        self.assertNotIn("review_type", params)
        self.assertEqual(params["languages"], ["english"])
        self.assertEqual(params["filter"], 1)
        self.assertEqual(params["num_per_page"], 50)
        self.assertIn("timeout", session.get.call_args.kwargs)

    def test_html_bbcode_and_malformed_votes(self):
        self.assertEqual(parse_review(item(1) | {"review": "[b]Not[/b] <b>bad!</b>"}).text, "Not bad!")
        for data in ({"review": "123 !!!"}, {"review": None}, {"voted_up": "false"},
                     {"timestamp_created": None}, {"recommendationid": "?"}):
            self.assertIsNone(parse_review(item(1) | data))

    def test_no_partial_success_or_infinite_paging(self):
        session = Mock()
        session.get.return_value = response([item(1)], "same")
        with self.assertRaisesRegex(SteamError, "1 z 100"):
            fetch_reviews(session, APP_ID, 100)
        self.assertEqual(session.get.call_count, 2)

    def test_http_and_json_errors(self):
        session = Mock()
        for code in (200, 429):
            session.get.return_value.status_code = code
            session.get.return_value.json.return_value = None
            with self.assertRaises(SteamError):
                fetch_reviews(session, APP_ID, 50)
        session.get.side_effect = requests.Timeout()
        with self.assertRaises(SteamError):
            fetch_reviews(session, APP_ID, 50)

    def test_historical_sample_excludes_late_edits_and_wrong_class(self):
        session = Mock()
        session.get.return_value = response([item(2) | {"timestamp_updated": 2001}, item(3), item(4)])
        rows = fetch_reviews(session, APP_ID, 1, period=(500, 2000), vote=True)
        self.assertEqual([r.id for r in rows], ["4"])

    def test_validation_before_network(self):
        session = Mock()
        for game, n in [(APP_ID, 51), (99, 50)]:
            with self.assertRaises(ValueError):
                fetch_reviews(session, game, n)
        session.get.assert_not_called()


class SteamTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "steam.db"
        self.reviews = [Review(str(i), f"Review {i}", 123, i % 2 == 0) for i in range(50)]

    def test_prediction_receives_text_only_and_snapshot_is_isolated(self):
        model = Mock(model_id="test")
        model.predict.return_value = [False] * 50
        with patch("steam_monitor.fetch_reviews", return_value=self.reviews):
            result = analyze(APP_ID, 50, model, self.path)
        model.predict.assert_called_once_with([r.text for r in self.reviews])
        self.assertEqual(result.matches, 25)
        self.assertEqual(latest(APP_ID, 50, "test", self.path), result)
        self.assertIsNone(latest(APP_ID, 100, "test", self.path))
        self.assertIsNone(latest(730, 50, "test", self.path))
        self.assertIsNone(latest(APP_ID, 50, "other", self.path))

    def test_atomic_save(self):
        result = Measurement(APP_ID, "2026", "test", [self.reviews[0]] * 50, [True] * 50)
        with self.assertRaises(sqlite3.IntegrityError):
            save(result, self.path)
        self.assertIsNone(latest(APP_ID, 50, "test", self.path))
        result.predictions.pop()
        with self.assertRaises(ValueError):
            save(result, self.path)

    def test_packaged_weights_and_round_trip(self):
        model = SteamModel.load()
        texts = ["Great game, I love this!", "Terrible game, complete waste of money."]
        self.assertEqual(model.predict(texts), [True, False])
        path = self.path.with_suffix(".npz")
        model.save(path)
        self.assertEqual(SteamModel.load(path).model_id, model.model_id)

    def test_page(self):
        with (
            patch("steam_monitor.latest", return_value=None) as saved,
            patch("steam_monitor.analyze") as run,
        ):
            app = AppTest.from_file(str(APP), default_timeout=30).run()
            self.assertFalse(app.exception)
            self.assertEqual(app.selectbox[0].options, list(GAMES.values()))
            self.assertEqual(app.radio[0].value, 100)
            self.assertEqual([b.label for b in app.button], ["Uruchom analizę"])
            run.assert_not_called()
            app.selectbox[0].select(730).run()
            app.radio[0].set_value(50).run()
            result = Measurement(730, "2026-12-13T10:00:00+00:00", "test", self.reviews, [True] * 50)
            run.return_value = result
            app.button[0].click().run()
            self.assertFalse(app.exception)
            self.assertEqual(run.call_args.args[:2], (730, 50))
            self.assertEqual(app.subheader[0].value, "Wynik analizy")
            self.assertIn("25 z 50", app.markdown[-1].value)
            saved.return_value = result
            run.side_effect = SteamError("Brak sieci")
            app.button[0].click().run()
            self.assertIn("Brak sieci", app.error[0].value)
            self.assertEqual(app.subheader[0].value, "Ostatni wynik")
