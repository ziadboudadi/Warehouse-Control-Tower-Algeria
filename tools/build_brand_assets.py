"""Rebuild the brand files in static/brand/ from YOUR logo, then rebuild the hero illustration.

Input: a WHITE logo on a transparent background (mark on top, wordmark below), like LOGO_Boudadi_Ziad7_3x.png.
Usage (from the project root):   uv run python tools/build_brand_assets.py path\\to\\your_logo.png
Output: static/brand/logo_white.png, logo_mark.png, logo.png (square badge), decal.png (truck decal), hero_scene.svg"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ui import scene  # noqa: E402

NAVY, BLUE, OUT = (22, 59, 112), (42, 91, 168), Path("static/brand")


def bands(alpha):
    rows, out, start = (alpha > 10).sum(axis=1), [], None
    for y, n in enumerate(rows):
        if n and start is None:
            start = y
        if not n and start is not None:
            out.append((start, y - 1))
            start = None
    return [b for b in out if b[1] - b[0] > 3]


def gradient(size):
    g, px = Image.new("RGB", size), None
    px = g.load()
    for y in range(size[1]):
        for x in range(size[0]):
            t = x / size[0] * .6 + y / size[1] * .4
            px[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(NAVY, BLUE))
    return g.convert("RGBA")


def rounded(img, r):
    m = Image.new("L", img.size, 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, img.size[0] - 1, img.size[1] - 1), radius=r, fill=255)
    o = Image.new("RGBA", img.size)
    o.paste(img.convert("RGB"), (0, 0), m)
    return o


def main(src):
    im = Image.open(src).convert("RGBA")
    alpha = np.array(im)[..., 3]
    found = bands(alpha)
    if len(found) < 2:
        raise SystemExit("Expected a mark above a wordmark (at least two separate bands of pixels).")
    def crop(y0, y1, pad=20):
        ys, xs = np.where(alpha[y0:y1 + 1] > 10)
        return im.crop((xs.min() - pad, y0 - pad, xs.max() + pad, y1 + pad))
    mark, word = crop(*found[0]), crop(found[1][0], found[-1][1])
    OUT.mkdir(parents=True, exist_ok=True)
    im.resize((900, round(im.size[1] * 900 / im.size[0])), Image.LANCZOS).save(OUT / "logo_white.png", optimize=True)
    mark.resize((512, round(mark.size[1] * 512 / mark.size[0])), Image.LANCZOS).save(OUT / "logo_mark.png", optimize=True)
    badge = gradient((256, 256)); m = mark.resize((150, round(mark.size[1] * 150 / mark.size[0])), Image.LANCZOS)
    badge.alpha_composite(m, ((256 - m.size[0]) // 2, (256 - m.size[1]) // 2)); rounded(badge, 52).save(OUT / "logo.png", optimize=True)
    dec = gradient((700, 280)); m2 = mark.resize((round(mark.size[0] * 190 / mark.size[1]), 190), Image.LANCZOS); dec.alpha_composite(m2, (46, 45))
    w2 = word.resize((400, round(word.size[1] * 400 / word.size[0])), Image.LANCZOS); dec.alpha_composite(w2, (262, (280 - w2.size[1]) // 2))
    rounded(dec, 40).save(OUT / "decal.png", optimize=True)
    print("scene:", scene.build())
    for f in sorted(OUT.iterdir()):
        print(f"  {f.name:16s} {f.stat().st_size // 1024:4d} KB")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
