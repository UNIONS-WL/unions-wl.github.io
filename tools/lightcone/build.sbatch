#!/bin/bash
#SBATCH --account=rrg-kyi_cpu
#SBATCH --cpus-per-task=4
#SBATCH --mem=8G
#SBATCH --time=0:30:00
#SBATCH --job-name=unions-site
#SBATCH --output=/project/rrg-kyi/cdaley/unions/analyses/unions-site/logs/build-%j.log
#
# Rebuild the Lightcone pages of https://unions-wl.github.io from the develop
# branches of ShapePipe and sp_validation, check them headlessly, and publish.
#
#   sbatch tools/lightcone/build.sbatch            # build, check, commit, push
#   PUSH=0 sbatch tools/lightcone/build.sbatch     # build and check only
#
#   /shapepipe/studio/                Lightcone Studio of CosmoStat/shapepipe
#   /sp_validation/studio/            Lightcone Studio of CosmoStat/sp_validation
#                                     (top-level spec, catalogue paper, 3x2pt,
#                                     ShapePipe at its pinned commit)
#   /sp_validation/catalog/report/    MyST + MySTRA Report of the catalogue paper
#
# Studio and the Report read results where lc writes them
# (<analysis>/results/<universe>/, records in .astra/), so both show whatever
# the sp_validation checkout they are built from has materialised: SPV, by
# default the lc checkout when it exists, else a clean develop checkout.
# Compute nodes on Fir reach GitHub, npm and doi.org, so all of it runs here.
set -euo pipefail

W=${W:-/project/rrg-kyi/cdaley/unions/analyses/unions-site}
SITE=${SITE:-/project/rrg-kyi/cdaley/unions/code/unions-wl.github.io}
STUDIO_BRANCH=${STUDIO_BRANCH:-daley/cail-astra01}
LC=/project/rrg-kyi/cdaley/unions/analyses/sp_validation-lc
SPV=${SPV:-$([ -f "$LC/astra.yaml" ] && echo "$LC" || echo "$W/src/sp_validation")}
SP=${SP:-$W/src/shapepipe}
PUSH=${PUSH:-1}
OUT=$W/out
SHOTS=${SHOTS:-/scratch/cdaley/unions-site/shots}
export PATH=$W/tools/node_modules/.bin:$PATH GOMAXPROCS=2
export PLAYWRIGHT_CORE=$W/tools/node_modules/playwright-core/index.mjs

# Sources, as detached worktrees in $W/src: Studio (LightconeResearch/ui-prototype,
# STUDIO_BRANCH) and the develop branch of each repository. The lc checkout is
# left at whatever commit its results were made from.
[ "$PUSH" = 1 ] && git -C "$SITE" pull -q --ff-only
STUDIO=$W/src/studio
git -C "$STUDIO" fetch -q origin && git -C "$STUDIO" checkout -q --detach "origin/$STUDIO_BRANCH"
(cd "$STUDIO" && npm install --no-audit --no-fund --loglevel=error)
for repo in "$SP" "$W/src/sp_validation"; do
  git -C "$repo" fetch -q origin && git -C "$repo" checkout -q --detach origin/develop
done
echo "studio $(git -C "$STUDIO" rev-parse --short HEAD); shapepipe $(git -C "$SP" rev-parse --short HEAD); sp_validation $(git -C "$SPV" rev-parse --short HEAD) from $SPV"

rm -rf "$OUT"; mkdir -p "$OUT"
python3 "$SITE/tools/lightcone/universes.py" "$SITE/index.html" \
  "sp_validation=$SPV/astra.yaml" "ShapePipe=$SP/astra.yaml"

# Studio: its own static export, never a reimplementation.
(cd "$STUDIO" && node scripts/export-static.mjs "$SP" "$OUT/shapepipe/studio" --max-file-mb 50)
(cd "$STUDIO" && node scripts/export-static.mjs "$SPV" "$OUT/sp_validation/studio" --max-file-mb 50)

# Report: MyST + MySTRA, built beside the paper's astra.yaml.
paper=$SPV/papers/tomographic/catalog
rm -rf "$paper/_build"
(cd "$paper" && BASE_URL=/sp_validation/catalog/report myst build --html)
mkdir -p "$OUT/sp_validation/catalog"
cp -r "$paper/_build/html" "$OUT/sp_validation/catalog/report"
rm -rf "$paper/_build"
# Remix under a subpath: read the URL from the page, or hydration reloads forever.
find "$OUT/sp_validation/catalog/report" -name '*.html' -exec \
  sed -i 's|window.__remixContext = {"url":"/index"|window.__remixContext = {"url":window.location.pathname|' {} +

# Unlisted: every page says noindex, inserted just before </head> (at the start
# of <head> it breaks React hydration in the Report).
find "$OUT" -name '*.html' -print0 | while IFS= read -r -d '' f; do
  grep -q 'name="robots"' "$f" || sed -i 's|</head>|<meta name="robots" content="noindex, nofollow"/></head>|' "$f"
done

# Check: every page answers and carries noindex; Studio's views and the Report render.
rm -rf "$SHOTS"; mkdir -p "$SHOTS"
cp -r "$SITE/index.html" "$SITE/logo.png" "$SITE/robots.txt" "$OUT/"
port=$((20000 + RANDOM % 20000))
python3 -m http.server "$port" --bind 127.0.0.1 --directory "$OUT" >/dev/null 2>&1 &
server=$!
trap 'kill $server' EXIT
sleep 2
node "$SITE/tools/lightcone/check.mjs" "http://127.0.0.1:$port" "$SHOTS"

[ "$PUSH" = 1 ] || exit 0
for d in shapepipe/studio sp_validation/studio sp_validation/catalog/report; do
  rm -rf "${SITE:?}/$d"; mkdir -p "$(dirname "$SITE/$d")"
  cp -r --no-preserve=ownership "$OUT/$d" "$SITE/$d"
done
git -C "$SITE" add index.html shapepipe/studio sp_validation
git -C "$SITE" commit -q -m "Lightcone pages from shapepipe $(git -C "$SP" rev-parse --short HEAD), sp_validation $(git -C "$SPV" rev-parse --short HEAD)" || exit 0
git -C "$SITE" push -q origin master
git -C "$SITE" log --oneline -1
