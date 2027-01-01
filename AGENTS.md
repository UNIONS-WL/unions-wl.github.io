# UNIONS weak-lensing site

<https://unions-wl.github.io/>, served from `master`; a push deploys it.

## Organization

Cail approved this organization on 29 December 2026. It is fixed.

| address | what it is | changes when |
|---|---|---|
| `/` | a short introduction and links to the five parts | a part is added, with Cail's yes |
| `/progress.html` | the running story: why, where the work stands, what is next, a dated log | often |
| `/pipeline.html` | the nine steps of the pipeline and whose code runs, read from the code | when ShapePipe or sp_validation moves |
| `/explainers/` | one page a topic: the effect, interactive, with its evidence; the case for the new catalog on top | a result comes in |
| `/analyses.html` | ShapePipe, sp_validation and the Report in Lightcone | the Lightcone build changes |
| `/status.html` | versions of the catalog and the steps before the survey run; the only status board | a step is done |

## Rules

- **Feedback on a page changes that page,** not the organization. Do what was asked, and no more.
- **An explainer is one page: the effect, an interactive figure that lets the reader see it, and our evidence, in one text.** (Cail, 29 December: "these are not separate things, and they should all be kept kind of together and up to date.") The interactive figure shows the pipeline as it is now and changes with it. There is no separate shelf of interactive pages.
- **A new result goes into an existing page.** A new topic page is an exception and needs a topic that none covers.
- **Adding, moving or removing a part needs Cail's yes first.**
- **An address that has been public keeps working.** A page that moves gets an entry in `MOVED` of `tools/pages/build.py`.
- **PSF leakage and B-modes are shown from 1 to 250′,** as curves and data vectors. 12 to 83′ is no default range.
- **B-mode figures use ONLY the exact Paper II version-comparison and PTE-matrix plots** (`cosebis_version_comparison`, `pure_eb_version_comparison`, `cl_version_comparison`, `config_space_pte_matrices`, `harmonic_space_pte_matrices`, drawn by `compare_b_modes.py` of `sp_validation`, which `tools/pages/data/bmodes.py` calls). Never invent custom B-mode plots. Every version in them is measured data, never a fitted curve, and a selection of galaxies can be a version.
- **Every page links to the main page.** `tools/lightcone/check.mjs` tests this.
- No redshift bins, n(z), cosmic-shear data vectors or E-modes of real sky on the site's own pages.

## How it is made

`python3 tools/pages/build.py [survey-4]` writes the pages from `tools/pages/content/` (text), `data/<version>.json` and `data/fixed.json` (numbers), `figures.py`, `js/` and `pages.css`. Edit those and never the output. In the data file `test` names the version and the tiles of everything measured on the 995 test tiles, and the table of evidence says for each row what it was measured on. Labels inside a chart are SVG text and take no HTML tags. Each topic page has a script `js/<page>.js` that computes its interactive figures in the browser from the same data files; `js/lib.js` holds what they share. A script draws a curve into a chart of `charts.py` through `chart(svg).curve(...)`, so a model and the measured points share one figure. `data/bmodes.py` computes the six PTEs of the B-modes paper's test for several catalogs on the same tiles and draws the paper's five figures of them. `data/bands.py` writes the gain from *g* and *z* and draws the map of bands. `data/psf_by_angle.py` writes the numbers that the PSF sliders use. `data/sim_real.py` writes how the simulated tiles differ from the real ones.

`tools/pages/pipeline/build.py` writes `pipeline.html` and `pipeline.json` from `tools/pages/pipeline/steps.yaml`, `stamps.json`, `pipeline.css`, and clones of ShapePipe and `sp_validation`, checking every claim against the newest `survey-*` tag and the heads of `edge`. `tools/pages/build.py` calls it when `--shapepipe` and `--sp-validation` are given, and `.github/workflows/pages.yml` rebuilds the page at every push and twice an hour when either repository has moved. GitHub skips many scheduled runs, so a timer on lensing (`tools/pages/pipeline/follow.py`, every ten minutes) starts the same workflow when the page is behind. The stamps come from one real tile; `stamps.py` says how to cut them again.

`tools/lightcone/build.sbatch` exports the two Studios and the Report on a cluster and runs the same script. `node tools/lightcone/check.mjs <base url> <screenshot dir>` opens every page in a headless browser.

`production/status.html` is the finished record of the v2.0 production, linked from the status page. `shapepipe/status.html` and `catalogue/status.html` are boards of July 2026, kept at their addresses and linked from nowhere.
