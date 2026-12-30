"""Recompute the cost comparisons from the recorded IHTP runs, without executing solvers."""

import argparse
import csv
import hashlib
import io
import json
import random
import re
from math import isfinite
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[1]
FINGERPRINT = "f76bd50d332e05404f64c6aedce18455fb16ab3ac26eed55380cde0ecd28ff35"
BUDGET = 10
BOOTSTRAPS = 5000
BOOT_SEED = 20261230
FRESH = ("weak", "strong")
HISTORY = ("competition", "2026-12-02", "2026-12-28")
METHODS = ("sdu", "fixed", "base", "adaptive")
LABEL = {
    "sdu": "Adapted SDU",
    "fixed": "Fixed mix",
    "base": "Short only",
    "adaptive": "Adaptive",
}
TERMS = (
    "ElectiveUnscheduledPatients",
    "SurgeonTransfer",
    "OpenOperatingTheater",
    "PatientDelay",
    "RoomSkillLevel",
    "RoomAgeMix",
    "ContinuityOfCare",
    "ExcessiveNurseWorkload",
)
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
    "output_sha256",
    "violations",
    *TERMS,
)


def design(date):
    if date in FRESH:
        return [f"f{n:02}" for n in range(1, 13)], (71039, 80387)
    return [f"{p}{n:02}" for p in "im" for n in range(1, 31)], (71039,)


def load():
    data = (ROOT / "evidence" / "runs.csv").read_bytes().replace(b"\r\n", b"\n")
    if hashlib.sha256(data).hexdigest() != FINGERPRINT:
        raise ValueError("The published run ledger has changed")
    reader = csv.DictReader(io.StringIO(data.decode("utf-8")), strict=True)
    if sorted(reader.fieldnames or []) != sorted(FIELDS):
        raise ValueError("Unexpected columns")
    return list(reader)


def index(rows):
    """Require the full design, identical starts per case and no silent exclusions."""
    expected = set()
    for date in FRESH + HISTORY:
        cases, seeds = design(date)
        expected.update((c, date, s, m) for c in cases for s in seeds for m in METHODS)

    runs, instances, starts, scores = {}, {}, {}, {}
    for raw in rows:
        if None in raw or None in raw.values():
            raise ValueError("Incomplete or extra columns")
        r = raw.copy()
        case, date = r["case"], r["date"]
        key = case, date, int(r["seed"]), r["method"]
        if key not in expected or key in runs:
            raise ValueError(f"Unknown or duplicate observation {key}")
        for field in ("instance_sha256", "start_sha256"):
            if not re.fullmatch("[0-9a-f]{64}", r[field]):
                raise ValueError(f"Invalid digest {key}")
        if instances.setdefault(case, r["instance_sha256"]) != r["instance_sha256"]:
            raise ValueError(f"Instance mismatch {key}")
        r["cpu"] = float(r["cpu"])
        r["initial"] = int(r["initial"])
        r["scored_cost"] = int(r["scored_cost"])
        pair = r["start_sha256"], r["initial"]
        if starts.setdefault((case, date), pair) != pair:
            raise ValueError(f"Start mismatch {key}")
        if int(r["seconds"]) != BUDGET or not isfinite(r["cpu"]) or r["cpu"] < 0:
            raise ValueError(f"Invalid CPU record {key}")
        if r["initial"] <= 0 or r["state"] not in {"ok", "failed"}:
            raise ValueError(f"Invalid start or state {key}")
        if r["state"] == "failed":
            if r["scored_cost"] != r["initial"]:
                raise ValueError(f"Failed run must retain its starting score {key}")
        else:
            if not re.fullmatch("[0-9a-f]{64}", r["output_sha256"]):
                raise ValueError(f"Invalid output digest {key}")
            if int(r["violations"]) or not 0 < r["cpu"] <= BUDGET:
                raise ValueError(f"Successful run violates feasibility or timing {key}")
            if not 0 <= r["scored_cost"] <= r["initial"]:
                raise ValueError(f"Invalid incumbent {key}")
            if bool(r["first"]) != (r["scored_cost"] < r["initial"]):
                raise ValueError(f"Missing or spurious improvement time {key}")
            if r["first"] and not 0 <= float(r["first"]) <= r["cpu"]:
                raise ValueError(f"Improvement outside timed run {key}")
            for term in TERMS:
                r[term] = int(r[term])
            if min(r[t] for t in TERMS) < 0 or sum(r[t] for t in TERMS) != r["scored_cost"]:
                raise ValueError(f"Cost breakdown mismatch {key}")
            output = (case, r["output_sha256"])
            if scores.setdefault(output, r["scored_cost"]) != r["scored_cost"]:
                raise ValueError(f"Output score mismatch {key}")
        source = (case, r["start_sha256"])
        if scores.setdefault(source, r["initial"]) != r["initial"]:
            raise ValueError(f"Inconsistent starting score {key}")
        runs[key] = r
    if len(runs) != len(expected):
        raise ValueError("Incomplete trial")
    return runs


def summary(values):
    """Percentile interval, using the original trial's fixed seed and endpoint rule."""
    n = len(values)
    rng = random.Random(BOOT_SEED)
    dist = sorted(sum(rng.choices(values, k=n)) / n for _ in range(BOOTSTRAPS))
    return dict(
        mean=mean(values),
        median=median(values),
        ci95=[dist[int((BOOTSTRAPS - 1) * q)] for q in (0.025, 0.975)],
        wins=sum(x > 0 for x in values),
        ties=values.count(0),
        losses=sum(x < 0 for x in values),
    )


def compare(runs, date):
    cases, seeds = design(date)
    totals = {}
    stats = {}
    for method in METHODS:
        rows = [runs[c, date, s, method] for c in cases for s in seeds]
        totals[method] = sum(r["scored_cost"] for r in rows) / len(seeds)
        if method == "adaptive":
            continue
        ratios = []
        for c in cases:
            ref = [runs[c, date, s, method]["scored_cost"] for s in seeds]
            test = [runs[c, date, s, "adaptive"]["scored_cost"] for s in seeds]
            if all(ref):
                ratios.append(mean(100 * (y - x) / y for x, y in zip(test, ref, strict=True)))
        if not ratios:
            raise ValueError("No nonzero reference cost")
        stats[method] = summary(ratios)
    totals["initial"] = sum(runs[c, date, seeds[0], "sdu"]["initial"] for c in cases)
    return dict(cases=len(cases), seeds=len(seeds), totals=totals, comparisons=stats)


def analyze(runs):
    data = {date: compare(runs, date) for date in FRESH + HISTORY}
    for date in ("strong", *HISTORY[1:]):
        old = data["weak" if date == "strong" else "competition"]["totals"]
        new = data[date]["totals"]
        retained = {k: old[k] - new[k] for k in ("initial", "adaptive", "sdu")}
        retained["interaction"] = retained["adaptive"] - retained["sdu"]
        data[date]["retained"] = retained
    cases, seeds = design("strong")
    term_cost = {}
    for m in ("adaptive", "sdu"):
        group = [runs[c, "strong", s, m] for c in cases for s in seeds]
        if all(r["state"] == "ok" for r in group):
            term_cost[m] = {k: sum(r[k] for r in group) / len(seeds) for k in TERMS}
    cpu = {}
    for m in METHODS:
        rows = [r for key, r in runs.items() if key[3] == m]
        cpu[m] = dict(
            overall=mean(r["cpu"] for r in rows),
            strong=mean(r["cpu"] for r in rows if r["date"] == "strong"),
            maximum=max(r["cpu"] for r in rows),
        )
    return dict(
        n=len(runs),
        failures=sum(r["state"] == "failed" for r in runs.values()),
        results=data,
        strong_terms=term_cost,
        cpu=cpu,
    )


def render(analysis):
    data = analysis["results"]
    primary = data["strong"]["comparisons"]["sdu"]
    total = data["strong"]["totals"]
    diff = total["adaptive"] - total["sdu"]
    n, failures = analysis["n"], analysis["failures"]
    lines = [
        "# Adaptive search on hospital timetables",
        "",
        f"**Adaptive cost {-primary['mean']:.4f}% more than warm-adapted SDU** on average across "
        f"{data['strong']['cases']} fresh synthetic cases with stronger starts. "
        f"Adaptive lost on {primary['losses']} cases after averaging the two seeds. "
        "It failed the adoption rule. The rule required a mean saving of at least 0.10% "
        "over both adapted SDU and the fixed mix, positive medians and lower confidence "
        "limits, and no failed runs.",
        "",
        "## Fresh synthetic cases",
        "",
        "Savings are 100 × (reference cost − adaptive cost) / reference cost. "
        "Positive values favor adaptive. Average paired percentages across seeds, then give "
        "each case one vote. Wins, ties and losses use those case means. "
        f"The 95% intervals resample complete cases {BOOTSTRAPS:,} times with seed {BOOT_SEED}. "
        "Only the first row is the primary comparison.",
        "",
    ]
    for dates in [("strong", "weak"), HISTORY]:
        if dates == HISTORY:
            lines += [
                "## Historical cases",
                "",
                f"These {data['competition']['cases']} development cases have one seed each. "
                "All three snapshots cover the same cases. The synthetic cases are separate.",
                "",
            ]
        lines += [
            "| Start | Reference | Mean | Median | 95% interval for mean | W / T / L |",
            "|---|---|---:|---:|---:|---:|",
        ]
        for date in dates:
            for m, result in data[date]["comparisons"].items():
                lo, hi = result["ci95"]
                lines.append(
                    f"| {date} | {LABEL[m]} | {result['mean']:.5f}% | {result['median']:.5f}% "
                    f"| [{lo:.5f}%, {hi:.5f}%] | {result['wins']} / {result['ties']} / "
                    f"{result['losses']} |"
                )
        lines.append("")
    lines += [
        "## How much of the head start survived?",
        "",
        "The next tables sum case costs after averaging seeds. They give more weight to "
        "high-cost cases than the primary percentage measure. The added gain is the supplied "
        "start cost minus each method’s final cost.",
        "",
        "| Start | Initial | Adapted SDU | Adaptive | SDU added | Adaptive added |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for date, result in data.items():
        a = result["totals"]
        lines.append(
            f"| {date} | {a['initial']:,} | {a['sdu']:,.1f} | {a['adaptive']:,.1f} "
            f"| {a['initial'] - a['sdu']:,.1f} | {a['initial'] - a['adaptive']:,.1f} |"
        )
    lines += [
        "",
        "Inherited is the initial cost difference. Retained is the final cost difference "
        "between runs from the earlier and later starts. A negative value means the later "
        "start finished worse. Interaction is adaptive retained minus SDU retained.",
        "",
        "| Change of start | Inherited | SDU retained | Adaptive retained | Interaction |",
        "|---|---:|---:|---:|---:|",
    ]
    for date in ("strong", *HISTORY[1:]):
        earlier = "weak" if date == "strong" else "competition"
        v = data[date]["retained"]
        lines.append(
            f"| {earlier} → {date} | {v['initial']:,} | {v['sdu']:,.1f} | "
            f"{v['adaptive']:,.1f} | {v['interaction']:+,.1f} |"
        )
    lines += ["", "## Where the strong-start costs differed", ""]
    terms = analysis["strong_terms"]
    if len(terms) == 2 and diff > 0:
        deltas = {t: terms["adaptive"][t] - terms["sdu"][t] for t in TERMS}
        elective = deltas["ElectiveUnscheduledPatients"]
        lines += [
            f"Adaptive incurred **{diff:,.1f} more penalty points**. The unscheduled elective "
            f"term accounts for {elective:,.1f} of those points ({100 * elective / diff:.2f}%). "
            "The cost breakdown does not identify which search decisions caused the gap.",
            "",
            "| Component | Adapted SDU | Adaptive | Adaptive minus SDU |",
            "|---|---:|---:|---:|",
        ]
        for t, delta in deltas.items():
            name = re.sub(r"(?<!^)([A-Z])", r" \1", t).capitalize()
            lines.append(
                f"| {name} | {terms['sdu'][t]:,.1f} | {terms['adaptive'][t]:,.1f} | {delta:+,.1f} |"
            )
    else:
        lines.append("The component breakdown requires complete runs and a positive excess cost.")
    lines += [
        "",
        "## Compute and checks",
        "",
        f"Each method had a cap of {BUDGET} CPU seconds on one logical core. Actual CPU "
        "consumption differed. Startup, child processes and shutdown count toward the cap. "
        "Start generation and external scoring are excluded.",
        "",
        "| Method | Strong start mean (s) | All runs mean (s) | Maximum (s) |",
        "|---|---:|---:|---:|",
    ]
    for m, cpu in analysis["cpu"].items():
        lines.append(
            f"| {LABEL[m]} | {cpu['strong']:.4f} | {cpu['overall']:.4f} | {cpu['maximum']:.6f} |"
        )
    lines += [
        "",
        f"The [ledger](evidence/runs.csv) contains {n} runs with {failures} failures. "
        "A failed run retains the supplied starting cost. "
        + (
            "All runs therefore enter both the full and complete-case analyses. "
            if not failures
            else ""
        )
        + "The replay checks the file hash, design, matching inputs, CPU limits, reported "
        "violations and eight cost components. It does not rerun search or independently "
        "validate the schedules.",
        "",
    ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Compare the report with a fresh replay")
    mode.add_argument("--json", action="store_true", help="Print all computed statistics as JSON")
    args = parser.parse_args()
    analysis = analyze(index(load()))
    if args.json:
        print(json.dumps(analysis, indent=2, allow_nan=False))
        return
    report = render(analysis)
    if args.check and report != (ROOT / "report.md").read_text(encoding="utf-8"):
        parser.error("The generated report differs from report.md")
    print(report, end="")


if __name__ == "__main__":
    main()
