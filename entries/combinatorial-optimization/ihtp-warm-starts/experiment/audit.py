"""Stand-alone IHTP checker for the public i/m instances.
Read the raw input and decisions directly. Do not rely on solver state.
"""

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path


def read(p):
    def nodups(items):
        assert len(dict(items)) == len(items)
        return dict(items)

    return json.loads(Path(p).read_text(), object_pairs_hook=nodups)


def digest(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def by_id(seq):
    index = {p["id"]: p for p in seq}
    assert len(seq) == len(index)
    return index


def grade(ins, sol):
    D = ins["days"]
    H = ins["shift_types"]
    rooms = by_id(ins["rooms"])
    weights = ins["weights"]
    ages = ins["age_groups"]
    cases = by_id(ins["patients"])
    occ = by_id(ins["occupants"])
    assert not set(cases) & set(occ)
    record = by_id(sol["patients"])
    assert set(record) == set(cases)
    staff = by_id(ins["nurses"])
    shift = {}
    for n, worker in staff.items():
        for h in worker["working_shifts"]:
            key = (h["day"], h["shift"], n)
            assert key not in shift and h["shift"] in H and 0 <= h["day"] < D
            shift[key] = h["max_load"]
    nurse = {}
    for n, worker in by_id(sol["nurses"]).items():
        assert n in staff
        handled = set()
        for h in worker["assignments"]:
            d, t = h["day"], h["shift"]
            assert (d, t, n) in shift and (d, t) not in handled
            handled.add((d, t))
            for r in h["rooms"]:
                assert r in rooms and (d, t, r) not in nurse
                nurse[d, t, r] = n
    surgeons = by_id(ins["surgeons"])
    theatres = by_id(ins["operating_theaters"])
    minutes = Counter()
    minutes_ot = Counter()
    booked = defaultdict(set)
    deferred = delay = 0
    use = defaultdict(list)
    deficits = {}
    carers = defaultdict(set)
    work = Counter()
    patient_staff = {}
    for p, u in (cases | occ).items():
        if p in cases:
            q = record[p]
            d = q["admission_day"]
            if d == "none":
                assert not u["mandatory"]
                deferred += 1
                continue
            assert type(d) is int and u["surgery_release_day"] <= d < D
            if u["mandatory"]:
                assert d <= u["surgery_due_day"]
            r = q["room"]
            assert r not in u["incompatible_room_ids"]
            t = q["operating_theater"]
            s = u["surgeon_id"]
            minutes[d, s] += u["surgery_duration"]
            minutes_ot[d, t] += u["surgery_duration"]
            assert minutes[d, s] <= surgeons[s]["max_surgery_time"][d]
            assert minutes_ot[d, t] <= theatres[t]["availability"][d]
            booked[d, s].add(t)
            delay += d - u["surgery_release_day"]
        else:
            d, r = 0, u["room_id"]
        for day in range(d, min(D, d + u["length_of_stay"])):
            use[day, r].append(u)
            for j, h in enumerate(H):
                n = nurse[day, h, r]
                z = (day - d) * len(H) + j
                deficits[day, h, p] = max(0, u["skill_level_required"][z] - staff[n]["skill_level"])
                work[day, h, n] += u["workload_produced"][z]
                carers[p].add(n)
                patient_staff[day, h, p] = n
    mix = 0
    for (_d, r), group in use.items():
        assert len({g["gender"] for g in group}) == 1 and len(group) <= rooms[r]["capacity"]
        a = [ages.index(g["age_group"]) for g in group]
        mix += max(a) - min(a)
    overload = {k: max(0, work[k] - c) for k, c in shift.items()}
    weighted = dict(
        RoomAgeMix=mix * weights["room_mixed_age"],
        RoomSkillLevel=sum(deficits.values()) * weights["room_nurse_skill"],
        ContinuityOfCare=sum(map(len, carers.values())) * weights["continuity_of_care"],
        ExcessiveNurseWorkload=sum(overload.values()) * weights["nurse_eccessive_workload"],
        OpenOperatingTheater=len(minutes_ot) * weights["open_operating_theater"],
        SurgeonTransfer=sum(len(t) - 1 for t in booked.values()) * weights["surgeon_transfer"],
        PatientDelay=delay * weights["patient_delay"],
        ElectiveUnscheduledPatients=deferred * weights["unscheduled_optional"],
    )
    return weighted, dict(
        carers=carers,
        deficits=deficits,
        overload=overload,
        bookings=record,
        nurse=nurse,
        shift=shift,
        patient_staff=patient_staff,
        active=set(work),
    )
