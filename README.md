# AgentAlgoCollect

**What changed, compared with what, and can another team reproduce it?**

A lower cost can come from a better starting solution, more compute or a change to the algorithm.
We keep the code, measurements and limits of each claim together so a reader can tell them apart.
Failed comparisons stay in the registry.

| Start here | What you can do |
|---|---|
| [Review a result](#registry) | Trace a claim from the table to its inputs, baseline and evidence. |
| [Run a worked example](methods/warm-start-attribution/) | Separate inherited gains from search gains with four matched runs. Python only. |
| [Inspect a failed experiment](entries/combinatorial-optimization/ihtp-warm-starts/) | See how a promising historical result reversed on fresh hospital timetables. |
| [Contribute](CONTRIBUTING.md) | Report a failed replay, add a benchmark, test a proposal or submit a result. |
| [Use the registry from an agent](AGENTS.md) | List entries, commands, limitations and missing checks in JSON. |

A **proposal** states a test before it has a result. A **candidate** passes the minimum checks
for its track. A **negative** result passed the same checks and missed its target. A
**confirmed** result also needs independent evidence. These labels describe research evidence.
They carry no production guarantee.

## How to read an entry

Start with the question and its failure condition. Look at the strongest comparison the
authors ran and the alternatives they left out. A result can be measured, machine-checked or
argued. For executable methods, compare the cost of obtaining the input as well as the cost of
improving it. Read the limitations before reusing a number.

[The protocol](PROTOCOL.md) gives separate standards for theory, applied algorithms and
engineering. The **Gate** column counts criteria with linked evidence. Criteria differ by track.

## Registry

<!-- registry:start -->
### Problems

| Problem | Domain | Benchmarks | Open dimensions | Evaluator | Entries |
|---|---|---|---|---|---|
| [Integrated Healthcare Timetabling Problem](problems/combinatorial-optimization/ihtp.yaml) | combinatorial-optimization | ihtp, ihtp-paired-starts | quality, robustness, efficiency, verifiability | no | 1 |
| [Signed autoconvolution constant (third autocorrelation inequality, signed variant)](problems/extremal-math/signed-autoconvolution-constant.yaml) | extremal-math | optimization-constants-table | verifiability, quality | no | 1 |
| [Refuting counting arguments hidden in clausal form](problems/sat-pb/hidden-counting-in-clauses.yaml) | sat-pb | gbd-relativized-pigeon-hole, perturbed-relativized-pigeonhole, pb-competition-2025 | robustness, generality, verifiability, speed | yes | 3 |

### Benchmarks

| Benchmark | Domain | Kind | Measures | Protocol |
|---|---|---|---|---|
| [IHTP with paired starting schedules](benchmarks/combinatorial-optimization/ihtp-paired-starts.yaml) | combinatorial-optimization | own | hard violations; change in weighted penalty at a fixed CPU limit | Match input, start, seed and compute. Average paired savings over seeds within each case, then across cases. Charge failed runs the starting cost and report failures. |
| [IHTC 2024 hospital timetabling instances](benchmarks/combinatorial-optimization/ihtp.yaml) | combinatorial-optimization | public-suite | hard constraint violations; weighted penalty (lower is better) | Require zero violations under the official validator. Compare schedules per instance. For solver comparisons, match starts, seeds, hardware, threads and CPU limits. |
| [MIPLIB 2017](benchmarks/combinatorial-optimization/miplib-2017.yaml) | combinatorial-optimization | public-suite | instances solved within the time limit; time to optimality; gap to best known | Instances are tagged easy (solved within one hour by an out-of-the-box solver), hard or open. |
| [OR-Library](benchmarks/combinatorial-optimization/or-library.yaml) | combinatorial-optimization | public-suite | objective value; gap to best known; time to best solution | None fixed by the library; state limits, hardware and the best-known values used. |
| [Crowdsourced table of optimization constants (Tao et al.)](benchmarks/extremal-math/optimization-constants-table.yaml) | extremal-math | public-suite | best certified lower bound; best certified upper bound; verification status (asterisk) | A bound counts when its certificate is replayed; the table marks rows awaiting an independent replay with an asterisk. Bounds are recorded as histories; see the repository's CONTRIBUTING.md. |
| [kvpress evaluation suite and leaderboard](benchmarks/machine-learning/kvpress-evaluation.yaml) | machine-learning | public-suite | task accuracy at a given compression ratio; peak memory; total time | See evaluation/README.md in the repository; state model, dataset, context length and compression ratio. |
| [GBD family relativized-pigeon-hole](benchmarks/sat-pb/gbd-relativized-pigeon-hole.yaml) | sat-pb | public-suite | instances solved within the time limit; PAR-2 score; proof or certificate produced | Per the SAT Competition year the instances come from; state the limit used. |
| [Pseudo-Boolean Competition 2025](benchmarks/sat-pb/pb-competition-2025.yaml) | sat-pb | public-suite | instances solved within the time limit; certificate validated by VeriPB | Sequential solvers: 1 h CPU time and 31 GB RAM per job. Certificates in VeriPB format. |
| [Relativized pigeonhole with forbidden options](benchmarks/sat-pb/perturbed-relativized-pigeonhole.yaml) | sat-pb | own | instances refuted within the time limit; certificate verified | 60 s per instance in the first use; 15% of pigeon-place and place-hole options forbidden, clause order shuffled. |
| [SAT Competition 2025](benchmarks/sat-pb/sat-competition-2025.yaml) | sat-pb | public-suite | instances solved within the time limit; PAR-2 score | Limits and scoring are set in the competition rules; state the ones used. |

### Results: theory

No entries yet.

### Results: applied

| Entry | Status | Dimensions tested | Flagship result | Claims | Gate |
|---|---|---|---|---|---|
| [Does adaptive search beat SDU on hospital timetables?](entries/combinatorial-optimization/ihtp-warm-starts/) | negative | quality | 12 synthetic IHTP cases, strong starts, two seeds: 15.93% higher cost, 12 losses vs SDU-IMADA 7a3ed16 with warm-start adapter | 3 measured | 3/7 |
| [Counting where symmetry breaking fails: certified refutation of pigeonhole-type formulas](entries/sat-pb/cardinality-lifting/) | candidate | robustness, verifiability | Relativized pigeonhole, 15% of options forbidden at random (22 instances, 60 s): 22/22 refuted (max 2.01 s), all certified in a separate step vs BreakID + Kissat 4.0.4: 0/22 | 3 measured, 1 machine-checked, 2 argued | 3/7 |

### Results: engineering

No entries yet.

### Open proposals (no result yet)

| Proposal | Track | Planned benchmark | Refuted if |
|---|---|---|---|
| [Independent replays of published bound certificates](entries/extremal-math/certificate-replays/) | theory | Rows of extremal-math/optimization-constants-table that carry an asterisk or are pending a second party, plus public certificates not yet on the table | Our checker and the claimant's verifier disagree and our checker is shown to be wrong |
| [Does the hidden conditional-counting pattern occur in real-world instances?](entries/sat-pb/product-extension-in-practice/) | applied | Application tracks of recent SAT and pseudo-Boolean competitions; MIPLIB 0-1 models | The rule applies to under 1% of instances, or no instance changes outcome |
| [Evolutionary code search against a role-separated agent workflow, on the same evaluator](entries/sat-pb/search-process-comparison/) | applied | evaluators/sat-pb/hidden_counting_in_clauses.py, plus fresh seeds not seen during the search | Evolutionary search reaches an equal or higher score on fresh seeds in at least 2 of 3 runs |
<!-- registry:end -->

## Reproduce or challenge a claim

Use the reproduction command in the entry folder after reviewing the code. Record the revision,
machine class and exact outcome. A disagreement is especially useful when you can identify the
first input or intermediate value that differs. [Report an attempted replay](https://github.com/jg-codes/AgentAlgoCollect/issues/new?template=reproduction-report.md)
or see the [contribution guide](CONTRIBUTING.md).

## Use and credit

[Johannes Gast and contributors](GOVERNANCE.md) maintain the registry. A named contributor
takes responsibility for each entry and describes the work done by AI tools. See
[CITATION.cff](CITATION.cff) for citation details. Credit the original datasets, implementations
and starting solutions separately.

Code is licensed under [Apache-2.0](LICENSE). Keep [NOTICE](NOTICE) with redistributions.
Text and evidence are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Linked resources retain their own terms.
