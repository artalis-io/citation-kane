#!/usr/bin/env python3
"""Experimental A3, Phase 2.3 (`mech`, single-root time, docs/a3/mt-p23-mech.md): the independent
verifier's own reading of each inventoried instrument's commencement clauses, as typed evidence
for tools/mt_act_inventory.py annotate --verifier-clauses.

The verifier (src/verify) refuses a record's time as `contradicted` when its reading of the
governing clause differs from the record's. That verdict carries no date. This tool records, per
instrument, every commencement clause the verifier reads (build/verify-dump clauses VIEW DATE):
its time kind (date, event, unread), its date and the clause's opening words. annotate uses it to
tell a contradiction by another date (never overridden) from one where the verifier read no date
for the clause at all (time kind event or unread: its contradiction is no contrary date).

Reads only the act inventory (instrument, view file, promulgation date) and the views next to the
index; runs the verifier's dump program.

  mt_verifier_clauses.py --index I --inventory INV.json --dump build/verify-dump --out V.json
  mt_verifier_clauses.py --self-test
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys


def ws(s):
    return " ".join((s or "").split())


def parse(out):
    """verify-dump clauses output -> [{kind, date, text}]"""
    cl, cur = [], None
    for line in out.split("\n"):
        m = re.match(r"^\[(\d+)\] (date|event|unread) ?(\S*) eu=", line)
        if m:
            text = line.split("  | ", 1)[1] if "  | " in line else ""
            cur = {"kind": m.group(2), "date": m.group(3) if m.group(2) == "date" else None, "text": text}
            cl.append(cur)
        elif line.startswith("UNREAD | ") or line.startswith("clauses "):
            cur = None
        elif cur is not None:
            cur["text"] += "\n" + line
    for c in cl:
        c["text"] = ws(c["text"])
    return cl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index")
    ap.add_argument("--inventory")
    ap.add_argument("--dump")
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        x = parse("clauses 2 unreadable 0 foreign 0\n[0] date 2026-07-29 eu=0 partial=0 exc=5 exs=0 : whole()  | Ez a "
                  "törvény\nlép hatályba\n[1] event  eu=0 partial=0 exc=0 exs=0 : container(1)  | A 19–34. alcím\n"
                  "UNREAD | x\n")
        ok = x == [{"kind": "date", "date": "2026-07-29", "text": "Ez a törvény lép hatályba"},
                   {"kind": "event", "date": None, "text": "A 19–34. alcím"}]
        print("mt_verifier_clauses: self-test", "passed" if ok else "FAILED")
        sys.exit(0 if ok else 1)
    if not (a.index and a.inventory and a.dump and a.out):
        sys.exit(__doc__)
    vdir = os.path.dirname(os.path.realpath(a.index))
    inv = json.load(open(a.inventory, encoding="utf-8"))
    dump = os.path.realpath(a.dump)
    out = {}
    for i in inv["inventory"]:
        if i.get("decision"):
            continue
        p = os.path.join(vdir, i["file"])
        r = subprocess.run([dump, "clauses", p, i["promulgated"]], capture_output=True)
        out[i["instrument"]] = {"file": i["file"], "status": r.returncode,
                                "clauses": parse(r.stdout.decode("utf-8", "replace")) if r.returncode == 0 else None}
    h = hashlib.sha256(open(dump, "rb").read()).hexdigest()
    json.dump({"version": "cik-a3-p23-verifier-clauses/1", "dump_sha256": h, "instruments": out},
              open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({"instruments": len(out), "failed": sum(1 for v in out.values() if v["status"])}))


if __name__ == "__main__":
    main()
