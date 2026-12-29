"""B-modes of a pipeline version and of v2.0.1 on the same tiles, from the file that score.py of the fiber
unions/the-case-for-the-new-catalog/b-modes-on-the-same-sky writes, into <version>.json and fixed.json.

    python tools/pages/data/bmodes.py <bmodes.json> [survey-2]
"""
import json
import sys
from pathlib import Path

RANGES = [("1_250", "1 to 250′", -10), ("1_12", "1 to 12′", -12), ("12_83", "12 to 83′", -11), ("83_250", "83 to 250′", -10)]
here = Path(__file__).parent
new = here / f"{sys.argv[2] if len(sys.argv) > 2 else 'survey-2'}.json"
cat = json.loads(Path(sys.argv[1]).read_text())["catalogs"]


def pairs(curve, unit, scale=None, less_mean=False):
    """Values with errors in units of 10**unit, each times `scale`."""
    n = range(len(curve["value"]))
    scale, mean = scale or [1] * len(n), curve["skies_mean"] if less_mean else [0] * len(n)
    return [[float(f"{(curve['value'][i] - mean[i]) * scale[i] / 10 ** unit:.3g}"), float(f"{curve['error'][i] * scale[i] / 10 ** unit:.3g}")] for i in n]


def block(c):
    k = c["C_ell_BB"]
    w, a = k["wide_bands"], k["additive_amplitude"]
    out = dict(galaxies=round(c["sample"]["galaxies"] / 1e6, 1), area=round(c["sample"]["occupied_area_deg2"], 1), skies=c["skies"],
               additive=[round(a["value"], 2), round(a["error"], 2)], additive_p=a["p"],
               ell=[round(x) for x in w["ell"]], bb=pairs(w, -8, w["ell"], less_mean=True),
               power=[[t.replace("_", " to "), k["tests"][t]["p"]] for t in ("80_260", "300_1600", "1600_4000")])
    if "pure" in c:
        th = c["pure"]["theta"]
        out |= dict(ranges=[dict(name=n, unit=u, p=c["cosebis"][r]["first_5"]["p"], b=pairs(c["cosebis"][r], u)[:5]) for r, n, u in RANGES],
                    theta=[float(f"{t:.3g}") for t in th],
                    **{q: dict(p=c["pure"][q]["tests"]["1_250"]["p"], b=pairs(c["pure"][q], -4, th)) for q in ("xip_B", "xim_B")})
    return out


for f, d in ((new, dict(bmodes=block(cat["new_r245"]))), (here / "fixed.json", dict(bmodes_v2=block(cat["v201_all"]), bmodes_v2_whole=block(cat["v201_whole"])))):
    f.write_text(json.dumps(json.loads(f.read_text()) | d, ensure_ascii=False, indent=1) + "\n")
