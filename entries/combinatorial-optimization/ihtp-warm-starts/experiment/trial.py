"""One-core IHTP replication for the 12 synthetic cases only."""

import copy
import datetime
import hashlib
import json
import os
import random
import re
import resource
import signal
import subprocess as sp
import sys
import time
import traceback
from collections import Counter, defaultdict
from pathlib import Path as P

import audit
import shifted
from audit import digest, grade, read

SOURCE = P(__file__).resolve().parent
B = P("boardsrc")
ARMS = ["sdu", "base", "fixed", "adaptive"]
DATES = ["competition", "2026-12-02", "2026-12-28"]
SECONDS = 10
SEEDS = [71039, 80387]


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def save(p, obj):
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n")
    tmp.replace(p)


def clean(a, s):
    u = {p["id"]: p for p in s["patients"]}
    for p in a["patients"]:
        if p["id"] not in u:
            assert not p["mandatory"]
            u[p["id"]] = {"id": p["id"], "admission_day": "none"}
            s["patients"].append(u[p["id"]])
    rooms = {(d, p["room_id"]) for p in a["occupants"] for d in range(p["length_of_stay"])}
    for p in a["patients"]:
        q = u[p["id"]]
        d = q["admission_day"]
        if d != "none":
            rooms.update((day, q["room"]) for day in range(d, d + p["length_of_stay"]))
    for v in s["nurses"]:
        for h in v["assignments"]:
            h["rooms"] = [r for r in h["rooms"] if (h["day"], r) in rooms]
    return s


def signature(a, s):
    s = clean(a, s)
    one = sorted(
        (
            p["id"],
            p["admission_day"],
            p.get("room") if p["admission_day"] != "none" else None,
            p.get("operating_theater") if p["admission_day"] != "none" else None,
        )
        for p in s["patients"]
    )
    two = sorted(
        (h["day"], h["shift"], r, n["id"])
        for n in s["nurses"]
        for h in n["assignments"]
        for r in h["rooms"]
    )
    return hashlib.sha256(json.dumps([one, two]).encode()).hexdigest()


def validate(ip, a, path):
    s = read(path)
    terms = grade(a, s)[0]
    q = sp.run([B / "validator", ip, path], timeout=20, capture_output=True, check=True, text=True)
    assert not q.stderr and re.findall(r"^Total violations = (\d+)$", q.stdout, re.M) == ["0"], path
    pairs = re.findall(r"^(\w+)\.+(\d+) \(", q.stdout, re.M)
    assert len(pairs) == len(terms) == 8 and {k: int(v) for k, v in pairs} == terms, path
    assert re.findall(r"^Total cost = (\d+)$", q.stdout, re.M) == [str(sum(terms.values()))], path
    return dict(
        cost=sum(terms.values()),
        terms=terms,
        sha256=digest(path),
        plan=signature(a, s),
        violations=0,
    )


def one_pass(instance, start):
    """Fixed admissions. Optimize each shift once with other shifts held fixed."""
    sol = copy.deepcopy(start)
    a = instance
    w = a["weights"]
    shifts = a["shift_types"]
    skills = {n["id"]: n["skill_level"] for n in a["nurses"]}
    limits = defaultdict(dict)
    for n in a["nurses"]:
        for h in n["working_shifts"]:
            limits[h["day"], h["shift"]][n["id"]] = h["max_load"]
    cols = defaultdict(dict)
    staff = {}
    for n in sol["nurses"]:
        for h in n["assignments"]:
            key = h["day"], h["shift"]
            cols[key][n["id"]] = h
            for room in h["rooms"]:
                staff[key, room] = n["id"]
    person = defaultdict(list)
    contacts = Counter()
    admitted = audit.by_id(start["patients"])
    for p in a["patients"] + a["occupants"]:
        if "room_id" in p:
            day, r = 0, p["room_id"]
        else:
            q = admitted[p["id"]]
            if q["admission_day"] == "none":
                continue
            day, r = q["admission_day"], q["room"]
        for d in range(day, min(a["days"], day + p["length_of_stay"])):
            for j, h in enumerate(shifts):
                z = (d - day) * len(shifts) + j
                k = (d, h), r
                person[k].append((p["id"], p["workload_produced"][z], p["skill_level_required"][z]))
                contacts[p["id"], staff[k]] += 1
    moves = 0
    for d in range(a["days"]):
        for h in shifts:
            key = d, h
            N = sorted(limits[key])
            R = sorted(r["id"] for r in a["rooms"] if (key, r["id"]) in person)
            for r in R:
                for p, _, _ in person[key, r]:
                    contacts[p, staff[key, r]] -= 1
            # At equal remaining capacity, keep the prefix with the least cost.
            # Charge any excess on the transition that consumes the capacity.
            states = {tuple(limits[key][n] for n in N): (0, 0, ())}
            for r in R:
                group = person[key, r]
                load = sum(emp for p, emp, level in group)
                penalty = {
                    n: sum(
                        w["room_nurse_skill"] * max(0, level - skills[n])
                        + w["continuity_of_care"] * (contacts[p, n] == 0)
                        for p, _, level in group
                    )
                    for n in N
                }
                fresh = {}
                for cap, (cost, num, assign) in states.items():
                    for j, n in enumerate(N):
                        extra = max(0, load - cap[j])
                        left = cap[:j] + (max(0, cap[j] - load),) + cap[j + 1 :]
                        item = (
                            cost + penalty[n] + w["nurse_eccessive_workload"] * extra,
                            num + (n != staff[key, r]),
                            assign + (n,),
                        )
                        if left not in fresh or item < fresh[left]:
                            fresh[left] = item
                states = fresh
            _, num, choice = min(states.values())
            moves += num
            for r, n in zip(R, choice, strict=True):
                old = staff[key, r]
                if old != n:
                    cols[key][old]["rooms"].remove(r)
                    cols[key][n]["rooms"].append(r)
                    staff[key, r] = n
                for p, _, _ in person[key, r]:
                    contacts[p, n] += 1
    return sol, moves


def datasets():
    design = read(SOURCE / "seeds.json")
    assert set(design) == {f"f{i:02}" for i in range(1, 13)}
    data = {}
    for k, spec in design.items():
        folder = P("fresh") / k
        folder.mkdir(parents=True, exist_ok=True)
        a, weak, _ = shifted.make(int(spec["seed_hex"], 16), spec["pressure"])
        strong, _ = one_pass(a, weak)
        assert weak["patients"] == strong["patients"]
        for field, obj in [("instance", a), ("weak", weak), ("strong", strong)]:
            p = folder / f"{field}.json"
            p.write_text(json.dumps(obj, sort_keys=True, indent=2) + "\n")
            if digest(p) != spec[field + "_sha256"]:
                raise ValueError(f"Generated file mismatch: {p}")
        for d in ["weak", "strong"]:
            data[k, d] = (
                folder / "instance.json",
                folder / (d + ".json"),
                "seeds.json",
                "Generated" if d == "weak" else "One constructive staffing pass",
                None,
            )
    return data


def preflight(out):
    data = datasets()
    folder = out / "inputs"
    folder.mkdir(parents=True)
    starts = {}
    for (k, d), (ip, f, src, credit, price) in data.items():
        a = read(ip)
        p = folder / (k + "-" + d + ".json")
        save(p, clean(a, read(f)))
        score = validate(ip, a, p)
        if price is not None:
            assert score["cost"] == price, (k, d, price, score)
        entry = dict(
            instance=k,
            date=d,
            instance_path=str(ip),
            path=str(p),
            source=src,
            credit=credit,
            instance_hash=digest(ip),
            original_sha256=digest(f),
            **score,
        )
        starts[k, d] = entry
    save(out / "starts.json", list(starts.values()))
    return starts


def design():
    rng = random.Random(30122026)
    public = [(f"{group}{i:02d}", SEEDS[0], DATES) for group in "im" for i in range(1, 31)]
    fresh = [(f"f{i:02d}", seed, ["weak", "strong"]) for seed in SEEDS for i in range(1, 13)]
    rng.shuffle(public)
    rng.shuffle(fresh)
    blocks = []
    while public or fresh:
        blocks.extend(public[:2])
        public = public[2:]
        if fresh:
            blocks.append(fresh.pop())
    tasks = []
    for k, seed, ds in blocks:
        for d in rng.sample(ds, len(ds)):
            for method in rng.sample(ARMS, 4):
                tasks.append(dict(case=k, date=d, method=method, seed=seed, seconds=SECONDS))
    assert len(tasks) == 912
    return [t for t in tasks if t["case"].startswith("f")]


def total():
    x = resource.getrusage(resource.RUSAGE_CHILDREN)
    return x.ru_utime + x.ru_stime


def cell(t, item, dest):
    dest.mkdir(parents=True, exist_ok=False)
    ip = P(item["instance_path"])
    p = P(item["path"])
    s = t["method"]
    budget = t["seconds"]
    assert digest(p) == item["sha256"] and digest(ip) == item["instance_hash"]
    a = read(ip)
    output = dest / "solution.json"
    rt = dest / "imported.json"
    args = [str(ip), str(p), str(output), str(t["seed"]), str(budget)]
    env = {
        **os.environ,
        "OMP_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "PYTHONHASHSEED": "0",
    }
    env.pop("SDU_LOAD_ONLY", None)
    if s == "sdu":
        cmd = ["sdu/sdu-run", *args]
        env["SDU_ROUNDTRIP"] = str(rt)
    else:
        cmd = [sys.executable, "-B", "ours/run.py", *args, s]
    rec = {
        **t,
        "started": stamp(),
        "initial": item["cost"],
        "start_sha256": item["sha256"],
        "instance_sha256": item["instance_hash"],
        "source": item["source"],
        "credit": item["credit"],
        "cmd": cmd,
        "state": "failed",
        "scored_cost": item["cost"],
    }
    save(dest / "started.json", rec)
    try:
        with (dest / "stdout").open("wb") as stdout, (dest / "stderr").open("wb") as stderr:
            tick = total()
            w = time.monotonic()
            proc = sp.Popen(
                cmd, stdout=stdout, stderr=stderr, env=env, stdin=sp.DEVNULL, start_new_session=True
            )
            try:
                ret = proc.wait(timeout=max(30, 4 * budget))
            except sp.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait()
                raise
            finally:
                rec.update(cpu=round(total() - tick, 6), wall=round(time.monotonic() - w, 6))
        assert ret == 0, ("exit", ret, (dest / "stderr").read_text()[-400:])
        meta = json.loads((dest / "stdout").read_text().splitlines()[-1])
        if s == "sdu":
            imported = validate(ip, a, rt)
            assert imported["plan"] == item["plan"] and imported["terms"] == item["terms"], (
                "warm start changed"
            )
            rec.update(imported=imported, first=meta["first_cpu"])
            assert meta["start"] == item["cost"]
            expected = meta["cost"]
        else:
            assert (
                meta["status"] == "complete"
                and meta["start_sha256"] == item["sha256"]
                and meta["before"] == item["cost"]
            )
            rec.update(
                first=meta["first_improvement_cpu"], tested=sum(x["tested"] for x in meta["slots"])
            )
            expected = meta["after"]
        v = validate(ip, a, output)
        assert v["cost"] == expected <= item["cost"]
        rec["validation"] = v
        assert rec["cpu"] <= budget, "over budget"
        rec.update(state="ok", scored_cost=v["cost"], gain=item["cost"] - v["cost"])
    except Exception as e:
        rec["reason"] = str(e)
        (dest / "failure.txt").write_text(traceback.format_exc())
    rec["ended"] = stamp()
    save(dest / "record.json", rec)
    return rec
