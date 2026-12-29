# Which result could this improve?

The best method in the [expanded experiment](ORTOOLS.md) was bucket elimination.
The comparison against the implementation built with OR-Tools is local.
The best published runtime for this precise model remains unresolved.

## What counts as a comparison

Given an undirected capacitated graph with independent edges and a fixed terminal pair,
return the probability of **every** maximum-flow value. All our implementations
use exact rational probabilities. A complete set of tail probabilities can be
converted to this output by successive differences. A single tail, the mean alone,
or boundaries without probabilities cannot substitute for this output.

| Reference | Output and evidence | What remains to test |
|---|---|---|
| [Xu et al., RESS, 113052](https://doi.org/10.1016/j.ress.2026.113052) | One-pass distribution and expected capacity. Authors report gains on their suite. | Closest recent target. No verified runnable implementation or matched timing in this entry. Verify assumptions, instances and precision before comparing. |
| [Yeh, RESS, 108623](https://doi.org/10.1016/j.ress.2022.108623) | All levels via enumeration. [Scale study](SCALE.md) uses our optimized adaptation of the [open preprint](https://arxiv.org/abs/2107.13665). | No author binary. The numerical check below applies to the preprint only. |
| [GE-MBAT, RESS, 110916](https://doi.org/10.1016/j.ress.2025.110916) | Targets vectors meeting a given demand. | An all-threshold implementation including every probability calculation would be needed. No runtime inferred. |
| [Google OR-Tools](https://developers.google.com/optimization/flow/maxflow) | Fixed-capacity flow solver inside our own probability calculation. See [measurements](ORTOOLS.md). | The wrapper and its box order affect the result. This comparison says nothing about the speed of the underlying flow kernel in isolation. |

Checked 2026-12-29. A record claim would require comparable reference programs,
published input distributions and terminals, independently verified outputs,
and a fixed protocol including the timeouts. A useful next test would reserve
unseen topologies before choosing the method. Timings on unrelated machines
in published tables are insufficient for a speed ratio.

## Independent check of a worked example

**Machine-checked.** [The preprint, Figure 1 and Table 1](https://arxiv.org/pdf/2107.13665v1#page=2)
specifies the bridge model. The two edges leaving the source and the two
entering the sink must all be at maximum capacity to carry the maximum total.
That condition suffices via the outer paths. The central edge is immaterial.
Multiply the four outer probabilities to recover the result printed by
`python bench/bridge_check.py`. Compare it with the entry for maximum demand
in [Table 6](https://arxiv.org/pdf/2107.13665v1#page=18). The figures differ.
This is a numerical discrepancy for the stated inputs. It does not establish a defect
in the algorithm or in the journal version.

Every [state](evidence/bridge/states.csv) was also solved independently with
IBM CPLEX Community Edition in a separate environment. Each edge has one signed
flow bounded in magnitude by its capacity. Internal vertices conserve flow.
The LP objective maximizes net outflow. Every objective matched direct cut
enumeration within the checker's numerical tolerance. The probabilities come
from integer sums. This is a correctness test with no CPLEX runtime claim.

The archive can be checked with standard Python. To repeat the optional LP solves
in an environment with the [recorded CPLEX version](evidence/bridge/environment.json),
run `python bench/bridge_check.py --cplex rerun.csv` and
`cmp rerun.csv evidence/bridge/states.csv`.

## Why the bucket variant can save work

**Argued.** Fix opposite source and sink labels. Each edge contributes its capacity
when its endpoints carry different labels. For each partial network, store the
joint distribution of minimum cut costs conditional on all remaining labels.
The bucket for a vertex combines the incident tables by adding costs and multiplying
integer masses on disjoint edge sets. Minimize over the removed label before merging
equal tables. This preserves the dependence between entries of each table.

The smaller sum of maximum incident capacities at either terminal bounds the
final minimum cut. All future costs are nonnegative. Clipping partial costs
at this bound commutes with capped addition and minimization, so identical
clipped tables can share a state. The [controlled comparison](ORTOOLS.md)
also runs the same code with a vacuous cap. It measures the effect of this
choice separately from the other implementation differences. Neither
schedule scales uniformly. Both can run out of time or states.
