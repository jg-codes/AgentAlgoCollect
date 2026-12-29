"""Cross-check the frontier algorithm against independent max-flow enumeration."""

import random
from fractions import Fraction as F

import networkx as nx
import pytest
from frontier import frontier_distribution
from msreliability import brute_force_distribution, series_parallel_reduce


def _positive(dist):
    # The reference may retain zero-probability capacity levels.
    return {d: p for d, p in dist.items() if p != 0}


@pytest.mark.parametrize("seed", range(16))
def test_exact_enumeration(seed):
    rng = random.Random(seed)
    n = 3 + seed % 4
    m = min(n * (n - 1) // 2, n + 1)
    g = nx.gnm_random_graph(n, m, seed=seed)
    for i, (u, v) in enumerate(g.edges):
        weights = [rng.randrange(4) for _ in range(2 + (seed + i) % 2)]
        weights[-1] += 1
        g[u][v]["pmf"] = [F(x, sum(weights)) for x in weights]
    s, t = rng.sample(list(g), 2)
    oracle = _positive(brute_force_distribution(g, s, t))
    assert sum(oracle.values()) == 1
    assert frontier_distribution(g, s, t) == oracle
    assert frontier_distribution(g, t, s) == oracle
    assert frontier_distribution(series_parallel_reduce(g, s, t), s, t) == oracle


def test_nonuniform_capacity_ranges_and_permuted_edges():
    g = nx.Graph()
    p = [F(3, 5), F(2, 5)]
    q = [F(1, 4), F(1, 4), F(1, 4), F(1, 4)]
    g.add_edge("s", 1, law=q)
    g.add_edge("s", (2, 3), law=p)
    g.add_edge(1, (2, 3), law=[F(1, 2), 0, F(1, 2)])
    g.add_edge(1, "t", law=p)
    g.add_edge((2, 3), "t", law=q)
    oracle = _positive(brute_force_distribution(g, "s", "t", pmf="law"))
    h = nx.Graph()
    h.add_edges_from(reversed(list(g.edges(data=True))))
    assert frontier_distribution(h, "s", "t", pmf="law") == oracle
    assert frontier_distribution(g, "s", "t", pmf="law") == oracle


def test_disconnected_and_irrelevant_components():
    g = nx.Graph()
    g.add_edge("s", "x", pmf=[0, 1])
    g.add_edge("y", "t", pmf=[0, 1])
    dist, stats = frontier_distribution(g, "s", "t", return_stats=True)
    assert dist == {0: 1}
    assert stats == {"width": 0, "peak_states": 1}
    g.add_edge("x", "y", pmf=[0.6, 0.4])
    g.add_edge(10, 11, pmf=[0.1, 0.2, 0.7])
    g.add_edge("s", "s", pmf=[0, 0, 1])
    assert frontier_distribution(g, "s", "t") == pytest.approx({0: 0.6, 1: 0.4})


def test_pendant_clique_does_not_change_flow():
    g = nx.complete_graph(5)
    g.add_edge(0, 5)
    for _, _, attrs in g.edges(data=True):
        attrs["pmf"] = [F(1, 2), F(1, 2)]
    answer, stats = frontier_distribution(g, 0, 5, return_stats=True)
    assert answer == {0: F(1, 2), 1: F(1, 2)}
    assert stats["peak_states"] >= 1


def test_limits_raise_without_silently_truncating():
    g = nx.path_graph(3)
    nx.set_edge_attributes(g, [F(1, 2), F(1, 2)], "pmf")
    with pytest.raises(MemoryError):
        frontier_distribution(g, 0, 2, max_width=0)
    with pytest.raises(MemoryError):
        frontier_distribution(g, 0, 2, max_states=1)
    with pytest.raises(ValueError):
        frontier_distribution(g, 0, 2, max_states=0)
    with pytest.raises(ValueError):
        frontier_distribution(g, 0, 2, max_width=-1)
    assert frontier_distribution(g, 0, 2) == {0: F(3, 4), 1: F(1, 4)}


def test_invalid_inputs():
    g = nx.Graph()
    g.add_edge(1, 2, pmf=[1, 1])
    with pytest.raises(ValueError):
        frontier_distribution(g, 1, 2)
    with pytest.raises(nx.NodeNotFound):
        frontier_distribution(g, 1, 3)
    with pytest.raises(nx.NetworkXError):
        frontier_distribution(g, 1, 1)
    for bad in (nx.DiGraph(g), nx.MultiGraph(g)):
        with pytest.raises(nx.NetworkXNotImplemented):
            frontier_distribution(bad, 1, 2)
