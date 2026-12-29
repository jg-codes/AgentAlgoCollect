"""Exact multistate flow by bucket elimination of binary cut labels.

Independent adaptation of variable elimination, not a reproduction of any
specific author's implementation. Only Python 3.10+ and NetworkX are required.
"""

from fractions import Fraction
from itertools import combinations
from math import lcm

import networkx as nx


def _order(vertices, factors, max_width):
    """Minimum-fill heuristic on the graph of nonterminal variables."""
    adj = {v: set() for v in vertices}
    for scope, _ in factors:
        if len(scope) == 2:
            u, v = scope
            adj[u].add(v)
            adj[v].add(u)
    while adj:

        def score(v):
            nbr = adj[v]
            return (sum(b not in adj[a] for a, b in combinations(nbr, 2)), len(nbr), v)

        v = min(adj, key=score)
        nbr = adj.pop(v)
        if len(nbr) > max_width:
            raise MemoryError("elimination width limit")
        for a in nbr:
            adj[a].remove(v)
            adj[a].update(nbr - {a})
        yield v, len(nbr)


def _lift(scope, table, full):
    if scope == full:
        return table
    indexes = tuple(full.index(v) for v in scope)
    projection = [
        sum(((bits >> i) & 1) << j for j, i in enumerate(indexes)) for bits in range(1 << len(full))
    ]
    return {tuple(key[j] for j in projection): weight for key, weight in table.items()}


def elimination_distribution(
    G,
    s,
    t,
    pmf="pmf",
    *,
    max_width=9,
    max_states=100_000,
    max_pairs=5_000_000,
    return_stats=False,
    saturate=True,
):
    """Return {maximum flow: exact probability} for independent edge capacities.

    Simple undirected graph. pmf names an edge attribute with entries indexed by
    capacity 0,1,..., with nonnegative rational probabilities summing to one.
    Self-loops are ignored. Limits reject an entire run without approximating it.
    max_pairs applies to an individual join. None of these limits bounds memory.
    """
    if G.is_directed() or G.is_multigraph():
        raise nx.NetworkXNotImplemented("requires simple undirected graph")
    if s not in G or t not in G:
        raise nx.NodeNotFound("terminal not in graph")
    if s == t:
        raise nx.NetworkXError("terminals must be distinct")
    if max_width < 0 or max_states < 1 or max_pairs < 1:
        raise ValueError("invalid limits")
    stats = dict(width=0, peak_states=1, pairs=0)
    one = {0: Fraction(1)}
    active = nx.node_connected_component(G, s)
    terminals = {s: 0, t: 1}
    ids = {x: i for i, x in enumerate(G) if x in active and x not in terminals}
    factors = []
    limit = {s: 0, t: 0}
    denom = 1
    for u, v, attr in G.edges(data=True):
        if u == v:
            continue
        p = [Fraction(z) for z in attr[pmf]]
        if any(z < 0 for z in p) or sum(p) != 1:
            raise ValueError("expected exact rational PMF")
        if t not in active or u not in active:
            continue
        edge_den = lcm(*(z.denominator for z in p))
        denom *= edge_den
        support = [(c, z.numerator * (edge_den // z.denominator)) for c, z in enumerate(p) if z]
        for x in (u, v):
            if x in limit:
                limit[x] += support[-1][0]
        if u in ids and v in ids:
            scope = (ids[u], ids[v])
            table = {(0, c, c, 0): w for c, w in support}
        elif u in ids or v in ids:
            x, y = (u, v) if u in ids else (v, u)
            scope = (ids[x],)
            table = {((c, 0) if terminals[y] else (0, c)): w for c, w in support}
        else:
            scope = ()
            table = {(c,): w for c, w in support}
        factors.append((scope, table))
    cap = min(limit.values())
    if cap and not saturate:
        # A vacuous cap leaves the hot loop unchanged for the ablation.
        cap = sum(len(a[pmf]) - 1 for *_, a in G.edges(data=True) if pmf in a)
    if not cap:
        return (one, stats) if return_stats else one

    def join(first, second=None, forget=None):
        a, left = first
        b, right = second if second is not None else ((), {(0,): 1})
        variables = tuple(dict.fromkeys(a + b))
        if forget is not None:
            variables = (forget,) + tuple(x for x in variables if x != forget)
        count = len(left) * len(right)
        if count > max_pairs:
            raise MemoryError("elimination pair limit")
        stats["pairs"] += count
        left = _lift(a, left, variables)
        right = _lift(b, right, variables)
        out = {}
        evens = range(0, 1 << len(variables), 2)
        for x, m in left.items():
            for y, n in right.items():
                if forget is not None:
                    key = tuple(min(cap, x[j] + y[j], x[j + 1] + y[j + 1]) for j in evens)
                else:
                    key = tuple(min(cap, i + j) for i, j in zip(x, y, strict=False))
                out[key] = out.get(key, 0) + m * n
                if len(out) > max_states:
                    raise MemoryError("elimination state limit")
        stats["peak_states"] = max(stats["peak_states"], len(out))
        return (variables if forget is None else variables[1:]), out

    schedule = list(_order(ids.values(), factors, max_width))
    rank = {v: i for i, (v, _) in enumerate(schedule)}
    buckets = [[] for _ in range(len(rank) + 1)]

    def place(factor):
        buckets[min((rank[v] for v in factor[0]), default=len(rank))].append(factor)

    for f in factors:
        place(f)
    for i, (v, width) in enumerate(schedule):
        stats["width"] = max(stats["width"], width)
        bucket = buckets[i]
        if not bucket:
            continue
        # Put the largest table last, so its join eliminates v directly.
        bucket.sort(key=lambda f: (len(f[1]), len(f[0])), reverse=True)
        acc = bucket.pop()
        while len(bucket) > 1:
            acc = join(acc, bucket.pop())
        place(join(acc, bucket.pop() if bucket else None, forget=v))
    finals = sorted(buckets[-1], key=lambda f: len(f[1]))
    acc = finals[0]
    for f in finals[1:]:
        acc = join(acc, f)
    if acc[0] or sum(acc[1].values()) != denom:
        raise ArithmeticError("elimination invariant failed")
    result = {k[0]: Fraction(n, denom) for k, n in sorted(acc[1].items())}
    return (result, stats) if return_stats else result
