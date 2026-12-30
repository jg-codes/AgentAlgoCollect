"""Generate reproducible, visible edits to four SDU source files. Keep originals intact."""

import difflib
from pathlib import Path

base = Path("upstream/src")
out = Path(".build")
out.mkdir(exist_ok=True)
edits = []


def emit(name, source):
    inp = base / name
    modified = (
        "// Modified for single-process CPU budgets and shared warm starts. See README.md.\n"
        + source
    )
    (out / name).write_text(modified)
    edits.extend(
        difflib.unified_diff(
            inp.read_text().splitlines(True),
            modified.splitlines(True),
            fromfile=str(inp),
            tofile=str(out / name),
        )
    )


main = (base / "main.cpp").read_text()
assert main.count("int main(") == 1
emit("main.cpp", main.split("int main(")[0] + '#include "warm.cpp"\n')
algo = (base / "algorithms.cpp").read_text()
# Keep internal duration arithmetic (including run3's 120s adjustment)
# intact. The four search configurations now run serially.
algo = algo.replace("std::chrono::system_clock::now()", "virtual_cpu()")
assert algo.count("while (gen.move_next()) {") == 1
algo = algo.replace(
    "while (gen.move_next()) {",
    """unsigned check_period=0;
        while (gen.move_next()) {
            if ((++check_period & 255U)==0 && virtual_cpu()-start """
    ">= std::chrono::duration<double>(duration)) return;",
)
# Record only bests actually recognized by the unchanged SDU search.
assert algo.count("best_eval = s.evaluation;") == 6
algo = algo.replace(
    "best_eval = s.evaluation;\n", "best_eval = s.evaluation;\n            observe(s);\n"
)
emit("algorithms.cpp", algo + "\n")
# Empty domains crash the original move generators. Remove only provably
# unschedulable optional patients, before computing all adjacency tables.
prob = (base / "problem.cpp").read_text()
mark = "    // Patient values"
assert prob.count(mark) == 1
prob = prob.replace(
    mark,
    """    std::erase_if(p.patients,[&](const Patient& a){
        if (a.mandatory) return false;
        const auto& capacity=p.surgeons.at(a.surgeon_index).max_surgery_time;
        for(int d=a.surgery_release_day;d<p.days;++d)
            if(capacity.at(d)>=a.surgery_duration) return false;
        fixed_out.insert(a.id);
        return true;
    });
"""
    + mark,
)
emit("problem.cpp", prob)
sol = (base / "solution_data.cpp").read_text()
mark = "    // Write nurses"
assert sol.count(mark) == 1
sol = sol.replace(
    mark,
    """    for(const auto& id:fixed_out)
        data["patients"].push_back(json{{"id",id},{"admission_day","none"}});
"""
    + mark,
)
emit("solution_data.cpp", sol)
(out / "changes.diff").write_text("".join(edits))
srcs = [
    f'#include "{f.name}"'
    for f in sorted(base.glob("*.cpp"))
    if f.name not in ("main.cpp", "algorithms.cpp")
]
(out / "unity.cpp").write_text(
    '#include <bits/stdc++.h>\n#include "main.cpp"\n#include "algorithms.cpp"\n'
    + "\n".join(srcs)
    + "\n"
)
