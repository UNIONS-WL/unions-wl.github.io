# Refreshing the production page

`production/status.html` is the production status: what ran, where, and how much compute.
The validation figures live in the sp_validation Lightcone Studio (`sp_validation/studio/`), one universe per catalogue version, built by `tools/lightcone/build.sbatch`; the page links to its comparisons.

## The plate

`plate.py` draws `production/plate.svg`, the chart that opens the page, as three nested washes: the tiles ShapePipe v2 run 1 published (`status.json`), the calibrated lensing sample and its tomographic part (the release's two HEALPix footprints).
Its docstring holds the command; rerun it when a footprint changes, and keep the areas in the cartouche of `status.html` matched to the washes.
The page points the two data stars at the Studio's comparisons and the two mock stars at the note on mocks.

Some objects on the plate open a figure when clicked (M33 so far).
To add one: name it in `EGGS` in `plate.py`, give it a title, figure and a few sentences in `EGGS` in `status.html`, and put the figure in `production/eggs/` with the script that draws it in `tools/` (`egg_m33.py` is the model).

## Fair share

`fairshare-push.sh <cluster> <account>…` samples the LevelFS of each account on the cluster it runs on, appends it to `production/fairshare/<cluster>.json` and pushes.
Run it from a clone used for nothing else:

    fairshare-push.sh fir rrg-kyi def-sfabbro def-waerbeke def-mjhudson
    fairshare-push.sh nibi def-sfabbro def-waerbeke def-mjhudson

The page recommends an account only from samples newer than three hours, so each cluster needs this on a timer.

## ShapePipe v2 run 1

`status.json` and `tile_history.json` are the record of the finished run and no longer change.
