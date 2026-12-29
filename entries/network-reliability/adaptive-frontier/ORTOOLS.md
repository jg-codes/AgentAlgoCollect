# Same-output comparison with an OR-Tools flow kernel

## Measured results

**bucket** had the lowest PAR-2 in this experiment. Cases completed by method were bucket 15/20, uncapped 15/20, ortools 10/20, adaptive 8/20.

Different solver families returned matching exact distributions on 10 cases. Only one family returned an answer on 5 cases. No method finished on 5 cases.

| Method | Cases completed | Calls completed | Timeouts | Limits | PAR-2 ms |
|---|---:|---:|---:|---:|---:|
| bucket | 15/20 | 45/60 | 12 | 3 | 764.210 |
| uncapped | 15/20 | 45/60 | 12 | 3 | 779.212 |
| ortools | 10/20 | 30/60 | 30 | 0 | 1524.145 |
| adaptive | 8/20 | 24/60 | 36 | 0 | 1863.022 |

### Pairwise comparisons

Only cases where both methods completed every round qualify. For each case, take the median of B’s elapsed time divided by A’s in matching rounds. A ratio above unity favors A. Each case then carries equal weight. The compared subsets differ, so a ratio can favor a method with lower coverage.

| A | B | Shared cases | A wins | B wins | Ties | Geometric mean | Median |
|---|---|---:|---:|---:|---:|---:|---:|
| bucket | uncapped | 15 | 11 | 4 | 0 | 1.257× | 1.057× |
| bucket | ortools | 10 | 8 | 2 | 0 | 3.946× | 4.348× |
| bucket | adaptive | 8 | 6 | 2 | 0 | 3.215× | 1.986× |
| uncapped | ortools | 10 | 8 | 2 | 0 | 3.589× | 4.173× |
| uncapped | adaptive | 8 | 6 | 2 | 0 | 2.940× | 1.912× |
| ortools | adaptive | 8 | 3 | 5 | 0 | 1.184× | 0.835× |

**Exploratory sensitivity.** The bucket versus OR-Tools ratio draws on 3 distinct topologies (Abilene, Geant2001, Janetbackbone). Removing each of these topologies in turn gives geometric means from 2.593× to 6.341×. This range describes sensitivity to the sample. It has no confidence level and omits cases either method failed to solve.

### Median milliseconds by case

A timed-out round is T, a resource limit L and a successful round S. Only complete sets show a median. The output column groups both bucket variants into one family. A match can involve shared preprocessing.

| Scenario | Terminals | Reduced edges | bucket | uncapped | ortools | adaptive | Output |
|---|---:|---:|---:|---:|---:|---:|---|
| Abilene/2/far | 0→3 | 11 | 1.872 | 2.117 | 2.841 | 2.382 | match |
| Abilene/2/hubs | 4→6 | 1 | 1.527 | 1.651 | 0.955 | 0.974 | match |
| Abilene/3/far | 0→3 | 11 | 3.346 | 3.536 | 65.027 | 5.977 | match |
| Abilene/3/hubs | 4→6 | 1 | 1.899 | 1.791 | 1.251 | 0.983 | match |
| Geant2001/2/far | 0→4 | 19 | 4.524 | 6.343 | 47.112 | 1170.208 | match |
| Geant2001/2/hubs | 3→2 | 17 | 3.222 | 3.320 | 135.146 | T/T/T | match |
| Geant2001/3/far | 0→4 | 19 | 26.671 | 102.741 | T/T/T | T/T/T | bucket only |
| Geant2001/3/hubs | 3→2 | 17 | 7.005 | 5.369 | T/T/T | T/T/T | bucket only |
| Janetbackbone/2/far | 0→21 | 13 | 4.420 | 5.099 | 6.000 | 18.260 | match |
| Janetbackbone/2/hubs | 11→13 | 6 | 3.243 | 3.296 | 4.958 | 6.922 | match |
| Janetbackbone/3/far | 0→21 | 13 | 18.081 | 24.828 | 195.299 | T/T/T | match |
| Janetbackbone/3/hubs | 11→13 | 6 | 4.665 | 4.580 | 34.306 | 26.828 | match |
| BtNorthAmerica/2/far | 0→4 | 56 | T/T/T | T/T/T | T/T/T | T/T/T | none |
| BtNorthAmerica/2/hubs | 12→1 | 51 | T/T/T | T/T/T | T/T/T | T/T/T | none |
| BtNorthAmerica/3/far | 0→4 | 56 | T/T/T | T/T/T | T/T/T | T/T/T | none |
| BtNorthAmerica/3/hubs | 12→1 | 51 | L/L/L | L/L/L | T/T/T | T/T/T | none |
| Dfn/2/far | 0→31 | 32 | 77.101 | 296.198 | T/T/T | T/T/T | bucket only |
| Dfn/2/hubs | 44→43 | 27 | 10.253 | 11.470 | T/T/T | T/T/T | bucket only |
| Dfn/3/far | 0→31 | 32 | T/T/T | T/T/T | T/T/T | T/T/T | none |
| Dfn/3/hubs | 44→43 | 27 | 103.769 | 107.477 | T/T/T | T/T/T | bucket only |

## What was compared

All methods must compute the entire distribution of maximum flow across random edge
capacities. A single call to [Google OR-Tools SimpleMaxFlow](https://developers.google.com/optimization/flow/maxflow) computes a
deterministic flow. Here the **ortools** arm runs our own state-space decomposition
around that kernel, with antiparallel directed arcs and integer probability weights.
Results include the Python wrapper and give no standalone ranking of flow libraries.

**Bucket** minimizes random cut tables using variable elimination. It caps partial
costs at the smaller of the two maximum incident terminal capacities. **Uncapped**
uses exactly the same implementation with a vacuous bound, the sum of all maximum
edge capacities. This isolates the effect of saturation within that implementation.
A result from both variants alone does not count as independent agreement.

**Adaptive** is the initial pilot algorithm, timed again here under the same protocol.
It can restart with the mincost implementation after a guard trips. The driver
does not log the chosen backend. All arms include conditional trimming and
series/parallel reduction. For further context see the [first follow-up](SCALE.md).

## Scope and reproducibility

The [runner](bench/compare_ortools.py) uses the [same public graphs](bench/SOURCES.md)
and synthetic edge laws as the first follow-up. Suffix /2 denotes binary capacities
and /3 ternary. Far pairs start at the first node and end at a most distant node.
Hubs are the highest-degree pair. Both rules break ties by smallest node ID.
Scenarios share topologies and synthetic parameters. They do not form independent
samples of infrastructure reliability.

Each case has 3 randomized method-order rounds. Each call gets one
logical CPU, a fresh process, a 1.5 s timer and a 512 MiB address-space cap.
The timed region covers preprocessing and solving and excludes process startup
and result checking. Each failed call contributes 3000 ms to PAR-2,
the average penalized time across calls. A case requires all rounds to finish.
No ratio uses a timeout as an observed duration.

[Runner stamp](evidence/ortools/stamp.json) reports x86_64, Linux,
6 CPUs visible, 8 GiB rounded memory, and Python
3.12.16. NetworkX 3.7 and [OR-Tools 9.15.6755](https://github.com/google/or-tools/releases/tag/v9.15) are pinned in
the benchmark requirements. Neither external reproduction nor complete baseline
coverage has been established. [Xu et al.](https://doi.org/10.1016/j.ress.2026.113052) were not evaluated.

## Machine-checked evidence

Run `python ort_report.py --check` to validate the [CSV](evidence/ortools/ortools.csv)
and regenerate the comparison in memory. The checker verifies input dimensions,
terminals, complete rounds, normalized rational probabilities and equality of
successful outputs. It also checks overlapping far-pair answers against the
previous study. A solo result can still be wrong. Use `python ort_report.py --write`
to rebuild this page or `python ort_report.py --csv PATH` to compare a fresh run
against the archive without changing the report.
