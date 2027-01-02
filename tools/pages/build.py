"""Write the site's own pages, the main page and its five parts, and give the
pages that other programs write a link back to them.

    python tools/pages/build.py [version] [--shapepipe DIR --sp-validation DIR]

The numbers of the pipeline version come from data/<version>.json (default survey-4), those that don't
depend on it from data/fixed.json, and the text from content/. In a text, {{v:key}} is a value,
{{pm:key:digits}} a value with its error, {{abs:key:digits}} a value in percent without its sign and
{{fig:name}} a figure of figures.py, {{slider:...}} a control
and {{script:page}} the page's script from js/.
"""
import argparse
import json
import re
from pathlib import Path

from figures import FIGURES, evidence, script_data, slider

here = Path(__file__).parent
site = here.parent.parent

PARTS = [
    ("progress.html", "Progress"),
    ("pipeline.html", "Pipeline"),
    ("explainers/", "Explainers"),
    ("analyses.html", "Analyses"),
    ("status.html", "Status"),
]
TOPICS = [  # file, name, what the page shows
    ("metadetection.html", "Metadetection", "Repeating the detection on each sheared image removes most of the multiplicative bias, and what is left hardly depends on the selection of galaxies."),
    ("bands.html", "Bands", "Subaru <i>g</i> and <i>z</i> add 21% shear information where both exist. On simulated tiles they do not change the shear within the errors."),
    ("psf.html", "PSF", "The new <i>r</i> PSF adds 0.1% to the shear correlation at 20 to 30′, compared with 1.5% in v2.0.1. With the PSFs of the Subaru images the sum is smaller than in v2.0.1 below 5′ but not beyond."),
    ("b-modes.html", "B-modes", "The first 4,012 tiles of the survey pass the test of the B-modes paper, from 1 to 250′ by a wider margin than v2.0.1. A fit finds a small B-mode there, which is weaker and not significant on 4,727 other tiles (undecided on tiles without <i>z</i> until 5 January), and comparing shapes with Euclid DR1 confirms equal E- and B-mode errors."),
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


def links(items, current, root=""):
    return "".join(f'<a href="{root}{h}"{" aria-current=page" if h == current else ""}>{n}</a>' for h, n in items)


def page(
    name,
    title,
    part="",
    *,
    body=None,
    data=None,
    extra_head="",
    main_class="",
    after_main="",
    footer_by="Claude Opus and Gemini Neon",
):
    topic = name.removeprefix("explainers/") if name.startswith("explainers/") else ""
    root = "../" if topic else ""
    if body is None:
        assert data is not None
        body = re.sub(r"\{\{([^}]+)\}\}", lambda m: _fill(m, data), (here / "content" / name).read_text())
    sub = f'<nav class="sub">{links([("new-catalog.html", "New catalog"), *((f, n) for f, n, _ in TOPICS)], topic)}</nav>' if topic else ""
    m_attr = f' class="{main_class}"' if main_class else ""
    (site / name).write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex, nofollow"><title>{title}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:ital,wght@0,400;0,500;0,600;1,400;1,500&family=IBM+Plex+Mono&family=IBM+Plex+Sans:wght@400;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{root}pages.css">{extra_head}</head><body>
<header class="top"><nav><a class="home" href="{root or './'}"><img src="{root}logo.png" alt="">UNIONS weak lensing</a>{links(PARTS, part, root)}</nav>{sub}</header>
<main{m_attr}>
{body}
<footer class="wide">UNIONS weak lensing. Results are blinded. Written by {footer_by} on behalf of Cail Daley.</footer>
</main>{after_main}</body></html>
""")


def _get(data, key):
    v = data
    for k in key.split("."):
        v = v[int(k)] if isinstance(v, list) else v[k]
    return v


def _fill(m, data):
    kind, *arg = m[1].split(":")
    if kind == "v":
        v = _get(data, arg[0])
        return f"{v:,}" if isinstance(v, int) else str(v)
    if kind == "pm":
        (v, e), d = _get(data, arg[0]), int(arg[1])
        sign = "" if arg[0].startswith(("euclid", "dr6", "new_sky.new", "new_sky.dr6")) else "+"  # shares and widths have no sign
        return f"{v:{sign}.{d}f}&nbsp;±&nbsp;{e:.{d}f}".replace("-", "−")
    if kind == "abs":
        return f"{abs(_get(data, arg[0])[0]) / 10:.{int(arg[1])}f}"
    if kind == "fig":
        return FIGURES[arg[0]](data)
    if kind == "slider":  # id:label:min:max:step:value:digits:unit
        return slider(*arg)
    if kind == "script":  # the page's interactive figures
        known = f"<script>const DATA={json.dumps(script_data(data, arg[0]), ensure_ascii=False, separators=(',', ':'))}</script>" if arg[0] == "psf" else ""
        return f'{known}<script src="js/lib.js"></script><script src="js/{arg[0]}.js"></script>'
    if kind == "evidence":
        return evidence(data)
    if kind == "claims":
        return "".join(f'<a href="{f}"><h3>{n}</h3><p>{c}</p></a>' for f, n, c in TOPICS)
    raise KeyError(m[0])


def build_all(version="survey-4", shapepipe=None, sp_validation=None):
    data = json.loads((here / "data/fixed.json").read_text()) | json.loads((here / f"data/{version}.json").read_text())

    page("index.html", "UNIONS weak lensing", data=data)
    for f, n in PARTS:
        if f == "pipeline.html":
            continue
        page(f + "index.html" if f.endswith("/") else f, f"{n} | UNIONS weak lensing", f, data=data)
    page("explainers/new-catalog.html", "Reasons and evidence for a new UNIONS shear catalog", "explainers/", data=data)
    for f, n, _ in TOPICS:
        page(f"explainers/{f}", f"{n} | UNIONS weak lensing", "explainers/", data=data)
    for old, new in MOVED.items():
        (site / old).parent.mkdir(exist_ok=True)
        (site / old).write_text(f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="robots" content="noindex, nofollow"><title>Moved</title>'
                                f'<meta http-equiv="refresh" content="0; url={new}"></head><body><a href="{new}">This page has moved.</a> <a href="/">Main page</a></body></html>\n')
    (site / "explainers/js").mkdir(exist_ok=True)
    for f in (here / "js").glob("*.js"):
        (site / "explainers/js" / f.name).write_text(f.read_text())
    (site / "pages.css").write_text((here / "pages.css").read_text())

    if shapepipe and sp_validation:
        from pipeline.build import build as build_pipeline

        build_pipeline(shapepipe, sp_validation)

    # Before </head>: at the start of <head> it breaks the Report's React hydration (#418).
    head = {'name="robots"': '<meta name="robots" content="noindex, nofollow">', "/back.js": '<script src="/back.js" defer></script>'}
    for folder in ("shapepipe", "sp_validation", "production", "catalogue"):
        for f in (site / folder).rglob("*.html"):
            text = f.read_text()
            add = "".join(tag for mark, tag in head.items() if mark not in text)
            if add and "</head>" in text:
                f.write_text(text.replace("</head>", add + "</head>", 1))


def main(argv=None):
    ap = argparse.ArgumentParser(description="Build the UNIONS weak-lensing site pages.")
    ap.add_argument("version", nargs="?", default="survey-4", help="Data version in tools/pages/data/")
    ap.add_argument("--shapepipe", help="Path to ShapePipe git clone (rebuilds pipeline.html)")
    ap.add_argument("--sp-validation", help="Path to sp_validation git clone (rebuilds pipeline.html)")
    args = ap.parse_args(argv)
    build_all(args.version, shapepipe=args.shapepipe, sp_validation=args.sp_validation)


if __name__ == "__main__":
    main()
