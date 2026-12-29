"""Exploratory suite. Named public instance plus deterministic controls."""

from fractions import Fraction as F

import networkx as nx


def suite():
    G = nx.Graph()
    for u, v, weights in [
        (1, 2, [100, 200, 700]),
        (1, 3, [50, 100, 850]),
        (2, 3, [10, 190, 800]),
        (2, 4, [100, 150, 750]),
        (3, 4, [25, 75, 900]),
    ]:
        G.add_edge(u, v, pmf=[F(w, 1000) for w in weights])
    yield "Yeh-bridge", G, 1, 4
    for name, G, s, t in [
        ("series", nx.path_graph(9), 0, 8),
        ("ladder3", nx.ladder_graph(3), 0, 5),
        ("ladder4", nx.ladder_graph(4), 0, 7),
        ("wheel5", nx.wheel_graph(5), 1, 3),
        ("K4", nx.complete_graph(4), 0, 3),
        ("fan", nx.complete_bipartite_graph(2, 4), 0, 1),
        ("grid3", nx.grid_2d_graph(3, 3), (0, 0), (2, 2)),
    ]:
        for i, (u, v) in enumerate(G.edges):
            a, b = 1 + i % 3, 2 + i % 4
            G.edges[u, v]["pmf"] = [F(a, 16), F(b, 16), F(16 - a - b, 16)]
        yield name, G, s, t
