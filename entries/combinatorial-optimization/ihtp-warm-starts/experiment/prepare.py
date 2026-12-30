"""Populate a local, ignored workspace with verified inputs and Linux executables."""

import json
import shutil
import subprocess as sp
import sys
import urllib.request
from hashlib import sha256
from pathlib import Path

from audit import digest

SOURCE = Path(__file__).resolve().parent
PINS = json.loads((SOURCE / "pins.json").read_text())
RAW = "https://raw.githubusercontent.com/"


def obtain(path, suffix, expected):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(RAW + suffix, timeout=60) as response:
            data = response.read(4_000_000)

        if sha256(data).hexdigest() != expected:
            raise ValueError(f"Unexpected download for {path}")
        path.write_bytes(data)
    if path.is_symlink() or digest(path) != expected:
        raise ValueError(f"Unexpected input at {path}")


def prepare():
    base = Path("sdu/upstream")
    for name, checksum in PINS["files"].items():
        obtain(base / name, f"{PINS['repository']}/{PINS['revision']}/{name}", checksum)
    allowed = {base / name for name in PINS["files"]}
    if any(p not in allowed for p in (base / "src").iterdir()):
        raise ValueError("Unexpected upstream source files")
    obtain(
        Path("boardsrc/IHTP_Validator.cc"),
        "ihtc2024/ihtc2024.github.io/"
        + PINS["validator_revision"]
        + "/assets/files/IHTP_Validator.cc",
        PINS["validator_sha256"],
    )
    obtain(
        Path("boardsrc/json.hpp"),
        "nlohmann/json/" + PINS["header_version"] + "/single_include/nlohmann/json.hpp",
        PINS["header_sha256"],
    )
    Path("ours/core").mkdir(exist_ok=True, parents=True)
    for name in ("run.py", "plans.py"):
        shutil.copyfile(SOURCE / "ours" / name, Path("ours") / name)
    shutil.copyfile(SOURCE / "audit.py", Path("ours/core/audit.py"))
    shutil.copyfile(SOURCE / "sdu/warm.cpp", Path("sdu/warm.cpp"))
    sp.run([sys.executable, "-B", SOURCE / "sdu/generate.py"], cwd="sdu", check=True)
    expected = "b1e2181beec22d1cce9a1b0d427b35aa657ca753455f7579501ea3424e6941b5"
    if digest("sdu/.build/changes.diff") != expected:
        raise ValueError("Generated SDU adaptation differs from the original study")
    commands = [
        ["-std=c++17", "-Iboardsrc", "boardsrc/IHTP_Validator.cc", "-o", "boardsrc/validator"],
        ["-std=c++17", "-Iboardsrc", SOURCE / "ours/calendar/strict.cpp", "-o", "ours/seat"],
        ["-std=c++20", "-Isdu", "-Isdu/upstream/src", "sdu/.build/unity.cpp", "-o", "sdu/sdu-run"],
    ]
    for cmd in commands:
        print("Building", cmd[-1], flush=True)
        sp.run(["g++", "-O2", *cmd], check=True)
    return {str(cmd[-1]): digest(cmd[-1]) for cmd in commands}
