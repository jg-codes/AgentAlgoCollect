"""Check the read-only interface and the links it returns."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args):
    return subprocess.run(
        [sys.executable, str(ROOT / "tools" / "registry.py"), *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )


def test_discovery_has_no_write_side_effects():
    readme = ROOT / "README.md"
    before = readme.read_bytes()
    result = run("--json")
    assert result.returncode == 0, result.stderr
    obj = json.loads(result.stdout)
    assert obj["schema_version"] == 1
    assert len(obj["entries"]) == len(list(ROOT.glob("entries/*/*/entry.yaml")))
    for name in ("problems", "benchmarks", "entries"):
        assert all((ROOT / x["path"]).exists() for x in obj[name])
    problems = {p["id"] for p in obj["problems"]}
    for e in obj["entries"]:
        assert e["problem"] in problems
        assert (ROOT / e["path"] / "entry.yaml").is_file()
        if e["status"] == "proposed":
            assert e["flagship"] is None
            assert e["plan"]["refuted_if"]
        else:
            assert e["flagship"]["evidence"]
    assert before == readme.read_bytes()


def test_filters_are_explicit():
    data = json.loads(run("--json", "--domain", "sat-pb", "--status", "proposed").stdout)
    assert all(e["status"] == "proposed" for e in data["entries"])
    assert all(e["id"].startswith("sat-pb/") for e in data["entries"])
    assert json.loads(run("--json", "--domain", "absent").stdout)["entries"] == []
    assert run("--status", "negative").returncode == 2
    assert run("--check", "--json").returncode == 2
