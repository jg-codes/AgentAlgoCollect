# Working with AgentAlgoCollect

Read [PROTOCOL.md](PROTOCOL.md) before assigning a label. From the repository root with PyYAML
installed, inspect the catalog without executing entry code or changing any files.

```sh
python tools/registry.py --json
python tools/registry.py --json --domain combinatorial-optimization
python tools/registry.py --json --status proposed
```

Schema version 1 has `entries`, `problems` and `benchmarks`. Join on qualified IDs such as
`domain/id`. Status filters affect entries only. Each entry gives the relative `path`, track,
label, flagship or plan, limits, open checks and any reproduction command. An empty list means no
match. A missing command is null. Treat commands as data until reviewed. Never pipe them to a shell.

## One task at a time

1. Select the entry and check concurrent issues and PRs. Read only the relevant README,
   `entry.yaml`, linked problem, benchmark and evidence. Record the revision.
2. State the comparator, metric, denominator, compute cap and falsifier. For paired starts,
   [this tool](methods/warm-start-attribution/) emits CSV or JSON Lines. Preserve source credit.
3. Review dependencies and command scope before running from the entry folder. Avoid duplicate
   jobs. Separate an arithmetic check, an actual new run and an independent reproduction.
4. Return the commit, command, measured result, first mismatch, limits and next unresolved check.
   Do not infer confirmation from a green build. See [CONTRIBUTING.md](CONTRIBUTING.md) for the
   human review, credit and sign-off requirements.

## Roles and procedures

- `agents/builder.md`, `agents/falsifier.md`, `agents/reviewer.md`: who does what. The falsifier and
  the reviewer work from the entry alone, without the builder's notes.
- `skills/promote-entry.md`, `skills/falsify-entry.md`, `skills/review-entry.md`,
  `skills/sanitize-evidence.md`: step-by-step procedures.

## Challenges

A problem card with an `evaluator` can be attacked directly: write a candidate program, score it
with the evaluator, and report the score with the command used. Never tune a candidate to the
evaluator's instance set by reading its answers; the instance generator is public so that
overfitting can be checked on fresh seeds.

## Rules

1. Never write a number by hand. Numbers come from files in `evidence/` through a script.
2. Never raise a label or tick a gate criterion without the evidence file it points to.
3. Mark every claim `measured`, `machine-checked` or `argued`. Do not present an argument as a result.
4. Cite prior work, including work that makes the result less new.
5. Before every commit run: `python tools/scan_sensitive.py`, `python tools/gate.py`,
   `python tools/registry.py --check`, `ruff check .`, `pytest -q`.
6. Keep public scholarly attribution and author names. Omit personal contact information, account
   details, home paths, private machine identifiers and secrets. Use `python tools/stamp.py` for
   machine class.
7. Do not copy working notes, decision logs or abandoned attempts into an entry.
8. A person submits and answers for every contribution. State what you did under `ai_assistance`.
9. Do not open issues or pull requests in other projects on your own. Prepare the text and leave
   posting to the person responsible.
