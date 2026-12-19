"""Write the landing page from its template and the analyses' specs.

    python landing.py <shapepipe checkout> <sp_validation checkout> <out.html>

The universes are read from each repository's top-level astra.yaml, so the
list on the page is the list in the specs. The status line counts the results
records of the sp_validation checkout (lc writes one per result under each
analysis folder's .astra/records/).
"""

import datetime
import html
import subprocess
import sys
from pathlib import Path

import yaml

here = Path(__file__).parent
shapepipe, spv, out = (Path(a) for a in sys.argv[1:4])


def commit(repo):
    return subprocess.run(["git", "-C", repo, "rev-parse", "--short=8", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()


def branch(repo):
    return subprocess.run(["git", "-C", repo, "rev-parse", "--abbrev-ref", "HEAD"],
                          capture_output=True, text=True, check=True).stdout.strip()


def universes(repo, who):
    spec = yaml.safe_load((repo / "astra.yaml").read_text())
    for key, u in spec.get("universes", {}).items():
        label = html.escape(u.get("label", key))
        desc = html.escape(" ".join((u.get("description") or "").split()))
        yield (f'      <div class="card"><div class="who">{who}</div>'
               f'<h3>{label}<code>{key}</code></h3><p>{desc}</p></div>')


records = sum(1 for _ in spv.glob("**/.astra/records/**/*.json"))
fill = {
    "status": "Progress Narrative &middot; Visual Explainers &middot; Lightcone Studio &middot; Report &middot; status boards",
    "shapepipe_branch": html.escape(branch(shapepipe)),
    "shapepipe_commit": commit(shapepipe),
    "sp_validation_branch": html.escape(branch(spv)),
    "sp_validation_commit": commit(spv),
    "sp_validation_results": f"{records} results materialised" if records else "no results materialised yet",
    "universes": "\n".join([*universes(shapepipe, "ShapePipe"), *universes(spv, "sp_validation")]),
    "built": datetime.datetime.now(datetime.timezone.utc).strftime("%d %b %Y %H:%M UTC"),
}
page = (here / "index.template.html").read_text()
for key, value in fill.items():
    page = page.replace("{{" + key + "}}", value)
out.write_text(page)
