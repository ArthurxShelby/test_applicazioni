"""Diario Uscite — versione a file singolo (custom.py).

Contiene Uscite e Mappa, senza alimentazione e senza
import da moduli locali. Navigazione interna dalla barra laterale.

Secrets necessari (mai scriverli nel codice):
    [intervals]
    api_key = "..."
    athlete_id = "..."

    [supabase]
    url = "..."
    key = "..."

    [auth]
    password = "..."

In locale vanno in .streamlit/secrets.toml; su Streamlit Cloud in
Settings -> Secrets dell'app. Tabella Supabase: manutenzioni_bici,
la stessa dell'app originale.
"""
import calendar as modulo_calendario
import json
import os
import xml.sax.saxutils as saxutils
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
import streamlit.components.v1 as components
from supabase import create_client

# --- Tema moderno (layout) ---------------------------------------------------
# Palette: fondo blu notte, schede semitrasparenti, accento arancione
# (stesso colore della barra selezionata nel grafico) e blu per i dati.
# Streamlit non permette un layout libero come HTML/CSS puro: qui si
# approssima la proposta con CSS mirato su metriche, schede, pulsanti,
# barra laterale ed expander, senza toccare le funzioni.

COLORE_BLU = "#3b82f6"
COLORE_ARANCIO = "#f97316"
COLORE_TESTO = "#e5e7eb"
COLORE_TESTO_TENUE = "#94a3b8"


def applica_tema() -> None:
    st.markdown(
        """
        <style>
        .stApp {
            background: radial-gradient(1200px 600px at 20% -10%, #1e3a5f 0%, #0b1220 55%)
                        fixed, #0b1220;
            color: #e5e7eb;
        }
        .block-container { padding-top: 1.2rem; padding-bottom: 3rem; max-width: 1280px; }
        h1, h2, h3, h4, h5 { color: #f8fafc !important; letter-spacing: .2px; }
        .stCaption, [data-testid="stCaptionContainer"] { color: #94a3b8 !important; }

        /* Intestazione principale */
        .du-hero {
            background: linear-gradient(120deg, rgba(59,130,246,.28), rgba(249,115,22,.22));
            border: 1px solid rgba(148,163,184,.25);
            border-radius: 20px;
            padding: 1.1rem 1.4rem;
            margin-bottom: 1.1rem;
        }
        .du-hero h1 { margin: 0; font-size: 2rem; }
        .du-hero p { margin: .25rem 0 0; color: #cbd5e1; }

        /* Titoli di sezione */
        .du-sezione {
            display: flex; align-items: baseline; gap: .6rem;
            margin: 1.4rem 0 .6rem;
        }
        .du-sezione .du-titolo { font-size: 1.25rem; font-weight: 700; color: #f8fafc; }
        .du-sezione .du-sotto { color: #94a3b8; font-size: .9rem; }

        /* Schede metriche */
        [data-testid="stMetric"] {
            background: rgba(15,23,42,.72);
            border: 1px solid rgba(148,163,184,.22);
            border-radius: 16px;
            padding: .85rem 1rem;
            box-shadow: 0 8px 24px rgba(0,0,0,.25);
        }
        [data-testid="stMetricLabel"] { color: #94a3b8 !important; }
        [data-testid="stMetricValue"] { color: #f8fafc !important; font-weight: 750; }
        [data-testid="stMetricDelta"] { color: #fb923c !important; }

        /* Contenitori con bordo (schede uscita) ed expander */
        [data-testid="stExpander"], [data-testid="stVerticalBlockBorderWrapper"] {
            background: rgba(15,23,42,.55);
            border: 1px solid rgba(148,163,184,.20) !important;
            border-radius: 16px !important;
        }
        [data-testid="stExpander"] summary { font-weight: 650; color: #f1f5f9; }

        /* Pulsanti */
        .stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {
            background: linear-gradient(120deg, #f97316, #ea580c);
            color: #fff7ed; border: none; border-radius: 12px;
            font-weight: 650; padding: .45rem 1rem;
        }
        .stButton > button:hover, .stDownloadButton > button:hover,
        .stFormSubmitButton > button:hover {
            background: linear-gradient(120deg, #fb923c, #f97316); color: #fff;
        }

        /* Barra laterale */
        [data-testid="stSidebar"] {
            background: rgba(2,6,23,.92);
            border-right: 1px solid rgba(148,163,184,.18);
        }
        [data-testid="stSidebar"] .du-brand {
            font-size: 1.3rem; font-weight: 800; color: #f8fafc; margin-bottom: .2rem;
        }
        [data-testid="stSidebar"] .du-brand-sub { color: #94a3b8; font-size: .85rem; }

        /* Campi di input e tabelle */
        [data-baseweb="input"], [data-baseweb="select"] > div {
            background: rgba(15,23,42,.85) !important;
            border-radius: 10px !important;
        }
        [data-testid="stDataFrame"], [data-testid="stDataEditor"] {
            border-radius: 14px; overflow: hidden;
            border: 1px solid rgba(148,163,184,.20);
        }
        [data-testid="stProgress"] > div > div > div {
            background: linear-gradient(90deg, #3b82f6, #f97316) !important;
        }
        hr { border-color: rgba(148,163,184,.18) !important; }
        /* Foto della bici in dashboard */
        [data-testid="stImage"] img {
            border-radius: 16px;
            border: 1px solid rgba(148,163,184,.25);
            box-shadow: 0 8px 24px rgba(0,0,0,.30);
        }
        @media (max-width: 768px) {
            /* Niente movimento laterale della pagina su smartphone: tutto
               resta dentro la larghezza dello schermo; solo le tabelle
               larghe possono scorrere al loro interno. */
            *, *::before, *::after { box-sizing: border-box !important; }
            html, body {
                width: 100% !important; max-width: 100% !important;
                overflow-x: hidden !important; overscroll-behavior-x: none;
            }
            [data-testid="stApp"], [data-testid="stAppViewContainer"],
            [data-testid="stMain"], .main, section.main {
                width: 100% !important; max-width: 100% !important;
                min-width: 0 !important; overflow-x: hidden !important;
            }
            .du-hero { max-width: 100% !important; overflow: hidden; }
            .du-hero h1 { font-size: 1.55rem; }
            .du-hero { padding: 1rem; border-radius: 16px; }
            .block-container {
                padding: 2.6rem .65rem 1.2rem .65rem !important;
                width: 100% !important; max-width: 100% !important;
                min-width: 0 !important; overflow-x: hidden !important;
            }
            [data-testid="stVerticalBlock"], [data-testid="stHorizontalBlock"],
            [data-testid="stElementContainer"], [data-testid="element-container"],
            [data-testid="stExpander"], [data-testid="stVerticalBlockBorderWrapper"] {
                max-width: 100% !important; min-width: 0 !important;
            }
            /* Tabelle (manutenzioni, elenco periodo): contenute nella
               pagina, con scorrimento orizzontale solo dentro la tabella. */
            [data-testid="stDataFrame"], [data-testid="stDataEditor"] {
                width: 100% !important; max-width: 100% !important;
                min-width: 0 !important; overflow-x: auto !important;
                -webkit-overflow-scrolling: touch;
            }
            [data-testid="stDataFrame"] > div, [data-testid="stDataEditor"] > div {
                max-width: 100% !important; min-width: 0 !important;
            }
            /* Grafici, mappa (iframe), foto e barre usura dentro schermo */
            [data-testid="stPlotlyChart"], .js-plotly-plot, .plot-container,
            [data-testid="stProgress"], iframe, img, table {
                max-width: 100% !important; min-width: 0 !important;
            }
            iframe { width: 100% !important; }
            [data-testid="stMarkdownContainer"] p,
            [data-testid="stMarkdownContainer"] h1,
            [data-testid="stMarkdownContainer"] h2,
            [data-testid="stMarkdownContainer"] h3,
            [data-testid="stCaptionContainer"] {
                overflow-wrap: break-word; word-break: break-word;
                max-width: 100% !important;
            }
            [data-testid="stMetricValue"] { font-size: 1.35rem !important; }
            [data-testid="stMetricLabel"] p { white-space: normal !important; }
            /* Sidebar chiusa su telefono: resta solo una maniglia piccola e
               discreta in alto a sinistra, sempre toccabile per aprire
               Uscite / Mappa / Esci. Niente striscia laterale che ruba spazio. */
            [data-testid="stSidebar"][aria-expanded="false"] {
                min-width: 0 !important; width: 0 !important;
                transform: translateX(-100%) !important;
                box-shadow: none !important;
            }
            [data-testid="stSidebar"][aria-expanded="true"] {
                min-width: min(78vw, 300px) !important;
                width: min(78vw, 300px) !important;
            }
            [data-testid="stSidebarCollapsedControl"],
            [data-testid="collapsedControl"],
            [data-testid="stExpandSidebarButton"] {
                top: .45rem !important; left: .45rem !important;
                width: 2.1rem !important; height: 2.1rem !important;
                border-radius: 999px !important;
                background: rgba(15,23,42,.78) !important;
                color: #f8fafc !important;
                border: 1px solid rgba(148,163,184,.35) !important;
                opacity: .92; z-index: 1000001 !important;
            }
            [data-testid="stHeader"] { background: transparent !important; }
            /* Colonne e pulsanti leggibili senza scorrimento orizzontale */
            [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap: .45rem !important; }
            [data-testid="column"], [data-testid="stColumn"] { min-width: 0 !important; }
            .stButton > button, .stDownloadButton > button {
                min-height: 2.55rem; padding: .4rem .55rem; white-space: normal;
            }
            /* Calendario Parametri: deve restare una griglia 7 colonne anche
               su smartphone (intestazioni Lun..Dom e settimane in riga),
               non impilarsi una cella sotto l'altra. Il selettore colpisce
               solo le righe con esattamente 7 colonne (intestazioni e
               settimane del calendario: nessun'altra riga ne ha 7) e la
               riga di navigazione mese, riconosciuta dai pulsanti. */
            [data-testid="stHorizontalBlock"]:has(> :nth-child(7):last-child),
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec) {
                flex-wrap: nowrap !important; gap: .22rem !important;
                width: 100% !important;
            }
            [data-testid="stHorizontalBlock"]:has(> :nth-child(7):last-child)
                > [data-testid="column"],
            [data-testid="stHorizontalBlock"]:has(> :nth-child(7):last-child)
                > [data-testid="stColumn"] {
                flex: 1 1 0 !important; width: calc((100% - 1.32rem) / 7) !important;
                min-width: 0 !important; max-width: none !important;
            }
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                > [data-testid="column"],
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                > [data-testid="stColumn"] {
                min-width: 0 !important;
            }
            /* Intestazioni Lun..Dom centrate e piccole */
            [data-testid="stHorizontalBlock"]:has(> :nth-child(7):last-child) p {
                text-align: center !important; font-size: .78rem !important;
                margin: 0 !important; line-height: 1.15 !important;
            }
            /* Celle giorno compatte: numero e, se uscita, 🚴km abbreviati */
            [data-testid="stHorizontalBlock"]:has(> :nth-child(7):last-child)
                .stButton > button {
                min-height: 2.7rem !important; width: 100% !important;
                padding: .22rem .05rem !important; border-radius: 9px !important;
                font-size: .74rem !important; line-height: 1.18 !important;
                white-space: pre-line !important; overflow: hidden !important;
            }
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                .stButton > button {
                font-size: .8rem !important; padding: .35rem .25rem !important;
                white-space: nowrap !important;
            }
            [data-testid="stExpander"] details > div { padding-left: .45rem !important; padding-right: .45rem !important; }
            [data-testid="stMetric"] { padding: .7rem .75rem; }
            [data-testid="stImage"] img { max-width: 100% !important; height: auto !important; }

            /* --- Smartphone: niente colonne schiacciate -------------------
               Streamlit mette le colonne in fila anche su telefono: qui
               le righe di metriche vanno 2 per riga, i gauge 1 per riga,
               i filtri 2 per riga e il resto si impila leggibile. */
            .du-sezione {
                flex-direction: column !important; align-items: flex-start !important;
                gap: .08rem !important; margin: 1.05rem 0 .55rem !important;
            }
            .du-sezione .du-titolo { font-size: 1.18rem !important; line-height: 1.2 !important; }
            .du-sezione .du-sotto { font-size: .86rem !important; line-height: 1.25 !important; }

            /* Foto bici sotto il titolo: come nella vista che rientrava
               nei limiti dello smartphone, intera e centrata con margini
               laterali, generosa ma senza ruote tagliate. */
            .st-key-du_intestazione_uscite [data-testid="stHorizontalBlock"] {
                flex-direction: column !important; flex-wrap: nowrap !important;
            }
            .st-key-du_intestazione_uscite [data-testid="column"],
            .st-key-du_intestazione_uscite [data-testid="stColumn"] {
                flex: 1 1 auto !important; width: 100% !important; max-width: 100% !important;
                min-width: 0 !important; box-sizing: border-box !important;
            }
            .st-key-du_intestazione_uscite [data-testid="stImage"] {
                width: calc(100% - .5rem) !important; max-width: 560px !important;
                margin: .45rem auto 0 auto !important; text-align: center !important;
                box-sizing: border-box !important; overflow: visible !important;
            }
            .st-key-du_intestazione_uscite [data-testid="stImage"] figure,
            .st-key-du_intestazione_uscite [data-testid="stImage"] > div {
                width: 100% !important; max-width: 100% !important;
                margin: 0 auto !important; box-sizing: border-box !important;
            }
            .st-key-du_intestazione_uscite [data-testid="stImage"] img {
                width: 100% !important; max-width: 100% !important;
                height: auto !important; max-height: none !important;
                object-fit: contain !important; display: block !important;
                margin: 0 auto !important; box-sizing: border-box !important;
            }
            .st-key-du_intestazione_uscite [data-testid="stImage"] figcaption,
            .st-key-du_intestazione_uscite [data-testid="stCaptionContainer"] {
                text-align: center !important; font-size: .9rem !important;
                color: #cbd5e1 !important; margin-top: .3rem !important;
            }

            /* Metriche (totali, forma, risultati periodo): 2 per riga,
               valori interi, nessuna ellissi/troncamento. */
            [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"]) {
                flex-wrap: wrap !important;
            }
            [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"])
                > [data-testid="column"],
            [data-testid="stHorizontalBlock"]:has([data-testid="stMetric"])
                > [data-testid="stColumn"] {
                flex: 1 1 calc(50% - .45rem) !important;
                width: calc(50% - .45rem) !important;
                max-width: calc(50% - .45rem) !important; min-width: 0 !important;
            }
            [data-testid="stMetric"] { min-width: 0 !important; overflow: visible !important; }
            [data-testid="stMetricLabel"], [data-testid="stMetricLabel"] p,
            [data-testid="stMetricValue"], [data-testid="stMetricValue"] > div {
                white-space: normal !important; overflow: visible !important;
                text-overflow: clip !important; overflow-wrap: break-word !important;
                line-height: 1.18 !important;
            }
            [data-testid="stMetricValue"] { font-size: 1.28rem !important; }
            [data-testid="stMetricLabel"] p { font-size: .82rem !important; }

            /* Gauge Parametri: 1 per riga, titoli e numeri leggibili.
               (Il grafico a barre è già in una colonna singola.) */
            [data-testid="stHorizontalBlock"]:has([data-testid="stPlotlyChart"])
                > [data-testid="column"],
            [data-testid="stHorizontalBlock"]:has([data-testid="stPlotlyChart"])
                > [data-testid="stColumn"] {
                flex: 1 1 100% !important; width: 100% !important;
                max-width: 100% !important; min-width: 0 !important;
            }

            /* Filtri/date/select: 2 per riga; moduli e azioni archivio
               si impilano invece di schiacciarsi. */
            [data-testid="stHorizontalBlock"]:has([data-baseweb="select"]),
            [data-testid="stHorizontalBlock"]:has([data-testid="stDateInput"]) {
                flex-wrap: wrap !important;
            }
            [data-testid="stHorizontalBlock"]:has([data-baseweb="select"])
                > [data-testid="column"],
            [data-testid="stHorizontalBlock"]:has([data-baseweb="select"])
                > [data-testid="stColumn"],
            [data-testid="stHorizontalBlock"]:has([data-testid="stDateInput"])
                > [data-testid="column"],
            [data-testid="stHorizontalBlock"]:has([data-testid="stDateInput"])
                > [data-testid="stColumn"] {
                flex: 1 1 calc(50% - .45rem) !important;
                width: calc(50% - .45rem) !important;
                max-width: calc(50% - .45rem) !important; min-width: 0 !important;
            }
            /* Usura componenti: 2 per riga */
            [data-testid="stHorizontalBlock"]:has([data-testid="stProgress"])
                > [data-testid="column"],
            [data-testid="stHorizontalBlock"]:has([data-testid="stProgress"])
                > [data-testid="stColumn"] {
                flex: 1 1 calc(50% - .45rem) !important;
                width: calc(50% - .45rem) !important;
                max-width: calc(50% - .45rem) !important; min-width: 0 !important;
            }

            /* Calendario: giorni normali scuri e tenui, così le uscite
               (evidenziate dal CSS generato per data) saltano all'occhio. */
            [data-testid="stHorizontalBlock"]:has(> :nth-child(7):last-child)
                .stButton > button {
                background: rgba(30,41,59,.72) !important; color: #cbd5e1 !important;
                border: 1px solid rgba(148,163,184,.28) !important;
                font-weight: 600 !important; box-shadow: none !important;
            }
            /* Navigazione mese: titolo centrato su riga propria, sotto
               i due pulsanti Prec./Succ. a meta larghezza ciascuno.
               Niente sovrapposizioni col titolo. */
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec) {
                flex-wrap: wrap !important; gap: .45rem !important;
            }
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                > [data-testid="column"]:nth-child(2),
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                > [data-testid="stColumn"]:nth-child(2) {
                order: -1 !important; flex: 1 1 100% !important;
                width: 100% !important; max-width: 100% !important; min-width: 0 !important;
            }
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                > [data-testid="column"]:nth-child(1),
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                > [data-testid="stColumn"]:nth-child(1),
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                > [data-testid="column"]:nth-child(3),
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                > [data-testid="stColumn"]:nth-child(3) {
                flex: 1 1 calc(50% - .45rem) !important;
                width: calc(50% - .45rem) !important;
                max-width: calc(50% - .45rem) !important; min-width: 0 !important;
            }
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec) h4 {
                text-align: center !important; font-size: 1.12rem !important;
                margin: .1rem 0 .25rem 0 !important; white-space: normal !important;
                overflow: visible !important; text-overflow: clip !important;
            }
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                .stButton > button {
                width: 100% !important; font-size: .95rem !important;
                padding: .42rem .2rem !important; white-space: nowrap !important;
            }
            [data-testid="stHorizontalBlock"]:has(.st-key-param_cal_prec)
                .stButton > button p {
                white-space: nowrap !important; overflow: visible !important;
                text-overflow: clip !important; margin: 0 !important;
            }
            /* Celle calendario: solo numero giorno, grande e intero.
               Niente ellissi/troncamento del testo interno al pulsante. */
            [data-testid="stHorizontalBlock"]:has(> :nth-child(7):last-child)
                .stButton > button {
                min-height: 2.65rem !important; padding: .3rem 0 !important;
                font-size: 1rem !important; line-height: 1.1 !important;
                white-space: nowrap !important; overflow: visible !important;
            }
            [data-testid="stHorizontalBlock"]:has(> :nth-child(7):last-child)
                .stButton > button p,
            [data-testid="stHorizontalBlock"]:has(> :nth-child(7):last-child)
                .stButton > button div {
                white-space: nowrap !important; overflow: visible !important;
                text-overflow: clip !important; margin: 0 !important;
                font-size: 1rem !important; line-height: 1.1 !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def intestazione() -> None:
    st.markdown(
        '<div class="du-hero"><h1>🚴 Diario Uscite</h1>'
        "<p>Uscite, forma, manutenzioni e mappe — senza la parte alimentare.</p></div>",
        unsafe_allow_html=True,
    )


def titolo_sezione(titolo: str, sottotitolo: str = "") -> None:
    sotto = f'<span class="du-sotto">{sottotitolo}</span>' if sottotitolo else ""
    st.markdown(
        f'<div class="du-sezione"><span class="du-titolo">{titolo}</span>{sotto}</div>',
        unsafe_allow_html=True,
    )


def mostra_foto_bici() -> None:
    """Foto della Giant in dashboard; se il file manca, non mostra nulla."""
    percorso = os.path.join(os.path.dirname(os.path.abspath(__file__)), "TCR.png")
    if not os.path.exists(percorso):
        percorso = "TCR.png"
    if os.path.exists(percorso):
        st.image(percorso, caption="La mia Giant TCR", width=360)


def stile_grafico(fig: go.Figure) -> go.Figure:
    """Sfondo trasparente e testi chiari, coerenti col tema scuro."""
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=COLORE_TESTO),
    )
    fig.update_xaxes(gridcolor="rgba(148,163,184,.15)", zerolinecolor="rgba(148,163,184,.25)")
    fig.update_yaxes(gridcolor="rgba(148,163,184,.15)", zerolinecolor="rgba(148,163,184,.25)")
    return fig


# --- Configurazione e login -------------------------------------------------

SECRETS_ATTESI = {
    "intervals": ["api_key", "athlete_id"],
    "supabase": ["url", "key"],
    "auth": ["password"],
}


def secrets_mancanti() -> list[str]:
    mancanti = []
    for sezione, chiavi in SECRETS_ATTESI.items():
        for chiave in chiavi:
            try:
                valore = st.secrets[sezione][chiave]
            except Exception:
                valore = None
            if not valore or str(valore).startswith("INSERISCI"):
                mancanti.append(f"{sezione}.{chiave}")
    return mancanti


def richiedi_configurazione() -> bool:
    """True se tutto è configurato; altrimenti mostra le istruzioni e False."""
    mancanti = secrets_mancanti()
    if not mancanti:
        return True
    st.error("⚙️ Configurazione incompleta: mancano alcuni secrets.")
    st.markdown(
        "Per avviare l'app crea il file `.streamlit/secrets.toml` "
        "e compila questi valori (formato in cima a questo file):\n\n"
        + "\n".join(f"- `{m}`" for m in mancanti)
        + "\n\nSu Streamlit Cloud gli stessi valori vanno incollati in "
        "**Settings → Secrets** dell'app."
    )
    return False


def login() -> bool:
    """Login semplice con la password dei secrets. True se autenticato."""
    if st.session_state.get("autenticato"):
        with st.sidebar:
            st.success("Accesso effettuato")
            if st.button("Esci"):
                st.session_state["autenticato"] = False
                st.rerun()
        return True
    st.subheader("🔐 Accesso riservato")
    with st.form("form_login"):
        password = st.text_input("Password", type="password")
        if st.form_submit_button("Entra"):
            if password and password == str(st.secrets["auth"]["password"]):
                st.session_state["autenticato"] = True
                st.rerun()
            st.error("Password errata.")
    return False


# --- Navigazione tra sezioni ------------------------------------------------
# Il widget radio della barra laterale ha key="sezione": Streamlit vieta di
# assegnare st.session_state["sezione"] dopo che il widget è stato creato
# (StreamlitWidgetAlreadyInstantiatedError). Per cambiare sezione da un
# pulsante si imposta quindi una destinazione "in attesa", che main() applica
# a session_state["sezione"] PRIMA di creare il widget, al rerun successivo.

SEZIONI = ["🚴 Uscite", "🗺️ Mappa"]


def vai_a_sezione(sezione: str) -> None:
    """Richiede il passaggio a un'altra sezione al prossimo rerun."""
    st.session_state["sezione_in_attesa"] = sezione


# --- Selezione barra nel grafico per periodo --------------------------------
# Cliccando una barra blu dell'analisi grafica, la barra resta evidenziata e
# sotto il grafico compaiono i risultati di quel periodo. La selezione
# arriva dagli eventi Plotly di st.plotly_chart (on_select="rerun").

def fine_periodo(inizio: date, aggregazione: str) -> date:
    """Ultimo giorno del periodo che inizia in `inizio`."""
    if aggregazione == "Settimanale":
        return inizio + timedelta(days=6)
    if aggregazione == "Mensile":
        if inizio.month == 12:
            return date(inizio.year, 12, 31)
        return date(inizio.year, inizio.month + 1, 1) - timedelta(days=1)
    if aggregazione == "Annuale":
        return date(inizio.year, 12, 31)
    return inizio


def etichetta_periodo(inizio: date, aggregazione: str) -> str:
    """Etichetta leggibile del periodo, es. '05/01/2026 – 11/01/2026'."""
    fine = fine_periodo(inizio, aggregazione)
    if fine == inizio:
        return inizio.strftime("%d/%m/%Y")
    return f"{inizio.strftime('%d/%m/%Y')} – {fine.strftime('%d/%m/%Y')}"


def periodo_da_selezione(evento, periodi_iso: list[str]) -> str | None:
    """Periodo (ISO) della barra cliccata, o None se nessuna selezione.

    Robusto rispetto alle varianti di formato dell'evento Plotly/Streamlit:
    prova customdata, poi indice del punto, poi valore x.
    """
    if evento is None:
        return None
    selezione = getattr(evento, "selection", None)
    if selezione is None and isinstance(evento, dict):
        selezione = evento.get("selection")
    if selezione is None:
        return None
    punti = getattr(selezione, "points", None)
    if punti is None and isinstance(selezione, dict):
        punti = selezione.get("points")
    if not punti:
        return None
    punto = punti[0]
    if not isinstance(punto, dict):
        punto = vars(punto) if hasattr(punto, "__dict__") else {}
    # 1) customdata: contiene la data ISO di inizio periodo della barra.
    custom = punto.get("customdata")
    if isinstance(custom, (list, tuple)):
        custom = custom[0] if custom else None
    if custom is not None and str(custom)[:10] in periodi_iso:
        return str(custom)[:10]
    # 2) indice del punto nella serie.
    for chiave in ("point_index", "pointIndex", "point_number", "pointNumber"):
        indice = punto.get(chiave)
        if isinstance(indice, int) and 0 <= indice < len(periodi_iso):
            return periodi_iso[indice]
    # 3) valore x (data del periodo).
    x = punto.get("x")
    if x is not None and str(x)[:10] in periodi_iso:
        return str(x)[:10]
    return None


# --- Utilità ----------------------------------------------------------------

def secondi_in_hms(secondi) -> str:
    try:
        totale = int(float(secondi or 0))
    except (TypeError, ValueError):
        totale = 0
    ore, resto = divmod(totale, 3600)
    minuti, sec = divmod(resto, 60)
    return f"{ore:02d}:{minuti:02d}:{sec:02d}"


def numero(valore, default=0.0) -> float:
    try:
        if valore is None or valore == "":
            return default
        return float(valore)
    except (TypeError, ValueError):
        return default


NOMI_MESI = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno",
             "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"]


def sposta_mese(anno: int, mese: int, delta: int) -> tuple[int, int]:
    """Sposta (anno, mese) di delta mesi, gestendo il cambio d'anno."""
    totale = anno * 12 + (mese - 1) + delta
    return totale // 12, totale % 12 + 1


def riepilogo_uscite_per_giorno(df: pd.DataFrame) -> dict:
    """{data: {uscite, km, dplus, principale_*}} dalle attività Intervals.

    L'uscita principale del giorno è la più lunga: è quella che viene
    preparata per la pagina Mappa cliccando il giorno sul calendario.
    """
    riepilogo: dict = {}
    if df is None or df.empty or "data" not in df.columns:
        return riepilogo
    for _, riga in df.iterrows():
        giorno = riga.get("data")
        if giorno is None or pd.isna(giorno):
            continue
        voce = riepilogo.setdefault(giorno, {
            "uscite": 0, "km": 0.0, "dplus": 0.0,
            "principale_id": None, "principale_titolo": "",
            "principale_km": -1.0,
        })
        km_riga = numero(riga.get("distance")) / 1000
        voce["uscite"] += 1
        voce["km"] += km_riga
        voce["dplus"] += numero(riga.get("total_elevation_gain"))
        if km_riga > voce["principale_km"] and riga.get("id") is not None:
            voce["principale_km"] = km_riga
            voce["principale_id"] = str(riga.get("id"))
            voce["principale_titolo"] = str(riga.get("name") or "Uscita senza titolo")
    return riepilogo


def id_numerico(activity_id) -> str:
    """Intervals a volte usa id con prefisso: tiene solo le cifre."""
    cifre = "".join(c for c in str(activity_id) if c.isdigit())
    return cifre or str(activity_id)

# --- Intervals.icu ----------------------------------------------------------

BASE = "https://intervals.icu/api/v1"
TIMEOUT = 30


def _auth():
    return ("API_KEY", str(st.secrets["intervals"]["api_key"]).strip())


def _athlete_id() -> str:
    return str(st.secrets["intervals"]["athlete_id"]).strip()


def _get(percorso: str, params: dict | None = None):
    risposta = requests.get(f"{BASE}{percorso}", auth=_auth(), params=params, timeout=TIMEOUT)
    risposta.raise_for_status()
    return risposta.json()


@st.cache_data(ttl=600, show_spinner=False)
def attivita(inizio: date, fine: date) -> pd.DataFrame:
    """Attività nel periodo, come DataFrame (vuoto se nessuna)."""
    dati = _get(
        f"/athlete/{_athlete_id()}/activities",
        {"oldest": inizio.isoformat(), "newest": fine.isoformat(), "iw": True},
    )
    if not dati:
        return pd.DataFrame()
    df = pd.DataFrame(dati)
    for colonna in ("distance", "total_elevation_gain", "moving_time"):
        if colonna not in df.columns:
            df[colonna] = 0
        df[colonna] = pd.to_numeric(df[colonna], errors="coerce").fillna(0)
    if "name" not in df.columns:
        df["name"] = "Uscita senza titolo"
    df["name"] = df["name"].fillna("Uscita senza titolo")
    if "start_date_local" in df.columns:
        df["data"] = pd.to_datetime(df["start_date_local"], errors="coerce").dt.date
    return df


@st.cache_data(ttl=600, show_spinner=False)
def wellness(giorno: date) -> dict:
    dati = _get(
        f"/athlete/{_athlete_id()}/wellness",
        {"oldest": giorno.isoformat(), "newest": giorno.isoformat()},
    )
    return dati[0] if dati else {}


@st.cache_data(ttl=3600, show_spinner=False)
def streams(activity_id: str) -> list:
    """Flussi (GPS, potenza, ecc.) di una attività; prova id numerico e originale."""
    for candidato in dict.fromkeys([id_numerico(activity_id), str(activity_id)]):
        try:
            return _get(f"/activity/{candidato}/streams")
        except requests.HTTPError as errore:
            if errore.response is None or errore.response.status_code != 404:
                raise
    return []


def rinomina(activity_id: str, nuovo_nome: str) -> bool:
    for candidato in dict.fromkeys([str(activity_id), id_numerico(activity_id)]):
        risposta = requests.put(
            f"{BASE}/activity/{candidato}",
            auth=_auth(),
            json={"name": nuovo_nome},
            timeout=TIMEOUT,
        )
        if risposta.status_code == 200:
            attivita.clear()
            return True
        if risposta.status_code != 404:
            risposta.raise_for_status()
    return False


def coordinate_gps(elenco_streams: list) -> tuple[list[float], list[float]]:
    """Estrae latitudini/longitudini dal flusso latlng, nei due formati noti."""
    for stream in elenco_streams or []:
        if not isinstance(stream, dict) or stream.get("type") not in ("latlng", "lating"):
            continue
        lat_data = stream.get("data") or []
        lon_data = stream.get("data2") or []
        punti = []
        if lon_data and len(lat_data) == len(lon_data):
            punti = [(lat, lon) for lat, lon in zip(lat_data, lon_data) if lat is not None and lon is not None]
        else:
            punti = [
                (p[0], p[1])
                for p in lat_data
                if isinstance(p, (list, tuple)) and len(p) >= 2 and p[0] is not None and p[1] is not None
            ]
        return [float(p[0]) for p in punti], [float(p[1]) for p in punti]
    return [], []

# --- Supabase ---------------------------------------------------------------

COLONNE_MANUTENZIONI = ["id", "componente", "data", "km_intervento", "note"]
@st.cache_resource
def client():
    return create_client(str(st.secrets["supabase"]["url"]), str(st.secrets["supabase"]["key"]))


# --- Manutenzioni -----------------------------------------------------------

def carica_manutenzioni() -> pd.DataFrame:
    risposta = client().table("manutenzioni_bici").select("*").order("data", desc=True).execute()
    df = pd.DataFrame(risposta.data or [], columns=COLONNE_MANUTENZIONI)
    if not df.empty:
        df["componente"] = df["componente"].fillna("").astype(str)
        df["note"] = df["note"].fillna("").astype(str)
        df["km_intervento"] = pd.to_numeric(df["km_intervento"], errors="coerce").fillna(0)
    return df


def aggiungi_manutenzione(componente: str, data_iso: str, km: float, note: str) -> None:
    client().table("manutenzioni_bici").insert(
        {"componente": componente, "data": data_iso, "km_intervento": float(km), "note": note}
    ).execute()


def elimina_manutenzioni(ids: list) -> None:
    client().table("manutenzioni_bici").delete().in_("id", ids).execute()


# --- Mappa e GPX ------------------------------------------------------------

TILE_SATELLITE = "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"
TILE_ETICHETTE = "https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}"


def mostra_mappa(lats: list[float], lons: list[float], altezza: int = 500, chiave: str = "mappa") -> None:
    stile = st.selectbox(
        "Stile mappa",
        ["Stradale (OpenStreetMap)", "Satellite (ArcGIS)"],
        key=f"stile_{chiave}",
        label_visibility="collapsed",
    )
    fig = go.Figure()
    fig.add_trace(go.Scattermap(lat=lats, lon=lons, mode="lines",
                                line=dict(width=4, color=COLORE_ARANCIO), name="Tracciato"))
    fig.add_trace(go.Scattermap(lat=[lats[0], lats[-1]], lon=[lons[0], lons[-1]], mode="markers",
                                marker=dict(size=11, color=["green", "red"]),
                                text=["Partenza", "Arrivo"], name="Marker"))
    config_mappa = dict(
        style="open-street-map",
        center=dict(lat=sum(lats) / len(lats), lon=sum(lons) / len(lons)),
        zoom=11,
    )
    if "Satellite" in stile:
        config_mappa["style"] = "white-bg"
        config_mappa["layers"] = [
            {"sourcetype": "raster", "source": [TILE_SATELLITE], "below": "traces"},
            {"sourcetype": "raster", "source": [TILE_ETICHETTE], "below": "traces"},
        ]
    fig.update_layout(map=config_mappa, margin=dict(l=0, r=0, t=0, b=0),
                      height=altezza, showlegend=False)
    st.plotly_chart(fig, use_container_width=True,
                    config={"scrollZoom": True, "displaylogo": False,
                            "displayModeBar": False})

def mostra_mappa_e_profilo_sincronizzati(punti: list[dict]) -> None:
    """Mappa Leaflet + profilo altimetrico Plotly sincronizzati.

    La mappa usa Leaflet (traccia polyline sempre visibile sopra i tile,
    marker spostato con setLatLng: leggero e fluido). Il profilo
    altimetrico è una striscia overlay nella parte più bassa della
    mappa stessa: muovendosi lì (hover, tocco o click) il marker segue
    sul tracciato. Plotly con hovermode "x unified": passando il
    cursore in QUALSIASI punto della striscia, anche lontano dalla
    curva, la linea guida segue il cursore. Distanza, quota e D+
    (dislivello positivo cumulato fino al punto) si leggono in un
    unico riquadro fisso in alto a destra sulla mappa (niente tooltip
    duplicati su profilo o tracciato).
    Aggiornamenti limitati da requestAnimationFrame e solo se il punto
    cambia: niente ridisegni completi, niente rerun Streamlit.
    Funziona anche al contrario (hover sul tracciato) e al tocco.
    """
    # D+ cumulato calcolato sui punti completi, prima della riduzione:
    # somma dei soli incrementi positivi di quota fino a ogni punto.
    dplus_cumulato = 0.0
    quota_precedente = None
    punti_con_dplus = []
    for punto in punti:
        quota = float(punto["quota"])
        if quota_precedente is not None:
            dplus_cumulato += max(0.0, quota - quota_precedente)
        quota_precedente = quota
        punti_con_dplus.append({**punto, "dplus": round(dplus_cumulato, 1)})
    punti = punti_con_dplus
    # Range assi calcolati UNA volta sui punti completi, prima della
    # riduzione: la striscia altimetrica deve restare perfettamente
    # ferma mentre il cursore si sposta. Senza range fissi Plotly
    # ricalcola autorange e margini a ogni restyle del marker, e il
    # grafico "fluttua" sotto il cursore. Piccolo padding ai bordi.
    km_valori = [float(p["km"]) for p in punti]
    quota_valori = [float(p["quota"]) for p in punti]
    km_min, km_max = min(km_valori), max(km_valori)
    quota_min, quota_max = min(quota_valori), max(quota_valori)
    pad_km = max(0.1, (km_max - km_min) * 0.02)
    pad_quota = max(10.0, (quota_max - quota_min) * 0.08)
    range_x = [round(km_min - pad_km, 3), round(km_max + pad_km, 3)]
    range_y = [round(quota_min - pad_quota, 1), round(quota_max + pad_quota, 1)]
    # Riduce i punti per fluidità mantenendo primo e ultimo.
    massimo = 1500
    if len(punti) > massimo:
        passo = (len(punti) - 1) / (massimo - 1)
        punti = [punti[round(i * passo)] for i in range(massimo)]
    dati = json.dumps(punti).replace("</", "<\\/")
    html = """
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<div style="font-family:system-ui,sans-serif;color:#e5e7eb">
  <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:6px">
    <button id="btn-stradale" type="button" class="attivo">Stradale</button>
    <button id="btn-satellite" type="button">Satellite</button>
    <span style="color:#94a3b8;font-size:13px">Passa sulla linea altimetrica in basso o sul tracciato:
      distanza, quota e D+ compaiono nel riquadro in alto a destra sulla mappa.</span>
  </div>
  <div style="position:relative">
    <div id="mappa" style="width:100%;height:700px;border-radius:12px;z-index:0"></div>
    <div id="lettura-cursore" aria-live="polite" style="position:absolute;top:10px;right:10px;z-index:1000;pointer-events:none;background:rgba(15,23,42,.88);border:1px solid #f97316;border-radius:10px;padding:8px 12px;color:#f8fafc;font-size:15px;line-height:1.45;box-shadow:0 2px 10px rgba(0,0,0,.45)">
      <div>Distanza <strong id="lettura-km">-- km</strong></div>
      <div>Quota <strong id="lettura-quota">-- m</strong></div>
      <div>D+ <strong id="lettura-dplus">-- m</strong></div>
    </div>
    <div id="striscia-profilo" style="position:absolute;left:10px;right:10px;bottom:10px;z-index:1000;background:rgba(15,23,42,.82);border:1px solid rgba(249,115,22,.65);border-radius:10px;padding:4px 8px 0;box-shadow:0 2px 10px rgba(0,0,0,.45)">
      <div style="color:#fdba74;font-size:12px;font-weight:600;letter-spacing:.02em">⛰️ Profilo altimetrico — passa o tocca sulla linea</div>
      <div id="profilo" style="width:100%;height:138px"></div>
    </div>
  </div>
</div>
<style>
  button{background:#1e293b;color:#e5e7eb;border:1px solid #475569;border-radius:8px;
    padding:6px 14px;cursor:pointer;font-size:14px}
  button:hover{border-color:#f97316}
  button.attivo{border-color:#f97316;color:#fdba74}
  /* Niente finestra Plotly sul profilo: la lettura sta solo nel
     riquadro in alto a destra sulla mappa. Linea guida ed eventi
     hover restano attivi. */
  .hoverlayer{display:none}
  /* Niente banner funzioni Plotly (zoom/pan/download) sul profilo:
     displayModeBar è già false nella config, questo è il secondo
     lucchetto se Plotly lo ricreasse comunque. */
  .modebar{display:none}
  /* Striscia a geometria fissa: niente ridimensionamenti mentre
     il cursore si muove. */
  #striscia-profilo{box-sizing:border-box}
  #profilo{height:138px;overflow:hidden}
  /* Attribuzione Leaflet sopra la striscia altimetrica. */
  .leaflet-control-attribution{margin-bottom:168px;background:rgba(15,23,42,.65)!important;color:#cbd5e1!important}
  .leaflet-control-attribution a{color:#fdba74!important}
</style>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
<script>
const punti = __DATI__;
const indici = punti.map((p, i) => i);
const profilo = document.getElementById('profilo');

// --- Mappa Leaflet: traccia sopra i tile, marker leggero ---
const mappa = L.map('mappa', {scrollWheelZoom:true});
const tileStradale = L.tileLayer(
  'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
  {maxZoom:19, attribution:'© OpenStreetMap'});
const tileSatellite = L.layerGroup([
  L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    {maxZoom:19, attribution:'Esri'}),
  L.tileLayer('https://services.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
    {maxZoom:19})
]);
tileStradale.addTo(mappa);
const coordinate = punti.map(p => [p.lat, p.lon]);
// Contorno bianco sotto e linea arancione sopra: traccia sempre leggibile.
L.polyline(coordinate, {color:'#ffffff', weight:8, opacity:0.85}).addTo(mappa);
const tracciato = L.polyline(coordinate,
  {color:'#f97316', weight:5, opacity:1}).addTo(mappa);
L.circleMarker(coordinate[0], {radius:7, color:'#ffffff', weight:2,
  fillColor:'green', fillOpacity:1}).addTo(mappa);
L.circleMarker(coordinate[coordinate.length-1], {radius:7, color:'#ffffff',
  weight:2, fillColor:'red', fillOpacity:1}).addTo(mappa);
const cursore = L.circleMarker(coordinate[0], {radius:9, color:'#ffffff',
  weight:3, fillColor:'#3b82f6', fillOpacity:1}).addTo(mappa);
mappa.fitBounds(tracciato.getBounds(),
  {paddingTopLeft:[24,24], paddingBottomRight:[24,190]});

// --- Profilo altimetrico Plotly: linea guida, lettura sulla mappa ---
Plotly.newPlot(profilo, [
  {type:'scatter', mode:'lines', name:'Profilo',
   x:punti.map(p => p.km), y:punti.map(p => p.quota),
   fill:'tozeroy', fillcolor:'rgba(249,115,22,.25)',
   line:{color:'#f97316', width:2}, customdata:indici,
   hovertemplate:'Distanza %{x:.2f} km<br>Quota %{y:.0f} m<extra></extra>'},
  {type:'scatter', mode:'markers', name:'Punto selezionato',
   x:[punti[0].km], y:[punti[0].quota],
   marker:{size:13, color:'#3b82f6', line:{color:'#ffffff', width:2}},
   customdata:[0], hoverinfo:'skip'}
], {
  // "x unified": linea guida leggibile in qualsiasi punto, anche
  // lontano dalla curva; la finestra Plotly è nascosta via CSS e il
  // marker ha hoverinfo skip: distanza/quota solo nel riquadro mappa.
  hovermode:'x unified',
  hoverlabel:{bgcolor:'#0f172a', bordercolor:'#f97316',
              font:{color:'#ffffff', size:15}},
  // Grafico inchiodato: range fissi dai dati completi, autorange
  // spento, assi non zoomabili/spostabili, margini fissi senza
  // automargin e nessuna transizione. Così il restyle del solo
  // marker non può riscalare né spostare la striscia sotto il cursore.
  dragmode:false,
  transition:{duration:0},
  xaxis:{title:{text:'Distanza (km)', font:{size:11, color:'#cbd5e1'}, standoff:4},
         color:'#e5e7eb', tickfont:{size:11}, gridcolor:'rgba(148,163,184,.18)',
         range:__RANGE_X__, autorange:false, fixedrange:true,
         automargin:false, nticks:6,
         showspikes:true, spikemode:'across+toaxis', spikesnap:'cursor',
         spikethickness:2, spikecolor:'#ffffff', spikedash:'solid'},
  yaxis:{title:{text:'Quota (m)', font:{size:11, color:'#cbd5e1'}, standoff:4},
         color:'#e5e7eb', tickfont:{size:11}, gridcolor:'rgba(148,163,184,.18)',
         range:__RANGE_Y__, autorange:false, fixedrange:true,
         automargin:false, nticks:4},
  margin:{l:52, r:12, t:6, b:36, pad:0}, showlegend:false,
  paper_bgcolor:'rgba(0,0,0,0)', plot_bgcolor:'rgba(15,23,42,.25)'
}, {displaylogo:false, displayModeBar:false, responsive:true,
    scrollZoom:false, doubleClick:false});

// --- Sincronia fluida: un aggiornamento per frame, solo se cambia ---
let indiceCorrente = -1;
let indiceInAttesa = null;
let frameRichiesto = false;
function applicaEvidenziazione() {
  frameRichiesto = false;
  const i = indiceInAttesa;
  indiceInAttesa = null;
  if (i === null || i === indiceCorrente || !punti[i]) return;
  indiceCorrente = i;
  const p = punti[i];
  cursore.setLatLng([p.lat, p.lon]);
  document.getElementById('lettura-km').textContent =
    p.km.toFixed(2) + ' km';
  document.getElementById('lettura-quota').textContent =
    Math.round(p.quota) + ' m';
  document.getElementById('lettura-dplus').textContent =
    Math.round(p.dplus) + ' m';
  Plotly.restyle(profilo, {x:[[p.km]], y:[[p.quota]], customdata:[[i]]}, [1]);
}
function evidenzia(i) {
  if (i === undefined || i === null || !punti[i] || i === indiceCorrente) return;
  indiceInAttesa = i;
  if (!frameRichiesto) {
    frameRichiesto = true;
    requestAnimationFrame(applicaEvidenziazione);
  }
}
function daEvento(evento) {
  if (!evento || !evento.points || !evento.points.length) return;
  const punto = evento.points[0];
  evidenzia(punto.customdata !== undefined ? punto.customdata : punto.pointIndex);
}
profilo.on('plotly_hover', daEvento);
profilo.on('plotly_click', daEvento);

// Hover/tocco sul tracciato: punto più vicino, lettura nel riquadro mappa.
function puntoPiuVicino(latlng) {
  const cosLat = Math.cos(latlng.lat * Math.PI / 180);
  let migliore = 0, distanzaMinima = Infinity;
  for (let i = 0; i < punti.length; i++) {
    const dLat = punti[i].lat - latlng.lat;
    const dLon = (punti[i].lon - latlng.lng) * cosLat;
    const d = dLat * dLat + dLon * dLon;
    if (d < distanzaMinima) { distanzaMinima = d; migliore = i; }
  }
  return migliore;
}
tracciato.on('mousemove', function(e) {
  evidenzia(puntoPiuVicino(e.latlng));
});
tracciato.on('click', function(e) {
  evidenzia(puntoPiuVicino(e.latlng));
});
evidenzia(0);

const btnStradale = document.getElementById('btn-stradale');
const btnSatellite = document.getElementById('btn-satellite');
btnStradale.onclick = function() {
  mappa.removeLayer(tileSatellite);
  tileStradale.addTo(mappa);
  tracciato.bringToFront(); cursore.bringToFront();
  btnStradale.classList.add('attivo'); btnSatellite.classList.remove('attivo');
};
btnSatellite.onclick = function() {
  mappa.removeLayer(tileStradale);
  tileSatellite.addTo(mappa);
  tracciato.bringToFront(); cursore.bringToFront();
  btnSatellite.classList.add('attivo'); btnStradale.classList.remove('attivo');
};
</script>
"""
    html = (html.replace("__DATI__", dati)
                .replace("__RANGE_X__", json.dumps(range_x))
                .replace("__RANGE_Y__", json.dumps(range_y)))
    components.html(html, height=790, scrolling=False)

def gpx(titolo: str, lats: list[float], lons: list[float]) -> bytes:
    righe = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<gpx version="1.1" creator="Diario Uscite" xmlns="http://www.topografix.com/GPX/1/1">',
        "  <trk>",
        f"    <name>{saxutils.escape(titolo)}</name>",
        "    <trkseg>",
    ]
    righe += [f'      <trkpt lat="{lat}" lon="{lon}"></trkpt>' for lat, lon in zip(lats, lons)]
    righe += ["    </trkseg>", "  </trk>", "</gpx>"]
    return "\n".join(righe).encode("utf-8")


def nome_file_sicuro(titolo: str) -> str:
    pulito = "".join(c for c in titolo if c.isalnum() or c in (" ", "_", "-")).strip().replace(" ", "_")
    return pulito or "tracciato"

# --- Sezioni (ex pagine, ora funzioni nello stesso file) -------------------

def pagina_uscite() -> None:
    # Contenitore con chiave: su smartphone il CSS impila titolo e foto
    # (foto sotto, intera e centrata con margini) senza schiacciarli.
    with st.container(key="du_intestazione_uscite"):
        col_titolo, col_foto = st.columns([3, 2])
        with col_titolo:
            titolo_sezione("🚴 Uscite da Intervals.icu", "panoramica, archivio, grafici e forma")
        with col_foto:
            mostra_foto_bici()
    def totali(df: pd.DataFrame) -> tuple[float, int, float, int]:
        if df.empty:
            return 0.0, 0, 0, 0
        return (
            round(df["distance"].sum() / 1000, 2),
            int(df["total_elevation_gain"].sum()),
            df["moving_time"].sum(),
            len(df),
        )


    def mostra_totali(df: pd.DataFrame) -> None:
        km, dislivello, secondi, quante = totali(df)
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Km totali", f"{km:,.2f} km")
        col2.metric("D+ totale", f"{dislivello:,} m")
        col3.metric("Ore in sella", secondi_in_hms(secondi))
        col4.metric("Uscite", str(quante))


    def dettaglio_mappa(activity_id: str, titolo: str, chiave: str) -> None:
        try:
            lats, lons = coordinate_gps(streams(activity_id))
        except Exception as errore:
            st.error(f"Errore nel recupero del tracciato: {errore}")
            return
        if not lats:
            st.warning("Nessuna coordinata GPS valida per questa uscita.")
            return
        mostra_mappa(lats, lons, altezza=450, chiave=chiave)
        st.download_button(
            "📥 Scarica tracciato GPX",
            data=gpx(titolo, lats, lons),
            file_name=f"{nome_file_sicuro(titolo)}.gpx",
            mime="application/gpx+xml",
            key=f"gpx_{chiave}",
        )


    # --- 1. Panoramica: totali dal selettore data e forma del giorno ---------
    data_inizio_stat = st.date_input("Conta le uscite dal", value=date(2025, 11, 15), key="inizio_stat")
    try:
        with st.spinner("Sincronizzazione da Intervals.icu..."):
            df_totale = attivita(data_inizio_stat, date.today())
    except Exception as errore:
        st.error(f"Errore di connessione a Intervals.icu: {errore}")
        st.stop()

    if df_totale.empty:
        st.info("Nessuna attività trovata da quella data.")
    else:
        # Statistiche totali subito sotto il selettore "Conta le uscite dal":
        # si riferiscono proprio a quella data, il legame deve essere evidente.
        titolo_sezione("🏁 Statistiche totali",
                       f"uscite contate dal {data_inizio_stat.strftime('%d/%m/%Y')}")
        mostra_totali(df_totale)

        # Forma del giorno in evidenza (dettagli completi più sotto).
        titolo_sezione("🎯 Forma del giorno", "CTL · ATL · TSB da Intervals.icu")
        try:
            w_oggi = wellness(date.today())
        except Exception:
            w_oggi = {}
        ctl_oggi = numero(w_oggi.get("ctl"))
        atl_oggi = numero(w_oggi.get("atl"))
        tsb_oggi = ctl_oggi - atl_oggi
        if ctl_oggi or atl_oggi:
            lettura = ("riposato" if tsb_oggi > 5 else
                       "in equilibrio" if tsb_oggi >= -10 else
                       "sotto carico" if tsb_oggi >= -30 else "carico molto alto")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Fitness (CTL)", f"{ctl_oggi:.0f}", help="Forma di fondo, media 42 giorni.")
            c2.metric("Fatica (ATL)", f"{atl_oggi:.0f}", help="Fatica recente, media 7 giorni.")
            c3.metric("Form (TSB)", f"{tsb_oggi:+.0f}", help="CTL − ATL: positivo = riposato.")
            c4.metric("Lettura", lettura)
        else:
            st.caption("Parametri di forma di oggi non ancora disponibili su Intervals.icu; "
                       "vedi il dettaglio in fondo alla pagina.")

    titolo_sezione("🔧 Manutenzioni bici", "usura componenti e registro interventi")
    try:
        df_manutenzioni = carica_manutenzioni()
    except Exception as errore:
        st.error(f"Errore di caricamento manutenzioni da Supabase: {errore}")
        df_manutenzioni = pd.DataFrame(columns=["id", "componente", "data", "km_intervento", "note"])

    if not df_manutenzioni.empty:
        df_vista = df_manutenzioni.copy()
        df_vista.insert(0, "Seleziona", False)
        df_editato = st.data_editor(
            df_vista,
            use_container_width=True,
            hide_index=True,
            disabled=["id", "componente", "data", "km_intervento", "note"],
            column_config={"id": None, "componente": "Componente", "data": "Data",
                           "km_intervento": "Km intervento", "note": "Note"},
            key="editor_manutenzioni",
        )
        if st.button("🗑️ Elimina selezionate"):
            ids = df_editato.loc[df_editato["Seleziona"], "id"].dropna().tolist()
            if ids:
                elimina_manutenzioni(ids)
                st.success("Manutenzioni eliminate.")
                st.rerun()
            st.warning("Nessuna riga selezionata.")

        # Barra di usura per componente: km percorsi dall'ultimo intervento
        # rispetto a una soglia indicativa di controllo/sostituzione.
        soglie_km = {"Cambio Catena": 3000, "Cambio Pastiglie": 5000,
                     "Copertoni": 6000, "Altro": 3000}
        km_registrati = (round(df_totale["distance"].sum() / 1000, 2)
                         if not df_totale.empty else 0.0)
        if km_registrati:
            st.markdown("##### Usura dall'ultimo intervento")
            ultimi = (df_manutenzioni.sort_values("data")
                      .groupby("componente", as_index=False).last())
            colonne_usura = st.columns(max(1, min(4, len(ultimi))))
            for indice, (_, riga) in enumerate(ultimi.iterrows()):
                componente_u = str(riga["componente"])
                soglia = soglie_km.get(componente_u, 3000)
                km_da = max(0.0, km_registrati - numero(riga["km_intervento"]))
                quota = min(1.0, km_da / soglia) if soglia else 0.0
                with colonne_usura[indice % len(colonne_usura)]:
                    st.markdown(f"**{componente_u}**")
                    st.progress(quota)
                    st.caption(f"{km_da:,.0f} km dall'ultimo intervento "
                               f"(soglia indicativa {soglia:,} km)")
    else:
        st.info("Nessuna manutenzione registrata.")

    with st.expander("➕ Registra nuovo intervento"):
        with st.form("form_manutenzione"):
            col1, col2, col3 = st.columns(3)
            componente = col1.selectbox("Componente",
                                        ["Cambio Pastiglie", "Cambio Catena", "Copertoni", "Altro"])
            data_intervento = col2.date_input("Data intervento", value=date.today())
            km_auto = 0.0
            if not df_totale.empty and "data" in df_totale.columns:
                km_auto = round(df_totale.loc[df_totale["data"] <= data_intervento, "distance"].sum() / 1000, 2)
            km_intervento = col3.number_input("Km attuati", min_value=0.0, value=float(km_auto),
                                              format="%.2f",
                                              help="Calcolati in automatico fino alla data dell'intervento.")
            note = st.text_input("Note / modello (opzionale)")
            if st.form_submit_button("Salva manutenzione"):
                try:
                    aggiungi_manutenzione(componente, data_intervento.isoformat(), km_intervento, note)
                    st.success("Manutenzione registrata su Supabase.")
                    st.rerun()
                except Exception as errore:
                    st.error(f"Errore durante il salvataggio: {errore}")

    # --- 2. Archivio storico ------------------------------------------------------
    st.markdown("---")
    titolo_sezione("🔍 Archivio uscite", "ricerca, mappa, rinomina e GPX")
    with st.expander("🔍 Archivio storico (periodo, data singola, ricerca per nome)"):
        col1, col2 = st.columns(2)
        inizio = col1.date_input("Data inizio", value=date(date.today().year, 1, 1), key="arch_inizio")
        fine = col2.date_input("Data fine", value=date.today(), key="arch_fine")
        col3, col4 = st.columns(2)
        filtro_nome = col3.text_input("Filtra per nome uscita (opzionale)")
        singola = col4.checkbox("Filtra per una data singola")
        data_singola = st.date_input("Data specifica", value=date.today(), key="arch_singola") if singola else None

        if st.button("🚀 Estrai dati", key="btn_archivio"):
            da, a = (data_singola, data_singola) if data_singola else (inizio, fine)
            try:
                st.session_state["archivio"] = attivita(da, a)
            except Exception as errore:
                st.error(f"Errore di connessione a Intervals.icu: {errore}")

        df_archivio = st.session_state.get("archivio")
        if df_archivio is not None:
            if filtro_nome.strip() and not df_archivio.empty:
                df_archivio = df_archivio[df_archivio["name"].str.contains(filtro_nome.strip(), case=False, na=False)]
            if df_archivio.empty:
                st.info("Nessuna attività corrisponde ai filtri.")
            else:
                mostra_totali(df_archivio)
                for _, act in df_archivio.sort_values("start_date_local", ascending=False).iterrows():
                    act_id = str(act.get("id"))
                    titolo = str(act.get("name"))
                    giorno = str(act.get("start_date_local", ""))[:10]
                    with st.container(border=True):
                        st.markdown(f"### {titolo} ({giorno})")
                        st.write(f"Distanza: **{act['distance'] / 1000:.2f} km** · "
                                 f"D+: **{int(act['total_elevation_gain'])} m** · "
                                 f"Tempo: **{secondi_in_hms(act['moving_time'])}**")
                        col_a, col_b, col_c = st.columns(3)
                        mostra = col_a.toggle("🗺️ Anteprima mappa", key=f"map_{act_id}")
                        if col_b.button("🔍 Pagina mappa", key=f"page_{act_id}"):
                            st.session_state["selected_activity_id"] = act_id
                            st.session_state["selected_activity_title"] = titolo
                            st.session_state["selected_activity_date"] = giorno
                            vai_a_sezione("🗺️ Mappa")
                            st.rerun()
                        with col_c.popover("✏️ Rinomina su Intervals"):
                            nuovo_nome = st.text_input("Nuovo nome", value=titolo, key=f"nome_{act_id}")
                            if st.button("💾 Salva nome", key=f"salva_{act_id}"):
                                if nuovo_nome.strip() and nuovo_nome.strip() != titolo:
                                    try:
                                        if rinomina(act_id, nuovo_nome.strip()):
                                            st.session_state.pop("archivio", None)
                                            st.success("Nome aggiornato su Intervals.")
                                            st.rerun()
                                        st.error("Intervals non ha accettato la rinomina.")
                                    except Exception as errore:
                                        st.error(f"Errore API Intervals: {errore}")
                        if mostra:
                            dettaglio_mappa(act_id, titolo, chiave=f"arch_{act_id}")

    # --- 3. Grafici per periodo ---------------------------------------------------
    st.markdown("---")
    titolo_sezione("📈 Analisi grafica per periodo", "clicca una barra per i risultati")
    with st.expander("📈 Analisi grafica per periodo", expanded=True):
        col1, col2, col3, col4 = st.columns(4)
        g_inizio = col1.date_input("Inizio", value=date(date.today().year, 1, 1), key="graf_inizio")
        g_fine = col2.date_input("Fine", value=date.today(), key="graf_fine")
        # Chiavi stabili: senza, l'identità dei widget dipende dalla
        # posizione nella pagina e può cambiare tra un rerun e l'altro.
        aggregazione = col3.selectbox(
            "Raggruppa per", ["Giornaliero", "Settimanale", "Mensile", "Annuale"],
            index=2, key="graf_aggregazione")
        metrica = col4.selectbox("Dato", ["Km", "D+", "Ore in sella"],
                                key="graf_metrica")
        try:
            df_grafico = attivita(g_inizio, g_fine)
        except Exception as errore:
            st.error(f"Errore nel recupero dati: {errore}")
            df_grafico = pd.DataFrame()

        if df_grafico.empty:
            st.info("Nessuna attività nel periodo selezionato.")
        else:
            df_grafico["Km"] = df_grafico["distance"] / 1000
            df_grafico["D+"] = df_grafico["total_elevation_gain"]
            df_grafico["Ore in sella"] = df_grafico["moving_time"] / 3600
            df_grafico["istante"] = pd.to_datetime(df_grafico["start_date_local"], errors="coerce")
            frequenza = {"Settimanale": "W", "Mensile": "M", "Annuale": "Y"}.get(aggregazione)
            if frequenza:
                df_grafico["periodo"] = df_grafico["istante"].dt.to_period(frequenza).dt.start_time.dt.date
                aggregato = df_grafico.groupby("periodo")[["Km", "D+", "Ore in sella"]].sum().reset_index()
            else:
                df_grafico["periodo"] = df_grafico["istante"].dt.date
                aggregato = df_grafico.groupby("periodo")[["Km", "D+", "Ore in sella"]].sum().reset_index()
            aggregato["Uscite"] = aggregato["periodo"].map(
                df_grafico.groupby("periodo").size()).fillna(0).astype(int)
            periodi_iso = [p.isoformat() for p in aggregato["periodo"]]

            # Se cambiano intervallo o raggruppamento, la vecchia selezione
            # non ha più senso: azzerala cambiando chiave al grafico (così
            # anche la selezione interna di Plotly riparte da zero).
            contesto = f"{g_inizio}|{g_fine}|{aggregazione}"
            if st.session_state.get("graf_contesto") != contesto:
                st.session_state["graf_contesto"] = contesto
                st.session_state["graf_periodo_selezionato"] = None
                st.session_state["graf_firma_rerun"] = None
                st.session_state["graf_versione"] = st.session_state.get("graf_versione", 0) + 1
            selezionato = st.session_state.get("graf_periodo_selezionato")
            if selezionato not in periodi_iso:
                selezionato = None
                st.session_state["graf_periodo_selezionato"] = None

            # Barra selezionata arancione e piena, le altre blu attenuate.
            colori, opacita, bordi, spessori = [], [], [], []
            for iso in periodi_iso:
                if selezionato is None:
                    colori.append(COLORE_BLU); opacita.append(1.0)
                    bordi.append(COLORE_BLU); spessori.append(0)
                elif iso == selezionato:
                    colori.append(COLORE_ARANCIO); opacita.append(1.0)
                    bordi.append("white"); spessori.append(2)
                else:
                    colori.append(COLORE_BLU); opacita.append(0.35)
                    bordi.append(COLORE_BLU); spessori.append(0)
            etichette = [etichetta_periodo(p, aggregazione) for p in aggregato["periodo"]]
            # Dichiara la selezione anche nella figura (selectedpoints):
            # se la figura ridisegnata non la contiene, Plotly la cancella
            # lato browser ed emette un evento vuoto, mentre Streamlit
            # conserva il punto selezionato: i due stati si rincorrono
            # a ogni rerun (loop). Con selectedpoints restano allineati.
            extra_barra = {}
            if selezionato is not None:
                extra_barra = dict(
                    selectedpoints=[periodi_iso.index(selezionato)],
                    selected=dict(marker=dict(color=COLORE_ARANCIO, opacity=1.0)),
                    unselected=dict(marker=dict(opacity=0.35)),
                )
            fig = go.Figure(go.Bar(
                x=aggregato["periodo"], y=aggregato[metrica],
                marker=dict(color=colori, opacity=opacita,
                            line=dict(color=bordi, width=spessori)),
                customdata=[[iso, etichetta, int(uscite)] for iso, etichetta, uscite
                            in zip(periodi_iso, etichette, aggregato["Uscite"])],
                hovertemplate=("%{customdata[1]}<br>" + metrica + ": %{y:,.2f}"
                               "<br>Uscite: %{customdata[2]}<extra></extra>"),
                **extra_barra,
            ))
            fig.update_layout(title=f"Andamento {aggregazione.lower()}: {metrica}",
                              xaxis_title="Periodo", yaxis_title=metrica, height=350,
                              margin=dict(l=20, r=20, t=40, b=20),
                              clickmode="event+select", dragmode=False)
            stile_grafico(fig)
            st.caption("👆 Clicca su una barra blu per evidenziare quel periodo "
                       "e vedere i suoi risultati qui sotto.")
            chiave_grafico = f"grafico_analisi_periodo_{st.session_state.get('graf_versione', 0)}"
            evento = st.plotly_chart(
                fig, use_container_width=True, config={"displaylogo": False},
                on_select="rerun", selection_mode="points", key=chiave_grafico)
            # Se la selezione è cambiata, salvala e ricarica una volta sola:
            # al rerun successivo la barra cliccata viene disegnata evidenziata.
            # Anti-loop: un evento vuoto NON deseleziona (può essere il
            # transitorio emesso da Plotly quando la figura viene ridisegnata
            # con l'evidenziazione; trattarlo come deselezione faceva
            # oscillare selezione<->vuoto con rerun continui, es. passando
            # al raggruppamento mensile). Si deseleziona solo col pulsante
            # "Deseleziona periodo" qui sotto. Inoltre ogni firma di evento
            # (contesto+periodo) può causare al massimo un rerun.
            nuovo_selezionato = periodo_da_selezione(evento, periodi_iso)
            if nuovo_selezionato is not None and nuovo_selezionato != selezionato:
                st.session_state["graf_periodo_selezionato"] = nuovo_selezionato
                selezionato = nuovo_selezionato
                firma = f"{contesto}|{nuovo_selezionato}"
                if st.session_state.get("graf_firma_rerun") != firma:
                    st.session_state["graf_firma_rerun"] = firma
                    st.rerun()

            if selezionato is None:
                st.info("Nessun periodo selezionato: clicca una barra del grafico "
                        "per vedere uscite, km, dislivello e carico di quel periodo.")
            else:
                inizio_sel = date.fromisoformat(selezionato)
                df_sel = df_grafico[df_grafico["periodo"] == inizio_sel].copy()
                st.markdown(f"#### 📌 Risultati del periodo: "
                            f"{etichetta_periodo(inizio_sel, aggregazione)}")
                colonna_carico = next(
                    (c for c in ("icu_training_load", "load") if c in df_sel.columns), None)
                carico = (pd.to_numeric(df_sel[colonna_carico], errors="coerce").fillna(0).sum()
                          if colonna_carico else None)
                colonne = st.columns(5 if carico is not None else 4)
                colonne[0].metric("Uscite", str(len(df_sel)))
                colonne[1].metric("Km totali", f"{df_sel['Km'].sum():,.2f} km")
                colonne[2].metric("D+ totale", f"{int(df_sel['D+'].sum()):,} m")
                colonne[3].metric("Tempo in sella",
                                  secondi_in_hms(df_sel["moving_time"].sum()))
                if carico is not None:
                    colonne[4].metric("Carico (TSS)", f"{carico:,.0f}")
                if df_sel.empty:
                    st.info("Nessuna uscita in questo periodo.")
                else:
                    elenco = pd.DataFrame({
                        "Data": [str(v)[:10] for v in df_sel["start_date_local"]],
                        "Uscita": df_sel["name"].astype(str).values,
                        "Km": (df_sel["distance"] / 1000).round(2).values,
                        "D+ (m)": df_sel["total_elevation_gain"].astype(int).values,
                        "Tempo": [secondi_in_hms(v) for v in df_sel["moving_time"]],
                    })
                    if colonna_carico:
                        elenco["Carico"] = pd.to_numeric(
                            df_sel[colonna_carico], errors="coerce").fillna(0).round(0).astype(int).values
                    st.dataframe(elenco.sort_values("Data", ascending=False),
                                 use_container_width=True, hide_index=True)
                if st.button("✖️ Deseleziona periodo", key="btn_deseleziona_periodo"):
                    st.session_state["graf_periodo_selezionato"] = None
                    st.session_state["graf_firma_rerun"] = None
                    st.session_state["graf_versione"] = st.session_state.get("graf_versione", 0) + 1
                    st.rerun()
            st.markdown("##### Totali complessivi (tutto l'intervallo sopra)")
            mostra_totali(df_grafico)

    # --- 4. Parametri Intervals del giorno ---------------------------------------
    st.markdown("---")
    titolo_sezione("🎯 Parametri Intervals del giorno", "dettaglio completo")
    with st.expander("🎯 Parametri Intervals del giorno", expanded=True):
        # Niente barra/selettore "Giorno": la selezione avviene solo dal
        # calendario qui sotto. Il giorno scelto vive in session_state
        # (non è più la chiave di un widget, quindi la callback può
        # scriverla liberamente prima del rerun).
        giorno = st.session_state.get("giorno_parametri")
        if not isinstance(giorno, date):
            giorno = date.today()
            st.session_state["giorno_parametri"] = giorno
        st.markdown(f"**Giorno selezionato: {giorno.strftime('%d/%m/%Y')}**")

        # Calendario mensile con i giorni di uscita marcati: i giorni con
        # uscite (dai dati Intervals già caricati) sono pulsanti arancioni
        # col solo numero del giorno; cliccandone uno si seleziona quel giorno e, se c'è un'uscita,
        # la pagina Mappa viene preparata con quell'uscita senza aprirsi.
        if "param_cal_mese" not in st.session_state:
            st.session_state["param_cal_mese"] = f"{giorno.year:04d}-{giorno.month:02d}"
        anno_cal, mese_cal = (int(p) for p in st.session_state["param_cal_mese"].split("-"))
        inizio_mese = date(anno_cal, mese_cal, 1)
        fine_mese = date(anno_cal, mese_cal,
                         modulo_calendario.monthrange(anno_cal, mese_cal)[1])
        if inizio_mese >= data_inizio_stat and fine_mese <= date.today():
            df_calendario = df_totale
        else:
            try:
                df_calendario = attivita(inizio_mese, fine_mese)
            except Exception:
                df_calendario = pd.DataFrame()
                st.caption("Uscite di questo mese non recuperabili da Intervals.icu.")
        # Solo il mese mostrato (df_totale può coprire un periodo più lungo).
        uscite_giorno = {
            d: v for d, v in riepilogo_uscite_per_giorno(df_calendario).items()
            if inizio_mese <= d <= fine_mese
        }

        def seleziona_giorno_calendario(giorno_scelto: date, voce: dict | None) -> None:
            # Callback: gira prima del rerun. Seleziona il giorno per i
            # parametri e, se quel giorno c'è un'uscita, prepara la pagina
            # Mappa con l'uscita principale (la più lunga) SENZA aprirla:
            # niente cambio sezione, si resta qui; andando poi su Mappa
            # si troverà già quell'uscita caricata. Giorno senza uscita:
            # la Mappa resta com'era.
            st.session_state["giorno_parametri"] = giorno_scelto
            st.session_state["param_cal_mese"] = (
                f"{giorno_scelto.year:04d}-{giorno_scelto.month:02d}")
            if voce and voce.get("principale_id"):
                st.session_state["selected_activity_id"] = voce["principale_id"]
                st.session_state["selected_activity_title"] = voce["principale_titolo"]
                st.session_state["selected_activity_date"] = giorno_scelto.isoformat()

        # Evidenziazione giorni con uscita su smartphone: CSS generato
        # per le chiavi dei pulsanti di quei giorni (sfondo arancione,
        # bordo chiaro, testo bianco in grassetto); il giorno selezionato
        # ha sfondo blu e doppio bordo, distinto anche se è un'uscita.
        # Classe ripetuta: alza la specificità sopra la regola base
        # (giorni normali scuri) senza dover usare selettori fragili.
        selettori_uscite = ", ".join(
            f".st-key-param_cal_{d.isoformat()}" * 3 + " button"
            for d in uscite_giorno)
        regole_calendario = ""
        if selettori_uscite:
            regole_calendario += (
                f"{selettori_uscite} {{ background: linear-gradient(160deg,#f97316,#c2410c) !important;"
                " color: #ffffff !important; border: 2px solid #fdba74 !important;"
                " font-weight: 800 !important;"
                " box-shadow: 0 0 0 1px rgba(249,115,22,.45), 0 4px 10px rgba(0,0,0,.35) !important; }")
        regole_calendario += (
            f".st-key-param_cal_{giorno.isoformat()}" * 3 + " button {"
            " background: linear-gradient(160deg,#2563eb,#1d4ed8) !important;"
            " color: #ffffff !important; border: 2px solid #ffffff !important;"
            " outline: 2px solid #f97316 !important; outline-offset: 1px;"
            " font-weight: 800 !important; }")
        st.markdown(
            f"<style>@media (max-width: 768px) {{ {regole_calendario} }}</style>",
            unsafe_allow_html=True)

        col_prec, col_titolo_cal, col_succ = st.columns([1, 3, 1])
        if col_prec.button("⬅️ Mese prec.", key="param_cal_prec"):
            a, m = sposta_mese(anno_cal, mese_cal, -1)
            st.session_state["param_cal_mese"] = f"{a:04d}-{m:02d}"
            st.rerun()
        col_titolo_cal.markdown(
            f"#### 📅 {NOMI_MESI[mese_cal - 1]} {anno_cal}")
        if col_succ.button("Mese succ. ➡️", key="param_cal_succ"):
            a, m = sposta_mese(anno_cal, mese_cal, 1)
            st.session_state["param_cal_mese"] = f"{a:04d}-{m:02d}"
            st.rerun()
        st.caption("🟧 Uscita · 🟦 Giorno selezionato. "
                   "Tocca un giorno: vedi i parametri e la Mappa si prepara.")
        intestazioni = st.columns(7)
        for colonna, nome_giorno in zip(
                intestazioni, ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]):
            colonna.markdown(f"**{nome_giorno}**")
        for settimana in modulo_calendario.monthcalendar(anno_cal, mese_cal):
            colonne_giorni = st.columns(7)
            for colonna, numero_giorno in zip(colonne_giorni, settimana):
                if numero_giorno == 0:
                    colonna.write("")
                    continue
                data_cella = date(anno_cal, mese_cal, numero_giorno)
                voce = uscite_giorno.get(data_cella)
                # Etichetta: solo il numero del giorno, ben leggibile anche
                # nella cella stretta dello smartphone. L'uscita la evidenzia
                # lo sfondo arancione, il selezionato lo sfondo blu col bordo;
                # km e D+ restano nel tooltip e nel riepilogo sotto.
                etichetta = str(numero_giorno)
                if voce:
                    aiuto = (f"{voce['uscite']} uscita/e · {voce['km']:.1f} km · "
                             f"D+ {voce['dplus']:.0f} m")
                    if voce.get("principale_id"):
                        aiuto += (f" · Mappa pronta con: {voce['principale_titolo']}"
                                  + (" (uscita più lunga del giorno)"
                                     if voce["uscite"] > 1 else ""))
                else:
                    aiuto = "Nessuna uscita"
                colonna.button(
                    etichetta, key=f"param_cal_{data_cella.isoformat()}",
                    help=aiuto, use_container_width=True,
                    type="primary" if data_cella == giorno else "secondary",
                    on_click=seleziona_giorno_calendario, args=(data_cella, voce))
        totale_mese_km = sum(v["km"] for v in uscite_giorno.values())
        totale_mese_uscite = sum(v["uscite"] for v in uscite_giorno.values())
        st.caption(f"Nel mese: {totale_mese_uscite} uscite · {totale_mese_km:.1f} km · "
                   f"{len(uscite_giorno)} giorni in bici.")
        voce_selezionata = uscite_giorno.get(giorno)
        if voce_selezionata:
            st.caption(f"Giorno selezionato {giorno.strftime('%d/%m/%Y')}: "
                       f"{voce_selezionata['uscite']} uscita/e · "
                       f"{voce_selezionata['km']:.1f} km · "
                       f"D+ {voce_selezionata['dplus']:.0f} m.")
        elif inizio_mese <= giorno <= fine_mese:
            st.caption(f"Giorno selezionato {giorno.strftime('%d/%m/%Y')}: nessuna uscita.")
        try:
            df_giorno = attivita(giorno, giorno)
            dati_wellness = wellness(giorno)
        except Exception as errore:
            st.error(f"Errore di connessione a Intervals.icu: {errore}")
            df_giorno, dati_wellness = pd.DataFrame(), {}

        ctl = numero(dati_wellness.get("ctl"))
        atl = numero(dati_wellness.get("atl"))
        load = intensita = vi = eftp = ef = np_watt = fc_media = 0.0
        if not df_giorno.empty:
            act = df_giorno.sort_values("start_date_local").iloc[-1].to_dict()
            load = numero(act.get("icu_training_load") or act.get("load"))
            eftp = numero(act.get("icu_ftp") or act.get("eftp"), 279.0)
            ctl = numero(act.get("icu_ctl"), ctl) or ctl
            atl = numero(act.get("icu_atl"), atl) or atl
            np_watt = numero(act.get("icu_normalized_watts") or act.get("normalized_watts")
                             or act.get("weighted_average_watts"))
            watt_medi = numero(act.get("icu_average_watts") or act.get("average_watts"))
            fc_media = numero(act.get("icu_average_heartrate") or act.get("average_heartrate"))
            if np_watt == 0:
                np_watt = watt_medi
            intensita = np_watt / eftp if np_watt and eftp else numero(act.get("icu_intensity")) / 100
            vi = numero(act.get("icu_variability_index") or act.get("variability_index"))
            if vi == 0 and np_watt and watt_medi:
                vi = np_watt / watt_medi
            ef = numero(act.get("icu_efficiency_factor") or act.get("efficiency_factor"))
            if ef == 0 and np_watt and fc_media:
                ef = np_watt / fc_media
        tsb = ctl - atl

        def indicatore(titolo: str, valore: float, massimo: float, colore: str,
                       minimo: float = 0.0, formato: str = ".0f") -> go.Figure:
            fig = go.Figure(go.Indicator(
                mode="gauge+number", value=valore, title={"text": f"<b>{titolo}</b>"},
                number={"valueformat": formato},
                gauge={"axis": {"range": [minimo, massimo]}, "bar": {"color": colore}},
            ))
            fig.update_layout(height=220, margin=dict(l=20, r=20, t=50, b=10))
            return stile_grafico(fig)

        st.markdown("### Carico e forma")
        col1, col2, col3 = st.columns(3)
        col1.plotly_chart(indicatore("Fitness (CTL)", ctl, 150, COLORE_BLU),
                          use_container_width=True, config={"displaylogo": False})
        col2.plotly_chart(indicatore("Fatigue (ATL)", atl, 150, COLORE_ARANCIO),
                          use_container_width=True, config={"displaylogo": False})
        col3.plotly_chart(indicatore("Form (TSB)", tsb, 50, "forestgreen" if -30 <= tsb <= -10 else "crimson",
                                     minimo=-50),
                          use_container_width=True, config={"displaylogo": False})
        st.caption("CTL = fitness di fondo (42 giorni) · ATL = fatica recente (7 giorni) · "
                   "TSB = CTL − ATL, positivo = riposato, negativo = sotto carico.")

        st.markdown("### Intensità della sessione")
        col1, col2, col3 = st.columns(3)
        col1.plotly_chart(indicatore("Load / TSS", load, 400, COLORE_BLU),
                          use_container_width=True, config={"displaylogo": False})
        col2.plotly_chart(indicatore("Intensity Factor (IF)", intensita, 1.3, "purple", formato=".2f"),
                          use_container_width=True, config={"displaylogo": False})
        col3.plotly_chart(indicatore("Variability Index (VI)", vi or 1.0, 1.5, "teal",
                                     minimo=1.0, formato=".2f"),
                          use_container_width=True, config={"displaylogo": False})
        st.caption("Load = stress complessivo della sessione · IF = NP/FTP · "
                   "VI = NP/potenza media, 1.0 = pedalata perfettamente regolare.")

        st.markdown("### Performance")
        col1, col2, col3, col4 = st.columns(4)
        col1.plotly_chart(indicatore("eFTP (W)", eftp, 400, "crimson"),
                          use_container_width=True, config={"displaylogo": False})
        col2.plotly_chart(indicatore("Efficiency Factor (EF)", ef, 2.5, "goldenrod", formato=".2f"),
                          use_container_width=True, config={"displaylogo": False})
        col3.plotly_chart(indicatore("Potenza normalizzata (NP)", np_watt, 400, "mediumorchid"),
                          use_container_width=True, config={"displaylogo": False})
        col4.plotly_chart(indicatore("FC media (bpm)", fc_media, 200, "orangered"),
                          use_container_width=True, config={"displaylogo": False})
        st.caption("eFTP = soglia stimata da Intervals · EF = NP/FC media · "
                   "NP = potenza normalizzata · FC media del giorno selezionato.")


def pagina_mappa() -> None:
    activity_id = st.session_state.get("selected_activity_id")
    titolo = st.session_state.get("selected_activity_title", "Dettaglio tracciato")
    giorno = st.session_state.get("selected_activity_date", "")
    titolo_sezione(f"🗺️ {titolo}", giorno)

    if not activity_id:
        st.warning("Nessuna uscita selezionata: vai alla pagina Uscite, apri l'archivio "
                   "storico e premi «Pagina mappa» sull'uscita che vuoi vedere.")
        if st.button("⬅️ Vai alle Uscite"):
            vai_a_sezione("🚴 Uscite")
            st.rerun()
        st.stop()

    try:
        elenco = streams(str(activity_id))
    except Exception as errore:
        st.error(f"Errore nel recupero del tracciato da Intervals.icu: {errore}")
        st.stop()

    lats, lons = coordinate_gps(elenco)
    distanza_m = tempo_s = dislivello_m = 0.0
    serie_distanza: list = []
    serie_altitudine: list = []
    serie_coordinate: list = []
    for stream in elenco or []:
        if not isinstance(stream, dict):
            continue
        dati = [v for v in (stream.get("data") or []) if v is not None]
        if stream.get("type") == "distance" and dati:
            distanza_m = max(dati)
            serie_distanza = stream.get("data") or []
        elif stream.get("type") == "time" and dati:
            tempo_s = max(dati)
        elif stream.get("type") == "altitude" and len(dati) > 1:
            dislivello_m = sum(max(0, dati[i] - dati[i - 1]) for i in range(1, len(dati)))
            serie_altitudine = stream.get("data") or []
        elif stream.get("type") in ("latlng", "lating"):
            # Coordinate grezze con gli indici originali, per allinearle
            # a distanza e quota punto per punto.
            lat_data = stream.get("data") or []
            lon_data = stream.get("data2") or []
            if lon_data and len(lat_data) == len(lon_data):
                serie_coordinate = list(zip(lat_data, lon_data))
            else:
                serie_coordinate = [
                    (p[0], p[1]) if isinstance(p, (list, tuple)) and len(p) >= 2 else (None, None)
                    for p in lat_data
                ]

    col1, col2, col3 = st.columns(3)
    col1.metric("Distanza", f"{distanza_m / 1000:.2f} km" if distanza_m else "N/D")
    col2.metric("Dislivello positivo (D+)", f"{int(dislivello_m)} m" if dislivello_m else "N/D")
    col3.metric("Tempo", secondi_in_hms(tempo_s) if tempo_s else "N/D")
    st.markdown("---")

    # Punti allineati coordinata/distanza/quota per mappa e profilo
    # sincronizzati: il cursore sul profilo evidenzia il punto in mappa.
    punti_sincronizzati = [
        {"lat": float(lat), "lon": float(lon), "km": d / 1000, "quota": float(a)}
        for (lat, lon), d, a in zip(serie_coordinate, serie_distanza, serie_altitudine)
        if lat is not None and lon is not None and d is not None and a is not None
    ]
    if lats and lons:
        st.download_button(
            "📥 Scarica tracciato GPX",
            data=gpx(titolo, lats, lons),
            file_name=f"{nome_file_sicuro(titolo)}.gpx",
            mime="application/gpx+xml",
        )
        if len(punti_sincronizzati) > 1:
            mostra_mappa_e_profilo_sincronizzati(punti_sincronizzati)
        else:
            mostra_mappa(lats, lons, altezza=750, chiave="pagina_mappa")
    else:
        st.warning("Nessun punto di coordinate valido trovato in questo tracciato.")

    st.markdown("---")
    if st.button("⬅️ Torna alle Uscite"):
        vai_a_sezione("🚴 Uscite")
        st.rerun()


# --- Avvio e navigazione interna -------------------------------------------

def main() -> None:
    # "auto": barra laterale aperta su schermi larghi, collassata su
    # smartphone (resta la maniglia per aprire Uscite / Mappa / Esci).
    st.set_page_config(page_title="Diario Uscite", page_icon="🚴", layout="wide",
                       initial_sidebar_state="auto")
    applica_tema()
    intestazione()
    if not richiedi_configurazione():
        st.stop()
    if not login():
        st.stop()
    # Applica l'eventuale cambio sezione richiesto da un pulsante PRIMA di
    # creare il widget radio: solo in questo momento è lecito scrivere in
    # session_state["sezione"].
    sezione_in_attesa = st.session_state.pop("sezione_in_attesa", None)
    if sezione_in_attesa in SEZIONI:
        st.session_state["sezione"] = sezione_in_attesa
    # Sessioni vecchie possono avere in memoria una sezione rimossa
    # (es. Programmazione): ricadi sulla pagina iniziale, Uscite.
    if st.session_state.get("sezione") not in SEZIONI:
        st.session_state["sezione"] = "🚴 Uscite"
    with st.sidebar:
        st.markdown('<div class="du-brand">🚴 Diario Uscite</div>'
                    '<div class="du-brand-sub">Trieste · Carso · Intervals.icu</div>',
                    unsafe_allow_html=True)
        st.markdown("---")
    sezione = st.sidebar.radio(
        "Sezione",
        SEZIONI,
        key="sezione",
    )
    if sezione == "🗺️ Mappa":
        pagina_mappa()
    else:
        pagina_uscite()


if __name__ == "__main__":
    main()
