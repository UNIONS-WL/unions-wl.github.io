# UNIONS weak-lensing site

<https://unions-wl.github.io/>, served from `master`; a push deploys it.

## Organization

Cail approved this organization on 29 December 2026. It is fixed.

| address | what it is | changes when |
|---|---|---|
| `/` | a short introduction and links to the four parts | a part is added, with Cail's yes |
| `/progress.html` | the running story: why, where the work stands, what is next, a dated log | often |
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
- **Every page links to the main page.** `tools/lightcone/check.mjs` tests this.
- No redshift bins, n(z), cosmic-shear data vectors or E-modes of real sky on the site's own pages.

## How it is made

`python3 tools/pages/build.py [survey-2]` writes the pages from `tools/pages/content/` (text), `data/<version>.json` and `data/fixed.json` (numbers), `figures.py` and `pages.css`. Edit those and never the output. The three interactive pages of 20 December in `explainers/` (`chromatic_megacam`, `jax_pixel_psf`, `pixels_to_3x2pt`) are plain files that still wait to be taken into the topic pages; then their addresses go into `MOVED`.

`tools/lightcone/build.sbatch` exports the two Studios and the Report on a cluster and runs the same script. `node tools/lightcone/check.mjs <base url> <screenshot dir>` opens every page in a headless browser.

`production/status.html` is the finished record of the v2.0 production, linked from the status page. `shapepipe/status.html` and `catalogue/status.html` are boards of July 2026, kept at their addresses and linked from nowhere.
