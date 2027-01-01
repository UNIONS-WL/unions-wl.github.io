"""Inline SVG charts of points with errors. Colors come from pages.css."""
import json
import math
from html import escape

L, R, T = 82, 14, 14


def ticks(lo, hi, n=5):
    raw = (hi - lo) / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(s * mag for s in (1, 2, 2.5, 5, 10) if s * mag >= raw)
    k = math.ceil(lo / step - 1e-9)
    while k * step <= hi + 1e-9 * step:
        yield round(k * step, 10)
        k += 1


def num(v):
    s = f"{v:g}"
    return s.replace("-", "−")


def signed(v, digits):
    return f"{v:+.{digits}f}".replace("-", "−")


def text(x, y, s, anchor="middle", cls="t"):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" class="{cls}">{s}</text>'


def marker(shape, x, y, cls):
    if shape == "dot":
        return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" class="m {cls}"/>'
    if shape == "square":
        return f'<rect x="{x-4.5:.1f}" y="{y-4.5:.1f}" width="9" height="9" class="m {cls}"/>'
    if shape == "diamond":
        return f'<path d="M{x:.1f} {y-6:.1f}l6 6l-6 6l-6-6z" class="m {cls}"/>'
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="5" class="m {cls}"/>'


def legend(series, curves=()):
    if len(series) + len(curves) < 2:
        return ""
    keys = "".join(
        f'<span><svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">'
        f'{marker(s.get("shape", "circle"), 7, 7, s["cls"])}</svg>{s["name"]}</span>' for s in series)
    keys += "".join(
        f'<span><svg width="26" height="14" viewBox="0 0 26 14" style="width:26px" aria-hidden="true"><path d="M1 7H25" class="line {c["cls"]}"'
        f'{" stroke-dasharray='6 5'" if c.get("dash") else ""}/></svg>{c["name"]}</span>' for c in curves)
    return f'<div class="legend">{keys}</div>'


def points(series, ylabel, ylim, alt, x=None, xlabel="", xlim=None, log=False, bands=(), height=330,
           digits=1, rule_after=None, xticks=None, W=720, curves=(), key=True, back=None):
    """Points with errors against categories (`x` a list of names) or numbers (each series has its own `x`).

    A series is {name, cls, y, err, shape?, x?}; None leaves a point out. `bands` are (lo, hi) or
    (lo, hi, label), shaded across the plot. A point below the plot becomes an arrow with its value.
    `back` is a histogram (edges, shares) drawn behind the points against numbers, its highest bar 45% of the plot.
    `err` is a number or (down, up). `curves` are lines {name, cls, x, y, dash?}, cut at the top of the plot; without x they are only named in the legend and a script draws them. Returns legend (unless `key` is false) and SVG.
    """
    names = x if xlim is None else None
    two = any("|" in n for n in names) if names else False
    B = 34 + (20 if two else 0) + (24 if xlabel else 0)
    H = height
    pw, ph = W - L - R, H - T - B
    sy = lambda v: T + ph * (ylim[1] - v) / (ylim[1] - ylim[0])
    clip = lambda v: min(max(v, ylim[0]), ylim[1])
    if names:
        slot = pw / len(names)
        sx = lambda i: L + slot * (i + .5)
    else:
        f = math.log10 if log else float
        sx = lambda v: L + pw * (f(v) - f(xlim[0])) / (f(xlim[1]) - f(xlim[0]))
    ax = json.dumps(dict(L=L, T=T, w=pw, h=ph, y=ylim, x=xlim, log=log, n=len(names or ())))  # for js/lib.js
    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{escape(alt)}" data-ax=\'{ax}\'>']
    for b in bands:
        out.append(f'<rect x="{L}" y="{sy(b[1]):.1f}" width="{pw}" height="{sy(b[0])-sy(b[1]):.1f}" class="band"/>')
        if len(b) > 2:
            out.append(text(W - R - 6, sy(b[1]) + 14, b[2], "end"))
    if back:
        bars = [(sx(a), sx(b), v / (sx(b) - sx(a))) for a, b, v in zip(back[0], back[0][1:], back[1])]
        top = max(b[2] for b in bars)
        out += [f'<rect x="{a:.1f}" y="{H-B-.45*ph*v/top:.1f}" width="{b-a:.1f}" height="{.45*ph*v/top:.1f}" class="band"/>' for a, b, v in bars]
    for v in ticks(*ylim):
        out.append(f'<line x1="{L}" x2="{W-R}" y1="{sy(v):.1f}" y2="{sy(v):.1f}" class="{"zero" if v == 0 else "grid"}"/>')
        out.append(text(L - 8, sy(v) + 4, num(v), "end"))
    out.append(f'<text transform="translate(18 {T+ph/2:.1f}) rotate(-90)" text-anchor="middle" class="t ax">{ylabel}</text>')
    if names:
        for i, n in enumerate(names):
            for j, part in enumerate(n.split("|")):
                out.append(text(sx(i), H - B + 21 + 19 * j, part))
        if rule_after is not None:
            xr = L + slot * (rule_after + 1)
            out.append(f'<line x1="{xr:.1f}" x2="{xr:.1f}" y1="{T}" y2="{H-B}" class="rule"/>')
    else:
        for v in xticks:
            out.append(f'<line x1="{sx(v):.1f}" x2="{sx(v):.1f}" y1="{H-B}" y2="{H-B+5}" class="tick"/>')
            out.append(text(sx(v), H - B + 21, num(v)))
    if xlabel:
        out.append(text(L + pw / 2, H - 5, xlabel, cls="t ax"))
    for c in (c for c in curves if "x" in c):
        d = "M" + "L".join(f"{sx(a):.1f} {sy(clip(b)):.1f}" for a, b in zip(c["x"], c["y"]) if b <= ylim[1])
        out.append(f'<path d="{d}" fill="none" class="line {c["cls"]}"{" stroke-dasharray='6 5'" if c.get("dash") else ""}><title>{escape(c["name"])}</title></path>')
    n = len(series)
    for k, s in enumerate(series):
        dx = (k - (n - 1) / 2) * min(20, slot / (n + 1.2)) if names else s.get("dx", 0)
        for i, (y, e) in enumerate(zip(s["y"], s["err"])):
            if y is None:
                continue
            px = (sx(i) if names else sx(s["x"][i])) + dx
            if y < ylim[0]:
                foot = sy(ylim[0])
                out.append(f'<path d="M{px:.1f} {foot-34:.1f}V{foot-3:.1f}m-5 -8l5 8l5 -8" fill="none" class="e {s["cls"]}"/>'
                           + text(px - 9, foot - 14, f"{signed(y, 2)} ± {e:.2f}", "end"))
                continue
            where = names[i].replace("|", " ") if names else f"{s['x'][i]:g}"
            lo, hi = e if isinstance(e, (list, tuple)) else (e, e)
            tip = f'{s["name"]}, {where}: {signed(y, digits)} ' + (f'± {lo:.{digits}f}' if lo == hi else f'(+{hi:.{digits}f}, −{lo:.{digits}f})')
            out.append(f'<g><title>{escape(tip)}</title><rect x="{px-9:.1f}" y="{T}" width="18" height="{ph}" fill="transparent"/>'
                       f'<line x1="{px:.1f}" x2="{px:.1f}" y1="{sy(clip(y-lo)):.1f}" y2="{sy(clip(y+hi)):.1f}" class="e {s["cls"]}"/>'
                       f'{marker(s.get("shape", "circle"), px, sy(clip(y)), s["cls"])}</g>')
    out.append("</svg>")
    return (legend(series, curves) if key else "") + "".join(out)


def table(head, rows):
    th = "".join(f"<th>{h}</th>" for h in head)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'
