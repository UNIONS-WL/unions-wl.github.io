"""Tests for pipeline/checkout.py and pipeline/checks.py: every check kind once true and once false."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import checks
import checkout as pipeline_code


def _write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def make_trees(base: Path) -> dict[str, pipeline_code.Checkout]:
    sp = base / "sp"
    _write(
        sp,
        "workflow/config.yaml",
        """
input_type: data
psf_model: fitted
exposure_masking: weightmask
photometry:
  bands: u,g,r,i,z/z2
  empty_key: ""
""",
    )
    _write(
        sp,
        "workflow/rules/exposure.smk",
        """
if EXPOSURE_MASKING == "weightmask":
    rule exp_weightmask:
        shell:
            sp_shell("exp_weightmask", "config_exp_Wm.ini")

_EXP_PSF_CONFIG = "config_exp_jax_psf.ini" if PSF_MODEL == "fitted" else "config_exp_fake.ini"

rule exp_psf:
    shell:
        sp_shell("exp_psf", _EXP_PSF_CONFIG)
""",
    )
    _write(
        sp,
        "workflow/rules/tile.smk",
        """
rule tile_ngmix:
    shell:
        sp_shell("tile_ngmix", "config_tile_Ng.ini")
""",
    )
    _write(
        sp,
        "workflow/config/cfis/config_exp_Wm.ini",
        """
[EXECUTION]
MODULE = weightmask_runner

[WEIGHTMASK_RUNNER]
FLAG_FLATS = True
""",
    )
    _write(
        sp,
        "workflow/config/cfis/config_exp_jax_psf.ini",
        """
[EXECUTION]
MODULE = psfex_reg_runner
""",
    )
    _write(
        sp,
        "workflow/config/cfis/config_tile_Ng.ini",
        """
[EXECUTION]
MODULE = ngmix_runner
""",
    )
    _write(sp, "src/shapepipe/__init__.py", "")
    _write(sp, "src/shapepipe/modules/__init__.py", "")
    _write(
        sp,
        "src/shapepipe/modules/weightmask_runner.py",
        """
import weightmask
def run():
    return weightmask.mask()
""",
    )
    _write(
        sp,
        "src/shapepipe/modules/psfex_reg_runner.py",
        """
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    import only_for_types

def run():
    # Function-level import must be followed.
    from shapepipe.modules.jax_psf_package.pixel_field import fit_psf
    return fit_psf()
""",
    )
    _write(sp, "src/shapepipe/modules/jax_psf_package/__init__.py", "")
    _write(
        sp,
        "src/shapepipe/modules/jax_psf_package/pixel_field.py",
        """
import jax
import galsim

def fit_psf():
    return jax, galsim

def recursive_only(n):
    if n > 0:
        return recursive_only(n - 1)
    return 0
""",
    )
    _write(
        sp,
        "src/shapepipe/modules/ngmix_runner.py",
        """
from shapepipe.modules.ngmix_package.per_image_detection import run_detect
def run():
    return run_detect()
""",
    )
    _write(sp, "src/shapepipe/modules/ngmix_package/__init__.py", "")
    _write(
        sp,
        "src/shapepipe/modules/ngmix_package/per_image_detection.py",
        """
import numba

def rise(x):
    return x + 1

def unused_helper():
    return 42

def run_detect():
    return rise(3)
""",
    )
    _write(
        sp,
        "astra.yaml",
        """
universes:
  baseline:
    decisions:
      masking.pixel_mask_source: survey
      star_selection_psf.psf_modelling_software: psfex
  committed:
    derived_from: baseline
    decisions:
      star_selection_psf.psf_modelling_software: jax_pixel_nonaffine
""",
    )
    _write(
        sp,
        "uv.lock",
        """
version = 1

[[package]]
name = "weightmask"
version = "0.4.1"

[[package]]
name = "jax"
version = "0.5.0"
""",
    )

    spv = base / "spv"
    _write(
        spv,
        "workflow/rules/calibrate.smk",
        """
rule calibrated_sample:
    params:
        script=_REPO / "scripts/calibrate_sample.py"
    shell:
        "python {params.script}"
""",
    )
    _write(
        spv,
        "scripts/calibrate_sample.py",
        """
from sp_validation.response import compute_response
compute_response()
""",
    )
    _write(spv, "src/sp_validation/__init__.py", "")
    _write(
        spv,
        "src/sp_validation/response.py",
        """
import treecorr
def compute_response():
    return treecorr
""",
    )
    return {
        "shapepipe": pipeline_code.Checkout(sp, repo="shapepipe"),
        "sp_validation": pipeline_code.Checkout(spv, repo="sp_validation"),
    }


class TestChecks(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.repos = make_trees(self.base)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def assertCheck(self, check: dict, expected: bool) -> None:
        ok, detail = checks.evaluate(check, self.repos)
        self.assertEqual(ok, expected, f"{check} -> ({ok}, {detail})")

    def test_setting(self) -> None:
        self.assertCheck({"setting": {"psf_model": "fitted"}}, True)
        self.assertCheck({"setting": {"psf_model": "fake"}}, False)
        self.assertCheck({"setting": {"photometry.bands": "u,g,r,i,z/z2"}}, True)
        self.assertCheck({"setting": {"photometry.bands": "r"}}, False)
        self.assertCheck({"setting": {"photometry.bands": {"set": True}}}, True)
        self.assertCheck({"setting": {"photometry.empty_key": {"set": True}}}, False)
        self.assertCheck({"setting": {"photometry.empty_key": {"set": False}}}, True)

    def test_ini(self) -> None:
        self.assertCheck({"ini": {"file": "config_exp_Wm.ini", "key": "WEIGHTMASK_RUNNER.FLAG_FLATS", "is": "True"}}, True)
        self.assertCheck({"ini": {"file": "config_exp_Wm.ini", "key": "WEIGHTMASK_RUNNER.FLAG_FLATS", "is": "False"}}, False)
        self.assertCheck({"ini": {"file": "missing.ini", "key": "A.B", "is": "1"}}, False)

    def test_runs(self) -> None:
        self.assertCheck({"runs": {"rule": "exp_psf", "module": "psfex_reg_runner"}}, True)
        self.assertCheck({"runs": {"rule": "exp_psf", "module": "psfex_runner"}}, False)

    def test_loads_and_loads_not(self) -> None:
        # Function-level import in psfex_reg_runner reaches jax_psf_package/pixel_field.py -> jax, galsim
        self.assertCheck({"loads": {"rule": "exp_psf", "package": "jax"}}, True)
        self.assertCheck({"loads": {"rule": "exp_psf", "package": "galsim"}}, True)
        self.assertCheck({"loads": {"rule": "exp_psf", "package": "only_for_types"}}, False)
        self.assertCheck({"loads_not": {"rule": "tile_ngmix", "package": "ngmix"}}, True)
        self.assertCheck({"loads_not": {"rule": "tile_ngmix", "package": "numba"}}, False)
        self.assertCheck({"loads": {"rule": "calibrated_sample", "package": "treecorr"}, "repo": "sp_validation"}, True)
        self.assertCheck({"loads": {"rule": "calibrated_sample", "package": "ngmix"}, "repo": "sp_validation"}, False)

    def test_uses(self) -> None:
        self.assertCheck({"uses": {"rule": "tile_ngmix", "name": "ngmix_package/per_image_detection.py::rise"}}, True)
        # Defined in reachable file, never called
        self.assertCheck({"uses": {"rule": "tile_ngmix", "name": "ngmix_package/per_image_detection.py::unused_helper"}}, False)
        # Recursive self-call inside own body does not count as external use
        self.assertCheck({"uses": {"rule": "exp_psf", "name": "jax_psf_package/pixel_field.py::recursive_only"}}, False)
        # Function-level import + call in sp_validation
        self.assertCheck(
            {"uses": {"rule": "calibrated_sample", "name": "sp_validation/response.py::compute_response"}, "repo": "sp_validation"},
            True,
        )

    def test_has(self) -> None:
        self.assertCheck({"has": {"file": "src/shapepipe/modules/ngmix_package/per_image_detection.py", "text": r"def rise\("}}, True)
        self.assertCheck({"has": {"file": "src/shapepipe/modules/ngmix_package/per_image_detection.py", "text": r"def nonexistent\("}}, False)

    def test_record(self) -> None:
        # Overridden in committed
        self.assertCheck({"record": {"star_selection_psf.psf_modelling_software": "jax_pixel_nonaffine"}}, True)
        self.assertCheck({"record": {"star_selection_psf.psf_modelling_software": "psfex"}}, False)
        # Inherited from baseline via derived_from
        self.assertCheck({"record": {"masking.pixel_mask_source": "survey"}}, True)
        self.assertCheck({"record": {"masking.pixel_mask_source": "weightmask"}}, False)

    def test_version(self) -> None:
        self.assertCheck({"version": {"weightmask": "0.4.1"}}, True)
        self.assertCheck({"version": {"weightmask": "0.3.0"}}, False)

    def test_hand(self) -> None:
        self.assertCheck({"hand": "Confirmed manually, 29 December 2026"}, True)
        self.assertTrue(checks.is_hand({"hand": "x"}))
        self.assertCheck({"open": "Has not run on a real tile yet"}, False)
        self.assertTrue(checks.is_hand({"open": "x"}))
        self.assertFalse(checks.is_hand({"setting": {"a": 1}}))

    def test_request_state_and_cli(self) -> None:
        steps_yaml = self.base / "steps.yaml"
        asked_yaml = self.base / "asked.yaml"
        steps_yaml.write_text(
            """
steps:
  - id: psf
    checks:
      - {setting: {psf_model: fitted}}
    choices:
      - name: Pixel PSF
        why: test
        checks:
          - {loads: {rule: exp_psf, package: jax}}
""",
            encoding="utf-8",
        )
        asked_yaml.write_text(
            """
- id: r-in
  step: psf
  what: Pixel PSF
  checks:
    - {setting: {psf_model: fitted}}
- id: r-part
  step: psf
  what: Partial feature
  checks:
    - {setting: {psf_model: impossible}}
  part:
    - {loads: {rule: exp_psf, package: jax}}
- id: r-not
  step: psf
  what: Missing feature
  checks:
    - {setting: {psf_model: impossible}}
""",
            encoding="utf-8",
        )
        import yaml

        asked = yaml.safe_load(asked_yaml.read_text())
        self.assertEqual(checks.request_state(asked[0], self.repos)[0], "in")
        self.assertEqual(checks.request_state(asked[1], self.repos)[0], "part")
        self.assertEqual(checks.request_state(asked[2], self.repos)[0], "not")

        proc = subprocess.run(
            [
                sys.executable,
                str(Path(__file__).parent / "checks.py"),
                "--shapepipe",
                str(self.base / "sp"),
                "--sp-validation",
                str(self.base / "spv"),
                str(steps_yaml),
                str(asked_yaml),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("FAIL asked:r-part [part]", proc.stdout)
        self.assertIn("FAIL asked:r-not [not]", proc.stdout)

    def test_own_sources_and_programs(self) -> None:
        sp_root = self.base / "sp"
        _write(sp_root, "src/shapepipe/pipeline/__init__.py", "")
        _write(
            sp_root,
            "src/shapepipe/pipeline/str_handler.py",
            "import galsim\ndef fmt(): return galsim\n",
        )
        _write(
            sp_root,
            "src/shapepipe/modules/weightmask_runner.py",
            """
import shutil, subprocess
import weightmask
from shapepipe.pipeline.str_handler import fmt
from shapepipe.modules.module_decorator import module_runner

@module_runner(executes="psfex")
def run(conn):
    conn.execute("SELECT 1")
    subprocess.run(["git", "rev-parse", "HEAD"])
    fp = shutil.which("funpack")
    subprocess.run([fp, "a.fz"])
    return weightmask, fmt()
""",
        )
        co = pipeline_code.Checkout(sp_root, repo="shapepipe")
        # Full reachability sees galsim through str_handler, own sources do NOT.
        _, full_out = co.rule_reachable("exp_weightmask")
        self.assertIn("galsim", full_out)
        own_files, own_out = co.step_own_sources([], ["exp_weightmask"])
        self.assertIn("weightmask", own_out)
        self.assertNotIn("galsim", own_out)
        progs = co.programs(own_files)
        self.assertEqual(set(progs), {"psfex", "funpack"})

    def test_fmt_text_bands_and_markup(self) -> None:
        sys.path.insert(0, str(Path(__file__).parents[1]))
        from pipeline import build as pipeline_build

        self.assertEqual(
            pipeline_build.fmt_text("in u, g, r, i and z."),
            "in <i>u</i>, <i>g</i>, <i>r</i>, <i>i</i> and <i>z</i>.",
        )
        self.assertEqual(
            pipeline_build.fmt_text("r-band, e.g. *bright* stars, i.e. `r` and I."),
            "<i>r</i>-band, e.g. <i>bright</i> stars, i.e. <code>r</code> and I.",
        )
        self.assertEqual(
            pipeline_build.fmt_text("z/z2, Photo-z and `u, g, r`"),
            "<i>z</i>/z2, Photo-z and <code>u, g, r</code>",
        )

    def test_in_src_absolute_import_not_shadowed_by_same_name_file(self) -> None:
        sp_root = self.base / "sp"
        _write(sp_root, "src/shapepipe/modules/frostz_package/__init__.py", "from .frostz import fit\n")
        _write(sp_root, "src/shapepipe/modules/frostz_package/frostz.py", "import frostz\ndef fit(): return frostz\n")
        _write(
            sp_root,
            "src/shapepipe/modules/weightmask_runner.py",
            "from shapepipe.modules.frostz_package import fit\ndef run(): return fit()\n",
        )
        co = pipeline_code.Checkout(sp_root, repo="shapepipe")
        _, outside = co.rule_reachable("exp_weightmask")
        self.assertIn("frostz", outside)


if __name__ == "__main__":
    unittest.main()
