"""Write the site's own pages, the main page and its four parts, and give the
pages that other programs write a link back to them.

    python tools/pages/build.py [version]

The numbers of the pipeline version come from data/<version>.json (default survey-2), those that don't
depend on it from data/fixed.json, and the text from content/. In a text, {{v:key}} is a value,
{{pm:key:digits}} a value with its error, {{abs:key:digits}} a value in percent without its sign and
{{fig:name}} a figure of figures.py, {{slider:...}} a control
and {{script:page}} the page's script from js/.
"""
import json
import re
import sys
from pathlib import Path

from figures import FIGURES, evidence, script_data, slider

here = Path(__file__).parent
site = here.parent.parent
version = sys.argv[1] if len(sys.argv) > 1 else "survey-2"
data = json.loads((here / "data/fixed.json").read_text()) | json.loads((here / f"data/{version}.json").read_text())

PARTS = [("progress.html", "Progress"), ("explainers/", "Explainers"), ("analyses.html", "Analyses"), ("status.html", "Status")]
TOPICS = [  # file, name, what the page shows
    ("metadetection.html", "Metadetection", "Repeating the detection on each sheared image removes most of the multiplicative bias."),
    ("bands.html", "Bands", "Subaru <i>g</i> and <i>z</i> add 21% shear information where both exist and don't change the shear."),
    ("psf.html", "PSF", "The PSF's median contribution to the shear correlation stays below 1% from 4 to 250′ on the test tiles (errors 1 to 3% beyond 100′). In v2.0.1 it grows to about 4%."),
    ("b-modes.html", "B-modes", "No B-mode is detected between 1 and 250′ on the test tiles. v2.0.1 has a small one on its whole area."),
]
MOVED = {  # an address that has been public keeps working
    "shear-catalog/index.html": "../explainers/new-catalog.html",
    "shear-catalog/detection.html": "../explainers/metadetection.html",
    "shear-catalog/bands.html": "../explainers/bands.html",
    "shear-catalog/psf.html": "../explainers/psf.html",
    "shear-catalog/b-modes.html": "../explainers/b-modes.html",
    "explainers/chromatic_megacam.html": "psf.html",
    "explainers/jax_pixel_psf.html": "psf.html",
    "explainers/pixels_to_3x2pt.html": "metadetection.html",
}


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
    if kind == "slider":  # id:label:min:max:step:value:digits:unit
        return slider(*arg)
    if kind == "script":  # the page's interactive figures
        known = f"<script>const DATA={json.dumps(script_data(data, arg[0]), ensure_ascii=False, separators=(',', ':'))}</script>" if arg[0] in ("psf", "b-modes") else ""
        return f'{known}<script src="js/lib.js"></script><script src="js/{arg[0]}.js"></script>'
    if kind == "evidence":
        return evidence(data)
    if kind == "claims":
        return "".join(f'<a href="{f}"><h3>{n}</h3><p>{c}</p></a>' for f, n, c in TOPICS)
    raise KeyError(m[0])


def links(items, current, root=""):
    return "".join(f'<a href="{root}{h}"{" aria-current=page" if h == current else ""}>{n}</a>' for h, n in items)


def page(name, title, part=""):
    topic = name.removeprefix("explainers/") if name.startswith("explainers/") else ""
    root = "../" if topic else ""
    body = re.sub(r"\{\{([^}]+)\}\}", fill, (here / "content" / name).read_text())
    sub = f'<nav class="sub">{links([("new-catalog.html", "New catalog"), *((f, n) for f, n, _ in TOPICS)], topic)}</nav>' if topic else ""
    (site / name).write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;0,600;1,400;1,500&family=IBM+Plex+Mono&family=IBM+Plex+Sans:wght@400;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{root}pages.css"></head><body>
<header class="top"><nav><a class="home" href="{root or './'}"><img src="{root}logo.png" alt="">UNIONS weak lensing</a>{links(PARTS, part, root)}</nav>{sub}</header>
<main>
{body}
<footer class="wide">UNIONS weak lensing. Results are blinded. Written by Claude Opus on behalf of Cail Daley.</footer>
</main></body></html>
""")


page("index.html", "UNIONS weak lensing")
for f, n in PARTS:
    page(f + "index.html" if f.endswith("/") else f, f"{n} | UNIONS weak lensing", f)
page("explainers/new-catalog.html", "Reasons and evidence for a new UNIONS shear catalog", "explainers/")
for f, n, _ in TOPICS:
    page(f"explainers/{f}", f"{n} | UNIONS weak lensing", "explainers/")
for old, new in MOVED.items():
    (site / old).parent.mkdir(exist_ok=True)
    (site / old).write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="robots" content="noindex, nofollow"><title>Moved</title>'
                            f'<meta http-equiv="refresh" content="0; url={new}"></head><body><a href="{new}">This page has moved.</a> <a href="/">Main page</a></body></html>\n')
(site / "explainers/js").mkdir(exist_ok=True)
for f in (here / "js").glob("*.js"):
    (site / "explainers/js" / f.name).write_text(f.read_text())
(site / "pages.css").write_text((here / "pages.css").read_text())

# Before </head>: at the start of <head> it breaks the Report's React hydration (#418).
HEAD = {'name="robots"': '<meta name="robots" content="noindex, nofollow">', "/back.js": '<script src="/back.js" defer></script>'}
for folder in ("shapepipe", "sp_validation", "production", "catalogue"):
    for f in (site / folder).rglob("*.html"):
        text = f.read_text()
        add = "".join(tag for mark, tag in HEAD.items() if mark not in text)
        if add and "</head>" in text:
            f.write_text(text.replace("</head>", add + "</head>", 1))
