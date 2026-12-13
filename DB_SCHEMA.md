# Steam • data/steam.db

| Tabela | Klucz | Zawartość |
| --- | --- | --- |
| steam_runs | id | app_id, sample_size (50 lub 100), model_id, saved_at (UTC) |
| steam_reviews | (run_id → steam_runs.id, review_id) | position, text, created_at, recommended, positive |

Identyfikator recenzji Steam to uint64 zapisany jako tekst. Pomiar i jego recenzje są zapisywane atomowo. Pole recommended opisuje rekomendację gracza, a positive decyzję modelu. Historia nie zawiera identyfikatorów kont.

# Hacker News • data/opinions.db

Schemat bazowy pochodzi z database.py. Włączenie kluczy obcych jest wymagane dla każdego połączenia.

| Tabela | Klucz | Zawartość |
| --- | --- | --- |
| posts | id | title, score, url, comment_count, fetched_at |
| comments | id | post_id → posts.id, parent_id z HN, author, text, created_at (Unix), url |
| sentiment_results | comment_id → comments.id | label, confidence (0–1), model_id, analyzed_at (UTC) |

Powyższe tabele przechowują ostatnią znaną wersję każdego rekordu.
Odczyt historii wymaga dodatkowych tabel, bo ponowne pobranie może zmienić treść i wynik.

| Rozszerzenie | Klucz | Zawartość |
| --- | --- | --- |
| runs | id | started_at (UTC), source, model_id |
| observations | (run_id → runs.id, comment_id → comments.id) | post_id → posts.id, title, author, text, created_at, url, label, confidence |

Jeden pomiar obejmuje wszystkie zebrane dyskusje w jednej transakcji. Poprzednie dane trafiają jednorazowo do archiwum według modelu, bez rekonstruowania nieznanych granic pomiarów.
