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
    s = [series("r, g and z", "new", x["rgz"]), series("r alone", "grey", x["ronly"], shape="square")]
    return fig(points(s, "m  [10⁻³]", (-10, 15), "Shear bias in all bands and in r alone by magnitude", x=x["bins"],
                      xlabel="true r magnitude", rule_after=0),
               f"<b>Multiplicative bias in all bands and in <i>r</i> alone,</b> on the same {x['pairs']} pairs of simulated tiles." + M_CAPTION,
               table(["magnitude", "r, g and z", "r alone"], [[b.replace("|", ", "), cell(p, 1), cell(q, 1)] for b, p, q in zip(x["bins"], x["rgz"], x["ronly"])]))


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
    return fig(points(s, "excess response  [%]", (-5, 40), "Excess response of galaxies detected once, on real and simulated tiles",
                      x=e["bins"], xlabel="distance to the nearest neighbor in Subaru z"),
               "<b>Response with one detection relative to metadetection,</b> minus one. The points agree if the simulation has the right blending.",
               table(["neighbor", "real sky [%]", "simulation [%]"], [[b, cell(p, 1), cell(q, 1)] for b, p, q in zip(e["bins"], e["real"], e["sim"])]))


def leak(d):
    k = d["leak"]
    s = [series("detection in all bands", "new", k["search_all"]), series("detection in r alone", "grey", k["search_r"], shape="square")]
    return fig(points(s, "leakage α of the r PSF", (-.07, .03), "Leakage of the r PSF for all, bright and faint galaxies", x=k["bins"],
                      bands=[(-.015, .015, "limit")], digits=3, height=300),
               f"<b>Leakage of the <i>r</i> PSF</b> on {d['tiles']} real tiles.")


def euclid(d):
    out = []
    for k, title, top in (("found", "Euclid galaxies found  [%]", 100), ("nothing", "detections not in Euclid's list  [%]", 18)):
        s = [series("DR6 catalog", "old", d["dr6"][k], x=d["dr6"]["x"], shape="square", dx=-3), series("new pipeline", "new", d["euclid"][k], x=d["euclid"]["x"], dx=3)]
        out.append(f"<div><h4>{title}</h4>" + points(s, "%", (0, top), title, xlim=(18, 25.5), xticks=range(18, 26), xlabel="r magnitude", height=300, W=430) + "</div>")
    rows = [[f"{x:g}", *(cell(d[c][k][i], 1) for k in ("found", "nothing") for c in ("dr6", "euclid"))] for i, x in enumerate(d["dr6"]["x"])]
    return fig('<div class="pair">' + "".join(out) + "</div>", "<b>Both catalogs against Euclid DR1,</b> on 26 tiles and before any cut, outside the star masks. "
               "Left is the share of Euclid's galaxies with a detection within 1″, right the share of detections with no entry in Euclid's list within 1″.",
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
    return '<div id="toy_m">' + points([], "m of one detection  [10⁻³]", (-600, 100), "Bias of one detection in the sketch, by distance between the galaxies", xlim=(.5, 2), xticks=(.5, 1, 1.5, 2),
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


def amplitude(id):
    """Slider for the additive B-mode, and the names of its two figures' curve."""
    ctl = '<div class="ctls">' + slider(id, "Amplitude A of an additive B-mode", 0, 3, .01, .55, 2) + '</div><p class="set">'
    return ctl + button("v2.0.1, 0.55", **{id: .55}) + button("v2.0.0, 0.76", **{id: .76}) + button("none", **{id: 0}) + button("three times larger", **{id: 2.28}) + "</p>"


V2, NEW = dict(name="v2.0.1", cls="old", shape="square"), dict(name="new catalog", cls="new", shape="circle")
ADDED = {"name": "additive B-mode, amplitude as set below", "cls": "here"}


def around_zero(*curves):
    """Limits of an axis that holds every point with its error."""
    top = 1.12 * max(abs(v) + e for c in curves for v, e in c)
    return (-top, top)


def cosebis(d):
    out, rows, sup = [], [], {-12: "⁻¹²", -11: "⁻¹¹", -10: "⁻¹⁰"}
    for r, q in zip(d["bmodes"]["ranges"], d["bmodes_v2"]["ranges"]):
        svg = points([series(pairs=q["b"], **V2), series(pairs=r["b"], **NEW)], f"Bₙ  [10{sup[r['unit']]}]", around_zero(r["b"], q["b"]), f"COSEBIs B-modes of both catalogs at {r['name']}",
                     x=["1", "2", "3", "4", "5"], xlabel="mode n", digits=2, height=270, W=430, key=False)
        out.append(f"<div><h4>{r['name']}</h4><p class=chance>p = {q['p']:.2f} for v2.0.1, {r['p']:.2f} for the new catalog</p>{svg}</div>")
        rows += [[r["name"], n + 1, f"10{sup[r['unit']]}", cell(x, 2), cell(y, 2)] for n, (x, y) in enumerate(zip(q["b"], r["b"]))]
    return fig(legend([V2, NEW], [ADDED]) + '<div class="pair">' + "".join(out) + "</div>" + amplitude("amp"),
               "<b>COSEBIs B-modes of both catalogs on the same tiles.</b> Each panel has its own scale. The dashed line is what an additive B-mode of the kind found in v2.0.0 and v2.0.1 adds, C<sub>ℓ</sub> = A × 2.6 × 10⁻¹¹ exp(−(ℓ/2000)²).",
               table(["range", "n", "unit", "v2.0.1", "new catalog"], rows), id="cosebis")


def pure(d):
    new, old, out, rows = d["bmodes"], d["bmodes_v2"], [], []
    for q, t in (("xip_B", "ξ₊"), ("xim_B", "ξ₋")):
        s = [series(pairs=old[q]["b"], x=old["theta"], dx=-3, **V2), series(pairs=new[q]["b"], x=new["theta"], dx=3, **NEW)]
        svg = points(s, f"θ × B-mode of {t}  [10⁻⁴ arcmin]", around_zero(old[q]["b"], new[q]["b"]), f"Pure B-mode of {t} for both catalogs", digits=2, height=300, key=False, **ANGLE)
        out.append(f"<h4>B-mode of {t}</h4><p class=chance>p = {old[q]['p']:.2f} for v2.0.1, {new[q]['p']:.2f} for the new catalog</p>{svg}")
    rows = [[f"{t:g}", *(cell(c[q]["b"][i], 2) for q in ("xip_B", "xim_B") for c in (old, new))] for i, t in enumerate(new["theta"])]
    return fig(legend([V2, NEW]) + "".join(out), "<b>Pure B-modes of the shear correlation functions,</b> times the angle, in 20 bins from 1 to 250′ on the same tiles.",
               table(["θ [arcmin]", "ξ₊, v2.0.1", "ξ₊, new", "ξ₋, v2.0.1", "ξ₋, new"], rows))


MULTIPOLES = dict(xlim=(80, 4600), log=True, xticks=(100, 200, 500, 1000, 2000, 4000), xlabel="multipole ℓ", ylabel="ℓ C(ℓ), BB  [10⁻⁸]", digits=2, height=300, key=False)


def power(d):
    new, old, whole = d["bmodes"], d["bmodes_v2"], d["bmodes_v2_whole"]
    chance = lambda *c: "A = " + ", ".join(f"{cell(q['additive'], 2)} for {n}" for q, n in c)
    same = points([series(pairs=old["bb"], x=old["ell"], dx=-3, **V2), series(pairs=new["bb"], x=new["ell"], dx=3, **NEW)], ylim=around_zero(old["bb"], new["bb"]),
                  alt="B-mode power spectrum of both catalogs on the same tiles", **MULTIPOLES)
    all_ = points([series("v2.0.1, whole survey", "old open", whole["bb"], x=whole["ell"], shape="square")], ylim=around_zero(whole["bb"], [(1.75, 0)]),
                  alt="B-mode power spectrum of v2.0.1 on its whole area", **MULTIPOLES)
    rows = [[a, f"{q:.3f}", f"{p:.3f}", f"{w:.3f}"] for (a, p), (_, q), (_, w) in zip(new["power"], old["power"], whole["power"])]
    return fig(legend([V2, dict(name="v2.0.1, whole survey", cls="old open", shape="square"), NEW], [ADDED]) + f"<h4>Both catalogs on the same tiles</h4><p class=chance>{chance((old, 'v2.0.1'), (new, 'the new catalog'))}</p>{same}"
               f"<h4>v2.0.1 on its whole area, {whole['area']:,.0f} deg²</h4><p class=chance>{chance((whole, 'v2.0.1'))}</p>{all_}" + amplitude("amp2"),
               "<b>B-mode power spectrum,</b> times the multipole, in 12 bands. The noise and the E-mode that the mask leaks are subtracted. The dashed line is the additive B-mode with the amplitude A of the slider.", id="power") \
        + table(["multipoles", "<i>p</i>, v2.0.1 on the same tiles", "<i>p</i>, new catalog", "<i>p</i>, v2.0.1 on its whole area"], rows)


def script_data(d, page):
    """What a page's script needs beside the charts."""
    if page == "psf":
        return dict(chips=d["chips"], psf_terms=d["psf_terms"])
    return dict(ranges=[dict(unit=r["unit"], template=d["bmode_template"][r["name"]]) for r in d["bmodes"]["ranges"]])


def evidence(d):
    k, b = d["leak"], d["bmodes"]
    rows = [
        ["Shear bias <i>m</i>, blends included", f"({cell(d['m']['all'], 1)}) × 10⁻³ (+3.7 ± 0.9 with 4-sim mean response; smaller-shear test pending)", "within two errors of 0", '<a href="metadetection.html">metadetection</a>'],
        ["Shift of <i>m</i> from <i>g</i> and <i>z</i>", f"({cell(d['m']['diff'], 1)}) × 10⁻³", "3 × 10⁻³", '<a href="bands.html">bands</a>'],
        ["Shear information from <i>g</i> and <i>z</i>, <i>r</i> &lt; 24.5", f"{cell(d['gain']['rgz_245'], 1)}%", "above zero by three errors", '<a href="bands.html">bands</a>'],
        ["Additional information from <i>g</i> on top of <i>r</i> and <i>z</i>, <i>r</i> &lt; 24.5", f"<b>{cell(d['gain']['g_on_rz_245'], 1)}%, misses limit</b>", "at least 3%", '<a href="bands.html">bands</a>'],
        ["PSF contribution to ξ₊, 20 to 30′", "0.3% (−0.1 to 0.8%)", "10%; v2.0.1 has 1.3%", '<a href="psf.html">PSF, 1 to 250′</a>'],
        ["PSF contribution to ξ₊, 100 to 250′", "median at most 0.8%, with 68% errors of 1 to 3%", "10%; v2.0.1 has 1.5 to 4% on same tiles (2.5 to 4.1% whole area)", '<a href="psf.html">PSF, 1 to 250′</a>'],
        ["PSF area on held-out stars", f"{cell(d['psf_area'], 3)}%", "0.25%", '<a href="psf.html">PSF</a>'],
        ["B-modes, 1 to 250′", f"<i>p</i> = {b['ranges'][0]['p']:.2f}", "<i>p</i> &gt; 0.01", '<a href="b-modes.html">B-modes</a>'],
        ["Additive B-mode, amplitude <i>A</i>", cell(b["additive"], 2), f"<i>p</i> &gt; 0.01; v2.0.1 has {cell(d['bmodes_v2_whole']['additive'], 2)} on its whole area", '<a href="b-modes.html">B-modes</a>'],
        ["Euclid galaxies found, <i>r</i> &lt; 24.5", f"{cell(d['euclid']['found_245'], 1)[1:]}%", "no more than 0.5 points below the DR6 catalog’s 88.4%", '<a href="#comparison">comparison</a>'],
        ["Detections not in Euclid's list, <i>r</i> &lt; 24.5", f"<b>{cell(d['euclid']['nothing_245'], 1)[1:]}%, fails</b>", "at most 0.5 points above the DR6 catalog’s 1.1%", '<a href="#comparison">comparison</a>'],
        ["Photo-<i>z</i> scatter with the same code", cell(d["euclid"]["photoz_scatter"], 4)[1:], "not above PhotoPipe’s 0.0365", '<a href="#comparison">comparison</a>'],
        ["Repeat scatter of faint colors", "<b>fails</b> in <i>u</i>&nbsp;−&nbsp;<i>g</i>, <i>g</i>&nbsp;−&nbsp;<i>r</i>, <i>r</i>&nbsp;−&nbsp;<i>i</i> and <i>i</i>&nbsp;−&nbsp;<i>z</i>", "at most 5% above PhotoPipe’s", '<a href="#comparison">comparison</a>'],
    ]
    return table(["test", "result", "limit", "details"], rows)


FIGURES = {f.__name__: f for f in (toy_m, once, once_short, m, bands_m, gain, bands_map, excess, leak, leak_v2, xisys, rho1, alpha, color, leak_g, cosebis, pure, power, euclid)}
