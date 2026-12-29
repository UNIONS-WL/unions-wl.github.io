# /// script
# dependencies = ["numpy", "scipy", "sympy", "mpmath", "numba", "rocket-fft"]
# ///
"""COSEBIs B-modes of the additive B-mode C_ell^BB = 2.6e-11 exp(-(ell/2000)^2), amplitude 1, into fixed.json.

    uv run tools/pages/data/bmode_template.py <checkout of cosmo-numba>

cosmo-numba gives T+; T- is its integral, so NumbaQuadpack, which doesn't build with a recent compiler, isn't needed.
"""
import json
import sys
import types
from pathlib import Path

import numba
import numpy as np
from scipy.integrate import cumulative_simpson, simpson
from scipy.special import jv

sys.path.insert(0, sys.argv[1] + "/src")
sys.modules["cosmo_numba._version"] = types.SimpleNamespace(__version__="0")
sys.modules["NumbaQuadpack"] = types.SimpleNamespace(dqags=numba.njit(lambda f, a, b, data=None: (0.0, 0.0, True)))
from cosmo_numba.B_modes.cosebis import COSEBIS  # noqa: E402

ell = np.arange(1, 12001.0)
p = 2.6e-11 * np.exp(-(ell / 2000) ** 2) * ell / 2 / np.pi
out = {}
for lo, hi in ((1, 250), (1, 12), (12, 83), (83, 250)):
    t = np.geomspace(lo, hi, 2001)
    rad = np.radians(t / 60)
    x = np.array([[simpson(p * jv(k, ell * r), x=ell) for r in rad] for k in (0, 4)])
    k = COSEBIS(theta_min=lo, theta_max=hi, N_max=5, precision=120)
    tp = np.array(k.get_Tp_log(t))
    i2, i4 = (cumulative_simpson(tp * t**n, x=np.log(t), axis=1, initial=0) for n in (2, 4))
    tm = tp + 4 / t**2 * i2 - 12 / t**4 * i4
    b, e = (simpson((tp * x[0] + s * tm * x[1]) * rad / 2, x=rad, axis=1) for s in (1, -1))  # a B-mode has xi- of the opposite sign
    print(lo, hi, "B", b, "E left over", e)
    out[f"{lo} to {hi}′"] = [float(f"{v:.3g}") for v in b]
f = Path(__file__).parent / "fixed.json"
f.write_text(json.dumps(json.loads(f.read_text()) | {"bmode_template": out}, ensure_ascii=False, indent=1) + "\n")
