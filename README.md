# Daily Finds Picks

**Live site:** https://csmin0718.github.io/daily-finds-picks/

A 100% English, mobile-first shopping hub that curates the **24-Hour Amazon Best Sellers** into a bright
boutique-style shop grid of practical physical products. Static site (GitHub Pages), no build step, no backend.

- `index.html` — the whole page (HTML + CSS + vanilla JS + the original studio product illustrations; loads `products.json` at runtime)
- `products.json` — today's catalog (the **only** file a daily automation round needs to overwrite)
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
  card uses an **original studio product illustration** drawn by us in inline SVG (one per product type,
  mapped by ASIN with keyword fallbacks for new arrivals — no external image requests, no licensing risk).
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
never be pushed.

## Local preview

```bash
cd daily-finds-picks && python3 -m http.server 8731   # http://127.0.0.1:8731/
```
