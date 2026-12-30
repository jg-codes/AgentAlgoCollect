# Replay the synthetic IHTP comparison

The question is whether choosing a move family after two short trials beats a strong single solver from the same starting schedule. The primary comparison uses the stronger starts on 12 generated cases. Each method sees both starts and both search seeds. The earlier, historical comparison on 60 competition instances remains separate.

## Check the inputs first

On Linux, use CPython 3.12 with assertions enabled. Run these commands from this directory. The first command is offline and requires only the standard library.

```sh
python3 -B replay.py verify --evidence ../evidence/runs.csv
```

This regenerates twelve instances and both starting schedules for each. It checks all 36 file hashes in [seeds.json](seeds.json), then checks the input scores, normalized hashes and relative order of all 192 synthetic runs against the archived CSV. It does not evaluate the reported finishes. See the parent entry for the evidence analysis.

## Run the solvers

The first build needs internet access to raw.githubusercontent.com and GNU C++ with C++20 support. The local build check used GCC 14.2. The runner checks SHA-256 digests in [pins.json](pins.json) before compiling. To work offline, place matching SDU files under `.work/sdu/upstream/` and the validator and JSON header under `.work/boardsrc/`. All downloaded files, generated inputs, compiler products and outputs stay in the ignored `.work/` directory.

| Command | Scope | Search allowance |
|---|---|---|
| `python3 -B replay.py build` | Force compilation and cross-check 24 starts with both scorers | No search |
| `python3 -B replay.py smoke` | f01, seed 71039, two starts, four methods | 8 × 2 CPU seconds |
| `python3 -B replay.py full` | All 12 cases, seeds 71039 and 80387, two starts, four methods | 192 × 10 CPU seconds |

Each command is self-contained. Builds are reused when source and artifact hashes match. Preserve or move the output directory before repeating its run. A full replay allows up to 32 CPU minutes for search, plus build and validation. Processor speed and timing affect the number of moves examined. Compare effects across cases and keep the new run separate from the archived measurement.

The full run writes `.work/full/control-runs.csv`, individual solver logs, solutions and validation receipts. The generated `plan.csv` and `paired.csv` support the registry attribution tool with `--reference sdu`. In `primary.json`, positive means the adaptive method saved cost. Compute 100 × (SDU cost − adaptive cost) / SDU cost from the strong start for each case and seed. Average first across seeds and then across cases. Count wins, ties and losses using the case means. Keep the smoke results separate.

## Design and controls

- [shifted.py](shifted.py) generates arrivals and a feasible initial roster. Six instances use each pressure setting. The stronger start holds admissions, rooms and theaters fixed. [trial.py](trial.py) optimizes staffing one shift at a time in chronological order, holding all other shifts fixed. This is a common preprocessing step outside the downstream budget.
- The original experiment removed assignments to empty rooms before timing. The reference adapter fills vacant cells as needed. Imported decisions for occupied rooms, patient placements and all eight weighted cost components must survive the round trip. The original source order included interleaved historical cases. This replay preserves the relative synthetic order and omits the historical work.
- The three candidate methods use the same repair code. `base` makes short moves. `fixed` alternates short and linked three-patient moves across five slices. `adaptive` tries one of each and spends the remaining three slices on the better family, favoring short moves on a tie. Every slice restarts from the supplied schedule. The best feasible incumbent survives.
- Timing uses one logical CPU and covers subprocess startup, all descendants, internal scoring and output. Both solvers target 97% of the limit. The outside checks use the organizer validator and [an independent Python implementation](audit.py). An invalid run or overrun receives the starting cost and a failure flag. Three consecutive failures of a method halt the replay. A stopped test is incomplete.

## Reference implementation and credit

[Ahmad Mahir Othman and Marco Chiarandini](https://doi.org/10.1016/j.ordal.2026.200513) developed [SDU-IMADA](https://github.com/Arthod/ihtc2024-imada-submission/tree/7a3ed16d20dc1d07fa52dd70e3dd0d20dc662bba), the [IHTC 2024](https://ihtc2024.github.io/) open-source prize winner. The study compares a warm-start and clock adaptation of that solver. The original competition used a different protocol.

[sdu/generate.py](sdu/generate.py) builds local edits against 33 pinned files including the authors’ license and citation. The generated diff must match the study digest. [sdu/warm.cpp](sdu/warm.cpp) imports a common start and runs the four original configurations serially with scaled CPU clocks. In f01 and f11 the original adapter removes one elective patient whose surgeon lacks sufficient time on every possible day. It restores the omission and its full penalty on output. This replay keeps that workaround. The later upstream fix played no role in the timed study.

The synthetic data use the format of [Ceschia, Rosati, Schaerf, Smet, Vanden Berghe and Zanazzo (2025)](https://doi.org/10.1016/j.ordal.2025.200481). The [organizer validator](https://github.com/ihtc2024/ihtc2024.github.io/blob/50fe1561ce87215b0d0781f36a9474fb2554f849/assets/files/IHTP_Validator.cc), [JSON for Modern C++](https://github.com/nlohmann/json/tree/v3.11.3) and SDU sources retain their respective terms. No competition schedules are needed here. AI assisted in generating the experimental code and preparing this replay.
