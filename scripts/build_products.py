#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build products.json for https://csmin0718.github.io/daily-finds-picks/.

v7 (2026-12-27): the hub is now 100% WOMEN'S BEAUTY — Korean K-Beauty skincare &
makeup, women's beauty tools & devices, and luxury beauty. Every non-beauty item
(kitchen, automotive, office, home, electronics, sports, clothing) and every men's
grooming / shaving item was removed, and validate() now refuses to build if any of
them ever comes back.

Usage:
    python3 scripts/build_products.py ../../downloads/amazon-bestsellers-YYYY-MM-DD.json [--write]

Guarantees enforced here (the script exits non-zero if any check fails):
  * every category is on the women's-beauty whitelist (K-Beauty / Beauty Tools &
    Devices / Luxury Beauty) — any other category name aborts the build
  * no men's / grooming / non-beauty keywords in any title, brand or copy
  * every affiliate_url is rebuilt as https://www.amazon.com/dp/{ASIN}?tag=dailyfindspicks-20
  * ALL price fields are stripped — the page never shows a fixed price
  * K-Beauty share of the catalog is 55-66% and the K-Beauty tab comes first
  * cosmetics-first order (v7): the first 8 slots (4 mobile / 8 desktop cards) are the
    strongest K-Beauty bestsellers, the rest alternates K-Beauty -> Beauty Tools &
    Devices -> Luxury Beauty so every card is women's beauty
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
HERO = pathlib.Path(__file__).resolve().parent.parent
OUT = HERO / "products.json"
PHOTO_MAP = HERO / "images" / "photos.json"

# --- women's beauty categories only (v7) ---------------------------------------------
K_BEAUTY = "K-Beauty"
BEAUTY_TOOLS = "Beauty Tools & Devices"
LUXURY_BEAUTY = "Luxury Beauty"
ALLOWED_CATEGORIES = (K_BEAUTY, BEAUTY_TOOLS, LUXURY_BEAUTY)
BEAUTY_CATEGORIES = ALLOWED_CATEGORIES  # every card on the site is women's beauty
K_BEAUTY_SHARE_RANGE = (0.55, 0.66)  # Korean bestsellers stay the majority of the shop
COUNT_RANGE = (100, 120)

# Categories that were removed in v7 — any of these in a snapshot is an error.
BANNED_CATEGORY_WORDS = (
    "kitchen", "automotive", "clothing", "shoes", "jewelry", "office", "home", "electronics",
    "sports", "outdoors", "computers", "health", "household", "new releases", "books",
    "grocery", "toys", "tools & home",
)
# Men's grooming / shaving and non-beauty words that must never appear in the catalog copy.
BANNED_ITEM_PATTERNS = re.compile(
    r"(\bmen's\b|\bmens\b|\bmale\b|\bfor men\b|\bbeard\b|\bmustache\b|\bmoustache\b|\bgroom(?:ing)?\b|"
    r"\bshaver\b|\belectric shaver\b|\bhair clipper\b|\bautomotive\b|\bkitchen\b|\bprinter paper\b|"
    r"\boffice products\b|\belectronics\b|\bclothing\b|\bsports & outdoors\b|\bhome & kitchen\b|"
    r"\bpower bank\b|\bearbuds\b|\blaptop\b|\btumbler\b|\bmattress\b|\bcopy paper\b|\bsheet set\b)",
    re.IGNORECASE,
)

COMMISSION_RATES = {
    K_BEAUTY: 0.03,       # Beauty & Personal Care standard rate
    BEAUTY_TOOLS: 0.03,   # Beauty & Personal Care standard rate
    LUXURY_BEAUTY: 0.10,
}
HERO_SLOTS = 8        # desktop: 4 columns x 2 rows; mobile (390px, 2 cols): first 4 = 2 rows
HERO_MOBILE_SLOTS = 4  # first row on a 390px phone — K-Beauty bestsellers only


def hero_score(item: dict, src_item: dict) -> float:
    """Commission-weighted best-seller strength used for the All-items order."""
    rate = COMMISSION_RATES.get(item["category"], 0.03)
    rank = max(1, int(item["rank"]))
    reviews = item.get("reviews") or 0
    rating = item.get("rating") or 4.5
    strength = (0.5 / math.sqrt(rank)) + math.log10(reviews + 10) / 5.0
    score = rate * strength * (rating / 4.5)
    if item.get("first_post_top5"):
        score *= 1.03  # today's featured Top 5 stay in the shop window
    if item.get("new_today"):
        score *= 1.35  # v8 (2026-12-31): today's newly added Amazon bestsellers lead the hero row
    return score


def hero_order(items: list) -> list:
    """Women's beauty order (v7), all cards beauty:

    * Slots 1-8 (4 columns x 2 rows on desktop; the first 4 fill the first row on a
      390px phone): the strongest K-Beauty bestsellers (hero_score, then rank).
    * After that the three women's beauty shelves take turns 1:1: remaining K-Beauty,
      Beauty Tools & Devices, Luxury Beauty, cycling until all are placed.
    """
    k_pool = sorted([i for i in items if i["category"] == K_BEAUTY], key=lambda i: (-i["_hero"], i["rank"]))
    t_pool = sorted([i for i in items if i["category"] == BEAUTY_TOOLS], key=lambda i: (-i["_hero"], i["rank"]))
    l_pool = sorted([i for i in items if i["category"] == LUXURY_BEAUTY], key=lambda i: (-i["_hero"], i["rank"]))
    ordered = k_pool[:HERO_SLOTS]
    rest_k = k_pool[HERO_SLOTS:]
    for n in range(max(len(rest_k), len(t_pool), len(l_pool))):
        for pool in (rest_k, t_pool, l_pool):
            if n < len(pool):
                ordered.append(pool[n])
    # anything outside the women's-beauty shelves is kept at the very end so validate()
    # can see it and fail the build (never silently dropped)
    others = sorted([i for i in items if i["category"] not in ALLOWED_CATEGORIES], key=lambda i: (-i["_hero"], i["rank"]))
    return ordered + others


def load_photo_map() -> dict:
    """ASIN -> local editorial photo map (images/photos.json)."""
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
            "new_today": bool(it.get("new_today", False)),
            "verified_product_page": bool(it.get("verified_product_page", True)),
        }
        item["_hero"] = round(hero_score(item, it), 6)
        items.append(item)

    # hero order (women's beauty shelves, K-Beauty shop window first — see hero_order)
    if all("_hero" in i for i in items):
        items = hero_order(items)
        for n, it in enumerate(items, 1):
            it["sort_rank"] = n
    for it in items:
        it.pop("_hero", None)

    # local editorial photos (images/*.webp) — assigned after hero ordering so photos follow ASINs
    attach_photos(items)

    # category tab order: K-Beauty first, then Beauty Tools & Devices, then Luxury Beauty
    cats_present = list(dict.fromkeys(i["category"] for i in items_in))
    categories = [c for c in ALLOWED_CATEGORIES if c in cats_present] + [c for c in cats_present if c not in ALLOWED_CATEGORIES]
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

    # human-readable snapshot time, e.g. "Dec 27, 2026 · 18:40 KST"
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
        "tagline": "Curated Women's K-Beauty & Beauty Tools",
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


def item_copy_fields(i: dict) -> str:
    return " ".join(str(i.get(k) or "") for k in ("short_name", "brand", "highlight_en", "best_for", "rank_label", "source_category"))


def validate(out: dict) -> list:
    text = json.dumps(out, ensure_ascii=False)
    errs = []
    n = len(out["items"])
    if n == 0:
        errs.append("no items")
    if out["count"] != n:
        errs.append(f"count mismatch {out['count']} != {n}")
    lo_n, hi_n = COUNT_RANGE
    if not (lo_n <= n <= hi_n):
        errs.append(f"catalog size {n} outside {lo_n}-{hi_n}")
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
    if any(not i.get("verified_product_page") for i in out["items"]):
        errs.append("unverified product present")
    missing_photo = [i["asin"] for i in out["items"] if not i.get("photo") or not (HERO / i["photo"]).is_file()]
    if missing_photo:
        errs.append(f"photo missing on disk: {missing_photo[:5]}")
    ranks = sorted(i.get("sort_rank") for i in out["items"])
    if ranks != list(range(1, n + 1)):
        errs.append("sort_rank is not a 1..N sequence")

    # --- v7: 100% women's beauty — category whitelist --------------------------------
    cats_in_items = sorted(set(i["category"] for i in out["items"]))
    bad_cats = [c for c in cats_in_items if c not in ALLOWED_CATEGORIES]
    if bad_cats:
        errs.append(f"non-beauty category present (must be women's beauty only): {bad_cats}")
    for c in out["categories"]:
        low = c.lower()
        if c not in ALLOWED_CATEGORIES:
            errs.append(f"tab not on women's-beauty whitelist: {c}")
        if any(w in low for w in BANNED_CATEGORY_WORDS):
            errs.append(f"banned category word in tab: {c}")
    if out["categories"] and out["categories"][0] != K_BEAUTY:
        errs.append("K-Beauty tab must be first")
    for req in (K_BEAUTY, BEAUTY_TOOLS, LUXURY_BEAUTY):
        if out["categories"].count(req) != 1:
            errs.append(f"required women's beauty tab missing/duplicated: {req}")
    for c in out["categories"]:
        if out["counts_by_category"].get(c, 0) <= 0:
            errs.append(f"empty category tab: {c}")
    # banned men's grooming / non-beauty words anywhere in the catalog copy
    for i in out["items"]:
        m = BANNED_ITEM_PATTERNS.search(item_copy_fields(i))
        if m:
            errs.append(f"banned keyword '{m.group(0)}' in item {i['asin']} ({i['short_name']})")

    # --- K-Beauty majority rule + data completeness ----------------------------------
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
    if out["counts_by_category"].get(K_BEAUTY) != len(kb):
        errs.append("counts_by_category[K-Beauty] != kbeauty_count")
    no_brand = [i["asin"] for i in out["items"] if not i.get("brand")]
    if no_brand:
        errs.append(f"brand missing: {no_brand[:5]}")
    no_best = [i["asin"] for i in out["items"] if not i.get("best_for")]
    if no_best:
        errs.append(f"best_for missing: {no_best[:5]}")

    # --- cosmetics-first / K-Beauty shop window rule (v7) -----------------------------
    ranked = sorted(out["items"], key=lambda i: i.get("sort_rank") or 0)
    first8 = ranked[:HERO_SLOTS]
    if len(first8) >= HERO_SLOTS and not all(i["category"] == K_BEAUTY for i in first8):
        errs.append(f"hero slots not all K-Beauty: {[(i['sort_rank'], i['category']) for i in first8]}")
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
    print(f"K-Beauty={out['kbeauty_count']}/{out['count']} ({out['kbeauty_share']*100:.1f}%) · hero8={[(i['category'], i['brand']) for i in ranked[:8]]}")
    print(f"tag={ASSOCIATE_TAG} on {out['count']}/{out['count']} links · price keys: 0 · banned tags: 0 · non-beauty: 0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
