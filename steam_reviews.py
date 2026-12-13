import json
import re
from dataclasses import dataclass

import requests

from data_fetcher import clean_html

API = "https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/"
GAMES = {
    1091500: "Cyberpunk 2077",
    292030: "Wiedźmin 3",
    3240220: "GTA V Enhanced",
    730: "Counter-Strike 2",
}
SIZES = (50, 100)


class SteamError(RuntimeError):
    pass


@dataclass(frozen=True)
class Review:
    id: str
    text: str
    created_at: int
    recommended: bool


def parse_review(item: dict) -> Review | None:
    if item.get("language") != "english" or not isinstance(item.get("review"), str):
        return None
    text = clean_html(re.sub(r"\[/?[a-zA-Z0-9*]+(?:=[^\]]*)?\]", " ", item["review"]))
    if not re.search("[a-zA-Z]", text):
        return None
    rid = str(item.get("recommendationid", ""))
    vote = item.get("voted_up")
    created = item.get("timestamp_created")
    if not rid.isdecimal() or type(vote) is not bool or type(created) is not int:
        return None
    return Review(rid, text, created, vote)


def page(session: requests.Session, params: dict) -> dict:
    try:
        response = session.get(API, params={"input_json": json.dumps(params, separators=(",", ":"))},
                               timeout=(5, 20))
        if response.status_code == 429:
            raise SteamError("Steam ograniczył liczbę zapytań. Spróbuj ponownie za kilka minut.")
        response.raise_for_status()
    except requests.RequestException as exc:
        raise SteamError("Nie udało się połączyć ze Steam. Sprawdź połączenie i spróbuj ponownie.") from exc
    try:
        data = response.json()["response"]
        if not isinstance(data.get("reviews", []), list):
            raise ValueError
        return data
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise SteamError("Steam zwrócił nieprawidłową odpowiedź.") from exc


def fetch_reviews(session: requests.Session, app_id: int, size: int, *,
                  period: tuple[int, int] | None = None, vote: bool | None = None) -> list[Review]:
    if app_id not in GAMES or size <= 0 or (period is None and (size not in SIZES or vote is not None)):
        raise ValueError("Nieprawidłowa gra lub liczba recenzji.")
    params = dict(appid=app_id, filter=1, languages=["english"], num_per_page=min(size, 100))
    if period:
        params.update(date_range_start=period[0], date_range_end=period[1])
    if vote is not None:
        params["review_type"] = 1 if vote else 2
    reviews = []
    ids, texts, cursors = set(), set(), set()
    for _ in range(size // 100 + 5):
        data = page(session, params)
        items = data.get("reviews", [])
        for item in items:
            if not isinstance(item, dict):
                continue
            review = parse_review(item)
            if review is None or review.id in ids or review.text.casefold() in texts:
                continue
            if vote is not None and review.recommended != vote:
                continue
            if period:
                updated = item.get("timestamp_updated", review.created_at)
                if not period[0] <= review.created_at <= period[1] or type(updated) is not int or updated > period[1]:
                    continue
            ids.add(review.id)
            texts.add(review.text.casefold())
            reviews.append(review)
            if len(reviews) == size:
                return reviews
        cursor = data.get("cursor")
        if not items or not isinstance(cursor, str) or not cursor or cursor in cursors:
            break
        params["cursor"] = cursor
        cursors.add(cursor)
    raise SteamError(f"Znaleziono tylko {len(reviews)} z {size} różnych recenzji. Spróbuj ponownie później.")
