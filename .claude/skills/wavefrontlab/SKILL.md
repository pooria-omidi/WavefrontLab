---
name: wavefrontlab
description: Install, verify and run the WavefrontLab engines (Zernike aberrations, sensorless adaptive optics, phase modulator calibration). Use for any wavefront, aberration, Strehl, adaptive optics or SLM calculation in this repository, when setting up or checking the environment, when verify fails, or when the user asks for the WavefrontLab GUI, a report or saved runs.
---

# WavefrontLab

## Start

Run this first in every session, from the repository root. It takes seconds when the environment is already installed.

```bash
.claude/skills/wavefrontlab/scripts/setup.sh
```

Continue only after `WavefrontLab is ready`. If a check fails, report it with its message. Do not relax a tolerance, skip a check or
edit an engine to make it pass. Causes and remedies: `docs/CLOUD_SETUP.md`.

Use `.venv/bin/python` for all commands below; the system `python` does not have the package.

## Calculate

| engine | inputs (default) |
|---|---|
| `adaptive_optics` | `aberration_rms_rad` (1.0), `budget` in measurements (96), `order` of excitation (2), `photons` per measurement at perfect correction (none = no noise), `seed` (0) |
| `slm_calibration` | `bits` (8), `gamma` of the response (1.25), `noise` (0.01), `seed` (0) |

```bash
.venv/bin/python -m wavefrontlab run adaptive_optics --set budget=120 order=3 photons=2000 --out private/runs
.venv/bin/python -m wavefrontlab verify private/runs/<run folder>
.venv/bin/python -m wavefrontlab demo --out private/demo_report
```

`--out` saves inputs, outputs and hashes. For what the command line does not offer, call the same code from Python:

```python
from wavefrontlab.aberrations import named, random_aberration   # {Noll index: rad RMS}
from wavefrontlab.ao import SyntheticMicroscope, compare        # own coefficients, modes, pad, n_pupil
from wavefrontlab.slm import SyntheticSLM, calibrate            # stroke_rad, ripple_rad, ripple_period
```

## Rules for results

* Ask for missing parameters that change the answer: aberration, excitation order, budget, photons. List every default you used.
* Coefficients are radians RMS, Noll order. Convert from length with `2 * pi * rms / wavelength`; ask for the wavelength.
* Give only numbers that an engine calculated in this session. Label a calculation made outside WavefrontLab as such.
* For `order=3` the default `pad=2` undersamples the metric (up to about 1.4 % in 30 test cases). For absolute values, recalculate
  the final metric with `SyntheticMicroscope(..., order=3, pad=4)` and say so.
* The default 64-sample pupil differs from 256 samples by up to about 2 % (order 2) or 4 % (order 3). Check convergence with `n_pupil`.
* One aberration does not rank the two methods. Use many seeds and give the range.
* Say what is not modelled: scalar focus, ideal corrector, photon noise only, synthetic modulator, no comparison with an experiment.
  Lens design, ray tracing, high NA and tolerances are outside this package; the companion package `opticalagent` covers some of them.

## Do not change the algorithms

`src/wavefrontlab/` and `examples/results/` are the reference. Do not edit them for setup, speed or a wanted result. Change them only when
the user explicitly asks for that change, with a test as `CONTRIBUTING.md` describes. Put study scripts in `private/`.

## Private data

* This may be a public repository. Keep the user's measurements, specifications, lens files, vendor data and run outputs in `private/`,
  which git ignores. Tell the user that `private/` is lost with the cloud container, and send them the files they want to keep.
* Never use `git add -f`, and add files by name, not with `git add .`. Read `git diff --cached` before each commit.
* Do not put private values in examples, tests, commit messages, pull requests or requests to web services.

## GUI

WavefrontLab has no GUI of its own. The companion application `opticalagent-gui` contains an Adaptive optics page. Install and start it as
described in `docs/CLOUD_SETUP.md`. It has no login and listens on `127.0.0.1` only: never bind it to another address, change its host
check, or put a tunnel or proxy in front of it. The user cannot open it from their own browser in a cloud session; drive it with the
container's browser and send screenshots, or give them the commands to run it on their own computer.
