#!/usr/bin/env python3
"""Record-level isolation on the corpus (A2c.5 stage 2, design § 4C).

Usage: isolation_corpus.py [--data DIR] [--sample N] [--out FILE]

For one adjacent pair of established instruments (A, B) in every N-th issue (default 5,
the stage-1 metamorphic sample), four texts of the issue go through the verifier, the view
and the amendment parser (build/ingest-dump --views, build/amend-dump):

  original       the issue as it is
  swap           A and B exchanged in the body (the contents unchanged)
  drop_entry     B's contents entry removed
  drop_heading   B's heading line removed

The property, for A in every variant: either A is not established (none of its records is
read), or A's region adjoins an unresolved region (its source is marked open, Q_SRC_UNRESOLVED, so
every record is held by Q_PRE_SOURCE), or A's records are exactly those of the original:
the same carriers, operations, targets, commencement, support and texts. Record digests,
which also bind every span relative to the view, are reported apart: the cleaning is
page-level, so an exchange that moves a page edge can keep or drop a furniture line inside
A's view and shift its spans without changing a record. Any other outcome is a violation: A's records
changed while nothing marked A's source as open. (That a marked source holds every record
below application is the library's: test_qualify, test_isolation.)

Writes OUT (default DIR/eval/a2c5/stage2/isolation.json). Exits 1 on a violation. Python
standard library only.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DUMP = ROOT / "build" / "ingest-dump"
AMEND = ROOT / "build" / "amend-dump"
Q_SRC_UNRESOLVED = 2


def partition(path):
    r = subprocess.run([str(DUMP), str(path)], capture_output=True, check=True)
    return json.loads(r.stdout)


def records_of(path, key, date, workdir):
    """A's records in the issue text at path: (status, records) with status one of
    'absent', 'held', 'clean'"""
    part = partition(path)
    regs = part["regions"]
    idx = next((i for i, g in enumerate(regs) if g[2] == "instrument" and g[3] == key), None)
    if idx is None:
        return "absent", []
    held = any(0 <= j < len(regs) and regs[j][2] == "unresolved" for j in (idx - 1, idx + 1))
    vdir = Path(tempfile.mkdtemp(dir=workdir))
    r = subprocess.run([str(DUMP), "--views", str(path), str(vdir)], capture_output=True, check=True)
    view = next(json.loads(l) for l in r.stdout.decode().splitlines() if json.loads(l)["region"] == idx)
    vf = vdir / f"{view['k']:02d}.txt"
    src = Q_SRC_UNRESOLVED if held else 0
    out = subprocess.run([str(AMEND), "--source", str(src), key, date, str(vf)], capture_output=True,
                         check=True).stdout.decode("utf-8", errors="replace")
    recs = []
    for line in out.splitlines():
        x = json.loads(line)
        if "operation" not in x:
            continue
        recs.append({"carrier": x["carrier"], "operation": x["operation"], "targets": x["targets"],
                     "commences": x["commences"], "executes": x["executes"], "support": x["support"],
                     "old_text": x.get("old_text"), "new_text": x.get("new_text"),
                     "record": x["ids"]["record"]})
    return ("held" if held else "clean"), recs


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--sample", type=int, default=5)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    data = Path(a.data)
    text_dir = data / "mk" / "text-raw"
    parts = {}
    for line in open(data / "eval" / "a2c5" / "ingest" / "partitions.jsonl", encoding="utf-8"):
        x = json.loads(line)
        parts[Path(x["file"]).stem] = x
    report, violations, cases = collections.Counter(), [], 0
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        for issue in sorted(parts)[::a.sample]:
            p = parts[issue]
            data_b = (text_dir / f"{issue}.txt").read_bytes()
            regs = p["regions"]
            ents = {e[4]: e for e in p["entries_list"] if e[3] == 1}
            first_entry = p["entries_list"][0][4] if p["entries_list"] else None
            pair = None
            for i in range(len(regs) - 1):
                ra, rb = regs[i], regs[i + 1]
                if (ra[2] == "instrument" and rb[2] == "instrument" and ra[3] in ents and rb[3] in ents
                        and rb[3] != first_entry and not ra[3].startswith("D:")):
                    pair = (ra, rb)
                    break
            if not pair:
                continue
            ra, rb = pair
            eb = ents[rb[3]]
            nl = data_b.find(b"\n", rb[0])
            variants = {
                "original": data_b,
                "swap": data_b[:ra[0]] + data_b[rb[0]:rb[1]] + data_b[ra[0]:ra[1]] + data_b[rb[1]:],
                "drop_entry": data_b[:eb[0]] + data_b[eb[1]:],
                "drop_heading": data_b[:rb[0]] + data_b[nl + 1:],
            }
            res = {}
            for name, text in variants.items():
                f = work / f"{issue}.txt"  # the file name gives the year (font folds)
                f.write_bytes(text)
                res[name] = records_of(f, ra[3], p["date"], work)
            cases += 1
            st0, r0 = res["original"]
            def content(rs):
                return [(x["carrier"], x["operation"], x["targets"], x["commences"], x["executes"],
                         x["support"], x["old_text"], x["new_text"]) for x in rs]
            base = content(r0)
            base_digests = [x["record"] for x in r0]
            for name in ("swap", "drop_entry", "drop_heading"):
                st, rs = res[name]
                if st == "absent":
                    report[f"{name}:A not established"] += 1
                    continue
                if st == "held":
                    # the region is marked open (--source 2): a witness cannot lift any of A's
                    # records past identity (Q_PRE_SOURCE, test_qualify and test_isolation)
                    report[f"{name}:A held (adjoins unresolved)"] += 1
                    continue
                same = content(rs) == base
                if same and [x["record"] for x in rs] == base_digests:
                    report[f"{name}:A records identical"] += 1
                elif same:
                    # the same records, their spans shifted: the cleaning is page-level, and the
                    # exchange moved a page edge, so a furniture line at it is kept or dropped
                    report[f"{name}:A records identical in content, spans shifted by cleaning"] += 1
                else:
                    report[f"{name}:A records CHANGED"] += 1
                if not same:
                    violations.append({"issue": issue, "variant": name, "a": ra[3], "b": rb[3],
                                       "original": len(base), "now": len(rs)})
    rep = {"version": "cik-isolation/1", "sample": a.sample, "pairs": cases, "report": dict(sorted(report.items())),
           "violations": violations}
    out = Path(a.out) if a.out else data / "eval" / "a2c5" / "stage2" / "isolation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("pairs", "report")}, ensure_ascii=False, indent=1))
    print(f"isolation_corpus: {len(violations)} violations")
    sys.exit(1 if violations else 0)


if __name__ == "__main__":
    main()
