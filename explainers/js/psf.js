// 1. The PSF of a source against that of the mean star: color, seeing, refraction and the measured slope of each chip.
// 2. The same stars fitted chip by chip and together. 3. What leakage and errors of the model add to the shear correlation.
(function () {
  const T0 = 2 * (.7 / 2.355) ** 2, PER_MAG = .0223, REFRACTION = 1.906 * 3.6e-4 / 2;  // ln(wavelength) per mag of r - i, and arcsec² per mag at 45° from the zenith
  const chips = DATA.chips, map = $('chipmap'); let chosen = 11;
  const X = x => 150 + x * 3.5, Y = y => 116 - y * 3.5;
  map.innerHTML = chips.map((c, i) => {
    const e = Math.hypot(c.g1, c.g2), a = Math.atan2(c.g2, c.g1) / 2, L = Math.min(e, 30) * .33, dx = L * Math.cos(a), dy = L * Math.sin(a);
    return `<g data-i="${i}" tabindex="0" role="button" aria-label="chip ${i}"><title>Chip ${i}: ellipticity changes by (${signed(c.g1, 1)}, ${signed(c.g2, 1)}) × 10⁻⁴ per magnitude</title><rect x="${X(c.x) - 10.5}" y="${Y(c.y) - 25}" width="21" height="50" class="chip"/><path d="M${X(c.x) - dx} ${Y(c.y) + dy}L${X(c.x) + dx} ${Y(c.y) - dy}" class="whisker"/></g>`;
  }).join('');
  const go = controls(['dc', 'see', 'zen'], () => {
    const dc = +$('dc').value, T = 2 * ($('see').value / 2.355) ** 2, tan2 = Math.tan($('zen').value * Math.PI / 180) ** 2, c = chips[chosen];
    map.querySelectorAll('g').forEach((g, i) => g.classList.toggle('on', i === chosen));
    const size = -PER_MAG * dc * (.61 + .027 / T);
    // Refraction stretches a bluer source toward the zenith, drawn upward here: negative g1.
    const e1 = c.g1 * 1e-4 * dc * T0 / T + REFRACTION * dc * tan2 / T, e2 = c.g2 * 1e-4 * dc * T0 / T, x = canvas($('twostars'), 260, 240), r = 330 * Math.sqrt(T / 2) * .82, many = 20;
    const oval = (s, a, b, col, w) => {
      const R = r * Math.exp(s / 2), e = Math.min(.6, Math.hypot(a, b)), t = Math.atan2(b, a) / 2;
      x.beginPath(); x.ellipse(130, 120, R * Math.sqrt((1 + e) / (1 - e)), R * Math.sqrt((1 - e) / (1 + e)), -t, 0, 7); x.strokeStyle = col; x.lineWidth = w; x.stroke();
    };
    oval(0, 0, 0, color('grey'), 2.5); oval(size * many, e1 * many, e2 * many, color(dc < 0 ? 'new' : 'old'), 3);
    $('colorsay').innerHTML = `The PSF of the source is ${Math.abs(100 * size).toFixed(2)}% ${size < 0 ? 'smaller' : 'larger'} in area than that of the star, and its ellipticity differs by ${(1e4 * Math.hypot(e1, e2)).toFixed(0)} × 10⁻⁴. With the star's PSF, the shear of a typical galaxy is off by <i>m</i> ≈ ${signed(-810 * size, 0)} × 10⁻³.`;
  });
  presets($('psfcolor'), go);
  map.addEventListener('click', e => { const g = e.target.closest('g'); if (g) { chosen = +g.dataset.i; go(); } });
  map.addEventListener('keydown', e => { const g = e.target.closest('g'); if (g && e.key === 'Enter') { chosen = +g.dataset.i; go(); } });

  // The true ellipticity is a sum of 49 smooth waves over the focal plane. The joint fit finds their amplitudes with the known
  // size of each as prior, the other fits a quadratic to each chip.
  const NOISE = .01, waves = [], grid = [];
  for (let i = 0; i < 7; i++) for (let j = 0; j < 7; j++) waves.push([i, j, i + j ? .02 / (1 + (i * i + j * j) / 3) : 0]);
  const wave = (x, y) => waves.map(([i, j, s]) => s * Math.cos(Math.PI * i * (x + 34) / 74) * Math.cos(Math.PI * j * (y + 33) / 66));
  const quad = (u, v) => [1, u, v, u * u, u * v, v * v];
  for (const u of [-.66, 0, .66]) for (const v of [-.75, -.25, .25, .75]) grid.push([u, v]);
  const fit = (rows, d, ridge) => {
    const n = rows[0].length, A = Array.from({ length: n }, () => new Float64Array(n)), b = Array.from({ length: n }, () => [0, 0]);
    rows.forEach((r, k) => { for (let i = 0; i < n; i++) { b[i][0] += r[i] * d[k][0]; b[i][1] += r[i] * d[k][1]; for (let j = 0; j < n; j++) A[i][j] += r[i] * r[j]; } });
    for (let i = 0; i < n; i++) A[i][i] += ridge; return solve(A, b);
  };
  const dot = (r, c) => [0, 1].map(k => r.reduce((s, v, i) => s + v * c[i][k], 0));
  let seed = 3;
  const again = controls(['nstar'], () => {
    const rnd = random(seed), n = +$('nstar').value, truth = waves.map(() => [rnd.normal(), rnd.normal()]), rows = [], d = [], alone = [];
    chips.forEach(c => {
      const q = [], dq = [];
      for (let i = 0; i < n; i++) {
        const u = 2 * rnd.u() - 1, v = 2 * rnd.u() - 1, w = wave(c.x + 3.2 * u, c.y + 7.2 * v), t = dot(w, truth), o = [t[0] + NOISE * rnd.normal(), t[1] + NOISE * rnd.normal()];
        rows.push(w); d.push(o); q.push(quad(u, v)); dq.push(o);
      }
      alone.push(fit(q, dq, 1e-9));
    });
    const all = fit(rows, d, NOISE * NOISE), P = canvas($('fits'), 620, 262), rms = [0, 0]; let N = 0;
    chips.forEach((c, k) => {
      [0, 1].forEach(m => { P.fillStyle = color('grid'); P.fillRect(m * 320 + 150 + c.x * 3.5 - 10.5, 140 - c.y * 3.5 - 25, 21, 50); });
      grid.forEach(([u, v]) => {
        const x = c.x + 3.2 * u, y = c.y + 7.2 * v, w = wave(x, y), t = dot(w, truth); N++;
        [dot(quad(u, v), alone[k]), dot(w, all)].forEach((e, m) => {
          const a = e[0] - t[0], b = e[1] - t[1], h = Math.hypot(a, b), th = Math.atan2(b, a) / 2, L = 900 * h, px = m * 320 + 150 + x * 3.5, py = 140 - y * 3.5;
          rms[m] += h * h / 2; P.strokeStyle = color(m ? 'new' : 'old'); P.lineWidth = 1.6; P.beginPath(); P.moveTo(px - L * Math.cos(th), py + L * Math.sin(th)); P.lineTo(px + L * Math.cos(th), py - L * Math.sin(th)); P.stroke();
        });
      });
    });
    P.fillStyle = color('ink'); P.font = '600 14px IBM Plex Sans, sans-serif'; P.textAlign = 'center';
    P.fillText('each chip on its own', 160, 16); P.fillText('all chips together', 480, 16);
    const e = rms.map(v => 1e3 * Math.sqrt(v / N));
    $('fitsay').textContent = `The error of the model is ${e[0].toFixed(1)} × 10⁻³ in each component with separate chips and ${e[1].toFixed(1)} × 10⁻³ with all chips together.`;
  });
  $('newstars').addEventListener('click', () => { seed++; again(); });

  const D = DATA.psf_terms, svg = $('xisys').querySelector('svg[data-ax]');
  const third = controls(['al', 'er'], () => {
    const a = +$('al').value, b = .93 * $('er').value, c = chart(svg), y = D.theta.map((_, i) => a * a * D.rho0[i] + 2 * a * b * D.rho2[i] + b * b * D.rho1[i]);
    c.curve('here', 'M' + D.theta.map((t, i) => `${c.X(t).toFixed(1)} ${c.Y(y[i]).toFixed(1)}`).join('L'));
  });
  presets($('xisys'), third);
})();
