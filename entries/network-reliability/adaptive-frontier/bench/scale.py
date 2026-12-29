"""Fresh Linux comparison. Each call gets its own process, one core and the same limits."""

import csv
import gc
import json
import multiprocessing as mp
import os
import random
import resource
import signal
import sys
import time
from fractions import Fraction as F
from pathlib import Path

import networkx as nx
from elimination import elimination_distribution
from hunt import cases, solve, trim
from mbat import mbat_distribution
from msreliability import series_parallel_reduce

SEED = 3584932929
LIMIT = 1.5
ARMS = ("adaptive", "mincost", "mbat", "bucket")
REPEATS = 3


def inputs():
    for name, g, s, t in cases(SEED):
        if name.startswith("extra/"):
            yield name, g, s, t
    networks = json.loads(Path(__file__).with_name("networks.json").read_text())
    for name, net in networks.items():
        for w in ([1, 9], [1, 2, 7]):
            g = nx.Graph()
            g.add_edges_from(net["edges"], pmf=[F(i, 10) for i in w])
            distances = nx.single_source_shortest_path_length(g, 0)
            t = min(distances, key=lambda v: (-distances[v], v))
            yield f"{name}/{len(w)}", g, 0, t


def reduce_input(g, s, t):
    if g.number_of_edges() >= 6 and max(dict(g.degree).values()) >= 4:
        g = trim(g, s, t)
    return series_parallel_reduce(g, s, t)


def evaluate(g, s, t, method):
    if method in ("adaptive", "mincost"):
        return solve(g, s, t, method)
    h = reduce_input(g, s, t)
    return {"mbat": mbat_distribution, "bucket": elimination_distribution}[method](h, s, t)


def trial(pipe, g, s, t, method, evaluator):
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
    gc.collect()
    try:
        signal.signal(signal.SIGALRM, signal.SIG_DFL)
        signal.setitimer(signal.ITIMER_REAL, LIMIT)
        start = time.perf_counter_ns()
        pmf = evaluator(g, s, t, method)
        elapsed = time.perf_counter_ns() - start
        signal.setitimer(signal.ITIMER_REAL, 0)
        if sum(pmf.values()) != 1 or any(x < 0 for x in pmf.values()):
            raise ArithmeticError("invalid probability")
        canonical = "|".join(f"{k}={F(x)}" for k, x in sorted(pmf.items()) if x)
        pipe.send(("ok", elapsed, canonical))
    except MemoryError:
        pipe.send(("limit", "", ""))
    finally:
        pipe.close()


def run(outfile, suite=inputs, arms=ARMS, evaluator=evaluate):
    os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})
    rng = random.Random(SEED)
    ctx = mp.get_context("fork")
    with outfile.open("x", newline="") as fp:
        out = csv.writer(fp, lineterminator="\n")
        out.writerow(
            [
                "case",
                "n",
                "m",
                "s",
                "t",
                "reduced_n",
                "reduced_m",
                "round",
                "method",
                "status",
                "ns",
                "pmf",
            ]
        )
        for name, g, s, t in suite():
            h = reduce_input(g, s, t)
            truth = None
            for k in range(1, REPEATS + 1):
                order = list(arms)
                rng.shuffle(order)
                for method in order:
                    reader, writer = ctx.Pipe(duplex=False)
                    child = ctx.Process(target=trial, args=(writer, g, s, t, method, evaluator))
                    child.start()
                    writer.close()
                    child.join(LIMIT + 2)
                    if child.is_alive():
                        child.kill()
                        child.join()
                        raise RuntimeError("watchdog")
                    if child.exitcode == -signal.SIGALRM:
                        status, ns, pmf = "timeout", "", ""
                    elif child.exitcode:
                        raise RuntimeError((name, method, child.exitcode))
                    else:
                        status, ns, pmf = reader.recv()
                    reader.close()
                    child.close()
                    if status == "ok":
                        if truth is not None and truth != pmf:
                            raise ArithmeticError((name, method, "disagreement"))
                        truth = pmf
                    out.writerow(
                        [name, len(g), g.size(), s, t, len(h), h.size(), k, method, status, ns, pmf]
                    )
                    fp.flush()
            print("Finished", name, flush=True)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
