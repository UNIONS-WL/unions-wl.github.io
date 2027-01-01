"""Put the PSF by angle, and by color where the file has it, measured on the same tiles, into fixed.json (v2.0.1) and <version>.json (new catalog).

    python tools/pages/data/psf_by_angle.py <FILE> <version> [ALL_BANDS]

FILE is by_scale.json or data.json of the note unions/the-case-for-the-new-catalog/psf-leakage-on-the-same-sky, and ALL_BANDS its all_bands.json, the contribution of the r, g and z PSFs together.
"""
import json
import sys
from pathlib import Path

here = Path(__file__).parent
d = json.loads(Path(sys.argv[1]).read_text())
by_scale = d.get("by_scale", d)


def curves(name):
    s = by_scale["samples"][name]
    th = s["theta"]
    q = s["xi_sys_percent"]["means_off"]["quantiles_16_50_84_95"]
    a, r = s["alpha"]["r"], s["rho_1"]
    r3 = lambda v: float(f"{v:.3g}")
    return {
        "theta": [r3(t) for t in th],
        "share": [[r3(m), r3(m - lo), r3(hi - m)] for lo, m, hi in zip(*q[:3])],
        "alpha": [[r3(v), r3(e)] for v, e in zip(a["value"], a["error"])],
        "theta_rho1": [[r3(1e6 * t * v), r3(1e6 * t * e)] for t, v, e in zip(th, r["value"], r["error"])],  # 1e-6 arcmin
    }


def terms(name):
    """The PSF's correlations as percent of the theoretical xi+, for the sliders of the PSF page."""
    s, xi = by_scale["samples"][name], by_scale["xi_plus_theory"]
    return {"theta": [float(f"{t:.3g}") for t in s["theta"]], **{f"rho{k}": [float(f"{100 * v / x:.4g}") for v, x in zip(s[f"rho_{k}"]["value"], xi)] for k in (0, 1, 2)}}


def color(name):
    c = d["color"]["catalogs"][name]
    return {"x": [round(v, 2) for v in c["mean_color"]], "alpha": [[round(v, 4), round(e, 4)] for v, e in zip(c["alpha"], c["error"])],
            "slope": [round(c["slope"], 4), round(c["slope_error"], 4)]}


def put(file, **new):
    f = here / file
    f.write_text(json.dumps(json.loads(f.read_text()) | new, ensure_ascii=False, indent=1) + "\n")


put("fixed.json", psf_v2=curves("v201_sky"), psf_v2_whole=curves("v201_whole_sky"), psf_terms=terms("v201_sky"))
put(f"{sys.argv[2]}.json", psf_new=curves("new_sky"))
if len(sys.argv) > 3:
    b = json.loads(Path(sys.argv[3]).read_text())
    share = [[float(f"{v:.3g}") for v in (m, m - lo, hi - m)] for lo, m, hi in zip(*b["percent"]["r, g and z"]["quantiles_16_50_84"])]
    put(f"{sys.argv[2]}.json", psf_new_all=dict(theta=[float(f"{t:.3g}") for t in b["theta"]], share=share))
if "color" in d:
    put("fixed.json", color_v2=color("v2.0.1, r < 24.5"))
    put(f"{sys.argv[2]}.json", color_new=color("new, r < 24.5"))
