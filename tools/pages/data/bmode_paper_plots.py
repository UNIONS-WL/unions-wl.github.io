# /// script
# dependencies = ["matplotlib", "numpy", "scipy", "seaborn", "pyyaml", "astropy"]
# ///
"""Render the exact Paper II B-mode version-comparison and PTE-matrix plots.

Calls the Paper II plotting utilities and layout functions in
`sp_validation/papers/non_tomographic/bmodes/scripts/` directly so the site
uses the exact same figures as the B-mode paper.

    uv run tools/pages/data/bmode_paper_plots.py <bmodes_paper_extra.json> [version] [paper_plots.json]

The version names the new catalog in the plots (default survey-2). With paper_plots.json, which the 3x2pt seat's
`paper_plots.py export` writes, the new catalog's curves are its entry "last".
"""
import json
import sys
import types
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns

here = Path(__file__).parent
site = here.parents[2]
extra_path = Path(sys.argv[1])
version = sys.argv[2] if len(sys.argv) > 2 else "survey-2"
spv_dir = Path("/mnt/cail/repos/sp_validation")
scripts_dir = spv_dir / "papers/non_tomographic/bmodes/scripts"
sys.path.insert(0, str(scripts_dir))
# Only the pure-matplotlib plotting functions are called; avoid requiring sacc/treecorr on the web-build host.
for mod in ("sp_validation", "sp_validation.b_modes", "sp_validation.sacc_io"):
    if mod not in sys.modules:
        m = types.ModuleType(mod)
        m.bins_from_scale_cut = None
        m.calculate_cosebis = None
        m.sacc_io = None
        sys.modules[mod] = m

import plotting_utils  # noqa: E402, F401  (also registers SquareRootScale)
from config_space_pte_matrices import plot_pte_panel  # noqa: E402
from cosebis_version_comparison import _create_stacked_bmode_figure  # noqa: E402
from harmonic_space_pte_matrices import create_npanel_composite  # noqa: E402
from plotting_utils import (  # noqa: E402
    ERRORBAR_DEFAULTS,
    FIG_WIDTH_FULL,
    MARKER_STYLES,
    PAPER_MPLSTYLE,
    compute_chi2_pte,
    draw_normalized_boxes_ell_scale,
    draw_normalized_boxes_log_scale,
    format_pte_colorbar,
)

plt.style.use(PAPER_MPLSTYLE)

raw = json.loads(extra_path.read_text())
if len(sys.argv) > 3:
    raw["new_r245"] = json.loads(Path(sys.argv[3]).read_text())["last"]
out_dir = site / "explainers"

BOX_STYLE = {
    "edge_color": "0.3",
    "edge_linewidth": 0.7,
    "fiducial_line_color": "black",
    "fiducial_line_width": 1.0,
}

# Consistent version styling matching Paper II's colorblind/HUSL version comparisons
STYLES = {
    "v201_all": dict(label="v2.0.1", marker="s", fillstyle="full", alpha=1.0),
    "v201_r245": dict(label=r"v2.0.1 ($r<24.5$)", marker="D", fillstyle="none", alpha=0.85),
    "new_r245": dict(label=version + " ($r<24.5$)", marker="o", fillstyle="full", alpha=1.0),
    "v201_whole": dict(label="v2.0.1 (whole survey)", marker="^", fillstyle="none", alpha=0.95),
}
PALETTE = sns.husl_palette(4, l=0.4)
COLORS = {
    "v201_all": PALETTE[0],
    "v201_r245": PALETTE[1],
    "new_r245": PALETTE[2],
    "v201_whole": PALETTE[3],
}


def norm_vec(block):
    val = np.asarray(block["value"], float) - np.asarray(block["skies_mean"], float)
    err = np.asarray(block["error"], float)
    return val / err


# ---------------------------------------------------------------------------
# 1. COSEBIs B-mode version comparison (exact Paper II _create_stacked_bmode_figure)
# ---------------------------------------------------------------------------
def make_cosebis():
    vers = ["v201_all", "v201_r245", "new_r245"]
    nmodes = 20
    full_ds, fid_ds = [], []
    for k in vers:
        for cut, target in (("1_250", full_ds), ("12_83", fid_ds)):
            bn = norm_vec(raw[k]["cosebis"][cut])[:nmodes]
            target.append(
                dict(
                    version=k,
                    color=COLORS[k],
                    Bn_normalized=bn,
                    **STYLES[k],
                )
            )
    all_y = [v for ds in (full_ds, fid_ds) for d in ds for v in (d["Bn_normalized"] - 1).tolist() + (d["Bn_normalized"] + 1).tolist()]
    yr = max(all_y) - min(all_y)
    ylims = (min(all_y) - 0.1 * yr, max(all_y) + 0.35 * yr)
    fig = _create_stacked_bmode_figure(
        fiducial_datasets=fid_ds,
        full_datasets=full_ds,
        nmodes=nmodes,
        scale_cuts={"full": (1.0, 250.0), "fiducial": (12.0, 83.0)},
        fiducial_idx=vers.index("new_r245"),
        y_limits=ylims,
        x_offsets=[-0.16, 0.0, 0.16],
        box_style=BOX_STYLE,
    )
    # Move the existing legend (preserving errorbar+marker handles) so it never touches the scale-cut label
    fig.axes[0].get_legend().set_loc("upper left")
    fig.savefig(out_dir / "bmodes-cosebis-versions.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("wrote", out_dir / "bmodes-cosebis-versions.png")


# ---------------------------------------------------------------------------
# 2. Pure E/B B-mode version comparison (exact Paper II bottom row, no E-mode)
# ---------------------------------------------------------------------------
def make_pure_eb():
    vers = ["v201_all", "v201_r245", "new_r245"]
    theta = np.asarray(raw["new_r245"]["theta"], float)
    datasets = []
    for k in vers:
        datasets.append(
            dict(
                version=k,
                color=COLORS[k],
                theta=np.asarray(raw[k]["theta"], float),
                xip_B_normalized=norm_vec(raw[k]["xip_B"]),
                xim_B_normalized=norm_vec(raw[k]["xim_B"]),
                **STYLES[k],
            )
        )
    x_offset_factors = [0.94, 1.0, 1.06]
    x_offset_range = (min(x_offset_factors), max(x_offset_factors))
    fid_idx = vers.index("new_r245")

    fig, axes = plt.subplots(1, 2, figsize=(FIG_WIDTH_FULL, FIG_WIDTH_FULL * 0.34), sharey=True)
    ms, capsize, capthick, elinewidth, mew = 2.8, 1.5, 0.35, 0.55, 0.5
    handles, labels = [], []
    for col, (mode_key, title) in enumerate((("xip_B", r"$\xi_+^{\mathrm{B}}$"), ("xim_B", r"$\xi_-^{\mathrm{B}}$"))):
        ax = axes[col]
        draw_normalized_boxes_log_scale(
            ax, theta, datasets, y_norm_key=f"{mode_key}_normalized",
            fiducial_idx=fid_idx, x_offset_range=x_offset_range, box_style=BOX_STYLE,
        )
        for i, d in enumerate(datasets):
            mfc = d["color"] if d["fillstyle"] == "full" else "none"
            line = ax.errorbar(
                d["theta"] * x_offset_factors[i],
                d[f"{mode_key}_normalized"],
                yerr=np.ones(len(d["theta"])),
                fmt=d["marker"],
                color=d["color"],
                alpha=d["alpha"],
                markerfacecolor=mfc,
                markeredgecolor=d["color"],
                markeredgewidth=mew,
                markersize=ms,
                capsize=capsize,
                capthick=capthick,
                elinewidth=elinewidth,
                zorder=2,
            )
            if col == 0:
                handles.append(line)
                labels.append(d["label"])
        ax.axhline(0, color="k", linestyle="--", alpha=0.6, linewidth=0.8)
        ax.axvspan(1.0, 12.0, alpha=0.1, color="gray", zorder=0)
        ax.axvspan(83.0, 250.0, alpha=0.1, color="gray", zorder=0)
        ax.set_xscale("log")
        ax.set_xlim(1, 250)
        ax.set_xlabel(r"$\theta$ [arcmin]")
        ax.set_title(title)
        if col == 0:
            ax.set_ylabel(r"$\xi^{\mathrm{B}} / \sigma$")
    axes[0].set_ylim(-3.6, 4.6)
    axes[1].tick_params(labelleft=False)
    axes[0].legend(handles, labels, loc="upper left", ncol=1, frameon=True, framealpha=0.92, fontsize=7.5)
    plt.tight_layout()
    fig.savefig(out_dir / "bmodes-pure-eb-versions.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("wrote", out_dir / "bmodes-pure-eb-versions.png")


# ---------------------------------------------------------------------------
# 3. Harmonic C_ell^BB and C_ell^EB version comparison (exact Paper II style)
# ---------------------------------------------------------------------------
def make_cl_versions():
    # Use the 32 bands up to ell=2048 or full 58 bands up to ell=4000 (keep ell >= 30 so sqrt scale is clean)
    vers = ["v201_all", "v201_whole", "new_r245"]
    ell_all = np.asarray(raw["new_r245"]["ell"], float)
    ell_edges = np.asarray(raw["new_r245"]["ell_edges"], float)
    keep = ell_all >= 50.0
    ell_ref = ell_all[keep]
    ell_widths = np.diff(ell_edges)[keep]

    datasets = []
    for k in vers:
        datasets.append(
            dict(
                version=k,
                color=COLORS[k],
                ell=ell_ref,
                cl_bb_normalized=norm_vec(raw[k]["bb"])[keep],
                cl_eb_normalized=norm_vec(raw[k]["eb"])[keep],
                **STYLES[k],
            )
        )

    fig, (ax_bb, ax_eb) = plt.subplots(2, 1, figsize=(FIG_WIDTH_FULL, FIG_WIDTH_FULL * 0.48), sharex=True)
    jitter_fraction = 0.14
    fid_idx = vers.index("new_r245")
    for ax, key in ((ax_bb, "cl_bb_normalized"), (ax_eb, "cl_eb_normalized")):
        draw_normalized_boxes_ell_scale(
            ax, ell_ref, ell_widths, datasets, y_norm_key=key,
            fiducial_idx=fid_idx, jitter_fraction=jitter_fraction, n_versions=len(datasets), box_style=BOX_STYLE,
        )

    handles, labels = [], []
    for i, d in enumerate(datasets):
        jitter_offset = (i - (len(datasets) - 1) / 2) * jitter_fraction
        ell_j = d["ell"] + jitter_offset * ell_widths
        mfc = d["color"] if d["fillstyle"] == "full" else "none"
        line = ax_bb.errorbar(
            ell_j, d["cl_bb_normalized"], yerr=np.ones_like(ell_j),
            fmt=d["marker"], color=d["color"], alpha=d["alpha"],
            markerfacecolor=mfc, markeredgecolor=d["color"],
            **ERRORBAR_DEFAULTS, zorder=2,
        )
        ax_eb.errorbar(
            ell_j, d["cl_eb_normalized"], yerr=np.ones_like(ell_j),
            fmt=d["marker"], color=d["color"], alpha=d["alpha"],
            markerfacecolor=mfc, markeredgecolor=d["color"],
            **ERRORBAR_DEFAULTS, zorder=2,
        )
        handles.append(line)
        labels.append(d["label"])

    major_ticks = np.array([100, 400, 900, 1600, 2500, 3600])
    minor_ticks = [i * 10 for i in range(5, 10)] + [i * 100 for i in range(1, 41)]
    for ax, ylabel in ((ax_bb, r"$C_\ell^{BB} / \sigma$"), (ax_eb, r"$C_\ell^{EB} / \sigma$")):
        ax.axhline(0, color="black", linewidth=0.8, alpha=0.6)
        ax.set_xscale("squareroot")
        ax.set_xlim(ell_ref.min() * 0.9, ell_ref.max() * 1.03)
        xlim = ax.get_xlim()
        ax.axvspan(xlim[0], 300, alpha=0.1, color="gray", zorder=0)
        ax.axvspan(1600, xlim[1], alpha=0.1, color="gray", zorder=0)
        ax.set_xlim(xlim)
        ax.set_xticks(major_ticks)
        ax.set_xticks(minor_ticks, minor=True)
        ax.minorticks_on()
        ax.tick_params(axis="x", which="minor", length=2, width=0.8)
        ax.set_ylabel(ylabel)
    lo, hi = ax_bb.get_ylim()
    ax_bb.set_ylim(lo - 0.6, hi + 1.0)
    ax_bb.legend(handles, labels, loc="lower center", ncol=3, frameon=True, framealpha=0.92, fontsize=7.5)
    ax_eb.set_xlabel(r"$\ell$")
    plt.tight_layout()
    plt.subplots_adjust(hspace=0.08)
    fig.savefig(out_dir / "bmodes-cl-versions.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
    print("wrote", out_dir / "bmodes-cl-versions.png")


# ---------------------------------------------------------------------------
# 4. Paper II PTE heatmaps: Pure-B (theta_min, theta_max) & C_ell^BB (ell_min, ell_max)
# ---------------------------------------------------------------------------
def pte_grid(vec, cov, n_samples):
    n = len(vec)
    mat = np.full((n, n), np.nan)
    for i in range(n):
        for j in range(i + 1, n):
            sl = slice(i, j + 1)
            try:
                _, pte, _ = compute_chi2_pte(vec[sl], cov[sl, sl], n_samples=n_samples)
                mat[i, j] = pte
            except np.linalg.LinAlgError:
                pass
    return mat


def make_pte_heatmaps():
    # Harmonic Cl^BB PTE heatmaps (3 panels: v2.0.1 same tiles, new catalog same tiles, v2.0.1 whole survey)
    vers = ["v201_all", "new_r245", "v201_whole"]
    ell_all = np.asarray(raw["new_r245"]["ell"], float)
    keep = (ell_all >= 80.0) & (ell_all <= 4000.0)
    ell = ell_all[keep]
    idx_fid_min = int(np.argmin(np.abs(ell - 300.0)))
    idx_fid_max = int(np.argmin(np.abs(ell - 1600.0)))
    matrices, ells, labels, fids = [], [], [], []
    for k in vers:
        b = raw[k]["bb"]
        vec = (np.asarray(b["value"], float) - np.asarray(b["skies_mean"], float))[keep]
        cov = np.asarray(b["cov"], float)[np.ix_(keep, keep)]
        matrices.append(pte_grid(vec, cov, n_samples=raw[k]["skies"]))
        ells.append(ell)
        labels.append(STYLES[k]["label"])
        fids.append((idx_fid_min, idx_fid_max))
    fig = create_npanel_composite(matrices, ells, labels, fid_indices=fids)
    fig.savefig(out_dir / "bmodes-cl-pte-matrices.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", out_dir / "bmodes-cl-pte-matrices.png")

    # Configuration-space Pure-B PTE heatmaps (2 rows x 2 cols: v2.0.1 same tiles vs new catalog same tiles)
    theta = np.asarray(raw["new_r245"]["theta"], float)
    edges = np.geomspace(1.0, 250.0, 21)
    fid_start = int(np.argmin(np.abs(edges[:-1] - 12.0)))
    fid_stop = int(np.argmin(np.abs(edges[1:] - 83.0)))
    fig = plt.figure(figsize=(5.6, 5.2))
    gs = fig.add_gridspec(2, 2, wspace=0.05, hspace=0.06, left=0.11, right=0.86, bottom=0.11, top=0.95)
    im = None
    for row, (k, short) in enumerate((("v201_all", "v2.0.1"), ("new_r245", version))):
        for col, (q, sym) in enumerate((("xip_B", r"\xi_+^{\mathrm{B}}"), ("xim_B", r"\xi_-^{\mathrm{B}}"))):
            ax = fig.add_subplot(gs[row, col])
            b = raw[k][q]
            vec = np.asarray(b["value"], float) - np.asarray(b["skies_mean"], float)
            cov = np.asarray(b["cov"], float)
            mat = pte_grid(vec, cov, n_samples=raw[k]["skies"])
            im = plot_pte_panel(
                ax, mat, theta, fid_start, fid_stop,
                rf"{short}: ${sym}$",
                show_xticklabels=(row == 1),
                show_yticklabels=(col == 0),
            )
    fig.canvas.draw()
    y_top = fig.axes[0].get_position().y1
    y_bot = fig.axes[2].get_position().y0
    cax = fig.add_axes([0.88, y_bot, 0.025, y_top - y_bot])
    cbar = fig.colorbar(im, cax=cax, spacing="proportional")
    format_pte_colorbar(cbar)
    cbar.set_label("PTE", fontsize=9)
    cbar.ax.tick_params(labelsize=7)
    fig.text(0.49, 0.02, r"$\theta_{\min}$ [arcmin]", ha="center")
    fig.text(0.02, 0.53, r"$\theta_{\max}$ [arcmin]", va="center", rotation="vertical")
    fig.savefig(out_dir / "bmodes-pure-eb-pte-matrices.png", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print("wrote", out_dir / "bmodes-pure-eb-pte-matrices.png")


if __name__ == "__main__":
    make_cosebis()
    make_pure_eb()
    make_cl_versions()
    make_pte_heatmaps()
