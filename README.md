# Daily Finds Picks

**Live site:** https://csmin0718.github.io/daily-finds-picks/

A 100% English, mobile-first shopping hub that curates the **24-Hour Amazon Best Sellers** into a clean
list of practical physical products. Static site (GitHub Pages), no build step, no backend.

- `index.html` — the whole page (HTML + CSS + vanilla JS; loads `products.json` at runtime)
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
  says **"Check current price →"** and sends the shopper to Amazon for today's price.
- Disclosure shown in the hero badge, on featured cards' section, and in the footer:
  `As an Amazon Associate I earn from qualifying purchases.`
- No Amazon product photos or screenshots are used — typography, category icons and card UI only.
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
