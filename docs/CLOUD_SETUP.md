# Setup in cloud sessions

How a fresh Linux container, such as a Claude Code cloud session, installs and verifies WavefrontLab. The same commands work on any Linux
computer. Windows is not covered by the script; use the installation in the README there.

## Start

From the repository root:

```bash
.claude/skills/wavefrontlab/scripts/setup.sh
```

The script

1. creates `.venv` in the repository, which git ignores,
2. installs the pinned dependencies and checks the SHA-256 of every downloaded file,
3. installs this checkout in development mode, so the engines are the ones in `src/wavefrontlab`,
4. runs `verify.py`.

It ends with `WavefrontLab is ready` and exit code 0, or names the failed checks and returns another code. Repeating it is safe: the
installation is skipped unless the lock file, `pyproject.toml`, the folder or the Python version changed. The verification always runs.

Then use the environment, for example:

```bash
.venv/bin/python -m wavefrontlab run adaptive_optics --set budget=120 order=3 seed=3
```

`WAVEFRONTLAB_PYTHON` selects another interpreter and `WAVEFRONTLAB_VENV` another environment folder.

## Dependencies

| dependency | version | use |
|---|---|---|
| Python with `venv` | 3.10 or newer | everything |
| bash, coreutils | any current version | `setup.sh` |
| numpy | 2.5.5; 2.2.6 on Python 3.10 and 3.11 | numerical work |
| opticalagent-core | 0.9.0 | engine registry, saved runs, Zernike polynomials |
| setuptools | 84.2.1 | installation only |

`.claude/skills/wavefrontlab/requirements.lock` holds these versions and hashes. The limits for normal users stay in `pyproject.toml`.
Only `pypi.org` and `files.pythonhosted.org` must be reachable. No account, key or secret is needed. matplotlib is needed only to make
the README figures again and is not installed.

## What is verified

| check | passes when |
|---|---|
| versions | the installed versions are the pinned ones and the package comes from this checkout |
| engines | `adaptive_optics` and `slm_calibration` are available |
| shipped results | the files in `examples/results` are unchanged and recalculate within 1e-12 |
| repeatability | a new run of each engine repeats bit for bit |
| focus metric | the FFT metric equals an explicit Fourier sum within 1e-12, for 9 aberrations |
| modulator | the noise-free calibration equals an exhaustive search within 1e-12 rad |
| unit tests | the test suite passes, including the README example |

`python -m wavefrontlab verify examples/results/<folder>` compares exact hashes. The stored results were made on Windows, and on Linux
they differ in the last digits, by about 1e-15, so this command reports `"rerun_outputs_identical": false` there. That is rounding and
not a changed algorithm; `verify.py` makes the comparison with a tolerance instead.

The checks show that the code calculates its model correctly. They do not compare it with an experiment.

## Automatic setup of new sessions

In Claude Code on the web, put this in the *Setup script* of the cloud environment. It runs in the folder that contains the checkout, before
Claude starts. A failure is written to the log and does not stop the session.

```bash
#!/bin/bash
if [ -d WavefrontLab ]; then
  setup=WavefrontLab/.claude/skills/wavefrontlab/scripts/setup.sh
  if [ -f "$setup" ]; then
    bash "$setup"
  else  # a branch without the setup files: install only, not verified
    python3 -m venv WavefrontLab/.venv && WavefrontLab/.venv/bin/python -m pip install -q -e ./WavefrontLab
  fi > wavefrontlab_setup.log 2>&1 || echo "WavefrontLab setup failed, see wavefrontlab_setup.log"
fi
```

In an environment without it, the skill in `.claude/skills/wavefrontlab` tells Claude to run `setup.sh` before the first calculation.

## Optional: the browser application

The GUI belongs to the companion package `opticalagent`. Keep it in its own environment, because it brings the released WavefrontLab from
PyPI and not this checkout:

```bash
python3 -m venv .venv-gui
```

```bash
.venv-gui/bin/python -m pip install opticalagent==0.9.1 opticalagent-core==0.9.0 wavefrontlab==0.9.0 threephotonsim==0.9.1 optomechanicaldesigner==0.9.0 numpy==2.5.5
```

```bash
.venv-gui/bin/opticalagent-gui --workspace private/gui_workspace
```

These versions need Python 3.12 or newer. The application has no login and accepts connections from its own computer only. A cloud session
offers no private way to open it from outside, so do not publish it through a tunnel. On your own computer, add `--open`.

## Private data

Keep measurements, specifications, lens files and study outputs in `private/`. Git ignores that folder and common lens design files. It is
deleted with the cloud container, so download what you want to keep. Ignore rules do not stop `git add -f` and do not recognise private
values in other files: read `git diff --cached` before you commit.

## Problems

| message | remedy |
|---|---|
| `no Python 3.10 or newer with the venv module` | install one, or name it in `WAVEFRONTLAB_PYTHON` |
| pip cannot reach `pypi.org` | allow package managers in the network access of the environment |
| `THESE PACKAGES DO NOT MATCH THE HASHES` | do not bypass it; the download is not the pinned file |
| `versions` fails | delete `.venv` and run `setup.sh` again |
| `shipped results`, `focus metric` or `modulator` fails | the calculation changed: compare `src/wavefrontlab` with the last release |

## Changing a version

Edit the version in `requirements.lock`, replace its hashes with the SHA-256 values listed under *Download files* on PyPI, and run
`setup.sh`. Commit the change only if every check passes on Python 3.11 and 3.12 or newer.
