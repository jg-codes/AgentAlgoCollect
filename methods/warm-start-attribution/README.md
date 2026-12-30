# How much did the starting solution contribute?

A better starting file can make a weaker solver look stronger. Run the reference solver and the
candidate from both the earlier file and the supplied warm start. This is a
[two-factor design](https://www.itl.nist.gov/div898/handbook/pri/section3/pri3331.htm).
The tool keeps the credit attached to each source and calculates the differences in objective units.

## Try it

Run from this directory with Python 3.10 or later. No dependencies or network access are needed.

```sh
python attribute.py example.csv --plan plan.csv --reference reference --jsonl
python test_attribution.py
```

[The example](example.csv) uses invented costs. Lower is better.

| Starting file | Initial cost | Reference finish | Candidate finish | Candidate advantage |
|---|---:|---:|---:|---:|
| Earlier | 100 | 82 | 85 | -3 |
| Supplied | 90 | 80 | 79 | +1 |

The candidate finishes 21 points below the earlier starting cost. It inherited 10 and saved another
11 during the run. The reference saved 10 from the same supplied file. The candidate therefore
wins by 1 point on that file and loses by 3 on the earlier file. The difference between those
advantages is 4 points. Both runs from the earlier file matter for that conclusion.

## Supply a study

1. Copy [plan.csv](plan.csv) and freeze it before running. One row represents one method on both
   starts. A block has the same study, instance, snapshot, seed, budget and direction. Include every
   method in every block. Use a new study ID if the objective, protocol or machine class changes.
2. Record the earlier and supplied file hashes in `baseline_id` and `start_id`. Include the
   corresponding public credits and pinned source links. For missing author information, cite the
   archive and state what is unknown. A score difference alone cannot establish authorship.
3. Add `baseline_finish` and `warm_finish` to a copy of the plan. Preserve losses, ties and failures.
   Apply the prespecified fallback for failures and keep the original status and raw measurements
   alongside the CSV. Validate solutions and verify actual CPU use separately.
4. Run the command above with your filenames and the exact reference method name. Omit
   `--reference` for a single method. Output is CSV by default or one JSON object per row with
   decimal strings under `--jsonl`. Invalid input exits with status 2 before emitting scores.
   Without `--plan`, a completely missing block or method can escape detection.

## Read the output

For minimization let A and B be earlier and supplied initial costs. C and D are this method's
respective finishes. E and F are the reference finishes. With `direction=max`, signs reverse.
Positive differences always indicate gains.

| Field | Formula | Meaning |
|---|---|---|
| `inherited` | A − B | Starting advantage |
| `added` | B − D | Improvement from the supplied start |
| `added_on_baseline` | A − C | Improvement from the earlier start |
| `total` | A − D | Inherited plus added |
| `retained` | C − D | Starting advantage remaining after search |
| `change_in_added` | (B − D) − (A − C) | Change in search improvement between starts |
| `edge_on_baseline` | E − C | Advantage over the reference on the earlier file |
| `edge_on_warm` | F − D | Advantage over the reference on the supplied file |
| `interaction` | (F − D) − (E − C) | Change in advantage between starts |

Report each snapshot separately. Average seeds within cases before summarizing across cases.
A matching budget label cannot verify equal compute. This arithmetic neither discovers new
solutions nor establishes statistical significance.
