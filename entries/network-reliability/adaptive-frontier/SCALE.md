# Follow-up on generated cases and public topologies

## Measured outcomes

On the topology scenarios, **bucket** had the lowest PAR-2 (913.044 ms).
Complete cases by method were adaptive 4/10, mincost 3/10, mbat 3/10, bucket 7/10. These results apply to the bundled
Python implementations under this budget.

Across all cases, 195/264 calls returned a distribution. Different
methods agreed exactly on 16 cases. On 3 cases only one
method produced a result, and 3 cases had no result. A repeated
answer from a single method provides no cross-method check.

| Method | Cases completed | Calls completed | Timeouts | Limits | PAR-2 ms |
|---|---:|---:|---:|---:|---:|
| adaptive | 16/22 | 48/66 | 18 | 0 | 873.568 |
| mincost | 15/22 | 45/66 | 21 | 0 | 1054.610 |
| mbat | 15/22 | 45/66 | 21 | 0 | 986.587 |
| bucket | 19/22 | 57/66 | 9 | 0 | 415.991 |

A completed case requires all 3 attempts by the method to finish. PAR-2
is the mean across all **calls**. Each timeout or resource limit contributes
twice the 1.5 s deadline (3000 ms). Smaller is better. The tables
show median elapsed milliseconds only for fully completed cases. Otherwise
each round is marked T for timeout, L for a resource limit or S for success.
No speed ratio is inferred from censored observations.

A match means at least two methods returned the same complete probability
distribution. They can share preprocessing or a fallback. Agreement gives
a consistency check within this study, with no external replication implied.
Reduced edges count the common conditional trimming and series/parallel
reduction used for adaptive, bucket and MBAT. Mincost uses series/parallel
reduction alone.

### Historical topologies with synthetic capacities

| Method | Cases completed | Calls completed | Timeouts | Limits | PAR-2 ms |
|---|---:|---:|---:|---:|---:|
| adaptive | 4/10 | 12/30 | 18 | 0 | 1918.679 |
| mincost | 3/10 | 9/30 | 21 | 0 | 2239.776 |
| mbat | 3/10 | 9/30 | 21 | 0 | 2167.023 |
| bucket | 7/10 | 21/30 | 9 | 0 | 913.044 |

| Case | Nodes/edges | Terminals | Reduced edges | adaptive | mincost | mbat | bucket | Output |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| Abilene/2 | 11/14 | 0→3 | 11 | 2.149 | 90.529 | 5.641 | 2.186 | match |
| Abilene/3 | 11/14 | 0→3 | 11 | 7.686 | T/T/T | 297.579 | 3.605 | match |
| Geant2001/2 | 27/38 | 0→4 | 19 | 1153.398 | 1172.050 | T/T/T | 5.162 | match |
| Geant2001/3 | 27/38 | 0→4 | 19 | T/T/T | T/T/T | T/T/T | 28.037 | bucket only |
| Janetbackbone/2 | 28/43 | 0→21 | 13 | 19.635 | 138.090 | 358.228 | 5.252 | match |
| Janetbackbone/3 | 28/43 | 0→21 | 13 | T/T/T | T/T/T | T/T/T | 19.645 | bucket only |
| BtNorthAmerica/2 | 33/70 | 0→4 | 56 | T/T/T | T/T/T | T/T/T | T/T/T | none |
| BtNorthAmerica/3 | 33/70 | 0→4 | 56 | T/T/T | T/T/T | T/T/T | T/T/T | none |
| Dfn/2 | 51/80 | 0→31 | 32 | T/T/T | T/T/T | T/T/T | 64.960 | bucket only |
| Dfn/3 | 51/80 | 0→31 | 32 | T/T/T | T/T/T | T/T/T | T/T/T | none |

The [source and conversion notes](bench/SOURCES.md) describe the purposive sample.
For each graph, the source is the first numbered vertex. Its sink is a vertex
at maximum hop distance with ties broken by the smallest ID. The suffix /2
uses probabilities (0.1, 0.9) on capacities (0, 1). The suffix /3 uses
(0.1, 0.2, 0.7) on (0, 1, 2). The model assumes independent edges. These
are simulations of capacity uncertainty on real graph structures. They
provide no evidence about observed outages or recovery.

### Generated cases reused from the pilot

| Method | Cases completed | Calls completed | Timeouts | Limits | PAR-2 ms |
|---|---:|---:|---:|---:|---:|
| adaptive | 12/12 | 36/36 | 0 | 0 | 2.642 |
| mincost | 12/12 | 36/36 | 0 | 0 | 66.971 |
| mbat | 12/12 | 36/36 | 0 | 0 | 2.891 |
| bucket | 12/12 | 36/36 | 0 | 0 | 1.779 |

| Case | Nodes/edges | Terminals | Reduced edges | adaptive | mincost | mbat | bucket | Output |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| extra/pendant0 | 7/12 | 1→6 | 1 | 0.668 | 4.483 | 1.718 | 1.379 | match |
| extra/cycle0 | 6/6 | 0→3 | 1 | 0.451 | 4.095 | 1.547 | 1.242 | match |
| extra/wheel0 | 5/8 | 1→3 | 8 | 3.160 | 30.779 | 2.181 | 2.135 | match |
| extra/ladder0 | 8/10 | 0→7 | 8 | 2.270 | 22.832 | 2.178 | 1.840 | match |
| extra/pendant1 | 7/12 | 1→6 | 1 | 0.668 | 4.377 | 1.611 | 1.333 | match |
| extra/cycle1 | 7/7 | 0→3 | 1 | 0.559 | 4.712 | 1.713 | 1.321 | match |
| extra/wheel1 | 5/8 | 1→3 | 8 | 12.684 | 426.155 | 7.487 | 2.530 | match |
| extra/ladder1 | 8/10 | 0→7 | 8 | 4.256 | 235.933 | 8.165 | 3.129 | match |
| extra/pendant2 | 7/12 | 1→6 | 1 | 0.572 | 4.604 | 1.673 | 1.456 | match |
| extra/cycle2 | 8/8 | 0→3 | 1 | 0.441 | 4.100 | 1.990 | 1.344 | match |
| extra/wheel2 | 5/8 | 1→3 | 8 | 3.089 | 29.316 | 2.101 | 1.713 | match |
| extra/ladder2 | 8/10 | 0→7 | 8 | 2.099 | 20.974 | 1.942 | 1.591 | match |

The generator uses seed 3584932929. These cases recur from the
[pilot](README.md) and do not provide an independent generalization test.

## Protocol and limitations

The [runner](bench/scale.py) randomizes method order within each round and
forks a fresh process for each call. Every call runs on a single logical CPU
with a 1.5 s wall-clock timer and a 512 MiB address-space cap. The
[coarse hardware stamp](evidence/scale/stamp.json) reports Linux,
x86_64, 6 CPUs visible, 8 GiB rounded
memory and Python 3.12.16. NetworkX is pinned to 3.7.
The timer includes preprocessing and solving. It excludes process startup,
collection before the timed call, output checks and serialization. A limit
can reflect a solver guard or allocation failure. Per-process measurement
differs from the pilot, so the two timing sets should remain separate.

- [Adaptive](bench/hunt.py) conditionally discards irrelevant blocks and
  uses the frontier calculation with a fallback to mincost. The CSV does
  not record which backend produced a particular result.
- [Mincost](https://github.com/jg-codes/msreliability/tree/c52cc752651af696bd5d7baaddedefaad85fff61) uses the pinned implementation of state-space
  decomposition and a minimum-cost maximum flow.
- [MBAT](bench/mbat.py) is a local adaptation of [Yeh's algorithm](https://doi.org/10.1016/j.ress.2022.108623).
  It uses cached integer weights and custom cut or flow kernels.
- [Bucket](bench/elimination.py) applies [bucket elimination](https://arxiv.org/abs/1302.3572)
  to random cut tables. Its variable order, state storage and integer
  probability arithmetic differ from the frontier method.
- [Xu et al.](https://doi.org/10.1016/j.ress.2026.113052) describe a relevant all-level calculation of the
  capacity distribution. It was not run. This comparison therefore
  cannot establish a field-wide performance record.

See the [same-output OR-Tools extension](ORTOOLS.md) for a separate experiment.

## Machine-checked evidence

Run `python scale_report.py --check` from this entry. The checker reads the
[raw rows](evidence/scale/scale.csv), verifies the expected cases, topology
sizes and terminals, repeated method coverage, probability signs, exact
normalization and equality across all successful calls. It recomputes every
timing table. A solo output passes internal checks only. The checker does
not certify a solver's mathematical correctness.

Use `python scale_report.py --csv PATH` to audit a fresh run without changing
the archived report. The replay check compares case metadata and every
distribution available in both files. Use `python scale_report.py --write`
to regenerate this file from the archive.
