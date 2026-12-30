# Adaptive search on hospital timetables

**Adaptive cost 15.9268% more than warm-adapted SDU** on average across 12 fresh synthetic cases with stronger starts. Adaptive lost on 12 cases after averaging the two seeds. It failed the adoption rule. The rule required a mean saving of at least 0.10% over both adapted SDU and the fixed mix, positive medians and lower confidence limits, and no failed runs.

## Fresh synthetic cases

Savings are 100 × (reference cost − adaptive cost) / reference cost. Positive values favor adaptive. Average paired percentages across seeds, then give each case one vote. Wins, ties and losses use those case means. The 95% intervals resample complete cases 5,000 times with seed 20261230. Only the first row is the primary comparison.

| Start | Reference | Mean | Median | 95% interval for mean | W / T / L |
|---|---|---:|---:|---:|---:|
| strong | Adapted SDU | -15.92684% | -14.25996% | [-21.35175%, -10.78305%] | 0 / 0 / 12 |
| strong | Fixed mix | 0.00048% | 0.00000% | [-0.37017%, 0.32143%] | 4 / 5 / 3 |
| strong | Short only | 0.13078% | 0.00000% | [-0.18751%, 0.49811%] | 4 / 7 / 1 |
| weak | Adapted SDU | -16.01475% | -11.09437% | [-22.69103%, -10.30842%] | 0 / 0 / 12 |
| weak | Fixed mix | -0.12264% | 0.00000% | [-0.37331%, 0.02275%] | 2 / 8 / 2 |
| weak | Short only | -0.35131% | 0.00000% | [-2.02592%, 0.87969%] | 2 / 7 / 3 |

## Historical cases

These 60 development cases have one seed each. All three snapshots cover the same cases. The synthetic cases are separate.

| Start | Reference | Mean | Median | 95% interval for mean | W / T / L |
|---|---|---:|---:|---:|---:|
| competition | Adapted SDU | 0.05835% | 0.01012% | [0.02537%, 0.09524%] | 31 / 20 / 9 |
| competition | Fixed mix | 0.00123% | 0.00000% | [0.00024%, 0.00248%] | 6 / 53 / 1 |
| competition | Short only | -0.00269% | 0.00000% | [-0.01552%, 0.00465%] | 8 / 49 / 3 |
| 2026-12-02 | Adapted SDU | 0.00385% | 0.00000% | [-0.00473%, 0.01390%] | 15 / 27 / 18 |
| 2026-12-02 | Fixed mix | -0.00007% | 0.00000% | [-0.00081%, 0.00045%] | 3 / 56 / 1 |
| 2026-12-02 | Short only | 0.00058% | 0.00000% | [0.00005%, 0.00133%] | 4 / 56 / 0 |
| 2026-12-28 | Adapted SDU | 0.00015% | 0.00000% | [0.00000%, 0.00044%] | 1 / 59 / 0 |
| 2026-12-28 | Fixed mix | 0.00015% | 0.00000% | [0.00000%, 0.00044%] | 1 / 59 / 0 |
| 2026-12-28 | Short only | 0.00000% | 0.00000% | [0.00000%, 0.00000%] | 0 / 60 / 0 |

## How much of the head start survived?

The next tables sum case costs after averaging seeds. They give more weight to high-cost cases than the primary percentage measure. The added gain is the supplied start cost minus each method’s final cost.

| Start | Initial | Adapted SDU | Adaptive | SDU added | Adaptive added |
|---|---:|---:|---:|---:|---:|
| weak | 44,683 | 32,281.0 | 37,948.5 | 12,402.0 | 6,734.5 |
| strong | 42,981 | 32,426.5 | 38,040.0 | 10,554.5 | 4,941.0 |
| competition | 1,411,513 | 1,410,888.0 | 1,410,139.0 | 625.0 | 1,374.0 |
| 2026-12-02 | 1,381,544 | 1,381,347.0 | 1,381,289.0 | 197.0 | 255.0 |
| 2026-12-28 | 1,360,404 | 1,360,404.0 | 1,360,398.0 | 0.0 | 6.0 |

Inherited is the initial cost difference. Retained is the final cost difference between runs from the earlier and later starts. A negative value means the later start finished worse. Interaction is adaptive retained minus SDU retained.

| Change of start | Inherited | SDU retained | Adaptive retained | Interaction |
|---|---:|---:|---:|---:|
| weak → strong | 1,702 | -145.5 | -91.5 | +54.0 |
| competition → 2026-12-02 | 29,969 | 29,541.0 | 28,850.0 | -691.0 |
| competition → 2026-12-28 | 51,109 | 50,484.0 | 49,741.0 | -743.0 |

## Where the strong-start costs differed

Adaptive incurred **5,613.5 more penalty points**. The unscheduled elective term accounts for 5,135.0 of those points (91.48%). The cost breakdown does not identify which search decisions caused the gap.

| Component | Adapted SDU | Adaptive | Adaptive minus SDU |
|---|---:|---:|---:|
| Elective unscheduled patients | 16,385.0 | 21,520.0 | +5,135.0 |
| Surgeon transfer | 262.5 | 530.0 | +267.5 |
| Open operating theater | 8,045.0 | 8,250.0 | +205.0 |
| Patient delay | 1,965.0 | 2,102.5 | +137.5 |
| Room skill level | 601.0 | 641.5 | +40.5 |
| Room age mix | 106.5 | 91.0 | -15.5 |
| Continuity of care | 4,695.0 | 4,637.5 | -57.5 |
| Excessive nurse workload | 366.5 | 267.5 | -99.0 |

## Compute and checks

Each method had a cap of 10 CPU seconds on one logical core. Actual CPU consumption differed. Startup, child processes and shutdown count toward the cap. Start generation and external scoring are excluded.

| Method | Strong start mean (s) | All runs mean (s) | Maximum (s) |
|---|---:|---:|---:|
| Adapted SDU | 9.7016 | 9.7155 | 9.798438 |
| Fixed mix | 9.4731 | 9.4450 | 9.526396 |
| Short only | 9.4797 | 9.4662 | 9.528749 |
| Adaptive | 9.4756 | 9.4534 | 9.526911 |

The [ledger](evidence/runs.csv) contains 912 runs with 0 failures. A failed run retains the supplied starting cost. All runs therefore enter both the full and complete-case analyses. The replay checks the file hash, design, matching inputs, CPU limits, reported violations and eight cost components. It does not rerun search or independently validate the schedules.
