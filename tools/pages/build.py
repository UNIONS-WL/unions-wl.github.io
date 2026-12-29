"""Write the site's own pages, the landing page and the pages on the new shear catalog, and give the
pages that other programs write a link back to them.

    python tools/pages/build.py [version]

The numbers of the pipeline version come from data/<version>.json (default survey-2), those that don't
depend on it from data/fixed.json, and the text from content/. In a text, {{v:key}} is a value,
{{pm:key:digits}} a value with its error, {{abs:key:digits}} a value in percent without its sign and
{{fig:name}} a figure of figures.py.
"""
import json
import re
import sys
from pathlib import Path

from figures import FIGURES, evidence

here = Path(__file__).parent
site = here.parent.parent
version = sys.argv[1] if len(sys.argv) > 1 else "survey-2"
data = json.loads((here / "data/fixed.json").read_text()) | json.loads((here / f"data/{version}.json").read_text())

PAGES = [  # file, name in the menu, claim on the landing page
    ("detection.html", "Metadetection", "Repeating the detection on each sheared image removes most of the multiplicative bias."),
    ("bands.html", "Bands", "Subaru <i>g</i> and <i>z</i> add shear information and don't change the shear."),
    ("psf.html", "PSF", "The PSF's contribution to the shear correlation stays below 1% from 4 to 250′, where that of v2.0.1 grows with angle."),
    ("b-modes.html", "B-modes", "No B-mode is detected between 1 and 250′ on the test tiles."),
]


def get(key):
    v = data
    for k in key.split("."):
        v = v[int(k)] if isinstance(v, list) else v[k]
    return v


def fill(m):
    kind, *arg = m[1].split(":")
    if kind == "v":
        return str(get(arg[0]))
    if kind == "pm":
        (v, e), d = get(arg[0]), int(arg[1])
        sign = "" if arg[0].startswith(("euclid", "dr6")) else "+"  # shares and widths have no sign
        return f"{v:{sign}.{d}f}&nbsp;±&nbsp;{e:.{d}f}".replace("-", "−")
    if kind == "abs":
        return f"{abs(get(arg[0])[0]) / 10:.{int(arg[1])}f}"
    if kind == "fig":
        return FIGURES[arg[0]](data)
    if kind == "evidence":
        return evidence(data)
    if kind == "claims":
        return "".join(f'<a href="shear-catalog/{f}"><h3>{n}</h3><p>{c}</p></a>' for f, n, c in PAGES)
    raise KeyError(m[0])


def page(content, out, root, title, here_file):
    body = re.sub(r"\{\{([^}]+)\}\}", fill, (here / "content" / content).read_text())
    menu = [("shear-catalog/", "New shear catalog"), *((f"shear-catalog/{f}", n) for f, n, _ in PAGES)]
    links = "".join(f'<a href="{root}{h}"{" aria-current=page" if h == here_file else ""}>{n}</a>' for h, n in menu)
    out.parent.mkdir(exist_ok=True)
    out.write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;0,600;1,400;1,500&family=IBM+Plex+Mono&family=IBM+Plex+Sans:wght@400;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{root}pages.css"></head><body>
<header class="top"><nav><a class="home" href="{root or './'}"><img src="{root}logo.png" alt="">UNIONS weak lensing</a>{links}</nav></header>
<main>
{body}
<footer class="wide">UNIONS weak lensing. Results are blinded. Written by Claude Opus on behalf of Cail Daley.</footer>
</main></body></html>
""")


page("index.html", site / "index.html", "", "UNIONS weak lensing", "")
page("shear-catalog.html", site / "shear-catalog/index.html", "../", "A new UNIONS shear catalog", "shear-catalog/")
for f, n, _ in PAGES:
    page(f, site / "shear-catalog" / f, "../", f"{n} | UNIONS shear catalog", f"shear-catalog/{f}")
(site / "pages.css").write_text((here / "pages.css").read_text())

# Before </head>: at the start of <head> it breaks the Report's React hydration (#418).
HEAD = {'name="robots"': '<meta name="robots" content="noindex, nofollow">', "/back.js": '<script src="/back.js" defer></script>'}
for folder in ("shapepipe", "sp_validation", "production", "catalogue"):
    for f in (site / folder).rglob("*.html"):
        text = f.read_text()
        add = "".join(tag for mark, tag in HEAD.items() if mark not in text)
        if add and "</head>" in text:
            f.write_text(text.replace("</head>", add + "</head>", 1))
