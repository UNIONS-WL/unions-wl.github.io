// A square patch of sky whose edges join. Lensing is a random E-mode; errors of the PSF are a random shear field that has no potential.
(function () {
  const N = 64, rnd = random(11);
  function fft(re, im, back) {  // rows, then columns
    const line = (o, s) => {
      for (let i = 1, j = 0; i < N; i++) { let b = N >> 1; for (; j & b; b >>= 1) j ^= b; j ^= b; if (i < j) for (const a of [re, im]) { const t = a[o + i * s]; a[o + i * s] = a[o + j * s]; a[o + j * s] = t; } }
      for (let L = 2; L <= N; L *= 2) for (let k = 0; k < L / 2; k++) {
        const w = (back ? 2 : -2) * Math.PI * k / L, c = Math.cos(w), d = Math.sin(w);
        for (let i = k; i < N; i += L) { const p = o + i * s, q = p + L / 2 * s, x = re[q] * c - im[q] * d, y = re[q] * d + im[q] * c; re[q] = re[p] - x; im[q] = im[p] - y; re[p] += x; im[p] += y; }
      }
    };
    for (let i = 0; i < N; i++) line(i * N, 1); for (let i = 0; i < N; i++) line(i, N);
    if (back) for (let i = 0; i < N * N; i++) { re[i] /= N * N; im[i] /= N * N; }
  }
  const k = i => i < N / 2 ? i : i - N;
  const field = power => {  // a real random map with this power, unit variance, as its transform
    const re = Float64Array.from({ length: N * N }, rnd.normal), im = new Float64Array(N * N); fft(re, im); let v = 0;
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const q = j * N + i, r = Math.hypot(k(i), k(j)), f = r ? Math.sqrt(power(r)) : 0; re[q] *= f; im[q] *= f; v += re[q] ** 2 + im[q] ** 2; }
    v = Math.sqrt(v) / N / N; return [re.map(x => x / v), im.map(x => x / v)];
  };
  const mass = field(r => r ** -1.2 * Math.exp(-r * r / 180)), pe = field(r => Math.exp(-r * r / 60)), pb = field(r => Math.exp(-r * r / 60));
  const map = f => { const re = f[0].slice(), im = f[1].slice(); fft(re, im, true); return re; };
  const go = controls(['lens', 'psferr', 'mult', 'turn'], () => {
    const L = +$('lens').value * (1 + +$('mult').value), P = +$('psferr').value * .75, turn = $('turn').checked;
    let e = [0, 1].map(c => mass[c].map((v, i) => L * v + P * pe[c][i])), b = [0, 1].map(c => pb[c].map(v => P * v));
    if (turn) [e, b] = [b.map(a => a.map(v => -v)), e];  // shear turned by 45°: E becomes B, B becomes -E
    // Shear in Fourier space: (E + iB) exp(2i phase).
    const re = new Float64Array(N * N), im = new Float64Array(N * N);
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const q = j * N + i, t = 2 * Math.atan2(k(j), k(i)), c = Math.cos(t), s = Math.sin(t), x = e[0][q] - b[1][q], y = e[1][q] + b[0][q]; re[q] = x * c - y * s; im[q] = x * s + y * c; }
    fft(re, im, true);
    const c = canvas($('eb'), 660, 232), size = 206, M = [map(e), map(b)], S = size / N;
    c.font = '600 14px IBM Plex Sans, sans-serif'; c.textAlign = 'center'; c.fillStyle = color('ink');
    ['shear', 'E-mode', 'B-mode'].forEach((t, i) => c.fillText(t, i * 227 + size / 2, 16));
    c.fillStyle = color('card'); c.strokeStyle = color('ink'); c.lineWidth = 1.4; c.save(); c.beginPath(); c.rect(0, 26, size, size); c.clip();
    for (let j = 2; j < N; j += 4) for (let i = 2; i < N; i += 4) { const q = j * N + i, h = Math.hypot(re[q], im[q]), t = Math.atan2(im[q], re[q]) / 2, l = Math.min(4.2 * h, 11), x = (i + .5) * S, y = 26 + size - (j + .5) * S; c.beginPath(); c.moveTo(x - l * Math.cos(t), y + l * Math.sin(t)); c.lineTo(x + l * Math.cos(t), y - l * Math.sin(t)); c.stroke(); }
    c.restore();
    M.forEach((m, n) => {
      const t = document.createElement('canvas'); t.width = t.height = N; const g = t.getContext('2d'), d = g.createImageData(N, N), hi = [47, 95, 179], lo = [208, 103, 42], mid = [251, 246, 233];
      for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const v = Math.max(-1, Math.min(1, m[j * N + i] / 3)), p = v > 0 ? hi : lo, o = 4 * ((N - 1 - j) * N + i); for (let a = 0; a < 3; a++) d.data[o + a] = mid[a] + (p[a] - mid[a]) * Math.abs(v); d.data[o + 3] = 255; }
      g.putImageData(d, 0, 0); c.imageSmoothingEnabled = true; c.drawImage(t, 227 * (n + 1), 26, size, size);
    });
    c.strokeStyle = color('rule'); c.lineWidth = 1; [0, 1, 2].forEach(i => c.strokeRect(i * 227 + .5, 26.5, size - 1, size - 1));
    const r = M.map(m => Math.sqrt(m.reduce((s, v) => s + v * v, 0) / N / N));
    $('ebsay').textContent = r[1] < .01 ? 'The shear has no B-mode.' : `The B-mode has ${(100 * r[1] ** 2 / Math.max(r[0] ** 2, 1e-9)).toFixed(0)}% of the power of the E-mode.`;
  });
  presets($('ebfig'), go);

  const panels = [...$('cosebis').querySelectorAll('svg[data-ax]')];
  const second = controls(['amp'], () => {
    const A = +$('amp').value;
    panels.forEach((svg, r) => { const c = chart(svg), R = DATA.ranges[r]; c.curve('here', 'M' + R.template.map((v, i) => `${c.slot(i).toFixed(1)} ${c.Y(A * v / 10 ** R.unit).toFixed(1)}`).join('L')); });
  });
  presets($('cosebis'), second);

  const third = controls(['amp2'], () => {
    const A = +$('amp2').value;
    $('power').querySelectorAll('svg[data-ax]').forEach(svg => { const c = chart(svg), l = Array.from({ length: 60 }, (_, i) => 80 * 50 ** (i / 59)); c.curve('here', 'M' + l.map(x => `${c.X(x).toFixed(1)} ${c.Y(2.6e-3 * x * A * Math.exp(-((x / 2000) ** 2))).toFixed(1)}`).join('L')); });
  });
  presets($('power'), third);
})();
