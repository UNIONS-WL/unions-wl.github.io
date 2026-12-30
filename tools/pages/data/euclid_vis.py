"""Euclid VIS-image purity (and optionally completeness/unlisted from det26.py / detections.py)
into data/<version>.json and data/fixed.json.

    python tools/pages/data/euclid_vis.py <vis-purity.json> <label> [survey-2] [--det <det.json>]

<vis-purity.json> is written by candide:/n08data/cdaley/case-catalogs/vis_purity.py from the
judged Euclid VIS tables in /n08data/cdaley/halos/.
"""
import argparse
import json
from pathlib import Path

here = Path(__file__).parent


def pair(v, d):
    return [round(float(v[0]), d), round(float(v[1]), d)]


def main():
    ap = argparse.ArgumentParser(description="Update Euclid VIS purity fields in site data JSON.")
    ap.add_argument("vis_json", help="Path to vis-purity.json")
    ap.add_argument("label", help="Top-level key in vis-purity.json (e.g. candidate, centre3)")
    ap.add_argument("version", nargs="?", default="survey-2", help="Version JSON name in tools/pages/data/")
    ap.add_argument("--det", help="Optional det-*.json from det26.py / detections.py to update found/nothing too")
    args = ap.parse_args()

    vis = json.loads(Path(args.vis_json).read_text())[args.label]["lists"]
    ver_path = here / f"{args.version}.json"
    fix_path = here / "fixed.json"
    ver = json.loads(ver_path.read_text())
    fix = json.loads(fix_path.read_text())

    eu = ver["euclid"]
    eu["empty"] = [pair(p, 2) for p in vis["ours"]["by_r_empty"]]
    eu["unlisted"] = [pair(p, 2) for p in vis["ours"]["by_r_unlisted"]]
    eu["empty_245"] = pair(vis["ours"]["r245"]["empty"], 2)
    eu["unlisted_245"] = pair(vis["ours"]["r245"]["unlisted"], 2)
    eu["empty_24_245"] = pair(vis["ours"]["r24_245"]["empty"], 2)
    eu["empty_weight"] = pair(vis["ours_shear"]["r245"]["empty"], 3)
    eu["unlisted_weight"] = pair(vis["ours_shear"]["r245"]["unlisted"], 2)
    eu["real_of_unlisted"] = round(vis["ours"]["r245"]["share_real_of_unlisted"])
    eu["real_of_unlisted_shear"] = round(vis["ours_shear"]["r245"]["share_real_of_unlisted"])

    dr = fix["dr6"]
    dr["empty"] = [pair(p, 2) for p in vis["dr6"]["by_r_empty"]]
    dr["unlisted"] = [pair(p, 2) for p in vis["dr6"]["by_r_unlisted"]]
    dr["empty_245"] = pair(vis["dr6"]["r245"]["empty"], 2)
    dr["unlisted_245"] = pair(vis["dr6"]["r245"]["unlisted"], 2)
    dr["empty_24_245"] = pair(vis["dr6"]["r24_245"]["empty"], 2)
    dr["empty_weight"] = pair(vis["v2_shear"]["r245"]["empty"], 3)
    dr["unlisted_weight"] = pair(vis["v2_shear"]["r245"]["unlisted"], 2)
    dr["real_of_unlisted"] = round(vis["dr6"]["r245"]["share_real_of_unlisted"])
    dr["real_of_unlisted_shear"] = round(vis["v2_shear"]["r245"]["share_real_of_unlisted"])

    if args.det:
        det = json.loads(Path(args.det).read_text())
        ours = det["clear"]["ours"]
        n = len(eu["x"])
        eu["found"] = [[round(100 * ours["completeness"][0][i], 2), round(100 * ours["completeness"][1][i], 2)] for i in range(n)]
        eu["nothing"] = [[round(100 * ours["nothing_there"][0][i], 2), round(100 * ours["nothing_there"][1][i], 2)] for i in range(n)]
        tot = ours["totals"]["r < 24.5"]
        eu["found_245"] = [round(100 * tot["completeness"][0], 1), round(100 * tot["completeness"][1], 1)]
        eu["nothing_245"] = [round(100 * tot["nothing_there"][0], 2), round(100 * tot["nothing_there"][1], 2)]
        sh = det["shear samples"]["ours"]["nothing_there"]
        eu["nothing_weight"] = [round(100 * sh[0][0], 2), round(100 * sh[1][0], 2)]

    ver_path.write_text(json.dumps(ver, ensure_ascii=False, indent=1) + "\n")
    fix_path.write_text(json.dumps(fix, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
