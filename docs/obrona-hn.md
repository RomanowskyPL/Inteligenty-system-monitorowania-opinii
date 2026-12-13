# Pokaz dodatkowego panelu Hacker News

Uruchom `python -m streamlit run advanced.py --server.port=8508`.

## 0:00–1:00 · Cel i źródło

„Chcę sprawdzić, czy w komentarzach pod konkretną wiadomością przeważają pozytywne czy negatywne wypowiedzi. Biorę publiczne komentarze z Hacker News. Każdą decyzję można prześledzić do tekstu źródłowego.”

Kliknij **Pobierz i analizuj**. Pokaż rozkład ocen i link do oryginału. Wyjaśnij różnicę między limitem próbki a liczbą wszystkich odpowiedzi.

## 1:00–2:00 · Własny model

„Uczę regresję logistyczną na 1 867 wypowiedziach technicznych po angielsku. TF-IDF nadaje większe znaczenie cechom charakterystycznym dla danego tekstu. Pary słów pozwalają odróżnić good od not good, a fragmenty słów pomagają rozpoznawać podobne formy.”

Pokaż funkcję `train_linear` w `sentiment_analyzer.py`. Dane testowe są oddzielone przed dopasowaniem słownika i wag. Wybierz dyskusję za pomocą filtra, ustaw klasę i otwórz cały komentarz.

## 2:00–3:00 · Drugi model i historia

Otwórz **Porównanie**. W przykładzie z raportu na 36 identycznych komentarzach TF-IDF wskazał 27 negatywnych, a RoBERTa 16. Spośród 11 tekstów uznanych przez RoBERTę za neutralne klasyfikator binarny przypisał 8 do negatywnych i 3 do pozytywnych. W 5 kolejnych przypadkach modele wskazały przeciwne bieguny.

„Na tej podstawie mogę wskazać teksty do sprawdzenia. Żeby ustalić trafność na Hacker News, potrzebuję niezależnego oznaczenia komentarzy.”

## 3:00–4:00 · Test na znanych etykietach

Pokaż **Ocenę modeli**. W teście binarnym porównano te same 788 tekstów. Własny model uzyskał 742 trafienia, RoBERTa 739, a przewidywanie zawsze klasy większościowej dało 441. Odczytaj z macierzy 31 pozytywnych wypowiedzi błędnie uznanych za negatywne. Przełącz na trzy klasy i wskaż, że zmieniły się zarówno zadanie, jak i liczba przykładów.

## 4:00–5:00 · Ograniczenia i pytania

**Dlaczego dwa źródła danych?** Oba zawierają angielskie wypowiedzi o technologii. Stack Overflow ma oznaczone przykłady, Hacker News dostarcza bieżące dyskusje. Wypowiedzi poradnikowe różnią się od debat o wiadomościach, dlatego wynik 94,16% odnosi się do testu na Stack Overflow.

**Co oznaczają metryki?** Trafność liczy wszystkie poprawne decyzje. Precyzja odpowiada na pytanie, ile ocen danej klasy było słusznych. Czułość mówi, jaką część rzeczywistych przykładów klasy wykryto. F1 to średnia harmoniczna precyzji i czułości. Macro-F1 uśrednia wyniki klas z równą wagą.

**Jak uniknąć wycieku danych?** Po normalizacji usuwam z testu teksty występujące w treningu. Słownik, wagi IDF oraz parametry klasyfikatora powstają wyłącznie na treningu. Zbliżone parafrazy mogą pozostać.

**Co jeśli dyskusja zmieni się w trakcie pokazu?** Każdy pomiar zachowuje swój tekst i wynik. Porównanie sprawdza jednocześnie identyfikator i treść. Nieudana próba nie nadpisuje historii.

**Co rozwinąć dalej?** Wylosować komentarze HN z wielu dni i tematów, zlecić niezależną ocenę dwóm osobom bez pokazywania predykcji, zmierzyć zgodność i rozstrzygnąć sporne przykłady. Dopiero wtedy policzyć trafność na domenie docelowej.
