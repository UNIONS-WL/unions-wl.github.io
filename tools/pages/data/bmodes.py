# /// script
# dependencies = ["numpy", "scipy"]
# ///
"""B-modes of several catalogs on the same tiles: the five figures of the B-modes paper, and the six PTEs of its test.

    uv run tools/pages/data/bmodes.py survey-4 SP_VALIDATION "v2.0.0=FILE.json" "v2.0.1=FILE.json" "survey-4, \\$r<24.5\\$=FILE.json"

The files are those that compare_b_modes.py of sp_validation draws (its docstring describes them), each with one more
statistic, xi_B: both pure modes with their joint covariance. SP_VALIDATION is a checkout of its branch edge. The figures go
to explainers/bmodes-*.png and the numbers to bmodes_survey.catalogs of data/<version>.json.
"""
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.stats import chi2

here = Path(__file__).parent
version, checkout, *specs = sys.argv[1:]
# Range of angles in arcmin: key of its COSEBIs, and the multipoles of the power spectrum
RANGES = {"1 to 250′": ((1, 250), "1_250", (8, 2048)), "12 to 83′": ((12, 83), "12_83", (300, 1600))}
EDGES = np.geomspace(1, 250, 21)  # of the angular bins, arcmin


def pte(statistic, bins, skies):
    """Chi2 of these bins against zero. A covariance from n skies has Hartlap's correction."""
    x, n = np.array(statistic["value"])[bins], statistic.get("skies", skies)
    q = x @ np.linalg.solve(np.array(statistic["cov"])[np.ix_(bins, bins)], x)
    return float(chi2.sf(q * ((n - len(x) - 2) / (n - 1) if n else 1), len(x)))


def six(entry, angles, cosebis, multipoles):
    k = np.flatnonzero((EDGES[:-1] >= angles[0] * .93) & (EDGES[1:] <= angles[1] * 1.07))
    ell = np.array(entry["ell"])
    bands = np.flatnonzero((ell >= multipoles[0]) & (ell <= multipoles[1]))
    b = entry["cosebis"][cosebis]
    return [pte(s, i, entry["skies"]) for s, i in ((b, np.arange(6)), (b, np.arange(20)), (entry["xip_B"], k), (entry["xim_B"], k), (entry["xi_B"], np.r_[k, k + 20]), (entry["bb"], bands))]


catalogs = []
for spec in specs:
    name, _, path = spec.rpartition("=")
    entry = json.loads(Path(path).read_text())
    small = entry["cosebis"]["1_12"]
    catalogs.append(dict(name=name.split(",")[0], skies=entry["skies"], ptes={r: [float(f"{p:.2g}") for p in six(entry, *a)] for r, a in RANGES.items()},
                         first_modes=[[round(1e12 * small[k][n], 3) for k in ("value", "error")] for n in (0, 1)]))
    print(catalogs[-1])
f = here / f"{version}.json"
data = json.loads(f.read_text())
data["bmodes_survey"]["catalogs"] = catalogs
f.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
subprocess.run(["uv", "run", "-q", f"{checkout}/papers/non_tomographic/bmodes/scripts/compare_b_modes.py", "draw", here.parents[2] / "explainers", *specs], check=True)
