# Network data and reproduction

These are five historical telecommunications topology snapshots selected for their range of sizes. They are a purposive sample. They provide no measured failure probabilities, recovery times or empirical service levels. Any capacities, probabilities, independence assumptions, terminal pairs and thresholds added by an experiment are modeling choices. The results describe those scenarios only.

| TopoHub identifier | Vertices | Undirected edges |
|---|---:|---:|
| Abilene | 11 | 14 |
| Geant2001 | 27 | 38 |
| Janetbackbone | 28 | 43 |
| BtNorthAmerica | 33 | 70 |
| Dfn | 51 | 80 |

## Sources and changes

1. Simon Knight, Hung X. Nguyen, Nickolas Falkner, Rhys Bowden and Matthew Roughan, [The Internet Topology Zoo](https://doi.org/10.1109/JSAC.2011.111002), IEEE JSAC 29(9), 1765–1775, 2011. [Dataset](https://doi.org/10.25909/30153949) and [repository license](https://github.com/mroughan/InternetTopologyZoo/blob/main/LICENSE), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
2. Piotr Jurkiewicz, [TopoHub](https://doi.org/10.1016/j.softx.2023.101540), SoftwareX 24, 101540, 2023. These extracts use its [topozoo conversion, revision 7a6cc7f6bdddad87ea3e63c4d73dcb3ca14f98cb](https://github.com/piotrjurkiewicz/topohub/tree/7a6cc7f6bdddad87ea3e63c4d73dcb3ca14f98cb/data/topozoo). The repository notice is reproduced below.

Only the undirected adjacency is retained. The script sorts the original numeric IDs, renumbers them consecutively starting at zero, orders edge endpoints, removes self-loops, collapses duplicate pairs, and checks connectivity. None of the five converted input files required edge removal. Original TopoHub IDs can be recovered with `original_ids[new_id]`. Geographic, demand, distance and routing attributes were discarded. Every record includes a source permalink and the SHA-256 digest of its original JSON bytes.

## Rebuild

The supplied `networks.json` works offline. Run these commands in this directory to fetch the five pinned files and compare the reconstruction with the included file.

```sh
python3 topologies.py --output rebuilt.json
cmp rebuilt.json networks.json
```

Alternatively, place the five unaltered source JSON files in a directory under the exact identifiers above plus `.json` and add `--source-dir PATH`. The same hashes are checked in both modes. Keep these attributions with redistributed extracts.

## TopoHub repository notice

```text
MIT License

Copyright (c) 2023-2026 Piotr Jurkiewicz

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

