# Daily Finds Picks

**Live site:** https://csmin0718.github.io/daily-finds-picks/

A 100% English, mobile-first shopping hub for **women's beauty** that curates the **Amazon Best Sellers**
into a bright boutique-style shop grid. **v7 rule (2026-12-27): 100% women's beauty only** — every
non-beauty category (kitchen, automotive, clothing, office, home, electronics, sports) and every men's
grooming / shaving item was removed. Today's catalog (2026-12-31 full refresh: 34 new Amazon bestsellers
added, 18 stale picks replaced) is **120 verified picks in three women's-beauty tabs**: `K-Beauty` (68 Korean
skincare & makeup bestsellers — first tab, top of the grid), `Beauty Tools & Devices` (38 women's tools &
devices — hair dryers & thermal brushes, dermaplane razors, makeup brushes & sponges, satin bonnets, LED
devices, gua sha & rollers, nail & foot care, lighted vanity mirror) and `Luxury Beauty` (14). K-Beauty is
56.7% of the catalog. In the "All" grid the first 8 slots (4 mobile /
8 desktop cards) are the strongest K-Beauty bestsellers, then the three women's-beauty shelves take
turns 1:1. `build_products.py` refuses to build if any non-beauty category or men's / grooming keyword
appears, if K-Beauty drops outside 55–66%, or if the K-Beauty-first tab order breaks. Static site
(GitHub Pages), no build step, no backend.

- `index.html` — the whole page (HTML + CSS + vanilla JS; cards render `photo` from `products.json`, with the original SVG illustrations kept as a no-photo fallback; loads `products.json` at runtime)
- `products.json` — today's catalog (the **only** file a daily automation round needs to overwrite; every item carries `photo` + `photo_credit`)
- `images/` — 120 local 600×600 WebP editorial photos (`dfp-{asin}.webp`, 68 K-Beauty + 38 Beauty Tools & Devices + 14 Luxury Beauty), `photos.json` (ASIN → photo map + category fallbacks used by `build_products.py`) and `CREDITS.json` (Unsplash photo pages / photographers). **Photo rule (v6.2, 2026-12-27): bright, fresh white / pastel pink / ivory / gold studio still-life photos only — no dark backgrounds, no face close-ups, no cracked masks or skin-trouble / pore close-ups, nothing unpleasant; every new photo is checked on a contact sheet before it ships.**
- `og-image.png` — 1200×630 social card (regenerate with `scripts/make_og.py`)
- **v7 CTA colour:** every `Check price on Amazon →` button uses Oriental Blue (`#1E557B → #143F5E`, hover `#12364F`, white text); the pastel-purple header (`e0090fa`) is unchanged.
- **v7.1 editorial card overlay (2026-12-27):** every card photo carries a luxury serif **editorial band** at the top (`K-Beauty Edit` · `Beauty Tools Edit` · `Luxury Beauty Edit`, plus the brand in small caps) and an **Editor’s Score** pill at bottom-left — 10 stars, `9.0` or `9.5`, always labelled `EDITOR’S SCORE` (curated editorial ranking from bestseller demand / category rank; never presented as an Amazon customer rating). The legend under the grid heading and the footer both state: *Scores reflect curated editorial ranking based on bestseller demand, not verified customer review averages.* The Amazon rating row below each product name stays the snapshot customer rating.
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
- **v7 women's-beauty whitelist (2026-12-27):** only `K-Beauty`, `Beauty Tools & Devices` and `Luxury Beauty` are allowed categories; `validate()` fails the build on any other category name, on any men's / grooming / non-beauty keyword (`men's`, `beard`, `shaver`, `kitchen`, `automotive`, `electronics`, …), on a K-Beauty share outside 55–66%, or when the first 8 / first 4 hero slots are not all K-Beauty.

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
