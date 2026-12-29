#!/usr/bin/env bash
# Linux x86-64, CPython 3.12, git checkout of this entry. No root access.
set -euo pipefail
cd "$(dirname "$0")/.."
mode="${1:-pilot}"
case "$mode" in
  pilot|scale|ortools|all) ;;
  *) echo "Use pilot, scale, ortools or all" >&2; exit 2 ;;
esac
export PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
out="${RESULTS_DIR:-$work/rerun}"
mkdir -p "$out"
python3 report.py --check
python3 bench/bridge_check.py
python3 scale_report.py --check
python3 ort_report.py --check
python3 bench/fetch_reference.py "$work/reference"
python3 -m venv "$work/venv"
export PATH="$work/venv/bin:$PATH"
export PYTHONPATH="$work/reference/src"
python -m pip --disable-pip-version-check install --only-binary=:all: --no-deps --require-hashes -r bench/requirements.txt
python bench/check_comparators.py
if [[ $mode == pilot || $mode == all ]]; then
    seed=$(python -c 'import json;print(json.load(open("evidence/pilot/summary.json"))["seed"])')
    timeout 720 python bench/hunt.py --seed "$seed" --out "$out/pilot"
    python report.py --pilot "$out/pilot"
fi
if [[ $mode == scale || $mode == all ]]; then
    python bench/scale.py "$out/scale.csv"
    python scale_report.py --csv "$out/scale.csv"
fi
if [[ $mode == ortools || $mode == all ]]; then
    python -m pip --disable-pip-version-check install --only-binary=:all: --no-deps --require-hashes -r bench/ortools.txt
    python bench/compare_ortools.py "$out/ortools.csv"
    python ort_report.py --csv "$out/ortools.csv"
fi
