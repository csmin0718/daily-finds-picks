#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render og-image.png (1200x630) for Daily Finds Picks — run from the repo root:
    python3 scripts/make_og.py [--updated "Dec 27, 2026"] [--count 109] [--cats 11]

Bright champagne-boutique social card to match the shop-grid redesign.
"""
import argparse
import math
import pathlib

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 1200, 630
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "og-image.png"

SERIF_B = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
SERIF_BI = "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf"
SANS_B = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
SANS_R = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"

TOP = (255, 253, 249)       # #FFFDF9
BOTTOM = (247, 237, 217)    # #F7EDD9
INK = "#1C1917"
INK_2 = "#5F554B"
GOLD = "#AE7C21"
GOLD_BRIGHT = "#D49B2A"
MUTED = "#9B9085"
RULE = "#E6D9BF"

_cache = {}


def F(path, size):
    key = (path, size)
    if key not in _cache:
        _cache[key] = ImageFont.truetype(path, size)
    return _cache[key]


def spaced(draw, xy, text, font, fill, gap=3):
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill)
        x += draw.textlength(ch, font=font) + gap
    return x


def background():
    """Champagne vertical gradient + soft golden sun glow top-right."""
    g = Image.new("RGB", (W, H), TOP)
    px = g.load()
    for yy in range(H):
        t = yy / (H - 1)
        t = t * t * (3 - 2 * t) * 0.85 + t * 0.15
        col = (
            int(TOP[0] + (BOTTOM[0] - TOP[0]) * t),
            int(TOP[1] + (BOTTOM[1] - TOP[1]) * t),
            int(TOP[2] + (BOTTOM[2] - TOP[2]) * t),
        )
        for xx in range(W):
            px[xx, yy] = col
    # radial glow (low-res, upscaled)
    gw, gh = 240, 150
    cx, cy = 196, 16
    rx, ry = 150, 120
    gl = Image.new("RGB", (gw, gh), (0, 0, 0))
    gp = gl.load()
    for y2 in range(gh):
        for x2 in range(gw):
            dx = (x2 - cx) / rx
            dy = (y2 - cy) / ry
            dist = math.sqrt(dx * dx + dy * dy)
            v = max(0.0, 1.0 - dist)
            v = v * v * 0.55
            gp[x2, y2] = (int(255 * v), int(214 * v), int(130 * v))
    gl = gl.resize((gw * 5, gh * 4), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(8))
    # screen-blend the glow onto the gradient (black = no change)
    glow_canvas = Image.new("RGB", (W, H), (0, 0, 0))
    glow_canvas.paste(gl, (W - gl.width + 80, -150))
    return ImageChops.screen(g, glow_canvas)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--updated", default="Dec 27, 2026")
    ap.add_argument("--count", default="104")
    ap.add_argument("--cats", default="3")
    args = ap.parse_args()

    img = background()
    d = ImageDraw.Draw(img)

    # kicker
    d.rounded_rectangle([72, 84, 116, 89], radius=3, fill=GOLD_BRIGHT)
    spaced(d, (132, 74), "AMAZON BEST SELLERS  ·  WOMEN'S K-BEAUTY & BEAUTY TOOLS", F(SANS_B, 20), GOLD, gap=1.8)

    # title
    f_title = F(SERIF_B, 108)
    f_title_i = F(SERIF_BI, 108)
    y = 110
    d.text((68, y), "Daily Finds", font=f_title, fill=INK)
    x = 68 + d.textlength("Daily Finds", font=f_title) + 18
    d.text((x, y), "Picks", font=f_title_i, fill=GOLD)

    # tagline
    d.text((72, 256), "Curated Women's K-Beauty & Beauty Tools", font=F(SANS_R, 34), fill=INK_2)

    # thin rule
    d.line([72, 334, 1128, 334], fill=RULE, width=2)

    # three stat columns
    stats = [
        (args.count, "VERIFIED PICKS"),
        (str(args.cats), "CATEGORIES"),
        ("DAILY", "FRESH BEST-SELLER EDIT"),
    ]
    col_x = [72, 452, 790]
    for (big, small), cx in zip(stats, col_x):
        d.text((cx, 356), big, font=F(SERIF_B, 48), fill=INK)
        spaced(d, (cx, 420), small, F(SANS_B, 15), MUTED, gap=1.6)

    # disclosure pill on a translucent white overlay
    disc = "As an Amazon Associate I earn from qualifying purchases."
    f_disc = F(SANS_R, 22)
    tw = d.textlength(disc, font=f_disc)
    px0, py0 = 72, 500
    px1, py1 = px0 + tw + 78, py0 + 52
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle([px0, py0, px1, py1], radius=26, fill=(255, 255, 255, 190), outline=(212, 155, 42, 150), width=2)
    od.ellipse([px0 + 22, py0 + 15, px0 + 42, py0 + 35], outline=(174, 124, 33, 255), width=2)
    od.text((px0 + 32, py0 + 15), "i", font=F(SANS_B, 17), fill=(174, 124, 33, 255), anchor="ma")
    od.text((px0 + 54, py0 + 12), disc, font=f_disc, fill=(28, 25, 23, 255))
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(img)

    # footer line
    d.text((72, 576), "csmin0718.github.io/daily-finds-picks", font=F(SANS_R, 19), fill=MUTED)
    d.text((1128, 576), f"Updated {args.updated}", font=F(SANS_R, 19), fill=MUTED, anchor="ra")

    img.save(OUT, "PNG", optimize=True)
    print("wrote", OUT, img.size)


if __name__ == "__main__":
    main()
