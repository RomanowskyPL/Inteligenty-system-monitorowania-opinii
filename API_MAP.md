# Przepływ danych

## Steam

* [GetAppReviews](https://partner.steamgames.com/doc/webapi/IUserReviewsService) działa bez klucza. GET https://api.steampowered.com/IUserReviewsService/GetAppReviews/v1/ przyjmuje parametr input_json z appid, languages, filter=1 (od najnowszych), num_per_page i opcjonalnym cursor.
* Obsługiwane appid to 1091500 (Cyberpunk 2077), 292030 (Wiedźmin 3), 3240220 (GTA V Enhanced) i 730 (Counter-Strike 2).
* response.reviews zawiera recommendationid, review, language, voted_up, timestamp_created oraz timestamp_updated. response.cursor umożliwia uzupełnienie próbki. Model otrzymuje tylko tekst. Trening ogranicza daty i korzysta z review_type 1 lub 2. Analiza bieżąca nie filtruje według oceny.
* Widok app.py odczytuje ostatni zapis dla gry, liczebności i wersji modelu z osobnej bazy Steam.

## Hacker News

* HackerNewsClient czyta [publiczne API HN](https://github.com/HackerNews/API) przez HTTPS z limitem czasu. Listy topstories.json i newstories.json zawierają identyfikatory. item/{id}.json zwraca wpis lub komentarz. Pole kids wskazuje odpowiedzi. Pole descendants obejmuje całe drzewo.
* Wybór pojedynczej dyskusji przyjmuje wyłącznie dodatni identyfikator HN. Aplikacja buduje adresy ze stałego prefiksu. Nie pobiera stron podlinkowanych przez użytkowników.
* Dla każdego HackerNewsComment powstaje jeden SentimentResult w tej samej kolejności. Treść analizowana lokalnie. Dane treningowe Senti4SD pobierane osobno z ustalonej wersji repozytorium i sprawdzane przez SHA-256.
* Zapis SQLite odbywa się przez database.py, z parametrami SQL i transakcją. Panel advanced.py pozwala wybrać pomiar, filtrować lokalnie i eksportować aktualny wybór.
* Brak publicznych operacji zapisu, kont, tokenów i serwera Supabase.
