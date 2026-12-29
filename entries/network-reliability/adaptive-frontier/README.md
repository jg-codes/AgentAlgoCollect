# Adaptive frontier for exact flow distributions

## Problem

For each feasible demand, how likely is a network to carry at least that much flow?
The solver computes the complete probability distribution of maximum flow between
two terminals, assuming independent integer capacities on undirected edges.

## What changed when we tested stronger alternatives

The [expanded experiment](ORTOOLS.md) favored bucket elimination over the pilot
winner on the topology sample by completion count. See the [literature comparison
and numerical check](COMPARISONS.md) for what remains untested.

## Measured pilot result

**10.56× geometric mean of paired median speed ratios against mincost on 12 generated cases.** Across all timed calls on those cases, trim-frontier
took 116.472 ms and adaptive took 123.702 ms.
Adaptive used 6.21% more total time than the fastest aggregate comparator.
The headline gives each case equal weight. The sum emphasizes expensive cases.

| Comparator | Ratio | Adaptive wins | Total ms | No pendant | Pendant only |
|---|---:|---:|---:|---:|---:|
| trim-frontier | 1.286× | 10/12 | 116.472 | 1.342× | 1.132× |
| adaptive | 1.000× | — | 123.702 | 1.000× | 1.000× |
| frontier | 2.819× | 9/12 | 307.420 | 1.128× | 44.009× |
| trim-max | 6.706× | 12/12 | 3055.554 | 10.207× | 1.902× |
| trim-mincost | 9.515× | 12/12 | 3628.125 | 14.436× | 2.724× |
| mincost | 10.559× | 12/12 | 3632.739 | 13.489× | 5.064× |
| max | 21.644× | 12/12 | 4254.689 | 9.328× | 270.374× |

The ratio divides each comparator's elapsed time by adaptive's within the same
case and round. Values above unity favor adaptive. We take the median across
5 rounds, then the geometric mean across cases. Wins count cases whose
median favors adaptive. The final columns separate 9 non-pendant and
3 pendant cases. No case is excluded from the headline. Total time is
the sum of timed calls on additional cases, excluding development, warm-up,
garbage collection before calls, verification and I/O.

| Additional case | mincost | frontier | trim-frontier |
|---|---:|---:|---:|
| pendant0 | 5.292× | 50.611× | 1.387× |
| cycle0 | 5.212× | 1.552× | 2.231× |
| wheel0 | 13.937× | 0.908× | 1.011× |
| ladder0 | 16.347× | 0.985× | 1.186× |
| pendant1 | 5.491× | 50.330× | 1.215× |
| cycle1 | 5.583× | 1.459× | 1.979× |
| wheel1 | 35.411× | 1.031× | 0.913× |
| ladder1 | 65.201× | 1.089× | 1.033× |
| pendant2 | 4.468× | 33.462× | 0.861× |
| cycle2 | 3.908× | 1.328× | 1.952× |
| wheel2 | 13.808× | 0.892× | 1.122× |
| ladder2 | 17.903× | 1.100× | 1.294× |

**Setup.** Python 3.12, NetworkX 3.7, Single logical CPU on the pilot runner (x86_64, Linux, follow-up stamp). Budget of 12 min overall replay job, no per-instance cutoff. The reference uses
series_parallel_reduce followed by capacity_distribution(flow='mincost') at c52cc752651af696bd5d7baaddedefaad85fff61. The same runner executes all arms in shuffled order after warm-up.
The historical pilot did not record its own hardware stamp. The separate
[follow-up stamp](evidence/scale/stamp.json) describes the runner at a later time.

**Selection.** The [generator](bench/hunt.py) defines 5 development cases
covering the bridge, series, ladder, clique and pendant examples. It scores all
7 recipes and saves the [winner](evidence/pilot/frozen.json) before
timing every additional case. Seed 3584932929 fixes shuffled edges and rational
probabilities on cycles, ladders, wheels and cliques attached by a single vertex.
The cycles reduce to a single edge and serve as controls for dispatch overhead.
The pilot retains all families, including those seen during development.

**Checks.** All 595 [raw timing records](evidence/pilot/pairs.csv) carry a positive duration and
a successful exact distribution comparison to the reference. The driver also
checks unit mass. The rows contain equality flags, not independent certificates.
[Enumeration tests](bench/check_frontier.py) separately exercise the frontier core.
See [SCALE.md](SCALE.md) for additional comparisons outside this pilot.

## Method and argument

A block attached at only one vertex cannot participate in a simple terminal path.
Adaptive removes such blocks on selected graphs, applies series and parallel
reduction, and handles trivial results directly. Otherwise it scans edges in
breadth-first order and retains the minimum partial cut cost for every labeling
of the current boundary. When a vertex has no unprocessed incident edges, minimizing
over its label is exact. Independent capacities permit merging identical cost
vectors by adding probability. The last cost is the maximum flow by min-cut
duality. Resource limits trigger a restart with mincost. The argument concerns
the static model and does not address queueing delays or correlated closures.

## Reproduce

Run `bash bench/reproduce.sh` from this entry. To check the archived measurements
alone, run `python report.py --check`. The latter checks completeness and recomputes
the selection, direct pairwise ratios and totals. It uses direct per-round ratios
even where the original summary contains a quotient of aggregate scores.

Use Linux x86-64 with Python 3.12. To include both follow-ups, run
`bash bench/reproduce.sh all`. Set `RESULTS_DIR` to an empty directory to retain
raw output. An optional `REFERENCE_DIR` can point at a local checkout of the pinned
reference. The same hashes are checked for local and downloaded sources.

Archived pilot evidence is unchanged. The replay driver has local imports, a fixed
recipe list, formatting changes and no proposal interface. Its source hash differs
from the archived driver. Run `python report.py --pilot PATH` on a fresh output
directory to audit that run. Report a changed winner or slower replay separately.

## Limits

- Exploratory synthetic suite with recurring graph families and no blind external test.
- The reference shares preprocessing with the candidate. Timing flags alone do not independently establish correctness.
- The case-weighted and total-time rankings differ. Memory was not measured in this pilot.
- Pilot hardware description uses a later stamp from the same runner.
- No comparison against all competing implementations or claim of a runtime record.

## Prior work

The [public reference](https://github.com/jg-codes/msreliability/tree/c52cc752651af696bd5d7baaddedefaad85fff61) implements state-space decomposition.
[All-level enumeration](https://arxiv.org/abs/2107.13665) is a relevant alternative. [Bucket elimination](https://arxiv.org/abs/1302.3572)
is a general framework for a further comparator. [Small-treewidth connectivity](https://arxiv.org/abs/1712.09692)
addresses binary reachability. These sources do not establish a common speed ranking.

Draft pending human sign-off. AI assistance and open review criteria appear in
[entry.yaml](entry.yaml).
