"""Reproduce the 12-case synthetic IHTP comparison on Linux."""

import argparse
import csv
import fcntl
import os
import subprocess as sp
import sys
import time
from pathlib import Path
from statistics import mean

import prepare
import trial
from audit import digest, read

WORK = trial.SOURCE / ".work"
FIELDS = (
    "case",
    "date",
    "seed",
    "method",
    "seconds",
    "initial",
    "scored_cost",
    "cpu",
    "first",
    "state",
    "instance_sha256",
    "start_sha256",
)
TERMS = (
    "ContinuityOfCare",
    "ElectiveUnscheduledPatients",
    "ExcessiveNurseWorkload",
    "OpenOperatingTheater",
    "PatientDelay",
    "RoomAgeMix",
    "RoomSkillLevel",
    "SurgeonTransfer",
)


def write(path, rows):
    with path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def verify(evidence, tasks):
    """Match the generated starts to the input columns without rerunning the searches."""
    files = trial.datasets()
    with evidence.open(encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["case"].startswith("f")]
    if len(rows) != 192:
        raise ValueError(f"Expected 192 synthetic rows, found {len(rows)}")
    hashes = {}
    for (case, date), (ip, fp, *_) in files.items():
        a = read(ip)
        s = trial.clean(a, read(fp))
        path = fp.with_suffix(".normalized.json")
        trial.save(path, s)
        cost = sum(trial.grade(a, s)[0].values())
        hashes[case, date] = (digest(ip), digest(path), str(cost))
    for position, (t, r) in enumerate(zip(tasks, rows, strict=True), start=1):
        inputs = (r["instance_sha256"], r["start_sha256"], r["initial"])
        if (
            any(str(value) != r[k] for k, value in t.items())
            or inputs != hashes[t["case"], t["date"]]
        ):
            raise ValueError(f"Different input or order at synthetic row {position}")
    print("Matched 12 instances, 24 starts and 192 ordered assignments. No final scores tested.")


def binaries(force):
    """Rebuild after a source change. Reuse an intact, locally prepared build."""
    receipt = Path("build.json")
    files = [*trial.SOURCE.glob("*.py"), trial.SOURCE / "pins.json"]
    for folder in ("sdu", "ours"):
        files.extend(
            p for p in (trial.SOURCE / folder).rglob("*") if p.suffix in (".py", ".hpp", ".cpp")
        )
    inputs = {str(p.relative_to(trial.SOURCE)): digest(p) for p in files}
    existing = read(receipt) if receipt.is_file() else {}
    artifacts = existing.get("outputs", {})
    if (
        force
        or inputs != existing.get("inputs")
        or not artifacts
        or any(not Path(p).is_file() or digest(p) != h for p, h in artifacts.items())
    ):
        results = prepare.prepare()
        for filename in ("ours/run.py", "ours/core/audit.py", "ours/plans.py"):
            results[filename] = digest(filename)
        existing = dict(
            inputs=inputs,
            outputs=results,
            compiler=sp.check_output(["g++", "-dumpfullversion"], text=True).strip(),
        )
        trial.save(receipt, existing)
    return existing


def plan(tasks, starts, mode):
    pairs = []
    for t in tasks:
        if t["date"] != "weak":
            continue
        case = t["case"]
        a, b = (starts[case, level] for level in ("weak", "strong"))
        pairs.append(
            dict(
                study="ihtp-synthetic-" + mode,
                instance=case,
                snapshot="staffing-pass",
                seed=t["seed"],
                budget=f"{t['seconds']} CPU s",
                direction="min",
                method=t["method"],
                baseline_id=a["sha256"],
                start_id=b["sha256"],
                baseline_credit=a["credit"],
                credit=b["credit"],
                baseline_source="shifted.py",
                source="trial.py#one_pass",
                baseline=a["cost"],
                warm_start=b["cost"],
            )
        )
    return pairs


def flatten(record):
    checked = record.get("validation", {})
    row = {k: record.get(k) for k in FIELDS}
    row.update(output_sha256=checked.get("sha256"), violations=checked.get("violations"))
    row.update({name: checked.get("terms", {}).get(name) for name in TERMS})
    return row


def paired_result(costs):
    """Average each seed-level relative difference within a case, then across cases."""
    keys = sorted({(k, seed) for k, seed, _, _ in costs})
    by_case = {}
    for case, seed in keys:
        reference = costs[case, seed, "sdu", "strong"]
        candidate = costs[case, seed, "adaptive", "strong"]
        if reference <= 0:
            raise ValueError("Nonpositive SDU denominator")
        by_case.setdefault(case, []).append(100 * (reference - candidate) / reference)
    results = {k: mean(values) for k, values in by_case.items()}
    return dict(
        case_pct=results,
        mean_pct=mean(results.values()),
        wins=sum(v > 0 for v in results.values()),
        ties=sum(v == 0 for v in results.values()),
        losses=sum(v < 0 for v in results.values()),
    )


def experiment(mode, tasks):
    out = Path(mode)
    if out.exists():
        raise FileExistsError(f"Preserve or move {WORK / out} before a new replay")
    started = time.monotonic()
    build = binaries(mode == "build")
    out.mkdir()
    trial.save(out / "build.json", dict(build, python=sys.version, mode=mode))
    starts = trial.preflight(out)
    print("Checked all 24 starts against both scorers.", flush=True)
    if mode == "build":
        return
    if mode == "smoke":
        tasks = [
            dict(t, seconds=2) for t in tasks if t["case"] == "f01" and t["seed"] == trial.SEEDS[0]
        ]
        assert len(tasks) == 8
    trial.save(out / "order.json", tasks)
    pairs = plan(tasks, starts, mode)
    write(out / "plan.csv", pairs)
    strikes = dict.fromkeys(trial.ARMS, 0)
    costs = {}
    rows = []
    for i, t in enumerate(tasks):
        if time.monotonic() - started > 10740:
            raise TimeoutError("Overall wall limit reached. Retain the intermediate files.")
        k, d, m = t["case"], t["date"], t["method"]
        rec = trial.cell(t, starts[k, d], out / f"{i:04d}")
        costs[k, t["seed"], m, d] = rec["scored_cost"]
        rows.append(flatten(rec))
        strikes[m] = 0 if rec["state"] == "ok" else strikes[m] + 1
        print(i + 1, len(tasks), k, d, m, rec["state"], rec["scored_cost"], flush=True)
        if strikes[m] >= 3:
            raise RuntimeError(f"Three successive failures for {m}. See local logs.")
    write(out / "control-runs.csv", rows)
    for r in pairs:
        key = r["instance"], r["seed"], r["method"]
        r.update(baseline_finish=costs[(*key, "weak")], warm_finish=costs[(*key, "strong")])
    write(out / "paired.csv", pairs)
    failures = sum(r["state"] != "ok" for r in rows)
    metric = paired_result(costs)
    trial.save(out / "primary.json", dict(mode=mode, failures=failures, **metric))
    print(mode, "adaptive saving on stronger starts vs SDU (%):", metric["mean_pct"])
    print("Recorded", len(rows), "runs with", failures, "failures in", Path(".work") / out)
    if failures:
        raise SystemExit(1)


def main():
    if not __debug__:
        raise SystemExit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("verify", "build", "smoke", "full"))
    parser.add_argument("--evidence", type=Path, help="Raw control-runs CSV for offline verify")
    args = parser.parse_args()
    if (args.mode == "verify") != (args.evidence is not None):
        parser.error("Use --evidence only and always with verify")
    evidence = args.evidence.resolve() if args.evidence else None
    os.umask(0o077)
    WORK.mkdir(exist_ok=True)
    os.chdir(WORK)
    with Path("lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        tasks = trial.design()
        assert len(tasks) == 192
        if evidence:
            verify(evidence, tasks)
            return
        os.sched_setaffinity(0, {max(os.sched_getaffinity(0))})
        experiment(args.mode, tasks)


if __name__ == "__main__":
    main()
