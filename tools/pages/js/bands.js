// One galaxy in r, g and z: a Gaussian profile with the measured depth and seeing of each survey, and the fit of one
// shape to the chosen images. Flux in each band, center, size and ellipticity are free; the errors are those of the best fit.
(function () {
  const BAND = { r: { m5: 24.85, fwhm: .72, color: 0 }, g: { m5: 25.2, fwhm: .82, color: .7 }, z: { m5: 23.93, fwhm: .72, color: -.6 } };  // 5σ in a 2″ aperture
  const PIX = .187, N = 41, E = [.18, .12], SHAPE = .27; let seed = 5;
  function model(q, fwhm) {  // q: flux, x, y, T (arcsec²), e1, e2
    const [F, x0, y0, T, e1, e2] = q, s = (fwhm / 2.355) ** 2, a = T / 2 * (1 + e1) + s, b = T / 2 * (1 - e1) + s, c = T / 2 * e2, det = a * b - c * c, out = new Float64Array(N * N), k = F * PIX * PIX / 2 / Math.PI / Math.sqrt(det);
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const x = (i - 20) * PIX - x0, y = (20 - j) * PIX - y0; out[j * N + i] = k * Math.exp(-(b * x * x - 2 * c * x * y + a * y * y) / 2 / det); }
    return out;
  }
  const go = controls(['mag', 'hlr', 'seer', 'useg', 'usez'], () => {
    const rnd = random(seed), T = 2 * ($('hlr').value / 1.177) ** 2, use = { r: true, g: $('useg').checked, z: $('usez').checked }, fisher = {}, noise = {}, ctx = canvas($('stamps'), 600, 226), names = { r: 'MegaCam r', g: 'Subaru g', z: 'Subaru z' };
    Object.keys(BAND).forEach((b, k) => {
      const B = BAND[b], fwhm = b === 'r' ? +$('seer').value : B.fwhm, F = 10 ** (-.4 * (+$('mag').value + B.color - 25)), sig = 10 ** (-.4 * (B.m5 - 25)) / 5 / Math.sqrt(Math.PI) * PIX, q = [F, 0, 0, T, ...E], h = [F * .01, .005, .005, T * .01, .005, .005];
      const im = model(q, fwhm), D = q.map((_, i) => { const u = q.slice(), v = q.slice(); u[i] += h[i]; v[i] -= h[i]; const U = model(u, fwhm), V = model(v, fwhm); return U.map((x, j) => (x - V[j]) / 2 / h[i] / sig); });
      // The flux is taken out of each band; what is left is the information on center, size and shape.
      const A = D.map(x => D.map(y => { let s = 0; for (let i = 0; i < x.length; i++) s += x[i] * y[i]; return s; })), S = [1, 2, 3, 4, 5].map(i => [1, 2, 3, 4, 5].map(j => A[i][j] - A[i][0] * A[0][j] / A[0][0]));
      fisher[b] = S; noise[b] = []; let shown;
      for (let t = 0; t < 60; t++) {
        const n = Float64Array.from(im, () => rnd.normal()), g = D.map(x => { let s = 0; for (let i = 0; i < x.length; i++) s += x[i] * n[i]; return s; });
        noise[b].push([1, 2, 3, 4, 5].map(i => g[i] - A[i][0] * g[0] / A[0][0])); if (!t) shown = n;
      }
      const x0 = k * 206, at = (u, v) => { const i = Math.min(N - 1, Math.floor((u + .5) * N)), j = Math.min(N - 1, Math.floor((.5 - v) * N)); return im[j * N + i] / sig + shown[j * N + i]; };
      ctx.globalAlpha = use[b] ? 1 : .25; plate(ctx, x0, 26, 188, N, (u, v) => 2 + at(u, v), Math.max(9, 2 + Math.max(...im) / sig)); ctx.globalAlpha = 1;
      ctx.font = '600 14px IBM Plex Sans, sans-serif'; ctx.textAlign = 'center'; ctx.fillStyle = color('ink'); ctx.fillText(names[b] + (use[b] ? '' : ', not used'), x0 + 94, 16);
    });
    const joint = list => {
      const A = [0, 1, 2, 3, 4].map(i => [0, 1, 2, 3, 4].map(j => list.reduce((s, b) => s + fisher[b][i][j], i === j ? 1e-9 : 0))), I = solve(A, A.map((_, i) => A.map((_, j) => +(i === j))));
      return { cov: [[I[3][3], I[3][4]], [I[4][3], I[4][4]]], pts: noise.r.map((_, t) => { const b = A.map((_, i) => list.reduce((s, k) => s + noise[k][t][i], 0)); return [3, 4].map(i => E[i - 3] + I[i].reduce((s, v, j) => s + v * b[j], 0)); }) };
    };
    const chosen = Object.keys(use).filter(b => use[b]), one = joint(['r']), all = joint(chosen), c = canvas($('plane'), 300, 300), X = v => 150 + v * 170, Y = v => 150 - v * 170;
    c.strokeStyle = color('rule'); c.lineWidth = 1; c.beginPath(); c.moveTo(0, 150); c.lineTo(300, 150); c.moveTo(150, 0); c.lineTo(150, 300); c.stroke();
    [[one, 'grey'], [all, 'new']].forEach(([f, col]) => {
      c.fillStyle = c.strokeStyle = color(col); c.globalAlpha = .55; f.pts.forEach(([a, b]) => { c.beginPath(); c.arc(X(a), Y(b), 2.4, 0, 7); c.fill(); }); c.globalAlpha = 1;
      const [[a, b], [, d]] = f.cov, t = Math.atan2(2 * b, a - d) / 2, m = (a + d) / 2, r = Math.hypot((a - d) / 2, b); c.lineWidth = 2.5; c.beginPath(); c.ellipse(X(E[0]), Y(E[1]), 170 * Math.sqrt(m + r), 170 * Math.sqrt(Math.max(m - r, 0)), -t, 0, 7); c.stroke();
    });
    c.fillStyle = color('soft'); c.font = '14px IBM Plex Sans, sans-serif'; c.textAlign = 'right'; c.fillText('e₁', 296, 144); c.textAlign = 'left'; c.fillText('e₂', 156, 14);
    // Ellipticity (a² - b²)/(a² + b²) answers to shear with a factor of about 2.
    const s = f => Math.sqrt((f.cov[0][0] + f.cov[1][1]) / 2) / 2, I = f => 1 / (SHAPE ** 2 + s(f) ** 2), gain = 100 * (I(all) / I(one) - 1);
    $('bandsay').innerHTML = `The error of the shape is ${s(one).toFixed(2)} from <i>r</i> alone` + (chosen.length > 1 ? ` and ${s(all).toFixed(2)} from ${chosen.map(b => `<i>${b}</i>`).join(' and ').replace(' and ', chosen.length > 2 ? ', ' : ' and ')} together, in units of shear. This galaxy then carries ${gain.toFixed(0)}% more shear information.` : `, in units of shear.`);
  });
  $('newnoise').addEventListener('click', () => { seed++; go(); });
})();
