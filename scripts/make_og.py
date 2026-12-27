#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render og-image.png (1200x630) for Daily Finds Picks — run from the repo root:
    python3 scripts/make_og.py [--updated "Dec 27, 2026"] [--count 49]
"""
import argparse
import math
import pathlib

from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1200, 630
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "og-image.png"

SERIF_B = "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf"
SERIF_BI = "/usr/share/fonts/truetype/liberation/LiberationSerif-BoldItalic.ttf"
SANS_B = "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"
SANS_R = "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"

BG = (20, 19, 17)
WHITE = "#FBF8F2"
AMBER = "#F0A35E"
SOFT = "#DAD3C6"
MUTED = "#A39B8E"
PILL_TXT = "#F3E9DA"
RULE = "#3A362F"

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


def warm_glow():
    """Low-res radial amber glow (fades to BG at its edges), upscaled smoothly."""
    gw, gh = 240, 150
    cx, cy = 208, 18          # near top-right
    rx, ry = 150, 120         # falloff radii
    g = Image.new("RGB", (gw, gh), BG)
    px = g.load()
    for yy in range(gh):
        for xx in range(gw):
            dx = (xx - cx) / rx
            dy = (yy - cy) / ry
            dist = math.sqrt(dx * dx + dy * dy)
            v = max(0.0, 1.0 - dist)
            v = v * v * 0.62
            px[xx, yy] = (
                min(255, int(BG[0] + (224 - BG[0]) * v)),
                min(255, int(BG[1] + (122 - BG[1]) * v)),
                min(255, int(BG[2] + (43 - BG[2]) * v)),
            )
    g = g.resize((gw * 4, gh * 4), Image.Resampling.BICUBIC).filter(ImageFilter.GaussianBlur(6))
    return g


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--updated", default="Dec 27, 2026")
    ap.add_argument("--count", default="49")
    ap.add_argument("--cats", default="6")
    args = ap.parse_args()

    img = Image.new("RGB", (W, H), BG)
    glow = warm_glow()                      # 960 x 600
    img.paste(glow, (W - glow.width, -150))

    d = ImageDraw.Draw(img)

    # kicker
    d.rounded_rectangle([72, 84, 116, 89], radius=3, fill=AMBER)
    spaced(d, (132, 74), "AMAZON BEST SELLERS  ·  CURATED DAILY", F(SANS_B, 21), AMBER, gap=2.2)

    # title
    f_title = F(SERIF_B, 108)
    f_title_i = F(SERIF_BI, 108)
    y = 112
    d.text((68, y), "Daily Finds", font=f_title, fill=WHITE)
    x = 68 + d.textlength("Daily Finds", font=f_title) + 18
    d.text((x, y), "Picks", font=f_title_i, fill=AMBER)

    # tagline
    d.text((72, 258), "24-Hour Amazon Best Sellers & Practical Everyday Finds", font=F(SANS_R, 34), fill=SOFT)

    # thin rule
    d.line([72, 336, 1128, 336], fill=RULE, width=1)

    # three stat columns
    stats = [
        (args.count, "PRODUCT PAGES VERIFIED"),
        (str(args.cats), "CATEGORIES · NO BOOKS"),
        ("DAILY", "FRESH BEST-SELLER EDIT"),
    ]
    col_x = [72, 452, 790]
    for (big, small), cx in zip(stats, col_x):
        d.text((cx, 360), big, font=F(SERIF_B, 46), fill=WHITE)
        spaced(d, (cx, 424), small, F(SANS_B, 15), MUTED, gap=1.6)

    # disclosure pill drawn on an RGBA overlay so the fill stays translucent
    disc = "As an Amazon Associate I earn from qualifying purchases."
    f_disc = F(SANS_R, 22)
    tw = d.textlength(disc, font=f_disc)
    px0, py0 = 72, 502
    px1, py1 = px0 + tw + 76, py0 + 50
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(ov)
    od.rounded_rectangle([px0, py0, px1, py1], radius=25, fill=(255, 255, 255, 16), outline=(255, 255, 255, 64), width=1)
    od.ellipse([px0 + 22, py0 + 15, px0 + 42, py0 + 35], outline=AMBER, width=2)
    od.text((px0 + 32, py0 + 15), "i", font=F(SANS_B, 17), fill=AMBER, anchor="ma")
    od.text((px0 + 54, py0 + 12), disc, font=f_disc, fill=PILL_TXT)
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(img)

    # footer line
    d.text((72, 574), "csmin0718.github.io/daily-finds-picks", font=F(SANS_R, 19), fill="#8B857B")
    d.text((1128, 574), f"Updated {args.updated}", font=F(SANS_R, 19), fill="#8B857B", anchor="ra")

    img.save(OUT, "PNG", optimize=True)
    print("wrote", OUT, img.size)


if __name__ == "__main__":
    main()
