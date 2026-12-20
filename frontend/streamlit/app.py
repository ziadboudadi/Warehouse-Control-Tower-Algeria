import html
import io
import logging
import os
import re
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import batching as bt
import features as ft
from kpi import compute_kpis
from utils.batch.simulation_batch import simulate_batch
from utils.cluster.simulation_cluster import simulation_cluster
from utils.results.plot import plot_simulation1, plot_simulation2

# --- Page configuration -------------------------------------------------------
st.set_page_config(page_title="Improve Warehouse Productivity using Order Batching",
                   initial_sidebar_state="expanded",
                   layout="wide",
                   page_icon="🛒")

# --- Theme: "Command center" look (deep navy sidebar, light-blue canvas, white cards) -------------
# Colours sampled from the reference dashboard (approximate): navy #00215d, active blue #0f44a4, accent #2588fe.
NAVY, CYAN, ORANGE = "#20282c", "#4bb3d3", "#ff6b2c"
TEAL, INK, MUTED = "#65c49b", "#f3f5f4", "#9aa8ad"
GOOD, WARN, BAD = "#65c49b", "#f4bd65", "#ec6e6e"
THEME_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Cairo:wght@400;700&display=swap');
html, body, .stApp, .stMarkdown, [data-testid="stMetric"] { font-family: 'Inter', 'Cairo', system-ui, sans-serif; }
.stApp { background: #f1f7fe; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.4rem; max-width: 1500px; }

/* ---- sidebar: deep navy, grouped navigation ---- */
[data-testid="stSidebar"] { background: linear-gradient(180deg, #0a3a96 0%, #00215d 70%); border-right: 0; }
[data-testid="stSidebarNav"]::before { content: "🏭  Warehouse Control Tower"; display: block; padding: 16px 18px 8px;
    font: 700 17px 'Inter', sans-serif; color: #fff; }
[data-testid="stSidebarNav"] a { border-radius: 10px; margin: 2px 8px; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: #0f44a4; font-weight: 600; }
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3, [data-testid="stSidebar"] label p,
[data-testid="stSidebar"] .stMarkdown p, [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] [data-testid="stSliderThumbValue"], [data-testid="stSidebar"] [data-testid="stTickBarMin"],
[data-testid="stSidebar"] [data-testid="stTickBarMax"] { color: #e6efff; }
[data-testid="stSidebar"] [data-testid="stExpander"] { background: rgba(255,255,255,.07); border: 1px solid rgba(255,255,255,.18); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary p { color: #e6efff; }

/* ---- page header and panels ---- */
.phead h1 { font-size: 1.7rem; margin: 0; padding: 0; color: #0b1f4d; font-weight: 800; letter-spacing: -.01em; }
.phead p { color: #5b6f9a; margin: .25rem 0 1.1rem; }
[class*="st-key-panel"] { background: #fff; border: 1px solid #e1ebf8; border-radius: 16px; padding: 14px 16px;
    box-shadow: 0 2px 12px rgba(15,68,164,.06); }
.ptitle { font-weight: 700; color: #0b1f4d; font-size: 1rem; margin-bottom: 2px; }

/* ---- hero ---- */
.cc-hero { display: flex; justify-content: space-between; align-items: center; gap: 24px; min-height: 210px;
    padding: 26px 32px; margin-bottom: 14px; border-radius: 20px; border: 1px solid #d3e3f8;
    background: linear-gradient(110deg, #d8eafd 0%, #e9f3fe 55%, #f4f9ff 100%); overflow: hidden; }
.cc-hero .tag { display: inline-block; background: #fff; color: #0f44a4; border: 1px solid #cfe0f7; border-radius: 8px;
    padding: 3px 10px; font-weight: 600; font-size: .8rem; margin-right: 6px; }
.cc-hero .tag.warn { background: #fff3e8; color: #b45309; border-color: #ffd9b8; }
.cc-hero h1 { font-size: 2.05rem; margin: 12px 0 6px; padding: 0; color: #0b1f4d; font-weight: 800; line-height: 1.15; letter-spacing: -.01em; }
.cc-hero p { color: #4f6590; margin: 0; max-width: 540px; }
.cc-art { position: relative; flex-shrink: 0; padding: 16px 70px; }
.chipf { position: absolute; background: #fff; border-radius: 10px; padding: 6px 12px; font-size: .75rem; color: #5b6f9a;
    box-shadow: 0 6px 18px rgba(15,68,164,.16); }
.chipf b { display: block; color: #0b1f4d; font-size: 1.05rem; }
@media (max-width: 900px) { .cc-art { display: none; } }

/* ---- KPI cards ---- */
.k2 { background: #fff; border: 1px solid #e1ebf8; border-radius: 14px; padding: 14px 16px; min-height: 132px;
    box-shadow: 0 2px 10px rgba(15,68,164,.06); }
.k2 .ic { width: 36px; height: 36px; border-radius: 10px; display: inline-flex; align-items: center; justify-content: center;
    background: #e8f1ff; font-size: 1.1rem; }
.k2 .lb { color: #5b6f9a; font-size: .82rem; margin-top: 8px; }
.k2 .vl { font-size: 1.55rem; font-weight: 800; color: #0b1f4d; line-height: 1.2; }
.k2 .dl { font-size: .78rem; margin-top: 4px; color: #5b6f9a; }
.k2 .up { color: #16a34a; font-weight: 700; } .k2 .dn { color: #dc2626; font-weight: 700; }

/* ---- alerts, empty states, chips ---- */
.alert { background: #fff; border: 1px solid #e1ebf8; border-left: 5px solid #2588fe; border-radius: 10px; padding: 9px 13px; margin: 7px 0; }
.alert.good { border-left-color: #16a34a; } .alert.warn { border-left-color: #f59e0b; } .alert.bad { border-left-color: #dc2626; }
.alert .atitle { font-weight: 700; color: #0b1f4d; font-size: .9rem; } .alert .adetail { color: #5b6f9a; font-size: .82rem; }
.empty { text-align: center; padding: 30px 20px; border: 2px dashed #b9cdea; border-radius: 16px; background: rgba(255,255,255,.65); color: #0b1f4d; }
.empty .eicon { font-size: 2.2rem; }
.stchip { display: inline-block; padding: 3px 14px; border-radius: 999px; font-weight: 700; font-size: .8rem; }
.stchip.ready { background: #e0f0ff; color: #0f44a4; } .stchip.validating { background: #ede9fe; color: #6d28d9; }
.stchip.running { background: #fef3c7; color: #b45309; } .stchip.completed { background: #dcfce7; color: #15803d; }
.stchip.failed { background: #fee2e2; color: #b91c1c; }
.badge { display: inline-block; padding: 3px 11px; border-radius: 999px; font-size: .74rem; font-weight: 600; background: #e0f0ff; color: #0f44a4; }

/* ---- Streamlit components ---- */
[data-testid="stMetric"] { background: #fff; border: 1px solid #e1ebf8; border-left: 5px solid #0f44a4; border-radius: 12px;
    padding: 12px 16px; box-shadow: 0 2px 10px rgba(15,68,164,.06); }
[data-testid="stExpander"] { background: #fff; border: 1px solid #e1ebf8; border-radius: 12px; }
[data-testid="stPageLink"] a { background: #f4f8ff; border: 1px solid #dbe8fb; border-radius: 12px; padding: 12px 14px; font-weight: 600; color: #0f44a4; }
[data-testid="stPageLink"] a:hover { background: #e4efff; }
.stButton > button, .stDownloadButton > button { background: #2588fe; color: #fff; border: 0; border-radius: 10px; font-weight: 700; padding: .5rem 1.1rem; }
.stButton > button:hover, .stDownloadButton > button:hover { background: #0f44a4; color: #fff; }
.stButton > button:disabled { opacity: .45; }
</style>
"""
st.markdown(THEME_CSS, unsafe_allow_html=True)

WAREHOUSE_CSS = """
<style>
html, body, .stApp { background: #101416; color: #f3f5f4; }
[data-testid="stHeader"] { background: rgba(16,20,22,.92); border-bottom: 1px solid #30393d; }
[data-testid="stSidebar"] { background: linear-gradient(180deg, #151d20 0%, #101416 100%); border-right: 1px solid #30393d; }
[data-testid="stSidebarNav"]::before { content: "WAREHOUSE CONTROL TOWER"; color: #f3f5f4; font: 700 14px 'Bricolage Grotesque', sans-serif; letter-spacing: .08em; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: #ff6b2c; color: #101416; }
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3,
[data-testid="stSidebar"] label p, [data-testid="stSidebar"] .stMarkdown p,
[data-testid="stSidebar"] [data-testid="stCaptionContainer"] { color: #d9e0e2; }
.phead h1, .phead p, .ptitle { color: #f3f5f4; }
.phead p, .k2 .lb, .k2 .dl, .alert .adetail, .badge { color: #9aa8ad; }
.cc-hero { background: linear-gradient(120deg, #20282c 0%, #151d20 58%, #101416 100%); border-color: #3b494e; box-shadow: none; }
.cc-hero h1, .cc-hero p { color: #f3f5f4; }
.cc-hero .tag { background: #253034; border-color: #45565c; color: #d8f3f8; }
.cc-hero .tag.warn { background: #3b2d20; border-color: #704528; color: #f4bd65; }
.chipf { background: #1a2023; color: #aab8bc; box-shadow: 0 8px 22px rgba(0,0,0,.35); }
.chipf b { color: #f3f5f4; }
.k2, [class*="st-key-panel"], [data-testid="stMetric"], [data-testid="stExpander"] { background: #1a2023; border-color: #30393d; box-shadow: none; }
[data-testid="stMetric"] { border-left-color: #ff6b2c; }
.k2 .ic { background: #2b3539; }
.k2 .vl, .alert .atitle { color: #f3f5f4; }
.alert { background: #1a2023; border-color: #30393d; border-left-color: #4bb3d3; }
.empty { background: #151d20; border-color: #48595e; color: #d9e0e2; }
.stchip.ready { background: #26383d; color: #9bd9ea; }
.stchip.validating { background: #31283d; color: #d4b8ff; }
.stchip.running { background: #3b2d20; color: #f4bd65; }
.stchip.completed { background: #20372e; color: #8dddb7; }
.stchip.failed { background: #402528; color: #ffafb0; }
.stButton > button, .stDownloadButton > button { background: #ff6b2c; color: #101416; }
.stButton > button:hover, .stDownloadButton > button:hover { background: #ff8a52; color: #101416; }
[data-testid="stDataFrame"], [data-testid="stTable"] { border-color: #30393d; }
</style>
"""
st.markdown(WAREHOUSE_CSS, unsafe_allow_html=True)

# --- Defaults -------------------------------------------------------------------
DEFAULT_Y_LOW, DEFAULT_Y_HIGH = 5.5, 50.0   # alley low/high coordinates on the y-axis (m)
DEFAULT_THRESHOLD = 35                      # clustering: max walking distance between two locations (m)
DATA_DIR = Path("static/in")
DATE_FMT = "%d/%m/%Y"
# Security: set ENABLE_DB_TAB=0 on any public server (the PostgreSQL form lets visitors make the server connect to a host)
ENABLE_DB_TAB = os.getenv("ENABLE_DB_TAB", "1") == "1"
# Layout presets per dataset tag (Y_LOW, Y_HIGH, clustering threshold). brandt_setif zone size is an assumption.
LAYOUT_PRESETS = {"dz": (5.5, 50.0, 35), "brandt_setif": (5.5, 105.0, 60)}
REQUIRED_COLUMNS = ["DATE", "OrderNumber", "SKU", "PCS", "Coord"]   # columns used by the simulations


# --- Data loading ---------------------------------------------------------------
@st.cache_data(show_spinner=False)
def load_all(source):
    """Read the dataset once: a file name under static/in, or the raw bytes of an uploaded CSV."""
    if isinstance(source, bytes):
        return pd.read_csv(io.BytesIO(source))
    return pd.read_csv(DATA_DIR / source)


def check_schema(df):
    """Return a list of problems (empty list = dataset is usable)."""
    problems = [f"Missing column: {c}" for c in REQUIRED_COLUMNS if c not in df.columns]
    if not problems:
        if df["Coord"].isna().any():
            problems.append("Column Coord has empty values.")
        elif not str(df["Coord"].iloc[0]).strip().startswith("["):
            problems.append('Column Coord must look like "[x, y]".')
    return problems


@st.cache_data(show_spinner=False)
def read_optional(name):
    """Read a companion CSV (sku_master_dz.csv / orders_dz.csv) from static/in or data_sql, or None."""
    for folder in (DATA_DIR, Path("data_sql")):
        if (folder / name).exists():
            return pd.read_csv(folder / name)
    return None


def style(fig):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=INK, family="IBM Plex Sans, sans-serif"),
                      colorway=[NAVY, CYAN, ORANGE, GOOD, "#8b5cf6", BAD], margin=dict(l=10, r=10, t=44, b=10))
    return fig


# --- Cached simulations -----------------------------------------------------------
@st.cache_data(show_spinner=False)
def run_simulation_1(df_orderlines, lines_number, n1, n2, y_low, y_high):
    '''Simulation 1: total walking distance for each wave size in [n1, n2]'''
    _, df_results = simulate_batch(n1, n2, y_low, y_high, [0, y_low], lines_number, df_orderlines)
    return df_results


@st.cache_data(show_spinner=False)
def run_simulation_2(df_orderlines, n1, n2, threshold, y_low, y_high):
    '''Simulation 2: three wave-creation methods (no clustering / mono-line clustering / + centroids)'''
    list_results = [[], [], [], [], [], [], []]
    df_reswave, _ = simulation_cluster(y_low, y_high, df_orderlines, list_results, n1, n2, threshold)
    return df_reswave


@st.cache_data(show_spinner=False)
def cached_slotting(df, wave_size, y_low, y_high):
    return ft.slotting_study(df, wave_size, y_low, y_high)


@st.cache_data(show_spinner=False)
def cached_labour(df, wave_size, y_low, y_high, speed, wage, sec_line, sec_wave, shift_h, util, target):
    return ft.labour_plan(df, wave_size, y_low, y_high, speed, wage, sec_line, sec_wave, shift_h, util, target)


@st.cache_data(show_spinner=False)
def cached_validation(df, y_low, y_high):
    return bt.validate_orderlines(df, y_low, y_high)


def chip_html(state):
    return f'<span class="stchip {state.lower()}">{state}</span>'


@st.cache_data(show_spinner=False)
def cached_kpis(df, master, orders):
    return compute_kpis(df, master, orders)


def page_header(title, subtitle=""):
    st.markdown(f'<div class="phead"><h1>{html.escape(title)}</h1><p>{html.escape(subtitle)}</p></div>',
                unsafe_allow_html=True)


def log_event(kind, ref, details):
    """Keep the last 25 actions of this session for the dashboard's recent-activity panel."""
    log = st.session_state.setdefault("activity", [])
    log.insert(0, {"Time": datetime.now().strftime("%H:%M"), "Type": kind, "Reference": ref, "Details": details})
    del log[25:]


def kpi2(icon, label, value, delta="", note=""):
    foot = delta or f'<div class="dl">{note}</div>'
    st.markdown(f'<div class="k2"><span class="ic">{icon}</span><div class="lb">{label}</div>'
                f'<div class="vl">{value}</div>{foot}</div>', unsafe_allow_html=True)


def delta_html(cur, prev, vs):
    if not prev:
        return ""
    ch = cur / prev - 1
    cls, arrow = ("up", "▲") if ch >= 0 else ("dn", "▼")
    return f'<div class="dl"><span class="{cls}">{arrow} {abs(ch):.1%}</span> vs {vs}</div>'


def plan_svg(df, pos, y_low, y_high, n_orders=8):
    """Small floor plan (depth left to right, alleys top to bottom) with the route of one wave: real data, no stock art."""
    orders = df["OrderNumber"].drop_duplicates().tolist()[:n_orders]
    g = df[df["OrderNumber"].isin(orders)]
    pts = np.unique(pos.loc[g["SKU"].unique()][["x", "y"]].to_numpy(), axis=0)
    path, _ = ft.nn_route(pts, y_low, y_high)
    drawn = ft.expand_path(path, y_low, y_high)
    k = 2.2
    w, h = (y_high + 6) * k, (float(pos["x"].max()) + 6) * k
    X, Y = (lambda y: (y + 2) * k), (lambda x: (x + 2) * k)
    out = [f'<svg viewBox="0 0 {w:.0f} {h:.0f}" width="{w:.0f}" height="{h:.0f}" role="img" aria-label="Floor plan with the route of one wave">']
    for x in sorted(set(pos["x"].round(1))):
        out.append(f'<rect x="{X(y_low):.1f}" y="{Y(x) - 1.3:.1f}" width="{(y_high - y_low) * k:.1f}" height="2.6" rx="1.3" fill="#cfe0f7"/>')
    out += [f'<circle cx="{X(y):.1f}" cy="{Y(x):.1f}" r="1.5" fill="#8fb0e8"/>' for x, y in pos[["x", "y"]].to_numpy()]
    out.append('<polyline fill="none" stroke="#2588fe" stroke-width="2.2" stroke-linejoin="round" points="'
               + " ".join(f"{X(y):.1f},{Y(x):.1f}" for x, y in drawn) + '"/>')
    out += [f'<circle cx="{X(y):.1f}" cy="{Y(x):.1f}" r="3.2" fill="#1ec5a2" stroke="#fff" stroke-width="1"/>' for x, y in path[1:-1]]
    out.append(f'<rect x="{X(y_low) - 9:.1f}" y="{Y(0) - 6:.1f}" width="9" height="12" rx="2" fill="#0f44a4"/></svg>')
    return "".join(out)


def kpi_card(label, value, note="", status="info", icon="📊"):
    """Dashboard card: icon, status chip (text, not colour only), label, value, note."""
    chip = {"good": "On track", "warn": "Watch", "bad": "Action", "info": "Info"}[status]
    st.markdown(f'<div class="kcard {status}"><div class="ktop"><span class="kicon">{icon}</span>'
                f'<span class="kchip">{chip}</span></div><div class="klabel">{label}</div>'
                f'<div class="kvalue">{value}</div><div class="knote">{note}</div></div>', unsafe_allow_html=True)


def alert_row(status, title, detail=""):
    """One alert line with a coloured edge (good / warn / bad / info)."""
    st.markdown(f'<div class="alert {status}"><div class="atitle">{title}</div>'
                f'<div class="adetail">{detail}</div></div>', unsafe_allow_html=True)


def empty_state(icon, title, text):
    """Friendly placeholder shown before an optional analysis is switched on."""
    body = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)       # raw HTML blocks do not render markdown bold
    st.markdown(f'<div class="empty"><div class="eicon">{icon}</div><b>{title}</b><br><span>{body}</span></div>',
                unsafe_allow_html=True)


def rag(value, good, warn, higher_is_better=True):
    """Traffic-light status for a KPI value."""
    if higher_is_better:
        return "good" if value >= good else "warn" if value >= warn else "bad"
    return "good" if value <= good else "warn" if value <= warn else "bad"


def to_cost(distance_m, speed_m_s, wage_dzd_h):
    """Walking distance (m) -> labour cost (DZD)."""
    return distance_m / speed_m_s / 3600 * wage_dzd_h


def csv_button(df, label, name):
    st.download_button(label, df.to_csv(index=False).encode("utf-8"), file_name=name, mime="text/csv")


# --- Sidebar ------------------------------------------------------------------------
with st.sidebar:
    st.header("📁 Data")
    files = sorted(p.name for p in DATA_DIR.glob("df_lines*.csv"))
    choice = st.selectbox("Dataset", files or ["(no dataset found)"],
                          help="df_lines.csv = original sample · df_lines_dz.csv = Algerian synthetic data.")
    uploaded = st.file_uploader("…or upload your own CSV", type="csv",
                                help="Required columns: " + ", ".join(REQUIRED_COLUMNS))
    try:
        df_all = load_all(uploaded.getvalue() if uploaded else choice)
    except Exception as e:
        st.error(f"Could not read the dataset: {e}")
        st.stop()
    problems = check_schema(df_all)
    if problems:
        st.error("Invalid dataset:\n\n- " + "\n- ".join(problems))
        st.stop()

    # Companion files are named after the dataset: df_lines_<tag>.csv -> sku_master_<tag>.csv, orders_<tag>.csv
    tag = None if uploaded else (choice[len("df_lines_"):-4] if choice.startswith("df_lines_") else None)
    preset = LAYOUT_PRESETS.get(tag, (DEFAULT_Y_LOW, DEFAULT_Y_HIGH, DEFAULT_THRESHOLD))
    total_lines = len(df_all)
    max_scope = max(1, total_lines // 1000)

    st.header("⚙️ Parameters")
    scope = st.slider("Scope (thousand order lines)", 1, max_scope, min(5, max_scope),
                      help=f"The loaded dataset has {total_lines:,} lines.")
    n1 = st.slider("N_MIN (orders/wave)", 1, 19, 1, help="Smallest wave size to simulate.")
    n2 = st.slider("N_MAX (orders/wave)", n1 + 1, 20, max(n1 + 1, 10), help="Largest wave size to simulate.")

    with st.expander("🏭 Warehouse layout"):
        y_low = st.number_input("Y_LOW (m)", value=float(preset[0]), min_value=0.0)
        y_high = st.number_input("Y_HIGH (m)", value=float(preset[1]), min_value=y_low + 1.0)
        threshold = st.number_input("Clustering distance threshold (m)", value=int(preset[2]), min_value=1)
        if tag in LAYOUT_PRESETS:
            st.caption(f"Preset loaded for dataset '{tag}'. Edit the values to match your real warehouse.")

    with st.expander("💰 Cost (DZD)"):
        speed = st.number_input("Picker walking speed (m/s)", value=1.0, min_value=0.1,
                                help="Assumption: about 3.6 km/h while picking.")
        wage = st.number_input("Picker cost (DZD/hour)", value=150, min_value=1,
                               help="Assumption: replace with your real loaded labour cost.")
        lines_year = st.number_input("Order lines per year", value=500_000, min_value=1, step=10_000,
                                     help="Used to scale the simulated saving to a full year.")

    st.header("🥈 Simulation 2")
    run_2 = st.toggle("Compare batching methods",
                      help="Runs the three wave-creation methods. Roughly 3× slower than Simulation 1.")

    st.divider()
    st.markdown("Made by **Ziad Boudadi**")

lines_number = scope * 1000
df_orderlines = df_all.head(lines_number)

# --- Shared context for every page ------------------------------------------------------------
is_synth = tag in LAYOUT_PRESETS
dataset_label = "Uploaded file" if uploaded else (choice or "dataset")
sku_master = read_optional(f"sku_master_{tag}.csv") if tag else None
orders_dz = read_optional(f"orders_{tag}.csv") if tag else None
try:
    k_all = cached_kpis(df_all, sku_master, orders_dz)          # unfiltered KPIs: dashboard and export use them
except Exception as e:
    st.error(f"KPI calculation failed: {e}")
    st.stop()
try:
    df_results = run_simulation_1(df_orderlines, lines_number, n1, n2, y_low, y_high)
except Exception as e:
    st.error(f"Simulation failed. Check the dataset format and warehouse layout.\n\n{e}")
    st.stop()
base = df_results.iloc[0]
best = df_results.loc[df_results["distance"].idxmin()]
saving = 1 - best["distance"] / base["distance"] if base["distance"] else 0.0
saved_m = base["distance"] - best["distance"]
saved_dzd = to_cost(saved_m, speed, wage)
saved_year = saved_dzd * lines_year / lines_number
if st.session_state.get("loaded_key") != (dataset_label, lines_number):
    st.session_state["loaded_key"] = (dataset_label, lines_number)
    log_event("Dataset", dataset_label, f"{lines_number:,} order lines in scope")


def page_wave_size():
    page_header("Wave size", "How does the number of orders per wave impact the total walking distance?")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"Baseline — {int(base['order_per_wave'])} order(s)/wave", f"{base['distance']:,.0f} m")
    c2.metric(f"Best — {int(best['order_per_wave'])} orders/wave", f"{best['distance']:,.0f} m",
              delta=f"-{saving:.0%} walking distance", delta_color="inverse")
    c3.metric("Time saved (simulated scope)", f"{saved_m / speed / 3600:,.1f} h")
    c4.metric("Estimated saving per year", f"{saved_year:,.0f} DZD",
              help=f"{saved_dzd:,.0f} DZD on the simulated scope, scaled to {lines_year:,} lines/year.")

    plot_simulation1(df_results, lines_number)

    with st.expander("📄 Results table"):
        table = df_results.rename(columns={"order_per_wave": "Wave size (orders/wave)",
                                           "distance": "Walking distance (m)"})
        table["Cost (DZD)"] = to_cost(df_results["distance"], speed, wage).round(0)
        st.dataframe(table, hide_index=True, width="stretch")
        csv_button(table, "⬇️ Download results", "simulation1_results.csv")

def page_methods():
    page_header("Batching methods", "Does spatial clustering of picking locations reduce the walking distance further?")
    st.markdown(f"**Method 1**: chronological batching · **Method 2**: clustering on single-line orders · "
                f"**Method 3**: clustering + centroids for multi-line orders _(threshold: {threshold} m)_.")
    if run_2:
        try:
            with st.spinner(f"Running the three methods on {lines_number:,} order lines…"):
                df_reswave = run_simulation_2(df_orderlines, n1, n2, threshold, y_low, y_high)
        except Exception as e:
            st.error(f"Simulation 2 failed: {e}")
            st.stop()

        best_n = df_reswave["distance_method_3"].idxmin()
        m1_val = df_reswave.loc[best_n, "distance_method_1"]
        m3_val = df_reswave.loc[best_n, "distance_method_3"]
        saving_2 = 1 - m3_val / m1_val if m1_val else 0.0

        c1, c2, c3 = st.columns(3)
        c1.metric(f"Method 1 — {int(best_n)} orders/wave", f"{m1_val:,.0f} m")
        c2.metric(f"Method 3 — {int(best_n)} orders/wave", f"{m3_val:,.0f} m",
                  delta=f"-{saving_2:.0%} vs Method 1", delta_color="inverse")
        c3.metric("Estimated saving per year",
                  f"{to_cost(m1_val - m3_val, speed, wage) * lines_year / lines_number:,.0f} DZD")

        plot_simulation2(df_reswave, lines_number, threshold)

        with st.expander("📄 Results table"):
            table2 = df_reswave.reset_index().rename(
                columns={"orders_number": "Wave size (orders/wave)",
                         "distance_method_1": "Method 1 — No clustering (m)",
                         "distance_method_2": "Method 2 — Clustering single-line (m)",
                         "distance_method_3": "Method 3 — Clustering + centroids (m)"})
            st.dataframe(table2, hide_index=True, width="stretch")
            csv_button(table2, "⬇️ Download results", "simulation2_results.csv")
    else:
        st.info("👈 Turn on **Compare batching methods** in the sidebar to run this simulation.")

def page_kpis():
    page_header("Business KPIs", "Business KPIs — products, wilayas and demand")
    if sku_master is None or orders_dz is None:
        st.info("Product names, families and wilayas need the companion files `sku_master_<name>.csv` and "
                "`orders_<name>.csv` next to the dataset in `static/in/` (or `data_sql/`). "
                "Showing the KPIs that need only the order lines.")
    df_kpi = df_all
    if sku_master is not None and orders_dz is not None:
        f1, f2 = st.columns(2)
        fams = sorted(sku_master["Family"].dropna().unique())
        wils = sorted(orders_dz["Wilaya"].dropna().unique())
        sel_fam = f1.multiselect("Product family", fams, default=fams, key="flt_fam")
        sel_wil = f2.multiselect("Wilaya", wils, default=wils, key="flt_wil")
        skus_ok = sku_master.loc[sku_master["Family"].isin(sel_fam), "SKU"]
        orders_ok = orders_dz.loc[orders_dz["Wilaya"].isin(sel_wil), "OrderNumber"]
        df_kpi = df_all[df_all["SKU"].isin(skus_ok) & df_all["OrderNumber"].isin(orders_ok)]
        if df_kpi.empty:
            st.warning("No order lines match this filter: showing everything.")
            df_kpi = df_all
    k = compute_kpis(df_kpi, sku_master, orders_dz)
    sm = k["summary"]
    st.caption(f"Showing {len(df_kpi):,} of {total_lines:,} order lines. Filters apply to this tab only.")

    a1, a2, a3, a4, a5 = st.columns(5)
    a1.metric("Orders", f"{sm['orders']:,}")
    a2.metric("Order lines", f"{sm['lines']:,}")
    a3.metric("Units picked (PCS)", f"{sm['units']:,}")
    a4.metric("Lines per order", f"{sm['lines_per_order']:.2f}")
    a5.metric("Distinct SKUs", f"{sm['skus']:,}")
    b1, b2, b3 = st.columns(3)
    b1.metric("Pick locations used", f"{sm['locations']:,}" if sm["locations"] else "n/a")
    b2.metric("Units per line", f"{sm['units_per_line']:.2f}")
    b3.metric("SKUs making 80% of lines", f"{k['pct_skus_for_80']:.0f}%",
              help="Pareto / ABC: the lower this is, the more concentrated the demand.")

    left, right = st.columns(2)
    with left:
        if "wilaya" in k:
            fig = px.bar(k["wilaya"], x="Wilaya", y="orders", title="Orders by wilaya", color_discrete_sequence=[NAVY])
            st.plotly_chart(style(fig), width="stretch")
        else:
            st.caption("Wilaya chart needs orders_dz.csv.")
    with right:
        fig = px.bar(k["weekday"], x="weekday", y="lines", title="Order lines by weekday (weekend = Fri-Sat)",
                     color_discrete_sequence=[ORANGE])
        st.plotly_chart(style(fig), width="stretch")

    left, right = st.columns(2)
    with left:
        top = k["sku"].head(10).copy()
        label = "ProductName" if "ProductName" in top else "SKU"
        top[label] = top[label].astype(str)
        fig = px.bar(top.iloc[::-1], x="lines", y=label, orientation="h", title="Top 10 products by lines",
                     color_discrete_sequence=[NAVY])
        st.plotly_chart(style(fig), width="stretch")
    with right:
        if "family" in k:
            fig = px.pie(k["family"], names="Family", values="lines", title="Share of lines by product family", hole=0.4)
            st.plotly_chart(style(fig), width="stretch")
        else:
            st.caption("Family chart needs sku_master_dz.csv.")

    fig = px.line(k["daily"], x="DATE", y="lines", title="Daily order lines (Ramadan effect / seasonality)",
                  color_discrete_sequence=[ORANGE])
    st.plotly_chart(style(fig), width="stretch")

    left, right = st.columns(2)
    with left:
        fig = px.bar(k["lines_per_order_dist"], x="lines_in_order", y="orders", title="Orders by number of lines",
                     color_discrete_sequence=[NAVY])
        st.plotly_chart(style(fig), width="stretch")
    with right:
        fig = px.line(k["sku"].reset_index(), x="index", y="cum_pct", title="Pareto curve: cumulative % of lines by SKU rank",
                      color_discrete_sequence=[ORANGE])
        fig.add_hline(y=80, line_dash="dash")
        st.plotly_chart(style(fig), width="stretch")

    with st.expander("📄 SKU table with ABC class"):
        st.dataframe(k["sku"], hide_index=True, width="stretch", column_config={
            "lines": st.column_config.ProgressColumn("Picks", format="%d", min_value=0,
                                                     max_value=int(k["sku"]["lines"].max())),
            "cum_pct": st.column_config.ProgressColumn("Cumulative %", format="%.0f%%", min_value=0, max_value=100)})
        csv_button(k["sku"], "⬇️ Download SKU KPIs", "sku_kpis.csv")


# ======================================================================================
# New features: map, slotting, labour planning, export / PostgreSQL
# Routes here use an illustrative nearest-neighbour model (alleys + front/back cross-aisles),
# not the original simulate_batch algorithm, so totals differ slightly from tabs 1-2.
# ======================================================================================
def page_map():
    page_header("Warehouse map", "Warehouse map — where do pickers go?")
    px_all, py_all = ft.parse_coord(df_orderlines["Coord"])
    loc = (pd.DataFrame({"x": px_all, "y": py_all}).groupby(["x", "y"]).size().reset_index(name="lines"))
    fig = px.scatter(loc, x="x", y="y", size="lines", color="lines", color_continuous_scale="YlOrRd",
                     title="Pick-location heatmap (size and colour = number of order lines)")
    fig.add_trace(go.Scatter(x=[0], y=[y_low], mode="markers+text", text=["Depot"], textposition="top center",
                             marker=dict(size=14, symbol="square", color=NAVY), name="Depot"))
    fig.add_hline(y=y_low, line_dash="dot")
    fig.add_hline(y=y_high, line_dash="dot")
    fig.update_xaxes(title="x (m)", range=[-3, float(px_all.max()) + 4])
    fig.update_yaxes(title="y (m)", range=[0, y_high + 5])
    st.plotly_chart(style(fig), width="stretch")

    alley = loc.groupby("x", as_index=False)["lines"].sum()
    fig = px.bar(alley, x="x", y="lines", title="Traffic per alley (lines picked, by x position)",
                 color_discrete_sequence=[ORANGE])
    st.plotly_chart(style(fig), width="stretch")

    st.markdown("#### Route of one wave (illustrative nearest-neighbour route)")
    c1, c2 = st.columns(2)
    map_wave = c1.slider("Orders per wave", 1, 20, 5, key="map_wave")
    n_orders_scope = df_orderlines["OrderNumber"].nunique()
    n_waves = max(1, int(np.ceil(n_orders_scope / map_wave)))
    widx = int(c2.number_input("Wave number", 1, n_waves, 1, key="map_widx"))
    ids = ft.wave_ids(df_orderlines, map_wave)
    g = df_orderlines[ids == str(widx - 1)]
    pos = ft.sku_positions(df_orderlines)
    pts = np.unique(pos.loc[g["SKU"].unique()][["x", "y"]].to_numpy(), axis=0)
    path, length = ft.nn_route(pts, y_low, y_high)
    drawn = ft.expand_path(path, y_low, y_high)
    single = sum(ft.nn_route(np.unique(pos.loc[og["SKU"].unique()][["x", "y"]].to_numpy(), axis=0), y_low, y_high)[1]
                 for _, og in g.groupby("OrderNumber"))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Orders / stops", f"{g['OrderNumber'].nunique()} / {len(pts)}")
    m2.metric("Batched route", f"{length:,.0f} m", delta=f"-{1 - length / single:.0%} vs one by one" if single else None,
              delta_color="inverse")
    m3.metric("Walking time", f"{length / speed / 60:,.1f} min")
    m4.metric("Walking cost", f"{to_cost(length, speed, wage):,.0f} DZD")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=loc["x"], y=loc["y"], mode="markers", marker=dict(size=4, color="#94a3b8"),
                             name="Locations"))
    fig.add_trace(go.Scatter(x=[q[0] for q in drawn], y=[q[1] for q in drawn], mode="lines",
                             line=dict(color=ORANGE, width=3), name="Route"))
    stops = path[1:-1]
    fig.add_trace(go.Scatter(x=[q[0] for q in stops], y=[q[1] for q in stops], mode="markers+text",
                             text=[str(i) for i in range(1, len(stops) + 1)], textposition="top center",
                             marker=dict(size=9, color=NAVY), name="Pick stops"))
    fig.add_trace(go.Scatter(x=[0], y=[y_low], mode="markers+text", text=["Depot"], textposition="bottom center",
                             marker=dict(size=14, symbol="square", color="#ef4444"), name="Depot"))
    fig.update_layout(title=f"Wave {widx}: {g['OrderNumber'].nunique()} orders, {len(pts)} stops")
    fig.update_xaxes(title="x (m)")
    fig.update_yaxes(title="y (m)", range=[0, y_high + 5])
    st.plotly_chart(style(fig), width="stretch")

def page_slotting():
    page_header("Slotting optimisation", "Slotting optimisation — put the fast movers near the depot")
    st.markdown("The same storage locations are re-assigned to products: the most picked SKUs get the locations "
                "closest to the depot (ABC / frequency rule). Three layouts are compared with the same orders.")
    slot_wave = st.slider("Orders per wave", 1, 20, 10, key="slot_wave")
    if st.toggle("Run slotting study", key="run_slot"):
        with st.spinner("Comparing current, ABC and random layouts…"):
            r = cached_slotting(df_orderlines, slot_wave, y_low, y_high)
        cur, abc, rnd = r["current"], r["abc"], r["random"]
        year_factor = lines_year / lines_number
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Current layout", f"{cur:,.0f} m")
        c2.metric("ABC re-slotted", f"{abc:,.0f} m", delta=f"-{1 - abc / cur:.1%} vs current", delta_color="inverse")
        c3.metric("Random layout (reference)", f"{rnd:,.0f} m",
                  help="Average of 3 random assignments: shows what bad slotting costs.")
        c4.metric("Extra saving per year", f"{to_cost(cur - abc, speed, wage) * year_factor:,.0f} DZD",
                  help="Current vs ABC, scaled to your 'order lines per year'.")
        st.caption(f"Your current layout is already {1 - cur / rnd:.0%} shorter than a random one. "
                   "Datasets generated with ABC slotting leave little room for gain; real warehouses usually leave more.")
        fig = px.bar(pd.DataFrame({"Layout": ["Current", "ABC re-slotted", "Random"], "Distance (m)": [cur, abc, rnd]}),
                     x="Layout", y="Distance (m)", color="Layout", title="Total walking distance by layout")
        st.plotly_chart(style(fig), width="stretch")
        moves = r["moves"].head(30).copy()
        if sku_master is not None:
            moves = moves.merge(sku_master[["SKU", "ProductName"]], on="SKU", how="left")
        st.markdown("**Top 30 SKUs by picks: current vs proposed location**")
        st.dataframe(moves, hide_index=True, width="stretch", column_config={
            "lines": st.column_config.ProgressColumn("Picks", format="%d", min_value=0,
                                                     max_value=int(moves["lines"].max())),
            "moved": st.column_config.CheckboxColumn("Move?")})
        st.session_state["slot_moves"] = r["moves"]
        csv_button(r["moves"], "⬇️ Download all proposed moves", "slotting_moves.csv")
        st.caption("Heuristic only: ignores product weight, ergonomics, family affinity and re-slotting labour cost.")
    else:
        empty_state("🔁", "Slotting study is off", "Turn on **Run slotting study** above to compare the current, ABC and random layouts.")

def page_labour():
    page_header("Labour planning", "Labour planning — how many pickers per day, and what do they cost?")
    st.markdown("Daily workload = walking time (from the routes) + handling time per line and per wave. "
                "Pickers needed = workload ÷ productive hours per picker.")
    c1, c2, c3 = st.columns(3)
    lab_wave = c1.slider("Orders per wave", 1, 20, 10, key="lab_wave")
    shift_h = c2.number_input("Shift length (h)", value=8.0, min_value=1.0, max_value=12.0)
    util = c3.slider("Utilisation (productive share)", 0.4, 0.95, 0.75,
                     help="Breaks, waiting, replenishment: assumption, replace with your own.")
    c1, c2, c3 = st.columns(3)
    sec_line = c1.number_input("Handling time per line (s)", value=30, min_value=1,
                               help="Search, pick, scan: assumption, replace with a time study.")
    sec_wave = c2.number_input("Set-up time per wave (s)", value=120, min_value=0,
                               help="Printing, cart set-up, drop at shipping: assumption.")
    target = c3.number_input("Real average order lines per day", value=2000, min_value=1, step=100,
                             help="The sample's daily shape (weekdays, Ramadan, seasons) is rescaled to this volume.")
    if st.toggle("Run labour plan", key="run_lab"):
        with st.spinner("Computing the daily workload…"):
            plan = cached_labour(df_orderlines, lab_wave, y_low, y_high, speed, wage, sec_line, sec_wave, shift_h,
                                 util, target)
            base_plan = cached_labour(df_orderlines, 1, y_low, y_high, speed, wage, sec_line, sec_wave, shift_h,
                                      util, target)
        peak = plan.loc[plan["pickers"].idxmax()]
        a1, a2, a3, a4 = st.columns(4)
        a1.metric("Average pickers / day", f"{plan['pickers'].mean():.1f}")
        a2.metric("Peak pickers", f"{int(peak['pickers'])}", help=f"Peak day: {peak['DATE']:%d/%m/%Y}")
        a3.metric("Labour cost (period)", f"{plan['cost_dzd'].sum():,.0f} DZD",
                  delta=f"-{1 - plan['cost_dzd'].sum() / base_plan['cost_dzd'].sum():.0%} vs 1 order/wave",
                  delta_color="inverse")
        a4.metric("Cost per order line", f"{plan['cost_dzd'].sum() / plan['lines'].sum():,.1f} DZD")
        fig = go.Figure()
        fig.add_trace(go.Bar(x=plan["DATE"], y=plan["pickers"], name=f"{lab_wave} orders/wave",
                             marker_color=NAVY))
        fig.add_trace(go.Scatter(x=base_plan["DATE"], y=base_plan["pickers"], mode="lines", name="1 order/wave",
                                 line=dict(color="#ef4444", width=2)))
        fig.update_layout(title="Pickers needed per day", yaxis_title="Pickers")
        st.plotly_chart(style(fig), width="stretch")
        fig = px.line(plan, x="DATE", y="cost_dzd", title="Daily labour cost (DZD)", color_discrete_sequence=[ORANGE])
        st.plotly_chart(style(fig), width="stretch")
        st.caption(f"Sample rescaled by x{plan['scale'].iloc[0]:.1f} to {target:,} lines/day. "
                   f"Peak day sits at {peak['pickers'] / max(plan['pickers'].mean(), 1e-9):.1f}x the average: "
                   "size permanent staff on the average, cover peaks with overtime or temporary labour.")
        table = plan.copy()
        table["DATE"] = table["DATE"].dt.strftime("%d/%m/%Y")
        with st.expander("📄 Daily plan table"):
            st.dataframe(table.round(1), hide_index=True, width="stretch")
            csv_button(table.round(1), "⬇️ Download plan", "labour_plan.csv")
        st.session_state["labour_plan"] = table.round(1)
    else:
        empty_state("👷", "Labour plan is off", "Turn on **Run labour plan** above to compute pickers and cost per day.")

def page_export():
    page_header("Export and PostgreSQL", "Export and PostgreSQL")
    st.markdown("#### 📥 Excel report")
    sheets = {"Summary": pd.DataFrame({"KPI": list(k_all["summary"].keys()),
                                       "Value": [float(v) if v is not None else None for v in k_all["summary"].values()]}),
              "Wave size results": df_results, "SKU KPIs": k_all["sku"], "Weekday": k_all["weekday"], "Daily": k_all["daily"]}
    for name in ("wilaya", "family"):
        if name in k_all:
            sheets[name.capitalize()] = k_all[name]
    if "slot_moves" in st.session_state:
        sheets["Slotting moves"] = st.session_state["slot_moves"]
    if "labour_plan" in st.session_state:
        sheets["Labour plan"] = st.session_state["labour_plan"]
    st.caption("Sheets: " + ", ".join(sheets) + ". Run the Slotting and Labour tabs first to include them.")
    try:
        st.download_button("⬇️ Download Excel report", ft.build_excel(sheets), file_name="warehouse_report.xlsx",
                           mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    except ImportError:
        st.error("Excel export needs openpyxl. Run: `uv add openpyxl` (or `pip install openpyxl`).")

    if ENABLE_DB_TAB:
        st.markdown("#### 🗄️ PostgreSQL")
        st.caption("Tables created: order_lines, sku_master, orders (snake_case columns, real dates, numeric coord_x / coord_y).")
        cols = st.columns(5)
        host = cols[0].text_input("Host", "localhost")
        port = int(cols[1].number_input("Port", value=5432, min_value=1, max_value=65535))
        dbname = cols[2].text_input("Database", "supply_chain")
        dbuser = cols[3].text_input("User", "postgres")
        dbpass = cols[4].text_input("Password", type="password", help="Used for this session only, never saved.")
        ok = st.checkbox("I understand that existing tables named order_lines, sku_master and orders will be replaced.")
        if st.button("Load the current dataset into PostgreSQL", disabled=not ok):
            try:
                engine = ft.make_engine(host, port, dbname, dbuser, dbpass)
                counts = ft.write_tables(engine, ft.db_frames(df_all, sku_master, orders_dz))
                st.success("Loaded: " + ", ".join(f"{t} ({n:,} rows)" for t, n in counts.items()))
            except ImportError:
                st.error("Run: `uv add sqlalchemy psycopg2-binary` (or `pip install sqlalchemy psycopg2-binary`).")
            except Exception as e:
                st.error(f"PostgreSQL error: {e}")
        st.markdown("**Run a SELECT query**")
        sample = st.selectbox("Sample queries", list(ft.SAMPLE_QUERIES))
        sql = st.text_area("SQL (SELECT only)", ft.SAMPLE_QUERIES[sample], height=150, key=f"sql_{sample}")
        if st.button("Run query"):
            try:
                res = ft.run_select(ft.make_engine(host, port, dbname, dbuser, dbpass), sql)
                st.dataframe(res, hide_index=True, width="stretch")
                csv_button(res, "⬇️ Download result", "query_result.csv")
            except ImportError:
                st.error("Run: `uv add sqlalchemy psycopg2-binary`.")
            except ValueError as e:
                st.warning(str(e))
            except Exception as e:
                st.error(f"PostgreSQL error: {e}")
    else:
        st.info("PostgreSQL features are disabled on this server (ENABLE_DB_TAB=0).")


# ======================================================================================
# Network: Numilog platforms (approximate coordinates)
# ======================================================================================
def page_network():
    page_header("Network", "Numilog network — platforms used in this project")
    st.caption("Facts come from numilog.dz and the uploaded theses; coordinates are approximate (city level).")
    net = pd.DataFrame([
        ("Head office, Alger", "Head office", 36.75, 3.06, None, "15 Route de Bachdjerah (numilog.dz)"),
        ("Bouira", "Logistics platform", 36.37, 3.90, 75000, "14 storage cells, 60-80k pallets, 250 truck spots (Merabti)"),
        ("El Khroub (Constantine)", "Logistics platform", 36.26, 6.69, 4205,
         "3,705 m² dry + 500 m² cold, 12+3 docks, WMS Reflex (Lahneche 2025)"),
        ("Hassi Ameur (Oran)", "Logistics platform", 35.70, -0.50, 18000, "5,000 m² cold + 12,000 m² ambient (Merabti)"),
        ("Setif (Brandt plant)", "Logistics platform", 36.19, 5.41, 70000,
         "37,000 m² finished goods + 34,000 m² raw materials, 12 docks each (Merabti)"),
    ], columns=["Site", "Type", "lat", "lon", "m2", "Details"])
    net["bubble"] = net["m2"].fillna(5000).pow(0.5)
    fig = px.scatter_geo(net, lat="lat", lon="lon", size="bubble", hover_name="Site", text="Site",
                         hover_data={"m2": True, "Details": True, "bubble": False, "lat": False, "lon": False},
                         color="Type", title="Platform footprint (bubble size = storage / covered area)")
    fig.update_geos(fitbounds="locations", showcountries=True, countrycolor="#94a3b8", landcolor="#e2e8f0",
                    bgcolor="rgba(0,0,0,0)", showocean=False, showland=True)
    fig.update_traces(textposition="top center")
    st.plotly_chart(style(fig), width="stretch")
    st.dataframe(net.drop(columns=["lat", "lon", "bubble"]).rename(columns={"m2": "Area (m²)"}),
                 hide_index=True, width="stretch")
    st.caption("Numilog's website also lists transport agencies in Bouira, Bejaia, Setif and Hassi Ameur, and a network of "
               "regional logistics centres (CLR).")


# ======================================================================================
# Wave planner: validate -> configure -> run -> compare -> export (logic lives in batching.py)
# ======================================================================================
def page_planner():
    page_header("Wave planner", "Wave planner: check the data, set the limits, compare strategies")
    st.caption("Wave size is counted in ORDERS. Distances are metres from a nearest-neighbour heuristic over alleys and "
               "the front/back cross-aisles: not an exact optimum. The data has a date but no time of day, so the "
               "daily cut-off is the calendar day.")
    chip = st.empty()
    df_plan = df_orderlines
    if lines_number < total_lines:       # the scope slider can cut the last order in half: leave it out
        df_plan = df_orderlines[df_orderlines["OrderNumber"] != df_orderlines["OrderNumber"].iloc[-1]]

    st.markdown("#### 1 · Data check")
    val = cached_validation(df_plan, y_low, y_high)
    vs = val["summary"]
    for e in val["errors"]:
        st.error(e)
    for w in val["warnings"]:
        st.warning(w)
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Lines read", f"{vs['rows']:,}")
    m2.metric("Lines accepted", f"{vs['accepted']:,}")
    m3.metric("Lines rejected", f"{vs['rejected']:,}")
    m4.metric("Orders held back", f"{vs['orders_held']:,}")
    if vs["rejected"]:
        st.warning(f"{vs['rejected']:,} lines were rejected. Nothing is dropped silently: the reasons are listed below.")
        st.dataframe(pd.DataFrame(list(vs["reasons"].items()), columns=["Reason", "Lines"]), hide_index=True,
                     width="stretch")
        with st.expander("Rejected lines (first 1,000)"):
            st.dataframe(val["rejected"].head(1000), hide_index=True, width="stretch")
            csv_button(val["rejected"], "⬇️ Download rejected lines", "rejected_lines.csv")
    can_run = not val["errors"] and vs["accepted"] > 0
    state = st.session_state.get("planner_status", "Ready")
    chip.markdown(chip_html("Failed" if val["errors"] else state), unsafe_allow_html=True)

    st.markdown("#### 2 · Wave configuration")
    c1, c2, c3 = st.columns(3)
    wave_orders = int(c1.number_input("Orders per wave", 1, 200, 10, help="Wave size is counted in orders."))
    max_lines = int(c2.number_input("Max lines per wave (0 = no limit)", 0, 500, 0,
                                    help="An order with more lines than this cannot fit and is reported as unassigned."))
    max_units = int(c3.number_input("Max units (PCS) per wave (0 = no limit)", 0, 100000, 0))
    chosen = st.multiselect("Strategies to compare", list(bt.STRATEGIES), default=list(bt.STRATEGIES),
                            format_func=lambda k: f"{k}: {bt.STRATEGIES[k]}")
    with st.expander("Not available yet"):
        st.caption("Order priority, destination rules and a time-of-day cut-off need columns that this dataset does not "
                   "have (priority, destination, order time). They are not shown as controls to avoid fake options.")

    st.markdown("#### 3 · Run")
    if st.button("Run planner", disabled=not (can_run and chosen)):
        try:
            chip.markdown(chip_html("Running"), unsafe_allow_html=True)
            with st.status("Running the planner…", expanded=True) as stt:
                st.write(f"{vs['accepted']:,} accepted lines, {len(chosen)} strategies")
                t0 = time.perf_counter()
                res = bt.compare_strategies(val["clean"], chosen, wave_orders, max_lines or None, max_units or None,
                                            y_low, y_high)
                stt.update(label=f"Completed in {time.perf_counter() - t0:.1f} s", state="complete")
            st.session_state["planner"] = {
                "res": res, "val": val, "ran_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "params": {"dataset": dataset_label, "lines in scope": lines_number, "orders per wave": wave_orders,
                           "max lines per wave": max_lines or "none", "max units per wave": max_units or "none",
                           "strategies": ", ".join(chosen), "y_low": y_low, "y_high": y_high}}
            st.session_state["planner_status"] = "Completed"
            log_event("Wave planner", f"{wave_orders} orders/wave", f"{len(chosen)} strategies compared in {time.perf_counter() - t0:.1f} s")
            chip.markdown(chip_html("Completed"), unsafe_allow_html=True)
        except Exception:
            logging.getLogger(__name__).exception("Wave planner failed")
            st.session_state["planner_status"] = "Failed"
            chip.markdown(chip_html("Failed"), unsafe_allow_html=True)
            st.error("The planner failed. Check the data and the limits, then run it again.")

    pl = st.session_state.get("planner")
    if pl:
        res, params = pl["res"], pl["params"]
        st.markdown("#### 4 · Results")
        cur = {"dataset": dataset_label, "lines in scope": lines_number, "y_low": y_low, "y_high": y_high}
        if any(params[k] != v for k, v in cur.items()):
            st.info("These results come from an earlier run with other data or layout settings. Run the planner again to refresh them.")
        st.caption(f"Run at {pl['ran_at']} · " + " · ".join(f"{k}: {v}" for k, v in params.items()))
        summ = res["summary"]
        top_strategy = summ.loc[summ["distance_per_line_m"].idxmin()]
        r1, r2, r3 = st.columns(3)
        r1.metric("Best strategy (metres per line)", str(top_strategy["strategy"]), help="Compared per picked line, so strategies "
                  "that leave orders unassigned are not favoured.")
        r2.metric("Saving vs baseline", f"{top_strategy['saving_vs_baseline']:.1%}")
        r3.metric("Unassigned orders (best)", f"{int(top_strategy['orders_unassigned']):,}")
        st.dataframe(summ, hide_index=True, width="stretch", column_config={
            "assignment_rate": st.column_config.ProgressColumn("Assignment rate", min_value=0, max_value=1, format="%.0f%%"),
            "saving_vs_baseline": st.column_config.NumberColumn("Saving vs baseline", format="%.1f%%"),
            "distance_m": st.column_config.NumberColumn("Distance (m)", format="%.0f"),
            "distance_per_line_m": st.column_config.NumberColumn("Distance per line (m)", format="%.2f"),
            "runtime_s": st.column_config.NumberColumn("Runtime (s)", format="%.2f")})
        fig = px.bar(summ, x="strategy", y="distance_per_line_m", color="strategy",
                     title="Walking distance per picked line (metres per line, lower is better)")
        fig.update_yaxes(title="metres per line")
        st.plotly_chart(style(fig), width="stretch")

        sel = st.selectbox("Inspect a strategy", list(res["assignments"]))
        a = res["assignments"][sel]
        st.markdown(f"**Waves of `{sel}`** (orders, lines, units, distinct stops, distance in metres)")
        st.dataframe(res["waves"][sel], hide_index=True, width="stretch")
        un = a[a["status"] == "unassigned"]
        if len(un):
            st.warning(f"{len(un):,} orders could not be placed in a wave.")
            st.dataframe(un, hide_index=True, width="stretch")
        else:
            st.success("Every valid order was placed in exactly one wave.")
        csv_button(a, "⬇️ Download assignments (CSV)", f"wave_assignments_{sel}.csv")
        try:
            st.download_button("⬇️ Download run report (Excel)",
                               ft.build_excel(bt.report_sheets(sel, res, pl["val"], params)),
                               file_name=f"wave_plan_{sel}.xlsx",
                               mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        except ImportError:
            st.error("Excel export needs openpyxl. Run: `uv add openpyxl`.")


# ======================================================================================
# Dashboard (command center) and navigation
# ======================================================================================
def page_dashboard():
    pos = ft.sku_positions(df_orderlines)
    best_n = int(best["order_per_wave"])
    n_ord_scope = df_orderlines["OrderNumber"].nunique()
    tags = f'<span class="tag">{html.escape(str(dataset_label))}</span>' + ('<span class="tag warn">Synthetic data</span>' if is_synth else "")
    st.markdown(
        f'<div class="cc-hero"><div><span class="tag">Command center</span>{tags}<h1>Warehouse Operations Overview</h1>'
        f'<p>Order batching, slotting and labour planning for your picking zone. Waves of {n1} to {n2} orders are '
        f'simulated on {lines_number:,} order lines.</p></div>'
        f'<div class="cc-art">{plan_svg(df_orderlines, pos, y_low, y_high)}'
        f'<div class="chipf" style="left:0;top:8px"><b>{n_ord_scope:,}</b>orders in scope</div>'
        f'<div class="chipf" style="right:0;bottom:8px"><b>{best_n} per wave</b>best wave size</div></div></div>',
        unsafe_allow_html=True)

    period = st.segmented_control("Period", ["All data", "Last 7 days", "Last 30 days"], default="All data",
                                  key="dash_period", label_visibility="collapsed") or "All data"
    dts = pd.to_datetime(df_all["DATE"], format=DATE_FMT)
    days = {"Last 7 days": 7, "Last 30 days": 30}.get(period)
    d_prev = None
    if days:
        newest = dts.max()
        in_cur = dts > newest - pd.Timedelta(days=days)
        in_prev = (dts > newest - pd.Timedelta(days=2 * days)) & ~in_cur
        d_cur, d_prev = df_all[in_cur], (df_all[in_prev] if in_prev.any() else None)
    else:
        d_cur = df_all
    vs = f"previous {days} days" if days else ""

    def stats(d):
        return {"orders": d["OrderNumber"].nunique(), "lines": len(d), "units": float(d["PCS"].sum()),
                "skus": d["SKU"].nunique()} if d is not None else None
    cur, prev = stats(d_cur), stats(d_prev)

    def dh(key):
        return delta_html(cur[key], prev[key], vs) if prev else ""
    daily = d_cur.groupby("DATE").size()
    peak_ratio = float(daily.max() / daily.mean())
    peak_date = pd.to_datetime(daily.idxmax(), format=DATE_FMT)

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        kpi2("📦", "Orders", f"{cur['orders']:,}", dh("orders"), "in the period")
    with c2:
        kpi2("🧾", "Order lines", f"{cur['lines']:,}", dh("lines"), "picked lines")
    with c3:
        kpi2("🔢", "Units picked", f"{cur['units']:,.0f}", dh("units"), "PCS")
    with c4:
        kpi2("🏷️", "Products picked", f"{cur['skus']:,}", dh("skus"), "distinct SKUs")
    c5, c6, c7, c8 = st.columns(4)
    with c5:
        kpi2("📋", "Lines per order", f"{cur['lines'] / cur['orders']:.2f}", note="average order size")
    with c6:
        kpi2("🚶", "Walking saved by batching", f"{saving:.0%}", note=f"best wave: {best_n} orders (scope sample)")
    with c7:
        kpi2("💰", "Estimated saving / year", f"{saved_year:,.0f} DZD", note=f"at {lines_year:,} lines per year")
    with c8:
        kpi2("📈", "Peak vs average day", f"{peak_ratio:.1f}×", note=f"peak on {peak_date:%d/%m/%Y}")

    st.write("")
    p1, p2, p3, p4 = st.columns([1.35, 1, 1, 1.05])
    with p1, st.container(key="panel_trend"):
        st.markdown('<div class="ptitle">Order lines trend</div>', unsafe_allow_html=True)
        trend = d_cur.assign(dt=dts[d_cur.index]).groupby("dt").agg(lines=("SKU", "size"), orders=("OrderNumber", "nunique")).reset_index()
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=trend["dt"], y=trend["lines"], name="Lines", fill="tozeroy", line=dict(color=CYAN, width=2.4)))
        fig.add_trace(go.Scatter(x=trend["dt"], y=trend["orders"], name="Orders", line=dict(color=TEAL, width=2)))
        fig.update_layout(height=250, legend=dict(orientation="h", y=1.12))
        st.plotly_chart(style(fig), width="stretch")
    with p2, st.container(key="panel_family"):
        if sku_master is not None:
            st.markdown('<div class="ptitle">Demand by product family</div>', unsafe_allow_html=True)
            fam = d_cur.merge(sku_master[["SKU", "Family"]], on="SKU").groupby("Family").size().reset_index(name="lines")
            fig = px.pie(fam, names="Family", values="lines", hole=0.62)
            fig.update_layout(height=250, legend=dict(font=dict(size=10)))
        else:
            st.markdown('<div class="ptitle">Order lines by weekday</div>', unsafe_allow_html=True)
            wk = d_cur.assign(day=dts[d_cur.index].dt.day_name()).groupby("day").size().reset_index(name="lines")
            fig = px.bar(wk, x="day", y="lines")
            fig.update_layout(height=250)
        st.plotly_chart(style(fig), width="stretch")
    with p3, st.container(key="panel_abc"):
        st.markdown('<div class="ptitle">ABC classes: SKUs vs picks</div>', unsafe_allow_html=True)
        sk = k_all["sku"]
        abc = sk.groupby("abc", observed=True).agg(skus=("SKU", "size"), lines=("lines", "sum")).reset_index()
        abc["Share of SKUs"] = abc["skus"] / abc["skus"].sum() * 100
        abc["Share of picks"] = abc["lines"] / abc["lines"].sum() * 100
        long = abc.melt(id_vars="abc", value_vars=["Share of SKUs", "Share of picks"], var_name="Measure", value_name="%")
        fig = px.bar(long, x="abc", y="%", color="Measure", barmode="group", color_discrete_sequence=[CYAN, NAVY])
        fig.update_layout(height=250, xaxis_title="Class", legend=dict(orientation="h", y=1.12, title_text=""))
        st.plotly_chart(style(fig), width="stretch")
    with p4, st.container(key="panel_alerts"):
        st.markdown('<div class="ptitle">Alerts</div>', unsafe_allow_html=True)
        dist = ft.depot_distances(ft.sku_positions(df_all), y_low, y_high)
        top10_avg = dist.reindex(sk.head(10)["SKU"]).mean()
        c_cls = sk[sk["abc"] == "C"]
        alert_row(rag(peak_ratio, 1.5, 2.0, higher_is_better=False), f"Peak day at {peak_ratio:.1f}× the average",
                  f"{peak_date:%d/%m/%Y}: plan temporary labour or overtime.")
        alert_row("good" if top10_avg <= dist.median() else "warn",
                  "Fast movers are close to the depot" if top10_avg <= dist.median() else "Fast movers are far from the depot",
                  f"Top-10 SKUs sit {top10_avg:.0f} m from the depot (median location {dist.median():.0f} m).")
        alert_row("warn" if len(c_cls) / len(sk) > 0.30 else "info", f"{len(c_cls) / len(sk):.0%} of SKUs are class C",
                  f"They bring {c_cls['lines'].sum() / sk['lines'].sum():.0%} of the picks: consider a reserve zone.")
        alert_row("warn" if best_n >= n2 else "good",
                  "Best wave size is at your upper limit" if best_n >= n2 else f"Best wave size ({best_n}) is inside the tested range",
                  "Raise N_MAX in the sidebar to test bigger waves." if best_n >= n2 else "The curve flattens before the limit.")

    st.write("")
    q1, q2, q3, q4 = st.columns([1.1, 1.1, 1, 0.9])
    with q1, st.container(key="panel_activity"):
        st.markdown('<div class="ptitle">Recent activity</div>', unsafe_allow_html=True)
        st.dataframe(pd.DataFrame(st.session_state.get("activity", [])), hide_index=True, width="stretch", height=230)
    with q2, st.container(key="panel_top"):
        st.markdown('<div class="ptitle">Top products by movement</div>', unsafe_allow_html=True)
        t = d_cur.assign(dt=dts[d_cur.index])
        window = pd.date_range(t["dt"].max() - pd.Timedelta(days=13), t["dt"].max())
        series = t.groupby(["SKU", "dt"]).size().unstack(fill_value=0).reindex(columns=window, fill_value=0)
        names = dict(zip(sku_master["SKU"], sku_master["ProductName"])) if sku_master is not None else {}
        top = t["SKU"].value_counts().head(5)
        rows = [{"Product": names.get(s_, s_), "Picks": int(n), "Share": n / len(t) * 100, "14-day trend": series.loc[s_].tolist()}
                for s_, n in top.items()]
        st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height=230, column_config={
            "Share": st.column_config.ProgressColumn("Share", format="%.1f%%", min_value=0, max_value=float(top.iloc[0] / len(t) * 100)),
            "14-day trend": st.column_config.LineChartColumn("14-day trend")})
    with q3, st.container(key="panel_map"):
        st.markdown('<div class="ptitle">Warehouse map</div>', unsafe_allow_html=True)
        mx, my = ft.parse_coord(d_cur["Coord"])
        loc = pd.DataFrame({"x": mx, "y": my}).groupby(["x", "y"]).size().reset_index(name="lines")
        fig = px.scatter(loc, x="x", y="y", size="lines", color="lines", color_continuous_scale="Blues")
        fig.add_trace(go.Scatter(x=[0], y=[y_low], mode="markers", marker=dict(size=11, symbol="square", color=ORANGE), name="Depot"))
        fig.update_coloraxes(showscale=False)
        fig.update_layout(height=190, showlegend=False)
        fig.update_xaxes(visible=False)
        fig.update_yaxes(visible=False)
        st.plotly_chart(style(fig), width="stretch")
        st.page_link(PAGES["map"], label="View details", icon="🗺️")
    with q4, st.container(key="panel_actions"):
        st.markdown('<div class="ptitle">Quick actions</div>', unsafe_allow_html=True)
        st.page_link(PAGES["planner"], label="Run wave planner", icon="🧭")
        st.page_link(PAGES["slotting"], label="Test a new layout", icon="🔁")
        st.page_link(PAGES["labour"], label="Plan labour", icon="👷")
        st.page_link(PAGES["export"], label="Export report", icon="📤")


PAGES = {
    "dashboard": st.Page(page_dashboard, title="Dashboard", icon="🏠", url_path="dashboard", default=True),
    "planner": st.Page(page_planner, title="Wave planner", icon="🧭", url_path="wave-planner"),
    "wave": st.Page(page_wave_size, title="Wave size", icon="📉", url_path="wave-size"),
    "methods": st.Page(page_methods, title="Batching methods", icon="🔀", url_path="batching-methods"),
    "map": st.Page(page_map, title="Warehouse map", icon="🗺️", url_path="warehouse-map"),
    "slotting": st.Page(page_slotting, title="Slotting optimisation", icon="🔁", url_path="slotting"),
    "labour": st.Page(page_labour, title="Labour planning", icon="👷", url_path="labour"),
    "kpis": st.Page(page_kpis, title="Business KPIs", icon="📊", url_path="kpis"),
    "network": st.Page(page_network, title="Network", icon="🌍", url_path="network"),
    "export": st.Page(page_export, title="Export & PostgreSQL", icon="📤", url_path="export"),
}
st.navigation({
    "Command center": [PAGES["dashboard"]],
    "Warehouse operations": [PAGES["planner"], PAGES["wave"], PAGES["methods"], PAGES["map"], PAGES["slotting"], PAGES["labour"]],
    "Supply chain analytics": [PAGES["kpis"], PAGES["network"]],
    "Data management": [PAGES["export"]],
}).run()
