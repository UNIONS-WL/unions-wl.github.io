#!/bin/bash
#SBATCH --job-name=unions-site
#SBATCH --time=01:30:00
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --output=unions-site-%j.log
# Rebuilds the UNIONS weak-lensing Lightcone site and publishes it to
# https://unions-wl.github.io/: the landing page, the static Studio of ShapePipe
# and of sp_validation, and the catalogue paper's Report. Submit from this
# checkout of UNIONS-WL/unions-wl.github.io:
#
#   sbatch --account=<account> tools/lightcone/build.sbatch
#
# SP=<shapepipe checkout> and SPV=<sp_validation checkout> override the
# default fresh clones of SP_BRANCH/SPV_BRANCH (default: develop) — e.g. an lc
# checkout once it has materialised or an edge/feature branch.
# PUSH=0 builds and checks without publishing. Sources, builds and node tools live
# beside this checkout, in $SITE (default: its parent directory).
set -euo pipefail
module load nodejs/24.22.3

PAGES=$(git -C "$SLURM_SUBMIT_DIR" rev-parse --show-toplevel)
SITE=${SITE:-$(dirname "$PAGES")}
TOOLS=$PAGES/tools/lightcone
SHOTS=${SHOTS:-/scratch/$USER/unions-site/shots}
BUILD=$SITE/build
cd "$SITE"
FAILED=

# 1. Sources: Studio's daley/cail-astra01 branch (ASTRA 0.1 on @astra-spec/sdk 0.2.0-rc2,
#    Overview curated by `tags: [overview]`) and develop of both repositories.
update() {  # <dir> <url> <branch>
  [ -d "$1" ] || git clone -q --depth 1 -b "$3" "$2" "$1"
  git -C "$1" fetch -q --depth 1 origin "$3" && git -C "$1" reset -q --hard FETCH_HEAD
}
update studio-app git@github.com:LightconeResearch/ui-prototype.git daley/cail-astra01
if [ -z "${SP:-}" ]; then
  update src/shapepipe git@github.com:CosmoStat/shapepipe.git "${SP_BRANCH:-develop}"
  SP=$SITE/src/shapepipe
fi
if [ -z "${SPV:-}" ]; then
  update src/sp_validation git@github.com:CosmoStat/sp_validation.git "${SPV_BRANCH:-develop}"
  SPV=$SITE/src/sp_validation
fi
(cd studio-app && npm ci --no-audit --no-fund --loglevel=error)
(cd "$TOOLS" && npm install --no-audit --no-fund --loglevel=error \
  && node node_modules/playwright-core/cli.js install chromium-headless-shell >/dev/null)
export PATH=$TOOLS/node_modules/.bin:$PATH

# 2. The landing page, with the universes of both specs.
python3 "$TOOLS/landing.py" "$SP" "$SPV" "$PAGES/index.html"

# 3. Each Studio, Studio's own static export.
rm -rf "$BUILD"
# A Studio whose spec does not resolve leaves the published one in place and fails the job at the end.
node studio-app/bin/lightcone-studio.mjs "$SP" --export "$BUILD/shapepipe/studio" --max-file-mb 50 \
  || FAILED="$FAILED shapepipe-studio"
node studio-app/bin/lightcone-studio.mjs "$SPV" --export "$BUILD/sp_validation/studio" ${SPV_UNIVERSE:+--universe "$SPV_UNIVERSE"} --max-file-mb 50 \
  || FAILED="$FAILED sp_validation-studio"

# 4. The catalogue paper's Report, built beside its astra.yaml; no build output stays there.
# A failed Report leaves the published one in place and fails the job at the end.
REPORT=$SPV/papers/tomographic/catalog
(cd "$REPORT" && BASE_URL=/sp_validation/catalog/report myst build --html \
  && mkdir -p "$BUILD/sp_validation/catalog" && cp -r _build/html "$BUILD/sp_validation/catalog/report") \
  || FAILED="$FAILED report"
rm -rf "$REPORT/_build"

# 4b. Interactive visual science explainers (zero-dependency stdlib HTML builder).
EXPLAINERS=$SPV/papers/tomographic/catalog/explainers/build_explainers.py
if [ -f "$EXPLAINERS" ]; then
  python3 "$EXPLAINERS" --out-dir "$BUILD/explainers" || FAILED="$FAILED explainers"
fi

# 4c. Living progress narrative (optional override; otherwise preserves committed progress.html).
if [ -n "${PROGRESS_HTML:-}" ] && [ -f "$PROGRESS_HTML" ]; then
  cp "$PROGRESS_HTML" "$PAGES/progress.html"
fi

# 5. Into the Pages checkout, with the robots meta on every page.
for d in shapepipe/studio sp_validation/studio sp_validation/catalog/report explainers; do
  if [ -d "$BUILD/$d" ]; then mkdir -p "$PAGES/$d" && rsync -a --delete "$BUILD/$d/" "$PAGES/$d/"; fi
done
printf 'User-agent: *\nDisallow: /\n' > "$PAGES/robots.txt"
touch "$PAGES/.nojekyll"
python3 - "$PAGES" <<'PY'
import sys
from pathlib import Path
meta = '<meta name="robots" content="noindex, nofollow">'
for page in Path(sys.argv[1]).rglob("*.html"):
    if ".git" in page.parts or "node_modules" in page.parts:
        continue
    text = page.read_text()
    # Before </head>: at the start of <head> it breaks the Report's React hydration (#418).
    if 'name="robots"' not in text and "</head>" in text:
        page.write_text(text.replace("</head>", meta + "</head>", 1))
PY

# 6. Check the site as it will be served, in one headless browser.
PORT=$((20000 + SLURM_JOB_ID % 20000))
python3 -m http.server --bind 127.0.0.1 "$PORT" -d "$PAGES" >/dev/null 2>&1 &
SERVER=$!
trap 'kill $SERVER' EXIT
node "$TOOLS/check.mjs" "http://127.0.0.1:$PORT" "$SHOTS" || FAILED="$FAILED check"

# 7. Publish: the Pages workflow deploys every push to master.
if [ "${PUSH:-1}" != 0 ]; then
  cd "$PAGES"
  git add -A
  git diff --cached --quiet || git commit -q -m "Lightcone site: ShapePipe $(git -C "$SP" rev-parse --short=8 HEAD), sp_validation $(git -C "$SPV" rev-parse --short=8 HEAD)"
  git push -q origin HEAD:master
fi
[ -z "$FAILED" ] || { echo "failed:$FAILED"; exit 1; }
