"""Detections on tiles that were drawn before the survey had measured them, into data/<version>.json as `new_sky`.

    python tools/pages/data/new_sky.py RESULT.json comparison.json [survey-4]

RESULT.json comes from verdict.py and comparison.json from new_sky.py of the note unions/the-case-for-the-new-catalog/detections-on-new-sky.
Percentages with their errors, `new` for the new pipeline and `dr6` for the DR6 catalog with all its rows; the shear sample of the second is v2.0.1.
"""
import json
import sys
from pathlib import Path

here = Path(__file__).parent
pair = lambda p, d: [round(float(v), d) for v in p]


def main(result, comparison, version="survey-4"):
    R, C = (json.loads(Path(f).read_text()) for f in (result, comparison))
    edges, n = R["r edges"], len(R["r edges"]) - 1
    out = {"tiles": R["tiles"], "area": round(R["area_deg2"], 1), "x": [(a + b) / 2 for a, b in zip(edges, edges[1:])]}
    for key, rows, sample, c in (("new", "ours", "our shear sample", "ours"), ("dr6", "DR6, all rows", "v2.0.1", "dr6")):
        z, q = C["all"]["clear"][c], R["lists"]["r < 24.5"]
        shares = lambda k: [pair((100 * v, 100 * e), 2) for v, e in zip(z[k][0][:n], z[k][1][:n])]
        total = lambda k, d: pair([100 * v for v in z["totals"]["r < 24.5"][k]], d)
        out[key] = {
            "found": shares("completeness"), "nothing": shares("nothing_there"), "empty": [pair(p, 2) for p in R["by r"][rows]],
            "found_245": total("completeness", 1), "nothing_245": total("nothing_there", 2),
            "empty_245": pair(q[rows]["empty"], 2), "unlisted_245": pair(q[rows]["unlisted"], 2), "empty_24_245": pair(R["lists"]["24 < r < 24.5"][rows]["empty"], 2),
            "real_of_unlisted": round(100 * (1 - q[rows]["empty"][0] / q[rows]["unlisted"][0])),
            "empty_weight": pair(q[sample]["empty"], 3), "unlisted_weight": pair(q[sample]["unlisted"], 2),
        }
    out["new"]["density"], out["dr6"]["density"] = (round(R["galaxies per arcmin2"][k][0], 1) for k in ("ours", "v2.0.1"))  # r < 24.5, counted without weights
    out["verdict"] = {k: [*pair(v["value"], 2), v["passes"]] for k, v in R["verdict"].items()}
    f = here / f"{version}.json"
    data = json.loads(f.read_text())
    data["new_sky"] = out
    f.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
