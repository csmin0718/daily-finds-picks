# Daily Finds Picks

**Live site:** https://csmin0718.github.io/daily-finds-picks/

A 100% English, mobile-first shopping hub that curates the **Amazon Best Sellers** into a bright
boutique-style shop grid of practical physical products. **v6.1 rule (2026-12-27): cosmetics always come first** —
the catalog is 50% K-Beauty: 60 verified Korean skincare & makeup bestsellers (own `K-Beauty` tab, first in
the tab bar) plus 60 top high-commission everyday bestsellers. In the "All" grid **every cosmetics item
(K-Beauty + Luxury Beauty, 68 items today) ranks above every non-beauty item (ranks 1–68)**, and the first
1–2 rows (4 mobile / 8 desktop) are the top K-Beauty bestsellers; inside the beauty block the remaining
K-Beauty picks alternate with Luxury Beauty, then the non-beauty items follow. `build_products.py` enforces
this cosmetics-first order, the 48–52% K-Beauty share and the K-Beauty-first tab on every rebuild.
Static site (GitHub Pages), no build step, no backend.

- `index.html` — the whole page (HTML + CSS + vanilla JS; cards render `photo` from `products.json`, with the original SVG illustrations kept as a no-photo fallback; loads `products.json` at runtime)
- `products.json` — today's catalog (the **only** file a daily automation round needs to overwrite; every item carries `photo` + `photo_credit`)
- `images/` — 120 local 600×600 WebP editorial photos (`dfp-{asin}.webp`, 60 K-Beauty + 60 global), `photos.json` (ASIN → photo map + category fallbacks used by `build_products.py`) and `CREDITS.json` (Unsplash photo pages / photographers). **Photo rule (v6.2, 2026-12-27): bright, fresh white / pastel pink / ivory / gold studio still-life photos only — no dark backgrounds, no face close-ups, no cracked masks or skin-trouble / pore close-ups, nothing unpleasant; every new photo is checked on a contact sheet before it ships.**
- `og-image.png` — 1200×630 social card (regenerate with `scripts/make_og.py`)
- `favicon.svg`, `robots.txt`, `sitemap.xml`, `.nojekyll`

> **Pages source:** this repo's GitHub Pages site is served from the **`gh-pages`** branch
> (root). `scripts/publish.sh` pushes the same commit to both `main` and `gh-pages`, so any
> daily update made through the script is live ~1 minute later. If you push manually, push
> both branches: `git push origin HEAD:main && git push -f origin HEAD:gh-pages`.

## Compliance rules baked in

- Every affiliate link: `https://www.amazon.com/dp/{ASIN}?tag=dailyfindspicks-20`
  (`target="_blank" rel="nofollow sponsored noopener"`)
- **No fixed prices on the page.** `products.json` contains no `price*` fields at all; every card
  says **"Check price on Amazon →"** and sends the shopper to Amazon for today's price.
- Disclosure shown in the hero and in the footer:
  `As an Amazon Associate I earn from qualifying purchases.`
- **No Amazon product photos, images or screenshots are used, and no Amazon image URL is hotlinked.**
  Amazon's Associates Program IP License only permits product images obtained through the **Creators API**
  (the PA-API successor), and Amazon removed SiteStripe's Image options in Dec 2023. Creators API access
  needs an approved Associates account with 10 qualifying sales in the trailing 30 days; until then every
  card uses a **representative editorial photo from Unsplash** (Unsplash License — free for commercial use,
  no attribution required), downloaded, resized to 600×600 WebP and served locally from `images/` (no
  external hotlinks, `loading="lazy"` below the fold). The footer states plainly that these are
  representative lifestyle photos, not official product photographs, and that official product images
  sync via the Amazon Creators API once eligible. `images/photos.json` maps ASIN → photo; a brand-new
  ASIN falls back to an unused photo from the same category (inline SVG studio illustration if none left).
  No Amazon logo or brand mark is used — only the plain-text factual name "Amazon" (e.g. "Check price on Amazon").
- `tag=formdwire-20` and the Books category are rejected by the build validation.

## Daily automation (08:30 / 12:30 / 17:30 / 22:30 KST)

From the workspace root after a fresh catalog JSON (`downloads/amazon-bestsellers-YYYY-MM-DD.json`) exists:

```bash
# 1) rebuild products.json from the new snapshot (validates tag count, zero price keys, zero formdwire-20)
python3 daily-finds-picks/scripts/build_products.py downloads/amazon-bestsellers-YYYY-MM-DD.json --write

# 2) commit + push (also updates sitemap lastmod, OG card date)
bash daily-finds-picks/scripts/publish.sh "Daily update: YYYY-MM-DD snapshot"

# 3) verify live
curl -sI https://csmin0718.github.io/daily-finds-picks/ | head -1
curl -s  https://csmin0718.github.io/daily-finds-picks/products.json | python3 -c "import sys,json;d=json.load(sys.stdin);print(d['count'], sum('tag=dailyfindspicks-20' in i['affiliate_url'] for i in d['items']))"
```

`build_products.py` exits non-zero (and `publish.sh` stops) if any guard fails, so a bad snapshot can
never be pushed. `build_products.py` also re-attaches the local `photo` field on every rebuild
(`images/photos.json` → by ASIN, then unused same-category photo fallback), so photos survive daily
snapshot swaps without any extra step. To refresh photos only: `python3 scripts/build_products.py --photos-only --write`.

## Local preview

```bash
cd daily-finds-picks && python3 -m http.server 8731   # http://127.0.0.1:8731/
```
