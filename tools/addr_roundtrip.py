#!/usr/bin/env python3
"""Round trip every address of the label sets through src/addr.

Usage: addr_roundtrip.py --bin build/test_addr LABELS.jsonl... [--json]

Collects every address a label set holds (targets, range ends, carrier,
after, instruction_acts_on, source_annex) and passes it through
`test_addr --roundtrip`: each must parse and format back byte for byte, or
be reported as outside the canonical grammar. Python standard library only.
"""
import argparse
import collections
import json
import subprocess


def addresses(path):
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        for t in r.get("targets") or []:
            if isinstance(t, str):
                yield t
            elif isinstance(t, dict):
                for k in ("addr", "from", "to"):
                    if t.get(k):
                        yield t[k]
        for k in ("carrier", "after", "instruction_acts_on", "source_annex"):
            if isinstance(r.get(k), str) and r[k]:
                yield r[k]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--bin", required=True)
    ap.add_argument("labels", nargs="+")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = {}
    for f in a.labels:
        addrs = sorted(set(addresses(f)))
        out = subprocess.run([a.bin, "--roundtrip"], input="\n".join(addrs) + "\n", capture_output=True,
                             text=True, encoding="utf-8", check=True).stdout.splitlines()
        res = collections.Counter(l.split("\t", 1)[0] for l in out)
        rep[f] = {"addresses": len(addrs), **res,
                  "not_ok": [l.split("\t", 1)[1] for l in out if not l.startswith("ok")]}
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        for f, r in rep.items():
            print(f"{f}: {r['addresses']} addresses, ok {r.get('ok', 0)}, reject {r.get('reject', 0)}, "
                  f"mismatch {r.get('mismatch', 0)}")
            for x in r["not_ok"]:
                print("   ", x)


if __name__ == "__main__":
    main()
