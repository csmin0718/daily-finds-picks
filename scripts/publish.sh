#!/usr/bin/env bash
# Publish a new Daily Finds Picks snapshot to GitHub Pages.
# Usage: bash daily-finds-picks/scripts/publish.sh "Daily update: 2026-12-28 snapshot" [catalog.json]
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MSG="${1:-Daily update}"
CATALOG="${2:-}"

cd "$REPO_DIR"

if [[ -n "$CATALOG" ]]; then
  python3 scripts/build_products.py "$CATALOG" --write
fi

# keep sitemap lastmod, OG card date and footer snapshot in sync with products.json
IFS=$'\t' read -r ISO DATE_LABEL DATE_SHORT COUNT CATS <<<"$(python3 - <<'PY'
import json
d = json.load(open('products.json'))
print('\t'.join([
    d.get('updated_iso', '')[:10] or '2026-12-27',
    d.get('updated_label') or '',
    d.get('updated_short') or 'Jan 1, 2000',
    str(d['count']),
    str(len(d.get('categories') or [])),
]))
PY
)"

echo "snapshot: $ISO | $DATE_LABEL | count $COUNT | categories $CATS"

python3 - "$ISO" <<'PY'
import pathlib, re, sys
iso = sys.argv[1]
p = pathlib.Path('sitemap.xml')
if p.exists():
    p.write_text(re.sub(r'<lastmod>[^<]*</lastmod>', f'<lastmod>{iso}</lastmod>', p.read_text()))
PY

python3 scripts/make_og.py --updated "$DATE_SHORT" --count "$COUNT" --cats "$CATS"

git add -A
if git diff --cached --quiet; then
  echo "Nothing to commit — site already up to date."
  exit 0
fi
git commit -m "$MSG"
git push origin HEAD:main
# GitHub Pages for this repo publishes from the gh-pages branch (auto-enabled); keep both in sync
git push -f origin HEAD:gh-pages
echo "Pushed: $(git rev-parse --short HEAD)"
