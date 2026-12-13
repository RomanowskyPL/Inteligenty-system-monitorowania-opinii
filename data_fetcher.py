from __future__ import annotations

from collections import deque
from dataclasses import asdict, dataclass
from html.parser import HTMLParser

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API_URL = "https://hacker-news.firebaseio.com/v0"
DISCUSSION_URL = "https://news.ycombinator.com/item?id={item_id}"


class HackerNewsFetchError(RuntimeError):
    """Błąd połączenia z API lub niespójne dane."""


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []
        self.hidden = False

    def handle_data(self, data: str) -> None:
        if not self.hidden:
            self.parts.append(data)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self.hidden = True
        if tag in {"p", "br", "pre", "div", "li"}:
            self.parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self.hidden = False
        if tag in {"p", "pre", "div", "li"}:
            self.parts.append(" ")


def clean_html(value: str) -> str:
    parser = TextExtractor()
    parser.feed(value)
    parser.close()
    return " ".join("".join(parser.parts).split())


@dataclass(frozen=True)
class HackerNewsPost:
    id: int
    title: str
    score: int
    url: str
    comment_count: int


@dataclass(frozen=True)
class HackerNewsComment:
    id: int
    post_id: int
    parent_id: int
    author: str
    text: str
    created_at: int
    url: str


def ids(value: object) -> list[int]:
    if not isinstance(value, list) or not all(type(i) is int and i > 0 for i in value):
        raise HackerNewsFetchError("Nieprawidłowa lista identyfikatorów w API Hacker News.")
    return value


def number(value: object) -> int:
    if type(value) is not int:
        raise HackerNewsFetchError("Nieprawidłowe pole liczbowe w API Hacker News.")
    return value


class HackerNewsClient:
    def __init__(self, timeout_seconds: float = 10.0, session: requests.Session | None = None) -> None:
        self.timeout_seconds = timeout_seconds
        self.session = session or requests.Session()
        if session is None:
            retry = Retry(total=2, backoff_factor=0.3, status_forcelist=(500, 502, 503, 504),
                          respect_retry_after_header=False)
            self.session.mount("https://", HTTPAdapter(max_retries=retry))
        self._stories: dict[int, dict] = {}

    def fetch_recent_posts(self, limit: int = 10) -> list[HackerNewsPost]:
        return self._fetch_posts("newstories.json", limit, limit, False)

    def fetch_active_posts(self, limit: int = 3, scan_limit: int = 50, recent: bool = False) -> list[HackerNewsPost]:
        path = "newstories.json" if recent else "topstories.json"
        return self._fetch_posts(path, limit, scan_limit, True)

    def _fetch_posts(self, path: str, limit: int, scan_limit: int, active: bool) -> list[HackerNewsPost]:
        if limit < 1 or scan_limit < limit:
            raise ValueError("Nieprawidłowy limit dyskusji.")
        posts = []
        for story_id in dict.fromkeys(ids(self._get_json(path))[:scan_limit]):
            item = self._get_item(story_id)
            if not self._visible_story(item) or (active and not item.get("kids")):
                continue
            posts.append(self._post(item))
            if len(posts) == limit:
                break
        return posts

    @staticmethod
    def _visible_story(item: dict | None) -> bool:
        return bool(item and item.get("type") == "story" and not item.get("dead") and not item.get("deleted"))

    def _post(self, item: dict) -> HackerNewsPost:
        story_id = item["id"]
        children = ids(item.get("kids", []))
        self._stories[story_id] = item
        return HackerNewsPost(
            story_id, str(item.get("title") or f"HN #{story_id}"), number(item.get("score", 0)),
            str(item.get("url") or DISCUSSION_URL.format(item_id=story_id)),
            number(item.get("descendants", len(children))),
        )

    def fetch_post(self, post_id: int) -> HackerNewsPost:
        item = self._get_item(post_id)
        if not self._visible_story(item):
            raise HackerNewsFetchError(f"Nie znaleziono publicznej dyskusji o numerze {post_id}.")
        return self._post(item)

    def fetch_comments(self, post_id: int, limit: int = 50) -> list[HackerNewsComment]:
        if limit < 1:
            raise ValueError("Limit musi być dodatni.")
        if post_id not in self._stories:
            self.fetch_post(post_id)
        story = self._stories.pop(post_id)
        pending = deque(ids(story.get("kids", [])))
        seen = {post_id}
        comments = []
        while pending and len(comments) < limit and len(seen) <= max(50, 5 * limit):
            item_id = pending.popleft()
            if item_id in seen:
                continue
            seen.add(item_id)
            item = self._get_item(item_id)
            if not item or item.get("type") != "comment":
                continue
            pending.extend(ids(item.get("kids", [])))
            if item.get("dead") or item.get("deleted") or not isinstance(item.get("text"), str):
                continue
            text = clean_html(item["text"])
            if text:
                comments.append(HackerNewsComment(
                    item_id, post_id, number(item.get("parent", post_id)), str(item.get("by") or "[usunięty]"),
                    text, number(item.get("time", 0)), DISCUSSION_URL.format(item_id=item_id),
                ))
        return comments

    def _get_item(self, item_id: int) -> dict | None:
        if number(item_id) <= 0:
            raise ValueError("Identyfikator musi być dodatni.")
        item = self._get_json(f"item/{item_id}.json")
        if item is None:
            return None
        if not isinstance(item, dict) or number(item.get("id")) != item_id:
            raise HackerNewsFetchError(f"Nieprawidłowy format elementu {item_id}.")
        return item

    def _get_json(self, path: str) -> object:
        try:
            response = self.session.get(f"{API_URL}/{path}", timeout=self.timeout_seconds)
            response.raise_for_status()
        except requests.RequestException as exc:
            raise HackerNewsFetchError("Brak połączenia z Hacker News. Spróbuj ponownie lub otwórz historię.") from exc
        try:
            return response.json()
        except ValueError as exc:
            raise HackerNewsFetchError("Hacker News API zwróciło nieprawidłowy JSON.") from exc


def fetch_posts(limit: int = 10) -> list[dict[str, object]]:
    return [asdict(post) for post in HackerNewsClient().fetch_recent_posts(limit)]


if __name__ == "__main__":
    import sys

    sys.stdout.reconfigure(errors="replace")
    client = HackerNewsClient()
    for post in client.fetch_active_posts(limit=1):
        print(f"{post.title} • komentarze: {len(client.fetch_comments(post.id, limit=3))}")
