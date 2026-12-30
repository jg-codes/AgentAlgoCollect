"""Generate the README registry, or inspect metadata as JSON without running entry code."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate  # noqa: E402

START, END = "<!-- registry:start -->", "<!-- registry:end -->"


def catalog(domain: str | None = None, status: str | None = None) -> dict:
    entries = []
    for folder, e in gate.load_entries():
        if domain and e["domain"] != domain or status and e["status"] != status:
            continue
        flags = e.get("gate", {})
        todo = [key for key in gate.criteria(e) if not flags.get(key, {}).get("pass")]
        entries.append(
            {
                "path": folder.relative_to(gate.ROOT).as_posix(),
                "id": f"{e['domain']}/{e['id']}",
                "title": e["title"],
                "status": e["status"],
                "track": e["track"],
                "problem": e["problem_card"],
                "flagship": e.get("flagship"),
                "plan": e.get("plan"),
                "reproduce": e.get("reproduce") or None,
                "limits": e.get("limits", []),
                "open_checks": todo,
            }
        )

    def index(rows: list) -> list:
        return [
            {
                "id": f"{v['domain']}/{v['id']}",
                "title": v["title"],
                "path": path.relative_to(gate.ROOT).as_posix(),
            }
            for path, v in rows
            if domain is None or v["domain"] == domain
        ]

    return {
        "schema_version": 1,
        "entries": entries,
        "problems": index(gate.load_problems()),
        "benchmarks": index(gate.load_benchmarks()),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="fail if the README is out of date")
    mode.add_argument("--json", action="store_true", help="print a read-only catalog on stdout")
    parser.add_argument("--domain", help="limit the JSON catalog to one domain")
    parser.add_argument("--status", choices=["proposed", "candidate", "confirmed", "negative"])
    args = parser.parse_args()
    if args.json:
        print(json.dumps(catalog(args.domain, args.status), ensure_ascii=False, default=str))
        return 0
    if args.domain or args.status:
        parser.error("filters require --json")
    readme = gate.ROOT / "README.md"
    text = readme.read_text()
    a, b = text.index(START) + len(START), text.index(END)
    new = text[:a] + "\n" + gate.table(gate.load_entries()) + "\n" + text[b:]
    if args.check:
        if new != text:
            print("README registry table is stale. Run python tools/registry.py")
            return 1
        print("registry table up to date")
    else:
        readme.write_text(new)
    return 0


if __name__ == "__main__":
    sys.exit(main())
