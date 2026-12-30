"""Small synthetic IHTP arrivals and a deterministic feasibility-first warm roster."""

from collections import defaultdict
from random import Random


def make(seed, pressure):
    g = Random(seed)
    D = g.choice((9, 10, 11))
    shifts = ["early", "late", "night"]
    ages = ["infant", "adult", "elderly"]
    weights = dict(
        room_mixed_age=g.choice([3, 5, 8]),
        room_nurse_skill=g.choice([4, 7, 10]),
        continuity_of_care=g.choice([1, 2, 4]),
        nurse_eccessive_workload=g.choice([4, 7, 10]),
        open_operating_theater=g.choice([20, 45, 75]),
        surgeon_transfer=g.choice([5, 10, 20]),
        patient_delay=g.choice([5, 10, 15]),
        unscheduled_optional=g.choice([110, 180, 270, 500]),
    )
    rooms = [dict(id=f"r{i}", capacity=g.choice([2, 2, 3])) for i in range(g.choice([8, 9, 10]))]
    surgeons = [
        dict(id=f"s{i}", max_surgery_time=[g.choice([120, 150, 180, 210, 240]) for _ in range(D)])
        for i in range(3)
    ]
    choices = [150, 180, 195, 210] if pressure else [195, 210, 240, 255]
    ots = [dict(id=f"t{i}", availability=[g.choice(choices) for _ in range(D)]) for i in range(2)]
    staff = [
        dict(id=f"n{i:02d}", skill_level=k, working_shifts=[])
        for i, k in enumerate([0, 1, 2, 2] * 3)
    ]
    for d in range(D):
        for j, h in enumerate(shifts):
            for nurse in g.sample(staff[j * 4 : j * 4 + 4], g.choice([3, 3, 4])):
                nurse["working_shifts"].append(dict(day=d, shift=h, max_load=g.randint(6, 11)))

    def person(pid, stay):
        return dict(
            id=pid,
            gender=g.choice("AB"),
            length_of_stay=stay,
            age_group=g.choice(ages),
            skill_level_required=[g.choice([0, 1, 1, 2]) for _ in range(stay * 3)],
            workload_produced=[g.choice([1, 1, 2, 2, 3]) for _ in range(stay * 3)],
        )

    beds = defaultdict(list)
    occupants = []
    for i, r in enumerate(g.sample(rooms, g.choice([1, 2, 3]))):
        o = person(f"a{i}", g.choice([1, 2, 3]))
        o["room_id"] = r["id"]
        occupants.append(o)
        for day in range(o["length_of_stay"]):
            beds[day, r["id"]].append((o, 0))
    R = [r["id"] for r in rooms]
    ops = []
    arrivals = list(range(D)) * 4
    late = g.choice([0, 1, 2, 3])
    arrivals += [g.randrange(D) for _ in range(late)]
    for i, day in enumerate(arrivals):
        p = person(None, g.choice([1, 2, 3, 3, 4, 5]))
        dur = g.choice([45, 60, 75, 90, 90, 105, 120, 150])
        p.update(
            surgery_release_day=day,
            surgery_duration=dur,
            surgeon_id=g.choice(surgeons)["id"],
            incompatible_room_ids=g.sample(R, g.choice([0, 1, 1, 2, 3, 4])),
            mandatory=False,
        )
        ops.append((p, i >= 4 * D, g.random() < 0.78, g.randrange(3), g.random()))
    g.shuffle(ops)
    patients = [o[0] for o in ops]
    for i, p in enumerate(patients):
        p["id"] = f"p{i:02d}"
    minutes = {s["id"]: list(s["max_surgery_time"]) for s in surgeons}
    avail = {t["id"]: list(t["availability"]) for t in ots}
    booking = {}
    failed_priority = 0
    for p, pending, priority, slack, _ in sorted(
        ops, key=lambda o: (o[1], not o[2], o[0]["surgery_release_day"], o[4])
    ):
        pid, s, dur = p["id"], p["surgeon_id"], p["surgery_duration"]
        booking[pid] = dict(id=pid, admission_day="none")
        if pending:
            continue
        for d in range(p["surgery_release_day"], D):
            feasible = [t for t in avail if avail[t][d] >= dur]
            if minutes[s][d] < dur or not feasible:
                continue
            days = range(d, min(D, d + p["length_of_stay"]))
            free = [
                r["id"]
                for r in rooms
                if r["id"] not in p["incompatible_room_ids"]
                and all(
                    len(beds[z, r["id"]]) < r["capacity"]
                    and all(other["gender"] == p["gender"] for other, _ in beds[z, r["id"]])
                    for z in days
                )
            ]
            if not free:
                continue
            t = min(feasible, key=lambda t: (avail[t][d], g.random()))

            def ward_cost(r, p=p, days=days):
                return (
                    sum(
                        abs(ages.index(u["age_group"]) - ages.index(p["age_group"]))
                        for z in days
                        for u, _ in beds[z, r]
                    ),
                    -sum(len(beds[z, r]) for z in days),
                    g.random(),
                )

            r = min(free, key=ward_cost)
            if priority:
                p.update(mandatory=True, surgery_due_day=min(D - 1, d + slack))
            minutes[s][d] -= dur
            avail[t][d] -= dur
            for z in days:
                beds[z, r].append((p, d))
            booking[pid].update(admission_day=d, room=r, operating_theater=t)
            break
        if priority and not p["mandatory"]:
            failed_priority += 1
    ins = dict(
        days=D,
        shift_types=shifts,
        skill_levels=3,
        age_groups=ages,
        weights=weights,
        occupants=occupants,
        patients=patients,
        surgeons=surgeons,
        operating_theaters=ots,
        rooms=rooms,
        nurses=staff,
    )
    sol = dict(patients=[booking[p["id"]] for p in patients], nurses=staff_roster(ins, beds, g))
    return (
        ins,
        sol,
        dict(
            pending=late,
            priority_overflow=failed_priority,
            omitted=sum(x["admission_day"] == "none" for x in sol["patients"]),
        ),
    )


def staff_roster(ins, beds, g):
    """Cover every room, including vacant rooms. Avoid a deliberate poor nurse assignment."""
    shifts = ins["shift_types"]
    w = ins["weights"]
    workers = ins["nurses"]
    duty = defaultdict(dict)
    skill = {n["id"]: n["skill_level"] for n in workers}
    for n in workers:
        for x in n["working_shifts"]:
            duty[x["day"], x["shift"]][n["id"]] = x["max_load"]
    assignments = {n["id"]: [] for n in workers}
    contacts = defaultdict(set)
    for d in range(ins["days"]):
        for j, h in enumerate(shifts):
            limit = duty[d, h]
            load = defaultdict(int)
            rooms = defaultdict(list)
            todo = []
            for r in ins["rooms"]:
                group = [(p, (d - start) * 3 + j) for p, start in beds[d, r["id"]]]
                work = sum(p["workload_produced"][k] for p, k in group)
                todo.append((-work, g.random(), r["id"], group))
            for minus, _, r, group in sorted(todo):

                def score(n, load=load, minus=minus, limit=limit, group=group, rooms=rooms):
                    extra = max(0, load[n] - minus - limit[n]) - max(0, load[n] - limit[n])
                    cost = w["nurse_eccessive_workload"] * extra + sum(
                        w["room_nurse_skill"] * max(0, p["skill_level_required"][k] - skill[n])
                        + w["continuity_of_care"] * (n not in contacts[p["id"]])
                        for p, k in group
                    )
                    return cost, -skill[n], load[n] - limit[n], len(rooms[n]), g.random()

                n = min(limit, key=score)
                rooms[n].append(r)
                load[n] -= minus
                for p, _k in group:
                    contacts[p["id"]].add(n)
            for n in limit:
                assignments[n].append(dict(day=d, shift=h, rooms=rooms[n]))
    return [dict(id=n, assignments=a) for n, a in assignments.items()]
