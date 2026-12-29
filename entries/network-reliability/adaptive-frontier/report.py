"""Recompute the archived pilot. --pilot PATH audits a separate replay without writing."""

import argparse
import csv
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path
from statistics import geometric_mean, median

ROOT = Path(__file__).resolve().parent
PILOT = ROOT / "evidence/pilot"
REV = "c52cc752651af696bd5d7baaddedefaad85fff61"
UPSTREAM = f"https://github.com/jg-codes/msreliability/tree/{REV}"
PAPER = "https://arxiv.org/abs/2107.13665"
BUCKET = "https://arxiv.org/abs/1302.3572"
PRIOR = "https://arxiv.org/abs/1712.09692"
ARMS = ["frontier", "max", "mincost", "trim-frontier", "trim-max", "trim-mincost", "adaptive"]
FAMILIES = ("pendant", "cycle", "wheel", "ladder")
DEV = ["dev/" + c for c in ("Yeh-bridge", "series", "ladder3", "K4", "pendant-K5")]
EXTRA = [f"extra/{family}{j}" for j in range(3) for family in FAMILIES]
RAW = "evidence/pilot/pairs.csv"


def require(cond, message):
    if not cond:
        raise ValueError(message)


def ratio(data, case, ref, arm):
    return median(z[ref] / z[arm] for z in data[case].values())


def score(data, group, ref, arm):
    return geometric_mean(ratio(data, case, ref, arm) for case in group)


def total(data, group, arm):
    return sum(z[arm] for case in group for z in data[case].values()) / 1e6


def read(folder):
    meta = json.loads((folder / "summary.json").read_text())
    frozen = json.loads((folder / "frozen.json").read_text())
    require(meta["arms"] == ARMS and meta["time_unit"] == "ns", "wrong methods or units")
    require(meta["repeats"] == 5, "unexpected pilot repeat count")
    if folder.resolve() != PILOT.resolve():
        digest = hashlib.sha256((ROOT / "bench/hunt.py").read_bytes()).hexdigest()
        require(meta["source_sha256"] == digest, "wrong replay harness")
        require(
            meta["seed"] == json.loads((PILOT / "summary.json").read_text())["seed"],
            "different replay seed",
        )
    data = defaultdict(lambda: defaultdict(dict))
    with (folder / "pairs.csv").open(newline="") as fp:
        for row in csv.DictReader(fp):
            z = data[row["case"]][int(row["round"])]
            arm = row["recipe"]
            require(
                row["exact"] == "1" and int(row["ns"]) > 0 and arm not in z,
                "mismatch, nonpositive time or repeated arm",
            )
            z[arm] = int(row["ns"])
    require(list(data) == DEV + EXTRA, "incomplete or reordered cases")
    for case, runs in data.items():
        require(set(runs) == set(range(1, meta["repeats"] + 1)), case)
        require(all(set(z) == set(ARMS) for z in runs.values()), case)
    for split, group in (("dev", DEV), ("extra", EXTRA)):
        for arm in ARMS:
            value = score(data, group, "mincost", arm)
            expected = meta[split + "_speed_vs_mincost"][arm]
            require(math.isclose(value, expected, rel_tol=1e-12), f"score {split}/{arm}")
            if split == "dev":
                require(math.isclose(value, frozen["scores"][arm], rel_tol=1e-12), arm)
            else:
                ratios = meta["extra_median_ratios_by_case"][arm]
                require(len(ratios) == len(group), arm)
                for case, expected in zip(group, ratios, strict=True):
                    require(
                        math.isclose(ratio(data, case, "mincost", arm), expected, rel_tol=1e-12),
                        case,
                    )
    best = max(ARMS, key=lambda a: score(data, DEV, "mincost", a))
    require(best == frozen["selection"] == meta["frozen_recipe"], "selection mismatch")
    require(
        math.isclose(
            score(data, EXTRA, "mincost", best), meta["frozen_extra_vs_mincost"], rel_tol=1e-12
        ),
        "winner score",
    )
    return data, meta, best


def render(data, meta, selected):
    require(selected == "adaptive", "archive has a different winner")
    repeats = meta["repeats"]
    n = sum(len(z) for cases in data.values() for z in cases.values())
    hardware = "Single logical CPU on the pilot runner"
    stamp = ROOT / "evidence/scale/stamp.json"
    if stamp.exists():
        machine = json.loads(stamp.read_text())
        hardware += f" ({machine['cpu']}, {machine['os']}, follow-up stamp)"
    extra = len(EXTRA)
    gain = score(data, EXTRA, "mincost", selected)
    other = [c for c in EXTRA if "pendant" not in c]
    pend = [c for c in EXTRA if "pendant" in c]
    times = {a: total(data, EXTRA, a) for a in ARMS}
    fastest = min(times, key=times.get)
    cols = [
        "| Comparator | Ratio | Adaptive wins | Total ms | No pendant | Pendant only |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for arm in sorted(ARMS, key=times.get):
        ratios = [ratio(data, c, arm, selected) for c in EXTRA]
        wins = sum(r > 1 for r in ratios)
        wins_display = f"{wins}/{extra}" if arm != selected else "—"
        cols.append(
            f"| {arm} | {geometric_mean(ratios):.3f}× | {wins_display} | "
            f"{times[arm]:.3f} | {score(data, other, arm, selected):.3f}× | "
            f"{score(data, pend, arm, selected):.3f}× |"
        )
    table = "\n".join(cols)
    overhead = 100 * (times[selected] / times[fastest] - 1)
    rows = []
    for c in EXTRA:
        vals = [
            f"{ratio(data, c, a, selected):.3f}×" for a in ("mincost", "frontier", "trim-frontier")
        ]
        rows.append(f"| {c.split('/')[-1]} | " + " | ".join(vals) + " |")
    details = "\n".join(rows)
    desc = (
        f"{gain:.2f}× geometric mean of paired median speed ratios against mincost "
        f"on {extra} generated cases"
    )
    setup = f"Python 3.12, NetworkX {meta['networkx']}, {hardware}"
    time = "12 min overall replay job, no per-instance cutoff"
    run = f"series_parallel_reduce followed by capacity_distribution(flow='mincost') at {REV}"
    limits = [
        "Exploratory synthetic suite with recurring graph families and no blind external test.",
        "The reference shares preprocessing with the candidate. Timing flags alone do not "
        "independently establish correctness.",
        "The case-weighted and total-time rankings differ. Memory was not measured in this pilot.",
        "Pilot hardware description uses a later stamp from the same runner.",
        "No comparison against all competing implementations or claim of a runtime record.",
    ]
    limits_md = "\n".join("- " + line for line in limits)
    limits_yaml = "\n".join("  - " + json.dumps(line) for line in limits)
    readme = f"""# Adaptive frontier for exact flow distributions

## Problem

For each feasible demand, how likely is a network to carry at least that much flow?
The solver computes the complete probability distribution of maximum flow between
two terminals, assuming independent integer capacities on undirected edges.

## What changed when we tested stronger alternatives

The [expanded experiment](ORTOOLS.md) favored bucket elimination over the pilot
winner on the topology sample by completion count. See the [literature comparison
and numerical check](COMPARISONS.md) for what remains untested.

## Measured pilot result

**{desc}.** Across all timed calls on those cases, {fastest}
took {times[fastest]:.3f} ms and adaptive took {times[selected]:.3f} ms.
Adaptive used {overhead:.2f}% more total time than the fastest aggregate comparator.
The headline gives each case equal weight. The sum emphasizes expensive cases.

{table}

The ratio divides each comparator's elapsed time by adaptive's within the same
case and round. Values above unity favor adaptive. We take the median across
{repeats} rounds, then the geometric mean across cases. Wins count cases whose
median favors adaptive. The final columns separate {len(other)} non-pendant and
{len(pend)} pendant cases. No case is excluded from the headline. Total time is
the sum of timed calls on additional cases, excluding development, warm-up,
garbage collection before calls, verification and I/O.

| Additional case | mincost | frontier | trim-frontier |
|---|---:|---:|---:|
{details}

**Setup.** {setup}. Budget of {time}. The reference uses
{run}. The same runner executes all arms in shuffled order after warm-up.
The historical pilot did not record its own hardware stamp. The separate
[follow-up stamp](evidence/scale/stamp.json) describes the runner at a later time.

**Selection.** The [generator](bench/hunt.py) defines {len(DEV)} development cases
covering the bridge, series, ladder, clique and pendant examples. It scores all
{len(ARMS)} recipes and saves the [winner](evidence/pilot/frozen.json) before
timing every additional case. Seed {meta["seed"]} fixes shuffled edges and rational
probabilities on cycles, ladders, wheels and cliques attached by a single vertex.
The cycles reduce to a single edge and serve as controls for dispatch overhead.
The pilot retains all families, including those seen during development.

**Checks.** All {n} [raw timing records]({RAW}) carry a positive duration and
a successful exact distribution comparison to the reference. The driver also
checks unit mass. The rows contain equality flags, not independent certificates.
[Enumeration tests](bench/check_frontier.py) separately exercise the frontier core.
See [SCALE.md](SCALE.md) for additional comparisons outside this pilot.

## Method and argument

A block attached at only one vertex cannot participate in a simple terminal path.
Adaptive removes such blocks on selected graphs, applies series and parallel
reduction, and handles trivial results directly. Otherwise it scans edges in
breadth-first order and retains the minimum partial cut cost for every labeling
of the current boundary. When a vertex has no unprocessed incident edges, minimizing
over its label is exact. Independent capacities permit merging identical cost
vectors by adding probability. The last cost is the maximum flow by min-cut
duality. Resource limits trigger a restart with mincost. The argument concerns
the static model and does not address queueing delays or correlated closures.

## Reproduce

Run `bash bench/reproduce.sh` from this entry. To check the archived measurements
alone, run `python report.py --check`. The latter checks completeness and recomputes
the selection, direct pairwise ratios and totals. It uses direct per-round ratios
even where the original summary contains a quotient of aggregate scores.

Use Linux x86-64 with Python 3.12. To include both follow-ups, run
`bash bench/reproduce.sh all`. Set `RESULTS_DIR` to an empty directory to retain
raw output. An optional `REFERENCE_DIR` can point at a local checkout of the pinned
reference. The same hashes are checked for local and downloaded sources.

Archived pilot evidence is unchanged. The replay driver has local imports, a fixed
recipe list, formatting changes and no proposal interface. Its source hash differs
from the archived driver. Run `python report.py --pilot PATH` on a fresh output
directory to audit that run. Report a changed winner or slower replay separately.

## Limits

{limits_md}

## Prior work

The [public reference]({UPSTREAM}) implements state-space decomposition.
[All-level enumeration]({PAPER}) is a relevant alternative. [Bucket elimination]({BUCKET})
is a general framework for a further comparator. [Small-treewidth connectivity]({PRIOR})
addresses binary reachability. These sources do not establish a common speed ranking.

Draft pending human sign-off. AI assistance and open review criteria appear in
[entry.yaml](entry.yaml).
"""
    yaml = f"""id: adaptive-frontier
title: Adaptive frontier for exact flow distributions
domain: network-reliability
track: applied
status: candidate
version: '0.1.0'
date: '2026-12-29'
problem_card: network-reliability/all-level-flow
problem: >
  Compute the distribution of maximum flow in an undirected network.
  Edge capacities are independent finite integer random variables.
claim: >
  On the generated pilot, the geometric mean of paired median mincost-to-adaptive
  timing ratios exceeds unity and every timed distribution matches the reference.
improves: [speed]
authors:
  - name: Submitting maintainer
ai_assistance: >
  AI agents designed the candidate, implemented comparisons, checked timing arithmetic
  and prepared this draft. The maintainer requested this draft. Human technical review is pending.
flagship:
  kind: measured
  benchmark_id: network-reliability/seeded-capacity-pilot
  benchmark: Seeded pilot ({extra} additional cases)
  metric: Geometric mean across cases of median paired baseline-to-candidate wall times
  baseline: msreliability mincost ({REV[:8]})
  ours: "{gain:.2f}× paired speed ratio"
  evidence: {RAW}
  setup:
    time_limit: "{time}"
    threads: 1
    repeats: {repeats}
    hardware: "{hardware}"
    baseline_settings: "{run}"
    software: "Python 3.12 and NetworkX {meta["networkx"]}"
claims:
  - kind: measured
    text: "{desc}."
    evidence: [{RAW}, evidence/pilot/frozen.json, report.py]
  - kind: measured
    text: >
      Adaptive took {times[selected]:.3f} ms summed over additional cases.
      The fastest total was {times[fastest]:.3f} ms for {fastest}.
    evidence: [{RAW}, report.py]
  - kind: machine-checked
    text: "All {n} timed rows record exact agreement and complete paired blocks."
    checker: python report.py --check
    evidence: [{RAW}, report.py, evidence/pilot/summary.json]
  - kind: argued
    text: Minimizing cut labels after their last incident edge preserves the minimum.
    evidence: README.md
prior_work:
  - {UPSTREAM}
  - {PAPER}
  - {BUCKET}
  - {PRIOR}
  - https://doi.org/10.1016/j.ress.2026.113052
novelty: A tested composition of existing algorithmic ideas. Priority is unestablished.
links:
  upstream: []
  formal_proof: []
reproduce: bash bench/reproduce.sh
gate:
  soundness_tests:
    pass: true
    evidence: [bench/check_frontier.py, {RAW}]
  public_baseline:
    pass: true
    evidence: [{RAW}, evidence/pilot/summary.json, "{UPSTREAM}"]
  one_command_reproduction:
    pass: true
    evidence: [bench/reproduce.sh, report.py]
  baseline_coverage:
    pass: false
    note: The pilot omits published all-level enumeration and other implementations.
  real_benchmark_files:
    pass: false
    note: The additional cases are generated and have no documented independent adoption.
  second_machine:
    pass: false
    note: No matching pilot on different hardware is included.
  independent_reproduction:
    pass: false
    note: No independent human reproduction is recorded.
limits:
{limits_yaml}
"""
    if not (ROOT / "bench/reproduce.sh").is_file():
        yaml = yaml.split("flagship:")[0].replace("status: candidate", "status: proposed")
        yaml += """plan:
  benchmark: network-reliability/seeded-capacity-pilot
  baseline: msreliability with mincost after series and parallel reduction
  refuted_if: Any distribution differs or the speed ratio fails to exceed unity.
"""
    return {"README.md": readme, "entry.yaml": yaml}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--write", action="store_true")
    group.add_argument("--check", action="store_true")
    group.add_argument("--pilot", type=Path)
    args = parser.parse_args()
    data, meta, selected = read(args.pilot or PILOT)
    print("Selected", selected, "using development cases")
    for arm in ARMS:
        print(
            arm,
            "vs mincost",
            round(score(data, EXTRA, "mincost", arm), 5),
            "total ms",
            round(total(data, EXTRA, arm), 4),
        )
    if args.pilot:
        score_now = score(data, EXTRA, "mincost", "adaptive")
        print("Adaptive faster by case-weighted metric:", score_now > 1)
        if selected != "adaptive":
            print("Caution: the replay selected a different development winner.")
        return
    for name, content in render(data, meta, selected).items():
        file = ROOT / name
        if args.write:
            file.write_text(content)
        else:
            require(file.read_text() == content, f"out of date: {name}")
    print("PASS: archive and report agree")


if __name__ == "__main__":
    main()
