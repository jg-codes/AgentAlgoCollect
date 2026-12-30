"""One/two versus three connected date changes for the IHTP seat kernel. Standard library only."""

import heapq
from collections import defaultdict
from functools import lru_cache
from random import Random


def plans(a, b, arm, cap, seed):
    """Return up to cap distinct seat plans using input-order patient indices.

    The input schedule must already be feasible. Calendar and bed screening
    are necessary conditions. Seat must still restore theaters, rooms and staff.
    """
    if arm not in ("base", "three") or type(cap) is not int or cap < 0:
        raise ValueError("arm must be base or three and cap a nonnegative integer")
    if not cap:
        return []
    p = a["patients"]
    n, D = len(p), a["days"]
    w = a["weights"]
    wd, wc, wo = w["patient_delay"], w["continuity_of_care"], w["unscheduled_optional"]
    byid = {q["id"]: q["admission_day"] for q in b["patients"]}
    if len(byid) != n or len(b["patients"]) != n:
        raise ValueError("expected one decision per patient")
    old = [byid[q["id"]] for q in p]
    old = [x if type(x) is int else -1 for x in old]
    doc = [q["surgeon_id"] for q in p]
    duration = [q["surgery_duration"] for q in p]
    lo = [q["surgery_release_day"] for q in p]
    hi = [min(D - 1, q["surgery_due_day"]) if q["mandatory"] else D - 1 for q in p]
    stay = [q["length_of_stay"] for q in p]
    free = {q["id"]: q["max_surgery_time"][:] for q in a["surgeons"]}
    theaters = list(zip(*(q["availability"] for q in a["operating_theaters"]), strict=True))
    room = [sum(q["capacity"] for q in a["rooms"])] * D
    volume = list(map(sum, theaters))
    maxone = list(map(max, theaters))
    onday = [[] for _ in range(D)]
    for q in a["occupants"]:
        for d in range(min(D, q["length_of_stay"])):
            room[d] -= 1
    for i, d in enumerate(old):
        if d < 0:
            if p[i]["mandatory"]:
                raise ValueError("required patient omitted")
            continue
        if not lo[i] <= d <= hi[i]:
            raise ValueError("invalid incumbent date")
        onday[d].append(i)
        free[doc[i]][d] -= duration[i]
        volume[d] -= duration[i]
        for x in range(d, min(D, d + stay[i])):
            room[x] -= 1
    if min(room + volume) < 0 or any(min(v) < 0 for v in free.values()):
        raise ValueError("infeasible start")
    rng = Random(seed)
    perm = list(range(n))
    rng.shuffle(perm)
    tie = {i: k for k, i in enumerate(perm)}

    # Each day is one hexadecimal digit. With at most three arriving and
    # three departing stays, 8 + min(3,free) + departures - arrivals lies
    # in [5,14]. No borrow or carry. Bit 3 is set iff capacity is met.
    prefix = [((1 << (4 * t)) - 1) // 15 for t in range(D + 1)]
    guard = 8 * prefix[D]
    beds = guard + sum(min(3, r) << (4 * t) for t, r in enumerate(room))

    def bedword(i, d):
        return 0 if d < 0 else prefix[min(D, d + stay[i])] - prefix[d]

    previous = [bedword(i, d) for i, d in enumerate(old)]
    deltas = [{} for _ in p]
    gain = [{} for _ in p]
    merit = [{} for _ in p]

    # Each move has an exact two-term saving and a simple length adjustment.
    # This heuristic is not an optimistic bound on the eight-term total.
    def prepare(i, d):
        after = bedword(i, d)
        diff = (wo if old[i] < 0 else (old[i] - lo[i]) * wd) - (wo if d < 0 else (d - lo[i]) * wd)
        deltas[i][d] = previous[i] - after
        gain[i][d] = diff
        merit[i][d] = diff + wc * (previous[i].bit_count() - after.bit_count())

    # Pre-index interchangeable day releases. A release must supply theater
    # minutes and, when needed, minutes from the very same surgeon.
    day_groups = [defaultdict(list) for _ in range(D)]
    for d, items in enumerate(onday):
        for i in items:
            day_groups[d][doc[i], duration[i]].append(i)
    sinks = [[] for _ in p]
    legal = [[] for _ in p]
    for i in range(n):
        if old[i] >= 0 and not p[i]["mandatory"]:
            prepare(i, -1)
        for day in range(lo[i], hi[i] + 1):
            if day == old[i] or maxone[day] < duration[i]:
                continue
            u, v = free[doc[i]][day] - duration[i], volume[day] - duration[i]
            if min(u, v) < 0 and not any(
                v + t >= 0 and u + (g == doc[i]) * t >= 0 for g, t in day_groups[day]
            ):
                continue
            prepare(i, day)
            legal[i].append(day)
            if min(u, v) >= 0:
                sinks[i].append(day)
        sinks[i].sort(key=lambda d: (-merit[i][d], d))

    # Order candidates deterministically, using common seeded ties.
    def rank(i):
        return (not sinks[i], sinks[i][0] if sinks[i] else D, tie[i])

    for day in onday:
        day.sort(key=rank)

    @lru_cache(None)
    def donors(g, t, d):
        need_s = t - free[g][d]
        need_v = t - volume[d]
        return tuple(
            j
            for j in onday[d]
            if duration[j] >= need_v and (need_s <= 0 or (doc[j] == g and duration[j] >= need_s))
        )

    def backs(i, j):
        # Operation j can arrive on i's date after removing i.
        d = old[i]
        return (
            d in deltas[j]
            and d >= 0
            and duration[j] <= free[doc[j]][d] + (doc[i] == doc[j]) * duration[i]
            and duration[j] <= volume[d] + duration[i]
        )

    # Edge i->j means i uses j's old date. Only surgery- or bed-dependent
    # arrivals qualify for a path edge. A cyclic exchange can also be neutral.
    edges = [[] for _ in p]
    for i in range(n):
        for d in legal[i]:
            hard = free[doc[i]][d] < duration[i] or volume[d] < duration[i]
            scarce = hard or ((beds + deltas[i][d]) & guard) != guard
            available = donors(doc[i], duration[i], d)
            if available:
                edges[i].append((d, scarce))
    # Keep a scored heap per move class, never the full Cartesian product.
    pools = defaultdict(list)
    width = min(10, max(4, cap.bit_length() + 1))
    top = max(8, cap * 3)

    def offer(kind, changes, links):
        word = beds
        gross = score = 0
        for i, d in changes:
            word += deltas[i][d]
            gross += gain[i][d]
            score += merit[i][d]
        if word & guard != guard:
            return
        ordered = tuple(sorted(changes))
        record = ((score, gross, links, rng.getrandbits(44)), ordered, kind)
        pool = pools[kind]
        if len(pool) < top:
            heapq.heappush(pool, record)
        elif record > pool[0]:
            heapq.heapreplace(pool, record)

    if arm == "base":

        @lru_cache(None)
        def exchanges(g, t, d, a0):
            # Check the return leg before cropping. Reuse across patients
            # with identical dates, surgeons and surgery durations.
            eligible = (
                j
                for j in donors(g, t, d)
                if a0 in deltas[j]
                and (
                    a0 < 0
                    or (
                        duration[j] <= volume[a0] + t
                        and duration[j] <= free[doc[j]][a0] + (g == doc[j]) * t
                    )
                )
            )
            return heapq.nsmallest(max(width, cap), eligible, key=lambda j: (-merit[j][a0], tie[j]))

        @lru_cache(None)
        def with_sink(g, t, d):
            return [j for j in donors(g, t, d) if sinks[j]][:width]

        for i in perm:
            a0 = old[i]
            for d in sinks[i]:
                offer("admit" if a0 < 0 else "retime", ((i, d),), 0)
            for d, required in edges[i]:
                # Swaps and replacements have different viability filters
                # from retimings. Do not lose the few valid swaps to a fan cap.
                for j in exchanges(doc[i], duration[i], d, a0):
                    if a0 < 0:
                        offer("replace", ((i, d), (j, -1)), int(required))
                    else:
                        offer("swap", ((i, d), (j, a0)), int(required) + int(a0 not in sinks[j]))
                if not required:
                    continue
                for j in with_sink(doc[i], duration[i], d):
                    for e in sinks[j][:width]:
                        if e == a0:
                            continue
                        if a0 >= 0:
                            kind = "linked_retime"
                        elif p[j]["mandatory"]:
                            kind = "admit_move_required"
                        else:
                            kind = "admit_move_elective"
                        offer(kind, ((i, d), (j, e)), 1)
    else:
        # Beam over donor links. A patient can occur only once because all
        # source days differ. Closed paths return to the first source day.
        @lru_cache(None)
        def transit(g, t, d):
            return [j for j in donors(g, t, d) if legal[j]][:width]

        def shortlist(i):
            path = []
            for d, hard in edges[i]:
                for rank, j in enumerate(transit(doc[i], duration[i], d)):
                    path.append((not hard, rank, -merit[i][d], tie[j], j, hard))
            return [(j, flag) for *_, j, flag in heapq.nsmallest(width, path)]

        links = [shortlist(i) for i in range(n)]
        for i in perm:
            origin = old[i]
            for j, hard1 in links[i]:
                first = old[j]
                for k, hard2 in links[j]:
                    second = old[k]
                    if second == origin:
                        continue
                    path = ((i, first), (j, second))
                    if origin >= 0 and backs(i, k):
                        # Rotations have three possible starts. Deduplicate
                        # after screening, because the beam need not see all.
                        offer(
                            "cycle",
                            path + ((k, origin),),
                            int(hard1) + int(hard2) + int(origin not in sinks[k]),
                        )
                    if not (hard1 and hard2):
                        continue
                    for end in sinks[k][:width]:
                        if end in (origin, first):
                            continue
                        offer(
                            "admit_chain" if origin < 0 else "retime_chain", path + ((k, end),), 2
                        )

    # Select the best gross-adjusted plans, retaining at least one per
    # nonempty move family if there is room. Also keep neutral exchanges.
    pool = []
    for group in pools.values():
        pool.extend(group)
    pool.sort(reverse=True)
    used = set()
    distinct = []
    for item in pool:
        if item[1] not in used:
            distinct.append(item)
            used.add(item[1])
    families = {}
    for item in distinct:
        families.setdefault(item[2], item)
    first = list(families.values())[:cap]
    used = {q[1] for q in first}
    kept = first + [q for q in distinct if q[1] not in used][: cap - len(first)]
    kept.sort(reverse=True)
    return [
        dict(
            id=f"{arm}-{j:04d}",
            kind=kind,
            changes=[list(c) for c in change],
            score=key[0],
            calendar_gain=key[1],
            dependencies=key[2],
        )
        for j, (key, change, kind) in enumerate(kept)
    ]


def options(
    a, b, arm, cap, seed, cpu=0.25, rounds=1, nodes=16, fan=2, moves=2, displace=1, budget=395
):
    return dict(
        plans=plans(a, b, arm, cap, seed),
        seed=seed,
        cpu=cpu,
        rounds=rounds,
        nodes=nodes,
        fan=fan,
        moves=moves,
        displace=displace,
        budget=budget,
        threshold=0,
    )
