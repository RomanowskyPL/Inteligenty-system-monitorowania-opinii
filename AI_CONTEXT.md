# AI Context

## Cel

Aplikacja analizuje wydźwięk recenzji ze Steam. Osobny panel obsługuje Hacker News.
Pierwsza wersja projektu prezentuje pełny przepływ: pobranie opinii z Internetu,
przygotowanie tekstu, klasyfikację sentymentu i wizualizację wyników.

## Aktualny zakres

- Główny widok `app.py` pobiera 50 lub 100 anglojęzycznych recenzji wybranej gry z publicznego API Steam.
- Własny model Steam uczy się na starszych recenzjach. Rekomendacja gracza służy wyłącznie do treningu i oceny, nigdy jako cecha wejściowa.
- Panel Hacker News korzysta z publicznego API Firebase.
- Opcjonalny panel `advanced.py` udostępnia wybór modelu, historię, wykresy Altair i eksport CSV.
- Magazyn danych: SQLite z historią pomiarów.
- Klasyfikacja: binarny TF-IDF z regresją logistyczną i trójklasowa RoBERTa.

## Zasady implementacji

- Kod sieciowy musi mieć timeouty i czytelne wyjątki.
- Puste, usunięte i oznaczone jako martwe komentarze są pomijane.
- Surowy HTML komentarza nie trafia do warstwy analizy; najpierw jest zamieniany na tekst.
- Sekrety pozostają w `.env` i nie są zapisywane w repozytorium.

## Weryfikacja

1. Testy offline uruchamia polecenie `python -m unittest discover -s tests`.
2. Skrypt `python train_steam.py` trenuje model Steam i odtwarza metryki na wydzielonej próbie historycznej. Aplikacja używa gotowych wag `models/steam-v1.npz`. Metryki z testu i wyniki na żywo są osobno w `results/steam-metrics.json` i `results/steam-live.json`.
3. Skrypt `python evaluate.py` odtwarza metryki Senti4SD. Wyniki dotyczą Stack Overflow.
4. Próbę z Hacker News opisuje `results/hn-sample.json`. Nie zawiera etykiet referencyjnych.
5. Relacje bazy i zasady integracji opisują `DB_SCHEMA.md` oraz `API_MAP.md`.
