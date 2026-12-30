"""Verify the published comparison and starting schedules or export matched pairs offline."""

import argparse
import csv
import hashlib
import io
import re
import subprocess
import sys

import score

ROOT = score.ROOT
CREDITS = "7c369c874ba6db237c754dadffb7ce084bf192c6168c17e3ae9b9f385415f86b"


def credits():
    raw = (ROOT / "evidence" / "input-credits.csv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(raw).hexdigest() != CREDITS:
        raise ValueError("The published input credits have changed")
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8")), strict=True))


def pairs(runs, origins):
    """Match both later snapshots to the competition start and strong to weak."""
    history = {}
    for r in origins:
        key = r["case"], r["date"]
        if key in history or not r["credit"].strip() or not r["source"].startswith("https://"):
            raise ValueError(f"Duplicate or incomplete source {key}")
        if not re.fullmatch("[0-9a-f]{64}", r["source_sha256"]):
            raise ValueError(f"Invalid source digest {key}")
        history[key] = r
    expected = {(c, d) for c, d, _, _ in runs if d in score.HISTORY}
    if set(history) != expected:
        raise ValueError("Credits must cover each historical input exactly once")
    for (case, date, _, _), run in runs.items():
        if date in score.HISTORY:
            r = history[case, date]
            if r["start_sha256"] != run["start_sha256"] or int(r["initial"]) != run["initial"]:
                raise ValueError(f"Normalized start or score differs for {case} {date}")

    result = []
    for (case, date, seed, method), new in sorted(runs.items()):
        if date in ("competition", "weak"):
            continue
        synthetic = date == "strong"
        first = "weak" if synthetic else "competition"
        old = runs[case, first, seed, method]
        if synthetic:
            prior = ("Generated", "experiment/shifted.py")
            current = ("One constructive staffing pass", "experiment/trial.py#one_pass")
        else:
            a, b = history[case, first], history[case, date]
            prior, current = (a["credit"], a["source"]), (b["credit"], b["source"])
        result.append(
            dict(
                study="ihtp-synthetic" if synthetic else "ihtp-historical",
                instance=case,
                snapshot="staffing-pass" if synthetic else date,
                seed=seed,
                budget=f"{new['seconds']} CPU s",
                direction="min",
                method=method,
                baseline_id=old["start_sha256"],
                start_id=new["start_sha256"],
                baseline_credit=prior[0],
                credit=current[0],
                baseline_source=prior[1],
                source=current[1],
                baseline=old["initial"],
                warm_start=new["initial"],
                baseline_finish=old["scored_cost"],
                warm_finish=new["scored_cost"],
            )
        )
    return result


def checked(*args):
    return subprocess.run(
        [sys.executable, "-B", *args], cwd=ROOT, check=True, stdout=subprocess.PIPE
    ).stdout.decode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", action="store_true", help="Write verified pair CSV to stdout")
    args = parser.parse_args()
    report = checked("bench/score.py", "--check")
    checked("bench/selected.py", "--check")
    rows = pairs(score.index(score.load()), credits())
    message = checked("experiment/replay.py", "verify", "--evidence", "evidence/runs.csv")
    print(message.rstrip(), file=sys.stderr)
    print(f"Verified the report and matched {len(rows)} pairs.", file=sys.stderr)
    if args.pairs:
        writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
