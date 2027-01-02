"""The figures of the pages. Each takes the data of a version and returns HTML."""
import json
import math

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


def two_digits(p):
    return f"{p:.{max(2, 1 - math.floor(math.log10(p)))}f}"


def lowest(d, catalog=-1, angles="1 to 250′"):
    return two_digits(min(d["bmodes_survey"]["catalogs"][catalog]["ptes"][angles]))


def paper_ptes(d):
    catalogs = d["bmodes_survey"]["catalogs"]
    names = ["COSEBIs, modes 1 to 6", "COSEBIs, modes 1 to 20", "ξ<sub>+</sub><sup>B</sup>", "ξ<sub>−</sub><sup>B</sup>", "ξ<sub>+</sub><sup>B</sup> and ξ<sub>−</sub><sup>B</sup> together", "<i>C</i><sub>ℓ</sub><sup>BB</sup>"]
    columns = [(r, c) for r in catalogs[0]["ptes"] for c in catalogs]
    rows = [[n, *(two_digits(c["ptes"][r][i]) for r, c in columns)] for i, n in enumerate(names)]
    rows.append(["<b>lowest of the six</b>", *(f"<b>{two_digits(min(c['ptes'][r]))}</b>" for r, c in columns)])
    return table(["PTE of", *(f"{r}<br>{c['name']}" for r, c in columns)], rows)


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
    panels = [("r", "<i>r</i> magnitude", "r magnitude", (19, 24.5), False, range(19, 25)),
              ("snr", "Signal-to-noise", "S/N of the shape fit", (7, 500), True, (10, 30, 100, 300)),
              ("size", "Size", "area T of the galaxy over that of the PSF", (.2, 9), True, (.2, .5, 1, 2, 5)),
              ("e", "Ellipticity", "ellipticity |g|", (0, .76), False, (0, .2, .4, .6)),
              ("neighbor", "Close neighbors", "distance to the nearest detection  [arcsec]", (1.25, 8), False, range(2, 9))]
    sim = dict(name="simulated over real, minus one", cls="new", shape="dot")
    out = []
    for k, title, label, lim, log, xt in panels:
        q = x["panels"][k]
        mid = [math.sqrt(a * b) if log else (a + b) / 2 for a, b in zip(q["edges"], q["edges"][1:])]
        out.append(f"<div><h4>{title}</h4>" + points([series(**sim, pairs=q["ratio"], x=mid)], "shear weight, sim. / real − 1  [%]", (-45, 36), f"Shear weight on simulated over real tiles by {label}",
                                                     xlim=lim, log=log, xticks=xt, xlabel=label, height=290, W=W, key=False, back=(q["edges"], q["share"])) + "</div>")
    q = x["response"]
    out.append("<div><h4>Shear response</h4>" + points([series(**sim, pairs=q["ratio"], x=[(a + b) / 2 for a, b in zip(q["edges"], q["edges"][1:])])], "response, sim. / real − 1  [%]", (-4, 6),
                                                       "Shear response on simulated over real tiles by r magnitude", xlim=(18, 24.5), xticks=range(18, 25), xlabel="r magnitude", height=290, W=W, key=False) + "</div>")
    rows = [[n, f"{s:,g}".replace("-", "−"), f"{r:,g}".replace("-", "−"), cell(diff, 2 if not unit else 1) + unit] for n, s, r, diff, unit in x["table"]]
    return fig(legend([sim, dict(name="distribution of the shear weight on the real tiles", cls="band", shape="square")]) + '<div class="pair">' + "".join(out) + "</div>",
               f"<b>Galaxies on {x['pairs']} simulated tiles relative to the real tiles that they copy,</b> at <i>r</i> &lt; 24.5 with the same cuts and weights. In the first five panels a point gives the shear weight of its bin in the simulation relative to the real tiles. "
               "Errors come from leaving out one pair of tiles at a time. Bins with less than 0.25% of the weight are left out.",
               table(["quantity", "simulated", "real", "difference"], rows) + f"<p>* From {x['exposures']} exposures of four pairs, which were drawn again for this purpose. All means and fractions of galaxies use the shear weights.</p>", id="simulations-figure")


def m_shift(d):
    x, n = d["sim_real"]["shift"], 5
    s = [series("one detection", "old", x["once"][:n], shape="square"), series("metadetection", "new", x["meta"][:n])]
    return fig(points(s, "shift of m  [10⁻³]", (-7, 7), "Shift of the shear bias when the simulated galaxies get the real mix, for one detection and metadetection", x=x["names"][:n], bands=[(-6, 6, "allowed for differences between the skies")],
                      xlabel="property in which the simulated galaxies get the real mix", rule_after=3, height=320, digits=2),
               "<b>Shift of <i>m</i> when the simulated galaxies are weighted to the real mix,</b> on ten pairs of simulated tiles in <i>r</i>. The mix comes from the 100 tiles of the figure above. Errors include those of the mix.",
               table(["property", "one detection [10⁻³]", "metadetection [10⁻³]", "paired difference [10⁻³]"], [[a.replace("|", " "), *(cell(x[k][i], 2) for k in ("once", "meta", "diff"))] for i, a in enumerate(x["names"])]), id="shift")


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


def euclid_panels(new, dr6, x, where, full=True, empty_top=18):
    out = []
    for k, title, top in (("found", "Euclid galaxies detected  [%]", 100), ("empty", "Spurious detections  [%]", empty_top)):
        s = [series("DR6 catalog", "old", dr6[k], x=x, shape="square", dx=-3), series("new pipeline", "new", new[k], x=x, dx=3)]
        out.append(f"<div><h4>{title}</h4>" + points(s, "%", (0, top), title, xlim=(18, 25.5), xticks=range(18, 26), xlabel="r magnitude", height=300, W=430) + "</div>")
    c = lambda p, nd: f"{p[0]:.{nd}f} ± {p[1]:.{nd}f}" if p else "no galaxies"
    rows = [[f"{v:g}", *(c(q[k][i], nd) for k, nd in (("found", 1), ("empty", 2), ("nothing", 2)) for q in (dr6, new))] for i, v in enumerate(x)]
    return fig('<div class="pair">' + "".join(out) + "</div>", f"<b>Comparison of both catalogs with Euclid DR1</b> on {where}, before any cut and outside the star masks."
               + (" The left panel shows the fraction of Euclid's galaxies with a detection within 1″. The right panel shows the fraction of spurious detections, those with no entry in Euclid's catalog within 1″ and no compact source in its VIS image (excess VIS flux within 0.4″, above the surrounding annulus, below 10% of the detection's <i>r</i> flux)." if full else ""),
               table(["r", "detected, DR6", "detected, new", "spurious, DR6", "spurious, new", "not in Euclid's catalog, DR6", "not in Euclid's catalog, new"], rows))


def euclid(d):
    return euclid_panels(d["euclid"], d["dr6"], d["dr6"]["x"], "26 test tiles")


def euclid_new_sky(d):
    q = d["new_sky"]
    return euclid_panels(q["new"], q["dr6"], q["x"], f"{q['tiles']} survey tiles drawn before they were measured", empty_top=20)


def photometry(d):
    x = d["photometry"]
    s = [series("fluxes fitted on the coadds", "new", x["coadd"]), series("aperture fluxes on the metacalibrated images", "third", x["aperture"], shape="square")]
    return fig(points(s, "scatter relative to PhotoPipe", (0, 1.5), "Scatter of photometric redshifts and colors with our fluxes, relative to PhotoPipe", x=x["names"], bands=[(0, 1.05)], rule_after=0, height=300, digits=2),
               "<b>Scatter with our fluxes relative to that with PhotoPipe's,</b> for the same galaxies of <i>r</i> = 23 to 24.5. The first point is the scatter of photometric redshifts about spectroscopic ones. The others are the scatter of a color between two overlapping tiles. We had allowed values up to 1.05 for the colors (shaded).",
               table(["quantity", "fitted on the coadds", "aperture on the metacalibrated images"], [[n, *(f"{v[0]:.2f} ± {v[1]:.2f}" if v else "not measured" for v in (a, b))] for n, a, b in zip(x["names"], x["coadd"], x["aperture"])]))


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


def by_angle(d, key, ylabel, ylim, alt, digits=2, samples=None, **kw):
    s = samples or [("v2.0.1, same tiles", "old", "square", d["psf_v2"], -4), ("v2.0.1, whole survey", "old open", "square", d["psf_v2_whole"], 4), ("new catalog", "new", "circle", d["psf_new"], 0)]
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
    rows = [[f"{t:g}", s(a), s(b), s(c)] for t, a, b, c in zip(d["psf_new"]["theta"], d["psf_v2"]["share"], d["psf_new_all"]["share"], d["psf_new"]["share"])]
    samples = [("v2.0.1", "old", "square", d["psf_v2"], -4), ("new catalog, PSFs of r, g and z", "new", "circle", d["psf_new_all"], 0), ("new catalog, r PSF alone", "new hollow", "circle", d["psf_new"], 4)]
    return fig(by_angle(d, "share", "share of ξ₊ from the PSF  [%]", (-2, 11.5), "Share of the shear correlation that the PSF adds, from 1 to 250 arcmin", samples=samples,
                        curves=[{"name": "leakage and model errors as set below", "cls": "here"}])
               + '<div class="ctls">' + slider("al", "Leakage α", -.03, .03, .0001, .0015, 4) + slider("er", "Errors of the PSF model, relative to v2.0.1", 0, 2, .05, 1, 2) + '</div><p class="set">'
               + button("v2.0.1, one-point α", al=.0015, er=1) + button("no leakage", al=0, er=1) + button("no model errors", al=.0015, er=0) + button("leakage at our limit, 0.015", al=.015, er=0) + "</p>",
               "<b>Contribution of the PSF to the shear correlation ξ₊ at each angle,</b> on the survey's first 4,012 tiles, for galaxies taken as one sample. "
               "Orange points are v2.0.1 as released. Blue points are the new catalog at <i>r</i> &lt; 24.5, filled for the PSFs of all three bands and open for the <i>r</i> PSF alone. Bars hold 68%. The mean ellipticity of the PSF is subtracted, and ξ₊ is a theoretical prediction. The dashed line is the three-term model α²ρ₀ + 2αβρ₂ + β²ρ₁ from the PSF of v2.0.1 on the same tiles (omitting the PSF size-error terms ρ₃ to ρ₅), and the sliders change it.",
               table(["θ [arcmin]", "v2.0.1 [%]", "new catalog, r, g and z [%]", "new catalog, r alone [%]"], rows), "xisys")


def rho1(d):
    return fig(by_angle(d, "theta_rho1", "θ × ρ₁  [10⁻⁶ arcmin]", (-2, 5), "Correlation of the errors of the PSF model from 1 to 250 arcmin"),
               "<b>Correlation ρ₁ of the ellipticity errors of the <i>r</i> PSF model,</b> times the angle, on stars left out of the fit. Filled points are both catalogs on the survey's first 4,012 tiles, and open points are v2.0.1 on its whole area.")


def alpha(d):
    return fig(by_angle(d, "alpha", "leakage α(θ)", (-.04, .04), "Leakage of the PSF's ellipticity from 1 to 250 arcmin", digits=3),
               "<b>Leakage α of the <i>r</i> PSF at each angle,</b> on the same tiles as the previous figure. It is the correlation of the galaxies' shapes with the PSF's ellipticity over that of the PSF's ellipticity with itself.")


def color(d):
    s = [{"name": n, "cls": c, "shape": m, "x": q["x"], "y": [v[0] for v in q["alpha"]], "err": [v[1] for v in q["alpha"]]}
         for n, c, m, q in (("v2.0.1", "old", "square", d["color_v2"]), ("new catalog", "new", "circle", d["color_new"]))]
    return fig(points(s, "leakage α of the r PSF", (-.03, .05), "Leakage of the r PSF by color of the galaxy", xlim=(0, 2.3), xticks=(0, .5, 1, 1.5, 2),
                      xlabel="g − i of the galaxies", digits=3, height=300),
               "<b>Leakage of the <i>r</i> PSF by color of the galaxies,</b> on the same 992 test tiles. The bins in color are not matched in magnitude or size.")


def leak_g(d):
    return fig(points([series("r > 24.5", "new", d["leak"]["faint_r_z_g"])], "leakage α at r > 24.5", (-.07, .03),
                      "Leakage of the r, z and g PSF at r > 24.5", x=["r PSF", "z PSF", "g PSF"], bands=[(-.015, .015, "limit")], digits=3, height=280),
               "<b>Leakage of the PSF of each band at <i>r</i> &gt; 24.5,</b> fitted together for galaxies that have all three.")


def bmode_image(name, alt, width=""):
    return f'<img src="bmodes-{name}.png" alt="{alt}" style="width:100%{width and f";max-width:{width}"};margin-top:12px">'


BOXES = "Each box spans the values of the three catalogs, and its thick line marks that of the new catalog."


def cosebis(d):
    return fig(bmode_image("cosebis-versions", "B-mode COSEBIs of v2.0.0, v2.0.1 and survey-4 in units of their errors, modes 1 to 20, from 1 to 250 and from 1 to 12 arcmin"),
               f"<b>B-mode COSEBIs of three catalogs on the survey's first 4,012 tiles,</b> divided by their errors. The upper panel uses angles from 1 to 250′ and the lower panel angles from 1 to 12′. Modes 1 to 6 are shaded. {BOXES} The errors include only shape noise.", id="cosebis")


def pure(d):
    return fig(bmode_image("pure-eb-versions", "Pure B-modes of the two correlation functions of v2.0.0, v2.0.1 and survey-4 in units of their errors, from 1 to 250 arcmin")
               + bmode_image("pure-eb-pte-matrices", "PTE of the pure B-modes for every angular range in the three catalogs", "680px"),
               f"<b>Pure B-mode correlation functions on the same tiles.</b> Top: ξ<sub>+</sub><sup>B</sup> and ξ<sub>−</sub><sup>B</sup> divided by their errors, which include only shape noise. {BOXES} "
               "Bottom: PTE for every angular range from θ<sub>min</sub> to θ<sub>max</sub>. Fully saturated blue marks a PTE below 0.05, and fully saturated red a PTE above 0.95.")


def power(d):
    return fig(bmode_image("cl-versions", "B-mode and EB power spectra of v2.0.0, v2.0.1 and survey-4 in units of their errors")
               + bmode_image("cl-pte-matrices", "PTE of the B-mode power spectrum for every range of multipoles in the three catalogs"),
               f"<b>B-mode and EB power spectra on the same tiles.</b> Top: <i>C</i><sub>ℓ</sub><sup>BB</sup> and <i>C</i><sub>ℓ</sub><sup>EB</sup> divided by their errors, after subtracting the mean of the simulated skies. {BOXES} "
               "The errors are the scatter among 100 simulated skies for each older catalog and 166 for the new catalog. Bottom: PTE of <i>C</i><sub>ℓ</sub><sup>BB</sup> for every range of multipoles from ℓ<sub>min</sub> to ℓ<sub>max</sub>.", id="power")


def displaced_chip(d):
    return fig('<img src="displaced-chip.png" alt="Five sources in a Subaru g coadd, four of them double, and the distance between the two images of each source" style="width:100%;max-width:760px;mix-blend-mode:multiply">',
               "<b>Sources on a displaced chip in a Subaru <i>g</i> coadd.</b> This coadd combines two exposures of 2016 with one of 2024. Left: four sources appear double, and a star that moved by 0.74″ between the exposures appears single. "
               "Right: distance between the two images of each source. The exposure of 2024 was aligned on the moving star as if it had stayed in place, which displaced all other sources.")


def script_data(d, page):
    """What a page's script needs beside the charts."""
    return dict(chips=d["chips"], psf_terms=d["psf_terms"]) if page == "psf" else None


def evidence(d):
    s, k, q = d["bmodes_survey"], d["psf_survey"], d["precision"]
    miss = lambda x: f"<b>{x}, misses limit</b>"
    M, B, P, V, C = ('<a href="%s">%s</a>' % x for x in (("metadetection.html", "metadetection"), ("bands.html", "bands"), ("psf.html", "PSF"), ("b-modes.html", "B-modes"), ("#comparison", "comparison")))
    ns = d["new_sky"]
    test, pairs, new_sky_where = f"992 test tiles, {d['test']['version']}", f"{d['m']['pairs']} simulated pairs", f"{ns['tiles']} independent survey tiles, {d['version']}"
    rows = [
        ["Shape-noise power σ²/<i>n</i><sub>eff</sub>, <i>r</i> &lt; 24.5", f"{q['gain']} times smaller than in v2.0.1 ({q['n']} against {q['n_v2']} galaxies per arcmin², σ = {q['sigma']} against {q['sigma_v2']})", f"{q['tiles']:,} survey tiles, {d['version']}", "none was set", '<a href="#precision">precision</a>'],
        ["Two-point response calibration (32 cells), 1 to 250′", "|<i>m</i><sub>cal</sub>(θ)| &lt; 0.4 × 10⁻³ across 1.1 to 250′ (both all tiles and 3,387 new tiles)", f"6,779 survey tiles, {d['version']}", "none was set", '<a href="../status.html">status</a>'],
        ["B-modes of the first survey tiles, 1 to 250′", f"lowest of six PTEs: {lowest(d)} (v2.0.1 on the same tiles: {lowest(d, 1)}, v2.0.0: {lowest(d, 0)})", f"{s['tiles']:,} survey tiles, {d['version']}", "not below 0.003 to 0.007, the 5th percentile for catalogs without B-modes (test of the B-modes paper, limit from the test tiles)", V],
        ["Smooth B-mode fitted to the same tiles, amplitude <i>A</i>", f"{cell(s['additive'], 2)} (<i>p</i> = 0.0023); v2.0.1 on the same tiles: {cell(s['additive_v201'], 2)}", f"{s['tiles']:,} survey tiles, {d['version']}", "no separate limit; it causes our earlier test to fail at 5% (<i>p</i> = 0.0075)", V],
        ["The same B-mode on 4,727 other tiles (including 1,128 fresh without <i>z</i>), power in 10⁻¹²", "1.0 ± 1.6 for all pairs (first tiles: 5.9 ± 1.6; all 8,695 tiles: 3.9 ± 1.1, of which PSF errors make 2.4, leaving 1.5 ± 1.1 overall and 0.6 ± 2.0 on tiles with <i>z</i>); by redshift, the 1,128 fresh tiles without <i>z</i> give 6.3 ± 4.1 (undecided at 1.7:1 until all 5,927 finish around 5 January; all tiles without <i>z</i> leave 6.9 ± 2.0 after star PSF errors), without displaced Subaru <i>g</i> chips", f"4,727 further tiles, {d['version']}", "no limit; expected on the 1,128 fresh tiles without <i>z</i>: +8.6 for an error vs +1.5 for chance", V],
        ["Shape error in E against B (ours minus Euclid DR1, radius &gt; 0.45″), power in 10⁻¹²", "<i>B</i> = +4.49 ± 1.21, <i>E</i> = +3.92 ± 1.00 (<i>E</i>/<i>B</i> = 0.87 ± 0.30; all galaxies: 1.03 ± 0.24; lensing leak −0.012 ± 0.028); falls steeply with galaxy size like PSF errors", f"362 survey tiles with <i>z</i> (6.55M galaxies), {d['version']}", "<i>E</i>/<i>B</i> consistent with 1 to ±0.30", '<a href="b-modes.html#euclid-shapes">B-modes</a>'],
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
        ["Contribution of the <i>r</i> PSF to ξ₊, 20 to 30′", "0.1% (−0.1 to 0.3%); v2.0.1 on the same tiles: 1.5% (0.5 to 3.1%, depending on the weights of the stars)", f"{s['tiles']:,} survey tiles, {d['version']}", "none for this range", P],
        ["Contribution of the PSFs of <i>r</i>, <i>g</i> and <i>z</i> to ξ₊, 1 to 5′", "2.4% (2.1 to 2.7%); v2.0.1: 4.2%", f"{s['tiles']:,} survey tiles, {d['version']}", "none for this range", '<a href="psf.html#by-angle">PSF</a>'],
        ["The same at 12 to 83′ and at 83 to 250′", "2.1% (1.6 to 2.8%) and 4.5% (3.2 to 6.3%); v2.0.1: 1.7% and 2.5%", f"{s['tiles']:,} survey tiles, {d['version']}", "10% at 83 to 250′", '<a href="psf.html#by-angle">PSF</a>'],
        ["Euclid galaxies detected, <i>r</i> &lt; 24.5", f"{cell(ns['new']['found_245'], 1)[1:]}% (DR6: {cell(ns['dr6']['found_245'], 1)[1:]}%)", new_sky_where, "no more than 0.5 percentage points below the DR6 catalog", C],
        ["Detections without an entry in Euclid's catalog, <i>r</i> &lt; 24.5", miss(f"{cell(ns['new']['nothing_245'], 2)[1:]}%") + f" (DR6: {cell(ns['dr6']['nothing_245'], 2)[1:]}%)", new_sky_where, "at most 0.5 percentage points above the DR6 catalog", C],
        ["Spurious detections (also without a source in Euclid's VIS image), <i>r</i> &lt; 24.5", miss(f"{cell(ns['new']['empty_245'], 2)[1:]}%") + f" (DR6: {cell(ns['dr6']['empty_245'], 2)[1:]}%; 0.85% on the 28 tiles with <i>A</i><sub><i>r</i></sub> &lt; 0.12; 0.65% on 26 test tiles)", new_sky_where, "at most 0.5 percentage points above the DR6 catalog, and within 0.2 points or 3σ of the 26 test tiles", C],
        ["Shear weight on spurious detections, <i>r</i> &lt; 24.5", f"{cell(ns['new']['empty_weight'], 3)[1:]}% (v2.0.1: {cell(ns['dr6']['empty_weight'], 3)[1:]}%; 0.32% on the 6 tiles with <i>A</i><sub><i>r</i></sub> ≥ 0.25)", new_sky_where, "below 0.15%", C],
        ["Stellar contamination in the shear sample, <i>r</i> &lt; 24.5", "0.135 ± 0.003% of shear weight (0.214% without star cut)", f"182 survey tiles under Euclid DR1 (lat. 36–48°), {d['version']}", "none was set", C],
        ["Photo-<i>z</i> scatter with the same code", cell(d["euclid"]["photoz_scatter"], 4)[1:], "test tiles, survey-3", "not above PhotoPipe’s 0.0365", C],
        ["Color scatter of faint galaxies between overlapping tiles, <i>r</i> = 23 to 24.5", "relative to PhotoPipe’s: 1.03 ± 0.07 in <i>u</i>&nbsp;−&nbsp;<i>g</i>, 0.48 ± 0.02 in <i>g</i>&nbsp;−&nbsp;<i>r</i>, 0.61 ± 0.04 in <i>r</i>&nbsp;−&nbsp;<i>i</i>, 0.66 ± 0.03 in <i>i</i>&nbsp;−&nbsp;<i>z</i>", "36 test tiles, survey-3", "at most 1.05", C],
        ["The same scatter for the fluxes used for shear-sample redshifts, <i>u</i>&nbsp;−&nbsp;<i>g</i>", miss("1.19 ± 0.08"), "36 test tiles, survey-3", "at most 1.05", C],
    ]
    return table(["test", "result", "measured on", "limit", "details"], rows)


FIGURES = {f.__name__: f for f in (toy_m, once, once_short, once_candide, m, m_cuts, m_shift, paper_ptes, bands_m, sim_real, injected, gain, bands_map, excess, leak, leak_v2, xisys, rho1, alpha, color, leak_g, cosebis, pure, power, displaced_chip, euclid, euclid_new_sky, photometry)}
