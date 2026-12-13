# Dodatkowy panel Hacker News

[Raport Hacker News](../output/pdf/Monitor-opinii.pdf) · [Scenariusz](obrona-hn.md) · [Metryki](../results/metrics.json)

W katalogu projektu po instalacji pełnych zależności z requirements.txt uruchom panel.

```powershell
.\.venv\Scripts\python.exe -m streamlit run advanced.py --server.port=8508
```

Otwórz [panel zaawansowany](http://127.0.0.1:8508). W wąskim oknie ustawienia pomiaru odsłania strzałka w lewym górnym rogu.

1. Wybierz **Popularne**, **Najnowsze** lub **Numer dyskusji**. W ostatnim trybie skopiuj liczbę po `item?id=` z adresu dyskusji HN.
2. Ustaw maksymalną liczbę komentarzy. Zacznij od trzech dyskusji po 12 wypowiedzi i modelu TF-IDF. Kliknij **Pobierz i analizuj**.
3. Filtruj według dyskusji, klasy, treści i progu pewności. Udziały dotyczą widocznego podzbioru. Wybierz wiersz, aby przeczytać cały tekst lub przejść do oryginału. Przycisk **Pobierz CSV** eksportuje pełne teksty i metadane widocznych wierszy w UTF-8 z separatorem średnikowym.
4. Wybierz RoBERTę i powtórz pomiar. W zakładce **Porównanie** sprawdź liczbę wspólnych komentarzy i przypadki różnych ocen. **Ocena modeli** pokazuje wyniki na osobnym zbiorze testowym.

Nowe pomiary wymagają internetu. Pierwsze użycie TF-IDF pobiera plik treningowy do `data/senti4sd` i dopasowuje klasyfikator lokalnie. Przy pierwszym użyciu RoBERTy biblioteka Transformers pobiera wagi (ok. 500 MB) do pamięci podręcznej Hugging Face. Modele pozostają w pamięci procesu Streamlit. Historia w `data/opinions.db` i zapisane metryki działają bez sieci. Po świeżym sklonowaniu historia jest pusta. Stare wyniki poprzedniej wersji trafiają do archiwum.

## Wymagania projektu

| Wymaganie | Realizacja |
| --- | --- |
| Teksty do predykcji z internetu | [Hacker News API](https://github.com/HackerNews/API), identyfikatory źródłowe, odnośnik do każdego komentarza |
| Klasyfikacja pozytywna i negatywna | Własny model TF-IDF z regresją logistyczną trenowany w Pythonie, opcjonalny drugi model z klasą neutralną |
| Graficzny interfejs | Streamlit, wykresy Altair, filtry, pełna treść opinii, porównanie historii i eksport CSV |
| Zgodność charakteru danych | Angielskie wypowiedzi użytkowników w dyskusjach technicznych na Stack Overflow i Hacker News. Jednostką jest pojedynczy tekst. Różnice między serwisami ograniczają możliwość przenoszenia wyniku testu. |

## Zbieranie i przygotowanie tekstu

Klient skanuje maksymalnie 50 wpisów listy w poszukiwaniu aktywnych dyskusji. Przechodzi odpowiedzi wszerz w kolejności API, z limitem odwiedzonych węzłów równym większej z liczb 50 i pięciokrotności limitu komentarzy. Próbka preferuje wypowiedzi z wyższych poziomów drzewa. Brak aktywności może dać mniej komentarzy od żądanej liczby.

Parser HTML dekoduje encje i porządkuje odstępy. Model dostaje ujednolicone adresy URL i wzmianki. Zachowujemy negacje. TF-IDF normalizuje wielkość liter i wykorzystuje także znaki wykrzyknika, pytajnika i wybrane emotikony. RoBERTa zachowuje wielkość liter i obcina tekst do 512 tokenów ze znacznikami specjalnymi. Dodatkowe zestawienie słów i bigramów pomija angielskie wyrazy funkcyjne. Nie zmienia ono wejścia klasyfikatorów.

Program omija martwe, puste lub usunięte komentarze. Stosuje limity czasu i ponawia wybrane błędy HTTP. Wszystkie dyskusje pomiaru zapisuje w jednej transakcji po zakończeniu klasyfikacji. W razie błędu poprzednie wyniki pozostają dostępne. Treści i nazwy autorów są przechowywane lokalnie. Przed udostępnieniem CSV sprawdź jego zawartość.

## Trening i weryfikacja

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe evaluate.py
```

Testy korzystają z lokalnych danych testowych i atrap API. Drugie polecenie pobiera brakujące pliki, trenuje model liniowy, wykonuje rzeczywistą inferencję RoBERTy i odtwarza `results/metrics.json`. Obliczenia na CPU mogą potrwać kilka minut. Po zakończeniu odśwież panel.

Wykorzystano podział autorów [Senti4SD](https://github.com/collab-uniba/Senti4SD/tree/8a3467e9e8dbaa0af9343862aadc83a56a4668bc/Senti4SD_GoldStandard_and_DSM/Senti4SD_Train_Test_Partitions). Pliki mają stałą rewizję i sumy SHA-256. Po normalizacji tekstu porównujemy go bez rozróżniania wielkości liter, zachowujemy pierwsze wystąpienie i usuwamy z testu teksty znane z treningu. Reguła nie wykrywa parafraz.

| Część | Odczytane | Unikalne | Pozytywne | Negatywne | Neutralne |
| --- | ---: | ---: | ---: | ---: | ---: |
| Trening | 3 097 | 3 025 | 1 039 | 828 | 1 158 |
| Test | 1 326 | 1 279 | 441 | 347 | 491 |

Model binarny uczy się na 1 867 przykładach. Używa unigramów i bigramów słownych oraz znakowych n-gramów o długości 3–5 w granicach słowa. Dla cech znakowych minimalna częstość dokumentowa wynosi 2. Obie macierze korzystają z logarytmicznej częstości TF. Regresja logistyczna używa zbalansowanych wag klas i C = 5. Ekstraktory uczą się wyłącznie na treningu.

| Zadanie i metoda | N | Trafność | Macro-F1 |
| --- | ---: | ---: | ---: |
| Dwie klasy, klasa większościowa | 788 | 55,96% | 0,3588 |
| Dwie klasy, TF-IDF + regresja logistyczna | 788 | 94,16% | 0,9410 |
| Dwie klasy, RoBERTa | 788 | 93,78% | 0,9373 |
| Trzy klasy, klasa większościowa | 1 279 | 38,39% | 0,1849 |
| Trzy klasy, RoBERTa | 1 279 | 77,64% | 0,7797 |

W teście binarnym pominięto neutralne etykiety referencyjne i porównano dwa skrajne wyniki RoBERTy. W panelu RoBERTa zawsze wybiera spośród trzech klas. Metoda bazowa przewiduje najczęstszą klasę treningową odpowiedniego zadania. Wiersze macierzy pomyłek są klasami referencyjnymi, kolumny predykcjami. Kolejność odpowiada kluczom `classes` w JSON.

## Interpretacja i ograniczenia

- Trafność dotyczy Senti4SD. Wyniki na Hacker News ilustrują działanie aplikacji. [Próba z 13.12.2026](../results/hn-sample.json) zawiera identyfikatory i decyzje obu modeli dla tych samych 36 tekstów, bez treści i pseudonimów. Powtórne pobranie może dać inny ranking, zmienione teksty lub braki.
- TF-IDF wymusza wybór jednej z dwóch klas. W dyskusjach informacyjnych przydatna jest RoBERTa. Oba modele mogą mylić sarkazm, cytaty i wypowiedzi wymagające kontekstu. Brak automatycznej detekcji języka.
- Pewność to wynik przewidywanej klasy. Nie przeprowadzono kalibracji. Podniesienie progu zmienia badaną próbę. Każdy komentarz ma taką samą wagę, jeden autor może napisać wiele komentarzy.
- Model ocenia wydźwięk tekstu. Wynik nie określa stosunku do konkretnej firmy ani opinii całej populacji.

## Źródła i odtwarzalność

- Calefato, Lanubile, Maiorano i Novielli (2018), [Sentiment Polarity Detection for Software Development](https://doi.org/10.1007/s10664-017-9546-9). Wykorzystano ich dane, a klasyfikator liniowy zaimplementowano w tym projekcie.
- Cardiff NLP, [Twitter-RoBERTa for Sentiment Analysis](https://huggingface.co/cardiffnlp/twitter-roberta-base-sentiment-latest), rewizja `3216a57f2a0d9c45a2e6c20157c20c49fb4bf9c7`, CC BY 4.0. Gotowe wagi bez dodatkowego treningu.
- Środowisko pomiaru obejmowało Python 3.12, scikit-learn 1.9.1, Transformers 4.57.6, PyTorch 2.14.1, Streamlit 1.66.1, Altair 6.3.0 i pandas 3.1.0.
