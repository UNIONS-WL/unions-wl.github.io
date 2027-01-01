"""The figures of the pages. Each takes the data of a version and returns HTML."""
import json

from charts import legend, points, signed, table


def fig(body, caption, tab="", id=""):
    more = f"<details><summary>Numbers</summary>{tab}</details>" if tab else ""
    return f"<figure{f' id={id}' if id else ''}>{body}<figcaption>{caption}</figcaption>{more}</figure>"


def series(name, cls, pairs, **kw):
    return {"name": name, "cls": cls, "y": [p and p[0] for p in pairs], "err": [p and p[1] for p in pairs], **kw}


def cell(p, d):
    return f"{signed(p[0], d)} ± {p[1]:.{d}f}" if p else "no galaxies"


def once(d):
    o = d["once"]
    s = [series("one detection on the coadd", "old", o["once"], shape="square"), series("metadetection", "new", o["every"])]
    names = [f"{b}|{h}" if h else b for b, h in zip(o["bins"], o["share"])]
    svg = points(s, "m  [10⁻³]", (-180, 40), "Shear bias as a function of distance to the nearest neighbor for one detection and for metadetection",
                 x=names, xlabel="distance to the nearest neighbor, and fraction of the galaxies", rule_after=0, height=360)
    return fig(svg, "<b>Multiplicative bias on 220 simulated tiles</b> as a function of distance to the nearest true neighbor with at least a tenth "
               "of the galaxy's flux. Galaxies are selected to have S/N &gt; 10 and a size above 0.4 times that of the PSF.",
               table(["neighbor distance", "fraction", "one detection", "metadetection"],
                     [[b, h, cell(x, 1), cell(y, 1)] for b, h, x, y in zip(o["bins"], o["share"], o["once"], o["every"])]))


def once_short(d):
    o, i = d["once"], (0, 2, 6)
    s = [series("one detection on the coadd", "old", [o["once"][k] for k in i], shape="square"),
         series("metadetection", "new", [o["every"][k] for k in i])]
    svg = points(s, "m  [10⁻³]", (-180, 40), "Shear bias for one detection and for metadetection",
                 x=["all galaxies", "neighbor at 1 to 1.5″", "neighbor beyond 4″"], rule_after=0, height=300)
    return fig(svg, "<b>Multiplicative bias <i>m</i> on 220 simulated tiles.</b> The bias <i>m</i> is the fractional error of the measured shear. "
               "Both methods measure the same images, and only the detection differs.")


def once_candide(d):
    c, W = d["once_candide"], 430
    key_s = [series("one detection on the coadd", "old", c["mag_once"], shape="square"),
             series("metadetection", "new", c["mag_every"])]
    left = ("<div><h4>By true <i>r</i> magnitude</h4>"
            + points(key_s, "m  [10⁻³]", (-70, 30), "Shear bias by true r magnitude on 10 pairs of simulated tiles",
                     x=[b.replace(" to ", "–") for b in c["mag_bins"]], xlabel="true r magnitude", rule_after=0, height=320, W=W, key=False) + "</div>")
    nb_s = [series("one detection on the coadd", "old", c["nb_once"], shape="square"),
            series("metadetection", "new", c["nb_every"])]
    nb_x = [f"{b.replace(' to ', '–')}|{s}" for b, s in zip(c["nb_bins"], c["nb_share"])]
    right = ("<div><h4>By distance to nearest true neighbor</h4>"
             + points(nb_s, "m  [10⁻³]", (-120, 65), "Shear bias by neighbor distance on 10 pairs of simulated tiles",
                      x=nb_x, xlabel="distance to the neighbor, share of the response", height=320, W=W, key=False) + "</div>")
    rows = [[b.replace("|", ", "), cell(o, 1), cell(e, 1), cell(df, 1), ""] for b, o, e, df in zip(c["mag_bins"], c["mag_once"], c["mag_every"], c["mag_diff"])]
    rows += [[f"neighbor {b} ({s})", cell(o, 1), cell(e, 1), cell(df, 1), cell(sd, 1)]
             for b, s, o, e, df, sd in zip(c["nb_bins"], c["nb_share"], c["nb_once"], c["nb_every"], c["nb_diff"], c["nb_share_diff"])]
    return fig(legend(key_s) + '<div class="pair">' + left + right + "</div>",
               f"<b>One detection and metadetection in the current pipeline on {c['pairs']} pairs of simulated tiles ({c['tiles']} tiles, <i>r</i> alone),</b> "
               "with survey cuts, score weights and per-image <i>r</i> &lt; 24.5. Neighbors are true galaxies with <i>r</i> &lt; 26. The two runs differ only in whether detection is repeated on the sheared images (ShapePipe <code>087490879</code> against <code>2798a99ab</code>, identical to <code>9e0cae238</code> in <i>r</i>). "
               f"For all galaxies, one detection gives <i>m</i> = ({cell(c['once'], 1)}) × 10⁻³ and metadetection ({cell(c['every'], 1)}) × 10⁻³, with a paired difference of ({cell(c['diff'], 1)}) × 10⁻³.",
               table(["sample", "one detection [10⁻³]", "metadetection [10⁻³]", "paired difference [10⁻³]", "contribution to difference [10⁻³]"], rows))


M_CAPTION = " Bins are in true <i>r</i> magnitude, for galaxies measured at <i>r</i> &lt; 24.5."


def m(d):
    x = d["m"]
    return fig(points([series("all bands", "new", x["rgz"])], "m  [10⁻³]", (-6, 12), "Shear bias of the survey's pipeline version as a function of magnitude",
                      x=x["bins"], xlabel="true r magnitude", rule_after=0, height=300),
               f"<b>Multiplicative bias of <code>{d['version']}</code></b> on {x['pairs']} pairs of simulated tiles, with the survey's cuts and weights." + M_CAPTION,
               table(["magnitude", "<i>m</i> [10⁻³]"], [[b.replace("|", ", "), cell(p, 2)] for b, p in zip(x["bins"], x["rgz"])]))


def m_cuts(d):
    c, W = d["m_cuts"], 430
    s = lambda k: [series("one detection", "old", c["once_" + k], x=c["snr"], shape="square"), series("metadetection", "new", c["every_" + k], x=c["snr"])]
    panel = lambda k, title: f"<div><h4>{title}</h4>" + points(s(k), "m  [10⁻³]", (-34, 6), f"Shear bias against the lower limit in S/N, {title}", xlim=(4, 16), xticks=c["snr"], xlabel="lower limit in S/N", height=320, W=W, key=False) + "</div>"
    rows = [[n, *(cell(c[k][i], 1) for k in ("once_des", "every_des", "once_score", "every_score"))] for i, n in enumerate(c["snr"])]
    return fig(legend(s("des")) + '<div class="pair">' + panel("des", "Weights by S/N and size, as in v2.0.1") + panel("score", "Weights of the new catalog") + "</div>",
               f"<b>Multiplicative bias as a function of the lower S/N limit,</b> on {c['tiles']} simulated tiles in <i>r</i>, for galaxies with more than 0.4 times the area of the PSF. "
               "The errors, 0.8 to 1.1 × 10⁻³, are about as large as the symbols. All points of a method use the same tiles, so the difference between successive points has a smaller uncertainty, 0.5 to 1.0 × 10⁻³.",
               table(["S/N above", "one detection, weights as in v2.0.1", "metadetection, weights as in v2.0.1", "one detection, new weights", "metadetection, new weights"], rows))


def paper_ptes(d):
    s = d["bmodes_survey"]
    return table(["statistic", "PTE, 1 to 250′", "PTE, 12 to 83′"], [[n, f"{a:.2f}", f"{b:.3f}" if b < .1 else f"{b:.2f}"] for n, a, b in s["tests"]])


def bands_m(d):
    x = d["m_bands"]
    s = [series("r, g and z", "new", x["rgz"]), series("r alone", "grey", x["ronly"], shape="square")]
    return fig(points(s, "m  [10⁻³]", (-10, 15), "Shear bias in all bands and in r alone by magnitude", x=x["bins"],
                      xlabel="true r magnitude", rule_after=0),
               f"<b>Multiplicative bias in all bands and in <i>r</i> alone,</b> on the same {x['pairs']} pairs of simulated tiles with <code>{x['version']}</code>." + M_CAPTION
               + " The first point leaves out the 1.5% of galaxies for which the simulation drew a wrong Subaru PSF, and the bins contain them.",
               table(["magnitude", "r, g and z", "r alone"], [[b.replace("|", ", "), cell(p, 1), cell(q, 1)] for b, p, q in zip(x["bins"], x["rgz"], x["ronly"])]))


def sim_real(d):
    x, W = d["sim_real"], 430
    panel = lambda k, title, lim: f"<div><h4>{title}</h4>" + points([series("simulated over real, minus one", "new", x[k])], "simulated / real − 1  [%]", lim, f"{title}, simulated relative to real tiles",
                                                                  x=[b.replace(" to ", "|to ") for b in x["bins"]], xlabel="r magnitude", height=310, W=W, key=False) + "</div>"
    rows = [[b, f"{s:,}", f"{r:,}", cell(c, 1), cell(R, 1), cell(e, 1)] for b, (s, r), c, R, e in zip(x["bins"], x["per_tile"], x["count"], x["response"], x["ellipticity"])]
    return fig('<div class="pair">' + panel("count", "Number of galaxies", (-20, 10)) + panel("response", "Shear response", (-6, 8)) + "</div>",
               "<b>Galaxies on 100 simulated tiles relative to the real tiles that they copy,</b> with the same cuts and weights. Errors come from leaving out one pair of tiles at a time.",
               table(["r", "per tile, simulated", "per tile, real", "number [%]", "response [%]", "rms ellipticity [%]"], rows), id="simulations-figure")


def injected(d):
    x = d["injected"]
    return fig(points([series("real minus simulated", "new", x["diff"])], "Δm, real − simulated  [10⁻³]", (-16, 20), "Difference in shear bias between galaxies added to real and to simulated images",
                      x=x["names"], rule_after=3, height=310),
               "<b>Difference in <i>m</i> between the same sheared galaxies injected into real images and into their simulated copies.</b> The first four points use 61 tiles in <i>r</i> alone, and points two to four use a fixed list of galaxies detected in both. Galaxies injected within 1.5″ of a brighter one are excluded. The last two points use 31 other tiles in <i>r</i>, <i>g</i> and <i>z</i>.",
               table(["sample", "real − simulated [10⁻³]"], [[a.replace("|", ", "), cell(v, 1)] for a, v in zip(x["names"], x["diff"])]))


def gain(d):
    g, W = d["gain"], 430
    a = [series("r, g and z", "new", g["rgz"]), series("r and z", "gold", g["rz"], shape="diamond"), series("r and g", "third", g["rg"], shape="square")]
    out = [f"<div><h4>{t}</h4>" + points(s, "gain in information  [%]", (-8, 56), f"Gain in shear information, {t}", x=g["bins"], xlabel="galaxies brighter than r", height=320, W=W, key=False) + "</div>"
           for t, s in ((f"{g['tiles_gz']} tiles with g and z", a), (f"{g['tiles_g']} tiles with g alone", [series("r and g", "third", g["rg_only"], shape="square")]))]
    rows = [[b, *(cell(g[k][i], 1) for k in ("rgz", "rz", "rg", "rg_only"))] for i, b in enumerate(g["bins"])]
    return fig(legend(a) + '<div class="pair">' + "".join(out) + "</div>", "<b>Gain in shear information over <i>r</i> alone on the same real tiles,</b> for all galaxies brighter than the magnitude on the axis. "
               "The errors come from leaving out one tile at a time.", table(["r below", "r, g, z [%]", "r, z [%]", "r, g [%]", "r, g on tiles without z [%]"], rows))


def bands_map(d):
    key = legend([{"name": f"{n}, {a} deg²", "cls": c, "shape": "square"} for n, a, c in (("r, g and z", "3,372", "new"), ("r and g", "1,605", "third"), ("r and z", "31", "gold"), ("r alone", "525", "grey"))])
    return fig(key + '<img src="bands-map.png" alt="Map of the survey by the bands that each tile has" style="width:100%;max-width:760px">', "<b>Bands available for the shapes in each tile of the survey,</b> with declination on the left. The areas leave out parts of tiles that Subaru did not cover, before removing star and defect masks.")


def excess(d):
    e = d["excess"]
    s = [series("50 real tiles", "new", e["real"]), series("220 simulated tiles", "grey", e["sim"], shape="square")]
    return fig(points(s, "excess response  [%]", (-5, 40), "Excess response with one detection, on real and simulated tiles",
                      x=e["bins"], xlabel="distance to the nearest neighbor in Subaru z"),
               "<b>Excess response,</b> defined as the ratio of the response with one detection to that with metadetection, minus one. The two sets of points agree if the simulation has the right blending.",
               table(["neighbor distance", "real tiles [%]", "simulation [%]"], [[b, cell(p, 1), cell(q, 1)] for b, p, q in zip(e["bins"], e["real"], e["sim"])]))


def leak(d):
    k = d["leak"]
    s = [series("detection in all bands", "new", k["search_all"]), series("detection in r alone", "grey", k["search_r"], shape="square")]
    return fig(points(s, "leakage α of the r PSF", (-.07, .03), "Leakage of the r PSF for all, bright and faint galaxies", x=k["bins"],
                      bands=[(-.015, .015, "limit")], digits=3, height=300),
               f"<b>Leakage of the <i>r</i> PSF</b> on {d['test']['tiles']} real tiles.")


def euclid(d):
    out = []
    for k, title, top in (("found", "Euclid galaxies detected  [%]", 100), ("empty", "detections empty in Euclid VIS  [%]", 18)):
        s = [series("DR6 catalog", "old", d["dr6"][k], x=d["dr6"]["x"], shape="square", dx=-3), series("new pipeline", "new", d["euclid"][k], x=d["euclid"]["x"], dx=3)]
        out.append(f"<div><h4>{title}</h4>" + points(s, "%", (0, top), title, xlim=(18, 25.5), xticks=range(18, 26), xlabel="r magnitude", height=300, W=430) + "</div>")
    ucell = lambda p, nd: f"{p[0]:.{nd}f} ± {p[1]:.{nd}f}" if p else "no galaxies"
    rows = [[f"{x:g}", *(ucell(d[c][k][i], nd) for k, nd in (("found", 1), ("empty", 2), ("unlisted", 2)) for c in ("dr6", "euclid"))] for i, x in enumerate(d["dr6"]["x"])]
    return fig('<div class="pair">' + "".join(out) + "</div>", "<b>Comparison of both catalogs with Euclid DR1</b> on 26 tiles, before any cut and outside the star masks. "
               "The left panel shows the fraction of Euclid's galaxies with a detection within 1″. The right panel shows the fraction of empty detections, those with no entry in Euclid's catalog within 1″ and no compact source in its VIS image (excess VIS flux within 0.4″, above the surrounding annulus, below 10% of the detection's <i>r</i> flux).",
               table(["r", "detected, DR6", "detected, new", "empty in VIS, DR6", "empty in VIS, new", "unlisted, DR6", "unlisted, new"], rows))


def leak_v2(d):
    old, new, out = d["leak_v2"], d["leak_new"], []
    for k, label in (("mag", "r magnitude"), ("size", "galaxy size T over PSF size")):
        s = [series("v2.0.1", "old", old[k], shape="square"), series("new catalog", "new", new[k])]
        out.append(points(s, "leakage α of the r PSF", (-.05, .05), f"Leakage of the r PSF by {label} in v2.0.1 and the new catalog",
                          x=old[k + "_bins"], xlabel=label, bands=[(-.015, .015, "limit")], digits=3, height=300))
    rows = [[b, cell(p, 3), cell(q, 3)] for k in ("mag", "size") for b, p, q in zip(old[k + "_bins"], old[k], new[k])]
    return fig("".join(out), f"<b>Leakage of the <i>r</i> PSF in both catalogs,</b> on the same {new['tiles']} tiles with the same estimator. "
               "Each catalog has its own cuts and weights, and each bin its own response.", table(["bin", "v2.0.1", "new catalog"], rows))


ANGLE = dict(xlim=(1, 260), log=True, xticks=(1, 3, 10, 30, 100, 250), xlabel="separation θ  [arcmin]")


def by_angle(d, key, ylabel, ylim, alt, digits=2, whole=True, **kw):
    s = [("v2.0.1, same tiles", "old", "square", d["psf_v2"], -4), ("new catalog", "new", "circle", d["psf_new"], 0)]
    if whole:
        s.insert(1, ("v2.0.1, whole survey", "old open", "square", d["psf_v2_whole"], 4))
    return points([{"name": n, "cls": c, "shape": m, "x": q["theta"], "y": [v[0] for v in q[key]],
                    "err": [v[1] if len(v) == 2 else v[1:] for v in q[key]], "dx": dx} for n, c, m, q, dx in s],
                  ylabel, ylim, alt, digits=digits, height=350, **ANGLE, **kw)


def slider(id, label, lo, hi, step, value, digits=0, unit=""):
    return (f'<div class="ctl"><label for="{id}">{label}</label><output data-for="{id}" data-digits="{digits}" data-unit="{unit}"></output>'
            f'<input id="{id}" type="range" min="{lo}" max="{hi}" step="{step}" value="{value}"></div>')


def button(label, **values):
    return f"<button type=button data-set='{json.dumps(values)}'>{label}</button>"


def toy_m(d):
    return '<div id="toy_m">' + points([], "m with one detection  [10⁻³]", (-600, 100), "Bias with one detection in the toy model, as a function of distance between the galaxies", xlim=(.5, 2), xticks=(.5, 1, 1.5, 2),
                                       xlabel="distance between the galaxies  [arcsec]", height=280) + "</div>"


def xisys(d):
    s = lambda v: f"{v[0]:.1f} ({v[0]-v[1]:.1f} to {v[0]+v[2]:.1f})".replace("-", "−")
    rows = [[f"{t:g}", s(a), s(b), s(c)] for t, a, b, c in zip(d["psf_new"]["theta"], d["psf_v2"]["share"], d["psf_new"]["share"], d["psf_v2_whole"]["share"])]
    return fig(by_angle(d, "share", "share of ξ₊ from the PSF  [%]", (-2, 11.5), "Share of the shear correlation that the PSF adds, from 1 to 250 arcmin",
                        curves=[{"name": "leakage and model errors as set below", "cls": "here"}])
               + '<div class="ctls">' + slider("al", "Leakage α", -.03, .03, .0001, .0014, 4) + slider("er", "Errors of the PSF model, relative to v2.0.1", 0, 2, .05, 1, 2) + '</div><p class="set">'
               + button("v2.0.1, one-point α", al=.0014, er=1) + button("no leakage", al=0, er=1) + button("no model errors", al=.0014, er=0) + button("leakage at our limit, 0.015", al=.015, er=0) + "</p>",
               "<b>Contribution of the PSF to the shear correlation ξ₊ at each angle,</b> for galaxies taken as one sample. "
               "Filled points are both catalogs on the same 992 tiles at <i>r</i> &lt; 24.5, and open points are v2.0.1 as released on its whole area. Bars hold 68%. The mean ellipticity of the PSF is subtracted, and ξ₊ is a theoretical prediction. The dashed line is the three-term model α²ρ₀ + 2αβρ₂ + β²ρ₁ from the PSF of v2.0.1 on its whole area (omitting the PSF size-error terms ρ₃ to ρ₅), and the sliders change it.",
               table(["θ [arcmin]", "v2.0.1, same tiles [%]", "new catalog [%]", "v2.0.1, whole survey [%]"], rows), "xisys")


def rho1(d):
    return fig(by_angle(d, "theta_rho1", "θ × ρ₁  [10⁻⁶ arcmin]", (-2, 5), "Correlation of the errors of the PSF model from 1 to 250 arcmin"),
               "<b>Correlation ρ₁ of the PSF model's ellipticity errors,</b> times the angle, on stars left out of the fit.")


def alpha(d):
    return fig(by_angle(d, "alpha", "leakage α(θ)", (-.04, .04), "Leakage of the PSF's ellipticity from 1 to 250 arcmin", digits=3),
               "<b>Leakage α at each angle,</b> the correlation of the galaxies' shapes with the PSF's ellipticity over that of the PSF's ellipticity with itself.")


def color(d):
    s = [{"name": n, "cls": c, "shape": m, "x": q["x"], "y": [v[0] for v in q["alpha"]], "err": [v[1] for v in q["alpha"]]}
         for n, c, m, q in (("v2.0.1", "old", "square", d["color_v2"]), ("new catalog", "new", "circle", d["color_new"]))]
    return fig(points(s, "leakage α of the r PSF", (-.03, .05), "Leakage of the r PSF by color of the galaxy", xlim=(0, 2.3), xticks=(0, .5, 1, 1.5, 2),
                      xlabel="g − i of the galaxies", digits=3, height=300),
               "<b>Leakage by color of the galaxies,</b> on the same tiles. The bins in color are not matched in magnitude or size.")


def leak_g(d):
    return fig(points([series("r > 24.5", "new", d["leak"]["faint_r_z_g"])], "leakage α at r > 24.5", (-.07, .03),
                      "Leakage of the r, z and g PSF at r > 24.5", x=["r PSF", "z PSF", "g PSF"], bands=[(-.015, .015, "limit")], digits=3, height=280),
               "<b>Leakage of the PSF of each band at <i>r</i> &gt; 24.5,</b> fitted together for galaxies that have all three.")


def cosebis(d):
    rows, sup = [], {-12: "⁻¹²", -11: "⁻¹¹", -10: "⁻¹⁰"}
    for r, q in zip(d["bmodes"]["ranges"], d["bmodes_v2"]["ranges"]):
        rows += [[r["name"], n + 1, f"10{sup[r['unit']]}", cell(x, 2), cell(y, 2)] for n, (x, y) in enumerate(zip(q["b"], r["b"]))]
    summary = ", ".join(f"{r['name']}: p = {q['p']:.2f} (v2.0.1) vs {r['p']:.2f} ({d['test']['version']})" for r, q in zip(d["bmodes"]["ranges"][:2], d["bmodes_v2"]["ranges"][:2]))
    return fig('<img src="bmodes-cosebis-versions.png" alt="Paper II COSEBIs B-mode version comparison (Bn/sigma) on 1 to 250 arcmin and 1 to 12 arcmin" style="width:100%">',
               f"<b>COSEBIs B-mode version comparison on the same 992 tiles</b> (Paper II format: <i>B</i><sub>n</sub> / σ<sub>n</sub> across modes 1 to 20, with modes 1 to 6 shaded; boxes span the versions and the horizontal line marks <code>{d["test"]["version"]}</code>). First-5-mode null tests: {summary}.",
               table(["range", "n", "unit", "v2.0.1", "new catalog"], rows), id="cosebis")


def pure(d):
    new, old = d["bmodes"], d["bmodes_v2"]
    rows = [[f"{t:g}", *(cell(c[q]["b"][i], 2) for q in ("xip_B", "xim_B") for c in (old, new))] for i, t in enumerate(new["theta"])]
    return fig('<img src="bmodes-pure-eb-versions.png" alt="Paper II pure E/B B-mode version comparison (xi_B/sigma) from 1 to 250 arcmin" style="width:100%">'
               '<img src="bmodes-pure-eb-pte-matrices.png" alt="Paper II configuration-space pure-B PTE matrices for v2.0.1 and the new catalog" style="width:100%;max-width:680px;margin-top:16px">',
               f"<b>Pure B-mode correlation functions and scale-cut PTE matrices on the same 992 tiles</b> (Paper II format; total ξ<sub>±</sub> is omitted to keep E-modes off this page). Top: ξ<sub>+</sub><sup>B</sup> / σ and ξ<sub>−</sub><sup>B</sup> / σ from 1 to 250′ (1 to 250′ null tests: ξ<sub>+</sub><sup>B</sup> <i>p</i> = {old['xip_B']['p']:.2f} vs {new['xip_B']['p']:.2f}, ξ<sub>−</sub><sup>B</sup> <i>p</i> = {old['xim_B']['p']:.2f} vs {new['xim_B']['p']:.2f}). Bottom: PTE across all (θ<sub>min</sub>, θ<sub>max</sub>) scale cuts with Hartlap-corrected 200-sky covariances (solid blue below 0.05, solid red above 0.95).",
               table(["θ [arcmin]", "ξ₊, v2.0.1", "ξ₊, new", "ξ₋, v2.0.1", "ξ₋, new"], rows))


def power(d):
    new, old, whole = d["bmodes"], d["bmodes_v2"], d["bmodes_v2_whole"]
    rows = [[a, f"{q:.3f}", f"{p:.3f}", f"{w:.3f}"] for (a, p), (_, q), (_, w) in zip(new["power"], old["power"], whole["power"])]
    return fig('<img src="bmodes-cl-versions.png" alt="Paper II harmonic-space C_ell^BB/sigma and C_ell^EB/sigma version comparison on a square-root ell scale" style="width:100%">'
               '<img src="bmodes-cl-pte-matrices.png" alt="Paper II harmonic-space C_ell^BB PTE matrices for v2.0.1 on 992 tiles, the new catalog on 992 tiles, and v2.0.1 on the whole survey" style="width:100%;margin-top:16px">',
               f"<b>Harmonic-space B-mode power spectra and scale-cut PTE matrices</b> (Paper II format). Top: <i>C</i><sub>ℓ</sub><sup>BB</sup> / σ and <i>C</i><sub>ℓ</sub><sup>EB</sup> / σ on the square-root ℓ scale after subtracting simulated-sky E-to-B leakage and close-pair white noise; boxes span the versions and the horizontal line marks <code>{d["test"]["version"]}</code>. Bottom: <i>C</i><sub>ℓ</sub><sup>BB</sup> PTE matrices over (ℓ<sub>min</sub>, ℓ<sub>max</sub>). Additive template amplitude <i>A</i>: {cell(old['additive'], 2)} (v2.0.1, 992 tiles), {cell(new['additive'], 2)} (<code>{d["test"]["version"]}</code>, 992 tiles), and {cell(whole['additive'], 2)} (v2.0.1, {whole['area']:,.0f} deg²).", id="power") \
        + table(["multipoles", "<i>p</i>, v2.0.1 on the same tiles", "<i>p</i>, new catalog", "<i>p</i>, v2.0.1 on its whole area"], rows)


def script_data(d, page):
    """What a page's script needs beside the charts."""
    return dict(chips=d["chips"], psf_terms=d["psf_terms"]) if page == "psf" else None


def evidence(d):
    b, s, k, q = d["bmodes"], d["bmodes_survey"], d["psf_survey"], d["precision"]
    miss = lambda x: f"<b>{x}, misses limit</b>"
    M, B, P, V, C = ('<a href="%s">%s</a>' % x for x in (("metadetection.html", "metadetection"), ("bands.html", "bands"), ("psf.html", "PSF"), ("b-modes.html", "B-modes"), ("#comparison", "comparison")))
    test, pairs, euclid = f"992 test tiles, {d['test']['version']}", f"{d['m']['pairs']} simulated pairs", "26 test tiles, survey-3"
    rows = [
        ["Shape-noise power σ²/<i>n</i><sub>eff</sub>, <i>r</i> &lt; 24.5", f"{q['gain']} times smaller than in v2.0.1 ({q['n']} against {q['n_v2']} galaxies per arcmin², σ = {q['sigma']} against {q['sigma_v2']})", f"{q['tiles']:,} survey tiles, {d['version']}", "none was set", '<a href="#precision">precision</a>'],
        ["B-modes of the first survey tiles, 1 to 250′", f"lowest of six PTEs: {s['pte']}", f"{s['tiles']:,} survey tiles, {d['version']}", "not below 0.003 to 0.007, the 5th percentile for catalogs without B-modes (test of the B-modes paper, limit from the test tiles)", V],
        ["Smooth B-mode fitted to the same tiles, amplitude <i>A</i>", f"{cell(s['additive'], 2)} (<i>p</i> = 0.0023)", f"{s['tiles']:,} survey tiles, {d['version']}", "no separate limit; it causes our earlier test to fail at 5% (<i>p</i> = 0.0075)", V],
        ["B-modes, 1 to 250′", f"<i>p</i> = {b['ranges'][0]['p']:.2f}", test, "<i>p</i> &gt; 0.01", V],
        ["Difference of the B-modes between two versions, 1 to 12′", miss("<i>p</i> ≈ 0.001"), "992 test tiles, survey-3 and survey-2", "<i>p</i> &gt; 0.005", V],
        ["Shear bias <i>m</i>, blends included", miss(f"({cell(d['m']['all'], 2)}) × 10⁻³"), f"{pairs}, {d['version']}", "within two standard errors of 0", M],
        ["Difference in <i>m</i>, one detection minus metadetection", f"({cell(d['once_candide']['diff'], 1)}) × 10⁻³ ({cell(d['once_candide']['once'], 1)} vs {cell(d['once_candide']['every'], 1)})", "10 simulated pairs, <i>r</i> alone", "difference &gt; 3σ below 0, error &lt; 3 × 10⁻³, |<i>m</i><sub>meta</sub>| &lt; |<i>m</i><sub>once</sub>|/2 and &lt; 2σ", M],
        ["Change in <i>m</i> when the lower S/N limit is lowered from 15 to 5", "−14.5 × 10⁻³ with one detection, at most 1.5 × 10⁻³ with metadetection", "220 simulated tiles, December release candidate", "none was set", '<a href="metadetection.html#selection">selection</a>'],
        ["Change in <i>m</i> from adding <i>g</i> and <i>z</i>", f"({cell(d['m_bands']['diff'], 1)}) × 10⁻³", f"{pairs}, survey-2", "|Δ<i>m</i>| &lt; 3 × 10⁻³", B],
        ["Gain in shear information from <i>g</i> and <i>z</i>, <i>r</i> &lt; 24.5", f"{cell(d['gain']['rgz_245'], 1)}%", "24 test tiles, survey-2", "above zero by three standard errors", B],
        ["Additional gain from <i>g</i> over <i>r</i> and <i>z</i>, <i>r</i> &lt; 24.5", miss(f"{cell(d['gain']['g_on_rz_245'], 1)}%"), "24 test tiles, survey-2", "at least 3%", B],
        ["Leakage of the <i>r</i> PSF, <i>r</i> &lt; 24.5", cell(k["leak_r"], 4), f"{k['tiles']} survey tiles, {d['version']}", "|α| &lt; 0.015", P],
        ["Leakage of the <i>g</i> PSF, <i>r</i> &gt; 24.5", miss(cell(d["leak"]["faint_r_z_g"][2], 3)), f"{d['test']['tiles']} test tiles, {d['test']['version']}", "|α| &lt; 0.015", P],
        ["Residual of the <i>r</i> PSF area at held-out stars", f"{cell(k['area'], 3)}%", f"{k['tiles']} survey tiles, {d['version']}", "0.25%", P],
        ["Contribution of the <i>r</i> PSF to ξ₊, 20 to 30′", "0.3% (−0.1 to 0.8%)", test, "none for this range; 1.3% in v2.0.1 (1.0 to 2.6%, depending on the weights of the stars)", P],
        ["Contribution of the <i>r</i> PSF to ξ₊, 83 to 250′", "0.2% (−0.2 to 1.5%)", test, "10%; 1.9% in v2.0.1", P],
        ["Contribution of errors of the Subaru <i>g</i> PSF to ξ₊", "0.5% at 12 to 83′, 1.3% at 83 to 250′", f"3,233 survey tiles, {d['version']}", "none was set", '<a href="psf.html#subaru">PSF</a>'],
        ["Euclid galaxies detected, <i>r</i> &lt; 24.5", f"{cell(d['euclid']['found_245'], 1)[1:]}%", euclid, "no more than 0.5 percentage points below the DR6 catalog’s 88.4%", C],
        ["Detections missing from Euclid's catalog, <i>r</i> &lt; 24.5", miss(f"{cell(d['euclid']['nothing_245'], 2)[1:]}%"), euclid, f"at most 0.5 percentage points above the DR6 catalog’s {d['dr6']['nothing_245'][0]:.2f}%", C],
        ["Detections empty in Euclid's VIS image, <i>r</i> &lt; 24.5", f"{cell(d['euclid']['empty_245'], 2)[1:]}%", euclid, f"none fixed in advance; the DR6 catalog has {d['dr6']['empty_245'][0]:.2f}%", C],
        ["Photo-<i>z</i> scatter with the same code", cell(d["euclid"]["photoz_scatter"], 4)[1:], "test tiles, survey-3", "not above PhotoPipe’s 0.0365", C],
        ["Color scatter of faint galaxies between overlapping tiles, <i>r</i> = 23 to 24.5", "relative to PhotoPipe’s: 1.03 ± 0.07 in <i>u</i>&nbsp;−&nbsp;<i>g</i>, 0.48 ± 0.02 in <i>g</i>&nbsp;−&nbsp;<i>r</i>, 0.61 ± 0.04 in <i>r</i>&nbsp;−&nbsp;<i>i</i>, 0.66 ± 0.03 in <i>i</i>&nbsp;−&nbsp;<i>z</i>", "36 test tiles, survey-3", "at most 1.05", C],
        ["The same scatter for the fluxes used for shear-sample redshifts, <i>u</i>&nbsp;−&nbsp;<i>g</i>", miss("1.19 ± 0.08"), "36 test tiles, survey-3", "at most 1.05", C],
    ]
    return table(["test", "result", "measured on", "limit", "details"], rows)


FIGURES = {f.__name__: f for f in (toy_m, once, once_short, once_candide, m, m_cuts, paper_ptes, bands_m, sim_real, injected, gain, bands_map, excess, leak, leak_v2, xisys, rho1, alpha, color, leak_g, cosebis, pure, power, euclid)}
