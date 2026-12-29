"""Experimental, exact cut-based dynamic program for narrow undirected networks."""

from collections import Counter

import networkx as nx
from msreliability.core import _edges_and_pmfs


def frontier_distribution(
    G, s, t, pmf="pmf", *, max_width=10, max_states=100_000, return_stats=False
):
    """Distribution of all flow levels for independent, integer-valued capacities.

    The state is the vector of minimum partial cut costs for all assignments
    of the current nonterminal boundary. Identical vectors share probability.
    Resource limits raise an exception and never discard probability mass.
    They are safeguards, not bounds on bytes. Use small widths on new inputs.
    """
    if s not in G or t not in G:
        raise nx.NodeNotFound("source or sink not in G")
    if s == t:
        raise nx.NetworkXError("terminals must be distinct")
    _, edges, pmfs = _edges_and_pmfs(G, pmf)
    if max_width < 0 or max_states < 1:
        raise ValueError("invalid resource limits")
    depth = nx.single_source_shortest_path_length(G, s)
    if t not in depth:
        result = {0: 1}
        return (result, {"width": 0, "peak_states": 1}) if return_stats else result
    order = sorted(
        (i for i, (u, _) in enumerate(edges) if u in depth),
        key=lambda i: tuple(sorted(depth[u] for u in edges[i])),
    )
    left = Counter(u for i in order for u in edges[i])
    states = {(0,): 1}
    boundary = []
    peak, width = 1, 0
    for i in order:
        u, v = edges[i]
        active = boundary + [x for x in (u, v) if x not in (s, t) and x not in boundary]
        left.subtract((u, v))
        after = [x for x in active if left[x]]
        width = max(width, len(after))
        if width > max_width:
            raise MemoryError("boundary too wide for frontier_distribution")
        # Assign bit 0 to s and bit 1 to t. Project from the union of
        # old and new vertices. Minimize over the forgotten vertices.
        groups = [[] for _ in range(1 << len(after))]
        for bits in range(1 << len(active)):
            side = {x: (bits >> j) & 1 for j, x in enumerate(active)}
            side[s], side[t] = 0, 1
            prev = bits & ((1 << len(boundary)) - 1)
            dest = sum(side[x] << j for j, x in enumerate(after))
            groups[dest].append((prev, side[u] ^ side[v]))
        nxt = {}
        for cap, prob in enumerate(pmfs[i]):
            if prob == 0:
                continue
            for costs, mass in states.items():
                key = tuple(min(costs[j] + cut * cap for j, cut in group) for group in groups)
                nxt[key] = nxt.get(key, 0) + mass * prob
                if len(nxt) > max_states:
                    raise MemoryError("too many frontier states")
        states = nxt
        boundary = after
        peak = max(peak, len(states))
    result = dict(sorted((key[0], mass) for key, mass in states.items()))
    return (result, {"width": width, "peak_states": peak}) if return_stats else result
