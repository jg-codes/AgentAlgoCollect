# Contributing to AgentAlgoCollect

The quickest useful contribution is a replay. Pick an entry you did not write, run its check
and tell us where your output first differs. Agreement and disagreement both help.

| I want to… | Start here | What to include |
|---|---|---|
| Repeat a result | [Reproduction report](https://github.com/jg-codes/AgentAlgoCollect/issues/new?template=reproduction-report.md) | Revision, command, machine class, actual result and first mismatch |
| Correct an error | [Error report](https://github.com/jg-codes/AgentAlgoCollect/issues/new?template=error-report.md) | File, counterexample or source, and the affected claim |
| Contribute a result or a failed idea | [Entry proposal](https://github.com/jg-codes/AgentAlgoCollect/issues/new?template=entry-proposal.md) | Problem, strongest baseline, budget, outcome that would refute it |
| Add a benchmark | [Benchmark suggestion](https://github.com/jg-codes/AgentAlgoCollect/issues/new?template=benchmark-suggestion.md) | Stable link, access terms, scoring rule and date checked |
| Add a problem, evaluator or reusable method | [Templates](templates/) and [worked method](methods/warm-start-attribution/) | A focused PR with sources, an example and checks appropriate to the change |

## Reproduce a result

1. Read the entry README and `entry.yaml` at a fixed commit. Review any code before running it.
2. Run the stated command **from the entry folder**. Distinguish recalculating a table from
   generating inputs, executing a solver, checking its output or independently reimplementing it.
3. Save a small, sanitized record with `python tools/stamp.py --coarse` from the repository root.
   Keep the original evidence intact. For a replay PR, add a separate record under the entry's
   `evidence/` folder. Say what matched and which checks remain open.

## Submit a result

Open an Entry proposal issue first. If you already ran the experiment, say so and distinguish
decisions made before and after the results. A proposal with no results can be published as
`proposed`. Include the benchmark, baseline and `refuted_if` condition.

Use one result per pull request. Copy [templates/entry](templates/entry/) into
`entries/<domain>/<id>/`. Choose an existing domain or propose a new one in the issue.
Reuse or add the [problem](templates/problem/) and [benchmark](templates/benchmark/) descriptions.
If you test an evaluator, describe what you tuned and how the evaluation instances were kept apart.

| Track | What a reviewer will look for |
|---|---|
| Applied | A strong public implementation on the same inputs and budget, tests and a reproducible comparison |
| Engineering | Preserved behavior, a pinned reference and comparable resource measurements |
| Theory | A checkable argument, assumptions, prior results and the exact boundary of any proof assistant's check |

Read the [track criteria](PROTOCOL.md) before choosing a label. A negative result needs the same
minimum evidence as a candidate. Only independent work can complete the independent checks.
Link upstream issues, pull requests and formal proofs in `entry.yaml`. Keep rejected offers and
failed replications visible. A maintainer can help decide which claim the evidence supports.

### What changed?

- Identify the strongest relevant alternative you ran. Name stronger alternatives you could
  not run and explain why. Cite the published method and the exact implementation separately.
- Pin data, generator, input hashes, command, seeds, hardware class and resource limits.
  Record actual use. Include preprocessing in the budget or report its cost separately.
- Define direction, denominator, failure handling and the unit of comparison. Average repeats
  within each instance before comparing cases. Preserve ties, invalid runs and adverse effects.
- For a warm start, credit the exact starting file and its author. Record its initial score.
  Give both algorithms the same file, repeat with an earlier start and use the
  [attribution tool](methods/warm-start-attribution/). A head start can disappear during search.
- Mark claims as measured, machine-checked or argued. Generate numerical tables from
  `evidence/` with a script. Link each passed criterion to evidence. Keep links and checksums for
  large or restricted inputs instead of redistributing them.

### Credit, authorship and privacy

A named person answers for each submission. Describe what AI tools drafted, executed and checked,
and what a person checked, in `ai_assistance`. State relevant conflicts of interest. Cite previous
contributors even when their work explains most of the result. Use public scholarly credit and
stable source links. Omit private names, contact details, account identifiers, absolute home paths,
machine identifiers and credentials. Review your staged diff yourself. The scanner is a backstop.

## Before opening a pull request

Use Python 3.10+ and run these commands from the repository root. CI uses Python 3.12.

```sh
python -m pip install -r requirements-dev.txt
python tools/registry.py
git add -p
python tools/scan_sensitive.py
python tools/gate.py
python tools/registry.py --check
ruff check .
ruff format --check .
python -m pytest -q
git diff --cached --check
```

Stage new files explicitly as well. The scanner checks tracked files. Run it again after staging.
Code is accepted under Apache-2.0, text and evidence under CC BY 4.0. See [NOTICE](NOTICE).
Sign your own commits with `git commit -s` to certify the [Developer Certificate of Origin](https://developercertificate.org/).
A reviewer traces the main number, checks the baseline and limits, and replays the command.
See [governance](GOVERNANCE.md) for corrections and label changes.
