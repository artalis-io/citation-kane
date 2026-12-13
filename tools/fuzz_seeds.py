#!/usr/bin/env python3
"""Write fuzz seeds into a libFuzzer corpus directory (make fuzz).

Usage: fuzz_seeds.py DIR FILE...

Each line of each FILE becomes one seed file (a gold record's text for
.jsonl files, the raw line otherwise), named by its SHA-1, so reruns add
nothing twice. Python standard library only.
"""
import hashlib
import json
import sys
from pathlib import Path


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    n = 0
    for name in sys.argv[2:]:
        for line in open(name, encoding="utf-8"):
            line = line.rstrip("\n")
            if not line:
                continue
            data = json.loads(line)["text"] if name.endswith(".jsonl") else line
            raw = data.encode("utf-8")
            (out / hashlib.sha1(raw).hexdigest()).write_bytes(raw)
            n += 1
    print(f"fuzz_seeds: {n} seeds in {out}")


if __name__ == "__main__":
    main()
