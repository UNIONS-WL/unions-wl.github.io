// A pair of round Gaussian galaxies under shear: detection finds the peaks, moments with a round Gaussian weight measure the shape.
// Everything is exact, so the only difference between the two methods is when the detection happens.
const GAL = .22, WEIGHT = .35, FILTER = .56 / 2.355;  // widths of a galaxy before the PSF, of the weight and of the detection filter, arcsec
const sq = v => v * v;

// Galaxies of flux 1 and f at -d/2 and +d/2 from the center, at angle phi, on a sky sheared by g along x.
function pair(d, phi, f, g, psf) {
  const x = (1 + g) * d / 2 * Math.cos(phi), y = (1 - g) * d / 2 * Math.sin(phi);
  return { f: [1, f], x: [-x, x], y: [-y, y], a: sq(GAL * (1 + g)) + sq(psf), b: sq(GAL * (1 - g)) + sq(psf) };
}
// The peaks lie on the line between the two galaxies: one or two maxima of exp(-t²/2) + f exp(-(t-s)²/2).
function detect(p) {
  const dx = p.x[1] - p.x[0], dy = p.y[1] - p.y[0], s = Math.sqrt(dx * dx / (p.a + sq(FILTER)) + dy * dy / (p.b + sq(FILTER))), f = p.f[1];
  const climb = t => { for (let i = 0; i < 80; i++) { const u = Math.exp(-t * t / 2), v = f * Math.exp(-sq(t - s) / 2), n = s * v / (u + v); if (Math.abs(n - t) < 1e-10) break; t = n; } return t; };
  const at = t => [p.x[0] + dx * t / s, p.y[0] + dy * t / s];
  const r = Math.sqrt(Math.max(0, s * s - 4)), top = (s + r) / 2, two = s > 2 && Math.abs(Math.log(f)) < s * r / 2 - 2 * Math.log(top);
  return two ? [at(climb(0)), at(climb(s))] : [at(climb(f < 1 ? 0 : s / 2))];
}
// Fraction of a normal distribution below t, and its density.
const density = t => Math.exp(-t * t / 2) / 2.5066283;
function below(t) {
  const z = Math.abs(t) / Math.SQRT2, k = 1 / (1 + .3275911 * z), q = k * (.254829592 + k * (-.284496736 + k * (1.421413741 + k * (-1.453152027 + k * 1.061405429)))) * Math.exp(-z * z) / 2;
  return t > 0 ? 1 - q : q;
}
// Ellipticity about c of the light on c's side of the line halfway to the other detection: exact moments of cut Gaussians.
function shape(p, c, other) {
  const w = WEIGHT * WEIGHT, A = p.a * w / (p.a + w), B = p.b * w / (p.b + w); let xx = 0, yy = 0, nx = 1, ny = 0, h = 1e3;
  if (other) { const X = other[0] - c[0], Y = other[1] - c[1], r = Math.hypot(X, Y); nx = X / r; ny = Y / r; h = r / 2; }
  const S = A * nx * nx + B * ny * ny;
  for (const i of [0, 1]) {
    const x = p.x[i] - c[0], y = p.y[i] - c[1], k = p.f[i] * Math.exp(-x * x / 2 / (p.a + w) - y * y / 2 / (p.b + w)), mx = x * w / (p.a + w), my = y * w / (p.b + w);
    const t = (h - mx * nx - my * ny) / Math.sqrt(S), P = Math.max(below(t), 1e-12), l = density(t) / P, cut = t * l + l * l, px = A * nx / Math.sqrt(S), py = B * ny / Math.sqrt(S);
    xx += k * P * (A - px * px * cut + sq(mx - px * l)); yy += k * P * (B - py * py * cut + sq(my - py * l));
  }
  return (xx - yy) / (xx + yy);
}
const shapes = (p, found) => found.map((c, i) => shape(p, c, found[1 - i]));

// Responses of the mean shape with one detection and with metadetection, for pairs at every angle, separations within
// 0.15″ of d and a neighbor of 0.1 to 1 times the flux. Without noise the second is the true one.
function responses(d, psf) {
  const G = .02, N = 40, S = 20, F = 8, sum = [0, 1, 2, 3].map(() => [0, 0]), add = (k, l) => l.forEach(v => { sum[k][0] += v; sum[k][1]++; });
  for (let i = 0; i < N; i++) for (let j = 0; j < S; j++) for (let k = 0; k < F; k++) {
    const phi = Math.PI / 2 * (i + (j * .618 + k * .382) % 1) / N, dd = d + .15 * (2 * (j + .5) / S - 1), f = .1 + .9 * (k + .5) / F, list = detect(pair(dd, phi, f, 0, psf));
    [G, -G].forEach((g, n) => {
      const p = pair(dd, phi, f, g, psf);
      add(n, shapes(p, list.map(([x, y]) => [x * (1 + g), y * (1 - g)]))); add(2 + n, shapes(p, detect(p)));
    });
  }
  const m = sum.map(v => v[0] / v[1]);
  return [(m[0] - m[1]) / 2 / G, (m[2] - m[3]) / 2 / G];
}

if (typeof document !== 'undefined') (function () {
  const ids = ['d', 'phi', 'g', 'fwhm'], range = Array.from({ length: 26 }, (_, i) => .5 + i * .06);
  let m, last, wait;
  const curve = psf => { if (psf !== last) { m = range.map(d => { const [once, every] = responses(d, psf); return 1000 * (every / once - 1); }); last = psf; } return m; };
  controls(ids, () => {
    const d = +$('d').value, phi = $('phi').value * Math.PI / 180, g = +$('g').value, psf = $('fwhm').value / 2.355, W = 600, box = 188, scale = box / 3.6;
    const c = canvas($('sheared'), W, 226), names = ['sheared by −γ', 'not sheared', 'sheared by +γ'], count = [];
    const before = detect(pair(d, phi, .8, 0, psf)), e = { once: [], meta: [] };
    [-g, 0, g].forEach((s, i) => {
      const p = pair(d, phi, .8, s, psf), x0 = i * (W - box) / 2, mid = [x0 + box / 2, 26 + box / 2], found = detect(p);
      plate(c, x0, 26, box, 94, (u, v) => { const x = u * 3.6, y = v * 3.6; return Math.exp(-sq(x - p.x[0]) / 2 / p.a - sq(y - p.y[0]) / 2 / p.b) + .8 * Math.exp(-sq(x - p.x[1]) / 2 / p.a - sq(y - p.y[1]) / 2 / p.b); }, 1.25);
      c.font = '600 14px IBM Plex Sans, sans-serif'; c.fillStyle = color('ink'); c.textAlign = 'center'; c.fillText(names[i], mid[0], 16);
      const kept = before.map(([x, y]) => [x * (1 + s), y * (1 - s)]);
      c.lineWidth = 2.5; c.strokeStyle = color('old');
      kept.forEach(([x, y]) => { const X = mid[0] + x * scale, Y = mid[1] - y * scale; c.beginPath(); c.moveTo(X - 7, Y); c.lineTo(X + 7, Y); c.moveTo(X, Y - 7); c.lineTo(X, Y + 7); c.stroke(); });
      c.strokeStyle = color('new');
      found.forEach(([x, y]) => { const r = found.length > 1 ? .5 : .62; c.beginPath(); c.arc(mid[0] + x * scale, mid[1] - y * scale, r * scale, 0, 7); c.stroke(); });
      count.push(found.length);
      const mean = l => shapes(p, l).reduce((a, q) => a + q, 0) / l.length;
      e.once.push(mean(kept)); e.meta.push(mean(found));
    });
    const R = k => (e[k][2] - e[k][0]) / 2 / g, n = v => v === 1 ? '1' : '2';
    $('counts').innerHTML = `<tr><td>one detection</td>${count.map(() => `<td>${before.length}</td>`).join('')}<td>${R('once').toFixed(2).replace('-', '−')}</td></tr><tr><td>metadetection</td>${count.map(v => `<td>${n(v)}</td>`).join('')}<td>${R('meta').toFixed(2).replace('-', '−')}</td></tr>`;
    // The curve takes half a second when the seeing changes, so it follows once the slider rests.
    clearTimeout(wait); wait = setTimeout(() => {
      const q = chart($('toy_m').querySelector('svg')), y = curve(psf);
      q.curve('once', 'M' + range.map((x, i) => `${q.X(x).toFixed(1)} ${q.Y(y[i]).toFixed(1)}`).join('L')); q.curve('here', `M${q.X(d)} ${q.Y(1e9)}V${q.Y(-1e9)}`);
    }, psf === last ? 0 : 150);
  });
})();
if (typeof module !== 'undefined') module.exports = { responses, detect, pair, shape, shapes };
