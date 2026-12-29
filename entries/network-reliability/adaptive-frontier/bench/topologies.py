"""Rebuild networks.json from pinned TopoHub data. Python 3 standard library."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

REVISION = "7a6cc7f6bdddad87ea3e63c4d73dcb3ca14f98cb"
REPO = "piotrjurkiewicz/topohub"
SHA256 = {
    "Abilene": "ea89a1d468cd24274251e7f69375c2de8774e93cb7853bc77cfd60ecb4a73b66",
    "Geant2001": "8974bc1c1f1349d6602db18327264c5d30a7a9b13bec11aee33e164f0fadcabc",
    "Janetbackbone": "f3b0b0fd40beaa8f064f45d3973a39018e8ebc1ba2f55be8e6c01ee41ffa4ac4",
    "BtNorthAmerica": "61230f1902940e67d3a98d8f5ec378ef49e343aaeefc25b7b2ecabd8a7a206be",
    "Dfn": "55391878e1c28e32e0fcbf82faf40cabc55b6d024d693f286eeec4e06fc0d39a",
}


def read_topology(name, source_dir=None):
    filename = name + ".json"
    path = f"{REVISION}/data/topozoo/{filename}"
    if source_dir is None:
        with urlopen(f"https://raw.githubusercontent.com/{REPO}/{path}", timeout=30) as f:
            raw = f.read()
    else:
        raw = (Path(source_dir) / filename).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SHA256[name]:
        raise ValueError(f"{name}: source SHA-256 mismatch")
    data = json.loads(raw)
    if data["directed"]:
        raise ValueError(f"{name}: unexpected directed graph")
    original_ids = sorted(int(n["id"]) for n in data["nodes"])
    index = {x: i for i, x in enumerate(original_ids)}
    if not index or len(index) != len(original_ids):
        raise ValueError(f"{name}: missing or duplicate node IDs")
    nodes = set(index.values())
    edges = set()
    adjacency = {u: set() for u in nodes}
    for e in data["edges"]:
        u, v = sorted([index[int(e["source"])], index[int(e["target"])]])
        if u != v:
            edges.add((u, v))
            adjacency[u].add(v)
            adjacency[v].add(u)
    visited = {0}
    queue = [0]
    while queue:
        for v in adjacency[queue.pop()] - visited:
            visited.add(v)
            queue.append(v)
    if visited != nodes:
        raise ValueError(f"{name}: disconnected")
    return {
        "edges": sorted(edges),
        "nodes": len(nodes),
        "original_ids": original_ids,
        "source": f"https://github.com/{REPO}/blob/{path}",
        "sha256": SHA256[name],
        "original_edge_count": len(data["edges"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-dir", type=Path, help="directory with the original five JSON files"
    )
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("networks.json"))
    args = parser.parse_args()
    networks = {name: read_topology(name, args.source_dir) for name in SHA256}
    output = (
        "{\n"
        + ",\n".join(
            "  " + json.dumps(name) + ": " + json.dumps(net) for name, net in networks.items()
        )
        + "\n}\n"
    )
    args.output.write_bytes(output.encode("utf-8"))
    for name, net in networks.items():
        print(
            f"{name}: {net['nodes']} nodes, {len(net['edges'])} unique edges "
            f"from {net['original_edge_count']} source edges, connected"
        )


if __name__ == "__main__":
    main()
