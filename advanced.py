from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from data_fetcher import DISCUSSION_URL, HackerNewsClient, HackerNewsFetchError
from database import Run, list_runs, load_run
from monitor import POPULAR, RECENT, SPECIFIC, collect
from presentation import (
    SENTIMENT_COLORS, SENTIMENT_ORDER, export_csv, filter_rows, sentiment_summary, shorten_text, top_phrases,
)
from sentiment_analyzer import LINEAR_ID, MODEL_ID, SentimentAnalyzer

MODELS = {LINEAR_ID: "TF-IDF + regresja logistyczna", MODEL_ID: "RoBERTa"}
st.set_page_config(page_title="Monitor opinii • Hacker News", page_icon=":material/forum:", layout="wide")


@st.cache_resource
def analyzer(model_id: str) -> SentimentAnalyzer:
    return SentimentAnalyzer(model_id)


def stamp(run: Run) -> str:
    return datetime.fromisoformat(run.started_at).astimezone().strftime("%d.%m.%Y · %H:%M")


def settings() -> None:
    st.subheader(":material/radar: Nowy pomiar")
    source = st.selectbox("Dyskusje na Hacker News", [POPULAR, RECENT, SPECIFIC])
    post_id = None
    limit = 1
    if source == SPECIFIC:
        post_id = st.number_input("Numer po item?id=", 1, 999999999, value=None, placeholder="Np. 50876644")
    else:
        limit = st.slider("Liczba dyskusji", 1, 8, 3)
    per_post = st.slider("Komentarze na dyskusję", 1, 50, 12)
    model = st.radio("Model", list(MODELS), format_func=MODELS.get)
    st.caption("Dwie klasy • pozytywny i negatywny. Model przypisze ocenę również neutralnym tekstom."
               if model == LINEAR_ID else "Trzy klasy • także neutralny. Pierwsze użycie pobiera ok. 500 MB.")
    if st.button("Pobierz i analizuj", icon=":material/play_arrow:", type="primary", width="stretch",
                 disabled=source == SPECIFIC and post_id is None):
        progress = st.progress(0, text="Przygotowanie modelu…")
        client = HackerNewsClient()
        try:
            current = analyzer(model)
            progress.progress(0, text="Wyszukiwanie dyskusji…")
            run_id = collect(client, current, source, limit, per_post, post_id, progress=progress.progress)
            st.session_state["run"] = run_id
            st.success(f"Zapisano pomiar #{run_id}.")
        except (HackerNewsFetchError, RuntimeError, ValueError, OSError, sqlite3.Error) as exc:
            st.error(f"Nie zapisano pomiaru. {exc}")
        finally:
            client.session.close()
            progress.empty()


def distributions(rows: list[dict], labels: list[str]) -> None:
    data = pd.DataFrame(rows)
    groups = data.groupby(["post_id", "wpis", "sentyment"]).size().reset_index(name="liczba")
    groups["udział"] = groups["liczba"] / groups.groupby("post_id")["liczba"].transform("sum")
    groups["temat"] = groups.apply(lambda r: f"{shorten_text(r['wpis'], 39)} · {r['post_id']}", axis=1)
    groups["kolejność"] = groups["sentyment"].map(labels.index)
    chart = alt.Chart(groups).mark_bar(size=23, cornerRadius=4).encode(
        x=alt.X("udział:Q", stack="zero", title=None, axis=alt.Axis(format=".0%", tickCount=5),
                scale=alt.Scale(domain=[0, 1])),
        y=alt.Y("temat:N", title=None, axis=alt.Axis(labelLimit=215)),
        color=alt.Color("sentyment:N", title=None, legend=None,
                        scale=alt.Scale(domain=labels, range=[SENTIMENT_COLORS[x] for x in labels])),
        order=alt.Order("kolejność:Q"),
        tooltip=[alt.Tooltip("wpis:N", title="Dyskusja"), alt.Tooltip("sentyment:N", title="Sentyment"),
                 alt.Tooltip("liczba:Q", title="Komentarze"), alt.Tooltip("udział:Q", title="Udział", format=".1%")],
    )
    st.altair_chart(chart, width="stretch", height=50 + 42 * data["post_id"].nunique())
    st.html('<div style="display:flex;flex-wrap:wrap;gap:1rem;font-size:0.9rem">' + "".join(
        f'<span><b style="color:{SENTIMENT_COLORS[x]}">●</b> {x}</span>' for x in labels
    ) + "</div>")


def comments(rows: list[dict], run: Run) -> None:
    heading, download = st.columns([3, 1])
    heading.subheader("Komentarze")
    download.download_button("Pobierz CSV", export_csv(rows, run.model_id, run.started_at),
                             f"opinie-{run.id}.csv", "text/csv", icon=":material/download:", width="stretch")
    frame = pd.DataFrame(rows)
    frame["pewność"] *= 100
    st.caption("Wybierz wiersz, aby przeczytać cały komentarz i otworzyć dyskusję.")
    selection = st.dataframe(
        frame, hide_index=True, width="stretch", on_select="rerun", selection_mode="single-row",
        key=f"comments_{run.id}", height=min(390, 40 + 35 * len(rows)),
        column_order=["sentyment", "pewność", "opinia", "autor", "url"],
        column_config={
            "sentyment": st.column_config.TextColumn("Sentyment", width=115),
            "pewność": st.column_config.ProgressColumn("Pewność", min_value=0, max_value=100, format="%.1f%%", width=128),
            "opinia": st.column_config.TextColumn("Treść", width="large"),
            "autor": st.column_config.TextColumn("Autor", width=115),
            "url": st.column_config.LinkColumn("Źródło", display_text="Otwórz", width=85),
        },
    )
    if selection.selection.rows and selection.selection.rows[0] < len(rows):
        row = rows[selection.selection.rows[0]]
        with st.container(border=True):
            st.text(row["wpis"])
            st.caption(f"{row['czas_utc']} UTC · {row['sentyment']} · {row['pewność']:.1%}")
            st.text(row["opinia"])
            st.link_button("Cała dyskusja", DISCUSSION_URL.format(item_id=row["post_id"]))
    st.caption("Pewność to wynik modelu dla wybranej klasy. Nie mierzy odsetka poprawnych odpowiedzi.")


def overview(run: Run) -> None:
    rows = load_run(run.id)
    topics = {r["post_id"]: r["wpis"] for r in rows}
    labels = [x for x in SENTIMENT_ORDER if x != "neutralny" or run.model_id != LINEAR_ID]
    st.caption(f"Pomiar #{run.id}  ·  {stamp(run)}  ·  {MODELS.get(run.model_id, run.model_id)}  ·  "
               f"{run.source}  ·  {run.size} komentarzy")
    if run.source == "Archiwum":
        st.info("Połączone starsze wyniki. Data wskazuje ostatni zapis w archiwum.")
    a, b, c, d = st.columns([3, 2, 2, 2])
    topic = a.selectbox("Dyskusja", [None, *topics], format_func=lambda i: topics.get(i, "Wszystkie dyskusje"),
                        key=f"topic_{run.id}")
    label = b.selectbox("Sentyment", [None, *labels], format_func=lambda x: x.capitalize() if x else "Wszystkie",
                        key=f"label_{run.id}")
    phrase = c.text_input("Szukaj w komentarzach", placeholder="Wpisz frazę", key=f"phrase_{run.id}")
    threshold = d.slider("Minimalna pewność", 0, 100, 0, 5, format="%d%%", key=f"threshold_{run.id}")
    visible = filter_rows(rows, topic, label, phrase, threshold)
    if not visible:
        st.info("Brak wyników dla tych filtrów. Zmień frazę, klasę lub próg pewności.")
        return
    cards = st.columns(1 + len(labels))
    cards[0].metric("Komentarze", f"{len(visible)} / {run.size}", border=True)
    stats = [s for s in sentiment_summary(visible) if s["sentyment"] in labels]
    for card, item in zip(cards[1:], stats, strict=True):
        card.metric(f"{item['sentyment'].capitalize()} · {item['liczba']}", f"{item['udział']:.1%}", border=True)
    with st.container(border=True):
        st.markdown("**Udział ocen w dyskusjach**")
        distributions(visible, labels)
    comments(visible, run)
    with st.expander("Najczęstsze słowa i pary słów"):
        st.caption("Liczba wystąpień w widocznych komentarzach po pominięciu angielskich słów funkcyjnych.")
        for n, col in enumerate(st.columns(2), start=1):
            pairs = top_phrases((r["opinia"] for r in visible), n)
            col.dataframe(pd.DataFrame(pairs, columns=["Słowo" if n == 1 else "Bigram", "Wystąpienia"]),
                          hide_index=True, width="stretch")


def compare(run: Run, runs: list[Run]) -> None:
    others = [r for r in runs if r.id != run.id]
    if not others:
        st.info("Wykonaj drugi pomiar, aby porównać wyniki.")
        return
    st.subheader(f"Porównanie z pomiarem #{run.id}")
    other = st.selectbox("Drugi pomiar", others, format_func=lambda r: f"#{r.id} · {stamp(r)} · {r.source}")
    if other.model_id != run.model_id:
        st.warning("Pomiary pochodzą z różnych modeli. Klasyfikator binarny wymusza ocenę również dla tekstów neutralnych.")
    first, second = load_run(run.id), load_run(other.id)
    common = {r["post_id"] for r in first} & {r["post_id"] for r in second}
    titles = {r["post_id"]: r["wpis"] for r in first}
    focus = st.selectbox("Wspólna dyskusja", [None, *sorted(common)], format_func=lambda i: titles.get(i, "Całe pomiary"))
    if focus:
        first, second = [[r for r in rows if r["post_id"] == focus] for rows in (first, second)]
    overlap = {r["comment_id"] for r in first} & {r["comment_id"] for r in second}
    st.caption(f"Wspólne identyfikatory komentarzy • {len(overlap)}. Zmiana składu próby wpływa na udziały. "
               "Porównanie obejmuje pełne pomiary lub wspólną dyskusję, niezależnie od filtrów przeglądu.")
    for col, measurement, rows in zip(st.columns(2), (run, other), (first, second), strict=True):
        with col:
            st.markdown(f"**#{measurement.id} · {MODELS.get(measurement.model_id, measurement.model_id)}**")
            st.caption(f"{stamp(measurement)} · {len(rows)} komentarzy")
            for item in sentiment_summary(rows):
                if measurement.model_id == LINEAR_ID and item["sentyment"] == "neutralny":
                    continue
                st.progress(item["udział"], text=f"{item['sentyment'].capitalize()} · {item['liczba']} ({item['udział']:.1%})")
    previous = {r["comment_id"]: r for r in second}
    pairs = [(r, previous[r["comment_id"]]) for r in first if r["comment_id"] in overlap
             and r["opinia"] == previous[r["comment_id"]]["opinia"]]
    if pairs:
        mismatches = [(a, b) for a, b in pairs if a["sentyment"] != b["sentyment"]]
        st.markdown("**Porównanie tych samych wypowiedzi**")
        st.write(f"Identyczna treść i numer komentarza • {len(pairs)}. Różne oceny • {len(mismatches)}.")
        if mismatches:
            st.dataframe(pd.DataFrame([{
                f"#{run.id}": a["sentyment"], f"#{other.id}": b["sentyment"],
                "Komentarz": a["opinia"], "Źródło": a["url"],
            } for a, b in mismatches]), hide_index=True, width="stretch",
                column_config={"Źródło": st.column_config.LinkColumn(display_text="Otwórz")})
        st.caption("Zgodność modeli nie rozstrzyga, która ocena jest poprawna.")


def quality() -> None:
    path = Path(__file__).parent / "results/metrics.json"
    if not path.exists():
        st.info("Uruchom python evaluate.py, aby obliczyć metryki.")
        return
    report = json.loads(path.read_text(encoding="utf-8"))
    st.subheader("Test na wypowiedziach ze Stack Overflow")
    st.caption("Senti4SD • odrębny zbiór testowy po usunięciu powtórzeń. Wyniki nie mierzą trafności na Hacker News.")
    binary = st.radio("Zadanie", ["Dwie klasy", "Trzy klasy"], horizontal=True) == "Dwie klasy"
    models = report["binary" if binary else "three"]
    st.write("Pominięto wypowiedzi neutralne. Dla RoBERTy porównano wyłącznie wyniki pozytywne i negatywne."
             if binary else "Uwzględniono także wypowiedzi neutralne.")
    st.dataframe(pd.DataFrame([
        {"Metoda": MODELS.get(key, key), "Próba": m["n"], "Trafność": f"{m['accuracy']:.2%}",
         "Macro-F1": f"{m['macro_f1']:.4f}"} for key, m in models.items()
    ]), hide_index=True, width="stretch")
    chosen = st.selectbox("Szczegóły metody", list(models)[1:], format_func=MODELS.get)
    details = models[chosen]
    classes = list(details["classes"])
    st.markdown("**Macierz pomyłek**")
    st.caption("Wiersze oznaczają klasy referencyjne, a kolumny decyzje modelu.")
    st.table(pd.DataFrame(details["matrix"], index=classes, columns=classes))
    st.markdown("**Wyniki według klasy**")
    scores = pd.DataFrame(details["classes"]).T
    scores.columns = ["Precyzja", "Czułość", "F1", "Liczba"]
    for column, pattern in zip(scores, ("{:.2%}", "{:.2%}", "{:.4f}", "{:.0f}"), strict=True):
        scores[column] = scores[column].map(pattern.format)
    st.table(scores)
    st.caption("Trafność to udział poprawnych decyzji. Macro-F1 to średnia wyników F1 klas z równą wagą każdej klasy.")


def main() -> None:
    st.html("""
        <style>
        .stMainBlockContainer {padding-top: 3.8rem; padding-bottom: 3rem}
        .stMainBlockContainer h1 {font-size: 2rem; padding-bottom: 0}
        [data-testid="stMetricValue"] {font-variant-numeric: tabular-nums}
        @media (max-width: 640px) {
            [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) > [data-testid="stColumn"] {
                flex: 1 1 42%; min-width: 42%;
            }
        }
        </style>
    """)
    with st.sidebar:
        settings()
        st.divider()
        runs = list_runs()
        if runs:
            by_id = {r.id: r for r in runs}
            selected = st.selectbox("Historia pomiarów", list(by_id), key="run",
                                    format_func=lambda i: f"#{i} · {stamp(by_id[i])} · {by_id[i].size} opinii")
            st.caption("Zapis lokalny · SQLite")
    st.title("Monitor opinii")
    st.caption("Hacker News  /  Analiza sentymentu anglojęzycznych komentarzy")
    dashboard, history, evaluation = st.tabs(["Przegląd", "Porównanie", "Ocena modeli"])
    with dashboard:
        if runs:
            overview(by_id[selected])
        else:
            st.subheader("Przeanalizuj pierwszą dyskusję")
            st.write("Wybierz źródło i model w panelu bocznym. Kliknij **Pobierz i analizuj**, aby pobrać "
                     "publiczne komentarze z Hacker News i zapisać ich ocenę.")
            st.info("Bez pobierania danych możesz obejrzeć wyniki testów w zakładce Ocena modeli.")
    with history:
        if runs:
            compare(by_id[selected], runs)
        else:
            st.info("Porównanie będzie dostępne po dwóch pomiarach.")
    with evaluation:
        quality()


try:
    main()
except (sqlite3.Error, OSError) as exc:
    st.error(f"Nie udało się odczytać lokalnych danych. Sprawdź dostęp do katalogu projektu. {exc}")
