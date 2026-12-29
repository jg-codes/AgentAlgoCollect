"""Independent Python adaptation of Yeh's all-level multistate BAT (MBAT).

W.-C. Yeh, Reliability Engineering & System Safety 225 (2022), 108623,
https://doi.org/10.1016/j.ress.2022.108623, arXiv:2107.13665 §IV B–D.
We use the first connected state inclusively as in the worked example.
The integer probability cache and flow kernels are our own optimizations.
This is not the author's code or a reproduction of their published timings.
"""

from fractions import Fraction
from math import lcm

import networkx as nx


def _flow(adj, x, s, t):
    """Shortest augmenting paths with paired residual capacities per edge."""
    residual = x + x
    m = len(x)
    value = 0
    while True:
        parent = [None] * len(adj)
        parent[s] = ()
        queue = [s]
        for u in queue:
            for v, i in adj[u]:
                if parent[v] is None and residual[i]:
                    parent[v] = (u, i)
                    if v == t:
                        break
                    queue.append(v)
            if parent[t] is not None:
                break
        else:
            return value
        path = []
        v = t
        while v != s:
            v, i = parent[v]
            path.append(i)
        delta = min(residual[i] for i in path)
        value += delta
        for i in path:
            residual[i] -= delta
            residual[i + m if i < m else i - m] += delta


def mbat_distribution(G, s, t, pmf="pmf"):
    """Exact positive-mass flow bins for simple undirected rational-PMF inputs.

    Mixed-radix counting with the first edge changing fastest. Exponential
    in edge count. No state truncation, timeout or approximation is applied.
    """
    if G.is_directed() or G.is_multigraph():
        raise nx.NetworkXNotImplemented("requires a simple undirected graph")
    if s not in G or t not in G:
        raise nx.NodeNotFound("terminal not in graph")
    if s == t:
        raise nx.NetworkXError("terminals must be distinct")
    H = nx.Graph()
    H.add_nodes_from(G)
    for u, v, data in G.edges(data=True):
        if u == v:
            continue
        p = [Fraction(z) for z in data[pmf]]
        if any(z < 0 for z in p) or sum(p) != 1:
            raise ValueError("expected exact rational PMF")
        if len(p) > 1:
            H.add_edge(u, v, p=p)
    active = nx.node_connected_component(H, s)
    if t not in active:
        return {0: Fraction(1)}
    edges, weights = [], []
    denom = 1
    for u, v, data in H.edges(data=True):
        if u not in active:
            continue
        p = data["p"]
        d = lcm(*(z.denominator for z in p))
        denom *= d
        weights.append([int(z * d) for z in p])
        data["cost"] = 1 << len(edges)
        data["index"] = len(edges)
        edges.append((u, v))
    # Leading nonzero digit dominates all smaller path digits. The cheapest
    # binary path therefore comes first even for unequal radices >= 2.
    path = nx.shortest_path(H, s, t, weight="cost")
    m = len(edges)
    x = [0] * m
    for u, v in zip(path, path[1:], strict=False):
        x[H[u][v]["index"]] = 1
    top = [len(w) - 1 for w in weights]
    suffix = [1] * (m + 1)
    for i in reversed(range(m)):
        suffix[i] = suffix[i + 1] * weights[i][x[i]]

    # For small graphs pack the capacities of all s-t cuts into a single
    # integer, one byte per cut. Total edge capacity <=255 prevents carries
    # across bytes. For larger inputs use augmenting paths instead.
    packed = len(active) <= 10 and sum(top) <= 255
    if packed:
        count = 1 << (len(active) - 2)
        masks = {s: 0, t: int.from_bytes(b"\x01" * count, "little")}
        for j, v in enumerate(v for v in H if v in active and v not in (s, t)):
            masks[v] = int.from_bytes(bytes((a >> j) & 1 for a in range(count)), "little")
        step = [masks[u] ^ masks[v] for u, v in edges]
        cuts = sum(c * a for c, a in zip(x, step, strict=False))
        carry = 0
        changes = []
        for c, a in zip(top, step, strict=False):
            changes.append(a - carry)
            carry += c * a
    else:
        ids = {v: i for i, v in enumerate(active)}
        adj = [[] for _ in active]
        for i, (u, v) in enumerate(edges):
            adj[ids[u]].append((ids[v], i))
            adj[ids[v]].append((ids[u], i + m))

    bins = {}
    while True:
        mass = suffix[0]
        if mass:
            f = min(cuts.to_bytes(count, "little")) if packed else _flow(adj, x, ids[s], ids[t])
            if f:
                bins[f] = bins.get(f, 0) + mass
        i = 0
        while i < m and x[i] == top[i]:
            x[i] = 0
            i += 1
        if i == m:
            break
        x[i] += 1
        if packed:
            cuts += changes[i]
        while i >= 0:
            suffix[i] = suffix[i + 1] * weights[i][x[i]]
            i -= 1
    bins[0] = denom - sum(bins.values())
    return {f: Fraction(z, denom) for f, z in sorted(bins.items()) if z}
