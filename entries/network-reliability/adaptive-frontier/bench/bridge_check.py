"""Reproduce the five-edge example from arXiv:2107.13665v1, Fig. 1 / Tables 1 and 6.

An optional LP verification uses one signed variable per undirected edge.
Positive values point from the lower vertex number to the higher one.
"""

import argparse
import csv
import json
from fractions import Fraction as F
from itertools import product
from math import prod
from pathlib import Path

WEIGHTS = [[100, 200, 700], [50, 100, 850], [10, 190, 800], [100, 150, 750], [25, 75, 900]]
TABLE6 = "0.429671250"
EVIDENCE = Path(__file__).resolve().parents[1] / "evidence/bridge"


def cut(x):
    a, b, c, d, e = x
    return min(a + b, b + c + d, a + c + e, d + e)


def check():
    bins = [0] * 5
    with (EVIDENCE / "states.csv").open() as fp:
        rows = csv.DictReader(fp)
        for x, row in zip(product(range(3), repeat=5), rows, strict=True):
            f = cut(x)
            mass = prod(w[i] for w, i in zip(WEIGHTS, x, strict=True))
            if tuple(map(int, row.values())) != (*x, mass, f, f):
                raise ValueError(f"Mismatch at {x}")
            bins[f] += mass
    pmf = [F(b, 1000**5) for b in bins]
    outer = prod(F(WEIGHTS[i][2], 1000) for i in [0, 1, 3, 4])
    if sum(pmf) != 1 or pmf[4] != outer:
        raise ArithmeticError("outer path identity")
    print("R4 by cuts and two paths", outer, float(outer), "Table 6", TABLE6)
    return pmf


def solve(out):
    from importlib.metadata import version

    import cplex

    with cplex.Cplex() as lp, out.open("x", newline="") as fp:
        for setter in [lp.set_log_stream, lp.set_warning_stream, lp.set_results_stream]:
            setter(None)
        lp.parameters.threads.set(1)
        lp.objective.set_sense(lp.objective.sense.maximize)
        lp.variables.add(obj=[1.0, 1.0, 0.0, 0.0, 0.0], lb=[-2.0] * 5, ub=[2.0] * 5)
        # a = c+d at vertex 2. b+c = e at vertex 3.
        lp.linear_constraints.add(
            lin_expr=[[[0, 2, 3], [1.0, -1.0, -1.0]], [[1, 2, 4], [1.0, 1.0, -1.0]]],
            senses="EE",
            rhs=[0.0, 0.0],
        )
        writer = csv.writer(fp, lineterminator="\n")
        writer.writerow(["a", "b", "c", "d", "e", "mass_numerator", "cut", "lp"])
        for x in product(range(3), repeat=5):
            lp.variables.set_lower_bounds([(i, -float(k)) for i, k in enumerate(x)])
            lp.variables.set_upper_bounds([(i, float(k)) for i, k in enumerate(x)])
            lp.solve()
            if lp.solution.get_status() != lp.solution.status.optimal:
                raise ArithmeticError("nonoptimal LP")
            val = lp.solution.get_objective_value()
            if abs(val - cut(x)) > 1e-8:
                raise ArithmeticError("cut and LP mismatch")
            mass = prod(w[i] for w, i in zip(WEIGHTS, x, strict=True))
            writer.writerow([*x, mass, cut(x), round(val)])
        print(
            json.dumps(
                {
                    "cplex_package": list(map(int, version("cplex").split("."))),
                    "cplex_engine": list(map(int, lp.get_version().split("."))),
                    "threads": 1,
                }
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cplex", type=Path, help="solve each state and write to a new CSV")
    args = parser.parse_args()
    if args.cplex:
        solve(args.cplex)
    else:
        check()
