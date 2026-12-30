"""Reconcile paired warm starts and compare methods. Uses Python 3.10+ and the standard library."""

import argparse
import csv
import json
import sys
from decimal import Decimal, DecimalException, Inexact, localcontext
from pathlib import Path

BLOCK = ("study", "instance", "snapshot", "seed", "budget", "direction")
STARTS = ("baseline_id", "start_id", "baseline_credit", "credit", "baseline_source", "source")
PLAN = (*BLOCK, "method", *STARTS, "baseline", "warm_start")
FINISH = ("baseline_finish", "warm_finish")


def read_csv(path, fields):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        header = reader.fieldnames or []
        if sorted(header) != sorted(fields):
            raise ValueError(
                f"{path.name} requires each of these columns once: {', '.join(fields)}"
            )
        rows = list(reader)
    if not rows:
        raise ValueError(f"{path.name} has no data")
    for line, row in enumerate(rows, 2):
        if None in row or any(not v or v.strip() != v for v in row.values()):
            raise ValueError(f"{path.name} record {line} has missing, padded or extra fields")
    return rows


def signature(row, fields):
    return tuple(row[k] for k in fields)


def score(value):
    x = Decimal(value)
    if not x.is_finite():
        raise ValueError("Scores must be finite")
    return x


def paired(rows, reference=None, plan=None):
    """Match complete blocks before emitting any rows. Use an optional frozen design."""
    if not rows:
        raise ValueError("No observations")
    if plan is not None:
        expected = sorted(signature(r, PLAN) for r in plan)
        if expected != sorted(signature(r, PLAN) for r in rows):
            raise ValueError("Rows differ from the frozen plan")
    methods = {r["method"] for r in rows}
    if len(methods) > 1 and reference is None:
        raise ValueError("Specify --reference for a comparison of multiple methods")
    if reference is not None and (len(methods) < 2 or reference not in methods):
        raise ValueError("Include the named reference and at least one other method")

    blocks = {}
    starts = {}
    values = {}
    for i, r in enumerate(rows, 2):
        key = signature(r, BLOCK)
        method = r["method"]
        if (key, method) in values:
            raise ValueError(f"Duplicate observation at record {i}")
        if r["direction"] not in {"min", "max"}:
            raise ValueError(f"Expected min or max at record {i}")
        a, b, c, d = (score(r[k]) for k in ("baseline", "warm_start", *FINISH))
        for field, initial in (("baseline_id", a), ("start_id", b)):
            start = (r["study"], r["instance"], r[field])
            if starts.setdefault(start, initial) != initial:
                raise ValueError(f"Inconsistent starting score at record {i}")
        origin = signature(r, STARTS)
        if blocks.setdefault(key, origin) != origin:
            raise ValueError(f"Mismatched starting files or credits at record {i}")
        values[key, method] = (a, b, c, d)
    if len(blocks) * len(methods) != len(values):
        raise ValueError("Every block must have all methods with matching seeds and budgets")

    result = []
    with localcontext() as context:
        # Never round a small improvement away when two large scores nearly agree.
        context.prec = 256
        context.traps[Inexact] = True
        for r in rows:
            key = signature(r, BLOCK)
            sign = 1 if r["direction"] == "min" else -1
            a, b, c, d = values[key, r["method"]]
            item = dict(
                r,
                inherited=sign * (a - b),
                added=sign * (b - d),
                added_on_baseline=sign * (a - c),
                retained=sign * (c - d),
                change_in_added=sign * ((b - d) - (a - c)),
                total=sign * (a - d),
            )
            if reference is not None:
                _, _, e, f = values[key, reference]
                item.update(
                    reference=reference,
                    edge_on_baseline=sign * (e - c),
                    edge_on_warm=sign * (f - d),
                    interaction=sign * ((f - d) - (e - c)),
                )
            result.append(item)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="Paired CSV, one row per block and method")
    parser.add_argument("--reference", help="Name of the comparison method")
    parser.add_argument("--plan", type=Path, help="Frozen CSV without the two finish columns")
    parser.add_argument(
        "--jsonl", action="store_true", help="Output JSON lines with decimal strings"
    )
    args = parser.parse_args()
    try:
        plan = read_csv(args.plan, PLAN) if args.plan else None
        rows = read_csv(args.input, (*PLAN, *FINISH))
        results = paired(rows, args.reference, plan)
    except (ValueError, csv.Error, OSError, DecimalException) as exc:
        parser.error(str(exc))

    if args.jsonl:
        for record in results:
            print(json.dumps(record, default=str))
    else:
        writer = csv.DictWriter(sys.stdout, fieldnames=results[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)


if __name__ == "__main__":
    main()
