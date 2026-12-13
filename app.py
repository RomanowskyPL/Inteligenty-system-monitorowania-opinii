import sqlite3
from datetime import datetime
from html import escape

import streamlit as st

from presentation import SENTIMENT_COLORS
from steam_model import WEIGHTS, SteamModel
from steam_monitor import Measurement, analyze, latest
from steam_reviews import GAMES, SIZES, SteamError

st.set_page_config(page_title="Monitor opinii • Steam", page_icon=":material/sports_esports:", layout="centered")


@st.cache_resource(show_spinner=False)
def load_model(modified_at: int) -> SteamModel:
    return SteamModel.load()


def distribution(title: str, positive: int, total: int, yes: str, no: str) -> None:
    percent = 100 * positive / total
    green, red = SENTIMENT_COLORS["pozytywny"], SENTIMENT_COLORS["negatywny"]
    st.html(f"""
        <div style="font-weight:600">{title}</div>
        <div style="display:flex;height:12px;border-radius:8px;overflow:hidden;margin:8px 0 6px">
            <div style="background:{green};width:{percent}%"></div>
            <div style="background:{red};flex:1"></div>
        </div>
        <div style="display:flex;justify-content:space-between;font-size:0.94rem;gap:12px">
            <span style="color:#006b61">{yes} <b>{positive} ({percent:.0f}%)</b></span>
            <span style="color:#ac3432;text-align:right">{no} <b>{total-positive} ({100-percent:.0f}%)</b></span>
        </div>
    """)


def show_results(result: Measurement, fresh: bool) -> None:
    size = len(result.reviews)
    stamp = datetime.fromisoformat(result.saved_at).astimezone().strftime("%d.%m.%Y, %H:%M")
    st.subheader("Wynik analizy" if fresh else "Ostatni wynik", anchor=False)
    st.caption(f"{GAMES[result.app_id]} · {size} recenzji · {stamp}")
    distribution("Ocena modelu", sum(result.predictions), size, "Pozytywne", "Negatywne")
    distribution("Rekomendacje graczy", sum(r.recommended for r in result.reviews), size, "Poleca", "Nie poleca")
    st.write(f"Model i gracze zgodzili się w **{result.matches} z {size}** przypadków "
             f"(**{result.matches / size:.0%}**).")

    with st.expander("Zobacz recenzje i oceny"):
        entries = []
        for review, positive in zip(result.reviews, result.predictions, strict=True):
            label = "pozytywna" if positive else "negatywna"
            vote = "poleca" if review.recommended else "nie poleca"
            color = "#006b61" if review.recommended == positive else "#ac3432"
            entries.append(f"""
                <article style="border-top:1px solid #dde5eb;padding:14px 0;overflow-wrap:anywhere">
                    <strong style="color:{color}">Model: {label} · Gracz: {vote}</strong>
                    <div style="margin-top:5px">{escape(review.text)}</div>
                </article>
            """)
        st.html('<div style="max-height:410px;overflow-y:auto">' + "".join(entries) + "</div>")
        st.link_button("Otwórz grę na Steam", f"https://store.steampowered.com/app/{result.app_id}/")


def main() -> None:
    st.html("""
        <style>
        .stAppDeployButton {display: none}
        .stMainBlockContainer {padding-top: 4rem; padding-bottom: 2rem}
        .stMainBlockContainer h1 {font-size: 2rem; padding-bottom: 0}
        </style>
    """)
    st.title("Opinie graczy na Steam", anchor=False)
    game, sample = st.columns([3, 2])
    app_id = game.selectbox("Gra", list(GAMES), format_func=GAMES.get)
    size = sample.radio("Liczba recenzji", SIZES, index=1, horizontal=True)
    start = st.button("Uruchom analizę", type="primary", icon=":material/play_arrow:", width="stretch")

    try:
        model = load_model(WEIGHTS.stat().st_mtime_ns)
    except (OSError, ValueError, KeyError):
        st.error("Brakuje poprawnego modelu Steam. Przywróć plik models/steam-v1.npz z paczki projektu.")
        return

    result = None
    if start:
        try:
            with st.spinner(f"Pobieram i analizuję {size} recenzji…"):
                result = analyze(app_id, size, model)
        except (SteamError, ValueError) as exc:
            st.error(str(exc))
        except (OSError, sqlite3.Error):
            st.error("Nie udało się zapisać wyniku. Sprawdź dostęp do katalogu data.")
    if result is not None:
        show_results(result, fresh=True)
        return
    try:
        saved = latest(app_id, size, model.model_id)
        if saved:
            show_results(saved, fresh=False)
    except (OSError, sqlite3.Error):
        st.error("Nie udało się odczytać poprzedniego wyniku.")


main()
