"""Original isometric warehouse illustration with the OWNER'S logo (static/brand/decal.png) on the trucks.

This is decoration (not data): the data-driven views are ui/iso.py and the Warehouse map page.
Self-contained SVG (the logo is embedded), so it can be served as a static image. Run `python -m ui.scene` to rebuild."""
import base64
from pathlib import Path

C, H5, S = 0.8660254, 0.5, 15.0
NAVY, ORANGE, INK, MUTED = "#163B70", "#FF8A35", "#172B4D", "#5B6F9A"
FONT = "Inter,Segoe UI,Arial,sans-serif"


def _mix(a, b, t):
    pa, pb = [int(a[i:i + 2], 16) for i in (1, 3, 5)], [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(pa, pb))


def P(u, v, z=0.0):
    return ((u - v) * C * S, (u + v) * H5 * S - z * S)


def poly(pts, fill, extra=""):
    return f'<polygon points="{" ".join("%.1f,%.1f" % p for p in pts)}" fill="{fill}" {extra}/>'


def box(u0, v0, du, dv, z0, h, top, right=None, front=None, stroke="none"):
    z1 = z0 + h
    right = right or _mix(top, "#27406e", .16)
    front = front or _mix(top, "#27406e", .30)
    return (poly([P(u0 + du, v0, z0), P(u0 + du, v0 + dv, z0), P(u0 + du, v0 + dv, z1), P(u0 + du, v0, z1)], right)
            + poly([P(u0, v0 + dv, z0), P(u0 + du, v0 + dv, z0), P(u0 + du, v0 + dv, z1), P(u0, v0 + dv, z1)], front)
            + poly([P(u0, v0, z1), P(u0 + du, v0, z1), P(u0 + du, v0 + dv, z1), P(u0, v0 + dv, z1)], top, f'stroke="{stroke}" stroke-width=".6"'))


def face_v(u0, v, z_top):
    """Group for the face that looks toward +v (local x runs along u, local y runs DOWN from z_top)."""
    e, f = P(u0, v, z_top)
    return f'<g transform="matrix({C * S:.4f} {H5 * S:.4f} 0 {S:.4f} {e:.2f} {f:.2f})">'


def face_u(u, v0, z_top):
    e, f = P(u, v0, z_top)
    return f'<g transform="matrix({-C * S:.4f} {H5 * S:.4f} 0 {S:.4f} {e:.2f} {f:.2f})">'


def shadow(u, v, rx, ry, o=.16):
    x, y = P(u, v, 0)
    return f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="{rx * S:.1f}" ry="{ry * S * .5:.1f}" fill="#1b3b6b" opacity="{o}" filter="url(#soft)"/>'


def carton(u, v, z, du=1.5, dv=1.2, h=1.0):
    tape = poly([P(u + du * .42, v, z + h), P(u + du * .58, v, z + h), P(u + du * .58, v + dv, z + h), P(u + du * .42, v + dv, z + h)], "#6FA8E8", 'opacity=".9"')
    return box(u, v, du, dv, z, h, "#E3B27A", "#C48A4D", "#A9733F") + tape


def pallet(u, v, stack=2):
    out = box(u, v, 2.4, 1.9, 0, .28, "#C9A06F")
    for k in range(stack):
        out += carton(u + .15, v + .1, .28 + k * 1.0, 1.0, .8) + carton(u + 1.25, v + .1, .28 + k * 1.0, 1.0, .8)
        out += carton(u + .15, v + .95, .28 + k * 1.0, 1.0, .8) + carton(u + 1.25, v + .95, .28 + k * 1.0, 1.0, .8)
    return out


def rack(u0, v0, length=6.0, levels=3):
    out = ""
    for lv in range(1, levels + 1):
        z = lv * 1.7
        out += box(u0, v0, length + .25, 2.05, z, .14, ORANGE)
        for k in range(3):
            out += carton(u0 + .3 + k * (length / 3), v0 + .35, z + .14, 1.4, 1.2, .9 + (k + lv) % 2 * .35)
    for (a, b) in ((0, 0), (length, 0), (0, 1.8), (length, 1.8)):
        out += box(u0 + a, v0 + b, .25, .25, 0, levels * 1.7 + 1.0, NAVY)
    return out


def forklift(u, v):
    out = shadow(u + 1.6, v + .9, 2.4, 1.3, .2)
    out += box(u, v, 2.6, 1.6, .45, 1.4, ORANGE) + box(u + .25, v + .2, 1.9, 1.2, 3.0, .12, "#33405C")
    for a, b in ((.3, .2), (2.1, .2), (.3, 1.3), (2.1, 1.3)):
        out += box(u + a, v + b, .14, .14, 1.85, 1.25, "#33405C")
    out += box(u + 2.6, v + .3, .35, 1.0, .45, 4.0, "#5A667E") + box(u + 2.95, v + .35, 1.8, .22, .55, .14, "#3B4559") + box(u + 2.95, v + 1.0, 1.8, .22, .55, .14, "#3B4559")
    out += face_v(u, v + 1.6, 1.45) + '<circle cx=".7" cy=".6" r=".6" fill="#1F2A44"/><circle cx="2.0" cy=".6" r=".6" fill="#1F2A44"/></g>'
    return out


def tree(u, v):
    x, y = P(u, v, 0)
    return (shadow(u, v, 1.6, 1.0, .18) + f'<rect x="{x - 2:.1f}" y="{y - 22:.1f}" width="4" height="22" fill="#8B6B4A"/>'
            f'<circle cx="{x:.1f}" cy="{y - 36:.1f}" r="19" fill="#4FAE7E"/><circle cx="{x - 5:.1f}" cy="{y - 40:.1f}" r="13" fill="#6CC796" opacity=".9"/>')


def cone(u, v):
    x, y = P(u, v, 0)
    return f'<polygon points="{x - 5:.1f},{y:.1f} {x + 5:.1f},{y:.1f} {x:.1f},{y - 16:.1f}" fill="{ORANGE}"/><rect x="{x - 3:.1f}" y="{y - 8:.1f}" width="6" height="2.6" fill="#fff"/>'


def truck(u0, v0):
    out = shadow(u0 + 8.5, v0 + 1.9, 10.5, 2.6, .2)
    out += box(u0 + .3, v0 + .4, 16.2, 3.0, .5, .55, "#2B3A58")
    out += box(u0, v0, 12.0, 3.8, .95, 4.7, "#FFFFFF")
    out += box(u0 + 12.3, v0 + .1, 3.5, 3.6, .95, 3.3, ORANGE)
    out += box(u0 + 15.8, v0 + .5, 1.6, 2.8, .95, 1.7, _mix(ORANGE, "#c4571a", .35))
    out += face_v(u0, v0 + 3.8, 5.65)
    out += f'<rect x="0" y="3.85" width="12" height=".6" fill="{ORANGE}"/>'
    out += '<use href="#decal" x="1.3" y=".7" width="8.8" height="3.52"/></g>'
    out += face_v(u0 + 12.3, v0 + 3.7, 4.25)
    out += '<polygon points=".5,.5 2.9,.5 3.2,1.7 .5,1.7" fill="#CFE6FA"/><polygon points=".5,.5 1.4,.5 1.0,1.7 .5,1.7" fill="#FFFFFF" opacity=".5"/>'
    out += '<rect x=".2" y=".25" width="3.1" height="3.0" fill="none" stroke="#C96A1E" stroke-width=".07"/><rect x="2.3" y="1.9" width=".7" height=".12" fill="#C96A1E"/></g>'
    out += face_v(u0, v0 + 3.8, 1.5)
    for x in (1.7, 3.4, 9.3, 13.7, 16.1):
        out += f'<circle cx="{x}" cy=".72" r=".74" fill="#1F2A44"/><circle cx="{x}" cy=".72" r=".32" fill="#A9BAD4"/>'
    return out + "</g>"


def build_scene_svg(logo_png: bytes) -> str:
    GU, GV = 60, 33
    logo64 = base64.b64encode(logo_png).decode()
    d = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-340 -130 1120 730" role="img" aria-label="Isometric warehouse with delivery trucks carrying the owner logo">',
         '<defs><filter id="soft" x="-30%" y="-60%" width="160%" height="220%"><feGaussianBlur stdDeviation="3"/></filter>'
         '<radialGradient id="rg" cx=".5" cy=".5" r=".55"><stop offset="0" stop-color="#fff"/><stop offset=".72" stop-color="#fff"/><stop offset="1" stop-color="#000"/></radialGradient>'
         '<mask id="fade"><rect x="-340" y="-130" width="1120" height="730" fill="url(#rg)"/></mask>'
         f'<symbol id="decal" viewBox="0 0 700 280"><image href="data:image/png;base64,{logo64}" width="700" height="280"/></symbol>'
         f'<linearGradient id="glow" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffd7b0"/><stop offset="1" stop-color="{ORANGE}"/></linearGradient></defs>'
         '<style>.truck2{animation:drive 11s ease-in-out infinite alternate}@keyframes drive{from{transform:translate(0,0)}to{transform:translate(68px,39px)}}'
         '.drone{animation:float 3.6s ease-in-out infinite alternate}@keyframes float{from{transform:translateY(0)}to{transform:translateY(-10px)}}'
         '.glow{animation:pulse 2.4s ease-in-out infinite alternate}@keyframes pulse{from{opacity:.55}to{opacity:1}}'
         '@media (prefers-reduced-motion:reduce){*{animation:none!important}}</style><g mask="url(#fade)">']
    d.append(box(0, 0, GU, GV, -.6, .6, "#EEF4FC", "#B7C8DF", "#9FB3CF", "#D2E0F1"))
    d.append(box(0, 15.2, GU, 8, 0, .12, "#E4ECF8"))                          # apron in front of the docks
    d.append(box(0, 23.4, GU, 8.2, 0, .1, "#33415F"))                         # road
    d += [poly([P(2 + k * 6.5, 27.3), P(5.5 + k * 6.5, 27.3), P(5.5 + k * 6.5, 27.7), P(2 + k * 6.5, 27.7)], "#E8EEF8", 'opacity=".85"') for k in range(9)]
    d.append(shadow(19, 9, 17, 6, .13))
    # warehouse
    d.append(box(3, 2, 32, 13, 0, 9.0, "#17407A", "#DCE8F6", "#F6F9FD"))
    for i in range(8):
        for j in range(2):
            u, v = 4.2 + i * 3.8, 3.2 + j * 5.8
            d.append(poly([P(u, v, 9.02), P(u + 3.2, v, 9.02), P(u + 3.2, v + 4.6, 9.02), P(u, v + 4.6, 9.02)], "#3B7DD8", 'stroke="#9CC3F2" stroke-width=".6" opacity=".95"'))
    d.append(face_v(3, 15, 9.0) + f'<rect x="0" y="0" width="32" height="1.3" fill="{NAVY}"/>')
    for k in range(4):
        x = 2.2 + k * 7.6
        dark = k < 2
        d.append(f'<rect x="{x - .25}" y="3.35" width="5.5" height="5.7" fill="{ORANGE}"/>'
                 + (f'<rect class="glow" x="{x}" y="3.6" width="5" height="5.4" fill="url(#glow)"/><rect x="{x + .2}" y="3.6" width="4.6" height="1.1" fill="#27406e" opacity=".55"/>' if dark
                    else f'<rect x="{x}" y="3.6" width="5" height="5.4" fill="#E4ECF7"/>' + "".join(f'<rect x="{x}" y="{3.9 + n * .6}" width="5" height=".07" fill="#B9C9E0"/>' for n in range(9))))
    d.append("</g>" + face_u(35, 2, 9.0) + "".join(f'<rect x="{1 + n * 2.9}" y="1.4" width="1.8" height="1.6" fill="#BFD7F3"/>' for n in range(4)) + "</g>")
    # racks, cartons, forklift
    d.append(rack(39, 3, 6.0) + rack(49, 3, 6.0))
    d += [tree(57, 26), tree(2, 25), pallet(5, 17.2), pallet(9.2, 17.6, 3), pallet(13.4, 17.2), forklift(20, 18.2), pallet(31.5, 17.4, 2)]
    d += [cone(3.5, 22.8), cone(26.5, 22.6), truck(6, 24.4), '<g class="truck2">' + truck(29, 24.4) + "</g>"]
    x, y = P(33, 9, 13)
    d.append(f'<g transform="translate({x:.1f},{y:.1f})"><g class="drone"><ellipse cx="0" cy="0" rx="16" ry="5" fill="{ORANGE}"/><rect x="-26" y="-6" width="52" height="3" rx="1.5" fill="#33405C"/>'
             '<ellipse cx="-24" cy="-8" rx="10" ry="3" fill="#33405C" opacity=".55"/><ellipse cx="24" cy="-8" rx="10" ry="3" fill="#33405C" opacity=".55"/>'
             '<line x1="0" y1="5" x2="0" y2="14" stroke="#33405C" stroke-width="1.5"/><polygon points="-9,14 9,14 13,25 -5,25" fill="#E3B27A"/><polygon points="9,14 13,25 13,32 9,21" fill="#A9733F"/></g></g>')
    d.append("</g></svg>")
    return "".join(d)


def build(decal_path="static/brand/decal.png", out_path="static/brand/hero_scene.svg"):
    svg = build_scene_svg(Path(decal_path).read_bytes())
    Path(out_path).write_text(svg, encoding="utf-8")
    return out_path, len(svg)


if __name__ == "__main__":
    print(build())
