"""Diario Uscite — versione a file singolo (custom.py).

Contiene Programmazione, Uscite e Mappa, senza alimentazione e senza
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
Settings -> Secrets dell'app. Tabelle Supabase: app_data (id=1) e
manutenzioni_bici, le stesse dell'app originale.
"""
import datetime
import xml.sax.saxutils as saxutils
from datetime import date, timedelta

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from supabase import create_client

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

SEZIONI = ["📋 Programmazione", "🚴 Uscite", "🗺️ Mappa"]


def vai_a_sezione(sezione: str) -> None:
    """Richiede il passaggio a un'altra sezione al prossimo rerun."""
    st.session_state["sezione_in_attesa"] = sezione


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
COLONNE_PROGRAMMA = [
    "Settimana", "Giorno", "Esercizio / Nome", "Watt",
    "RPM", "Serie", "Lavoro (min)", "Recupero (min)",
]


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


# --- Programmazione allenamenti (payload JSON in app_data, id=1) ------------

def carica_programma() -> dict:
    """Restituisce {anno: {mese: DataFrame}}."""
    risposta = client().table("app_data").select("payload").eq("id", 1).execute()
    if not risposta.data:
        return {}
    payload = risposta.data[0].get("payload") or {}
    programma = {}
    for anno, mesi in payload.items():
        programma[str(anno)] = {}
        for mese, righe in (mesi or {}).items():
            df = pd.DataFrame(righe) if isinstance(righe, list) else pd.DataFrame(columns=COLONNE_PROGRAMMA)
            for colonna in COLONNE_PROGRAMMA:
                if colonna not in df.columns:
                    df[colonna] = None
            programma[str(anno)][mese] = df[COLONNE_PROGRAMMA]
    return programma


def salva_programma(programma: dict) -> None:
    serializzabile = {
        anno: {
            mese: (df.fillna("").to_dict(orient="records") if isinstance(df, pd.DataFrame) else df)
            for mese, df in mesi.items()
        }
        for anno, mesi in programma.items()
    }
    client().table("app_data").upsert({"id": 1, "payload": serializzabile}).execute()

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
                                line=dict(width=4, color="dodgerblue"), name="Tracciato"))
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
                    config={"scrollZoom": True, "displaylogo": False})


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

def pagina_programmazione() -> None:
    st.title("📋 Programmazione allenamenti")
    MESI = ["Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno",
            "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre"]

    # Riferimenti FTP nella barra laterale
    ftp = st.sidebar.number_input("FTP corrente (W)", min_value=100, max_value=500, value=279, step=1)
    st.sidebar.markdown(f"**Sweet Spot:** {int(ftp * 0.88)}–{int(ftp * 0.93)} W")
    st.sidebar.markdown(f"**Soglia Z4:** {int(ftp * 0.91)}–{int(ftp * 1.05)} W")

    col_anno, col_mese = st.columns(2)
    anno = str(col_anno.number_input("Anno", min_value=2020, max_value=2100,
                                     value=datetime.date.today().year, step=1))
    mese = col_mese.selectbox("Mese", MESI, index=datetime.date.today().month - 1)

    if "programma" not in st.session_state:
        try:
            st.session_state["programma"] = carica_programma()
        except Exception as errore:
            st.error(f"Impossibile leggere la programmazione da Supabase: {errore}")
            st.stop()
    programma = st.session_state["programma"]
    programma.setdefault(anno, {}).setdefault(mese, pd.DataFrame(columns=COLONNE_PROGRAMMA))
    df_mese = programma[anno][mese]

    st.subheader(f"✍️ {mese} {anno}")
    modificato = st.data_editor(
        df_mese,
        num_rows="dynamic",
        use_container_width=True,
        hide_index=True,
        key=f"editor_{anno}_{mese}_{st.session_state.get('versione_editor', 0)}",
        column_config={
            "Watt": st.column_config.NumberColumn("Watt", min_value=0, max_value=1000, step=1),
            "RPM": st.column_config.NumberColumn("RPM", min_value=0, max_value=200, step=1),
            "Serie": st.column_config.NumberColumn("Serie", min_value=0, max_value=100, step=1),
            "Lavoro (min)": st.column_config.NumberColumn("Lavoro (min)", min_value=0, max_value=1440, step=1),
            "Recupero (min)": st.column_config.NumberColumn("Recupero (min)", min_value=0, max_value=1440, step=1),
        },
    )
    if not modificato.equals(df_mese):
        programma[anno][mese] = modificato
        try:
            salva_programma(programma)
            st.toast("Programmazione salvata su Supabase", icon="✅")
        except Exception as errore:
            st.error(f"Salvataggio non riuscito: {errore}")
        st.rerun()

    with st.expander("📂 Carica piano da file CSV"):
        st.write("Colonne attese: " + ", ".join(COLONNE_PROGRAMMA))
        file_csv = st.file_uploader("File CSV", type=["csv"], key=f"csv_{anno}_{mese}")
        if file_csv is not None and st.button("Sostituisci il mese con questo CSV"):
            try:
                df_csv = pd.read_csv(file_csv, sep=None, engine="python")
                df_csv.columns = df_csv.columns.str.strip()
                if "Ripetizioni" in df_csv.columns and "Serie" not in df_csv.columns:
                    df_csv = df_csv.rename(columns={"Ripetizioni": "Serie"})
                mancanti = [c for c in COLONNE_PROGRAMMA if c not in df_csv.columns]
                if mancanti:
                    st.error(f"Colonne mancanti nel CSV: {mancanti}")
                else:
                    programma[anno][mese] = df_csv[COLONNE_PROGRAMMA]
                    salva_programma(programma)
                    st.session_state["versione_editor"] = st.session_state.get("versione_editor", 0) + 1
                    st.success("Piano caricato e salvato.")
                    st.rerun()
            except Exception as errore:
                st.error(f"Errore nella lettura del CSV: {errore}")

    with st.expander("🗑️ Svuota un periodo"):
        if st.button(f"Svuota {mese} {anno}", type="primary"):
            programma[anno][mese] = pd.DataFrame(columns=COLONNE_PROGRAMMA)
            salva_programma(programma)
            st.session_state["versione_editor"] = st.session_state.get("versione_editor", 0) + 1
            st.rerun()
        col_da, col_a = st.columns(2)
        da = col_da.date_input("Da", value=datetime.date(int(anno), 1, 1))
        a = col_a.date_input("A", value=datetime.date(int(anno), 12, 31))
        if st.button("Svuota l'intervallo di mesi selezionato"):
            if da > a:
                st.error("La data iniziale è dopo quella finale.")
            else:
                for anno_num in range(da.year, a.year + 1):
                    inizio = da.month - 1 if anno_num == da.year else 0
                    fine = a.month - 1 if anno_num == a.year else 11
                    for nome_mese in MESI[inizio:fine + 1]:
                        if nome_mese in programma.get(str(anno_num), {}):
                            programma[str(anno_num)][nome_mese] = pd.DataFrame(columns=COLONNE_PROGRAMMA)
                salva_programma(programma)
                st.session_state["versione_editor"] = st.session_state.get("versione_editor", 0) + 1
                st.rerun()

    # Tabella cicli sincronizzata con le prime righe del mese
    st.markdown("---")
    st.subheader("📋 Programmazione cicli")
    struttura = pd.DataFrame([
        {"Cicli": "I°", "Allenamento": "Soglia", "Tipo": "Soglia Avanzata"},
        {"Cicli": "", "Allenamento": "Mantenimento", "Tipo": "Rilancio Aerobico"},
        {"Cicli": "II°", "Allenamento": "Soglia", "Tipo": "Blocco Solido di Soglia"},
        {"Cicli": "", "Allenamento": "Mantenimento", "Tipo": "Estensione Moderata"},
        {"Cicli": "III°", "Allenamento": "Soglia", "Tipo": "Intervalli Lineari VO2Max"},
        {"Cicli": "", "Allenamento": "Mantenimento", "Tipo": "Blocco di tenuta"},
        {"Cicli": "IV°", "Allenamento": "Richiami Soglia", "Tipo": "Scarico"},
        {"Cicli": "", "Allenamento": "Richiami Mantenimento", "Tipo": "Scarico"},
    ])
    for colonna in ("Watt", "Serie", "Lavoro (min)", "Recupero (min)"):
        struttura[colonna] = [
            ("" if i >= len(df_mese) or colonna not in df_mese.columns or pd.isna(df_mese.iloc[i][colonna])
             else df_mese.iloc[i][colonna])
            for i in range(len(struttura))
        ]
    st.dataframe(struttura, use_container_width=True, hide_index=True)

    if st.button("📥 Genera PDF dei cicli"):
        from fpdf import FPDF

        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 15)
        pdf.cell(0, 8, "Programmazione Cicli di Allenamento", new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "I", 11)
        pdf.cell(0, 6, f"Macrociclo: {mese} {anno}", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(4)
        intestazioni = ["Cicli", "Allenamento", "Tipo", "Watt", "Serie", "Lavoro", "Recupero"]
        larghezze = [18, 38, 48, 18, 22, 22, 24]
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_fill_color(43, 108, 176)
        pdf.set_text_color(255, 255, 255)
        for intestazione, larghezza in zip(intestazioni, larghezze):
            pdf.cell(larghezza, 8, intestazione, border=1, fill=True, align="C")
        pdf.ln()
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(0, 0, 0)
        for _, riga in struttura.fillna("").iterrows():
            valori = [riga["Cicli"], riga["Allenamento"], riga["Tipo"], riga["Watt"],
                      riga["Serie"], riga["Lavoro (min)"], riga["Recupero (min)"]]
            for valore, larghezza in zip(valori, larghezze):
                pdf.cell(larghezza, 7, str(valore), border=1, align="C")
            pdf.ln()
        st.download_button(
            "⬇️ Scarica il PDF",
            data=bytes(pdf.output()),
            file_name=f"cicli_allenamento_{mese}_{anno}.pdf",
            mime="application/pdf",
        )


def pagina_uscite() -> None:
    st.title("🚴 Uscite da Intervals.icu")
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


    # --- 1. Statistiche totali e manutenzioni -----------------------------------
    st.subheader("📊 Statistiche totali")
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
        mostra_totali(df_totale)

    st.markdown("##### 🔧 Registro manutenzioni bici")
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
    with st.expander("📈 Analisi grafica per periodo"):
        col1, col2, col3, col4 = st.columns(4)
        g_inizio = col1.date_input("Inizio", value=date(date.today().year, 1, 1), key="graf_inizio")
        g_fine = col2.date_input("Fine", value=date.today(), key="graf_fine")
        aggregazione = col3.selectbox("Raggruppa per", ["Giornaliero", "Settimanale", "Mensile", "Annuale"])
        metrica = col4.selectbox("Dato", ["Km", "D+", "Ore in sella"])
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
            fig = go.Figure(go.Bar(x=aggregato["periodo"], y=aggregato[metrica], marker_color="dodgerblue"))
            fig.update_layout(title=f"Andamento {aggregazione.lower()}: {metrica}",
                              xaxis_title="Periodo", yaxis_title=metrica, height=350,
                              margin=dict(l=20, r=20, t=40, b=20))
            st.plotly_chart(fig, use_container_width=True, config={"displaylogo": False})
            mostra_totali(df_grafico)

    # --- 4. Parametri Intervals del giorno ---------------------------------------
    st.markdown("---")
    with st.expander("🎯 Parametri Intervals del giorno", expanded=True):
        giorno = st.date_input("Giorno", value=date.today(), key="giorno_parametri")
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
            return fig

        st.markdown("### Carico e forma")
        col1, col2, col3 = st.columns(3)
        col1.plotly_chart(indicatore("Fitness (CTL)", ctl, 150, "royalblue"),
                          use_container_width=True, config={"displaylogo": False})
        col2.plotly_chart(indicatore("Fatigue (ATL)", atl, 150, "darkorange"),
                          use_container_width=True, config={"displaylogo": False})
        col3.plotly_chart(indicatore("Form (TSB)", tsb, 50, "forestgreen" if -30 <= tsb <= -10 else "crimson",
                                     minimo=-50),
                          use_container_width=True, config={"displaylogo": False})
        st.caption("CTL = fitness di fondo (42 giorni) · ATL = fatica recente (7 giorni) · "
                   "TSB = CTL − ATL, positivo = riposato, negativo = sotto carico.")

        st.markdown("### Intensità della sessione")
        col1, col2, col3 = st.columns(3)
        col1.plotly_chart(indicatore("Load / TSS", load, 400, "dodgerblue"),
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
    for stream in elenco or []:
        if not isinstance(stream, dict):
            continue
        dati = [v for v in (stream.get("data") or []) if v is not None]
        if stream.get("type") == "distance" and dati:
            distanza_m = max(dati)
        elif stream.get("type") == "time" and dati:
            tempo_s = max(dati)
        elif stream.get("type") == "altitude" and len(dati) > 1:
            dislivello_m = sum(max(0, dati[i] - dati[i - 1]) for i in range(1, len(dati)))

    col1, col2, col3 = st.columns(3)
    col1.metric("Distanza", f"{distanza_m / 1000:.2f} km" if distanza_m else "N/D")
    col2.metric("Dislivello positivo (D+)", f"{int(dislivello_m)} m" if dislivello_m else "N/D")
    col3.metric("Tempo", secondi_in_hms(tempo_s) if tempo_s else "N/D")
    st.markdown("---")

    if lats and lons:
        st.download_button(
            "📥 Scarica tracciato GPX",
            data=gpx(titolo, lats, lons),
            file_name=f"{nome_file_sicuro(titolo)}.gpx",
            mime="application/gpx+xml",
        )
        mostra_mappa(lats, lons, altezza=750, chiave="pagina_mappa")
    else:
        st.warning("Nessun punto di coordinate valido trovato in questo tracciato.")

    st.markdown("---")
    if st.button("⬅️ Torna alle Uscite"):
        vai_a_sezione("🚴 Uscite")
        st.rerun()


# --- Avvio e navigazione interna -------------------------------------------

def main() -> None:
    st.set_page_config(page_title="Diario Uscite", page_icon="🚴", layout="wide")
    st.title("🚴 Diario Uscite")
    st.caption("Programmazione, uscite, mappe e manutenzioni — senza la parte alimentare.")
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
    sezione = st.sidebar.radio(
        "Sezione",
        SEZIONI,
        key="sezione",
    )
    if sezione == "📋 Programmazione":
        pagina_programmazione()
    elif sezione == "🚴 Uscite":
        pagina_uscite()
    else:
        pagina_mappa()


if __name__ == "__main__":
    main()
