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
  * cosmetics always come first (v6.1): every K-Beauty / Luxury Beauty item ranks above every
    non-beauty item in the "All" view, and the first 1-2 rows (4 mobile / 8 desktop cards) are
    K-Beauty bestsellers (see hero_order())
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
PHOTO_MAP = HERO / "images" / "photos.json"

# --- hero ordering: cosmetics at the very top, always (v6.1) ------------------------
# User rule (2026-12-27): "화장품 최상단에 무조건 위치시켜 / 앞으로 계속". Every daily
# rebuild, whatever order a new snapshot arrives in, the "All" view must open with the
# whole beauty block (K-Beauty + Luxury Beauty, 68 of today's 120 items) before the first
# non-beauty item, and the first 1-2 rows (4 cards on a 390px phone, 8 cards on a
# 4-column desktop) are the strongest K-Beauty bestsellers. Inside the beauty block the
# remaining K-Beauty bestsellers and the Luxury Beauty top sellers alternate 1:1.
K_BEAUTY = "K-Beauty"  # K-beauty share rule: 48-52% of the catalog (see validate())
LUXURY_BEAUTY = "Luxury Beauty"
BEAUTY_CATEGORIES = (K_BEAUTY, LUXURY_BEAUTY)  # cosmetics: always ranked above every other category
K_BEAUTY_SHARE_RANGE = (0.48, 0.52)
COMMISSION_RATES = {
    "K-Beauty": 0.03,  # Beauty & Personal Care standard rate (Korean skincare)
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
HERO_ROTATION = ("Kitchen & Dining", "Automotive")  # non-beauty lead-ins: 4.5% / 4.5%
HERO_SLOTS = 8  # desktop: 4 columns x 2 rows; mobile (390px, 2 cols): first 4 = 2 rows
HERO_MOBILE_SLOTS = 4  # first row on a 390px phone — K-Beauty bestsellers only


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
    """Cosmetics-first order: the whole beauty block, then everything else.

    * Slots 1-HERO_SLOTS (8 = 4 columns x 2 rows on desktop; the first 4 fill the first
      row on a 390px phone): the strongest K-Beauty bestsellers (hero_score, then rank).
    * Rest of the beauty block: the remaining K-Beauty bestsellers and the Luxury Beauty
      top sellers alternate 1:1 (Luxury Beauty first — it is the highest-commission
      beauty category, 10%), then any K-Beauty left over. Still 100% cosmetics.
    * Only after every K-Beauty / Luxury Beauty item: the non-beauty items, led by the
      strongest item of each HERO_ROTATION high-commission category (Kitchen & Dining
      -> Automotive), then the rest by hero_score.
    Nothing non-beauty can rank above a beauty item, whatever the snapshot order.
    """
    beauty = [i for i in items if i["category"] in BEAUTY_CATEGORIES]
    k_pool = sorted([i for i in beauty if i["category"] == K_BEAUTY], key=lambda i: (-i["_hero"], i["rank"]))
    lux_pool = sorted([i for i in beauty if i["category"] != K_BEAUTY], key=lambda i: (-i["_hero"], i["rank"]))

    # 1) K-Beauty shop window, 2) rest of the beauty block (Luxury Beauty <-> K-Beauty)
    ordered = k_pool[:HERO_SLOTS]
    rest_k = k_pool[HERO_SLOTS:]
    for n in range(max(len(rest_k), len(lux_pool))):
        if n < len(lux_pool):
            ordered.append(lux_pool[n])
        if n < len(rest_k):
            ordered.append(rest_k[n])

    # 3) non-beauty remainder only after the beauty block is exhausted
    g_items = [i for i in items if i["category"] not in BEAUTY_CATEGORIES]
    g_pool, used = [], set()
    for cat in HERO_ROTATION:
        pool = sorted([i for i in g_items if i["category"] == cat], key=lambda i: (-i["_hero"], i["rank"]))
        if pool:
            g_pool.append(pool[0])
            used.add(pool[0]["asin"])
    g_pool += sorted([i for i in g_items if i["asin"] not in used], key=lambda i: (-i["_hero"], i["rank"]))
    ordered += g_pool
    return ordered


def load_photo_map() -> dict:
    """ASIN -> local editorial photo map (images/photos.json, generated by the photo pipeline)."""
    if not PHOTO_MAP.exists():
        return {"by_asin": {}, "by_category": {}}
    try:
        return json.loads(PHOTO_MAP.read_text(encoding="utf-8"))
    except Exception:
        return {"by_asin": {}, "by_category": {}}


def attach_photos(items: list) -> None:
    """Give every item a local 600px editorial photo (images/*.webp).

    Curated ASINs use their own photo (photos.json -> by_asin). A brand-new ASIN
    not yet in the map borrows an unused photo from its category (then any
    category) so two neighbouring cards never show the same picture.
    """
    for it in items:
        it.pop("photo", None)
        it.pop("photo_credit", None)
    pm = load_photo_map()
    by_asin = pm.get("by_asin") or {}
    by_cat = pm.get("by_category") or {}
    rec_by_file = {rec["file"]: rec for rec in by_asin.values() if isinstance(rec, dict) and rec.get("file")}
    used = {by_asin[i["asin"]]["file"] for i in items if i["asin"] in by_asin}
    for it in items:
        rec = by_asin.get(it["asin"])
        pick = rec["file"] if isinstance(rec, dict) and rec.get("file") else None
        if not pick:
            pool = [f for f in (by_cat.get(it["category"]) or []) if isinstance(f, str) and f not in used]
            if not pool:
                pool = [f for files in by_cat.values() for f in files if isinstance(f, str) and f not in used]
            if pool:
                pick = pool[0]
        if not pick:
            continue
        used.add(pick)
        it["photo"] = "images/" + pick
        page = (rec_by_file.get(pick) or {}).get("page")
        if page:
            it["photo_credit"] = page


def build(src: dict) -> dict:
    items_in = src.get("items") or []
    items = []
    for it in items_in:
        asin = str(it["asin"]).strip().upper()
        item = {
            "id": it.get("id"),
            "category": it["category"],
            "source_category": it.get("source_category") or it["category"],
            "is_kbeauty": bool(it.get("is_kbeauty", False)),
            "brand": it.get("brand") or "",
            "rank": it["rank"],
            "rank_label": it.get("rank_label") or f"#{it['rank']} in {it['category']}",
            "asin": asin,
            "short_name": it["short_name"],
            "affiliate_url": f"https://www.amazon.com/dp/{asin}?tag={ASSOCIATE_TAG}",
            "rating": it.get("rating"),
            "reviews": it.get("reviews"),
            "highlight_en": it.get("highlight_en", ""),
            "best_for": it.get("best_for") or "",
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

    # local editorial photos (images/*.webp) — assigned after hero ordering so photos follow ASINs
    attach_photos(items)

    # keep the catalog's category order (K-Beauty tab first, then commission-first) for the filter tabs
    categories = list(dict.fromkeys(i["category"] for i in items_in))
    if K_BEAUTY in categories:
        categories = [K_BEAUTY] + [c for c in categories if c != K_BEAUTY]
    counts = {c: sum(1 for i in items if i["category"] == c) for c in categories}
    k_count = sum(1 for i in items if i.get("is_kbeauty"))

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
        "kbeauty_count": k_count,
        "kbeauty_share": round(k_count / len(items), 4) if items else 0.0,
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
    missing_photo = [i["asin"] for i in out["items"] if i.get("photo") and not (HERO / i["photo"]).is_file()]
    if missing_photo:
        errs.append(f"photo file missing on disk: {missing_photo[:5]}")
    ranks = sorted(i.get("sort_rank") for i in out["items"])
    if ranks != list(range(1, n + 1)):
        errs.append("sort_rank is not a 1..N sequence")
    # --- K-Beauty 50% rule + data completeness ------------------------------------
    if any("is_kbeauty" not in i for i in out["items"]):
        errs.append("is_kbeauty missing on some items")
    kb = [i for i in out["items"] if i.get("is_kbeauty")]
    for i in out["items"]:
        if bool(i.get("is_kbeauty")) != (i["category"] == K_BEAUTY):
            errs.append(f"is_kbeauty/category mismatch: {i['asin']}")
    share = len(kb) / n if n else 0
    lo, hi = K_BEAUTY_SHARE_RANGE
    if not (lo <= share <= hi):
        errs.append(f"K-Beauty share {share:.3f} outside {lo}-{hi}")
    if K_BEAUTY not in out["categories"]:
        errs.append("K-Beauty tab missing from categories")
    elif out["categories"][0] != K_BEAUTY:
        errs.append("K-Beauty tab must be first")
    if out["counts_by_category"].get(K_BEAUTY) != len(kb):
        errs.append("counts_by_category[K-Beauty] != kbeauty_count")
    no_brand = [i["asin"] for i in out["items"] if not i.get("brand")]
    if no_brand:
        errs.append(f"brand missing: {no_brand[:5]}")
    no_best = [i["asin"] for i in out["items"] if not i.get("best_for")]
    if no_best:
        errs.append(f"best_for missing: {no_best[:5]}")
    # --- cosmetics-first rule (v6.1): every K-Beauty / Luxury Beauty item ranks above
    # every non-beauty item, and the first 1-2 rows are K-Beauty bestsellers ----------
    ranked = sorted(out["items"], key=lambda i: i.get("sort_rank") or 0)
    is_beauty = [i["category"] in BEAUTY_CATEGORIES for i in ranked]
    n_beauty = sum(is_beauty)
    if any(not b for b in is_beauty[:n_beauty]) or any(is_beauty[n_beauty:]):
        first_non_beauty = next((n + 1 for n, b in enumerate(is_beauty) if not b), None)
        beauty_after = [i["sort_rank"] for i, b in zip(ranked, is_beauty) if b and i["sort_rank"] > (first_non_beauty or 0)]
        errs.append(f"non-beauty item ranked above beauty: first non-beauty at #{first_non_beauty}, beauty after it: {beauty_after[:5]}")
    hero = ranked[:HERO_SLOTS]
    if len(hero) >= HERO_SLOTS and not all(i["category"] in BEAUTY_CATEGORIES for i in hero):
        errs.append(f"hero slots not all cosmetics: {[(i['sort_rank'], i['category']) for i in hero]}")
    first_row = ranked[:HERO_MOBILE_SLOTS]
    if len(first_row) >= HERO_MOBILE_SLOTS and not all(i["category"] == K_BEAUTY for i in first_row):
        errs.append(f"first mobile row not all K-Beauty: {[(i['sort_rank'], i['category']) for i in first_row]}")
    return errs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("source", nargs="?", help="path to amazon-bestsellers-YYYY-MM-DD.json")
    ap.add_argument("--write", action="store_true", help="write products.json next to index.html")
    ap.add_argument("--photos-only", action="store_true", help="re-attach photos to the existing products.json (no catalog rebuild)")
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()

    if args.photos_only:
        out = json.loads(pathlib.Path(args.out).read_text(encoding="utf-8"))
        attach_photos(out["items"])
    else:
        if not args.source:
            ap.error("source catalog JSON is required (or use --photos-only)")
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
    ranked = sorted(out['items'], key=lambda x: x['sort_rank'])
    beauty_n = sum(1 for i in ranked if i['category'] in BEAUTY_CATEGORIES)
    print(f"K-Beauty={out['kbeauty_count']}/{out['count']} ({out['kbeauty_share']*100:.1f}%) · beauty block=1-{beauty_n} (K-Beauty+Luxury Beauty) · hero8={[(i['category'], i['brand']) for i in ranked[:8]]}")
    print(f"tag={ASSOCIATE_TAG} on {out['count']}/{out['count']} links · price keys: 0 · banned tags: 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
