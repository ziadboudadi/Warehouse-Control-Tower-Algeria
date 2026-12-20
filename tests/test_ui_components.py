"""Design system tests: tokens, accessibility rules, HTML components, isometric SVG (no Streamlit needed)."""
import re
import xml.etree.ElementTree as ET

import numpy as np

from api_helpers import make_lines
from ui import components as uic
from ui import iso, theme


# ---- theme -------------------------------------------------------------------
def test_css_is_fully_resolved_and_balanced():
    css = theme.css()
    assert "${" not in css and css.count("{") == css.count("}")
    for token in ("primary", "accent", "bg", "ink"):
        assert theme.TOKENS[token] in css


def test_text_pairs_meet_wcag_aa():
    for fg, bg in theme.TEXT_PAIRS:
        ratio = theme.contrast(theme.TOKENS[fg], theme.TOKENS[bg])
        assert ratio >= 4.5, f"{fg} on {bg} is only {ratio:.2f}:1"


def test_orange_is_never_used_as_text_colour():
    assert theme.contrast(theme.TOKENS["accent"], theme.TOKENS["card"]) < 3          # why the rule exists
    css = theme.css().lower()
    assert not re.search(r"(?<![-\w])color:\s*#ff8a35", css)                          # no `color: orange` anywhere
    assert not re.search(r"color:\s*#fff;[^}]*background:\s*#ff8a35|background:\s*#ff8a35;[^}]*color:\s*#fff", css)


def test_brief_palette_is_used():
    t = theme.TOKENS
    assert (t["primary"], t["ice"], t["accent"], t["bg"], t["card"], t["ink"]) == (
        "#163B70", "#EAF3FC", "#FF8A35", "#F5F8FC", "#FFFFFF", "#172B4D")


def test_plotly_style_sets_brand_colours():
    class Fig:
        def update_layout(self, **k):
            self.k = k
    f = theme.plotly_style(Fig())
    assert f.k["colorway"][0] == theme.NAVY and f.k["colorway"][2] == theme.ORANGE


# ---- components ---------------------------------------------------------------
def test_page_header_escapes_html():
    out = uic.page_header_html("<script>alert(1)</script>", "a & b")
    assert "<script>" not in out and "&lt;script&gt;" in out and "a &amp; b" in out


def test_delta_html_directions():
    assert uic.delta_html(110, 100, "last week").count("▲") == 1 and 'class="up"' in uic.delta_html(110, 100, "x")
    assert 'class="dn"' in uic.delta_html(90, 100, "x") and "▼" in uic.delta_html(90, 100, "x")
    assert uic.delta_html(5, 0, "x") == "" and uic.delta_html(5, None, "x") == ""


def test_kpi_card_uses_delta_or_note():
    with_delta = uic.kpi_card_html("📦", "Orders", "1,234", uic.delta_html(120, 100, "prev"), "note")
    only_note = uic.kpi_card_html("📦", "Orders", "1,234", "", "in the period")
    assert "vs prev" in with_delta and "in the period" not in with_delta
    assert "in the period" in only_note and "1,234" in only_note and 'class="k2"' in only_note


def test_alert_empty_and_chip_html():
    assert 'class="alert warn"' in uic.alert_html("warn", "t", "d")
    assert "<b>Run</b>" in uic.empty_html("🔁", "Off", "Turn on **Run** now")
    assert uic.chip_html("Completed") == '<span class="stchip completed">Completed</span>'


def test_rag_thresholds_both_directions():
    assert [uic.rag(v, 0.3, 0.1) for v in (0.5, 0.2, 0.05)] == ["good", "warn", "bad"]
    assert [uic.rag(v, 1.5, 2.0, higher_is_better=False) for v in (1.0, 1.8, 2.7)] == ["good", "warn", "bad"]


def test_sparkline_is_safe_for_odd_series():
    for series in ([], [5], [3, 3, 3], [1, float("nan"), 4], list(range(30)), [None, 2, 5]):
        svg = uic.sparkline_svg(series)
        root = ET.fromstring(svg)
        assert root.tag.endswith("svg")
        assert "nan" not in svg.lower() and "inf" not in svg.lower()
    pts = ET.fromstring(uic.sparkline_svg([1, 9, 4])).find(".//{http://www.w3.org/2000/svg}polyline") if "xmlns" in uic.sparkline_svg([1]) else None
    assert pts is None or all(0 <= float(p.split(",")[1]) <= 32 for p in pts.get("points").split())


# ---- isometric view -----------------------------------------------------------
def test_isometric_svg_is_well_formed_and_inside_its_viewbox():
    svg, stats = iso.iso_warehouse_svg(make_lines(120, days=4), 5.5, 105.0, wave_orders=6)
    root = ET.fromstring(svg)
    minx, miny, w, h = (float(v) for v in root.get("viewBox").split())
    assert stats["locations"] > 0 and stats["route_m"] > 0 and stats["max_lines"] > 0
    ns = "{http://www.w3.org/2000/svg}"
    for r in root.iter(ns + "rect"):                                 # chips and labels must not be clipped
        x, y, rw, rh = (float(r.get(k)) for k in ("x", "y", "width", "height"))
        assert x >= minx - 1 and y >= miny - 1 and x + rw <= minx + w + 1 and y + rh <= miny + h + 1
    assert root.find(f".//{ns}polyline[@id='route']") is not None


def test_isometric_tower_height_follows_the_data():
    d = make_lines(120, days=4)
    _, s1 = iso.iso_warehouse_svg(d, 5.5, 105.0)
    big = d.copy()
    big = np.concatenate([d.values] * 3)                              # same locations, three times the picks
    import pandas as pd
    _, s3 = iso.iso_warehouse_svg(pd.DataFrame(big, columns=d.columns), 5.5, 105.0)
    assert s3["max_lines"] == 3 * s1["max_lines"] and s3["locations"] == s1["locations"]


# ---- brand assets and the hero illustration -------------------------------------
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def test_hero_html_with_and_without_the_scene():
    chips = [("left:0", "1,234", "orders"), ("right:0", "<b>x</b>", "best")]
    plain = uic.hero_html('<span class="tag">d</span>', "Title <x>", "Sub", chips, art_html="<svg></svg>")
    scene = uic.hero_html('<span class="tag">d</span>', "Title", "Sub", chips, scene_url="/app/static/brand/hero_scene.svg")
    assert 'class="cc-hero"' in plain and 'class="cc-art"' in plain and "<svg></svg>" in plain and "&lt;x&gt;" in plain
    assert 'class="cc-hero scene"' in scene and "cc-art" not in scene and "/app/static/brand/hero_scene.svg" in scene
    assert "&lt;b&gt;x&lt;/b&gt;" in scene                                   # chip text is escaped


def test_brand_assets_exist_and_are_light_enough():
    sizes = {"logo_white.png": 400, "logo_mark.png": 200, "logo.png": 100, "decal.png": 150, "hero_scene.svg": 400}
    for name, max_kb in sizes.items():
        f = ROOT / "static" / "brand" / name
        assert f.exists(), f"missing static/brand/{name}"
        assert f.stat().st_size / 1024 <= max_kb, f"{name} is {f.stat().st_size // 1024} KB"


def test_scene_svg_is_valid_carries_the_logo_and_respects_reduced_motion():
    svg = (ROOT / "static" / "brand" / "hero_scene.svg").read_text(encoding="utf-8")
    root = ET.fromstring(svg)
    ns = "{http://www.w3.org/2000/svg}"
    assert root.find(f".//{ns}symbol[@id='decal']") is not None
    assert len(re.findall(r'<use href="#decal"', svg)) == 2                  # one decal per truck
    assert "prefers-reduced-motion" in svg and "<script" not in svg.lower()


def _without_provenance(svg: str) -> str:
    """Some tools embed content-credential metadata (c2pa) in exported images: it does not change the drawing."""
    svg = re.sub(r"<metadata>.*?</metadata>", "", svg, flags=re.S)
    return svg.replace(' xmlns:c2pa="http://c2pa.org/manifest"', "")


def test_scene_builder_matches_the_committed_file():
    from ui import scene
    rebuilt = scene.build_scene_svg((ROOT / "static" / "brand" / "decal.png").read_bytes())
    committed = (ROOT / "static" / "brand" / "hero_scene.svg").read_text(encoding="utf-8")
    assert _without_provenance(rebuilt) == _without_provenance(committed)
