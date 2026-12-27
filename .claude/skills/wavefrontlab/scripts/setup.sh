#!/usr/bin/env bash
# Install WavefrontLab from this checkout into .venv with pinned dependencies, then verify the engines.
# Safe to repeat: the installation is skipped when nothing changed; the verification always runs.
#
#   WAVEFRONTLAB_PYTHON   interpreter to use (default: python3, then python3.13 to python3.10)
#   WAVEFRONTLAB_VENV     environment folder (default: .venv in the repository)
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
root=$(cd "$here/../../../.." && pwd)
lock="$here/../requirements.lock"
venv=${WAVEFRONTLAB_VENV:-$root/.venv}

find_python() {
    local p
    for p in ${WAVEFRONTLAB_PYTHON:-python3 python3.13 python3.12 python3.11 python3.10}; do
        if "$p" -c 'import sys, venv, ensurepip; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
            echo "$p"
            return
        fi
    done
    echo "setup: no Python 3.10 or newer with the venv module was found" >&2
    return 1
}

if [ ! -x "$venv/bin/python" ]; then
    python=$(find_python)
    echo "setup: creating $venv with $("$python" -V)"
    "$python" -m venv "$venv"
fi

py="$venv/bin/python"
stamp="$venv/wavefrontlab-setup.sha256"
state=$({ "$py" -V; echo "$root"; cat "$lock" "$root/pyproject.toml"; } | sha256sum | cut -d' ' -f1)
if [ "$(cat "$stamp" 2>/dev/null)" != "$state" ]; then
    echo "setup: installing pinned dependencies and WavefrontLab"
    rm -f "$stamp"
    export PIP_DISABLE_PIP_VERSION_CHECK=1
    "$py" -m pip install --quiet --require-hashes --only-binary :all: -r "$lock"
    "$py" -m pip install --quiet --no-deps --no-build-isolation -e "$root"
    "$py" -m pip check
    echo "$state" > "$stamp"
else
    echo "setup: installation is up to date"
fi

"$py" "$here/verify.py"
