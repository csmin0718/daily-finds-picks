#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build products.json for https://csmin0718.github.io/daily-finds-picks/ from a catalog snapshot.

Usage:
    python3 scripts/build_products.py ../../downloads/amazon-bestsellers-2026-12-27.json [--write]

Every daily automation round (08:30 / 12:30 / 17:30 / 22:30 KST) only needs to:
    1. save the freshly collected catalog JSON from the Amazon affiliate automation
    2. run this script with --write (rewrites products.json next to index.html)
    3. git add / commit / push  (or run scripts/publish.sh)

Guarantees enforced here (the script exits non-zero if any check fails):
  * every affiliate_url is rebuilt as https://www.amazon.com/dp/{ASIN}?tag=dailyfindspicks-20
  * ALL price fields (price_shown_usd, price_note) are stripped — the page never shows a
    fixed price (Amazon Associates policy: refer shoppers to Amazon for current price)
  * no other tracking id (formdwire-20 etc.) and no Books category may appear
"""
import argparse
import datetime as dt
import json
import math
import pathlib
import re
import sys

ASSOCIATE_TAG = "dailyfindspicks-20"
BANNED_TAGS = ("formdwire-20",)
BANNED_CATEGORIES = ("Books",)
HERO = pathlib.Path(__file__).resolve().parent.parent
OUT = HERO / "products.json"

# --- hero ordering: best-selling + high-commission items always first -------------
# The first 1-2 rows of the hub (4 cards on a 390px phone, 8 cards on a 4-column
# desktop) must ALWAYS show the top best sellers of the highest-commission
# categories, whatever order a new daily snapshot arrives in.
COMMISSION_RATES = {
    "Luxury Beauty": 0.10,
    "Kitchen & Dining": 0.045,
    "Automotive": 0.045,
    "Clothing, Shoes & Jewelry": 0.04,
    "Office Products": 0.04,
    "Home & Kitchen": 0.03,
    "Sports & Outdoors": 0.03,
    "Electronics": 0.03,
    "New Releases": 0.03,  # mixed list - refined per source_category below
    "Computers & Accessories": 0.025,
    "Health & Household": 0.01,
}
NEW_RELEASE_SOURCE_RATES = {
    "Kitchen & Dining": 0.045,
    "Automotive": 0.045,
    "Clothing, Shoes & Jewelry": 0.04,
    "Home & Kitchen": 0.03,
    "Beauty & Personal Care": 0.03,
}
HERO_ROTATION = ("Luxury Beauty", "Kitchen & Dining", "Automotive")  # 10% / 4.5% / 4.5%
HERO_SLOTS = 8  # desktop: 4 columns x 2 rows; mobile (390px, 2 cols): first 4 = 2 rows


def hero_score(item: dict, src_item: dict) -> float:
    """Commission-weighted best-seller strength used for the All-items order."""
    cat = item["category"]
    if cat == "New Releases":
        rate = NEW_RELEASE_SOURCE_RATES.get(src_item.get("source_category"), 0.03)
        damp = 0.6  # brand-new items have no sales track record yet
    else:
        rate = COMMISSION_RATES.get(cat, 0.03)
        damp = 1.0
    rank = max(1, int(item["rank"]))
    reviews = item.get("reviews") or 0
    rating = item.get("rating") or 4.5
    strength = (0.5 / math.sqrt(rank)) + math.log10(reviews + 10) / 5.0
    score = rate * strength * (rating / 4.5) * damp
    if item.get("first_post_top5"):
        score *= 1.03  # today's featured Top 5 stay in the shop window
    return score


def hero_order(items: list) -> list:
    """Order items: first HERO_SLOTS rotate across the 3 top-commission
    best-seller lists (Luxury Beauty -> Kitchen & Dining -> Automotive), each
    time taking its strongest remaining item; the rest follow by hero_score."""
    pools = {}
    for cat in HERO_ROTATION:
        pool = [i for i in items if i["category"] == cat]
        pool.sort(key=lambda i: (-i["_hero"], i["rank"]))
        pools[cat] = pool
    used, ordered = set(), []
    cursor = {c: 0 for c in HERO_ROTATION}
    turn = 0
    while len(ordered) < min(HERO_SLOTS, len(items)):
        cat = HERO_ROTATION[turn % len(HERO_ROTATION)]
        turn += 1
        while cursor[cat] < len(pools[cat]) and pools[cat][cursor[cat]]["asin"] in used:
            cursor[cat] += 1
        if cursor[cat] < len(pools[cat]):
            it = pools[cat][cursor[cat]]
            cursor[cat] += 1
            used.add(it["asin"])
            ordered.append(it)
        if turn > 1000:
            break
    rest = [i for i in items if i["asin"] not in used]
    rest.sort(key=lambda i: (-i["_hero"], i["rank"]))
    return ordered + rest


def build(src: dict) -> dict:
    items_in = src.get("items") or []
    items = []
    for it in items_in:
        asin = str(it["asin"]).strip().upper()
        item = {
            "id": it.get("id"),
            "category": it["category"],
            "rank": it["rank"],
            "rank_label": it.get("rank_label") or f"#{it['rank']} in {it['category']}",
            "asin": asin,
            "short_name": it["short_name"],
            "affiliate_url": f"https://www.amazon.com/dp/{asin}?tag={ASSOCIATE_TAG}",
            "rating": it.get("rating"),
            "reviews": it.get("reviews"),
            "highlight_en": it.get("highlight_en", ""),
            "first_post_top5": bool(it.get("first_post_top5", False)),
            "verified_product_page": bool(it.get("verified_product_page", True)),
        }
        item["_hero"] = round(hero_score(item, it), 6)
        items.append(item)

    # hero order: best-selling / highest-commission items first (see hero_order)
    if all("_hero" in i for i in items):
        items = hero_order(items)
        for n, it in enumerate(items, 1):
            it["sort_rank"] = n
    for it in items:
        it.pop("_hero", None)

    # keep the catalog's category order (commission-first) for the filter tabs
    categories = list(dict.fromkeys(i["category"] for i in items_in))
    counts = {c: sum(1 for i in items if i["category"] == c) for c in categories}

    # roundup (featured top 5) — joined with item info by ASIN
    by_asin = {i["asin"]: i for i in items}
    roundup = []
    for r in src.get("first_post_roundup") or []:
        asin = str(r["asin"]).strip().upper()
        item = by_asin.get(asin)
        if not item:
            continue
        roundup.append({
            "n": r.get("n"),
            "asin": asin,
            "why_it_works": r.get("why_it_works", ""),
            "best_for": r.get("best_for", ""),
        })

    # human-readable snapshot time, e.g. "Dec 27, 2026 · 02:20 KST"
    captured = src.get("captured_at_kst", "") or ""
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})\s+(\d{2}):(\d{2})", captured)
    if m:
        y, mo, d, hh, mm = map(int, m.groups())
        tz = "KST"
        iso = f"{y:04d}-{mo:02d}-{d:02d}T{hh:02d}:{mm:02d}:00+09:00"
        label = dt.date(y, mo, d).strftime("%b %-d, %Y") + f" · {hh:02d}:{mm:02d} {tz}"
        short = dt.date(y, mo, d).strftime("%b %-d, %Y")
    else:
        iso, label, short = "", "", ""

    return {
        "brand": "Daily Finds Picks",
        "tagline": "24-Hour Amazon Best Sellers & Practical Everyday Finds",
        "disclosure": "As an Amazon Associate I earn from qualifying purchases.",
        "associate_tag": ASSOCIATE_TAG,
        "updated_iso": iso,
        "updated_label": label,
        "updated_short": short,
        "count": len(items),
        "categories": categories,
        "counts_by_category": counts,
        "roundup_title": src.get("first_post_roundup_title", ""),
        "roundup": roundup,
        "items": items,
    }


def has_price_key(obj) -> bool:
    if isinstance(obj, dict):
        return any("price" in str(k).lower() for k in obj) or any(has_price_key(v) for v in obj.values())
    if isinstance(obj, list):
        return any(has_price_key(v) for v in obj)
    return False


def validate(out: dict) -> list:
    text = json.dumps(out, ensure_ascii=False)
    errs = []
    n = len(out["items"])
    if n == 0:
        errs.append("no items")
    if out["count"] != n:
        errs.append(f"count mismatch {out['count']} != {n}")
    bad = [i["asin"] for i in out["items"] if i["affiliate_url"] != f"https://www.amazon.com/dp/{i['asin']}?tag={ASSOCIATE_TAG}"]
    if bad:
        errs.append(f"affiliate_url mismatch: {bad}")
    if text.count(f"tag={ASSOCIATE_TAG}") != n:
        errs.append(f"tag count {text.count('tag=' + ASSOCIATE_TAG)} != {n}")
    for t in BANNED_TAGS:
        if t in text:
            errs.append(f"banned tag present: {t}")
    if has_price_key(out):
        errs.append("price key present in products.json")
    if any(i["category"] in BANNED_CATEGORIES for i in out["items"]):
        errs.append("banned category present")
    if any(not i.get("verified_product_page") for i in out["items"]):
        errs.append("unverified product present")
    ranks = sorted(i.get("sort_rank") for i in out["items"])
    if ranks != list(range(1, n + 1)):
        errs.append("sort_rank is not a 1..N sequence")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", help="path to amazon-bestsellers-YYYY-MM-DD.json")
    ap.add_argument("--write", action="store_true", help="write products.json next to index.html")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    src = json.loads(pathlib.Path(args.source).read_text(encoding="utf-8"))
    out = build(src)
    errs = validate(out)
    if errs:
        print("VALIDATION FAILED:")
        for e in errs:
            print("  -", e)
        return 1

    payload = json.dumps(out, ensure_ascii=False, indent=1) + "\n"
    if args.write:
        pathlib.Path(args.out).write_text(payload, encoding="utf-8")
        print(f"wrote {args.out} ({len(payload):,} bytes)")
    print(f"items={out['count']} categories={out['counts_by_category']} roundup={len(out['roundup'])} updated={out['updated_label']}")
    print(f"tag={ASSOCIATE_TAG} on {out['count']}/{out['count']} links · price keys: 0 · banned tags: 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
