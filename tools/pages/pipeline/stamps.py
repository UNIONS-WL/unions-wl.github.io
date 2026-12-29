"""Render the nine pipeline postage stamps from compact extracted data products.

How to make these stamps again
------------------------------
1. On Candide, run ShapePipe (head of `edge`) on one five-band tile from the 995
   test tiles (`130.325`, with `u`, Subaru `g`, `r`, `i`, and Subaru `z`) with
   `clean: false` inside a Slurm allocation (`sp run -c run.yaml`), and copy the
   tile's `prepared/` directory, `sexcat`, `log_exp_headers`, all 40 `.psf` models
   of exposure `2615699`, and the single CCDs covering the patch off `$SLURM_TMPDIR`
   before the job ends.
2. Run `extract_all_stamps.py` inside the ShapePipe container on Candide to write
   `stamp_bundle.npz` and `stamp_bundle.json` (exposure `2615699` CCD 15 image and
   `weightmask` zero-weight mask, 40-CCD PSF ellipticity grid, `detection_package`
   segmentation on the `r` coadd, AB-calibrated `u/g/r/i/z` coadd cutouts, `frostz`
   posterior p(z) and 5-band fluxes, 5-way `per_image_detection` metacalibrated
   images and detection outlines, and `final_cat` shear-sample ellipses).
3. Run `calibrate_995.py` across all 995 tiles of `survey-2` (`runs/candidate_995`)
   to write `calibrate_995.npz` (mean shear response R in 8x8 log-spaced bins of
   all-band S/N and relative size T / T_PSF_RECONV).
4. Cut a 40" x 40" patch from a simulated `r` coadd in `/n08data/cdaley/fixed-tiles-v3`
   (`set/images/00/1p2z/images/SP_tiles/CFIS_simu_image-182-277.fits`) into `sim_patch.npy`.
5. Run this script locally:

       uv run --no-project --with numpy --with scipy --with pillow \\
           python tools/pages/pipeline/stamps.py --data-dir <dir> --out-dir pipeline/stamps
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_dilation

# Night palette shared with the page mock (dark indigo -> slate -> warm parchment -> cream).
NIGHT_RAMP = np.array(
    [(16, 18, 38), (74, 82, 128), (214, 196, 178), (255, 250, 236)],
    dtype=np.float64,
)
BG_RGB = (16, 18, 38)
MASK_ORANGE = np.array([208, 103, 42], dtype=np.float64)
DETECT_BLUE = (120, 200, 255)
CREAM_LINE = (255, 236, 196)
GREY_ELLIPSE = (158, 152, 142)

# Diverging ramp for sheared - unsheared difference panels (cool blue -> night -> warm amber).
DIV_RAMP = np.array(
    [
        (96, 184, 255),
        (46, 90, 158),
        (16, 18, 38),
        (158, 86, 44),
        (255, 214, 152),
    ],
    dtype=np.float64,
)

BAND_COLORS = [
    (150, 128, 255),  # u
    (96, 196, 255),   # g
    (150, 228, 148),  # r
    (255, 192, 98),   # i
    (255, 118, 102),  # z
]

OUT_SIZE = 440


def asinh_tone(im: np.ndarray, lo: float, hi: float, q: float = 8.0) -> np.ndarray:
    x = np.clip((im - lo) / max(hi - lo, 1e-9), 0.0, None)
    return np.arcsinh(x * q) / np.arcsinh(q)


def paint_ramp(t: np.ndarray, ramp: np.ndarray = NIGHT_RAMP) -> np.ndarray:
    t = np.clip(t, 0.0, 1.0)
    k = t * (len(ramp) - 1)
    i = np.minimum(k.astype(int), len(ramp) - 2)
    f = (k - i)[..., None]
    return np.clip(ramp[i] * (1.0 - f) + ramp[i + 1] * f, 0, 255).astype(np.uint8)


def robust_sky(im: np.ndarray) -> tuple[float, float]:
    bg = float(np.median(im))
    mad = float(1.4826 * np.median(np.abs(im - bg)))
    return bg, max(mad, 1e-6)


def upsample_rgb(arr: np.ndarray, size: int = OUT_SIZE) -> Image.Image:
    return Image.fromarray(arr).resize((size, size), Image.LANCZOS)


def save_webp(im: Image.Image, path: Path, max_bytes: int = 60_000) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    for quality in (92, 88, 84, 78, 70):
        im.save(path, format="WEBP", quality=quality, method=6)
        sz = path.stat().st_size
        if sz <= max_bytes:
            return sz
    return path.stat().st_size


def label_outlines(labels: np.ndarray) -> np.ndarray:
    """Return True on foreground pixels bordering background or a different label (split pairs)."""
    fg = labels > 0
    edge = np.zeros_like(fg)
    edge[:-1, :] |= fg[:-1, :] & (labels[:-1, :] != labels[1:, :])
    edge[1:, :] |= fg[1:, :] & (labels[1:, :] != labels[:-1, :])
    edge[:, :-1] |= fg[:, :-1] & (labels[:, :-1] != labels[:, 1:])
    edge[:, 1:] |= fg[:, 1:] & (labels[:, 1:] != labels[:, :-1])
    return edge


def render_masks(bundle: dict) -> Image.Image:
    img = bundle["masks_img"].astype(np.float64)
    wzero = bundle["masks_wzero"].astype(bool)
    bg, mad = robust_sky(img)
    base = paint_ramp(asinh_tone(img, bg - 0.8 * mad, bg + 24.0 * mad))
    im_up = np.array(upsample_rgb(base, OUT_SIZE), dtype=np.float64)
    # Upsample zero-weight mask with nearest + 1 px dilation at 440 px so cosmic rays stay crisp at 170 px
    m_up = np.array(
        Image.fromarray((wzero.astype(np.uint8) * 255)).resize((OUT_SIZE, OUT_SIZE), Image.NEAREST)
    ) > 127
    m_up = binary_dilation(m_up, iterations=1)
    im_up[m_up] = 0.18 * im_up[m_up] + 0.82 * MASK_ORANGE
    return Image.fromarray(np.clip(im_up, 0, 255).astype(np.uint8))


def render_psf(bundle: dict, highlight_ccd: int | None = None) -> Image.Image:
    # Supersample 2x for crisp antialiased whiskers at 440x440
    S = OUT_SIZE * 2
    im = Image.new("RGB", (S, S), BG_RGB)
    d = ImageDraw.Draw(im)
    arr = bundle["psf_grid"]  # [ccd, kind, fp_x, fp_y, g1, g2, sig, cx_fp, cy_fp, top]

    # Exact MegaCam CCD dimensions in focal-plane pixels
    ccd_w, ccd_h = 2048.0, 4612.0
    ccds = {}
    for row in arr:
        ccds[int(row[0])] = (float(row[7]), float(row[8]))

    xs = [cx for cx, _ in ccds.values()]
    ys = [cy for _, cy in ccds.values()]
    xmin, xmax = min(xs) - ccd_w * 0.55, max(xs) + ccd_w * 0.55
    ymin, ymax = min(ys) - ccd_h * 0.55, max(ys) + ccd_h * 0.55
    span = max(xmax - xmin, ymax - ymin)
    xmid, ymid = 0.5 * (xmin + xmax), 0.5 * (ymin + ymax)
    pad = 44.0
    scale = (S - 2 * pad) / span

    def to_px(x, y):
        px = S * 0.5 + (x - xmid) * scale
        py = S * 0.5 - (y - ymid) * scale
        return px, py

    # Draw all 40 CCDs in their physical focal-plane positions
    for cid, (cx, cy) in sorted(ccds.items()):
        x0, y0 = to_px(cx - ccd_w * 0.48, cy + ccd_h * 0.48)
        x1, y1 = to_px(cx + ccd_w * 0.48, cy - ccd_h * 0.48)
        outline = (118, 178, 232) if cid == highlight_ccd else (74, 82, 128)
        fill = (42, 48, 86) if cid == highlight_ccd else (32, 36, 68)
        w_line = 3 if cid == highlight_ccd else 2
        d.rectangle((x0, y0, x1, y1), fill=fill, outline=outline, width=w_line)

    # Use the 1x3 grid (kind == 1) so 120 whiskers read cleanly at 170 px
    pts = arr[arr[:, 1] == 1]
    e_all = np.hypot(pts[:, 4], pts[:, 5])
    e_ref = float(np.percentile(e_all, 95))
    max_half_len = 28.0  # in 880-px canvas (~14 px in 440 px)

    for row in pts:
        _, _, fx, fy, g1, g2 = row[:6]
        px, py = to_px(fx, fy)
        emag = math.hypot(g1, g2)
        theta = 0.5 * math.atan2(g2, g1)
        hlen = max(7.0, min(max_half_len * 1.15, (emag / max(e_ref, 1e-4)) * max_half_len))
        # Note y-axis flips downward in image coords -> negate dy
        dx = hlen * math.cos(theta)
        dy = -hlen * math.sin(theta)
        d.line((px - dx, py - dy, px + dx, py + dy), fill=CREAM_LINE, width=6)

    return im.resize((OUT_SIZE, OUT_SIZE), Image.LANCZOS)


def render_detect(bundle: dict) -> Image.Image:
    r_im = bundle["detect_r"].astype(np.float64)
    labs = bundle["detect_labels"].astype(np.int32)
    bg, mad = robust_sky(r_im)
    base = paint_ramp(asinh_tone(r_im, bg - 0.8 * mad, bg + 24.0 * mad))
    im_up = np.array(upsample_rgb(base, OUT_SIZE))

    # Compute pixel outlines on upsampled label map for razor-sharp 2 px boundaries
    lab_up = np.array(
        Image.fromarray(labs.astype(np.int32)).resize((OUT_SIZE, OUT_SIZE), Image.NEAREST)
    )
    edge = label_outlines(lab_up)
    edge = binary_dilation(edge, iterations=1)
    im_up[edge] = DETECT_BLUE
    return Image.fromarray(im_up)


def render_photometry(bundle: dict) -> Image.Image:
    # Lupton asinh RGB from Subaru z -> R, CFHT r -> G, Subaru g -> B
    z_nm = bundle["phot_z"].astype(np.float64)
    r_nm = bundle["phot_r"].astype(np.float64)
    g_nm = bundle["phot_g"].astype(np.float64)

    # Slight sky offset removal
    z_nm = z_nm - float(np.median(z_nm))
    r_nm = r_nm - float(np.median(r_nm))
    g_nm = g_nm - float(np.median(g_nm))

    # Balanced weights for natural warm-gold ellipticals & vivid blue spirals
    R = np.clip(z_nm * 0.65, 0.0, None)
    G = np.clip(r_nm * 1.15, 0.0, None)
    B = np.clip(g_nm * 2.15, 0.0, None)
    I = (R + G + B) / 3.0 + 1e-6
    Q = 10.0
    stretch = 10.5
    fa = np.arcsinh(I * stretch * Q) / (np.arcsinh(Q) * I)
    rgb = np.stack([R * fa, G * fa, B * fa], axis=-1)
    # Softly desaturate extreme saturated peaks while keeping colors rich
    mx = np.max(rgb, axis=-1, keepdims=True)
    rgb = np.where(mx > 1.0, rgb / np.maximum(mx, 1e-9), rgb)
    rgb = np.clip(rgb, 0.0, 1.0)

    # Blend onto the shared night sky floor (16, 18, 38)
    sky = np.array(BG_RGB, dtype=np.float64) / 255.0
    out = np.clip(sky + (1.0 - sky) * rgb, 0.0, 1.0)
    u8 = (out * 255.0).astype(np.uint8)
    return upsample_rgb(u8, OUT_SIZE)


def render_photoz(bundle: dict, meta: dict, cand_idx: int = 0) -> Image.Image:
    S = OUT_SIZE * 2
    im = Image.new("RGB", (S, S), BG_RGB)
    d = ImageDraw.Draw(im)

    c = meta["photoz_cands"][cand_idx]
    z_grid = bundle["photoz_z_grid"].astype(np.float64)
    p_z = bundle[f"photoz_pz_{cand_idx}"].astype(np.float64)

    # --- Top panel: 5-band fluxes (u, g, r, i, z) with errors + best template line ---
    flux = np.array(c["flux5"], dtype=np.float64)
    err = np.array(c["err5"], dtype=np.float64)
    model = np.array(c["model5"], dtype=np.float64)
    # Normalize flux scale to [0, 1] with headroom for error bars
    fmax = max(float(np.max(flux + err)), float(np.max(model)), 1e-6) * 1.15
    top_y0, top_y1 = 70.0, 325.0  # y1 is flux=0 baseline
    x_bands = [125.0 + i * 157.5 for i in range(5)]

    # Subtle baseline for flux panel
    d.line((76, top_y1, S - 76, top_y1), fill=(72, 78, 114), width=3)

    # Best-fit template connecting the 5 bands (warm cream curve behind points)
    m_pts = [(x_bands[i], top_y1 - (max(0.0, model[i]) / fmax) * (top_y1 - top_y0)) for i in range(5)]
    d.line(m_pts, fill=(176, 168, 156), width=5)

    # Measured 5-band fluxes with +/- 1 sigma error bars (true scale, capped for readability at 170 px)
    for i in range(5):
        xc = x_bands[i]
        yc = top_y1 - (max(0.0, flux[i]) / fmax) * (top_y1 - top_y0)
        ey_true = (err[i] / fmax) * (top_y1 - top_y0)
        ey = max(ey_true, 16.0)
        col = BAND_COLORS[i]
        y_lo = max(top_y0 - 24, yc - ey)
        y_hi = min(top_y1 + 10, yc + ey)
        d.line((xc, y_lo, xc, y_hi), fill=col, width=5)
        d.line((xc - 11, y_lo, xc + 11, y_lo), fill=col, width=4)
        d.line((xc - 11, y_hi, xc + 11, y_hi), fill=col, width=4)
        r = 12.0
        d.ellipse((xc - r, yc - r, xc + r, yc + r), fill=col, outline=BG_RGB, width=3)

    # --- Bottom panel: p(z) posterior distribution ---
    z_max = min(1.6, max(1.2, c["z_phot"] + 0.65))
    sel = z_grid <= z_max
    zg = z_grid[sel]
    pz = p_z[sel]
    pmax = max(float(np.max(pz)), 1e-9)

    bot_x0, bot_x1 = 76.0, S - 76.0
    bot_y0, bot_y1 = 415.0, S - 88.0
    pts = [
        (bot_x0 + (z / z_max) * (bot_x1 - bot_x0), bot_y1 - (p / pmax) * (bot_y1 - bot_y0))
        for z, p in zip(zg, pz)
    ]
    d.polygon([(bot_x0, bot_y1), *pts, (bot_x1, bot_y1)], fill=(60, 70, 120))
    d.line(pts, fill=CREAM_LINE, width=9)
    # Mark median Z_PHOT with a subtle vertical tick
    zx = bot_x0 + (c["z_phot"] / z_max) * (bot_x1 - bot_x0)
    d.line((zx, bot_y1 - 14, zx, bot_y1 + 14), fill=CREAM_LINE, width=4)
    d.line((bot_x0, bot_y1, bot_x1, bot_y1), fill=(120, 126, 160), width=5)

    return im.resize((OUT_SIZE, OUT_SIZE), Image.LANCZOS)


def render_shapes(bundle: dict) -> Image.Image:
    """Five metacalibrated images in a cross: unsheared in the center, sheared - unsheared
    around it (top=1P, bottom=1M, left=2P, right=2M), with each image's own detections."""
    imgs = bundle["shapes_imgs"].astype(np.float64)  # (5, N, N): NOSHEAR, 1P, 1M, 2P, 2M
    labs = bundle["shapes_labs"].astype(np.int32)

    cv = Image.new("RGB", (OUT_SIZE, OUT_SIZE), BG_RGB)
    tile = 140  # 3 * 140 + 2 * 6 + 2 * 4 = 440 px exact cross!
    gap = 6
    m0 = (OUT_SIZE - (3 * tile + 2 * gap)) // 2

    # Positions in a true cross: center=NOSHEAR(0), left=1M(2), right=1P(1), top=2P(3), bottom=2M(4)
    placements = [
        (0, m0 + tile + gap, m0 + tile + gap, False),  # center: unsheared
        (1, m0 + 2 * (tile + gap), m0 + tile + gap, True),  # right: 1P - NOSHEAR
        (2, m0, m0 + tile + gap, True),                     # left:  1M - NOSHEAR
        (3, m0 + tile + gap, m0, True),                     # top:   2P - NOSHEAR
        (4, m0 + tile + gap, m0 + 2 * (tile + gap), True),  # bottom: 2M - NOSHEAR
    ]

    # Show the full 40" patch (212x212 px) in each of the five cross panels so every bright
    # galaxy and its quadrupole shear difference (1P/1M/2P/2M - NOSHEAR) reads cleanly.
    n = imgs.shape[1]
    crop_n = min(212, n - 4)
    c0, c1 = (n - crop_n) // 2, (n + crop_n) // 2
    base0 = imgs[0, c0:c1, c0:c1]
    bg0, mad0 = robust_sky(base0)

    # Common robust scale for all 4 difference panels
    diffs = [imgs[t, c0:c1, c0:c1] - base0 for t in (1, 2, 3, 4)]
    d_scale = float(np.percentile(np.abs(np.concatenate([df.ravel() for df in diffs])), 99.4))
    d_scale = max(d_scale, 3.0 * mad0)

    draw = ImageDraw.Draw(cv)
    for t, px, py, is_diff in placements:
        if not is_diff:
            arr = paint_ramp(asinh_tone(base0, bg0 - 0.8 * mad0, bg0 + 24.0 * mad0))
        else:
            df = imgs[t, c0:c1, c0:c1] - base0
            # Signed asinh stretch onto diverging blue - night - amber ramp; keep sky dark indigo
            u = np.arcsinh((df / (d_scale * 0.42)) * 3.5) / np.arcsinh(3.5 * 3.5)
            t_norm = np.clip(0.5 + 0.5 * u, 0.0, 1.0)
            arr = paint_ramp(t_norm, DIV_RAMP)

        sub_up = np.array(Image.fromarray(arr).resize((tile, tile), Image.LANCZOS))
        lab_crop = labs[t, c0:c1, c0:c1]
        lab_up = np.array(Image.fromarray(lab_crop.astype(np.int32)).resize((tile, tile), Image.NEAREST))
        edge = label_outlines(lab_up)
        # Keep 1-px crisp blue outlines inside the 140-px inset
        sub_up[edge] = DETECT_BLUE
        cv.paste(Image.fromarray(sub_up), (px, py))
        # Subtle frame around each inset
        frame_col = (120, 200, 255) if not is_diff else (68, 76, 114)
        draw.rectangle((px, py, px + tile - 1, py + tile - 1), outline=frame_col, width=1)

    return cv


def render_catalog(bundle: dict, meta: dict) -> Image.Image:
    r_im = bundle["detect_r"].astype(np.float64)
    bg, mad = robust_sky(r_im)
    dim = paint_ramp(asinh_tone(r_im, bg - 0.8 * mad, bg + 24.0 * mad) * 0.48)

    # Supersample 2x for smooth ellipses
    S = OUT_SIZE * 2
    im = Image.fromarray(dim).resize((S, S), Image.LANCZOS)
    d = ImageDraw.Draw(im)

    half_arc = float(meta["half_arcsec"])
    # Map (dx_arcsec, dy_arcsec) to pixel coords (North up -> -dy, East left -> -dx)
    def sky_to_px(dx_a, dy_a):
        px = S * 0.5 - (dx_a / half_arc) * (S * 0.5)
        py = S * 0.5 - (dy_a / half_arc) * (S * 0.5)
        return px, py

    px_per_arcsec = (S * 0.5) / half_arc
    # Draw non-sample (grey) first, then shear-sample (blue) on top so blue always stands out
    rows = sorted(meta["catalog_rows"], key=lambda r: (1 if r["in_shear"] else 0))
    phi = np.linspace(0, 2 * math.pi, 65)

    for r in rows:
        cx, cy = sky_to_px(r["dx"], r["dy"])
        if not (-20 < cx < S + 20 and -20 < cy < S + 20):
            continue
        g1, g2 = float(r["g1"]), float(r["g2"])
        emag = min(0.85, math.hypot(g1, g2))
        q = (1.0 - emag) / (1.0 + emag)
        # Image y increases southward (-Dec), which negates g2 relative to (East, North) sky coords
        theta = -0.5 * math.atan2(g2, g1)
        # Characteristic radius from fitted T = 2*sigma^2 [arcsec^2], clamped for visibility
        T_val = max(0.02, float(r["T"]))
        rad_arc = math.sqrt(T_val / 2.0) * 2.2
        rad_px = max(11.0, min(36.0, rad_arc * px_per_arcsec))
        a = rad_px / math.sqrt(max(q, 0.18))
        b = rad_px * math.sqrt(max(q, 0.18))

        ct, st = math.cos(theta), math.sin(theta)
        pts = [
            (
                cx + a * math.cos(f) * ct - b * math.sin(f) * st,
                cy + a * math.cos(f) * st + b * math.sin(f) * ct,
            )
            for f in phi
        ]
        col = DETECT_BLUE if r["in_shear"] else GREY_ELLIPSE
        width = 7 if r["in_shear"] else 5
        d.line(pts, fill=col, width=width, joint="curve")

    return im.resize((OUT_SIZE, OUT_SIZE), Image.LANCZOS)


def render_calibrate(cal: dict) -> Image.Image:
    R = cal["R8"].astype(np.float64)  # shape (8, 8): rows = SNR (low->high), cols = size (small->large)
    im = Image.new("RGB", (OUT_SIZE, OUT_SIZE), BG_RGB)
    d = ImageDraw.Draw(im)

    n = R.shape[0]
    margin = 34
    gap = 6
    cell = (OUT_SIZE - 2 * margin - (n - 1) * gap) / n
    r_lo, r_hi = 0.08, 1.12

    for i_snr in range(n):
        for j_sz in range(n):
            val = float(R[i_snr, j_sz])
            t = np.clip((val - r_lo) / (r_hi - r_lo), 0.0, 1.0)
            col = tuple(int(c) for c in paint_ramp(np.array([[t]]))[0, 0])
            # Put low S/N at bottom, high S/N at top; small size at left, large size at right
            row_draw = (n - 1) - i_snr
            x0 = margin + j_sz * (cell + gap)
            y0 = margin + row_draw * (cell + gap)
            d.rectangle((x0, y0, x0 + cell, y0 + cell), fill=col)

    return im


def render_test(sim_cut: np.ndarray) -> Image.Image:
    im = sim_cut.astype(np.float64)[::-1]
    bg, mad = robust_sky(im)
    arr = paint_ramp(asinh_tone(im, bg - 0.8 * mad, bg + 24.0 * mad))
    return upsample_rgb(arr, OUT_SIZE)


def build_all(data_dir: Path, out_dir: Path, pz_idx: int = 2, sim_file: str = "sim_6.npy") -> dict[str, int]:
    bundle = dict(np.load(data_dir / "stamp_bundle.npz"))
    meta = json.loads((data_dir / "stamp_bundle.json").read_text())
    cal = dict(np.load(data_dir / "calibrate_995.npz"))
    sim_cut = np.load(data_dir / sim_file)

    stamps = {
        "masks": render_masks(bundle),
        "psf": render_psf(bundle, highlight_ccd=meta.get("ccd")),
        "detect": render_detect(bundle),
        "photometry": render_photometry(bundle),
        "photoz": render_photoz(bundle, meta, cand_idx=pz_idx),
        "shapes": render_shapes(bundle),
        "catalog": render_catalog(bundle, meta),
        "calibrate": render_calibrate(cal),
        "test": render_test(sim_cut),
    }
    sizes = {}
    for sid, img in stamps.items():
        sizes[sid] = save_webp(img, out_dir / f"{sid}.webp")
    return sizes


def main():
    ap = argparse.ArgumentParser(description="Render the nine UNIONS pipeline stamps.")
    ap.add_argument("--data-dir", type=Path, required=True, help="Directory holding stamp_bundle.npz/json, calibrate_995.npz, and sim cutout")
    ap.add_argument("--out-dir", type=Path, default=Path("pipeline/stamps"), help="Output directory for <id>.webp")
    ap.add_argument("--pz-idx", type=int, default=2, help="Candidate galaxy index for photoz stamp")
    ap.add_argument("--sim-file", type=str, default="sim_6.npy", help="Simulated patch numpy file")
    args = ap.parse_args()
    sizes = build_all(args.data_dir, args.out_dir, pz_idx=args.pz_idx, sim_file=args.sim_file)
    for k, v in sizes.items():
        print(f"  {k:12s}  {v/1024:5.1f} kB")


if __name__ == "__main__":
    main()
