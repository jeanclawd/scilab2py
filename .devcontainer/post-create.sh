#!/usr/bin/env bash
# Runs once after the container is created: project venv, Jupyter, Scilab kernel.
set -euo pipefail
cd "$(dirname "$0")/.."

uv sync --group dev --group jupyter
uv run python -m scilab_kernel install --sys-prefix

echo
echo "scilab2py dev container ready"
echo "  Scilab:     $(/opt/scilab/bin/scilab-cli -nwni -quit -e 'disp(getversion())' 2>/dev/null | tr -d ' ' | tail -1)"
echo "  Tests:      uv run pytest"
echo "  Notebook:   uv run jupyter lab --ip=0.0.0.0 --no-browser   (port 8888)"
echo "  Desktop:    port 6080 (password vscode), then run 'scilab' or 'xcos' in a terminal"
