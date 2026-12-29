"""Audit the follow-up CSV and render SCALE.md using the Python standard library."""

import argparse
import ast
import csv
import json
from collections import Counter, defaultdict, deque
from fractions import Fraction
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
BENCH = ROOT / "bench"
ARCHIVE = ROOT / "evidence/scale/scale.csv"
MD = ROOT / "SCALE.md"
REFERENCE = (
    "https://github.com/jg-codes/msreliability/tree/c52cc752651af696bd5d7baaddedefaad85fff61"
)
XU = "https://doi.org/10.1016/j.ress.2026.113052"
YEH = "https://doi.org/10.1016/j.ress.2022.108623"
DECHTER = "https://arxiv.org/abs/1302.3572"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


# Read the benchmark constants without importing or executing a solver.
settings = {}
for stmt in ast.parse((BENCH / "scale.py").read_text()).body:
    if isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name):
        settings[stmt.targets[0].id] = ast.literal_eval(stmt.value)
ARMS = settings["ARMS"]
ROUNDS = settings["REPEATS"]
LIMIT = settings["LIMIT"]
NS = 10**9
PENALTY = int(2 * LIMIT * NS)


def expected_inputs():
    with (ROOT / "evidence/pilot/pairs.csv").open(newline="") as stream:
        pilot = {r["case"] for r in csv.DictReader(stream) if r["case"].startswith("extra/")}
    topology = {}
    for name, g in json.loads((BENCH / "networks.json").read_text()).items():
        adj = defaultdict(list)
        for u, v in g["edges"]:
            adj[u].append(v)
            adj[v].append(u)
        queue, dist = deque([0]), {0: 0}
        while queue:
            u = queue.popleft()
            for v in adj[u]:
                if v not in dist:
                    dist[v] = dist[u] + 1
                    queue.append(v)
        require(len(dist) == g["nodes"], "disconnected input")
        sink = min(dist, key=lambda v: (-dist[v], v))
        for support in (2, 3):
            topology[f"{name}/{support}"] = (g["nodes"], len(g["edges"]), 0, sink)
    return pilot, topology


def distribution(value):
    bins = []
    for item in value.split("|"):
        label, probability = item.split("=")
        bins.append((int(label), Fraction(probability)))
    levels = [d for d, _ in bins]
    require(levels == sorted(set(levels)) and levels[0] >= 0, "bad flow labels")
    require(all(p > 0 for _, p in bins) and sum(p for _, p in bins) == 1, "bad distribution")
    return tuple(bins)


def audit(path):
    pilot, topology = expected_inputs()
    data = defaultdict(lambda: defaultdict(dict))
    shapes, reference = {}, {}
    with path.open(newline="") as stream:
        for r in csv.DictReader(stream):
            c, a, i = r["case"], r["method"], int(r["round"])
            shape = tuple(int(r[k]) for k in ("n", "m", "s", "t", "reduced_n", "reduced_m"))
            require(shape == shapes.setdefault(c, shape), f"inconsistent shape {c}")
            if c in topology:
                require(shape[:4] == topology[c], f"topology or terminals mismatch {c}")
            require(i not in data[c][a], f"duplicate {c} {a} {i}")
            status = r["status"]
            require(status in ("ok", "timeout", "limit"), f"unknown status {status}")
            if status == "ok":
                ns = int(r["ns"])
                require(ns > 0, "missing or nonpositive time")
                pmf = distribution(r["pmf"])
                require(reference.setdefault(c, pmf) == pmf, f"distribution mismatch {c}")
            else:
                require(not r["ns"] and not r["pmf"], "censored row has duration or PMF")
                ns = None
            data[c][a][i] = status, ns
    require(set(data) == pilot | set(topology), "missing or unexpected case")
    for c, arms in data.items():
        require(set(arms) == set(ARMS), f"missing or unexpected method {c}")
        for a, trials in arms.items():
            require(set(trials) == set(range(1, ROUNDS + 1)), f"bad round set {c} {a}")
    return data, shapes, reference


def completed(runs):
    return all(flag == "ok" for flag, _ in runs.values())


def elapsed(runs):
    if completed(runs):
        return f"{median(ns for _, ns in runs.values()) / 1e6:.3f}"
    return "/".join({"ok": "S", "timeout": "T", "limit": "L"}[runs[k][0]] for k in sorted(runs))


def counts(data, cases, method):
    trials = [record for c in cases for record in data[c][method].values()]
    tally = Counter(s for s, _ in trials)
    par2 = sum(ns if status == "ok" else PENALTY for status, ns in trials) / len(trials) / 1e6
    solved = sum(completed(data[c][method]) for c in cases)
    return solved, tally, par2


def summary(data, cases):
    result = []
    for a in ARMS:
        solved, tally, par2 = counts(data, cases, a)
        count = sum(tally.values())
        result.append(
            f"| {a} | {solved}/{len(cases)} | {tally['ok']}/{count} | "
            f"{tally['timeout']} | {tally['limit']} | {par2:.3f} |"
        )
    return "\n".join(result)


def category(arms):
    successful = [a for a in ARMS if any(s == "ok" for s, _ in arms[a].values())]
    if len(successful) > 1:
        return "match"
    if successful:
        return f"{successful[0]} only"
    return "none"


def tables(data, shapes, cases, title):
    rows = []
    for c in cases:
        n, m, s, t, _, rm = shapes[c]
        timing = " | ".join(elapsed(data[c][a]) for a in ARMS)
        rows.append(f"| {c} | {n}/{m} | {s}→{t} | {rm} | {timing} | {category(data[c])} |")
    heading = " | ".join(ARMS)
    alignment = "---:|" * len(ARMS)
    return f"""### {title}

| Method | Cases completed | Calls completed | Timeouts | Limits | PAR-2 ms |
|---|---:|---:|---:|---:|---:|
{summary(data, cases)}

| Case | Nodes/edges | Terminals | Reduced edges | {heading} | Output |
|---|---:|---:|---:|{alignment}---|
""" + "\n".join(rows)


def findings(data):
    extra = [c for c in data if c.startswith("extra/")]
    topo = [c for c in data if c not in extra]
    categories = Counter(category(data[c]) for c in data)
    solo = sum(k for key, k in categories.items() if key.endswith(" only"))
    successful = sum(counts(data, data, a)[1]["ok"] for a in ARMS)
    total = sum(len(runs) for arms in data.values() for runs in arms.values())
    lead = min(ARMS, key=lambda a: counts(data, topo, a)[2])
    coverage = ", ".join(f"{a} {counts(data, topo, a)[0]}/{len(topo)}" for a in ARMS)
    best = counts(data, topo, lead)[2]
    return (
        extra,
        topo,
        f"""On the topology scenarios, **{lead}** had the lowest PAR-2 ({best:.3f} ms).
Complete cases by method were {coverage}. These results apply to the bundled
Python implementations under this budget.

Across all cases, {successful}/{total} calls returned a distribution. Different
methods agreed exactly on {categories["match"]} cases. On {solo} cases only one
method produced a result, and {categories["none"]} cases had no result. A repeated
answer from a single method provides no cross-method check.""",
    )


def report(data, shapes):
    stamp = json.loads(ARCHIVE.with_name("stamp.json").read_text())
    extra, topo, lead = findings(data)
    version = (BENCH / "requirements.txt").read_text().split("networkx==")[1].split()[0]
    return f"""# Follow-up on generated cases and public topologies

## Measured outcomes

{lead}

| Method | Cases completed | Calls completed | Timeouts | Limits | PAR-2 ms |
|---|---:|---:|---:|---:|---:|
{summary(data, list(data))}

A completed case requires all {ROUNDS} attempts by the method to finish. PAR-2
is the mean across all **calls**. Each timeout or resource limit contributes
twice the {LIMIT:g} s deadline ({PENALTY / 1e6:g} ms). Smaller is better. The tables
show median elapsed milliseconds only for fully completed cases. Otherwise
each round is marked T for timeout, L for a resource limit or S for success.
No speed ratio is inferred from censored observations.

A match means at least two methods returned the same complete probability
distribution. They can share preprocessing or a fallback. Agreement gives
a consistency check within this study, with no external replication implied.
Reduced edges count the common conditional trimming and series/parallel
reduction used for adaptive, bucket and MBAT. Mincost uses series/parallel
reduction alone.

{tables(data, shapes, topo, "Historical topologies with synthetic capacities")}

The [source and conversion notes](bench/SOURCES.md) describe the purposive sample.
For each graph, the source is the first numbered vertex. Its sink is a vertex
at maximum hop distance with ties broken by the smallest ID. The suffix /2
uses probabilities (0.1, 0.9) on capacities (0, 1). The suffix /3 uses
(0.1, 0.2, 0.7) on (0, 1, 2). The model assumes independent edges. These
are simulations of capacity uncertainty on real graph structures. They
provide no evidence about observed outages or recovery.

{tables(data, shapes, extra, "Generated cases reused from the pilot")}

The generator uses seed {settings["SEED"]}. These cases recur from the
[pilot](README.md) and do not provide an independent generalization test.

## Protocol and limitations

The [runner](bench/scale.py) randomizes method order within each round and
forks a fresh process for each call. Every call runs on a single logical CPU
with a {LIMIT:g} s wall-clock timer and a 512 MiB address-space cap. The
[coarse hardware stamp](evidence/scale/stamp.json) reports {stamp["os"]},
{stamp["cpu"]}, {stamp["cores"]} CPUs visible, {stamp["memory_gb"]} GiB rounded
memory and Python {stamp["python"]}. NetworkX is pinned to {version}.
The timer includes preprocessing and solving. It excludes process startup,
collection before the timed call, output checks and serialization. A limit
can reflect a solver guard or allocation failure. Per-process measurement
differs from the pilot, so the two timing sets should remain separate.

- [Adaptive](bench/hunt.py) conditionally discards irrelevant blocks and
  uses the frontier calculation with a fallback to mincost. The CSV does
  not record which backend produced a particular result.
- [Mincost]({REFERENCE}) uses the pinned implementation of state-space
  decomposition and a minimum-cost maximum flow.
- [MBAT](bench/mbat.py) is a local adaptation of [Yeh's algorithm]({YEH}).
  It uses cached integer weights and custom cut or flow kernels.
- [Bucket](bench/elimination.py) applies [bucket elimination]({DECHTER})
  to random cut tables. Its variable order, state storage and integer
  probability arithmetic differ from the frontier method.
- [Xu et al.]({XU}) describe a relevant all-level calculation of the
  capacity distribution. It was not run. This comparison therefore
  cannot establish a field-wide performance record.

See the [same-output OR-Tools extension](ORTOOLS.md) for a separate experiment.

## Machine-checked evidence

Run `python scale_report.py --check` from this entry. The checker reads the
[raw rows](evidence/scale/scale.csv), verifies the expected cases, topology
sizes and terminals, repeated method coverage, probability signs, exact
normalization and equality across all successful calls. It recomputes every
timing table. A solo output passes internal checks only. The checker does
not certify a solver's mathematical correctness.

Use `python scale_report.py --csv PATH` to audit a fresh run without changing
the archived report. The replay check compares case metadata and every
distribution available in both files. Use `python scale_report.py --write`
to regenerate this file from the archive.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--csv", type=Path)
    action.add_argument("--write", action="store_true")
    action.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data, shapes, reference = audit(args.csv or ARCHIVE)
    print(findings(data)[2])
    if args.csv:
        _, previous, baseline = audit(ARCHIVE)
        require(shapes == previous, "case metadata changed")
        shared = reference.keys() & baseline.keys()
        for case in sorted(shared):
            require(reference[case] == baseline[case], f"replay mismatch on {case}")
        print("Exact case distributions matching archive:", len(shared))
        print("No replay result for:", sorted(baseline.keys() - reference.keys()))
        print("Newly solved cases:", sorted(reference.keys() - baseline.keys()))
        print(summary(data, list(data)))
        return
    text = report(data, shapes)
    if args.write:
        MD.write_text(text)
    else:
        require(MD.read_text() == text, "SCALE.md disagrees with archived measurements")
    print("PASS: scale evidence and report agree")


if __name__ == "__main__":
    main()
