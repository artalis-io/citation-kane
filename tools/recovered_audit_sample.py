#!/usr/bin/env python3
"""Draws the A2c.5 stage-5 audit of the recovered population: the sampling manifest and the
blind packets, fixed before any adjudication.

Usage: recovered_audit_sample.py --inventory FILE --run RUN_DIR --views DIR --out DIR
                                 [--seed S]

The population is the recovered records of the stage-2 coverage inventory (--inventory,
"recovered"/"records_list": records qualified for application on the verified views and not
in the baseline), each joined to its record in RUN_DIR (the stage-5 run, policy 2) by
instrument, carrier, operation and targets, in order. Strata: recovery mechanism x qualified
for application now, with the sizes set on stage 3's acceptance:

  target_now_indexed        qualified 200
  previously_concatenated   qualified 100, unqualified 50
  recovered_instrument      qualified 75 (all), unqualified 75

Within a stratum, every instrument gets one record and the rest is allocated in proportion
to the instruments' remaining records (largest remainder, capped at their size); records
are drawn uniformly without replacement within each (stratum, instrument) cell. So every
instrument of the population is audited, and every record's inclusion probability is
n_cell / N_cell, recorded with its weight N_cell / n_cell. A stratum whose quota is below
its instrument count is expanded to one per instrument (and the manifest says so).

Packets are blind, as in the A2c audit: the instrument's view (the text the pipeline read),
its promulgation date, the carrier's line and opening words; never the record's targets,
texts, time or level. Boundary packets, one per instrument: the issue's text file and the
instrument's key and heading, to locate its first and last line blind; the region the
partition gave is kept in the manifest only. Writes DIR/manifest.json, DIR/packets.json,
DIR/boundary-packets.json and DIR/manifest.sha256. Python standard library only.
"""
import argparse
import collections
import hashlib
import json
import random
from pathlib import Path

QUOTA = {("target_now_indexed", True): 200, ("target_now_indexed", False): 0,
         ("previously_concatenated", True): 100, ("previously_concatenated", False): 50,
         ("recovered_instrument", True): 75, ("recovered_instrument", False): 75}
APP = "qualified_for_application"


def key(x):
    return (x["instrument"], x["carrier"], x["operation"],
            json.dumps(x.get("targets") or [], ensure_ascii=False, sort_keys=True))


def allocate(sizes, q):
    """One per instrument, the rest in proportion to (size - 1), largest remainder, capped."""
    n = {i: 1 for i in sizes}
    rest = q - len(sizes)
    if rest <= 0:
        return n
    spare = {i: s - 1 for i, s in sizes.items()}
    tot = sum(spare.values())
    if tot <= rest:
        return dict(sizes)
    share = {i: rest * spare[i] / tot for i in sizes}
    for i in sizes:
        n[i] += int(share[i])
    left = rest - sum(int(share[i]) for i in sizes)
    for i in sorted(sizes, key=lambda i: (-(share[i] - int(share[i])), i)):
        if left <= 0:
            break
        if n[i] < sizes[i]:
            n[i] += 1
            left -= 1
    return n


def line_of(text, off):
    return text.count(b"\n", 0, off) + 1


def opening(text, off, words=12):
    s = text[off:off + 600].decode("utf-8", "replace").split()
    return " ".join(s[:words])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--inventory", required=True)
    ap.add_argument("--run", required=True)
    ap.add_argument("--views", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261217)
    a = ap.parse_args()
    rnd = random.Random(a.seed)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    inv = json.load(open(a.inventory, encoding="utf-8"))["recovered"]["records_list"]
    run = collections.defaultdict(list)
    for line in open(Path(a.run) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" in x:
            run[key(x)].append(x)
    idx = {}
    for line in open(Path(a.views) / "mk" / "instruments" / "index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r.get("file"):
            idx[r["key"]] = r
    used = collections.Counter()
    pop = []
    for r in inv:
        k = key(r)
        xs = run.get(k, [])
        if used[k] >= len(xs):
            raise SystemExit(f"recovered_audit_sample: {k} not in the run (or fewer occurrences)")
        x = xs[used[k]]
        used[k] += 1
        pop.append({"mechanism": r["mechanism"], "qualified": x["qualification"]["level"] == APP, "record": x})
    cells = collections.defaultdict(lambda: collections.defaultdict(list))
    for i, p in enumerate(pop):
        cells[(p["mechanism"], p["qualified"])][p["record"]["instrument"]].append(i)
    sample, strata = [], {}
    for st in sorted(cells, key=lambda s: (s[0], not s[1])):
        by = cells[st]
        sizes = {ins: len(v) for ins, v in by.items()}
        q = QUOTA.get(st, 0)
        expanded = 0 < q < len(sizes) or (q == 0 and sizes)
        alloc = allocate(sizes, max(q, len(sizes)))
        strata[f"{st[0]}/{'qualified' if st[1] else 'unqualified'}"] = {
            "population": sum(sizes.values()), "instruments": len(sizes), "quota": q,
            "drawn": sum(alloc.values()), "expanded_to_cover_instruments": bool(expanded)}
        for ins in sorted(by):
            pick = rnd.sample(by[ins], alloc[ins])
            for i in sorted(pick):
                sample.append((st, ins, i, alloc[ins] / sizes[ins], sizes[ins] / alloc[ins]))
    rnd.shuffle(sample)
    manifest, packets = [], []
    texts = {}
    for n, (st, ins, i, pi, w) in enumerate(sample, 1):
        x = pop[i]["record"]
        case = f"rc-{n:04d}"
        f = Path(a.views) / "mk" / "instruments" / x["file"]
        if f not in texts:
            texts[f] = f.read_bytes()
        off = x["carrier_span"][0]
        row = idx.get(x["instrument"], {})
        manifest.append({"case": case, "mechanism": st[0], "qualified": st[1], "instrument": ins,
                         "inclusion_probability": pi, "weight": w, "record": x})
        packets.append({"case": case, "instrument": x["instrument"], "file": str(f),
                        "promulgated": row.get("date"), "carrier_offset": off,
                        "line": line_of(texts[f], off), "opening_words": opening(texts[f], off)})
    boundary = []
    for k, ins in enumerate(sorted({p["record"]["instrument"] for p in pop}), 1):
        row = idx[ins]
        boundary.append({"case": f"rb-{k:03d}", "instrument": ins, "heading": row.get("heading"),
                         "issue_text": row["issue_text"], "promulgated": row.get("date")})
    regions = {b["case"]: {"instrument": b["instrument"], "start": idx[b["instrument"]]["start"],
                           "end": idx[b["instrument"]]["end"], "region": idx[b["instrument"]]["region"],
                           "issue_text": b["issue_text"]} for b in boundary}
    m = {"version": "cik-recovered-audit/1", "seed": a.seed, "inventory": a.inventory, "run": a.run,
         "views": a.views, "population": len(pop), "instruments": len(boundary), "strata": strata,
         "records": len(manifest), "sample": manifest, "boundary_regions": regions}
    (out / "manifest.json").write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "packets.json").write_text(json.dumps(packets, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out / "boundary-packets.json").write_text(json.dumps(boundary, ensure_ascii=False, indent=1) + "\n",
                                               encoding="utf-8")
    h = hashlib.sha256((out / "manifest.json").read_bytes()).hexdigest()
    (out / "manifest.sha256").write_text(f"{h}  manifest.json\n")
    print(json.dumps({"population": len(pop), "instruments": len(boundary), "records": len(manifest),
                      "strata": strata, "manifest_sha256": h}, indent=1))


if __name__ == "__main__":
    main()
