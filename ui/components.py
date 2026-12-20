"""HTML building blocks (pure functions returning strings: easy to test, no Streamlit needed).
Every value that can come from data must be escaped by the caller or passed through `esc`."""
import html
import math
import re

esc = html.escape


def page_header_html(title: str, subtitle: str = "") -> str:
    return f'<div class="phead"><h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>'


def delta_html(cur, prev, vs: str) -> str:
    if not prev:
        return ""
    ch = cur / prev - 1
    cls, arrow = ("up", "▲") if ch >= 0 else ("dn", "▼")
    return f'<div class="dl"><span class="{cls}">{arrow} {abs(ch):.1%}</span> vs {vs}</div>'


def kpi_card_html(icon: str, label: str, value: str, delta: str = "", note: str = "") -> str:
    foot = delta or f'<div class="dl">{note}</div>'
    return (f'<div class="k2"><span class="ic">{icon}</span><div class="lb">{label}</div>'
            f'<div class="vl">{value}</div>{foot}</div>')


def alert_html(status: str, title: str, detail: str = "") -> str:
    return f'<div class="alert {status}"><div class="atitle">{title}</div><div class="adetail">{detail}</div></div>'


def empty_html(icon: str, title: str, text: str) -> str:
    body = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)           # raw HTML blocks do not render markdown bold
    return f'<div class="empty"><div class="eicon">{icon}</div><b>{title}</b><br><span>{body}</span></div>'


def chip_html(state: str) -> str:
    return f'<span class="stchip {state.lower()}">{state}</span>'


def rag(value, good, warn, higher_is_better=True) -> str:
    """Traffic-light status of a KPI value."""
    if higher_is_better:
        return "good" if value >= good else "warn" if value >= warn else "bad"
    return "good" if value <= good else "warn" if value <= warn else "bad"


def sparkline_svg(values, width=120, height=32, stroke="#3B7DD8", fill="#EAF3FC") -> str:
    """Tiny trend line for KPI cards. Empty, constant, single-value and NaN series are all safe."""
    vals = [float(v) for v in values if v is not None and not math.isnan(float(v))]
    if not vals:
        return f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" aria-hidden="true"></svg>'
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1.0
    pad = 3
    xs = [pad + (width - 2 * pad) * (i / max(len(vals) - 1, 1)) for i in range(len(vals))]
    ys = [height - pad - (height - 2 * pad) * ((v - lo) / span) if hi != lo else height / 2 for v in vals]
    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    area = f"{xs[0]:.1f},{height - pad} {pts} {xs[-1]:.1f},{height - pad}"
    return (f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" aria-hidden="true">'
            f'<polygon points="{area}" fill="{fill}"/><polyline points="{pts}" fill="none" stroke="{stroke}" '
            f'stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>')


def hero_html(tags_html: str, title: str, subtitle: str, chips, art_html: str = "", scene_url: str = "") -> str:
    """Dashboard hero. With `scene_url` the illustration is the card's background; otherwise `art_html` (a data-driven plan) is used.
    `chips` = [(css position, big text, small text)]; `tags_html` and `art_html` must already be safe HTML."""
    chip_html = "".join(f'<div class="chipf" style="{pos}"><b>{esc(big)}</b>{esc(small)}</div>' for pos, big, small in chips)
    copy = f'<div class="cc-copy"><span class="tag">Command center</span>{tags_html}<h1>{esc(title)}</h1><p>{esc(subtitle)}</p></div>'
    if scene_url:
        bg = (f"background-image:url('{esc(scene_url, quote=True)}'),linear-gradient(110deg,#EAF3FC 0%,#F1F7FD 55%,#FFFFFF 100%)")
        return f'<div class="cc-hero scene" style="{bg}">{copy}{chip_html}</div>'
    return f'<div class="cc-hero">{copy}<div class="cc-art">{art_html}{chip_html}</div></div>'
