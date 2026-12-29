"""The figures of the pages. Each takes the data of a version and returns HTML."""
from charts import points, signed, table


def fig(body, caption, tab=""):
    more = f"<details><summary>Numbers</summary>{tab}</details>" if tab else ""
    return f"<figure>{body}<figcaption>{caption}</figcaption>{more}</figure>"


def series(name, cls, pairs, **kw):
    return {"name": name, "cls": cls, "y": [p and p[0] for p in pairs], "err": [p and p[1] for p in pairs], **kw}


def cell(p, d):
    return f"{signed(p[0], d)} ± {p[1]:.{d}f}" if p else "no galaxies"


def once(d):
    o = d["once"]
    s = [series("one detection on the coadd", "old", o["once"], shape="square"), series("metadetection", "new", o["every"])]
    names = [f"{b}|{h}" if h else b for b, h in zip(o["bins"], o["share"])]
    svg = points(s, "m  [10⁻³]", (-180, 40), "Shear bias by distance to the nearest neighbor for one detection and for metadetection",
                 x=names, xlabel="distance to the nearest neighbor, and share of the galaxies", rule_after=0, height=360)
    return fig(svg, "<b>Multiplicative bias on 220 simulated tiles,</b> by distance to the nearest true neighbor with at least a tenth "
               "of the galaxy's flux. Galaxies have S/N &gt; 10 and a size above 0.4 of the PSF's.",
               table(["neighbor", "share", "one detection", "metadetection"],
                     [[b, h, cell(x, 1), cell(y, 1)] for b, h, x, y in zip(o["bins"], o["share"], o["once"], o["every"])]))


def once_short(d):
    o, i = d["once"], (0, 2, 6)
    s = [series("one detection on the coadd", "old", [o["once"][k] for k in i], shape="square"),
         series("metadetection", "new", [o["every"][k] for k in i])]
    svg = points(s, "m  [10⁻³]", (-180, 40), "Shear bias for one detection and for metadetection",
                 x=["all galaxies", "neighbor at 1 to 1.5″", "neighbor beyond 4″"], rule_after=0, height=300)
    return fig(svg, "<b>Multiplicative bias <i>m</i> on 220 simulated tiles,</b> the fractional error of the measured shear. "
               "Both methods measure the same images, and only the detection differs.")


M_CAPTION = " Bins are in true <i>r</i> magnitude, for galaxies measured at <i>r</i> &lt; 24.5."


def m(d):
    x = d["m"]
    return fig(points([series("all bands", "new", x["rgz"])], "m  [10⁻³]", (-8, 8), "Shear bias of the new pipeline by magnitude",
                      x=x["bins"], xlabel="true r magnitude", rule_after=0, height=300),
               f"<b>Multiplicative bias of the new version</b> on {x['pairs']} pairs of simulated tiles." + M_CAPTION)


def bands_m(d):
    x = d["m"]
    s = [series("<i>r</i>, <i>g</i> and <i>z</i>", "new", x["rgz"]), series("<i>r</i> alone", "grey", x["ronly"], shape="square")]
    for q, n in zip(s, ("r, g and z", "r alone")):
        q["name"] = n
    return fig(points(s, "m  [10⁻³]", (-10, 15), "Shear bias in all bands and in r alone by magnitude", x=x["bins"],
                      xlabel="true r magnitude", rule_after=0),
               f"<b>Multiplicative bias in all bands and in <i>r</i> alone,</b> on the same {x['pairs']} pairs of simulated tiles." + M_CAPTION,
               table(["magnitude", "r, g and z", "r alone"], [[b.replace("|", ", "), cell(p, 1), cell(q, 1)] for b, p, q in zip(x["bins"], x["rgz"], x["ronly"])]))


def excess(d):
    e = d["excess"]
    s = [series("50 real tiles", "new", e["real"]), series("220 simulated tiles", "grey", e["sim"], shape="square")]
    return fig(points(s, "excess response  [%]", (-5, 40), "Excess response of galaxies detected once, on real and simulated tiles",
                      x=e["bins"], xlabel="distance to the nearest neighbor in Subaru z"),
               "<b>Response with one detection relative to metadetection,</b> minus one. The points agree if the simulation has the right blending.",
               table(["neighbor", "real sky [%]", "simulation [%]"], [[b, cell(p, 1), cell(q, 1)] for b, p, q in zip(e["bins"], e["real"], e["sim"])]))


def leak(d):
    k = d["leak"]
    s = [series("search in all bands", "new", k["search_all"]), series("search in r alone", "grey", k["search_r"], shape="square")]
    return fig(points(s, "leakage α of the r PSF", (-.07, .03), "Leakage of the r PSF for all, bright and faint galaxies", x=k["bins"],
                      bands=[(-.015, .015, "limit")], digits=3, height=300),
               f"<b>Leakage of the <i>r</i> PSF</b> on {d['tiles']} real tiles.")


def euclid(d):
    out = []
    for k, title, top in (("found", "Euclid galaxies found  [%]", 100), ("nothing", "detections without a Euclid source  [%]", 18)):
        s = [series("DR6 catalog", "old", d["dr6"][k], x=d["dr6"]["x"], shape="square", dx=-3), series("new pipeline", "new", d["euclid"][k], x=d["euclid"]["x"], dx=3)]
        out.append(f"<div><h4>{title}</h4>" + points(s, "%", (0, top), title, xlim=(18, 25.5), xticks=range(18, 26), xlabel="r magnitude", height=300, W=430) + "</div>")
    rows = [[f"{x:g}", *(cell(d[c][k][i], 1) for k in ("found", "nothing") for c in ("dr6", "euclid"))] for i, x in enumerate(d["dr6"]["x"])]
    return fig('<div class="pair">' + "".join(out) + "</div>", "<b>Both catalogs against Euclid DR1,</b> on 26 tiles and before any cut, outside the star masks. "
               "Left is the share of Euclid's galaxies with a detection within 1″, right the share of detections with no Euclid source within 1″.",
               table(["r", "found, DR6", "found, new", "no source, DR6", "no source, new"], rows))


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


def xisys(d):
    v, n = d["xisys_v2"], d["xisys"]
    s = [{"name": "new catalog", "cls": "new", "x": n["theta"], "y": [q[0] for q in n["share"]], "err": [(q[0] - q[1], q[2] - q[0]) for q in n["share"]]}]
    lines = [{"name": "v2.0.1, mean PSF ellipticity left in", "cls": "old", "x": v["theta"], "y": v["mean_left_in"]},
             {"name": "v2.0.1, mean PSF ellipticity subtracted", "cls": "old", "x": v["theta"], "y": v["mean_off"], "dash": True}]
    rows = [[f"{t:g}", f"{a:.1f}", f"{b:.1f}", f"{q[0]:.1f} ({q[1]:.1f} to {q[2]:.1f})".replace("-", "−")]
            for t, a, b, q in zip(v["theta"], v["mean_left_in"], v["mean_off"], n["share"])]
    return fig(points(s, "share of ξ₊ from the PSF  [%]", (-5, 36), "Share of the shear correlation that the PSF adds, from 1 to 250 arcmin", curves=lines, height=360, **ANGLE),
               f"<b>Contribution of the PSF to the shear correlation ξ₊ at each angle,</b> for all galaxies. v2.0.1 is measured on the whole survey, and the new catalog on the {d['tiles']} test tiles, "
               "with its mean subtracted. Bars hold 68%. The PSF's contribution is measured, and ξ₊ is a theoretical prediction.",
               table(["θ [arcmin]", "v2.0.1, mean left in", "v2.0.1, mean subtracted", "new catalog (68%)"], rows))


def rho1(d):
    v, n = d["xisys_v2"], d["xisys"]
    keep = [i for i, t in enumerate(n["theta"]) if t > 5]
    s = [{"name": "new catalog", "cls": "new", "x": [n["theta"][i] for i in keep], "y": [n["rho1"][i][0] for i in keep], "err": [n["rho1"][i][1] for i in keep]}]
    lines = [{"name": "v2.0.1", "cls": "old", "x": [v["theta"][i] for i in keep], "y": [v["rho1"][i] for i in keep]}]
    return fig(points(s, "ρ₁  [10⁻⁹]", (-110, 90), "Correlation of the errors of the PSF model from 5 to 250 arcmin", curves=lines, height=320, **(ANGLE | dict(xlim=(5, 260), xticks=(5, 10, 30, 100, 250)))),
               "<b>Correlation of the PSF model's ellipticity errors, ρ₁,</b> on stars left out of the fit, with the mean subtracted. Below 5′ both are positive, and the new model's is about 0.5 to 0.7 times that of v2.0.1.")


def leak_g(d):
    return fig(points([series("r > 24.5", "new", d["leak"]["faint_r_z_g"])], "leakage α at r > 24.5", (-.07, .03),
                      "Leakage of the r, z and g PSF at r > 24.5", x=["r PSF", "z PSF", "g PSF"], bands=[(-.015, .015, "limit")], digits=3, height=280),
               "<b>Leakage of the PSF of each band at <i>r</i> &gt; 24.5,</b> fitted together for galaxies that have all three.")


def cosebis(d):
    out, sup = [], {-12: "⁻¹²", -11: "⁻¹¹", -10: "⁻¹⁰"}
    for r in d["bmodes"]["ranges"]:
        svg = points([series("B-mode", "new", r["b"])], f"Bₙ  [10{sup[r['unit']]}]", r["ylim"], f"COSEBIs B-modes at {r['name']}",
                     x=["1", "2", "3", "4", "5"], xlabel="mode n", digits=2, height=270, W=430)
        out.append(f"<div><h4>{r['name']}, p = {r['p']:.2f}</h4>{svg}</div>")
    return fig('<div class="pair">' + "".join(out) + "</div>",
               f"<b>COSEBIs B-modes of the new catalog,</b> on {d['area']} deg². Each panel has its own scale.")


def power(d):
    return table(["multipoles", "<i>p</i>"], [[a, f"{p:.2f}"] for a, p in d["bmodes"]["power"]])


def evidence(d):
    k, b = d["leak"], d["bmodes"]
    rows = [
        ["Shear bias <i>m</i>, blends included", f"({cell(d['m']['all'], 1)}) × 10⁻³", "within two errors of 0", '<a href="metadetection.html">metadetection</a>'],
        ["Shift of <i>m</i> from <i>g</i> and <i>z</i>", f"({cell(d['m']['diff'], 1)}) × 10⁻³", "3 × 10⁻³, for 100 pairs", '<a href="bands.html">bands</a>'],
        ["PSF contribution to ξ₊, 20 to 30′", "0.2% (0 to 0.7%)", "10%; v2.0.1 has 1.7 to 3.7%", '<a href="psf.html">PSF, 1 to 250′</a>'],
        ["PSF contribution to ξ₊, 100 to 250′", "below 2.4% at 68%", "10%; v2.0.1 has 4 to 35%", '<a href="psf.html">PSF, 1 to 250′</a>'],
        ["PSF area on held-out stars", f"{cell(d['psf_area'], 3)}%", "0.25%", '<a href="psf.html">PSF</a>'],
        ["B-modes, 1 to 250′", f"<i>p</i> = {b['ranges'][0]['p']:.2f}", "<i>p</i> &gt; 0.01", '<a href="b-modes.html">B-modes</a>'],
        ["Euclid galaxies found, <i>r</i> &lt; 24.5", f"{cell(d['euclid']['found_245'], 1)[1:]}%", "no more than 0.5 points below the DR6 catalog’s 88.4%", '<a href="#comparison">comparison</a>'],
        ["Detections without a Euclid source, <i>r</i> &lt; 24.5", f"<b>{cell(d['euclid']['nothing_245'], 1)[1:]}%, fails</b>", "at most 0.5 points above the DR6 catalog’s 1.1%", '<a href="#comparison">comparison</a>'],
        ["Photo-<i>z</i> scatter with the same code", cell(d["euclid"]["photoz_scatter"], 4)[1:], "not above PhotoPipe’s 0.0365", '<a href="#comparison">comparison</a>'],
        ["Repeat scatter of faint colors", "<b>fails</b> in <i>u</i>&nbsp;−&nbsp;<i>g</i>, <i>r</i>&nbsp;−&nbsp;<i>i</i> and <i>i</i>&nbsp;−&nbsp;<i>z</i>", "at most 5% above PhotoPipe’s", '<a href="#comparison">comparison</a>'],
    ]
    return table(["test", "result", "limit", "details"], rows)


FIGURES = {f.__name__: f for f in (once, once_short, m, bands_m, excess, leak, leak_v2, xisys, rho1, leak_g, cosebis, power, euclid)}
