"""Isometric warehouse drawn from the app's REAL data (pure Python, inline SVG, no new dependency).

Floor = the picking zone (alleys and depth from the layout). Tower height and colour = order lines picked at that location.
The orange line = the route of one wave (features.nn_route). Nothing here is decorative data."""


import numpy as np
import features as ft

C, S5 = 0.8660254, 0.5
NAVY, ICE, ORANGE, INK = "#163B70", "#EAF3FC", "#FF8A35", "#172B4D"


def _mix(a, b, t):
    pa, pb = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(pa, pb))


def _shade(hex_, f):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(int(hex_[i:i + 2], 16) * f))) for i in (1, 3, 5))


def iso_warehouse_svg(df, y_low, y_high, wave_orders=10, scale=5.4):
    pos = ft.sku_positions(df)
    cnt = df.groupby("SKU").size()
    loc = (pos.join(cnt.rename("n")).groupby(["x", "y"], as_index=False)["n"].sum())
    nmax = float(loc["n"].max())
    V, Umax = y_high - y_low + 1, float(pos["x"].max()) + 3          # v = distance from the back wall; depot is at the front
    zmax = 9.5
    ox, oy = 0.0, 0.0

    def P(u, v, z=0.0):
        return ((u - v) * C * scale, (u + v) * S5 * scale - z * scale)

    corners = [P(-4, -4), P(Umax, -4), P(Umax, V + 4), P(-4, V + 4)]
    minx, maxx = min(c[0] for c in corners) - 70, max(c[0] for c in corners) + 24
    miny, maxy = min(c[1] for c in corners) - zmax * scale - 40, max(c[1] for c in corners) + 90
    W, H = maxx - minx, maxy - miny
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{minx:.0f} {miny:.0f} {W:.0f} {H:.0f}" width="100%" role="img" '
           f'aria-label="Isometric view of the picking zone: tower height shows order lines picked per location">'
           '<defs><linearGradient id="fl" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#f6faff"/><stop offset="1" stop-color="#dfeaf8"/></linearGradient>'
           '<filter id="sh" x="-20%" y="-20%" width="140%" height="160%"><feDropShadow dx="0" dy="3" stdDeviation="4" flood-color="#163B70" flood-opacity=".22"/></filter></defs>'
           '<style>#route{stroke-dasharray:10 7;animation:flow 1.4s linear infinite}@keyframes flow{to{stroke-dashoffset:-34}}'
           '@media (prefers-reduced-motion:reduce){#route{animation:none}}</style>']
    poly = lambda pts, fill, extra="": out.append(f'<polygon points="{" ".join(f"{x:.1f},{y:.1f}" for x, y in pts)}" fill="{fill}" {extra}/>')
    poly(corners, "url(#fl)", 'stroke="#c6d8ee" stroke-width="1.5" filter="url(#sh)"')
    for g in range(0, int(Umax) + 1, 10):                                     # 10 m floor grid
        a, b = P(g, -4), P(g, V + 4)
        out.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="#d3e1f3" stroke-width=".8"/>')
    for g in range(0, int(V) + 1, 10):
        a, b = P(-4, g), P(Umax, g)
        out.append(f'<line x1="{a[0]:.1f}" y1="{a[1]:.1f}" x2="{b[0]:.1f}" y2="{b[1]:.1f}" stroke="#d3e1f3" stroke-width=".8"/>')

    def box(u0, v0, du, dv, z0, h, top, stroke="none"):
        z1 = z0 + h
        poly([P(u0, v0, z1), P(u0 + du, v0, z1), P(u0 + du, v0 + dv, z1), P(u0, v0 + dv, z1)], top, f'stroke="{stroke}" stroke-width=".6"')
        poly([P(u0 + du, v0, z0), P(u0 + du, v0 + dv, z0), P(u0 + du, v0 + dv, z1), P(u0 + du, v0, z1)], _shade(top, .80))
        poly([P(u0, v0 + dv, z0), P(u0 + du, v0 + dv, z0), P(u0 + du, v0 + dv, z1), P(u0, v0 + dv, z1)], _shade(top, .64))

    for x in sorted(set(loc["x"])):                                            # rack rows (one slab per alley)
        box(x - .8, 0, 1.6, V, 0, 1.0, "#cfdff3")
    top_pts = {}
    for r in sorted(loc.itertuples(), key=lambda r: (r.x + (y_high - r.y))):   # towers, far to near
        t = (r.n / nmax) ** 0.6
        h = 0.8 + (zmax - 0.8) * t
        v0 = y_high - r.y - .5
        box(r.x - .8, v0, 1.6, 1.0, 1.0, h, _mix("#6f9be0", ORANGE, t))
        top_pts[(float(r.x), float(r.y))] = (r.x, v0 + .5, 1.0 + h, int(r.n))
    box(-3.8, V - 3, 4.6, 7, 0, 2.6, NAVY)                                     # depot / dispatch block

    orders = df["OrderNumber"].drop_duplicates().tolist()[:wave_orders]
    g = df[df["OrderNumber"].isin(orders)]
    pts = np.unique(pos.loc[g["SKU"].unique()][["x", "y"]].to_numpy(), axis=0)
    path, length = ft.nn_route(pts, y_low, y_high)
    drawn = ft.expand_path(path, y_low, y_high)
    line = " ".join("%.1f,%.1f" % P(x, y_high - y, 0.5) for x, y in drawn)
    out.append(f'<polyline points="{line}" fill="none" stroke="#fff" stroke-width="6" stroke-linejoin="round" opacity=".9"/>')
    out.append(f'<polyline id="route" points="{line}" fill="none" stroke="{ORANGE}" stroke-width="3" stroke-linejoin="round"/>')
    for x, y in path[1:-1]:
        t = top_pts.get((float(x), float(y)))
        if t:
            px, py = P(t[0], t[1], t[2] + .3)
            out.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4.2" fill="#fff" stroke="{NAVY}" stroke-width="2"/>')

    def chip(px, py, title, value, color):
        w = max(96, 7.4 * max(len(title), len(value)) + 24)
        px = min(max(px, minx + w / 2 + 6), maxx - w / 2 - 6)          # a chip is never clipped by the frame
        py = min(max(py, miny + 46), maxy - 6)
        out.append(f'<g filter="url(#sh)"><rect x="{px - w / 2:.1f}" y="{py - 40:.1f}" width="{w:.0f}" height="38" rx="12" fill="#fff" fill-opacity=".92"/>'
                   f'<circle cx="{px - w / 2 + 14:.1f}" cy="{py - 21:.1f}" r="5" fill="{color}"/>'
                   f'<text x="{px - w / 2 + 26:.1f}" y="{py - 24:.1f}" font-size="10.5" fill="#5b6f9a" font-family="Inter,Arial,sans-serif">{title}</text>'
                   f'<text x="{px - w / 2 + 26:.1f}" y="{py - 9:.1f}" font-size="13.5" font-weight="700" fill="{INK}" font-family="Inter,Arial,sans-serif">{value}</text></g>')
    hot = max(top_pts.values(), key=lambda t: t[3])
    hx, hy = P(hot[0], hot[1], hot[2] + 1)
    chip(hx, hy - 6, "Busiest location", f"{hot[3]:,} lines picked", ORANGE)
    dx, dy = P(-1.5, V - .5, 3.4)
    chip(dx + 30, dy + 52, "Depot", "route starts here", NAVY)
    alley = loc.groupby("x")["n"].sum().idxmax()
    ax_, ay_ = P(alley, 0, 1.0)
    chip(ax_, ay_ - 4, "Busiest alley", f"x = {alley:.1f} m · {int(loc.groupby('x')['n'].sum().max()):,} lines", "#2a6fdb")
    out.append("</svg>")
    return "".join(out), {"route_m": length, "stops": len(pts), "locations": len(loc), "max_lines": int(nmax)}
