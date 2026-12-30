# /// script
# dependencies = ["matplotlib", "numpy"]
# ///
"""Gain in shear information from g and z on real tiles into <version>.json, and the map of bands, from data.json of the fiber
unions/the-case-for-the-new-catalog/what-g-and-z-add-on-real-tiles.

    uv run tools/pages/data/bands.py <data.json> [survey-2]
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

here = Path(__file__).parent
d = json.loads(Path(sys.argv[1]).read_text())
f = here / f"{sys.argv[2] if len(sys.argv) > 2 else 'survey-2'}.json"
g = d["gains"]
percent = lambda p: [round(100 * v, 1) for v in p]
gz, only = (g[k]["samples"] for k in ("tiles with g and z", "tiles with g and no z"))
gain = dict(commit=d["commit"], bins=[k.removeprefix("r < ") for k in gz], tiles_gz=len(g["tiles with g and z"]["tiles"]), tiles_g=len(g["tiles with g and no z"]["tiles"]),
            rgz=[percent(s["r+g+z"]["gain_over_r"]) for s in gz.values()], rz=[percent(s["r+z"]["gain_over_r"]) for s in gz.values()],
            rg=[percent(s["r+g"]["gain_over_r"]) for s in gz.values()], rg_only=[percent(s["r+g"]["gain_over_r"]) for s in only.values()])
q = "r < 24.5"
gain |= dict(rgz_245=percent(gz[q]["r+g+z"]["gain_over_r"]), rg_only_245=percent(only[q]["r+g"]["gain_over_r"]), g_on_rz_245=percent(gz[q]["r+g+z over r+z"]), g_on_rz_23=percent(gz["r < 23"]["r+g+z over r+z"]),
             rz_23=percent(gz["r < 23"]["r+z"]["gain_over_r"]), rgz_all=percent(gz["all"]["r+g+z"]["gain_over_r"]), survey_245=percent(g["survey"][q]["gain_over_r_alone"]), survey_all=percent(g["survey"]["all"]["gain_over_r_alone"]))
f.write_text(json.dumps(json.loads(f.read_text()) | dict(gain=gain), ensure_ascii=False, indent=1) + "\n")

# Sinusoidal, equal in area, each part of the survey about its own middle.
t = d["map"]["tiles"]
ra, dec, band = np.array([x[0] for x in t]), np.array([x[1] for x in t]), np.array([str(x[2]) for x in t])
print({b: int((band == b).sum()) for b in np.unique(band)})
order = [("r+g+z", "#2F5FB3"), ("r+g", "#1F9471"), ("r+z", "#C49333"), ("r", "#8a8172")]
plt.rcParams.update({"font.family": "sans-serif", "font.size": 11, "text.color": "#5f5544"})
parts = [(190, (ra > 90) & (ra < 300) & (dec > 25)), (5, (ra > 300) | (ra < 60))]
box = [(lambda x: (x.min() - 2, x.max() + 2))(-((ra[m] - c + 180) % 360 - 180) * np.cos(np.radians(dec[m]))) for c, m in parts]
fig, ax = plt.subplots(1, 2, figsize=(9.4, 3.6), width_ratios=[b[1] - b[0] for b in box], layout="constrained")
for a, (c, m), b, name in zip(ax, parts, box, ("Northern galactic cap", "Southern galactic cap")):
    x = -((ra - c + 180) % 360 - 180) * np.cos(np.radians(dec))
    for k, col in order:
        n = m & (band == k)
        a.scatter(x[n], dec[n], s=3.4, marker="s", color=col, lw=0)
    for y in range(0, 90, 20):
        if dec[m].min() - 4 < y < dec[m].max() + 4:
            a.text(b[0] - 1, y, f"{y}°", ha="right", va="center")
    a.set(xlim=b, ylim=(dec[m].min() - 3, dec[m].max() + 3), aspect="equal", title=name)
    a.axis("off")
fig.savefig(here.parents[2] / "explainers/bands-map.png", dpi=170, transparent=True, bbox_inches="tight")
