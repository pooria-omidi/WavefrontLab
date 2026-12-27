"""Verify a WavefrontLab installation.  Changes nothing in the repository; exit code 0 only if every check passes.

    .venv/bin/python .claude/skills/wavefrontlab/scripts/verify.py
"""
from __future__ import annotations

import json
import platform
import re
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

import numpy as np

import wavefrontlab
from opticalagent_core.runs import execute, run_to_folder, verify_folder
from opticalagent_core.zernike import phase_map, unit_disk_grid
from wavefrontlab.aberrations import random_aberration
from wavefrontlab.ao import SyntheticMicroscope
from wavefrontlab.cli import registry
from wavefrontlab.slm import SyntheticSLM, calibrate

ROOT = Path(__file__).resolve().parents[4]
LOCK = Path(__file__).resolve().parents[1] / "requirements.lock"
TOL = 1e-12          # rounding differs between platforms by about 1e-15


def need(condition, message: str):
    if not condition:
        raise AssertionError(message)


def largest_difference(a, b, where: str = "outputs") -> float:
    """Largest absolute difference of two plain-data results; any other mismatch raises."""
    if isinstance(a, dict) and isinstance(b, dict):
        need(a.keys() == b.keys(), f"{where}: different keys")
        return max((largest_difference(a[k], b[k], f"{where}/{k}") for k in a), default=0.0)
    if isinstance(a, list) and isinstance(b, list):
        need(len(a) == len(b), f"{where}: different lengths")
        return max((largest_difference(x, y, f"{where}[{i}]") for i, (x, y) in enumerate(zip(a, b))), default=0.0)
    if isinstance(a, float) and isinstance(b, float):
        return abs(a - b)
    need(a == b, f"{where}: {a!r} is not {b!r}")
    return 0.0


def versions() -> str:
    need(Path(wavefrontlab.__file__).resolve().is_relative_to(ROOT), f"wavefrontlab is imported from {wavefrontlab.__file__}")
    pins: dict = {}
    for name, pin in re.findall(r"^([\w-]+)==(\S+)", LOCK.read_text(encoding="utf-8"), re.M):
        pins.setdefault(name, set()).add(pin)
    found = {name: version(name) for name in pins}
    for name, v in found.items():
        need(v in pins[name], f"{name} {v} is installed, the lock file has {sorted(pins[name])}")
    return ", ".join([f"Python {platform.python_version()}", f"wavefrontlab {wavefrontlab.__version__}"]
                     + [f"{n} {v}" for n, v in found.items()])


def engines() -> str:
    state = {e["name"]: e["status"] for e in registry().list()}
    for name in ("adaptive_optics", "slm_calibration"):
        need(state.get(name) == "available", f"{name}: {state.get(name)}")
    return ", ".join(sorted(state))


def shipped_results() -> str:
    worst, count = 0.0, 0
    for man in sorted((ROOT / "examples" / "results").glob("*/manifest.json")):
        need(verify_folder(registry(), man.parent, rerun=False)["ok"], f"{man.parent.name}: a file was changed")
        saved = json.loads((man.parent / "inputs.json").read_text(encoding="utf-8"))
        stored = json.loads((man.parent / "outputs.json").read_text(encoding="utf-8"))
        now = json.loads(json.dumps(execute(registry(), saved["engine"], saved["inputs"])["outputs"]))
        worst, count = max(worst, largest_difference(stored, now)), count + 1
    need(count, "no stored results found")
    need(worst <= TOL, f"largest difference {worst:.1e}")
    return f"{count} results recalculated, largest difference {worst:.1e}"


def repeatable() -> str:
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("adaptive_optics", "slm_calibration"):
            res = verify_folder(registry(), run_to_folder(registry(), name, {}, Path(tmp)))
            need(res["ok"], f"{name}: {res}")
    return "saved runs repeat bit for bit on this machine"


def direct_metric(coeffs: dict, order: int, n: int = 64, oversample: int = 4) -> float:
    """Focus metric from an explicit Fourier sum, without the FFT or any code of ao.py."""
    rho, theta, mask = unit_disk_grid(n)
    k = n * oversample
    kernel = np.exp(-2j * np.pi * np.outer((np.arange(k) - k / 2) / k, np.arange(n)))

    def total(phase):
        return np.sum((np.abs(kernel @ (mask * np.exp(1j * phase)) @ kernel.T) ** 2) ** order)
    return float(total(phase_map(coeffs, rho, theta)) / total(np.zeros_like(rho)))


def focus_metric() -> str:
    worst, default3 = 0.0, 0.0
    for rms_rad in (0.3, 1.0, 2.0):
        for seed in range(3):
            ab = random_aberration(rms_rad, seed)
            for order, pad in ((2, 2), (3, 4)):
                engine = SyntheticMicroscope(ab, order=order, pad=pad).true_metric(np.zeros(8))
                worst = max(worst, abs(engine / direct_metric(ab, order) - 1))
            default3 = max(default3, abs(SyntheticMicroscope(ab, order=3).true_metric(np.zeros(8)) / direct_metric(ab, 3) - 1))
    need(worst <= TOL, f"relative difference {worst:.1e}")
    return (f"relative difference {worst:.1e} to a direct Fourier sum "
            f"(order 3 with the default pad=2: {default3:.1e}, a known sampling limit)")


def modulator() -> str:
    """Without noise the calibration must reach the best grey level for every target, found here by exhaustive search."""
    dev = SyntheticSLM()
    phase = dev.response(np.arange(dev.levels)) - dev.response(0)
    target = np.arange(dev.levels) * 2 * np.pi / dev.levels
    best = float(np.sqrt(np.mean(np.min(np.abs(phase[None, :] - target[:, None]), axis=1) ** 2)))
    diff = abs(calibrate(dev, noise=0.0)["calibrated"]["rms_error_rad"] - best)
    need(diff <= TOL, f"difference {diff:.1e} rad")
    return f"difference {diff:.1e} rad to an exhaustive search"


def unit_tests() -> str:
    p = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=ROOT, capture_output=True, text=True)
    need(p.returncode == 0, "\n" + p.stderr[-3000:])
    return p.stderr.strip().splitlines()[-3] + ", " + p.stderr.strip().splitlines()[-1]


CHECKS = (("versions", versions), ("engines", engines), ("shipped results", shipped_results), ("repeatability", repeatable),
          ("focus metric", focus_metric), ("modulator", modulator), ("unit tests", unit_tests))


def main() -> int:
    failed = 0
    for name, check in CHECKS:
        try:
            print(f"PASS  {name:16s} {check()}", flush=True)
        except Exception as e:                       # report every check, also after an unexpected error
            failed += 1
            print(f"FAIL  {name:16s} {type(e).__name__}: {e}", flush=True)
    print("WavefrontLab is ready" if not failed else f"WavefrontLab is NOT verified: {failed} check(s) failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
