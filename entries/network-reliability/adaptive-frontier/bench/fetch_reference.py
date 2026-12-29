"""Fetch the pinned reference implementation, or verify a local checkout."""

import hashlib
import os
import sys
from pathlib import Path
from urllib.request import urlopen

REV = "c52cc752651af696bd5d7baaddedefaad85fff61"
BASE = f"https://raw.githubusercontent.com/jg-codes/msreliability/{REV}/"
HASHES = {
    "src/msreliability/__init__.py": "c001fa906de74d4028e459344e5f56791c6ce19ca3b10916bc1fc304202293c3",
    "src/msreliability/core.py": "5498f310b9c9587fe6c085277952a94e6f86b125c9011734771c001e613c2cd2",
    "src/msreliability/reduce.py": "0d32931669981bfd8e0c284df35e54c74782c05ff9da1dcf116af0d15eb39b85",
    "LICENSE": "25985b35122dfe0b404854960aa39db57ba4ec4dbac14ae07a2b06114a7b3ff2",
}


def fetch(directory):
    source = os.environ.get("REFERENCE_DIR")
    for path, digest in HASHES.items():
        if source:
            data = (Path(source) / path).read_bytes()
        else:
            with urlopen(BASE + path, timeout=30) as r:
                data = r.read()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"reference checksum mismatch for {path}")
        target = directory / path
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_bytes(data)


if __name__ == "__main__":
    fetch(Path(sys.argv[1]))
