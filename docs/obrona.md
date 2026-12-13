# Pokaz projektu Steam w trzy minuty

### 1. Od pytania do danych

„Czy po przeczytaniu samego tekstu da się przewidzieć, czy autor poleci grę? Użytkownik wybiera grę i rozmiar próby. Program pobiera najnowsze anglojęzyczne recenzje z publicznego API Steam.”

Wybierz Cyberpunk 2077 i 50 recenzji. Kliknij **Uruchom analizę**. Wyjaśnij, że po usunięciu duplikatów program dobiera kolejne recenzje. Podczas pokazu wartości mogą być inne niż w raporcie.

### 2. Jak czytać wynik

Pokaż oba paski. Górny przedstawia decyzje modelu, dolny głosy graczy. Rozwiń recenzje i znajdź rozbieżność. Autor może pochwalić grafikę i fabułę, ale odradzić zakup z powodu błędów. Zmień rozmiar na 100 i ponownie uruchom analizę. Obie próby mogą zawierać te same wpisy.

### 3. Jak sprawdzono model

„Model zna wyłącznie tekst. Zbieram pojedyncze słowa, pary słów i fragmenty wyrazów. TF-IDF ogranicza znaczenie cech powtarzających się w wielu recenzjach. Regresja logistyczna uczy się związku cech z decyzjami graczy. Na 714 oddzielnych recenzjach nowszych niż trening uzyskałem 602 zgodne decyzje. Poprzedni model na tych samych tekstach miał 460 trafień.”

Otwórz [raport](../output/pdf/Monitor-Steam.pdf) na stronie 2. Wskaż 70 opinii ocenionych jako pozytywne mimo braku polecenia i 42 pomyłki w przeciwnym kierunku.

### Pytania prowadzącego

**Skąd wiadomo, że model nie kopiuje odpowiedzi?** W `steam_monitor.py` funkcja `analyze` przekazuje do `predict` tylko listę tekstów. Osobny test sprawdza ten warunek.

**Dlaczego 84,31%, skoro w aplikacji widzę inny wynik?** Test historyczny obejmuje różne gry i celowo dobrane obie klasy. Na żywo analizujemy najnowsze opinie jednej gry bez selekcji według głosu. Przy 96 poleceniach na 100 stała odpowiedź „poleca” daje 96% zgodności i nie wykrywa żadnej opinii negatywnej. Dlatego podajemy też macro-F1, czyli średnią wyników F1 obu klas.

**Czy 100 recenzji jest reprezentatywne?** To próbka najnowszych recenzji po filtracji. Wynik może zależeć od aktualizacji gry lub promocji. Nie opisuje wszystkich graczy.

**Co jest ograniczeniem?** Oznaczenie języka pochodzi ze Steam. Model binarny musi wskazać jedną klasę nawet przy tekście neutralnym. Rekomendacja gracza jest praktycznym przybliżeniem wydźwięku wypowiedzi.
