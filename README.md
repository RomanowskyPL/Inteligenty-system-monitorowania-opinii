# Inteligentny system monitorowania opinii na Steam

Aplikacja pobiera anglojęzyczne recenzje gry i porównuje wydźwięk tekstu z decyzją gracza o poleceniu gry. Użytkownik wybiera grę i 50 lub 100 recenzji. Aplikacja działa lokalnie na CPU, bez konta i klucza API.

[Raport](output/pdf/Monitor-Steam.pdf) · [Pokaz i obrona](docs/obrona.md) · [Wyniki testu](results/steam-metrics.json) · [Osiem pomiarów](results/steam-live.json) · [Baza danych](DB_SCHEMA.md) · [API](API_MAP.md)

## Uruchomienie w VS Code

W terminalu PowerShell w katalogu projektu, na komputerze z zainstalowanymi bibliotekami, wystarczy jedno polecenie.

```powershell
python -m streamlit run app.py
```

Otwórz adres z terminala, zwykle [localhost:8501](http://localhost:8501). Wybierz **Cyberpunk 2077**, **Wiedźmin 3**, **GTA V Enhanced** lub **Counter-Strike 2**. Ustaw wielkość próby i kliknij **Uruchom analizę**. Domyślna próba obejmuje 100 recenzji.

Na nowym komputerze z Pythonem 3.12 utwórz środowisko i zainstaluj biblioteki.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-steam.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Wagi są dołączone w `models/steam-v1.npz`. Pobieranie recenzji wymaga internetu. Aplikacja zapisuje każdy kompletny pomiar w `data/steam.db` i odtwarza ostatni wynik dla danej gry, liczby recenzji i wersji modelu. Po pierwszej instalacji historia jest pusta. Komunikat o błędzie oraz nagłówek „Ostatni wynik” oznaczają, że widzisz poprzedni zapis.

## Jak odczytać wynik

- **Ocena modelu** pokazuje podział na recenzje pozytywne i negatywne na podstawie samego tekstu.
- **Rekomendacje graczy** pokazują głosy autorów tych samych recenzji. Nie jest to globalna ocena gry na Steam.
- **Zgodność** to odsetek par, w których model i gracz wybrali tę samą klasę. Porównujemy każdą recenzję oddzielnie. Identyczny łączny odsetek ocen pozytywnych nie gwarantuje identycznych decyzji.
- **Zobacz recenzje i oceny** rozwija pełne teksty wraz z obiema decyzjami. Rekomendacja może uwzględniać cenę lub inne czynniki, które w tekście nie są widoczne.

## Dane i model

[Steam GetAppReviews](https://partner.steamgames.com/doc/webapi/IUserReviewsService) zwraca do 100 recenzji na stronę. Program korzysta z kolejności od najnowszych i domyślnych filtrów zakupów oraz aktywności niezwiązanej z grą. Po odrzuceniu pustych wpisów, wpisów bez liter A–Z, niekompletnych rekordów i powtórek program dobiera następne strony. W szczególności sprawdza identyfikator oraz treść po usunięciu HTML i znaczników BBCode, normalizacji odstępów i pominięciu wielkości liter. Język pochodzi z oznaczenia Steam. Jeśli nie uda się zebrać pełnej próby, aplikacja nie zapisuje fragmentu. Steam może buforować odpowiedzi do 10 minut.

Do treningu pobrano po 500 pozytywnych i 500 negatywnych recenzji z każdej gry z 2025 r. Do testu pobrano po 100 recenzji każdej klasy na grę z pierwszej połowy 2026 r. W obrębie każdego przedziału wybrano najnowsze kwalifikujące się recenzje. Pominięto wpisy aktualizowane po końcu danego okresu oraz powtarzające się identyfikatory i teksty, także między częściami zbioru. Klasy dobrano celowo, więc ten podział nie przedstawia naturalnej częstości poleceń.

| Część | Pobrane | Po usunięciu powtórzeń | Poleca | Nie poleca |
| --- | ---: | ---: | ---: | ---: |
| Trening | 4000 | 3830 | 1869 | 1961 |
| Test | 800 | 714 | 330 | 384 |

Tekst przechodzi normalizację adresów URL i wzmianek. `HashingVectorizer` tworzy dwie przestrzenie po 262 144 cechy dla słów i par słów oraz fragmentów wyrazów o długości 3–5 znaków. Wagi TF-IDF z logarytmiczną częstością i regresja logistyczna z C = 5 oraz zbalansowanymi wagami klas są dopasowywane tylko na treningu. Wartość `voted_up` stanowi etykietę. Podczas klasyfikacji model otrzymuje wyłącznie tekst. Plik NPZ przechowuje wektor IDF, współczynniki i wyraz wolny bez surowych recenzji.

### Porównanie na tych samych 714 recenzjach

| Metoda | Zgodne decyzje | Zgodność | Macro-F1 |
| --- | ---: | ---: | ---: |
| Zawsze „poleca” | 330 | 46,22% | 0,3161 |
| Poprzedni TF-IDF uczony na Senti4SD | 460 | 64,43% | 0,6283 |
| TF-IDF uczony na Steam | 602 | 84,31% | 0,8429 |

Macierz pomyłek dla modelu Steam ma wiersze odpowiadające głosom graczy.

| Gracz | Model negatywny | Model pozytywny |
| --- | ---: | ---: |
| Nie poleca | 314 | 70 |
| Poleca | 42 | 288 |

### Badanie bieżących opinii z 13 grudnia 2026 r.

| Gra | N | Model pozytywny | Gracz poleca | Zgodność |
| --- | ---: | ---: | ---: | ---: |
| Cyberpunk 2077 | 50 | 44 | 47 | 94% |
| Cyberpunk 2077 | 100 | 90 | 96 | 92% |
| Wiedźmin 3 | 50 | 35 | 41 | 88% |
| Wiedźmin 3 | 100 | 70 | 84 | 84% |
| GTA V Enhanced | 50 | 37 | 42 | 86% |
| GTA V Enhanced | 100 | 79 | 88 | 87% |
| Counter-Strike 2 | 50 | 38 | 45 | 82% |
| Counter-Strike 2 | 100 | 71 | 81 | 78% |

Próby po 50 i 100 były pobierane osobno i miały od 48 do 50 wspólnych identyfikatorów w obrębie gry. Zawierają typowe krótkie teksty spotykane także w treningu. Służą do obserwacji bieżących opinii. Jakość klasyfikacji oceniamy na oddzielnym teście historycznym. Przy silnej przewadze poleceń nawet stała odpowiedź „poleca” może uzyskać wyższą zgodność niż model, np. 96% zamiast 92% dla stu recenzji Cyberpunka. Model może mylić sarkazm, teksty mieszane i wpisy zależne od kontekstu.

## Testy i odtworzenie eksperymentu

```powershell
python -m unittest discover -s tests -v
python train_steam.py
```

Pierwsze polecenie uruchamia testy bez sieci. Drugie jest opcjonalne i zastępuje lokalne wagi oraz raport metryk po treningu. Pobiera dane do `data/steam_corpus/` i plik Senti4SD do porównania z wcześniejszym klasyfikatorem. Dane publiczne mogą zmienić się po edycjach i usunięciach. Powtórzenie z tymi samymi lokalnymi plikami pozwala zachować próbę. Do uruchomienia strony wystarcza dołączony model.

## Dodatkowy wariant

[Panel Hacker News](docs/hacker-news.md) pozostaje w `advanced.py` z oddzielną bazą i raportem. Wymaga pełnego `requirements.txt`. Nie jest potrzebny do pokazu wersji Steam.
