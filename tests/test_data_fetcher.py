import unittest
from typing import Any

from data_fetcher import HackerNewsClient, clean_html


class FakeResponse:
    def __init__(self, payload: Any) -> None:
        self.payload = payload

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self.payload


class FakeSession:
    def __init__(self, payloads: dict[str, Any]) -> None:
        self.payloads = payloads

    def get(self, url: str, timeout: float) -> FakeResponse:
        path = url.removeprefix("https://hacker-news.firebaseio.com/v0/")
        return FakeResponse(self.payloads[path])


class HackerNewsClientTests(unittest.TestCase):
    def test_clean_html_removes_tags_and_normalizes_spaces(self) -> None:
        self.assertEqual(clean_html("Pierwsza<p>druga &amp; trzecia</p>"), "Pierwsza druga & trzecia")

    def test_fetch_comments_skips_deleted_and_collects_nested_comments(self) -> None:
        payloads = {
            "item/1.json": {"id": 1, "type": "story", "kids": [2, 3]},
            "item/2.json": {"id": 2, "type": "comment", "parent": 1, "by": "ola", "text": "<p>Dobry produkt</p>", "time": 10, "kids": [4]},
            "item/3.json": {"id": 3, "type": "comment", "deleted": True},
            "item/4.json": {"id": 4, "type": "comment", "parent": 2, "by": "jan", "text": "Zgadzam się", "time": 11},
        }
        client = HackerNewsClient(session=FakeSession(payloads))

        comments = client.fetch_comments(post_id=1, limit=10)

        self.assertEqual([comment.id for comment in comments], [2, 4])
        self.assertEqual(comments[0].text, "Dobry produkt")

    def test_fetch_active_posts_uses_popular_stories_with_comments(self) -> None:
        payloads = {
            "topstories.json": [1, 2],
            "item/1.json": {"id": 1, "type": "story", "title": "Bez komentarzy"},
            "item/2.json": {"id": 2, "type": "story", "title": "Dyskusja", "score": 7, "kids": [3]},
        }
        client = HackerNewsClient(session=FakeSession(payloads))

        posts = client.fetch_active_posts(limit=1)

        self.assertEqual([post.id for post in posts], [2])
        self.assertEqual(posts[0].comment_count, 1)


if __name__ == "__main__":
    unittest.main()
