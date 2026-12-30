# Did the algorithm improve the timetable, or did it inherit a better one?

**Keep the single solver.** With the same stronger starting schedules and CPU limit, our adaptive
search cost 15.93% more on average than the warm-start adaptation of SDU-IMADA. It lost on
all twelve fresh synthetic instances after averaging the two seeds within each case.

[Read the results](report.md) · [Check all 912 runs](evidence/runs.csv) · [Trace each historical start](evidence/input-credits.csv) · [Repeat the search](experiment/README.md)

## What we learned

We tested whether two short trials could tell us which search moves deserved the remaining
time. The adaptive rule barely changed average cost relative to a fixed mix. Both left room
for a stronger approach. Penalties for unscheduled elective patients accounted for 91.48%
of adaptive search’s excess points against adapted SDU. A direct test would hold staffing
and the starting schedule fixed and vary elective admission moves.

The historical comparison tells a different story. Across the 60 competition cases, later
starting files had already lowered total cost by 51,109 points. Adaptive search saved six
more points from the December 28 files in this timed test. An earlier development effort
had produced [six selected submissions](selected.md). The two figures answer different
questions and must stay separate.

## Check the evidence

From this directory on Linux with CPython 3.12 and assertions enabled, run

```sh
python3 -B bench/reproduce.py
```

The command recalculates both reports, checks all 180 historical starting records against
the run ledger, regenerates 12 cases and 24 starts, and verifies all 192 synthetic input
assignments. It runs offline. It cannot certify the schedules from their digests.
To generate new schedules and validate them, run `python3 -B experiment/replay.py full`.
The [experiment notes](experiment/README.md) give the pinned dependencies, costs and a short smoke test.

For machine-readable output, run `python3 -B bench/score.py --json`. To inspect differences by
starting file and solver with the [attribution tool](../../../methods/warm-start-attribution/), run

```sh
python3 -B bench/reproduce.py --pairs > paired.csv
python3 -B ../../../methods/warm-start-attribution/attribute.py paired.csv --reference sdu --jsonl
```

The 576 pairs reuse competition runs for two distinct comparisons. Keep snapshots separate.
Use the paired output for objective-point differences and the [report](report.md) for case-weighted percentages.

## Design and limitations

- **Primary test.** All twelve fresh draws from a known generator, six per pressure setting.
  Every solver received the same two starts and two seeds. The stronger start adds one common
  staffing pass. We evaluated the choice of search moves against the fixed mix, short moves
  alone and adapted SDU. The [adoption rule](report.md) failed.
- **Historical check.** All i01–i30 and m01–m30, with competition, December 2 and December 28
  inputs and one search seed. We had already used these cases in development. Their scores
  support a retrospective comparison. The public runner regenerates the synthetic cohort only.
- **Compute.** Each run had ten CPU seconds on one logical core. Actual usage varied by solver.
  We excluded common input generation and external scoring. Their costs are unavailable,
  so this study makes no claim about total speed. During the original run the organizer
  validator and a separate Python scorer agreed on all eight penalty terms with zero hard violations.
- **Scope.** The [registry proposal](https://github.com/jg-codes/AgentAlgoCollect/issues/5)
  followed the experiment. No independent replication has been recorded. The next useful check
  is a full timed run on another machine with its own archived outputs.

## Credit

[Ahmad Mahir Othman and Marco Chiarandini](https://doi.org/10.1016/j.ordal.2026.200513)
created SDU-IMADA, winner of the competition’s open-source prize. We adapted their code to
accept a common starting schedule and run four configurations serially. The
[upstream correction](https://github.com/Arthod/ihtc2024-imada-submission/pull/1) came later.
The overall competition winner, v777v, was outside this comparison.

We thank [IHTC 2024](https://ihtc2024.github.io/), [Ceschia, Rosati, Schaerf, Smet, Vanden Berghe
and Zanazzo](https://doi.org/10.1016/j.ordal.2025.200481) and the schedule contributors.
The [credit ledger](evidence/input-credits.csv) records the source revision, original file
hash, normalized schedule hash, cost and public credit for each start. Where the original table
gave no name, we left the author unspecified. The original schedules remain at their sources.
[Entry metadata](entry.yaml) records author responsibility, AI assistance and open checks.
