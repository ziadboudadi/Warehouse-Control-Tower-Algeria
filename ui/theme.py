"""Design tokens and global CSS. Change a colour HERE and every page follows.

Palette from the product brief: primary #163B70, ice #EAF3FC, accent #FF8A35, background #F5F8FC, card #FFFFFF, text #172B4D.
Accessibility rule (checked in tests): the orange accent is for graphics and highlights only. Orange text on white is
2.35:1 and white text on orange is 2.35:1, both below the 4.5:1 minimum, so text on orange is navy and buttons are navy."""
from string import Template

TOKENS = {
    "primary": "#163B70", "primary_dark": "#0E2850", "primary_light": "#24508F", "ice": "#EAF3FC", "accent": "#FF8A35",
    "bg": "#F5F8FC", "card": "#FFFFFF", "ink": "#172B4D", "muted": "#5B6F9A", "line": "#DCE6F4",
    "blue": "#3B7DD8", "teal": "#1EC5A2", "good": "#16A34A", "warn": "#F59E0B", "bad": "#DC2626",
    "radius": "16px", "radius_s": "10px", "shadow": "0 2px 12px rgba(22,59,112,.08)",
}
# aliases used by the charts in app.py
NAVY, CYAN, ORANGE, TEAL = TOKENS["primary"], TOKENS["blue"], TOKENS["accent"], TOKENS["teal"]
GOOD, WARN, BAD, INK, MUTED = TOKENS["good"], TOKENS["warn"], TOKENS["bad"], TOKENS["ink"], TOKENS["muted"]
# (text colour, background) pairs that must keep a contrast of at least 4.5:1
TEXT_PAIRS = [("ink", "card"), ("ink", "bg"), ("ink", "ice"), ("muted", "card"), ("card", "primary"), ("card", "primary_light"), ("primary", "accent")]


def _lum(hex_):
    c = [int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in c]
    return .2126 * c[0] + .7152 * c[1] + .0722 * c[2]


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio between two #RRGGBB colours."""
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + .05) / (lo + .05)


CSS_TEMPLATE = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Cairo:wght@400;700&display=swap');
html, body, .stApp, .stMarkdown, [data-testid="stMetric"] { font-family: 'Inter', 'Cairo', system-ui, sans-serif; }
.stApp { background: ${bg}; }
[data-testid="stHeader"] { background: transparent; }
.block-container { padding-top: 1.4rem; max-width: 1500px; }

/* sidebar: primary navy, grouped navigation */
[data-testid="stSidebar"] { background: linear-gradient(180deg, ${primary} 0%, ${primary_dark} 100%); border-right: 0; }
[data-testid="stSidebarNav"]::before { content: "🏭  Warehouse Control Tower"; display: block; padding: 16px 18px 8px;
    font: 700 17px 'Inter', sans-serif; color: #fff; }
[data-testid="stSidebarNav"] a { border-radius: ${radius_s}; margin: 2px 8px; }
[data-testid="stSidebarNav"] a[aria-current="page"] { background: ${primary_light}; font-weight: 600; }
[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3, [data-testid="stSidebar"] label p,
[data-testid="stSidebar"] .stMarkdown p, [data-testid="stSidebar"] [data-testid="stCaptionContainer"],
[data-testid="stSidebar"] [data-testid="stSliderThumbValue"], [data-testid="stSidebar"] [data-testid="stTickBarMin"],
[data-testid="stSidebar"] [data-testid="stTickBarMax"] { color: #EAF3FC; }
[data-testid="stSidebar"] [data-testid="stExpander"] { background: rgba(255,255,255,.07); border: 1px solid rgba(255,255,255,.18); }
[data-testid="stSidebar"] [data-testid="stExpander"] summary p { color: #EAF3FC; }

/* page header and panels */
.phead h1 { font-size: 1.7rem; margin: 0; padding: 0; color: ${ink}; font-weight: 800; letter-spacing: -.01em; }
.phead p { color: ${muted}; margin: .25rem 0 1.1rem; }
[class*="st-key-panel"] { background: ${card}; border: 1px solid ${line}; border-radius: ${radius}; padding: 14px 16px; box-shadow: ${shadow}; }
.glass { background: rgba(255,255,255,.62); backdrop-filter: blur(14px); -webkit-backdrop-filter: blur(14px);
    border: 1px solid rgba(255,255,255,.85); border-radius: 22px; box-shadow: 0 10px 34px rgba(22,59,112,.12); }
.ptitle { font-weight: 700; color: ${ink}; font-size: 1rem; margin-bottom: 2px; }

/* hero */
.cc-hero { display: flex; justify-content: space-between; align-items: center; gap: 24px; min-height: 210px; padding: 26px 32px;
    margin-bottom: 14px; border-radius: 20px; border: 1px solid ${line}; overflow: hidden; position: relative;
    background: linear-gradient(110deg, ${ice} 0%, #F1F7FD 55%, ${card} 100%); }
.cc-hero .tag { display: inline-block; background: ${card}; color: ${primary}; border: 1px solid ${line}; border-radius: 8px;
    padding: 3px 10px; font-weight: 600; font-size: .8rem; margin-right: 6px; }
.cc-hero .tag.warn { background: #FFF1E6; color: #8A4B00; border-color: #FFD6B3; }
.cc-hero h1 { font-size: 2.05rem; margin: 12px 0 6px; padding: 0; color: ${ink}; font-weight: 800; line-height: 1.15; letter-spacing: -.01em; }
.cc-hero p { color: ${muted}; margin: 0; max-width: 540px; }
.cc-art { position: relative; flex-shrink: 0; padding: 16px 70px; }
.chipf { position: absolute; background: ${card}; border-radius: ${radius_s}; padding: 6px 12px; font-size: .75rem; color: ${muted};
    box-shadow: 0 6px 18px rgba(22,59,112,.16); }
.chipf b { display: block; color: ${ink}; font-size: 1.05rem; }
.cc-hero.scene { min-height: 340px; background-repeat: no-repeat; background-position: right center, 0 0; background-size: auto 100%, cover; }
.cc-hero.scene::before { content: ""; position: absolute; inset: 0; z-index: 0; pointer-events: none;
    background: linear-gradient(90deg, ${ice} 0%, ${ice} 34%, rgba(234,243,252,0) 60%); }
.cc-hero.scene .cc-copy { position: relative; z-index: 1; max-width: 44%; }
.cc-hero.scene .chipf { z-index: 2; }
@media (max-width: 900px) { .cc-art { display: none; } .cc-hero.scene { background-image: none !important; min-height: 0; } .cc-hero.scene .cc-copy { max-width: 100%; } .cc-hero.scene .chipf { display: none; } }

/* KPI cards */
.k2 { background: ${card}; border: 1px solid ${line}; border-radius: 14px; padding: 14px 16px; min-height: 132px; box-shadow: ${shadow}; }
.k2 .ic { width: 36px; height: 36px; border-radius: ${radius_s}; display: inline-flex; align-items: center; justify-content: center;
    background: ${ice}; font-size: 1.1rem; }
.k2 .lb { color: ${muted}; font-size: .82rem; margin-top: 8px; }
.k2 .vl { font-size: 1.55rem; font-weight: 800; color: ${ink}; line-height: 1.2; }
.k2 .dl { font-size: .78rem; margin-top: 4px; color: ${muted}; }
.k2 .up { color: #15803D; font-weight: 700; } .k2 .dn { color: #B91C1C; font-weight: 700; }

/* alerts, empty states, chips */
.alert { background: ${card}; border: 1px solid ${line}; border-left: 5px solid ${blue}; border-radius: ${radius_s}; padding: 9px 13px; margin: 7px 0; }
.alert.good { border-left-color: ${good}; } .alert.warn { border-left-color: ${warn}; } .alert.bad { border-left-color: ${bad}; }
.alert .atitle { font-weight: 700; color: ${ink}; font-size: .9rem; } .alert .adetail { color: ${muted}; font-size: .82rem; }
.empty { text-align: center; padding: 30px 20px; border: 2px dashed #B9CDEA; border-radius: ${radius}; background: rgba(255,255,255,.65); color: ${ink}; }
.empty .eicon { font-size: 2.2rem; }
.stchip { display: inline-block; padding: 3px 14px; border-radius: 999px; font-weight: 700; font-size: .8rem; }
.stchip.ready { background: ${ice}; color: ${primary}; } .stchip.validating { background: #EDE9FE; color: #6D28D9; }
.stchip.running { background: #FEF3C7; color: #8A4B00; } .stchip.completed { background: #DCFCE7; color: #15803D; }
.stchip.failed { background: #FEE2E2; color: #B91C1C; }
.badge { display: inline-block; padding: 3px 11px; border-radius: 999px; font-size: .74rem; font-weight: 600; background: ${ice}; color: ${primary}; }

/* Streamlit components */
[data-testid="stMetric"] { background: ${card}; border: 1px solid ${line}; border-left: 5px solid ${primary}; border-radius: 12px; padding: 12px 16px; box-shadow: ${shadow}; }
[data-testid="stExpander"] { background: ${card}; border: 1px solid ${line}; border-radius: 12px; }
[data-testid="stPageLink"] a { background: ${bg}; border: 1px solid ${line}; border-radius: 12px; padding: 12px 14px; font-weight: 600; color: ${primary}; }
[data-testid="stPageLink"] a:hover { background: ${ice}; }
.stButton > button, .stDownloadButton > button { background: ${primary}; color: #fff; border: 0; border-radius: ${radius_s}; font-weight: 700; padding: .5rem 1.1rem; }
.stButton > button:hover, .stDownloadButton > button:hover { background: ${primary_light}; color: #fff; }
.stButton > button:focus-visible, .stDownloadButton > button:focus-visible { outline: 3px solid ${accent}; outline-offset: 2px; }
.stButton > button:disabled { opacity: .45; }
</style>
"""


def css() -> str:
    return Template(CSS_TEMPLATE).substitute(TOKENS)


def inject(st) -> None:
    st.markdown(css(), unsafe_allow_html=True)


def plotly_style(fig):
    """Shared chart look: transparent background, brand colours, ink text."""
    fig.update_layout(template="plotly_white", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      font=dict(color=INK, family="Inter, Cairo, sans-serif"),
                      colorway=[NAVY, CYAN, ORANGE, GOOD, "#8B5CF6", BAD], margin=dict(l=10, r=10, t=44, b=10))
    return fig
