"""Generate ORTOOLS.md or audit a fresh CSV without executing the solvers."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import geometric_mean, median

import scale_report as base

CSV = base.ROOT / "evidence/ortools/ortools.csv"
MD = base.ROOT / "ORTOOLS.md"
ARMS = ("bucket", "uncapped", "ortools", "adaptive")
URL = "https://developers.google.com/optimization/flow/maxflow"
REV = "https://github.com/google/or-tools/releases/tag/v9.15"


def inputs():
    _, original = base.expected_inputs()
    networks = json.loads((base.BENCH / "networks.json").read_text())
    out = {}
    for case, values in original.items():
        edges = networks[case.split("/")[0]]["edges"]
        degree = Counter(v for e in edges for v in e)
        hubs = sorted(degree, key=lambda v: (-degree[v], v))[:2]
        out[case + "/far"] = values
        out[case + "/hubs"] = (*values[:2], *hubs)
    return out


def audit(path):
    expected = inputs()
    data = defaultdict(lambda: defaultdict(dict))
    shapes, reference = {}, {}
    with path.open(newline="") as stream:
        for r in csv.DictReader(stream):
            c, a, i = r["case"], r["method"], int(r["round"])
            shape = tuple(int(r[k]) for k in ("n", "m", "s", "t", "reduced_n", "reduced_m"))
            base.require(shape == shapes.setdefault(c, shape), f"inconsistent shape {c}")
            base.require(shape[:4] == expected.get(c), f"topology or terminals mismatch {c}")
            base.require(i not in data[c][a], f"duplicate {c} {a} {i}")
            status = r["status"]
            base.require(status in ("ok", "timeout", "limit"), f"unknown status {status}")
            if status == "ok":
                ns = int(r["ns"])
                base.require(ns > 0, "missing or nonpositive time")
                pmf = base.distribution(r["pmf"])
                base.require(reference.setdefault(c, pmf) == pmf, f"distribution mismatch {c}")
            else:
                base.require(not r["ns"] and not r["pmf"], "censored row has duration or PMF")
                ns = None
            data[c][a][i] = status, ns
    base.require(set(data) == set(expected), "missing or unexpected case")
    for c, arms in data.items():
        base.require(set(arms) == set(ARMS), f"missing or unexpected method {c}")
        for a, trials in arms.items():
            base.require(set(trials) == set(range(1, base.ROUNDS + 1)), f"bad rounds {c} {a}")
    _, _, prior = base.audit(base.ARCHIVE)
    for c in reference:
        if c.endswith("/far") and c[:-4] in prior:
            base.require(reference[c] == prior[c[:-4]], f"difference from earlier study {c}")
    return data, shapes, reference


def family(arms):
    success = {a for a in ARMS if any(s == "ok" for s, _ in arms[a].values())}
    groups = {"bucket" if a == "uncapped" else a for a in success}
    if not groups:
        return "none"
    if len(groups) > 1:
        return "match"
    return next(iter(groups)) + " only"


def pair(data, a, b):
    common = [runs for runs in data.values() if base.completed(runs[a]) and base.completed(runs[b])]
    ratios = [median(r[b][i][1] / r[a][i][1] for i in r[a]) for r in common]
    return (
        len(ratios),
        sum(x > 1 for x in ratios),
        sum(x < 1 for x in ratios),
        sum(x == 1 for x in ratios),
        geometric_mean(ratios) if ratios else None,
        median(ratios) if ratios else None,
    )


def results(data, shapes):
    groups = Counter(family(arms) for arms in data.values())
    lead = min(ARMS, key=lambda a: base.counts(data, data, a)[2])
    coverage = ", ".join(f"{a} {base.counts(data, data, a)[0]}/{len(data)}" for a in ARMS)
    out = [
        f"**{lead}** had the lowest PAR-2 in this experiment. Cases completed by method"
        f" were {coverage}.",
        "",
        f"Different solver families returned matching exact distributions on "
        f"{groups['match']} cases. Only one family returned an answer on "
        f"{sum(x for k, x in groups.items() if k.endswith(' only'))} cases. "
        f"No method finished on {groups['none']} cases.",
        "",
        "| Method | Cases completed | Calls completed | Timeouts | Limits | PAR-2 ms |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for a in ARMS:
        solved, n, par = base.counts(data, data, a)
        out.append(
            f"| {a} | {solved}/{len(data)} | {n['ok']}/{sum(n.values())} | "
            f"{n['timeout']} | {n['limit']} | {par:.3f} |"
        )
    out.extend(
        [
            "",
            "### Pairwise comparisons",
            "",
            "Only cases where both methods completed every round qualify. For each case, "
            "take the median of B’s elapsed time divided by A’s in matching rounds. "
            "A ratio above unity favors A. Each case then carries equal weight. "
            "The compared subsets differ, so a ratio can favor a method with lower coverage.",
            "",
            "| A | B | Shared cases | A wins | B wins | Ties | Geometric mean | Median |",
            "|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for a, b in combinations(ARMS, 2):
        n, w, losses, t, g, m = pair(data, a, b)
        ratios = f"{g:.3f}× | {m:.3f}×" if n else "— | —"
        out.append(f"| {a} | {b} | {n} | {w} | {losses} | {t} | {ratios} |")
    shared = {
        case: runs
        for case, runs in data.items()
        if base.completed(runs["bucket"]) and base.completed(runs["ortools"])
    }
    names = sorted({case.split("/")[0] for case in shared})
    if len(names) >= 2:
        sensitivity = [
            pair(
                {c: r for c, r in shared.items() if not c.startswith(name + "/")},
                "bucket",
                "ortools",
            )[4]
            for name in names
        ]
        out.extend(
            [
                "",
                f"**Exploratory sensitivity.** The bucket versus OR-Tools ratio draws on "
                f"{len(names)} distinct topologies ({', '.join(names)}). Removing each of "
                f"these topologies in turn gives geometric means from {min(sensitivity):.3f}× "
                f"to {max(sensitivity):.3f}×. This range describes sensitivity to the sample. "
                "It has no confidence level and omits cases either method failed to solve.",
            ]
        )
    out.extend(
        [
            "",
            "### Median milliseconds by case",
            "",
            "A timed-out round is T, a resource limit L and a successful round S. "
            "Only complete sets show a median. The output column groups both bucket "
            "variants into one family. A match can involve shared preprocessing.",
            "",
            "| Scenario | Terminals | Reduced edges | bucket | uncapped | ortools | "
            "adaptive | Output |",
            "|---|---:|---:|---:|---:|---:|---:|---|",
        ]
    )
    for c, arms in data.items():
        _, _, s, t, _, rm = shapes[c]
        times = " | ".join(base.elapsed(arms[a]) for a in ARMS)
        out.append(f"| {c} | {s}→{t} | {rm} | {times} | {family(arms)} |")
    return "\n".join(out)


def report(body):
    stamp = json.loads(CSV.with_name("stamp.json").read_text())
    version = (base.BENCH / "ortools.txt").read_text().split("ortools==")[1].split()[0]
    nx = (base.BENCH / "requirements.txt").read_text().split("networkx==")[1].split()[0]
    return f"""# Same-output comparison with an OR-Tools flow kernel

## Measured results

{body}

## What was compared

All methods must compute the entire distribution of maximum flow across random edge
capacities. A single call to [Google OR-Tools SimpleMaxFlow]({URL}) computes a
deterministic flow. Here the **ortools** arm runs our own state-space decomposition
around that kernel, with antiparallel directed arcs and integer probability weights.
Results include the Python wrapper and give no standalone ranking of flow libraries.

**Bucket** minimizes random cut tables using variable elimination. It caps partial
costs at the smaller of the two maximum incident terminal capacities. **Uncapped**
uses exactly the same implementation with a vacuous bound, the sum of all maximum
edge capacities. This isolates the effect of saturation within that implementation.
A result from both variants alone does not count as independent agreement.

**Adaptive** is the initial pilot algorithm, timed again here under the same protocol.
It can restart with the mincost implementation after a guard trips. The driver
does not log the chosen backend. All arms include conditional trimming and
series/parallel reduction. For further context see the [first follow-up](SCALE.md).

## Scope and reproducibility

The [runner](bench/compare_ortools.py) uses the [same public graphs](bench/SOURCES.md)
and synthetic edge laws as the first follow-up. Suffix /2 denotes binary capacities
and /3 ternary. Far pairs start at the first node and end at a most distant node.
Hubs are the highest-degree pair. Both rules break ties by smallest node ID.
Scenarios share topologies and synthetic parameters. They do not form independent
samples of infrastructure reliability.

Each case has {base.ROUNDS} randomized method-order rounds. Each call gets one
logical CPU, a fresh process, a {base.LIMIT:g} s timer and a 512 MiB address-space cap.
The timed region covers preprocessing and solving and excludes process startup
and result checking. Each failed call contributes {base.PENALTY / 1e6:g} ms to PAR-2,
the average penalized time across calls. A case requires all rounds to finish.
No ratio uses a timeout as an observed duration.

[Runner stamp](evidence/ortools/stamp.json) reports {stamp["cpu"]}, {stamp["os"]},
{stamp["cores"]} CPUs visible, {stamp["memory_gb"]} GiB rounded memory, and Python
{stamp["python"]}. NetworkX {nx} and [OR-Tools {version}]({REV}) are pinned in
the benchmark requirements. Neither external reproduction nor complete baseline
coverage has been established. [Xu et al.]({base.XU}) were not evaluated.

## Machine-checked evidence

Run `python ort_report.py --check` to validate the [CSV](evidence/ortools/ortools.csv)
and regenerate the comparison in memory. The checker verifies input dimensions,
terminals, complete rounds, normalized rational probabilities and equality of
successful outputs. It also checks overlapping far-pair answers against the
previous study. A solo result can still be wrong. Use `python ort_report.py --write`
to rebuild this page or `python ort_report.py --csv PATH` to compare a fresh run
against the archive without changing the report.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    opts = parser.add_mutually_exclusive_group()
    opts.add_argument("--csv", type=Path)
    opts.add_argument("--write", action="store_true")
    opts.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data, shapes, ref = audit(args.csv or CSV)
    body = results(data, shapes)
    if args.csv:
        if CSV.exists():
            _, old, prior = audit(CSV)
            base.require(old == shapes, "different inputs")
            shared = ref.keys() & prior.keys()
            for c in shared:
                base.require(ref[c] == prior[c], f"replay mismatch on {c}")
            print("Matching distributions:", len(shared))
        print(body)
        return
    page = report(body)
    if args.write:
        MD.write_text(page)
    else:
        base.require(MD.read_text() == page, "ORTOOLS.md differs from archived data")
    print(body.split("### Median milliseconds")[0])


if __name__ == "__main__":
    main()
