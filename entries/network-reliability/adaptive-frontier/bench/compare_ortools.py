"""Same-output comparison of OR-Tools SSD and two cut-table implementations."""

import sys
from fractions import Fraction
from itertools import accumulate
from math import lcm, prod
from pathlib import Path

import scale
from elimination import elimination_distribution
from ortools.graph.python import max_flow


def ortools_ssd(g, s, t):
    """Integer-mass box decomposition with a reusable SimpleMaxFlow object.

    Each undirected edge is an antiparallel arc pair. At the top corner, net
    the flow per pair, then charge the entire feasible sub-box to that value.
    Visit its complement by the first coordinate that fails the flow.
    """
    ids = {v: i for i, v in enumerate(g)}
    solver = max_flow.SimpleMaxFlow()
    totals = []
    upper = []
    denom = 1
    for u, v, attrs in g.edges(data=True):
        p = attrs["pmf"]
        d = lcm(*(x.denominator for x in p))
        denom *= d
        totals.append(list(accumulate((int(x * d) for x in p), initial=0)))
        upper.append(len(p) - 1)
        solver.add_arc_with_capacity(ids[u], ids[v], len(p) - 1)
        solver.add_arc_with_capacity(ids[v], ids[u], len(p) - 1)
    if not upper:
        return {0: Fraction(1)}
    last = upper
    bins = {}
    stack = [([0] * len(upper), upper)]
    while stack:
        low, high = stack.pop()
        for i, k in enumerate(high):
            if last[i] != k:
                solver.set_arc_capacity(i * 2, k)
                solver.set_arc_capacity(i * 2 + 1, k)
        last = high
        status = solver.solve(ids[s], ids[t])
        if status != solver.OPTIMAL:
            raise RuntimeError(status)
        value = solver.optimal_flow()
        if value:
            for i, k in enumerate(low):
                needed = abs(solver.flow(2 * i) - solver.flow(2 * i + 1))
                if needed > k:
                    child = high.copy()
                    child[i] = needed - 1
                    stack.append((low.copy(), child))
                    low[i] = needed
        mass = prod(row[high[i] + 1] - row[low[i]] for i, row in enumerate(totals))
        bins[value] = bins.get(value, 0) + mass
    if sum(bins.values()) != denom:
        raise ArithmeticError("invalid box partition")
    return {i: Fraction(w, denom) for i, w in sorted(bins.items()) if w}


def instances():
    for name, g, s, t in scale.inputs():
        if name.startswith("extra/"):
            continue
        yield name + "/far", g, s, t
        a, b = sorted(g, key=lambda v: (-g.degree(v), v))[:2]
        yield name + "/hubs", g, a, b


def compare(g, s, t, method):
    if method == "adaptive":
        return scale.evaluate(g, s, t, method)
    h = scale.reduce_input(g, s, t)
    if method == "ortools":
        return ortools_ssd(h, s, t)
    return elimination_distribution(h, s, t, saturate=method == "bucket")


if __name__ == "__main__":
    scale.run(Path(sys.argv[1]), instances, ("bucket", "uncapped", "ortools", "adaptive"), compare)
