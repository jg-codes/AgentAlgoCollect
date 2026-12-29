"""Cross-check bucket elimination against exhaustive capacity states."""

from collections import defaultdict
from fractions import Fraction as R
from itertools import product
from math import prod

import networkx as nx
from elimination import elimination_distribution as solve
from mbat import mbat_distribution


def reference(g, s, t):
    edges = [(u, v, a["p"]) for u, v, a in g.edges(data=True) if u != v]
    f = nx.Graph()
    f.add_nodes_from(g)
    out = defaultdict(R)
    for capacities in product(*(range(len(p)) for _, _, p in edges)):
        mass = prod(p[k] for k, (_, _, p) in zip(capacities, edges, strict=False))
        if mass:
            f.add_weighted_edges_from(
                ((u, v, k) for k, (u, v, _) in zip(capacities, edges, strict=False)),
                weight="capacity",
            )
            value = nx.maximum_flow_value(f, s, t, flow_func=nx.algorithms.flow.edmonds_karp)
            out[value] += mass
    return dict(out)


def check():
    count = 0
    for g in nx.graph_atlas_g():
        if not 2 <= len(g) <= 5:
            continue
        for i, (_, _, a) in enumerate(g.edges(data=True)):
            p = R(1, 2 + i % 4)
            a["p"] = [p, 1 - p] if i % 3 else [p, 0, 1 - p]
        g.add_edge(0, 0)  # ignored loop
        s, t = 0, len(g) - 1
        expected = reference(g, s, t)
        for u, v in [(s, t), (t, s)]:
            if solve(g, u, v, "p") != expected or mbat_distribution(g, u, v, "p") != expected:
                raise ArithmeticError(g.name)
            count += 1
    g = nx.Graph()
    g.add_edge("start", (1, 2), p=[0, 0, 1])
    g.add_edge((1, 2), 4, p=[R(1, 7), R(2, 7), R(4, 7)])
    if solve(g, "start", 4, "p") != {0: R(1, 7), 1: R(2, 7), 2: R(4, 7)}:
        raise ArithmeticError("mixed node IDs or deterministic capacity")
    for mode in ("max_width", "max_states", "max_pairs"):
        g = nx.complete_graph(5)
        nx.set_edge_attributes(g, [R(1, 4), R(1, 4), R(1, 2)], "p")
        try:
            solve(g, 0, 4, "p", **{mode: 1})
        except MemoryError:
            continue
        raise ArithmeticError("missing limit " + mode)
    print("PASS:", count, "atlas terminal orientations, mixed nodes, three resource guards")


if __name__ == "__main__":
    check()
