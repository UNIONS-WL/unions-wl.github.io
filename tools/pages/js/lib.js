// Shared by the interactive figures.
const $ = id => document.getElementById(id);
const signed = (v, d) => (v < 0 && +v.toFixed(d) !== 0 ? '−' : '+') + Math.abs(v).toFixed(d);
const color = name => getComputedStyle(document.documentElement).getPropertyValue('--' + name).trim();

// Calls draw() now and whenever one of the inputs changes. An <output> with data-for shows its input's value.
function controls(ids, draw) {
  const show = i => { const o = document.querySelector(`output[data-for=${i}]`); if (o) o.textContent = (+$(i).value).toFixed(o.dataset.digits || 0).replace('-', '−') + (o.dataset.unit || ''); };
  let waiting = false;
  const go = () => { if (!waiting) { waiting = true; requestAnimationFrame(() => { waiting = false; ids.forEach(show); draw(); }); } };
  ids.forEach(i => $(i).addEventListener('input', go));
  go();
  return go;
}

// Buttons with data-set='{"id": value, ...}' move the inputs to a named setting.
function presets(root, go) {
  root.querySelectorAll('[data-set]').forEach(b => b.addEventListener('click', () => {
    for (const [k, v] of Object.entries(JSON.parse(b.dataset.set))) typeof v === 'boolean' ? $(k).checked = v : $(k).value = v;
    go();
  }));
}

// A 2D context of a canvas w by h in CSS pixels at full resolution.
function canvas(c, w, h) {
  const r = Math.min(2, window.devicePixelRatio || 1);
  if (c.width !== w * r) { c.width = w * r; c.height = h * r; }
  const x = c.getContext('2d'); x.setTransform(r, 0, 0, r, 0, 0); x.clearRect(0, 0, w, h); return x;
}

// Gray image of a function on n by n points, dark where it is bright, as on a photographic plate.
function plate(ctx, x0, y0, size, n, f, top) {
  const im = document.createElement('canvas'); im.width = im.height = n;
  const c = im.getContext('2d'), d = c.createImageData(n, n), paper = [251, 246, 233], ink = [27, 22, 17];
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
    const v = Math.max(0, Math.min(1, f((i + .5) / n - .5, .5 - (j + .5) / n) / top)), k = 4 * (j * n + i);
    for (let b = 0; b < 3; b++) d.data[k + b] = paper[b] + (ink[b] - paper[b]) * v;
    d.data[k + 3] = 255;
  }
  c.putImageData(d, 0, 0); ctx.imageSmoothingEnabled = true; ctx.drawImage(im, x0, y0, size, size);
}

// Pixel positions of the data in a chart made by charts.py, and a curve drawn into it.
function chart(svg) {
  const a = JSON.parse(svg.dataset.ax), f = a.log ? Math.log10 : v => v;
  const X = v => a.L + a.w * (f(v) - f(a.x[0])) / (f(a.x[1]) - f(a.x[0])), Y = v => a.T + a.h * (a.y[1] - Math.min(Math.max(v, a.y[0]), a.y[1])) / (a.y[1] - a.y[0]);
  return { X, Y, slot: i => a.L + a.w * (i + .5) / a.n, curve(name, d) {
    let p = svg.querySelector('.' + name);
    if (!p) { p = document.createElementNS('http://www.w3.org/2000/svg', 'path'); p.setAttribute('class', 'model ' + name); svg.append(p); }
    p.setAttribute('d', d); } };
}

// Repeatable random numbers.
function random(seed) {
  const u = () => { seed = seed + 0x6D2B79F5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };
  return { u, normal: () => Math.sqrt(-2 * Math.log(1 - u())) * Math.cos(2 * Math.PI * u()) };
}

// Solves A x = b for symmetric positive A (rows as arrays); b may hold several columns.
function solve(A, B) {
  const n = A.length, L = A.map(r => Float64Array.from(r)), X = B.map(r => Float64Array.from(r)), m = X[0].length;
  for (let j = 0; j < n; j++) {
    for (let k = 0; k < j; k++) { const f = L[j][k]; if (f) for (let i = j; i < n; i++) L[i][j] -= L[i][k] * f; }
    const d = Math.sqrt(L[j][j]); for (let i = j; i < n; i++) L[i][j] /= d;
  }
  for (let c = 0; c < m; c++) {
    for (let i = 0; i < n; i++) { let s = X[i][c]; for (let k = 0; k < i; k++) s -= L[i][k] * X[k][c]; X[i][c] = s / L[i][i]; }
    for (let i = n - 1; i >= 0; i--) { let s = X[i][c]; for (let k = i + 1; k < n; k++) s -= L[k][i] * X[k][c]; X[i][c] = s / L[i][i]; }
  }
  return X;
}
