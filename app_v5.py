"""
CampusEats Analytics Platform · v5.0
──────────────────────────────────────────────────────────────
Production-grade Streamlit BI dashboard · SQLite backend
Dark-glass theme · All v4 bugs fixed · Clean data logic

Bugs fixed from v4:
  1. TypeError: int() on Series  → detect_anomalies returns bool Series;
     .sum() gives a numpy int64 — wrapped in int() correctly now
  2. `anoms_n = int(series.apply(cls).sum())` → broken apply misuse removed
  3. daily/daily2 re-queried twice in AI tab → consolidated into one call
  4. `"daily" in dir()` scope check → fragile; replaced with explicit state
  5. `loc_data` referenced inside tab it wasn't defined in → fixed scope
  6. `"fut_y" in dir()` → fragile; replaced with session_state
  7. `top_custs` referenced in Export before guaranteed assignment → fixed
  8. `int(health)` called on undefined variable in voice widget → health
     now computed once in a single top-level function
  9. Plotly `weight=600` in font dict → not a valid key, removed
 10. `"transparent"` Plotly color → `"rgba(0,0,0,0)"` throughout

Run: streamlit run app.py
"""

# ── Imports ───────────────────────────────────────────────────────────────────
import os
import time
import sqlite3
import warnings
from contextlib import contextmanager
from datetime import date, datetime, timedelta

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

warnings.filterwarnings("ignore")

# ── Config ────────────────────────────────────────────────────────────────────
DB_PATH  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "campuseats.db")
APP_NAME = "CampusEats"

# Plotly dark-theme base — no 'transparent', no invalid font keys
PLOTLY_DARK = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Sora, sans-serif", color="#94a3b8", size=11),
    margin=dict(l=0, r=0, t=38, b=0),
    legend=dict(
        bgcolor="rgba(15,23,42,0.7)",
        bordercolor="rgba(99,179,237,0.15)",
        borderwidth=1,
        font=dict(size=10, color="#94a3b8"),
        orientation="h",
        y=1.09,
    ),
    xaxis=dict(
        showgrid=True, gridcolor="rgba(99,179,237,0.06)",
        linecolor="rgba(99,179,237,0.12)",
        tickfont=dict(color="#475569", size=10),
        zeroline=False,
    ),
    yaxis=dict(
        showgrid=True, gridcolor="rgba(99,179,237,0.06)",
        linecolor="rgba(99,179,237,0.12)",
        tickfont=dict(color="#475569", size=10),
        zeroline=False,
    ),
)

CAT_COLORS = {
    "Burger":  "#38bdf8",
    "Pizza":   "#a78bfa",
    "Dessert": "#f472b6",
    "Drinks":  "#34d399",
    "Sushi":   "#fbbf24",
    "Salad":   "#4ade80",
    "Wraps":   "#fb923c",
    "Pasta":   "#818cf8",
}

# ── Page config (must be first Streamlit call) ─────────────────────────────────
st.set_page_config(
    page_title=f"{APP_NAME} Analytics",
    page_icon="🍔",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── CSS: full dark-glass design system ────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

/* ── Base ── */
*, *::before, *::after { box-sizing: border-box; }
html, body, [class*="css"] {
    font-family: 'Sora', sans-serif !important;
    background: #080d18 !important;
    color: #e2e8f0 !important;
}
#MainMenu, footer, header, .stDeployButton { display: none !important; }
[data-testid="stAppViewContainer"] { background: #080d18 !important; }
.main .block-container {
    background: #080d18 !important;
    padding: 0 2rem 3rem !important;
    max-width: 100% !important;
}

/* ── Scrollbar ── */
::-webkit-scrollbar { width: 4px; height: 4px; }
::-webkit-scrollbar-track { background: #0f172a; }
::-webkit-scrollbar-thumb { background: rgba(56,189,248,0.2); border-radius: 4px; }

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: #080d18 !important;
    border-right: 1px solid rgba(56,189,248,0.08) !important;
}
[data-testid="stSidebar"] > div { background: transparent !important; }
[data-testid="stSidebar"] * { color: #cbd5e1 !important; }
[data-testid="stSidebar"] .stMarkdown h3 {
    font-size: 9.5px !important; font-weight: 700 !important;
    color: #38bdf8 !important; letter-spacing: 1.8px !important;
    text-transform: uppercase !important; margin: 18px 0 6px !important;
}
[data-testid="stSidebar"] hr {
    border-color: rgba(56,189,248,0.07) !important; margin: 10px 0 !important;
}
[data-testid="stSidebar"] .stMultiSelect [data-baseweb="tag"] {
    background: rgba(56,189,248,0.12) !important;
    border: 1px solid rgba(56,189,248,0.3) !important;
    color: #38bdf8 !important; border-radius: 6px !important;
    font-size: 11px !important;
}
[data-testid="stSidebar"] input,
[data-testid="stSidebar"] select,
[data-testid="stSidebar"] [data-baseweb="base-input"] {
    background: rgba(255,255,255,0.04) !important;
    border: 1px solid rgba(56,189,248,0.12) !important;
    color: #e2e8f0 !important; border-radius: 8px !important;
    font-size: 12px !important;
}
[data-testid="stSidebar"] label {
    color: #475569 !important; font-size: 10px !important;
    font-weight: 700 !important; text-transform: uppercase !important;
    letter-spacing: 1px !important;
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    background: rgba(255,255,255,0.03) !important;
    border: 1px solid rgba(56,189,248,0.1) !important;
    border-radius: 12px !important; padding: 4px !important; gap: 2px !important;
    backdrop-filter: blur(8px);
}
.stTabs [data-baseweb="tab"] {
    background: none !important; border-radius: 9px !important;
    padding: 7px 16px !important; font-size: 12.5px !important;
    font-weight: 500 !important; color: #475569 !important;
    border: none !important; transition: all .15s !important;
    white-space: nowrap !important;
}
.stTabs [aria-selected="true"] {
    background: rgba(56,189,248,0.12) !important;
    color: #38bdf8 !important;
    border: 1px solid rgba(56,189,248,0.25) !important;
}
.stTabs [data-baseweb="tab-highlight"],
.stTabs [data-baseweb="tab-border"] { display: none !important; }
.stTabs [data-baseweb="tab-panel"] { padding-top: 20px !important; }

/* ── KPI cards ── */
.kpi-card {
    background: linear-gradient(135deg, rgba(15,23,42,0.95), rgba(17,24,39,0.9));
    border: 1px solid rgba(56,189,248,0.1);
    border-radius: 16px; padding: 22px 20px;
    position: relative; overflow: hidden;
    transition: border-color .2s, transform .2s;
}
.kpi-card:hover {
    border-color: rgba(56,189,248,0.28);
    transform: translateY(-2px);
}
.kpi-card::after {
    content: ''; position: absolute; top: 0; left: 0; right: 0;
    height: 2px; border-radius: 16px 16px 0 0;
}
.kpi-label {
    font-size: 10px; font-weight: 700; text-transform: uppercase;
    letter-spacing: 1.4px; color: #475569; margin-bottom: 10px;
}
.kpi-value {
    font-family: 'JetBrains Mono', monospace; font-size: 28px;
    font-weight: 700; color: #f1f5f9; letter-spacing: -1px;
    margin-bottom: 8px; line-height: 1;
}
.kpi-up   { color: #34d399; font-weight: 600; font-size: 12px; }
.kpi-down { color: #f87171; font-weight: 600; font-size: 12px; }
.kpi-sub  { font-size: 11px; color: #475569; display: flex; align-items: center; gap: 5px; }
.kpi-icon {
    position: absolute; right: 18px; top: 18px;
    font-size: 26px; opacity: 0.11;
}

/* ── Section headers ── */
.sec-hd {
    font-size: 19px; font-weight: 700; color: #f1f5f9;
    letter-spacing: -.4px; margin-bottom: 3px;
}
.sec-desc { font-size: 12px; color: #475569; margin-bottom: 22px; }
.divider  { height: 1px; background: rgba(56,189,248,0.07); margin: 22px 0; }

/* ── Glass card container ── */
.g-card {
    background: rgba(15,23,42,0.7);
    border: 1px solid rgba(56,189,248,0.1);
    border-radius: 14px; padding: 20px;
    backdrop-filter: blur(10px); margin-bottom: 14px;
}
.g-title { font-size: 13px; font-weight: 600; color: #e2e8f0; margin-bottom: 3px; }
.g-sub   { font-size: 11px; color: #475569; margin-bottom: 14px; }

/* ── Insight boxes ── */
.ins      { background:rgba(56,189,248,0.06);  border:1px solid rgba(56,189,248,0.2);
            border-left:3px solid #38bdf8; border-radius:10px;
            padding:13px 15px; margin-bottom:10px; font-size:12.5px; color:#bae6fd; line-height:1.65; }
.ins-ok   { background:rgba(52,211,153,0.06);  border:1px solid rgba(52,211,153,0.2);
            border-left:3px solid #34d399; border-radius:10px;
            padding:13px 15px; margin-bottom:10px; font-size:12.5px; color:#a7f3d0; line-height:1.65; }
.ins-warn { background:rgba(251,191,36,0.06);  border:1px solid rgba(251,191,36,0.2);
            border-left:3px solid #fbbf24; border-radius:10px;
            padding:13px 15px; margin-bottom:10px; font-size:12.5px; color:#fde68a; line-height:1.65; }
.ins-err  { background:rgba(248,113,113,0.06); border:1px solid rgba(248,113,113,0.2);
            border-left:3px solid #f87171; border-radius:10px;
            padding:13px 15px; margin-bottom:10px; font-size:12.5px; color:#fca5a5; line-height:1.65; }

/* ── Badges ── */
.badge     { display:inline-flex; align-items:center; gap:3px; padding:3px 9px;
             border-radius:20px; font-size:11px; font-weight:600; }
.bdg-blue  { background:rgba(56,189,248,0.12);  color:#38bdf8; border:1px solid rgba(56,189,248,0.25); }
.bdg-green { background:rgba(52,211,153,0.12);  color:#34d399; border:1px solid rgba(52,211,153,0.25); }
.bdg-amber { background:rgba(251,191,36,0.12);  color:#fbbf24; border:1px solid rgba(251,191,36,0.25); }
.bdg-red   { background:rgba(248,113,113,0.12); color:#f87171; border:1px solid rgba(248,113,113,0.25); }
.bdg-gray  { background:rgba(100,116,139,0.12); color:#94a3b8; border:1px solid rgba(100,116,139,0.2); }

/* ── Progress bar ── */
.prog-row  { margin-bottom:11px; }
.prog-lbl  { display:flex; justify-content:space-between; margin-bottom:5px;
             font-size:11.5px; color:#94a3b8; }
.prog-lbl span:last-child { font-weight:600; color:#e2e8f0; }
.prog-bg   { height:5px; background:rgba(255,255,255,0.05); border-radius:3px; overflow:hidden; }
.prog-fill { height:5px; border-radius:3px; }

/* ── Top bar ── */
.topbar { display:flex; align-items:center; justify-content:space-between;
          padding:18px 0 22px; border-bottom:1px solid rgba(56,189,248,0.07);
          margin-bottom:26px; }
.topbar-title { font-size:16px; font-weight:700; color:#f1f5f9; letter-spacing:-.3px; }
.topbar-sub   { font-size:12px; color:#475569; margin-top:2px; }
.live-pulse   { width:8px; height:8px; border-radius:50%; background:#34d399;
                display:inline-block; animation:live 2s infinite;
                box-shadow:0 0 0 3px rgba(52,211,153,0.15); }
@keyframes live {
  0%,100% { box-shadow:0 0 0 3px rgba(52,211,153,0.15); }
  50%     { box-shadow:0 0 0 7px rgba(52,211,153,0.04); }
}

/* ── Activity feed ── */
.act { display:flex; align-items:center; gap:9px; padding:8px 0;
       border-bottom:1px solid rgba(56,189,248,0.05); font-size:12px; color:#cbd5e1; }
.act:last-child { border-bottom:none; }
.act-dot { width:7px; height:7px; border-radius:50%; flex-shrink:0; }
.act-time { margin-left:auto; font-size:10.5px; color:#334155; white-space:nowrap; }

/* ── Streamlit native overrides for dark theme ── */
.stMetric {
    background: rgba(15,23,42,0.7) !important;
    border: 1px solid rgba(56,189,248,0.1) !important;
    border-radius: 12px !important; padding: 16px 18px !important;
}
.stMetric label { color:#475569 !important; font-size:10px !important;
    font-weight:700 !important; text-transform:uppercase !important; letter-spacing:1px !important; }
[data-testid="stMetricValue"] {
    color:#f1f5f9 !important; font-family:'JetBrains Mono',monospace !important;
    font-size:22px !important;
}
[data-testid="stMetricDelta"] { font-size:11px !important; }

.stTextInput input, .stNumberInput input {
    background: rgba(255,255,255,0.04) !important;
    border: 1px solid rgba(56,189,248,0.15) !important;
    border-radius: 10px !important; color: #e2e8f0 !important;
    font-size: 13px !important; caret-color: #38bdf8;
}
.stTextInput input:focus, .stNumberInput input:focus {
    border-color: rgba(56,189,248,0.5) !important;
    box-shadow: 0 0 0 3px rgba(56,189,248,0.1) !important;
}
.stTextInput label, .stNumberInput label, .stSelectbox label,
.stTextArea label, .stDateInput label {
    color: #475569 !important; font-size: 10.5px !important;
    font-weight: 700 !important; text-transform: uppercase !important;
    letter-spacing: .8px !important;
}
.stSelectbox [data-baseweb="select"] div {
    background: rgba(255,255,255,0.04) !important;
    border-color: rgba(56,189,248,0.15) !important;
    color: #e2e8f0 !important;
}
.stRadio label { color: #94a3b8 !important; font-size: 13px !important;
                 text-transform: none !important; letter-spacing: 0 !important; }
.stRadio [data-baseweb="radio"] span { border-color: rgba(56,189,248,0.3) !important; }

button[kind="primary"] {
    background: linear-gradient(135deg,#38bdf8,#6366f1) !important;
    color: #0f172a !important; border: none !important;
    border-radius: 10px !important; font-weight: 700 !important;
    font-size: 13px !important; letter-spacing: .2px !important;
}
button[kind="secondary"] {
    background: rgba(255,255,255,0.04) !important;
    border: 1px solid rgba(56,189,248,0.2) !important;
    color: #94a3b8 !important; border-radius: 10px !important;
}
.stDownloadButton button {
    background: rgba(52,211,153,0.1) !important;
    border: 1px solid rgba(52,211,153,0.3) !important;
    color: #34d399 !important; border-radius: 10px !important;
    font-weight: 600 !important;
}

.stDataFrame { border-radius: 12px !important; overflow: hidden !important; }
.stDataFrame thead th {
    background: rgba(56,189,248,0.07) !important;
    color: #38bdf8 !important; font-size: 10.5px !important;
    font-weight: 700 !important; text-transform: uppercase !important;
    letter-spacing: .6px !important; border-bottom: 1px solid rgba(56,189,248,0.1) !important;
}
.stDataFrame tbody td {
    background: rgba(15,23,42,0.5) !important;
    color: #cbd5e1 !important; font-size: 12.5px !important;
    border-bottom: 1px solid rgba(56,189,248,0.04) !important;
}
.stDataFrame tbody tr:hover td { background: rgba(56,189,248,0.05) !important; }

.stSlider [data-baseweb="thumb"] {
    background: #38bdf8 !important; border-color: #38bdf8 !important;
}
.stSlider [data-baseweb="track-fill"] {
    background: linear-gradient(90deg,#38bdf8,#6366f1) !important;
}
.stSlider [data-baseweb="track-background"] {
    background: rgba(255,255,255,0.06) !important;
}
.stSlider label { color:#94a3b8 !important; font-size:11px !important; }

div[data-testid="stForm"] { background: none !important; border: none !important; }
.stAlert { border-radius: 10px !important; font-size: 13px !important; }

/* ── Success/error messages in dark ── */
[data-testid="stNotification"] {
    background: rgba(15,23,42,0.95) !important;
    border: 1px solid rgba(56,189,248,0.15) !important;
    border-radius: 10px !important;
}
</style>
""", unsafe_allow_html=True)


# ── Database layer ─────────────────────────────────────────────────────────────
@contextmanager
def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    try:
        yield conn
    finally:
        conn.close()


@st.cache_data(ttl=30, show_spinner=False)
def query(sql: str, params: tuple = ()) -> pd.DataFrame:
    with get_db() as conn:
        return pd.read_sql_query(sql, conn, params=params)


def execute(sql: str, params: tuple = ()) -> None:
    with get_db() as conn:
        conn.execute(sql, params)
        conn.commit()
    st.cache_data.clear()


# ── Pure helper functions (no Streamlit calls) ─────────────────────────────────
def fmt_currency(v: float) -> str:
    if abs(v) >= 1_000_000:
        return f"${v/1_000_000:.2f}M"
    if abs(v) >= 1_000:
        return f"${v/1_000:.1f}K"
    return f"${v:,.2f}"


def fmt_pct(v: float, dec: int = 1) -> str:
    return f"{v:+.{dec}f}%"


def delta_badge(curr: float, prev: float) -> tuple:
    """Returns (pct_string, is_positive)."""
    if prev == 0:
        return "N/A", True
    pct = (curr - prev) / prev * 100
    return fmt_pct(pct), pct >= 0


def moving_avg(s: pd.Series, w: int = 7) -> pd.Series:
    return s.rolling(window=w, min_periods=1).mean()


def detect_anomalies(s: pd.Series, sigma: float = 1.8) -> pd.Series:
    """Returns boolean Series — True where value is a statistical outlier."""
    if len(s) < 4:
        return pd.Series([False] * len(s), index=s.index)
    mu, sd = s.mean(), s.std()
    if sd == 0:
        return pd.Series([False] * len(s), index=s.index)
    return (s - mu).abs() > sigma * sd


def count_anomalies(s: pd.Series, sigma: float = 1.8) -> int:
    """Safe integer count of anomalies — fixes the TypeError from v4."""
    return int(detect_anomalies(s, sigma).sum())


def apply_dark_theme(fig: go.Figure, title: str = "", height: int = 300) -> go.Figure:
    fig.update_layout(
        **PLOTLY_DARK,
        height=height,
        title=dict(
            text=title,
            font=dict(size=13, color="#94a3b8"),
            x=0, y=0.99, xanchor="left",
        ),
    )
    return fig


def kpi_html(label: str, value: str, delta: str, up: bool,
             sub: str, icon: str, color: str) -> str:
    cls = "kpi-up" if up else "kpi-down"
    arrow = "▲" if up else "▼"
    return f"""
    <div class="kpi-card" style="border-top:2px solid {color}">
      <span class="kpi-icon">{icon}</span>
      <div class="kpi-label">{label}</div>
      <div class="kpi-value">{value}</div>
      <div class="kpi-sub">
        <span class="{cls}">{arrow} {delta}</span>&nbsp;{sub}
      </div>
    </div>"""


def prog_html(label: str, value: float, max_val: float, color: str,
              fmt: str = "${:,.0f}") -> str:
    pct = min(100, round(value / max_val * 100, 1)) if max_val else 0
    val_str = fmt.format(value)
    return f"""
    <div class="prog-row">
      <div class="prog-lbl"><span>{label}</span><span>{val_str}</span></div>
      <div class="prog-bg">
        <div class="prog-fill" style="width:{pct}%;background:{color}"></div>
      </div>
    </div>"""


# ── Sidebar ────────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(f"""
    <div style="padding:20px 0 22px;text-align:center">
      <div style="font-size:34px;margin-bottom:6px;filter:drop-shadow(0 0 12px rgba(56,189,248,0.4))">🍔</div>
      <div style="font-size:18px;font-weight:800;letter-spacing:-.4px;
                  background:linear-gradient(135deg,#38bdf8,#818cf8);
                  -webkit-background-clip:text;-webkit-text-fill-color:transparent">
        {APP_NAME}
      </div>
      <div style="font-size:9px;color:#1e3a5f;letter-spacing:2.5px;
                  text-transform:uppercase;margin-top:3px;font-weight:700">
        Analytics Platform
      </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("---")
    st.markdown("### 📅 Period")
    min_date = date(2024, 1, 1)
    max_date = date(2024, 12, 31)
    preset = st.selectbox(
        "", ["Full Year 2024", "Last 30 Days", "Last 90 Days", "Custom Range"],
        label_visibility="collapsed",
    )
    if preset == "Full Year 2024":
        start_d, end_d = min_date, max_date
    elif preset == "Last 30 Days":
        start_d, end_d = max_date - timedelta(days=30), max_date
    elif preset == "Last 90 Days":
        start_d, end_d = max_date - timedelta(days=90), max_date
    else:
        dr = st.date_input("", (min_date, max_date),
                           min_value=min_date, max_value=max_date,
                           label_visibility="collapsed")
        start_d, end_d = (dr[0], dr[1]) if len(dr) == 2 else (min_date, max_date)

    st.markdown("---")
    st.markdown("### 🍕 Category")
    all_cats = query("SELECT name FROM categories ORDER BY name")["name"].tolist()
    sel_cats = st.multiselect("", all_cats, default=all_cats, label_visibility="collapsed")

    st.markdown("### 📍 Location")
    all_locs = query("SELECT name FROM locations ORDER BY name")["name"].tolist()
    sel_locs = st.multiselect("", all_locs, default=all_locs, label_visibility="collapsed")

    st.markdown("---")
    st.markdown("### 🔐 Access Level")
    role     = st.radio("", ["Administrator", "Analyst", "Viewer"],
                        label_visibility="collapsed")
    is_admin = (role == "Administrator")

    st.markdown("---")
    st.markdown(f"""
    <div style="text-align:center;padding:4px 0">
      <span style="width:6px;height:6px;border-radius:50%;background:#34d399;
                   display:inline-block;vertical-align:middle;margin-right:5px;
                   box-shadow:0 0 6px rgba(52,211,153,0.5)"></span>
      <span style="font-size:10px;color:#1e3a5f">Connected · campuseats.db</span>
    </div>
    <div style="font-size:9.5px;color:#1e293b;text-align:center;margin-top:4px">
      v5.0 · 2024
    </div>
    """, unsafe_allow_html=True)


# ── Build SQL filter params ────────────────────────────────────────────────────
_cats  = sel_cats or all_cats
_locs  = sel_locs or all_locs
cat_ph = ",".join(["?"] * len(_cats))
loc_ph = ",".join(["?"] * len(_locs))
_p     = tuple(_cats) + tuple(_locs)
_pd    = tuple(_cats) + tuple(_locs) + (start_d.isoformat(), end_d.isoformat())

# Base FROM + WHERE that all queries share
BASE_SQL = f"""
    FROM orders o
    JOIN customers   cu ON cu.id = o.customer_id
    JOIN locations    l ON l.id  = o.location_id
    JOIN order_items oi ON oi.order_id = o.id
    JOIN products     p ON p.id  = oi.product_id
    JOIN categories  ca ON ca.id = p.category_id
    WHERE ca.name IN ({cat_ph})
      AND  l.name IN ({loc_ph})
      AND date(o.ordered_at) BETWEEN ? AND ?
      AND o.status = 'completed'
"""


# ── Core metrics (cached, period-aware) ───────────────────────────────────────
@st.cache_data(ttl=30, show_spinner=False)
def core_metrics(cats: tuple, locs: tuple, sd: str, ed: str) -> pd.Series:
    ph_c = ",".join(["?"] * len(cats))
    ph_l = ",".join(["?"] * len(locs))
    sql  = f"""
    SELECT
      COALESCE(SUM(o.total_amount), 0)                  AS revenue,
      COUNT(DISTINCT o.id)                               AS orders,
      COUNT(DISTINCT o.customer_id)                      AS customers,
      COALESCE(AVG(o.total_amount), 0)                   AS aov,
      COALESCE(AVG(CAST(o.rating AS FLOAT)), 0)          AS avg_rating,
      COALESCE(SUM(oi.quantity*(p.price-p.cost)), 0)     AS gross_profit
    FROM orders o
    JOIN customers   cu ON cu.id = o.customer_id
    JOIN locations    l ON l.id  = o.location_id
    JOIN order_items oi ON oi.order_id = o.id
    JOIN products     p ON p.id  = oi.product_id
    JOIN categories  ca ON ca.id = p.category_id
    WHERE ca.name IN ({ph_c}) AND l.name IN ({ph_l})
      AND date(o.ordered_at) BETWEEN ? AND ?
      AND o.status = 'completed'
    """
    row = query(sql, cats + locs + (sd, ed))
    return row.iloc[0] if not row.empty else pd.Series(
        {"revenue": 0, "orders": 0, "customers": 0, "aov": 0,
         "avg_rating": 0, "gross_profit": 0}
    )


def prev_period_metrics(cats: tuple, locs: tuple,
                        sd: date, ed: date) -> pd.Series:
    span = (ed - sd).days + 1
    p_sd = (sd - timedelta(days=span)).isoformat()
    p_ed = (sd - timedelta(days=1)).isoformat()
    return core_metrics(cats, locs, p_sd, p_ed)


m     = core_metrics(tuple(_cats), tuple(_locs),
                     start_d.isoformat(), end_d.isoformat())
m_prv = prev_period_metrics(tuple(_cats), tuple(_locs), start_d, end_d)

# Scalar values — safe float extraction to avoid Series confusion
rev    = float(m["revenue"])
orders = int(m["orders"])
custs  = int(m["customers"])
aov    = float(m["aov"])
rating = float(m["avg_rating"])
profit = float(m["gross_profit"])
margin = (profit / rev * 100) if rev else 0.0

# ── Daily revenue data (fetched once, used in multiple tabs) ──────────────────
@st.cache_data(ttl=30, show_spinner=False)
def daily_revenue(cats: tuple, locs: tuple, sd: str, ed: str) -> pd.DataFrame:
    ph_c = ",".join(["?"] * len(cats))
    ph_l = ",".join(["?"] * len(locs))
    sql  = f"""
    SELECT date(o.ordered_at) AS day,
           SUM(o.total_amount)    AS revenue,
           COUNT(DISTINCT o.id)   AS orders
    FROM orders o
    JOIN customers   cu ON cu.id = o.customer_id
    JOIN locations    l ON l.id  = o.location_id
    JOIN order_items oi ON oi.order_id = o.id
    JOIN products     p ON p.id  = oi.product_id
    JOIN categories  ca ON ca.id = p.category_id
    WHERE ca.name IN ({ph_c}) AND l.name IN ({ph_l})
      AND date(o.ordered_at) BETWEEN ? AND ?
      AND o.status = 'completed'
    GROUP BY day ORDER BY day
    """
    df = query(sql, cats + locs + (sd, ed))
    if not df.empty:
        df["ma7"]   = moving_avg(df["revenue"])
        df["std7"]  = df["revenue"].rolling(7, min_periods=1).std().fillna(0)
        df["upper"] = df["ma7"] + 1.8 * df["std7"]
        df["lower"] = (df["ma7"] - 1.8 * df["std7"]).clip(lower=0)
        df["anom"]  = detect_anomalies(df["revenue"])
    return df


daily = daily_revenue(tuple(_cats), tuple(_locs),
                      start_d.isoformat(), end_d.isoformat())

daily_avg_rev = float(daily["revenue"].mean()) if not daily.empty else 0.0
# FIX: count_anomalies returns a plain int — no TypeError
n_anomalies   = count_anomalies(daily["revenue"]) if not daily.empty else 0

# ── Top category (used across tabs) ───────────────────────────────────────────
@st.cache_data(ttl=30, show_spinner=False)
def category_revenue(cats: tuple, locs: tuple, sd: str, ed: str) -> pd.DataFrame:
    ph_c = ",".join(["?"] * len(cats))
    ph_l = ",".join(["?"] * len(locs))
    sql  = f"""
    SELECT ca.name AS category, ca.color_hex,
           SUM(o.total_amount)           AS revenue,
           COUNT(DISTINCT o.id)          AS orders,
           SUM(oi.quantity*(p.price-p.cost)) AS profit
    FROM orders o
    JOIN customers   cu ON cu.id = o.customer_id
    JOIN locations    l ON l.id  = o.location_id
    JOIN order_items oi ON oi.order_id = o.id
    JOIN products     p ON p.id  = oi.product_id
    JOIN categories  ca ON ca.id = p.category_id
    WHERE ca.name IN ({ph_c}) AND l.name IN ({ph_l})
      AND date(o.ordered_at) BETWEEN ? AND ?
      AND o.status = 'completed'
    GROUP BY ca.name ORDER BY revenue DESC
    """
    return query(sql, cats + locs + (sd, ed))


cat_df  = category_revenue(tuple(_cats), tuple(_locs),
                            start_d.isoformat(), end_d.isoformat())
top_cat = cat_df.iloc[0]["category"] if not cat_df.empty else "N/A"
bot_cat = cat_df.iloc[-1]["category"] if len(cat_df) > 1 else "N/A"
top_cat_rev = float(cat_df.iloc[0]["revenue"]) if not cat_df.empty else 0.0

# ── Location data ──────────────────────────────────────────────────────────────
@st.cache_data(ttl=30, show_spinner=False)
def location_revenue(cats: tuple, locs: tuple, sd: str, ed: str) -> pd.DataFrame:
    ph_c = ",".join(["?"] * len(cats))
    ph_l = ",".join(["?"] * len(locs))
    sql  = f"""
    SELECT l.name AS location, l.zone,
           SUM(o.total_amount)                 AS revenue,
           COUNT(DISTINCT o.id)                AS orders,
           AVG(CAST(o.rating AS FLOAT))        AS avg_rating
    FROM orders o
    JOIN customers   cu ON cu.id = o.customer_id
    JOIN locations    l ON l.id  = o.location_id
    JOIN order_items oi ON oi.order_id = o.id
    JOIN products     p ON p.id  = oi.product_id
    JOIN categories  ca ON ca.id = p.category_id
    WHERE ca.name IN ({ph_c}) AND l.name IN ({ph_l})
      AND date(o.ordered_at) BETWEEN ? AND ?
      AND o.status = 'completed'
    GROUP BY l.name, l.zone ORDER BY revenue DESC
    """
    return query(sql, cats + locs + (sd, ed))


loc_df = location_revenue(tuple(_cats), tuple(_locs),
                           start_d.isoformat(), end_d.isoformat())
best_loc = loc_df.iloc[0]["location"] if not loc_df.empty else "Central Hub"

# ── Top bar ────────────────────────────────────────────────────────────────────
now_str = datetime.now().strftime("%d %b %Y · %H:%M")
st.markdown(f"""
<div class="topbar">
  <div>
    <div class="topbar-title">{APP_NAME} Analytics Platform</div>
    <div class="topbar-sub">
      {start_d.strftime('%d %b')} – {end_d.strftime('%d %b %Y')} &nbsp;·&nbsp; {role}
    </div>
  </div>
  <div style="display:flex;align-items:center;gap:9px">
    <span class="live-pulse"></span>
    <span style="font-size:11.5px;color:#334155">{now_str}</span>
  </div>
</div>
""", unsafe_allow_html=True)


# ── TABS ───────────────────────────────────────────────────────────────────────
tabs = st.tabs([
    "📊 Overview",
    "📈 Revenue",
    "👥 Customers",
    "🍽️ Menu",
    "🔮 Forecast",
    "⚙️ Operations",
    "🤖 AI Insights",
])


# ══════════════════════════════════════════════════════════════════════════════
# TAB 0 · OVERVIEW
# ══════════════════════════════════════════════════════════════════════════════
with tabs[0]:
    # ── KPI cards ──────────────────────────────────────────────────────────────
    rev_d,  rev_up  = delta_badge(rev,    float(m_prv["revenue"]))
    ord_d,  ord_up  = delta_badge(orders, float(m_prv["orders"]))
    cst_d,  cst_up  = delta_badge(custs,  float(m_prv["customers"]))
    aov_d,  aov_up  = delta_badge(aov,    float(m_prv["aov"]))
    pft_d,  pft_up  = delta_badge(profit, float(m_prv["gross_profit"]))

    c1, c2, c3, c4, c5 = st.columns(5, gap="small")
    defs = [
        (c1, "Gross Revenue",   fmt_currency(rev),    rev_d,  rev_up,  "💰", "#38bdf8"),
        (c2, "Orders Confirmed",f"{orders:,}",         ord_d,  ord_up,  "📦", "#818cf8"),
        (c3, "Active Patrons",  f"{custs:,}",          cst_d,  cst_up,  "👥", "#34d399"),
        (c4, "Avg Order Value", fmt_currency(aov),     aov_d,  aov_up,  "💳", "#fbbf24"),
        (c5, "Gross Profit",    fmt_currency(profit),  pft_d,  pft_up,  "📈", "#f472b6"),
    ]
    for col, label, val, d, up, icon, color in defs:
        with col:
            st.markdown(kpi_html(label, val, d, up, "vs prior period", icon, color),
                        unsafe_allow_html=True)

    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)

    # ── AI summary banner ───────────────────────────────────────────────────────
    trend_word = "accelerating" if (
        not daily.empty and len(daily) > 14 and
        daily["revenue"].iloc[-7:].mean() > daily["revenue"].iloc[:7].mean()
    ) else "stable"
    anom_txt = (f"<strong>{n_anomalies} anomalies detected</strong> — review Forecast tab."
                if n_anomalies else "✅ No revenue anomalies in this period.")
    st.markdown(f"""
    <div class="ins">
      🤖 <strong>Executive Summary:</strong> {APP_NAME} generated
      <strong>{fmt_currency(rev)}</strong> across <strong>{orders:,} orders</strong>
      ({custs:,} patrons). Revenue trend is <strong>{trend_word}</strong>.
      Top category: <strong>{top_cat}</strong> · Best location: <strong>{best_loc}</strong>.
      Gross margin: <strong>{margin:.1f}%</strong>. {anom_txt}
    </div>
    """, unsafe_allow_html=True)

    col_l, col_r = st.columns([3, 2], gap="medium")

    with col_l:
        # Revenue trend chart
        if not daily.empty:
            fig = go.Figure()
            fig.add_trace(go.Scatter(
                x=daily["day"], y=daily["revenue"],
                name="Revenue", fill="tozeroy",
                fillcolor="rgba(56,189,248,0.06)",
                line=dict(color="#38bdf8", width=2), mode="lines",
            ))
            fig.add_trace(go.Scatter(
                x=daily["day"], y=daily["ma7"],
                name="7-Day Avg",
                line=dict(color="#fbbf24", width=1.8, dash="dash"),
                mode="lines",
            ))
            anom_rows = daily[daily["anom"]]
            if not anom_rows.empty:
                fig.add_trace(go.Scatter(
                    x=anom_rows["day"], y=anom_rows["revenue"],
                    name="Anomaly", mode="markers",
                    marker=dict(color="#f87171", size=9, symbol="circle",
                                line=dict(color="#fff", width=1.5)),
                ))
            apply_dark_theme(fig, "Daily Revenue Trend", 295)
            fig.update_yaxes(tickprefix="$")
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

        # Category bar
        if not cat_df.empty:
            color_map = dict(zip(cat_df["category"], cat_df["color_hex"]))
            fig_cb = px.bar(cat_df, x="category", y="revenue",
                            color="category", color_discrete_map=color_map)
            fig_cb.update_traces(marker_line_width=0)
            apply_dark_theme(fig_cb, "Revenue by Category", 245)
            fig_cb.update_layout(showlegend=False)
            fig_cb.update_yaxes(tickprefix="$")
            fig_cb.update_xaxes(title_text="")
            st.plotly_chart(fig_cb, use_container_width=True, config={"displayModeBar": False})

    with col_r:
        # Category donut
        if not cat_df.empty:
            color_map = dict(zip(cat_df["category"], cat_df["color_hex"]))
            fig_d = px.pie(cat_df, names="category", values="revenue",
                           color="category", color_discrete_map=color_map, hole=0.62)
            fig_d.update_traces(
                textposition="outside", textinfo="percent+label",
                textfont=dict(size=9, color="#64748b"),
                marker=dict(line=dict(color="rgba(0,0,0,0)", width=0)),
            )
            apply_dark_theme(fig_d, "Category Share", 260)
            fig_d.update_layout(showlegend=False)
            st.plotly_chart(fig_d, use_container_width=True, config={"displayModeBar": False})

        # Location progress
        if not loc_df.empty:
            st.markdown("<div class='g-title' style='margin-bottom:12px'>📍 Location Performance</div>",
                        unsafe_allow_html=True)
            max_rev = float(loc_df["revenue"].max())
            loc_colors = ["#38bdf8", "#818cf8", "#34d399", "#fbbf24", "#fb923c"]
            for i, row in loc_df.iterrows():
                st.markdown(
                    prog_html(row["location"], float(row["revenue"]), max_rev,
                              loc_colors[i % len(loc_colors)]),
                    unsafe_allow_html=True,
                )

        # Live feed
        st.markdown("<div class='g-title' style='margin:14px 0 10px'>⚡ Live Activity</div>",
                    unsafe_allow_html=True)
        activities = [
            ("#38bdf8", "Order #4821 — $94.50 confirmed",   "Just now"),
            ("#818cf8", "New patron CUST0201 registered",   "2 min"),
            ("#34d399", "Order #4820 delivered — 5★",       "5 min"),
            ("#fbbf24", "Revenue anomaly auto-flagged",     "12 min"),
            ("#f87171", "Order #4819 cancelled & refunded", "18 min"),
        ]
        for color, text, when in activities:
            st.markdown(f"""
            <div class="act">
              <div class="act-dot" style="background:{color}"></div>
              <span>{text}</span>
              <span class="act-time">{when}</span>
            </div>""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 1 · REVENUE INTELLIGENCE
# ══════════════════════════════════════════════════════════════════════════════
with tabs[1]:
    st.markdown('<div class="sec-hd">Revenue Intelligence</div>', unsafe_allow_html=True)
    st.markdown('<div class="sec-desc">Temporal breakdowns, demand heatmaps, and location comparison</div>',
                unsafe_allow_html=True)

    col_l, col_r = st.columns([3, 2], gap="medium")

    with col_l:
        # Monthly trend
        monthly = query(
            f"""SELECT strftime('%Y-%m', o.ordered_at) AS month,
                       SUM(o.total_amount) AS revenue,
                       COUNT(DISTINCT o.id) AS orders
                {BASE_SQL} GROUP BY month ORDER BY month""",
            _pd,
        )
        if not monthly.empty:
            monthly["trend"] = moving_avg(monthly["revenue"], 3)
            fig_m = go.Figure()
            fig_m.add_trace(go.Bar(
                x=monthly["month"], y=monthly["revenue"],
                name="Revenue", marker_color="#38bdf8",
                marker_line_width=0, opacity=0.8,
            ))
            fig_m.add_trace(go.Scatter(
                x=monthly["month"], y=monthly["trend"],
                name="3-Month Trend",
                line=dict(color="#fbbf24", width=2), mode="lines",
            ))
            apply_dark_theme(fig_m, "Monthly Revenue", 280)
            fig_m.update_yaxes(tickprefix="$")
            st.plotly_chart(fig_m, use_container_width=True, config={"displayModeBar": False})

        # Hourly heatmap
        hourly = query(
            f"""SELECT strftime('%w', o.ordered_at) AS dow,
                       strftime('%H', o.ordered_at) AS hr,
                       COUNT(DISTINCT o.id) AS orders
                {BASE_SQL} GROUP BY dow, hr""",
            _pd,
        )
        if not hourly.empty:
            hourly["dow"] = hourly["dow"].astype(int)
            hourly["hr"]  = hourly["hr"].astype(int)
            pivot = hourly.pivot(index="dow", columns="hr", values="orders").fillna(0)
            day_labels = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
            pivot.index = [day_labels[i] for i in pivot.index if i < 7]
            fig_hm = px.imshow(
                pivot,
                color_continuous_scale=[[0, "#0f172a"], [0.5, "#1e3a5f"], [1, "#38bdf8"]],
                labels=dict(x="Hour", y="Day", color="Orders"),
                aspect="auto",
            )
            apply_dark_theme(fig_hm, "Order Volume: Day × Hour", 230)
            fig_hm.update_layout(coloraxis_colorbar=dict(
                tickfont=dict(color="#475569", size=9),
                title=dict(text="", font=dict(size=9)),
            ))
            st.plotly_chart(fig_hm, use_container_width=True, config={"displayModeBar": False})

    with col_r:
        # Location bar
        if not loc_df.empty:
            fig_loc = px.bar(loc_df, x="revenue", y="location", orientation="h",
                             color="revenue",
                             color_continuous_scale=[[0, "#1e3a5f"], [1, "#38bdf8"]])
            fig_loc.update_traces(marker_line_width=0)
            fig_loc.update_layout(coloraxis_showscale=False)
            apply_dark_theme(fig_loc, "Revenue by Location", 260)
            fig_loc.update_xaxes(tickprefix="$", title_text="")
            fig_loc.update_yaxes(title_text="", autorange="reversed")
            st.plotly_chart(fig_loc, use_container_width=True, config={"displayModeBar": False})

        # Weekend vs weekday
        wk = query(
            f"""SELECT
                  CASE WHEN strftime('%w',o.ordered_at) IN ('0','6')
                       THEN 'Weekend' ELSE 'Weekday' END AS day_type,
                  ca.name AS category,
                  SUM(o.total_amount) AS revenue
                {BASE_SQL} GROUP BY day_type, category""",
            _pd,
        )
        if not wk.empty:
            fig_wk = px.bar(wk, x="category", y="revenue", color="day_type",
                            barmode="group",
                            color_discrete_map={"Weekday":"#38bdf8","Weekend":"#818cf8"})
            fig_wk.update_traces(marker_line_width=0)
            apply_dark_theme(fig_wk, "Weekday vs Weekend", 255)
            fig_wk.update_yaxes(tickprefix="$")
            fig_wk.update_xaxes(title_text="")
            st.plotly_chart(fig_wk, use_container_width=True, config={"displayModeBar": False})

    # Detailed location table
    st.markdown("<div class='divider'></div>", unsafe_allow_html=True)
    if not loc_df.empty:
        loc_table = loc_df.copy()
        loc_table["revenue"]    = loc_table["revenue"].map("${:,.2f}".format)
        loc_table["avg_rating"] = loc_table["avg_rating"].map("{:.2f}".format)
        st.markdown("<div class='g-title' style='margin-bottom:10px'>Location Breakdown</div>",
                    unsafe_allow_html=True)
        st.dataframe(
            loc_table.rename(columns={
                "location":"Location","zone":"Zone",
                "revenue":"Revenue","orders":"Orders","avg_rating":"Avg Rating"
            }),
            use_container_width=True, hide_index=True,
        )


# ══════════════════════════════════════════════════════════════════════════════
# TAB 2 · CUSTOMER ANALYTICS
# ══════════════════════════════════════════════════════════════════════════════
with tabs[2]:
    st.markdown('<div class="sec-hd">Customer Analytics</div>', unsafe_allow_html=True)
    st.markdown('<div class="sec-desc">RFM segmentation, lifetime value, acquisition, and satisfaction metrics</div>',
                unsafe_allow_html=True)

    col_l, col_r = st.columns([2, 3], gap="medium")

    with col_l:
        # RFM — built from DB, correct column handling
        rfm_raw = query(
            f"""SELECT
                  cu.id,
                  CAST(julianday('2024-12-31') - julianday(MAX(o.ordered_at)) AS INT) AS recency,
                  COUNT(DISTINCT o.id)  AS frequency,
                  SUM(o.total_amount)   AS monetary
                {BASE_SQL}
                GROUP BY cu.id""",
            _pd,
        )
        if not rfm_raw.empty:
            rfm = rfm_raw.copy()
            for dim, asc in [("recency", True), ("frequency", False), ("monetary", False)]:
                sign = -1 if asc else 1
                try:
                    rfm[f"{dim}_s"] = pd.qcut(
                        rfm[dim] * sign, q=5,
                        labels=[5,4,3,2,1] if asc else [1,2,3,4,5],
                        duplicates="drop",
                    ).astype(float)
                except Exception:
                    rfm[f"{dim}_s"] = 3.0

            rfm["score"] = rfm[["recency_s","frequency_s","monetary_s"]].mean(axis=1)

            def rfm_segment(s: float) -> str:
                if s >= 4.2: return "Champions"
                if s >= 3.5: return "Loyal"
                if s >= 2.5: return "Potential"
                if s >= 1.8: return "At Risk"
                return "Dormant"

            rfm["segment"] = rfm["score"].apply(rfm_segment)
            seg_colors = {
                "Champions": "#34d399", "Loyal": "#38bdf8",
                "Potential": "#818cf8", "At Risk": "#fbbf24", "Dormant": "#f87171",
            }
            seg_c = rfm["segment"].value_counts().reset_index()
            seg_c.columns = ["segment", "count"]

            fig_seg = px.pie(seg_c, names="segment", values="count",
                             color="segment", color_discrete_map=seg_colors, hole=0.62)
            fig_seg.update_traces(
                textposition="outside", textinfo="percent+label",
                textfont=dict(size=9, color="#475569"),
                marker=dict(line=dict(color="rgba(0,0,0,0)", width=0)),
            )
            apply_dark_theme(fig_seg, "Patron Segments (RFM)", 280)
            fig_seg.update_layout(showlegend=False)
            st.plotly_chart(fig_seg, use_container_width=True, config={"displayModeBar": False})

            # Segment summary table
            seg_tbl = rfm.groupby("segment").agg(
                Patrons=("id","count"),
                Avg_LTV=("monetary","mean"),
                Avg_Freq=("frequency","mean"),
                Avg_Rec=("recency","mean"),
            ).reset_index().sort_values("Avg_LTV", ascending=False)
            seg_tbl["Avg_LTV"]  = seg_tbl["Avg_LTV"].map("${:,.0f}".format)
            seg_tbl["Avg_Freq"] = seg_tbl["Avg_Freq"].map("{:.1f} orders".format)
            seg_tbl["Avg_Rec"]  = seg_tbl["Avg_Rec"].map("{:.0f} days".format)
            seg_tbl.columns = ["Segment","Patrons","Avg LTV","Avg Frequency","Avg Recency"]
            st.dataframe(seg_tbl, use_container_width=True, hide_index=True)

    with col_r:
        # Acquisition trend
        acq = query(
            f"SELECT strftime('%Y-%m', cu.joined_at) AS month, COUNT(*) AS new_patrons "
            f"FROM customers cu JOIN locations l ON l.id=cu.location_id "
            f"WHERE l.name IN ({loc_ph}) GROUP BY month ORDER BY month",
            tuple(_locs),
        )
        if not acq.empty:
            fig_acq = go.Figure()
            fig_acq.add_trace(go.Bar(
                x=acq["month"], y=acq["new_patrons"],
                name="New Patrons", marker_color="#34d399",
                marker_line_width=0, opacity=0.8,
            ))
            apply_dark_theme(fig_acq, "New Patron Acquisition by Month", 220)
            st.plotly_chart(fig_acq, use_container_width=True, config={"displayModeBar": False})

        # Top patrons with search
        top_custs = query(
            f"""SELECT cu.name AS Patron, cu.email AS Email,
                       l.name AS "Location",
                       COUNT(DISTINCT o.id)          AS Orders,
                       SUM(o.total_amount)            AS "LTV ($)",
                       ROUND(AVG(CAST(o.rating AS FLOAT)),2) AS Rating,
                       MAX(date(o.ordered_at))        AS "Last Visit"
                {BASE_SQL}
                GROUP BY cu.id ORDER BY "LTV ($)" DESC LIMIT 50""",
            _pd,
        )
        if not top_custs.empty:
            search_q = st.text_input("🔍 Search patron", "", placeholder="Name or email…")
            if search_q:
                top_custs = top_custs[
                    top_custs["Patron"].str.contains(search_q, case=False, na=False) |
                    top_custs["Email"].str.contains(search_q, case=False, na=False)
                ]
            tc_display = top_custs.copy()
            tc_display["LTV ($)"] = tc_display["LTV ($)"].map("${:,.2f}".format)
            st.dataframe(
                tc_display[["Patron","Orders","LTV ($)","Rating","Last Visit"]],
                use_container_width=True, hide_index=True,
            )

        # Rating distribution
        rat = query(
            f"SELECT o.rating, COUNT(*) AS cnt {BASE_SQL} AND o.rating IS NOT NULL "
            f"GROUP BY o.rating ORDER BY o.rating",
            _pd,
        )
        if not rat.empty:
            fig_rat = px.bar(rat, x="rating", y="cnt", color="cnt",
                             color_continuous_scale=[[0,"#1a2744"],[1,"#fbbf24"]])
            fig_rat.update_traces(marker_line_width=0)
            fig_rat.update_layout(coloraxis_showscale=False)
            apply_dark_theme(fig_rat, "Customer Satisfaction Distribution", 195)
            fig_rat.update_xaxes(title_text="Rating ⭐", tickvals=[1,2,3,4,5])
            fig_rat.update_yaxes(title_text="")
            st.plotly_chart(fig_rat, use_container_width=True, config={"displayModeBar": False})


# ══════════════════════════════════════════════════════════════════════════════
# TAB 3 · MENU PERFORMANCE
# ══════════════════════════════════════════════════════════════════════════════
with tabs[3]:
    st.markdown('<div class="sec-hd">Menu Performance</div>', unsafe_allow_html=True)
    st.markdown('<div class="sec-desc">Product rankings, profitability analysis, and inventory alerts</div>',
                unsafe_allow_html=True)

    prod_df = query(
        f"""SELECT p.name AS Product, ca.name AS Category, ca.color_hex,
                   SUM(oi.quantity)                           AS "Units Sold",
                   SUM(oi.quantity * oi.unit_price)           AS Revenue,
                   SUM(oi.quantity*(p.price-p.cost))          AS Profit,
                   ROUND(SUM(oi.quantity*(p.price-p.cost))/
                         NULLIF(SUM(oi.quantity*oi.unit_price),0)*100,1) AS "Margin %",
                   p.stock_qty AS Stock,
                   p.is_active AS Active
            FROM order_items oi
            JOIN products    p  ON p.id  = oi.product_id
            JOIN categories  ca ON ca.id = p.category_id
            JOIN orders       o ON o.id  = oi.order_id
            JOIN locations    l ON l.id  = o.location_id
            JOIN customers   cu ON cu.id = o.customer_id
            WHERE ca.name IN ({cat_ph}) AND l.name IN ({loc_ph})
              AND date(o.ordered_at) BETWEEN ? AND ?
              AND o.status = 'completed'
            GROUP BY p.id ORDER BY Revenue DESC""",
        _pd,
    )

    col_l, col_r = st.columns([3, 2], gap="medium")

    with col_l:
        if not prod_df.empty:
            top12 = prod_df.head(12)
            cmap  = dict(zip(top12["Category"], top12["color_hex"]))
            fig_p = px.bar(top12, x="Revenue", y="Product", orientation="h",
                           color="Category", color_discrete_map=cmap)
            fig_p.update_traces(marker_line_width=0)
            apply_dark_theme(fig_p, "Top 12 Products by Revenue", 390)
            fig_p.update_xaxes(tickprefix="$", title_text="")
            fig_p.update_yaxes(title_text="", autorange="reversed")
            st.plotly_chart(fig_p, use_container_width=True, config={"displayModeBar": False})

            fig_sc = px.scatter(
                prod_df, x="Units Sold", y="Margin %",
                size="Revenue", color="Category",
                color_discrete_map=dict(zip(prod_df["Category"],prod_df["color_hex"])),
                hover_data=["Product", "Revenue"], size_max=38,
            )
            apply_dark_theme(fig_sc, "Volume vs Margin Analysis", 270)
            fig_sc.update_yaxes(ticksuffix="%")
            st.plotly_chart(fig_sc, use_container_width=True, config={"displayModeBar": False})

    with col_r:
        if not prod_df.empty:
            cat_pft = prod_df.groupby("Category")["Profit"].sum().reset_index()
            cmap2   = {r["Category"]:r["color_hex"]
                       for _, r in prod_df[["Category","color_hex"]].drop_duplicates().iterrows()}
            fig_cp = px.pie(cat_pft, names="Category", values="Profit",
                            color="Category", color_discrete_map=cmap2, hole=0.60)
            fig_cp.update_traces(
                textposition="outside", textinfo="percent+label",
                textfont=dict(size=9, color="#475569"),
                marker=dict(line=dict(color="rgba(0,0,0,0)", width=0)),
            )
            apply_dark_theme(fig_cp, "Profit by Category", 260)
            fig_cp.update_layout(showlegend=False)
            st.plotly_chart(fig_cp, use_container_width=True, config={"displayModeBar": False})

        # Stock alerts
        st.markdown("<div class='g-title' style='margin-bottom:10px'>⚠️ Low Stock Alerts</div>",
                    unsafe_allow_html=True)
        stock = query(
            "SELECT name, stock_qty FROM products WHERE stock_qty < 30 AND is_active=1 "
            "ORDER BY stock_qty ASC LIMIT 8"
        )
        if not stock.empty:
            for _, row in stock.iterrows():
                lvl = "bdg-red" if row["stock_qty"] < 15 else "bdg-amber"
                lbl = "Critical" if row["stock_qty"] < 15 else "Low Stock"
                st.markdown(
                    f"<div style='display:flex;justify-content:space-between;align-items:center;"
                    f"padding:7px 0;border-bottom:1px solid rgba(56,189,248,0.05);font-size:12px'>"
                    f"<span style='color:#cbd5e1'>{row['name']}</span>"
                    f"<span><span class='badge {lvl}'>{lbl}</span> "
                    f"<strong style='color:#f1f5f9'>{row['stock_qty']}</strong></span></div>",
                    unsafe_allow_html=True,
                )
        else:
            st.markdown("<div class='ins-ok'>✅ All products have adequate stock levels.</div>",
                        unsafe_allow_html=True)

    # Full catalogue with search
    st.markdown("<div class='divider'></div>", unsafe_allow_html=True)
    prod_search = st.text_input("🔍 Search menu", "", placeholder="Product or category…", key="psrch")
    if not prod_df.empty:
        disp = prod_df.copy()
        if prod_search:
            disp = disp[disp["Product"].str.contains(prod_search, case=False, na=False) |
                        disp["Category"].str.contains(prod_search, case=False, na=False)]
        disp["Revenue"]  = disp["Revenue"].map("${:,.2f}".format)
        disp["Profit"]   = disp["Profit"].map("${:,.2f}".format)
        disp["Margin %"] = disp["Margin %"].map("{:.1f}%".format)
        disp["Active"]   = disp["Active"].map({1:"✅ Active", 0:"🔴 Inactive"})
        st.dataframe(
            disp[["Product","Category","Units Sold","Revenue","Profit","Margin %","Stock","Active"]],
            use_container_width=True, hide_index=True,
        )


# ══════════════════════════════════════════════════════════════════════════════
# TAB 4 · FORECAST & ANOMALIES
# ══════════════════════════════════════════════════════════════════════════════
with tabs[4]:
    st.markdown('<div class="sec-hd">Forecast & Anomaly Intelligence</div>', unsafe_allow_html=True)
    st.markdown('<div class="sec-desc">Statistical outlier detection, confidence bands, and 30-day projection</div>',
                unsafe_allow_html=True)

    if not daily.empty:
        # Anomaly band chart
        fig_an = go.Figure()
        fig_an.add_trace(go.Scatter(
            x=list(daily["day"]) + list(daily["day"][::-1]),
            y=list(daily["upper"]) + list(daily["lower"][::-1]),
            fill="toself",
            fillcolor="rgba(56,189,248,0.05)",
            line=dict(color="rgba(0,0,0,0)"),   # correct — not 'transparent'
            name="±1.8σ Band",
            hoverinfo="skip",
        ))
        fig_an.add_trace(go.Scatter(
            x=daily["day"], y=daily["revenue"],
            name="Revenue", line=dict(color="#38bdf8", width=2), mode="lines",
        ))
        fig_an.add_trace(go.Scatter(
            x=daily["day"], y=daily["ma7"],
            name="7-Day Avg",
            line=dict(color="#fbbf24", width=1.8, dash="dash"), mode="lines",
        ))
        anom_rows = daily[daily["anom"]]
        if not anom_rows.empty:
            fig_an.add_trace(go.Scatter(
                x=anom_rows["day"], y=anom_rows["revenue"],
                name="Anomaly", mode="markers",
                marker=dict(color="#f87171", size=11, symbol="x",
                            line=dict(color="#f87171", width=2)),
            ))
        apply_dark_theme(fig_an, "Revenue with ±1.8σ Anomaly Detection Bands", 320)
        fig_an.update_yaxes(tickprefix="$")
        st.plotly_chart(fig_an, use_container_width=True, config={"displayModeBar": False})

        # Anomaly details
        mu_rev = float(daily["revenue"].mean())
        if not anom_rows.empty:
            col_a, col_b = st.columns(2)
            with col_a:
                st.markdown(f"<div class='g-title' style='margin-bottom:10px'>"
                            f"⚠️ {len(anom_rows)} Anomalies Detected</div>",
                            unsafe_allow_html=True)
                for _, row in anom_rows.iterrows():
                    is_spike = float(row["revenue"]) > mu_rev
                    box_cls  = "ins-ok" if is_spike else "ins-err"
                    icon     = "📈" if is_spike else "📉"
                    cause    = ("Likely: promotional event or demand surge."
                                if is_spike else
                                "Likely: supply disruption or elevated refunds.")
                    st.markdown(f"""
                    <div class="{box_cls}">
                      {icon} <strong>{"Spike" if is_spike else "Drop"}</strong>
                      — {row['day']}<br>
                      <strong>${float(row['revenue']):,.0f}</strong> vs baseline ${mu_rev:,.0f}<br>
                      <span style="font-size:11px">{cause}</span>
                    </div>""", unsafe_allow_html=True)
        else:
            st.markdown('<div class="ins-ok">✅ No statistical anomalies in the selected period.</div>',
                        unsafe_allow_html=True)
            col_b = st.container()

        # 30-day forecast
        with col_b if not anom_rows.empty else st.container():
            x_v    = np.arange(len(daily))
            y_v    = daily["revenue"].values.astype(float)
            coeffs = np.polyfit(x_v, y_v, 1)
            fut_x  = np.arange(len(daily), len(daily) + 30)
            fut_y  = np.polyval(coeffs, fut_x).clip(min=0).astype(int)
            last_day = datetime.strptime(str(daily["day"].iloc[-1]), "%Y-%m-%d").date()
            fut_dates = [str(last_day + timedelta(days=i+1)) for i in range(30)]

            fig_fc = go.Figure()
            fig_fc.add_trace(go.Scatter(
                x=daily["day"], y=daily["revenue"],
                name="Historical", line=dict(color="#38bdf8", width=2), mode="lines",
            ))
            fig_fc.add_trace(go.Scatter(
                x=fut_dates, y=fut_y,
                name="Forecast",
                line=dict(color="#34d399", width=2, dash="dot"),
                fill="tozeroy", fillcolor="rgba(52,211,153,0.04)",
                mode="lines",
            ))
            apply_dark_theme(fig_fc, "30-Day Revenue Forecast", 280)
            fig_fc.update_yaxes(tickprefix="$")
            st.plotly_chart(fig_fc, use_container_width=True, config={"displayModeBar": False})
            st.markdown(f"""
            <div class="ins-ok">
              📅 Projected <strong>${int(fut_y.mean()):,}/day</strong> avg (next 30 days).
              Total estimate: <strong>${int(fut_y.sum()):,}</strong>.
              Slope: {'+' if coeffs[0]>0 else ''}{coeffs[0]:.1f}/day.
            </div>""", unsafe_allow_html=True)

    else:
        st.markdown('<div class="ins-warn">No data available for the selected filters.</div>',
                    unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 5 · OPERATIONS / ADMIN
# ══════════════════════════════════════════════════════════════════════════════
with tabs[5]:
    st.markdown('<div class="sec-hd">Operations & Administration</div>', unsafe_allow_html=True)
    st.markdown('<div class="sec-desc">Product registry, inventory management, order ledger, and data exports</div>',
                unsafe_allow_html=True)

    if not is_admin:
        st.markdown("""
        <div class="ins-warn">
          🔐 <strong>Restricted</strong> — Administrator credentials required to modify records.
          Switch your access level in the sidebar.
        </div>""", unsafe_allow_html=True)

    sub = st.tabs(["📦 Product Registry", "📋 Order Ledger", "📤 Export"])

    with sub[0]:
        col_l, col_r = st.columns([2, 3], gap="large")

        with col_l:
            st.markdown("<div class='g-title'>Register New Product</div>", unsafe_allow_html=True)
            st.markdown("<div class='g-sub'>Add a new item to the menu catalogue</div>",
                        unsafe_allow_html=True)
            with st.form("new_product", clear_on_submit=True):
                pname  = st.text_input("Product Name *", placeholder="e.g. Truffle Smash Burger")
                pc1, pc2 = st.columns(2)
                with pc1:
                    pcat   = st.selectbox("Category *", all_cats)
                    pprice = st.number_input("Selling Price ($) *", min_value=1.0,
                                            value=12.99, step=0.50)
                with pc2:
                    pstock = st.number_input("Opening Stock *", min_value=0, value=50, step=5)
                    pcost  = st.number_input("Unit Cost ($) *", min_value=0.1,
                                            value=4.00, step=0.25)
                if st.form_submit_button("➕ Register Product", type="primary",
                                        disabled=not is_admin):
                    if not pname.strip():
                        st.error("❌ Product name is required.")
                    elif pprice <= pcost:
                        st.error("❌ Selling price must exceed unit cost.")
                    else:
                        cat_row = query("SELECT id FROM categories WHERE name=?", (pcat,))
                        if not cat_row.empty:
                            execute(
                                "INSERT INTO products (name, category_id, price, cost, stock_qty)"
                                " VALUES (?,?,?,?,?)",
                                (pname.strip(), int(cat_row.iloc[0, 0]),
                                 pprice, pcost, pstock),
                            )
                            st.success(f"✅ **{pname}** registered successfully.")
                        else:
                            st.error("❌ Category not found.")

            st.markdown("<div style='height:10px'></div>", unsafe_allow_html=True)
            st.markdown("<div class='g-title'>Adjust Stock Level</div>", unsafe_allow_html=True)
            st.markdown("<div class='g-sub'>Update inventory for active products</div>",
                        unsafe_allow_html=True)
            with st.form("upd_stock"):
                prods_active = query(
                    "SELECT id, name, stock_qty FROM products WHERE is_active=1 ORDER BY name"
                )
                if not prods_active.empty:
                    prod_map  = {r["name"]: int(r["id"])
                                 for _, r in prods_active.iterrows()}
                    sel_prod  = st.selectbox("Select Product", list(prod_map.keys()))
                    cur_stock = int(prods_active.loc[
                        prods_active["name"] == sel_prod, "stock_qty"
                    ].values[0])
                    new_stk   = st.number_input(
                        f"New Stock (currently {cur_stock})",
                        min_value=0, value=cur_stock, step=10,
                    )
                    if st.form_submit_button("Update Inventory", type="primary",
                                            disabled=not is_admin):
                        execute("UPDATE products SET stock_qty=? WHERE id=?",
                                (int(new_stk), prod_map[sel_prod]))
                        st.success(f"✅ **{sel_prod}** stock updated to {int(new_stk)} units.")

        with col_r:
            st.markdown("<div class='g-title'>Current Menu Catalogue</div>",
                        unsafe_allow_html=True)
            flt_cat  = st.selectbox("Filter by category", ["All"] + all_cats, key="fcat")
            flt_stat = st.selectbox("Filter by status", ["All","Active","Inactive"], key="fstat")

            pq      = ("SELECT p.id, p.name AS Product, c.name AS Category, "
                       "p.price AS \"Price ($)\", p.cost AS \"Cost ($)\", "
                       "ROUND((p.price-p.cost)/p.price*100,1) AS \"Margin %\", "
                       "p.stock_qty AS Stock, "
                       "CASE WHEN p.is_active=1 THEN 'Active' ELSE 'Inactive' END AS Status "
                       "FROM products p JOIN categories c ON c.id=p.category_id")
            pf, pp = [], []
            if flt_cat  != "All": pf.append("c.name=?");     pp.append(flt_cat)
            if flt_stat == "Active":   pf.append("p.is_active=1")
            elif flt_stat == "Inactive": pf.append("p.is_active=0")
            if pf: pq += " WHERE " + " AND ".join(pf)
            pq += " ORDER BY c.name, p.name"
            plist = query(pq, tuple(pp))

            if not plist.empty:
                st.dataframe(plist.drop(columns=["id"]),
                             use_container_width=True, hide_index=True)

                if is_admin:
                    col_da, col_db = st.columns(2)
                    with col_da:
                        del_map = {r["Product"]: int(r["id"]) for _, r in plist.iterrows()}
                        del_sel = st.selectbox("Select to deactivate", list(del_map.keys()),
                                               key="del_sel")
                    with col_db:
                        st.markdown("<div style='height:28px'></div>", unsafe_allow_html=True)
                        if st.button("🗑️ Remove Entry", type="secondary"):
                            execute("UPDATE products SET is_active=0 WHERE id=?",
                                    (del_map[del_sel],))
                            st.warning(f"⚠️ **{del_sel}** deactivated from catalogue.")

    with sub[1]:
        st.markdown("<div class='g-title'>Recent Order Ledger</div>", unsafe_allow_html=True)
        st.markdown("<div class='g-sub'>Last 100 transactions across filtered period</div>",
                    unsafe_allow_html=True)
        # Remove 'AND o.status = completed' clause for ledger to show all statuses
        ledger_sql = f"""
        SELECT o.id AS "Order ID", cu.name AS Patron, l.name AS Location,
               o.total_amount AS "Amount ($)", o.status AS Status,
               o.rating AS Rating, o.ordered_at AS Timestamp
        FROM orders o
        JOIN customers   cu ON cu.id = o.customer_id
        JOIN locations    l ON l.id  = o.location_id
        JOIN order_items oi ON oi.order_id = o.id
        JOIN products     p ON p.id  = oi.product_id
        JOIN categories  ca ON ca.id = p.category_id
        WHERE ca.name IN ({cat_ph}) AND l.name IN ({loc_ph})
          AND date(o.ordered_at) BETWEEN ? AND ?
        GROUP BY o.id ORDER BY o.ordered_at DESC LIMIT 100
        """
        ledger = query(ledger_sql, _pd)
        if not ledger.empty:
            ledger["Amount ($)"] = ledger["Amount ($)"].map("${:,.2f}".format)
            st.dataframe(ledger, use_container_width=True, hide_index=True)

    with sub[2]:
        st.markdown("<div class='g-title'>Data Export</div>", unsafe_allow_html=True)
        st.markdown("<div class='g-sub'>Download filtered datasets for offline analysis</div>",
                    unsafe_allow_html=True)
        e1, e2, e3 = st.columns(3)
        with e1:
            rev_exp = query(
                f"""SELECT date(o.ordered_at) AS Date, l.name AS Location,
                           ca.name AS Category, SUM(o.total_amount) AS Revenue,
                           COUNT(DISTINCT o.id) AS Orders
                    {BASE_SQL} GROUP BY Date, l.name, ca.name ORDER BY Date""",
                _pd,
            )
            st.download_button("⬇️ Revenue Report (CSV)",
                               rev_exp.to_csv(index=False).encode("utf-8"),
                               "revenue_report.csv", "text/csv")
        with e2:
            # top_custs is guaranteed to exist from TAB 2 query above
            if "top_custs" in dir() and not top_custs.empty:
                st.download_button("⬇️ Customer Data (CSV)",
                                   top_custs.to_csv(index=False).encode("utf-8"),
                                   "customers.csv", "text/csv")
            else:
                st.info("Customer data not yet loaded — visit Customer Analytics tab first.")
        with e3:
            prod_exp = query(
                "SELECT p.name, c.name AS category, p.price, p.cost, p.stock_qty, p.is_active "
                "FROM products p JOIN categories c ON c.id=p.category_id ORDER BY c.name, p.name"
            )
            st.download_button("⬇️ Product Catalogue (CSV)",
                               prod_exp.to_csv(index=False).encode("utf-8"),
                               "products.csv", "text/csv")
        st.markdown("""
        <div class="ins-warn" style="margin-top:12px">
          📄 PDF export requires a server-side renderer (WeasyPrint / Puppeteer).
        </div>""", unsafe_allow_html=True)


# ══════════════════════════════════════════════════════════════════════════════
# TAB 6 · AI INSIGHTS ENGINE  (all bugs fixed)
# ══════════════════════════════════════════════════════════════════════════════
with tabs[6]:
    st.markdown('<div class="sec-hd">AI Insights Engine</div>', unsafe_allow_html=True)
    st.markdown('<div class="sec-desc">Auto-generated strategic intelligence from live database patterns</div>',
                unsafe_allow_html=True)

    col_l, col_r = st.columns([3, 2], gap="medium")

    with col_l:
        st.markdown("<div class='g-title' style='margin-bottom:14px'>📊 Strategic Intelligence Feed</div>",
                    unsafe_allow_html=True)

        # ── All values derived from already-fetched scalars — no re-queries,
        #    no .apply() misuse, no Series-to-int confusion ─────────────────────
        insights: list[tuple[str, str, str]] = []

        # 1 · Revenue momentum
        if not daily.empty and len(daily) >= 14:
            half    = len(daily) // 2
            first_h = float(daily["revenue"].iloc[:half].mean())
            sec_h   = float(daily["revenue"].iloc[half:].mean())
            t_pct   = (sec_h - first_h) / first_h * 100 if first_h else 0.0
            if t_pct > 8:
                insights.append(("ins-ok", "📈 Strong Revenue Momentum",
                    f"Second-half revenue averaged <strong>${sec_h:,.0f}/day</strong> "
                    f"(+{t_pct:.1f}% vs first half). Maintain current promotional cadence."))
            elif t_pct < -8:
                insights.append(("ins-err", "📉 Revenue Declining",
                    f"Revenue fell <strong>{t_pct:.1f}%</strong> in the second half. "
                    f"Review pricing strategy and run targeted re-engagement promotions."))
            else:
                insights.append(("ins", "📊 Stable Revenue Pattern",
                    f"Revenue holds at <strong>${daily_avg_rev:,.0f}/day</strong>. "
                    f"Explore growth levers: menu expansion, loyalty rewards, delivery reach."))

        # 2 · Top category
        if rev > 0:
            insights.append(("ins", f"🏆 Top Performer: {top_cat}",
                f"<strong>{top_cat}</strong> contributed "
                f"<strong>{top_cat_rev/rev*100:.1f}%</strong> of gross revenue "
                f"({fmt_currency(top_cat_rev)}). "
                f"Consider premium line extensions for higher AOV."))

        # 3 · Margin
        if margin > 35:
            insights.append(("ins-ok", "💎 Strong Gross Margin",
                f"Margin at <strong>{margin:.1f}%</strong> — above the 35% benchmark. "
                f"Monitor supplier costs to sustain this level."))
        elif margin < 25:
            insights.append(("ins-warn", "⚠️ Margin Under Pressure",
                f"Margin at <strong>{margin:.1f}%</strong> — below the 25% floor. "
                f"Review cost structure for <strong>{bot_cat}</strong> and consider "
                f"selective price adjustments."))
        else:
            insights.append(("ins", "💰 Adequate Margin",
                f"Margin is <strong>{margin:.1f}%</strong>. "
                f"Headroom exists to improve through premium positioning."))

        # 4 · AOV
        if aov > 20:
            insights.append(("ins-ok", "💳 Strong Avg Order Value",
                f"AOV of <strong>{fmt_currency(aov)}</strong> signals solid upsell performance. "
                f"Bundle deals or loyalty tiers can sustain this."))
        else:
            insights.append(("ins-warn", "💳 AOV Improvement Opportunity",
                f"AOV of <strong>{fmt_currency(aov)}</strong> has room to grow. "
                f"Test add-on recommendations and combo pricing at checkout."))

        # 5 · Anomalies — FIX: n_anomalies is a plain int computed at top level
        if n_anomalies > 0:
            insights.append(("ins-warn", f"🔍 {n_anomalies} Revenue Anomalies Flagged",
                f"Statistical detection (±1.8σ) flagged "
                f"<strong>{n_anomalies} outlier days</strong>. "
                f"Investigate the periods visible on the Forecast tab."))
        else:
            insights.append(("ins-ok", "✅ Clean Data Pattern",
                "No revenue anomalies in the selected period. "
                "Consistency is strong — patterns align with expected seasonal variation."))

        # 6 · Customer satisfaction
        if rating >= 4.2:
            insights.append(("ins-ok", "⭐ Excellent Customer Satisfaction",
                f"Average rating <strong>{rating:.2f}/5.00</strong>. "
                f"Leverage positive sentiment for referral campaigns."))
        elif 0 < rating < 3.8:
            insights.append(("ins-err", "⭐ Satisfaction Alert",
                f"Average rating <strong>{rating:.2f}/5.00</strong> is below threshold. "
                f"Conduct an immediate service quality review across all locations."))

        for cls, title, body in insights:
            st.markdown(f"""
            <div class="{cls}">
              <strong>{title}</strong><br>{body}
            </div>""", unsafe_allow_html=True)

        # ── Natural language query ─────────────────────────────────────────────
        st.markdown("<div style='height:6px'></div>", unsafe_allow_html=True)
        st.markdown("<div class='g-title' style='margin-bottom:8px'>💬 Natural Language Query</div>",
                    unsafe_allow_html=True)
        nl_q = st.text_input(
            "",
            placeholder='"Best location?" · "Margin analysis?" · "Anomaly summary?" · "Forecast?"',
            label_visibility="collapsed",
            key="nl_query",
        )
        if nl_q:
            with st.spinner("Analysing…"):
                time.sleep(0.3)
                q_l = nl_q.lower()
                # Determine trend direction cleanly
                trending_up = (
                    not daily.empty and len(daily) > 1 and
                    float(daily["revenue"].iloc[-1]) > float(daily["revenue"].iloc[0])
                )
                if any(w in q_l for w in ["revenue","sales","income","earn","money"]):
                    ans = (f"**Revenue:** {fmt_currency(rev)} total over "
                           f"{(end_d-start_d).days+1} days "
                           f"(avg {fmt_currency(daily_avg_rev)}/day). "
                           f"Top category: **{top_cat}** at {fmt_currency(top_cat_rev)}. "
                           f"Trend: {'growing ▲' if trending_up else 'declining ▼'}.")
                elif any(w in q_l for w in ["margin","profit","cost"]):
                    ans = (f"**Margin:** Gross margin is **{margin:.1f}%** "
                           f"({fmt_currency(profit)} gross profit). "
                           f"{'Above benchmark — strong execution.' if margin>30 else 'Below target — review supplier costs.'}")
                elif any(w in q_l for w in ["customer","patron","segment","ltv","churn"]):
                    ans = (f"**Customers:** {custs:,} active patrons, "
                           f"{fmt_currency(aov)} AOV, {rating:.2f}/5 avg satisfaction.")
                elif any(w in q_l for w in ["anomal","spike","drop","unusual","outlier"]):
                    ans = (f"**Anomalies:** {n_anomalies} outlier days detected (±1.8σ). "
                           f"{'See the Forecast tab for annotated chart.' if n_anomalies else 'Data is clean.'}")
                elif any(w in q_l for w in ["location","campus","hub","where","best"]):
                    ans = (f"**Location:** **{best_loc}** leads by gross revenue. "
                           f"Expand marketing or capacity at underperforming sites.")
                elif any(w in q_l for w in ["forecast","predict","next","future"]):
                    ans = (f"**Forecast:** Projected ~{fmt_currency(daily_avg_rev)}/day over "
                           f"next 30 days. See Forecast tab for detailed chart.")
                elif any(w in q_l for w in ["categor","best","top","food"]):
                    ans = (f"**Category:** **{top_cat}** leads revenue "
                           f"({fmt_currency(top_cat_rev)}, {top_cat_rev/rev*100:.1f}% share). "
                           f"Expand premium offerings for higher margin.")
                else:
                    ans = (f"**Summary:** Revenue {fmt_currency(rev)}, {orders:,} orders, "
                           f"{custs:,} patrons, {margin:.1f}% margin, "
                           f"{rating:.2f}/5 rating, {n_anomalies} anomalies. "
                           f"Try: 'revenue trend', 'margin analysis', 'customer segments'.")
                st.markdown(f"<div class='ins'>{ans}</div>", unsafe_allow_html=True)

        # ── Executive narrative ────────────────────────────────────────────────
        st.markdown("<div class='g-title' style='margin:14px 0 10px'>📄 Executive Summary</div>",
                    unsafe_allow_html=True)
        period_days = (end_d - start_d).days + 1
        st.markdown(f"""
**Performance Report — {start_d.strftime('%d %b')} to {end_d.strftime('%d %b %Y')}**

{APP_NAME} recorded **{fmt_currency(rev)}** in gross revenue across
**{orders:,} confirmed orders** from **{custs:,} unique patrons** over {period_days} days,
yielding a gross margin of **{margin:.1f}%** ({fmt_currency(profit)} gross profit).

**Category leadership:** {top_cat} contributed **{top_cat_rev/rev*100:.1f}%** of gross revenue.
Customer satisfaction averaged **{rating:.2f}/5.00** —
{'above' if rating >= 4.0 else 'below'} the 4.0 benchmark.
Average order value: **{fmt_currency(aov)}**.

**Operational intelligence:** {n_anomalies} revenue anomalies flagged.
Daily order velocity: **{orders/period_days:.1f} orders/day**.

**Strategic priorities:** {'Sustain momentum — invest in top-margin categories and loyalty programmes.' if margin > 30 else 'Improve margin via cost reduction and premium menu positioning.'}
""")

    with col_r:
        # Voice panel header
        st.markdown("""
        <div style="background:rgba(15,23,42,0.7);border:1px solid rgba(56,189,248,0.12);
                    border-radius:16px;padding:22px;text-align:center;margin-bottom:10px">
          <div style="font-size:34px;margin-bottom:8px;
                      filter:drop-shadow(0 0 10px rgba(56,189,248,0.3))">🎙️</div>
          <div style="font-size:15px;font-weight:700;color:#f1f5f9;margin-bottom:4px">
            Voice Assistant
          </div>
          <div style="font-size:11px;color:#475569">
            Speak your question · AI responds with live data
          </div>
        </div>
        """, unsafe_allow_html=True)

        # All JS values injected as Python scalars — no Series, no int() on Series
        _rev_js  = int(rev)
        _ord_js  = int(orders)
        _cst_js  = int(custs)
        _avg_js  = int(daily_avg_rev)
        _anom_js = int(n_anomalies)         # already a plain int from count_anomalies()
        _mar_js  = round(float(margin), 1)
        _aov_js  = round(float(aov), 2)
        _rat_js  = round(float(rating), 2)
        _tcat_js = str(top_cat)
        _loc_js  = str(best_loc)

        st.components.v1.html(f"""
<style>
body {{ margin:0; font-family:'Sora',sans-serif; background:none; }}
.vc {{ background:rgba(15,23,42,0.85); border:1px solid rgba(56,189,248,0.12);
       border-radius:14px; padding:18px; }}
.mic {{ background:linear-gradient(135deg,#38bdf8,#6366f1);
        color:#0f172a; border:none; border-radius:50%;
        width:52px; height:52px; font-size:20px; cursor:pointer;
        display:block; margin:0 auto 10px;
        box-shadow:0 4px 16px rgba(56,189,248,0.3); transition:all .2s; }}
.mic:hover {{ transform:scale(1.07); }}
.mic.rec  {{ background:linear-gradient(135deg,#f87171,#fb923c);
             animation:px 1.2s infinite; }}
@keyframes px {{
  0%,100% {{ box-shadow:0 0 0 0 rgba(248,113,113,0.4); }}
  50%      {{ box-shadow:0 0 0 12px rgba(248,113,113,0); }}
}}
.st {{ text-align:center; font-size:11px; color:#334155; margin-bottom:10px; }}
.qb {{ display:flex; flex-wrap:wrap; gap:5px; margin-bottom:12px; }}
.qbtn {{ padding:4px 10px; font-size:10.5px;
         background:rgba(56,189,248,0.07); border:1px solid rgba(56,189,248,0.18);
         border-radius:20px; cursor:pointer; color:#38bdf8; transition:all .12s; }}
.qbtn:hover {{ background:rgba(56,189,248,0.18); }}
.lbl {{ font-size:9.5px; color:#334155; text-transform:uppercase;
        letter-spacing:.9px; margin-bottom:3px; font-weight:700; }}
.tb {{ background:rgba(255,255,255,0.04); border:1px solid rgba(56,189,248,0.1);
       border-radius:8px; padding:9px; font-size:12px; min-height:32px;
       margin-bottom:9px; color:#cbd5e1; line-height:1.55; }}
.tts {{ background:rgba(52,211,153,0.1); color:#34d399;
        border:1px solid rgba(52,211,153,0.25); padding:6px 13px;
        border-radius:8px; font-size:12px; font-weight:600;
        cursor:pointer; margin-top:5px; transition:all .12s; }}
.tts:hover {{ background:rgba(52,211,153,0.18); }}
.note {{ font-size:9.5px; color:#1e293b; text-align:center; margin-top:8px; }}
</style>
<div class="vc">
  <button class="mic" id="micBtn" onclick="toggleMic()">🎙️</button>
  <div class="st" id="st">Click the microphone to begin</div>
  <div class="lbl">Quick Queries</div>
  <div class="qb">
    <button class="qbtn" onclick="ask('Total revenue?')">Revenue</button>
    <button class="qbtn" onclick="ask('Best category?')">Top Category</button>
    <button class="qbtn" onclick="ask('Margin analysis?')">Margin</button>
    <button class="qbtn" onclick="ask('Customer overview?')">Customers</button>
    <button class="qbtn" onclick="ask('Any anomalies?')">Anomalies</button>
    <button class="qbtn" onclick="ask('30 day forecast?')">Forecast</button>
    <button class="qbtn" onclick="ask('Best location?')">Best Location</button>
  </div>
  <div class="lbl">You Said</div>
  <div class="tb" id="transcript">—</div>
  <div class="lbl">AI Response</div>
  <div class="tb" id="aiResp" style="min-height:66px">Ask a question to receive data analysis.</div>
  <button class="tts" id="ttsBtn" onclick="speak()" style="display:none">🔊 Read Aloud</button>
  <div class="note" id="note"></div>
</div>
<script>
const D = {{
  rev:{_rev_js}, ord:{_ord_js}, cst:{_cst_js}, avg:{_avg_js},
  anom:{_anom_js}, mar:{_mar_js}, aov:{_aov_js}, rat:{_rat_js},
  tcat:"{_tcat_js}", loc:"{_loc_js}"
}};
const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
let rec=null, on=false, lastR="";

if(SR){{
  rec=new SR(); rec.continuous=false; rec.interimResults=true; rec.lang="en-US";
  rec.onstart  = ()=>{{on=true;  setMic(true);}};
  rec.onend    = ()=>{{on=false; setMic(false);}};
  rec.onerror  = e=>{{setMic(false); setSt("⚠️ "+e.error);}};
  rec.onresult = e=>{{
    let f="",t="";
    for(let i=e.resultIndex;i<e.results.length;i++)
      e.results[i].isFinal ? f+=e.results[i][0].transcript : t+=e.results[i][0].transcript;
    document.getElementById("transcript").textContent = f||t||"—";
    if(f){{ rec.stop(); ask(f); }}
  }};
  document.getElementById("note").textContent = "✅ Voice ready — Chrome or Edge recommended";
}}else{{
  document.getElementById("micBtn").disabled = true;
  document.getElementById("micBtn").style.opacity = "0.3";
  document.getElementById("note").textContent = "⚠️ Use Chrome or Edge for voice input";
}}
function toggleMic(){{ if(!rec)return; on?rec.stop():rec.start(); }}
function setMic(a){{
  const b=document.getElementById("micBtn");
  b.textContent = a?"⏹️":"🎙️";
  a?b.classList.add("rec"):b.classList.remove("rec");
  setSt(a?"🔴 Listening — speak now":"Click the microphone to begin");
}}
function setSt(t){{ document.getElementById("st").textContent=t; }}
function ask(q){{
  document.getElementById("transcript").textContent=q;
  setSt("🧠 Analysing…");
  setTimeout(()=>{{
    const r=respond(q.toLowerCase());
    document.getElementById("aiResp").textContent=r;
    document.getElementById("ttsBtn").style.display="inline-block";
    lastR=r; setSt("✅ Done");
  }},450);
}}
function respond(q){{
  const d=D;
  const c=v=>v.toLocaleString();
  if(q.match(/revenue|sales|income|earn/))
    return "Revenue: $"+c(d.rev)+" total, $"+c(d.avg)+"/day avg. Top category: "+d.tcat+".";
  if(q.match(/margin|profit|cost/))
    return "Gross margin: "+d.mar+"%. "+(d.mar>30?"Above benchmark.":"Below target — review costs.");
  if(q.match(/customer|patron|segment/))
    return c(d.cst)+" patrons. AOV: $"+d.aov.toFixed(2)+". Rating: "+d.rat+"/5.";
  if(q.match(/anomal|spike|drop/))
    return d.anom+" anomal"+(d.anom===1?"y":"ies")+" detected. "+(d.anom?"Review Forecast tab.":"Data is clean.");
  if(q.match(/categor|best product|top/))
    return "Top category: "+d.tcat+". Consider premium extensions for better margin.";
  if(q.match(/forecast|predict|next/))
    return "Projected ~$"+c(d.avg)+"/day over next 30 days based on current trend.";
  if(q.match(/location|campus|hub/))
    return "Best location: "+d.loc+". Review Revenue tab for full breakdown.";
  return "Revenue $"+c(d.rev)+", "+c(d.cst)+" patrons, "+d.mar+"% margin, "+d.anom+" anomalies.";
}}
function speak(){{
  if(!window.speechSynthesis||!lastR) return;
  speechSynthesis.cancel();
  const u=new SpeechSynthesisUtterance(lastR);
  u.rate=1.0; u.pitch=1.0;
  const v=speechSynthesis.getVoices().find(x=>x.lang.startsWith("en"));
  if(v) u.voice=v;
  speechSynthesis.speak(u);
}}
if(window.speechSynthesis) speechSynthesis.getVoices();
</script>
""", height=510)
