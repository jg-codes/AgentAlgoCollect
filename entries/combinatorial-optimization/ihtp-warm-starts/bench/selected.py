"""Reconcile the six selected submissions against the credited starting files."""

import argparse
import csv
from collections import defaultdict

from reproduce import credits
from score import ROOT, TERMS


def render():
    starts = {(r["case"], r["date"]): r for r in credits()}
    cases = defaultdict(dict)
    with (ROOT / "evidence/selected-costs.csv").open(encoding="utf-8") as source:
        for row in csv.DictReader(source):
            name, term = row["instance"], row["term"]
            if term in cases[name] or term not in TERMS:
                raise ValueError(f"Bad term for {name}")
            c, p, s = [int(row[k]) for k in ("competition", "parent", "submitted")]
            if min(c, p, s) < 0 or p - s != int(row["saved"]):
                raise ValueError(f"Bad component for {name}")
            cases[name][term] = (c, p, s)
    if sorted(cases) != ["i23", "i24", "i27", "m25", "m26", "m29"]:
        raise ValueError("Selected cases differ")
    lines = [
        "# Six submitted schedules and their starting files",
        "",
        "These six cases were selected because their costs fell during development. "
        "They illustrate how to assign credit. They cannot estimate how often a solver improves a new case. "
        "The table reports submitted costs, without assuming acceptance by the organizers.",
        "",
        "| Case | Credited December 28 start | Competition | Parent | Submitted | Saved after parent |",
        "|---|---|---:|---:|---:|---:|",
    ]
    total_c = total_p = total_s = 0
    for name in sorted(cases):
        c, p, s = [sum(col) for col in zip(*(cases[name][k] for k in TERMS), strict=True)]
        parent = starts[name, "2026-12-28"]
        if c != int(starts[name, "competition"]["initial"]) or p != int(parent["initial"]):
            raise ValueError(f"Input mismatch for {name}")
        total_c += c
        total_p += p
        total_s += s
        lines.append(
            f"| {name} | [{parent['credit']}]({parent['source']}) | {c:,} | {p:,} | {s:,} | {p - s:,} |"
        )
    saved = total_p - total_s
    base = sum(int(r["initial"]) for (name, date), r in starts.items() if date == "2026-12-28")
    m29 = cases["m29"]
    gains = sum(p - s for _, p, s in m29.values() if p > s)
    losses = sum(s - p for _, p, s in m29.values() if s > p)
    lines += [
        f"| **Total** | | **{total_c:,}** | **{total_p:,}** | **{total_s:,}** | **{saved:,}** |",
        "",
        f"Earlier contributors supplied {total_c - total_p:,} points of the {total_c - total_s:,}-point reduction "
        f"on those six cases. The submitted changes account for the remaining {saved:,} points "
        f"({100 * saved / (total_c - total_s):.2f}% of that reduction). This arithmetic measures changes in objective value. "
        "It cannot apportion intellectual credit.",
        "",
        f"Across the entire December 28 set, replacing just these six files would reduce the pooled "
        f"cost by {100 * saved / base:.5f}% ({saved:,} divided by {base:,}). The [timed study](report.md) "
        "uses a separate search budget and includes every case.",
        "",
        f"On m29, delay and unscheduled elective penalties fell by {gains:,} points combined. "
        f"Higher staffing penalties consumed {losses:,} points. "
        "The [eight components per case](evidence/selected-costs.csv) show both gains and losses.",
        "",
        "Run `python3 -B bench/selected.py --check` to verify these totals against the "
        "[source ledger](evidence/input-credits.csv). This checks arithmetic only.",
        "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    doc = render()
    if parser.parse_args().check:
        if doc != (ROOT / "selected.md").read_text(encoding="utf-8"):
            raise SystemExit("Selected report differs")
    else:
        print(doc, end="")
