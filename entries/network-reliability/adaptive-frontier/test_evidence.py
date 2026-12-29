"""Recompute the evidence in CI without downloading any solver or input."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent


@pytest.mark.parametrize(
    "filename", ["report.py", "scale_report.py", "ort_report.py", "bench/bridge_check.py"]
)
def test_evidence(filename):
    flags = [] if filename.startswith("bench/") else ["--check"]
    subprocess.run([sys.executable, filename, *flags], cwd=ROOT, check=True)
