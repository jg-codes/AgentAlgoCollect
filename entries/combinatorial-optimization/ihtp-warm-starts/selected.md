# Six submitted schedules and their starting files

These six cases were selected because their costs fell during development. They illustrate how to assign credit. They cannot estimate how often a solver improves a new case. The table reports submitted costs, without assuming acceptance by the organizers.

| Case | Credited December 28 start | Competition | Parent | Submitted | Saved after parent |
|---|---|---:|---:|---:|---:|
| i23 | [Ahmad Mahir Othman](https://github.com/ihtc2024/ihtc2024.github.io/blob/50fe1561ce87215b0d0781f36a9474fb2554f849/assets/files/solutions/public/IHTP/sol_i23.json) | 37,550 | 36,485 | 36,484 | 1 |
| i24 | [Adam Faust, MOBLUEHQ, Inc.](https://github.com/ihtc2024/ihtc2024.github.io/blob/50fe1561ce87215b0d0781f36a9474fb2554f849/assets/files/solutions/public/IHTP/sol_i24.json) | 33,221 | 32,732 | 32,731 | 1 |
| i27 | [Ahmad Mahir Othman](https://github.com/ihtc2024/ihtc2024.github.io/blob/50fe1561ce87215b0d0781f36a9474fb2554f849/assets/files/solutions/public/IHTP/sol_i27.json) | 51,828 | 47,014 | 47,000 | 14 |
| m25 | [Ahmad Mahir Othman](https://github.com/ihtc2024/ihtc2024.github.io/blob/50fe1561ce87215b0d0781f36a9474fb2554f849/assets/files/solutions/hidden/IHTP/sol_m25.json) | 33,985 | 33,353 | 33,352 | 1 |
| m26 | [Ahmad Mahir Othman](https://github.com/ihtc2024/ihtc2024.github.io/blob/50fe1561ce87215b0d0781f36a9474fb2554f849/assets/files/solutions/hidden/IHTP/sol_m26.json) | 69,730 | 67,490 | 67,461 | 29 |
| m29 | [Ahmad Mahir Othman](https://github.com/ihtc2024/ihtc2024.github.io/blob/50fe1561ce87215b0d0781f36a9474fb2554f849/assets/files/solutions/hidden/IHTP/sol_m29.json) | 48,082 | 46,114 | 46,018 | 96 |
| **Total** | | **274,396** | **263,188** | **263,046** | **142** |

Earlier contributors supplied 11,208 points of the 11,350-point reduction on those six cases. The submitted changes account for the remaining 142 points (1.25% of that reduction). This arithmetic measures changes in objective value. It cannot apportion intellectual credit.

Across the entire December 28 set, replacing just these six files would reduce the pooled cost by 0.01044% (142 divided by 1,360,404). The [timed study](report.md) uses a separate search budget and includes every case.

On m29, delay and unscheduled elective penalties fell by 210 points combined. Higher staffing penalties consumed 114 points. The [eight components per case](evidence/selected-costs.csv) show both gains and losses.

Run `python3 -B bench/selected.py --check` to verify these totals against the [source ledger](evidence/input-credits.csv). This checks arithmetic only.
