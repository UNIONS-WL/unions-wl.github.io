"""How the simulated tiles differ from the real tiles that they copy, into the data file of a version.

    python3 tools/pages/data/sim_real.py RESULTS REWEIGHTING [survey-4]

RESULTS holds galaxy_populations.json, star_psf.json and image_exposure.json, which sp_validation.image_sims.validate
writes from pairs of simulated tiles and their real ones (unions/narcissus/show-our-simulations-against).
REWEIGHTING is reweighting.json of unions/the-case-for-the-new-catalog/m-when-the-simulated-sky-is-wrong: how far m moves when
the simulated galaxies get the real mix.
"""
import json
import sys
from pathlib import Path

here = Path(__file__).parent
results = Path(sys.argv[1])
f = here / f"{sys.argv[3] if len(sys.argv) > 3 else 'survey-4'}.json"
g, s, i = (json.loads((results / f"{n}.json").read_text()) for n in ("galaxy_populations", "star_psf", "image_exposure"))

LEAST = .25  # a bin with less than this share of the shear weight, in percent, is left out


def percent(q):
    return [round(100 * (q["cmp"] - 1), 2), round(100 * q["cmp_err"], 2)]


def panel(name):
    """Share of the shear weight on the real tiles and simulated over real minus one, both in percent, for each bin."""
    h = g["histograms"][name]
    e = h["edges"]
    w = [r * ((b - a) if h["normalized"] else 1) for r, a, b in zip(h["real"], e, e[1:])]
    rows = [(a, b, round(100 * v / sum(w), 2), percent(dict(cmp=c, cmp_err=d))) for a, b, v, c, d in zip(e, e[1:], w, h["cmp"], h["cmp_err"]) if 100 * v / sum(w) >= LEAST]
    return dict(edges=[round(r[0], 3) for r in rows] + [round(rows[-1][1], 3)], share=[r[2] for r in rows], ratio=[r[3] for r in rows])


def response(name):
    r = g["response"][name]
    return dict(edges=r["edges"], ratio=[percent(dict(cmp=c, cmp_err=e)) for c, e in zip(r["R_score"]["cmp"], r["R_score"]["cmp_err"])])


def row(name, q, digits, scale=1, difference=False):
    """A quantity on both skies, and how they differ: in percent, or as it is where the real value is near zero."""
    d = [scale * q["cmp"], scale * q["cmp_err"]] if difference else percent(q)
    return [name, round(scale * q["sim"], digits), round(scale * q["real"], digits), [round(v, digits if difference else 1) for v in d], "" if difference else "%"]


c, px, im = g["scalars"], i["pixels"]["scalars"], i["scalars"]
whole = {k: v[0] for k, v in g["response"]["all"]["R_score"].items()}
field = s["focal_plane_radial"]
out = dict(
    pairs=g["n_pairs"], exposures=i["pixels"]["n_exposures"],
    panels={k: panel(n) for k, n in (("r", "mag_r"), ("snr", "snr"), ("size", "size_ratio"), ("e", "ellip_abs"), ("neighbor", "nearest_neighbor"))},
    response=response("r"),
    all=dict(count=percent(c["n_gal_per_deg2"]), weight=percent(c["weight_per_deg2"]), ellipticity=percent(c["rms_g_weighted"]), neighbor=percent(c["close_neighbor_2arcsec_weighted"]), response=percent(whole)),
    psf=dict(size=[round(100 * (v - 1), 1) for v in (min(field["fwhm"]["cmp"]), max(field["fwhm"]["cmp"]))], ellipticity=[round(100 * (v - 1), 1) for v in (min(field["e_abs"]["cmp"]), max(field["e_abs"]["cmp"]))]),
    table=[
        row("galaxies per deg², shear sample", c["n_gal_per_deg2"], 0),
        row("shear weight per deg²", c["weight_per_deg2"], 0),
        row("mean S/N", c["mean_snr_weighted"], 1),
        row("mean size, <i>T</i> over that of the PSF", c["mean_size_ratio_weighted"], 2),
        row("rms ellipticity", c["rms_g_weighted"], 3),
        row("weight with a neighbor within 2″ [%]", c["close_neighbor_2arcsec_weighted"], 2, 100),
        row("weight in blends, fitted with a neighbor [%]", c["blended_fraction_weighted"], 2, 100),
        row("shear response", whole, 3),
        *(row(f"noise of the shape fit in <i>{b}</i>", im[f"ngmix_noise_{b}"], 4) for b in "rgz"),
        row("sky fitted under a galaxy in <i>g</i>, over its error", i["skysig_med_by_band"]["g"], 2, difference=True),
        row("<i>r</i> exposures per galaxy", im["mean_n_epoch"], 2),
        row("masked area [%]", im["masked_fraction"], 1, 100),
        *(row(n, px[k], *a) for n, k, *a in (("cosmic rays per chip in 150 s*", "cr_per_ccd_150s", 0), ("dead pixels [%]*", "dead_frac", 3, 100), ("saturated pixels [%]*", "sat_frac", 3, 100), ("light in the spikes of bright stars [10⁻⁶]*", "spike_excess", 2, 1e6))),
    ])
W = json.loads(Path(sys.argv[2]).read_text())
named = lambda rows, start: next(v for v in rows if v["property"].startswith(start))
ten, many = W["pairs_10"]["shifts_20way_cell_labels"], "survey_radial_7_0.2"
# The first five are drawn, with every galaxy labeled by its mean over the sheared images. An S/N averaged in this way biases the bin at the S/N limit, so the last three label each image by its own S/N, magnitude and size.
SHIFTS = {"r magnitude": named(ten, "r magnitude"), "size": named(ten, "T/T_PSF"), "close|neighbors": named(ten, "detected neighbor"), "ellipticity": named(ten, "rms |g| (by T/T_PSF bin)"),
          "all four|together": named(ten, "combined: r + T/T_PSF + neighbor + |g|"),
          "all four, with magnitude and size from each sheared image": W["ellipticity_followups"]["pairs_10_g_mode_checks"]["HYBRID per-branch(r,size)+20way(nn,|g| BY SIZE)"],
          "S/N and size, on 220 tiles": named(W["tiles_220"]["configs"][many]["shifts"], "combined"),
          "S/N, size and ellipticity, on 220 tiles": named(W["ellipticity_followups"]["tiles_220_with_g"][many], "S/N + T/T_PSF + |g| by size (inverted)")}
pair = lambda v: [round(v["val"], 2), round(v.get("err_tot", v["err_tile"]), 2)]
out["shift"] = dict(names=list(SHIFTS), **{k: [pair(v[k]) for v in SHIFTS.values()] for k in ("once", "meta", "diff")})
f.write_text(json.dumps(json.loads(f.read_text()) | dict(sim_real=out), ensure_ascii=False, indent=1) + "\n")
print(json.dumps({k: out[k] for k in ("all", "psf", "table")}, ensure_ascii=False, indent=1))
