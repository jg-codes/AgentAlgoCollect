"""Finite, replayable search over reviewed solver compositions. No generated code runs."""

import argparse
import csv
import gc
import hashlib
import json
import os
import random
import time
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
from statistics import geometric_mean, median

import networkx as nx
from cases import suite
from frontier import frontier_distribution
from msreliability import capacity_distribution, series_parallel_reduce

OPTIONS = ["frontier", "max", "mincost", "trim-frontier", "trim-max", "trim-mincost", "adaptive"]


def trim(g, s, t):
    # The vertex-block incidence graph is a forest. Any off-path block
    # attaches via one vertex and cannot lie on a simple s-t path.
    nodes = {v: i for i, v in enumerate(g)}
    blocks = list(nx.biconnected_components(g))
    tree = nx.Graph()
    tree.add_nodes_from(nodes.values())
    for i, block in enumerate(blocks):
        tree.add_edges_from((len(nodes) + i, nodes[v]) for v in block)
    try:
        path = nx.shortest_path(tree, nodes[s], nodes[t])
    except nx.NetworkXNoPath:
        return g.subgraph([s, t])
    keep = {s, t}
    for b in path[1::2]:
        keep.update(blocks[b - len(nodes)])
    return g.subgraph(keep)


def solve(g, s, t, recipe):
    if recipe not in OPTIONS:
        raise ValueError("unapproved recipe")
    if recipe.startswith("trim-") or recipe == "adaptive":
        if recipe != "adaptive" or (g.number_of_edges() >= 6 and max(dict(g.degree).values()) >= 4):
            g = trim(g, s, t)
    h = series_parallel_reduce(g, s, t)
    if recipe == "adaptive":
        if not h.number_of_edges():
            return {0: F(1)}
        if h.number_of_edges() == 1:
            return dict(enumerate(h[s][t]["pmf"]))
        try:
            return frontier_distribution(h, s, t, max_width=4, max_states=2500)
        except MemoryError:
            return capacity_distribution(h, s, t, flow="mincost")
    backend = recipe.removeprefix("trim-")
    if backend == "frontier":
        return frontier_distribution(h, s, t, max_width=6, max_states=5000)
    return capacity_distribution(h, s, t, flow=backend)


def cases(seed):
    rng = random.Random(seed)
    for name, g, s, t in suite():
        if name in ("Yeh-bridge", "series", "ladder3", "K4"):
            yield "dev/" + name, g, s, t
    g = nx.complete_graph(5)
    g.add_edge(0, 5)
    nx.set_edge_attributes(g, {e: [F(1, 2), F(1, 2)] for e in g.edges}, "pmf")
    yield "dev/pendant-K5", g, 0, 5
    # Additional topologies use a caller-supplied seed. No arbitrary-sized input.
    for j in range(3):
        for name, g, s, t in [
            ("pendant", nx.complete_graph(5), 1, 6),
            ("cycle", nx.cycle_graph(6 + j), 0, 3),
            ("wheel", nx.wheel_graph(5), 1, 3),
            ("ladder", nx.ladder_graph(4), 0, 7),
        ]:
            if name == "pendant":
                g.add_edges_from([(1, 5), (5, 6)])
            edges = list(g.edges)
            rng.shuffle(edges)
            h = nx.Graph()
            for u, v in edges:
                weights = [
                    rng.randint(1, 12) for _ in range(2 if name == "pendant" else 2 + (j % 2))
                ]
                h.add_edge(u, v, pmf=[F(a, sum(weights)) for a in weights])
            yield "extra/" + name + str(j), h, s, t


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args()
    arms = OPTIONS
    a.out.mkdir(exist_ok=False, parents=True)
    rng = random.Random(a.seed)
    if hasattr(os, "sched_getaffinity"):
        os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    report = {
        "seed": a.seed,
        "arms": arms,
        "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "networkx": nx.__version__,
        "exploratory": True,
        "time_unit": "ns",
        "repeats": 5,
    }
    chosen = None
    with (a.out / "pairs.csv").open("w", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(["case", "round", "recipe", "ns", "exact"])
        for split in ("dev", "extra"):
            ratios = defaultdict(list)
            for name, g, s, t in cases(a.seed):
                if not name.startswith(split + "/"):
                    continue
                truth = capacity_distribution(series_parallel_reduce(g, s, t), s, t, flow="mincost")
                times = defaultdict(list)
                for k in range(6):
                    order = arms[:]
                    rng.shuffle(order)
                    for recipe in order:
                        gc.collect()
                        start = time.perf_counter_ns()
                        result = solve(g, s, t, recipe)
                        elapsed = time.perf_counter_ns() - start
                        if result != truth or sum(result.values()) != 1:
                            raise ArithmeticError((recipe, name, "PMF disagreement"))
                        if k:
                            times[recipe].append(elapsed)
                            writer.writerow([name, k, recipe, elapsed, 1])
                for arm in arms:
                    ratios[arm].append(
                        median(b / c for b, c in zip(times["mincost"], times[arm], strict=False))
                    )
                if name == "dev/pendant-K5":
                    report["pendant_median_ms"] = {r: median(v) / 1e6 for r, v in times.items()}
            score = {r: geometric_mean(x) for r, x in ratios.items()}
            report[split + "_speed_vs_mincost"] = score
            if split == "dev":
                chosen = max(score, key=score.get)
                (a.out / "frozen.json").write_text(
                    json.dumps({"selection": chosen, "scores": score}, sort_keys=True)
                )
                print("PILOT frozen", chosen, flush=True)
            else:
                report["frozen_recipe"] = chosen
                report["frozen_extra_vs_mincost"] = score[chosen]
                report["frozen_extra_vs_frontier"] = score[chosen] / score["frontier"]
                report["extra_median_ratios_by_case"] = ratios
    (a.out / "summary.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print("PILOT held recipe", chosen, round(score[chosen], 3), "vs mincost")


if __name__ == "__main__":
    main()
