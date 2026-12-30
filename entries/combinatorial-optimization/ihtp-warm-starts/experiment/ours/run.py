"""IHTP single-worker allocation experiment. Python 3.10+ on Linux."""

import argparse
import json
import math
import os
import resource
import signal
import subprocess
import tempfile
import time
from pathlib import Path

from core import audit
from plans import options

HERE = Path(__file__).resolve().parent
SLOTS = 5
METHODS = ("adaptive", "fixed", "base")
CONFIG = dict(cap=144, rounds=3, nodes=56, fan=4, moves=5, displace=2, budget=680)


def cpu():
    # Absolute process CPU, including interpreter setup. Every child has
    # already been waited for at each measurement between solver calls.
    c = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + c.ru_utime + c.ru_stime


def atomic(path, data):
    tmp = path.with_name(path.name + ".next")
    tmp.write_bytes(data)
    tmp.replace(path)


def wire(obj):
    return (json.dumps(obj, separators=(",", ":"), sort_keys=True) + "\n").encode()


def family(method, index, slots):
    if method == "base":
        return "base"
    if index < 2 or method == "fixed":
        return ("base", "three")[index % 2]
    # Pilots are independent restarts from the same input. A tie favors base.
    return "three" if slots[1]["cost"] < slots[0]["cost"] else "base"


class EnumerationCutoff(Exception):
    pass


def interrupt(*_):
    raise EnumerationCutoff


def study(args):
    out = args.result
    sidecar = out.with_name(out.name + ".meta.json")
    if out.exists() or sidecar.exists():
        raise FileExistsError("Use a new result path for each cell")
    out.parent.mkdir(parents=True, exist_ok=True)
    instance = audit.read(args.instance)
    grade_tick = cpu()
    start = audit.read(args.start)
    initial = sum(audit.grade(instance, start)[0].values())
    # Leave room to parse and verify a winner. CPU speed varies across
    # hosts and so does the roster size. The same rule applies to all arms.
    final_check = 1.4 * (cpu() - grade_tick) + 0.008
    atomic(out, args.start.read_bytes())
    summary = dict(
        method=args.method,
        seed=args.seed,
        seconds=args.seconds,
        start_sha256=audit.digest(args.start),
        instance_sha256=audit.digest(args.instance),
        before=initial,
        after=initial,
        slots=[],
        checkpoints=[],
        first_improvement_cpu=None,
        status="running",
    )

    def snapshot():
        summary["sha256"] = audit.digest(out)
        summary["cpu"] = cpu()
        atomic(sidecar, wire(summary))

    snapshot()
    signal.signal(signal.SIGPROF, interrupt)
    deadline = 0.97 * args.seconds
    t0 = cpu()
    share = max(0.0, deadline - t0) / SLOTS
    summary["slice_seconds"] = share
    try:
        with tempfile.TemporaryDirectory(prefix="seat-", dir=out.parent) as scratch:
            folder = Path(scratch)
            conf = folder / "conf.json"
            for j in range(SLOTS):
                arm = family(args.method, j, summary["slots"])
                tick = cpu()
                cutoff = min(tick + share, t0 + (j + 1) * share)
                slot = dict(
                    arm=arm,
                    cost=initial,
                    tested=0,
                    batches=0,
                    proposed=0,
                    improvements=[],
                    stopped="budget",
                    first_seed=None,
                )
                summary["slots"].append(slot)
                incumbent = args.start
                current = start
                # Advance on improvements within each restart only. Retain
                # every global best, including the unmodified starting file.
                reserve = final_check + min(0.040, 0.02 * share)
                while cutoff - cpu() > reserve + 0.012:
                    attempt = slot["batches"]
                    seed = (args.seed + 1009 * j + 104729 * attempt) % 2**31
                    if attempt == 0:
                        slot["first_seed"] = seed
                    slot["batches"] += 1
                    target = folder / f"{j}-{attempt}.json"
                    try:
                        signal.setitimer(signal.ITIMER_PROF, max(0.001, cutoff - cpu() - reserve))
                        opts = options(instance, current, arm, seed=seed, **CONFIG)
                    except EnumerationCutoff:
                        slot["stopped"] = "proposal_cutoff"
                        break
                    finally:
                        signal.setitimer(signal.ITIMER_PROF, 0)
                    if not opts["plans"]:
                        slot["stopped"] = "no_proposals"
                        break
                    slot["proposed"] += len(opts["plans"])
                    opts["cpu"] = cutoff - cpu() - reserve
                    if opts["cpu"] < 0.005:
                        break
                    conf.write_bytes(wire(opts))
                    p = subprocess.run(
                        [HERE / "seat", args.instance, incumbent, conf, target],
                        capture_output=True,
                        timeout=max(15.0, args.seconds * 4),
                    )
                    if p.returncode != 0 or p.stderr:
                        raise RuntimeError(f"seat exited {p.returncode}: {p.stderr[:500]!r}")
                    *events, stats = p.stdout.splitlines()
                    info = json.loads(stats)
                    assert len(events) == info["tested"] <= len(opts["plans"])
                    assert info["before"] == slot["cost"] >= info["after"]
                    slot["tested"] += info["tested"]
                    assert target.exists() == (info["before"] > info["after"])
                    if target.exists():
                        candidate = audit.read(target)
                        cost = sum(audit.grade(instance, candidate)[0].values())
                        assert cost == info["after"]
                        # The next slice absorbs small process-exit or score
                        # verification overruns. Never use a late result.
                        if cpu() > deadline:
                            slot["stopped"] = "late_candidate"
                            break
                        incumbent, current, slot["cost"] = target, candidate, cost
                        record = dict(
                            cost=cost,
                            seed=seed,
                            cpu=cpu(),
                            slot=j,
                            arm=arm,
                            sha256=audit.digest(target),
                        )
                        slot["improvements"].append(record)
                        if cost < summary["after"]:
                            atomic(out, target.read_bytes())
                            summary["after"] = cost
                            summary["checkpoints"].append(record)
                            if summary["first_improvement_cpu"] is None:
                                summary["first_improvement_cpu"] = record["cpu"]
                            snapshot()
                    if info["tested"] < len(opts["plans"]):
                        slot["stopped"] = "solver_cutoff"
                        break
                slot["cpu"] = cpu() - tick
                snapshot()
        summary["status"] = "complete"
    except Exception as exc:
        summary.update(status="failed", error=repr(exc))
        snapshot()
        raise
    if cpu() > args.seconds:
        atomic(out, args.start.read_bytes())
        summary.update(status="overrun", after=initial)
    snapshot()
    print(wire(summary).decode(), end="")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("instance", "start", "result"):
        parser.add_argument(name, type=Path)
    parser.add_argument("seed", type=int)
    parser.add_argument("seconds", type=float)
    parser.add_argument("method", choices=METHODS)
    args = parser.parse_args()
    if not math.isfinite(args.seconds) or args.seconds <= 0:
        parser.error("Provide a positive CPU budget")
    study(args)
