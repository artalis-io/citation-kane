#!/usr/bin/env python3
"""Draws the A2c.6 independent audit (docs/design/a2c6-audit-preregistration.md): the freeze
record, the sampling manifest and the blind packets, fixed before any reading.

Usage: a2c6_audit_sample.py [--data DIR] [--out DIR] [--seed S]

The frozen configuration is read from the data directory (--data, default
~/artalis.io/data/citation-kane): the final policy-3 run (eval/a2c6/final), its witnesses, the
devq partitions, views and lexicon, the uncovered-formula accounting, the stage-5 run and its
coverage inventory, the 1,007 guard-development instruments and every earlier audit sample.
On the first run OUT/freeze.json is written with every input's SHA-256 (and aggregate digests
of the view, witness and repair-map files); every run, the first included, re-hashes the
inputs and refuses to draw if any differs from the freeze record.

Record-level audit, 1,600 records (second registration: E added by the lead before any
reading). Each application-qualified record (or, for R, held record) is in at most one
stratum, by the precedence C > R > D > E > U:
  C  corrected, application-qualified now:
       C1 payload-repaired (a text field VERIFIED_NORMALISATION)                       100
       C2 other changed: stage-5 level differed, or recovered by A2c.5 (the stage-5
          run's coverage inventory), and not C1                                          100
  R  newly withheld: application-qualified in stage 5, held by policy 3 for an
     integrity reason (qualification bits 23-29); strata by primary reason
     (PRIMARY order), proportional with a minimum of 15 each                             200
  D  development: in the 1,007 guard-development instruments                             400
  E  earlier-audited: in an instrument of an earlier audit sample, outside the guard
     set, and not itself an earlier audit case (those are counted, not sampled)          200
  U  untouched: outside the guard-development instruments and outside every
     instrument of an earlier audit sample                                               600
A sampled record that was itself an earlier audit case (possible in C, R and D), or lies in
an earlier-audited or guard instrument, is flagged in the manifest, never excluded. Every
stratum draws from its own stream, so adding E left C, R, D and U as first drawn. Within
every stratum (or R reason stratum):
systematic PPS over the instruments (their records in the stratum, seeded order), one
record uniformly per hit, so every record's inclusion probability is n / N and its weight
N / n (an instrument larger than N / n receives several hits; its instrument probability is
min(1, n * size / N)). A reserve of 10% (at least 5), drawn the same way with its own stream,
replaces in order a unit whose view or issue PDF is missing or whose view digest differs
from the record's (`ids.text`); nothing else is replaced.

Instrument-level audit, 180 instruments (one view each), among views whose account holds
at least one amendment formula other than its own lifecycle (size = formulas - own):
  representative  60 U views, 60 D views: PPS without replacement (systematic, certainty
                  units removed iteratively), pi = n * size / total
  targeted        60 views with an uncovered formula, not drawn above, each assigned to one
                  construction by CONSTRUCTIONS order (rarest first); the allocation is
                  TARGETED; simple random sampling within, pi = n_h / N_h
Packets are blind. Record packets: the record as the frozen run holds it, without the
pipeline's verdict fields (WITHHELD), and every record of its carrier the same way, with the
view file, the carrier's line, its opening words and the issue PDF's pages. Instrument
packets: the instrument key, the view file and the issue PDF with its pages; no record.
The first registration's 1,400 cases are shuffled across strata before numbering
(a6r-0001..1400, batches 01-56, unchanged); E's 200 follow, shuffled among themselves
(a6r-1401..1600, batches 57-64). Outputs (OUT, default eval/a2c6/audit): freeze.json,
manifest-2.json, manifest-2.sha256, records/batch-NN.json (25 each), instruments/I-NNN.json;
and registered-2.sha256 over all of them and the two INSTRUCTIONS-*.md once both exist. The
first registration's manifest.json and registered.sha256 (REGISTRATION_1, tool at 8066034)
are never written. A rerun reproduces every file byte for byte and refuses to overwrite one
that would differ. Python standard library only.
"""
import argparse
import collections
import hashlib
import json
import math
import os
import random
import re
import sys
from pathlib import Path

COMMIT = "66fd6842072e789d87632eeef359c47138c1928a"
POLICY = "cik-qualify/3"
LEXICON = "9c19f4f17b8a3a026f15d70bb08c356f3917877c6a0838cf6177152fd4910e93"
APP = "qualified_for_application"
APP_RECORDS = 124117
SIZES = {"C1": 100, "C2": 100, "R": 200, "D": 400, "E": 200, "U": 600}
# the first registration (commit 8066034), kept unchanged; this tool writes the second
REGISTRATION_1 = {"manifest.json": "47d46ff9ff1e2d72c8fc052781180aab17bb351bda1281e0ddfb6f2f67784847",
                  "registered.sha256": "0be2addac4b2ad28083289627804efdff69177e6ab684e4b3b5f48fe93a2c66b"}
REPRESENTATIVE = {"U": 60, "D": 60}
BITS = {23: "instruction", 24: "payload_join", 25: "semantics", 26: "inventory_missing",
        27: "inventory_surplus", 28: "inventory_unresolved", 29: "payload_repair"}
INTEGRITY = sum(1 << b for b in BITS)
# a record held for several reasons is stratified by its own evidence first; atomicity
# (instruction) is set when a sibling fails, so it is last
PRIMARY = ["payload_repair", "payload_join", "semantics", "inventory_unresolved", "inventory_missing",
           "inventory_surplus", "instruction"]
R_MIN = 15
CONSTRUCTIONS = ["renumbering", "second_order", "annex_carriage", "annex_division", "resolution", "table",
                 "other"]
TARGETED = {"renumbering": 9, "second_order": 9, "annex_carriage": 9, "annex_division": 9, "resolution": 8,
            "table": 8, "other": 8}
SECOND_ORDER = re.compile(r"módosításáról\s+szóló")
WITHHELD = ("qualification", "verify", "acceptance", "support", "refusal", "payload", "semantics", "inventory")
BATCH = 25


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha_tree(root, suffix):
    """digest of the sorted 'relative-path sha256' lines of every file with the suffix"""
    lines = []
    for dirpath, dirs, files in os.walk(root):
        dirs.sort()
        for f in sorted(files):
            if f.endswith(suffix):
                p = Path(dirpath) / f
                lines.append(f"{p.relative_to(root).as_posix()} {sha_file(p)}\n")
    lines.sort()
    return {"files": len(lines), "sha256": hashlib.sha256("".join(lines).encode()).hexdigest()}


def inputs(data):
    e = data / "eval"
    return {
        "run": e / "a2c6/final/run/records.jsonl",
        "run_json": e / "a2c6/final/run/run.json",
        "commit_txt": e / "a2c6/final/commit.txt",
        "amend_dump_sha256": e / "a2c6/final/amend-dump.sha256",
        "witness_index": e / "a2c6/final/witness/index.sha256",
        "witness_partitions": e / "a2c6/final/witness/partitions.txt",
        "partitions": e / "a2c6/devq/ingest/partitions.jsonl",
        "views_index": e / "a2c6/devq/views/mk/instruments/index.jsonl",
        "views_json": e / "a2c6/devq/views/views.json",
        "lexicon": e / "a2c6/devq/lexicon.txt",
        "uncovered": e / "a2c6/uncovered/reconstruction-dependencies.jsonl",
        "uncovered_summary": e / "a2c6/uncovered/summary.json",
        "stage5_run": e / "a2c5/stage5/run/records.jsonl",
        "stage5_run_json": e / "a2c5/stage5/run/run.json",
        "stage5_coverage": e / "a2c5/stage5/run/coverage-inventory.json",
        "guard_instruments": e / "a2c-audit/qualification/excluded-instruments.txt",
        "earlier_qualification": e / "a2c-audit/qualification/manifest.json",
        "earlier_stage5": e / "a2c5/stage5/audit/manifest.json",
        "earlier_readjudication": e / "a2c6/readjudication/packets.json",
        "earlier_readjudication_d": e / "a2c6/readjudication/packets-d.json",
    }


def freeze(data, out):
    files = inputs(data)
    rec = {"version": "cik-a2c6-audit-freeze/1", "commit": COMMIT, "policy": POLICY,
           "inputs": {k: {"path": str(p), "bytes": p.stat().st_size, "sha256": sha_file(p)}
                      for k, p in sorted(files.items())},
           "trees": {"views": dict(path=str(data / "eval/a2c6/devq/views/mk/instruments"),
                                   **sha_tree(data / "eval/a2c6/devq/views/mk/instruments", ".txt")),
                     "witness": dict(path=str(data / "eval/a2c6/final/witness"),
                                     **sha_tree(data / "eval/a2c6/final/witness", ".wit")),
                     "repair_maps": dict(path=str(data / "mk/text-repair"),
                                         **sha_tree(data / "mk/text-repair", ".json"))}}
    run = json.loads(files["run_json"].read_text(encoding="utf-8"))
    checks = {"commit_txt": files["commit_txt"].read_text(encoding="utf-8").strip() == COMMIT,
              "policy": run.get("policy") == POLICY,
              "lexicon_file": rec["inputs"]["lexicon"]["sha256"] == LEXICON,
              "lexicon_run": run.get("lexicon_sha256") == LEXICON,
              "repair_maps_run": run.get("repair_maps") is True,
              "application_records": run["counts"].get("qualification:" + APP) == APP_RECORDS}
    bad = [k for k, v in checks.items() if not v]
    if bad:
        raise SystemExit(f"a2c6_audit_sample: the frozen configuration fails {bad}")
    rec["checks"] = checks
    rec["witness_index_digest"] = files["witness_index"].read_text(encoding="utf-8").split()[0]
    rec["run_dump_sha256"] = run.get("dump_sha256")
    path = out / "freeze.json"
    text = json.dumps(rec, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") != text:
            old = json.loads(path.read_text(encoding="utf-8"))
            diff = [k for k in set(old.get("inputs", {})) | set(rec["inputs"])
                    if old.get("inputs", {}).get(k) != rec["inputs"].get(k)]
            diff += [k for k in rec["trees"] if old.get("trees", {}).get(k) != rec["trees"][k]]
            raise SystemExit(f"a2c6_audit_sample: inputs differ from {path}: {sorted(diff) or 'format'}")
    else:
        out.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return rec, hashlib.sha256(text.encode()).hexdigest()


def rkey(x):
    return (x["instrument"], x["file"], x["carrier"], x["operation"],
            json.dumps(x.get("targets"), ensure_ascii=False, sort_keys=True),
            tuple(x["ids"]["span"]), x["ids"]["group"], x["ids"]["member"])


def ikey(x):
    return (x["instrument"], x["carrier"], x["operation"],
            json.dumps(x.get("targets") or [], ensure_ascii=False, sort_keys=True))


def load_runs(files):
    """compact records of the final run, aligned line by line with the stage-5 run"""
    recs, accounts = [], []
    s5 = open(files["stage5_run"], "rb")

    def s5_records():
        for line in s5:
            if b'"operation"' in line:
                x = json.loads(line)
                if "operation" in x:
                    yield x
    s5it = s5_records()
    with open(files["run"], "rb") as f:
        off = 0
        for n, line in enumerate(f, 1):
            here, off = off, off + len(line)
            x = json.loads(line)
            if "instrument_account" in x:
                accounts.append((x["instrument"], x["file"], x["instrument_account"]))
                continue
            if "operation" not in x:
                continue
            o = next(s5it, None)
            if o is None or rkey(o) != rkey(x):
                raise SystemExit(f"a2c6_audit_sample: run line {n} does not align with the stage-5 run")
            q = x["qualification"]
            bits = (q.get("reasons") or 0) & INTEGRITY or (q.get("all") or 0) & INTEGRITY
            classes = sorted({v.get("class") for v in (x.get("payload") or {}).values()})
            recs.append({"line": n, "offset": here, "length": len(line), "instrument": x["instrument"],
                         "file": x["file"], "carrier": x["carrier"], "level": q["level"], "bits": bits,
                         "vn": "VERIFIED_NORMALISATION" in classes, "level5": o["qualification"]["level"],
                         "id": x["ids"]["record"], "id5": o["ids"]["record"], "view": x["ids"]["text"],
                         "span": x["carrier_span"][0], "issue_span": x.get("issue_span"), "ikey": ikey(o),
                         "sha256": hashlib.sha256(line.rstrip(b"\n")).hexdigest()})
    if next(s5it, None) is not None:
        raise SystemExit("a2c6_audit_sample: the stage-5 run has more records than the final run")
    s5.close()
    return recs, accounts


def earlier_samples(files):
    """the instruments of every earlier audit sample, and the earlier cases by record key
    (instrument, carrier, operation, targets)"""
    keys, cases = collections.defaultdict(set), collections.defaultdict(set)

    def note(x, audit, case):
        keys[x["instrument"]].add(audit)
        if "operation" in x:
            cases[ikey(x)].add(case)
    m = json.load(open(files["earlier_qualification"], encoding="utf-8"))
    for s in m["sample"]:
        note(s["record"], "a2c-qualification", s["case"])
        if s.get("step3_record"):
            note(s["step3_record"], "a2c-qualification", s["case"])
    m = json.load(open(files["earlier_stage5"], encoding="utf-8"))
    for s in m["sample"]:
        note(s["record"], "a2c5-stage5", s["case"])
    for b in m.get("boundary_regions", {}).values():
        keys[b["instrument"]].add("a2c5-stage5-boundary")
    for name in ("earlier_readjudication", "earlier_readjudication_d"):
        for p in json.load(open(files[name], encoding="utf-8")):
            note(p["record_as_audited"], "a2c6-readjudication", p["case"])
            for c in p.get("current_records") or []:
                note(c["record"], "a2c6-readjudication", p["case"])
    return keys, cases


def recovered(files, recs):
    """the stage-5 run's recovered records (A2c.5), joined in order to the application-qualified
    stage-5 records with the same instrument, carrier, operation and targets"""
    inv = json.load(open(files["stage5_coverage"], encoding="utf-8"))["recovered"]["records_list"]
    by = collections.defaultdict(list)
    for i, r in enumerate(recs):
        if r["level5"] == APP:
            by[r["ikey"]].append(i)
    used, out = collections.Counter(), set()
    for x in inv:
        k = ikey(x)
        if used[k] >= len(by[k]):
            raise SystemExit(f"a2c6_audit_sample: recovered record {k} not in the stage-5 run")
        out.add(by[k][used[k]])
        used[k] += 1
    ambiguous = sum(1 for k in used if len(by[k]) > used[k])
    return out, len(inv), ambiguous


def pps_records(pool, recs, n, rnd):
    """systematic PPS over instruments (views) sized by their records in the pool, one record
    per hit uniformly without replacement; returns [(i, size, hits)]"""
    by = collections.defaultdict(list)
    for i in pool:
        by[recs[i]["file"]].append(i)
    N = len(pool)
    if n >= N:
        return [(i, len(by[recs[i]["file"]]), len(by[recs[i]["file"]])) for i in sorted(pool)]
    order = sorted(by)
    rnd.shuffle(order)
    step = N / n
    start = rnd.random() * step
    targets = [start + k * step for k in range(n)]
    hits, cum, j = collections.Counter(), 0.0, 0
    for u in order:
        size = len(by[u])
        while j < n and targets[j] < cum + size:
            hits[u] += 1
            j += 1
        cum += size
    out = []
    for u in order:
        if hits[u]:
            for i in sorted(rnd.sample(by[u], hits[u])):
                out.append((i, len(by[u]), hits[u]))
    return out


def pps_units(sizes, n, rnd):
    """PPS without replacement, systematic, certainty units removed iteratively;
    returns {unit: pi}"""
    units = dict(sizes)
    pi = {}
    while True:
        tot = sum(units.values())
        if n <= 0 or not units:
            return pi
        step = tot / n
        cert = [u for u, s in units.items() if s >= step]
        if not cert:
            break
        for u in sorted(cert):
            pi[u] = 1.0
            del units[u]
            n -= 1
    order = sorted(units)
    rnd.shuffle(order)
    tot = sum(units.values())
    step = tot / n
    start = rnd.random() * step
    targets = [start + k * step for k in range(n)]
    cum, j = 0.0, 0
    for u in order:
        s = units[u]
        if j < n and targets[j] < cum + s:
            pi[u] = n * s / tot
            j += 1
        cum += s
    return pi


def allocate_min(sizes, n, low):
    """proportional allocation with a minimum per stratum (capped at its size), largest remainder"""
    fixed = {}
    while True:
        rest = {h: s for h, s in sizes.items() if h not in fixed}
        left = n - sum(fixed.values())
        tot = sum(rest.values())
        share = {h: left * s / tot for h, s in rest.items()}
        small = [h for h in rest if share[h] < min(low, rest[h])]
        if not small:
            break
        for h in small:
            fixed[h] = min(low, sizes[h])
    alloc = {h: int(share[h]) for h in rest}
    left -= sum(alloc.values())
    for h in sorted(rest, key=lambda h: (-(share[h] - int(share[h])), h)):
        if left <= 0:
            break
        alloc[h] += 1
        left -= 1
    alloc.update(fixed)
    return {h: min(alloc[h], sizes[h]) for h in sorted(sizes)}


def primary(bits):
    names = {BITS[b] for b in BITS if bits >> b & 1}
    return next(p for p in PRIMARY if p in names)


def constructions(x):
    r, out = x["reason"], set()
    if r == "table":
        out.add("table")
    if r == "annex_division":
        out.add("annex_division")
    if r in ("nonnormative_resolution", "resolution_point"):
        out.add("resolution")
    if r in ("renumbering", "renumber_unclear"):
        out.add("renumbering")
    if x["class"] != 1 and SECOND_ORDER.search(x.get("clause") or ""):
        out.add("second_order")
    if x["class"] == 3 and x.get("in_amending_annex"):
        out.add("annex_carriage")
    return out or {"other"}


class Source:
    """view files, issue texts (form feeds) and PDFs, read only for digests, line numbers,
    page numbers and the carrier's opening words written into the packets"""

    def __init__(self, data):
        self.data = data
        self.views = data / "eval/a2c6/devq/views/mk/instruments"
        self.cache = {}

    def bytes(self, path):
        if path not in self.cache:
            self.cache[path] = Path(path).read_bytes() if Path(path).exists() else None
        return self.cache[path]

    def view(self, f):
        return self.views / f

    def pdf(self, issue):
        return self.data / "mk/pdf" / f"{issue}.pdf"

    def page(self, issue_text, off):
        t = self.bytes(issue_text)
        return None if t is None else t.count(b"\f", 0, off) + 1

    def problem(self, f, issue, digest=None):
        v = self.bytes(self.view(f))
        if v is None:
            return "view missing"
        if digest and hashlib.sha256(v).hexdigest() != digest:
            return "view digest differs from the record's"
        if not self.pdf(issue).exists():
            return "issue PDF missing"
        return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--out")
    ap.add_argument("--seed", type=int, default=20261220)
    a = ap.parse_args()
    data = Path(a.data)
    out = Path(a.out) if a.out else data / "eval/a2c6/audit"
    files = inputs(data)
    fr, freeze_sha = freeze(data, out)
    tool_sha = sha_file(__file__)
    stream = lambda name: random.Random(f"{a.seed}/{name}")  # noqa: E731
    src = Source(data)

    idx = {}
    for line in open(files["views_index"], encoding="utf-8"):
        r = json.loads(line)
        if r.get("file"):
            idx[r["file"]] = r
    guard = {l.strip() for l in open(files["guard_instruments"], encoding="utf-8") if l.strip()}
    earlier, earlier_cases = earlier_samples(files)
    recs, accounts = load_runs(files)
    rec_set, rec_listed, rec_ambiguous = recovered(files, recs)

    # strata, precedence C > R > D > E > U; an earlier audit case itself is in no stratum (X)
    stratum = {}
    for i, r in enumerate(recs):
        app, app5 = r["level"] == APP, r["level5"] == APP
        if app and r["vn"]:
            stratum[i] = ("C", "C1")
        elif app and (r["level5"] != APP or i in rec_set):
            stratum[i] = ("C", "C2")
        elif app5 and not app and r["bits"]:
            stratum[i] = ("R", primary(r["bits"]))
        elif app and r["instrument"] in guard:
            stratum[i] = ("D", "D")
        elif app and r["instrument"] in earlier and r["ikey"] in earlier_cases:
            stratum[i] = ("X", "earlier_case")
        elif app and r["instrument"] in earlier:
            stratum[i] = ("E", "E")
        elif app:
            stratum[i] = ("U", "U")
    n_app = sum(1 for r in recs if r["level"] == APP)
    if n_app != APP_RECORDS:
        raise SystemExit(f"a2c6_audit_sample: {n_app} application-qualified records, expected {APP_RECORDS}")
    held5 = [i for i, r in enumerate(recs) if r["level5"] == APP and r["level"] != APP]
    if any(stratum.get(i, ("",))[0] != "R" for i in held5):
        raise SystemExit("a2c6_audit_sample: a record left application without an integrity reason")
    cells = collections.defaultdict(list)
    for i, (s, sub) in sorted(stratum.items()):
        cells[(s, sub)].append(i)
    r_sizes = {h: len(cells[("R", h)]) for h in PRIMARY if cells[("R", h)]}
    r_alloc = allocate_min(r_sizes, SIZES["R"], R_MIN)
    quota = {("C", "C1"): SIZES["C1"], ("C", "C2"): SIZES["C2"], ("D", "D"): SIZES["D"], ("E", "E"): SIZES["E"],
             ("U", "U"): SIZES["U"]}
    quota.update({("R", h): n for h, n in r_alloc.items()})

    draws, reserves, cell_info = [], [], {}
    for cell in sorted(quota):
        pool = cells[cell]
        n = quota[cell]
        name = "/".join(cell)
        picked = pps_records(pool, recs, n, stream(name))
        N = len(pool)
        chosen = {i for i, _, _ in picked}
        rest = [i for i in pool if i not in chosen]
        nres = min(len(rest), max(5, math.ceil(n / 10)))
        res = pps_records(rest, recs, nres, stream(name + "/reserve")) if nres else []
        rnd = stream(name + "/reserve-order")
        rnd.shuffle(res)
        cell_info[name] = {"population": N, "instruments": len({recs[i]["file"] for i in pool}),
                           "quota": n, "reserve": len(res), "pi_record": min(1.0, n / N) if N else None,
                           "weight": N / min(n, N) if N else None}
        draws += [(cell, i, size, hits, N, min(n, N)) for i, size, hits in picked]
        reserves += [(cell, k, i, size, hits, N, min(n, N)) for k, (i, size, hits) in enumerate(res, 1)]

    # mechanical replacement before any reading: missing view or PDF, or a view digest that differs
    replaced, final = [], []
    used_res = collections.Counter()
    by_cell_res = collections.defaultdict(list)
    for cell, k, i, size, hits, N, n in reserves:
        by_cell_res[cell].append((k, i, size, hits))
    for cell, i, size, hits, N, n in draws:
        r = recs[i]
        why = src.problem(r["file"], idx.get(r["file"], {}).get("issue", r["file"].split("/")[0]), r["view"])
        while why:
            if used_res[cell] >= len(by_cell_res[cell]):
                raise SystemExit(f"a2c6_audit_sample: reserve of {cell} exhausted")
            k, j, size2, hits2 = by_cell_res[cell][used_res[cell]]
            used_res[cell] += 1
            replaced.append({"stratum": "/".join(cell), "replaced_run_line": r["line"], "reason": why,
                             "reserve": k, "by_run_line": recs[j]["line"]})
            i, size, hits, r = j, size2, hits2, recs[j]
            why = src.problem(r["file"], idx.get(r["file"], {}).get("issue", r["file"].split("/")[0]), r["view"])
        final.append((cell, i, size, hits, N, n))

    # instrument-level frame
    acct = {}
    for inst, f, ac in accounts:
        size = ac["formulas"] - ac["own"]
        if size >= 1 and f in idx:
            acct[f] = (inst, size, ac)
    frame = {"U": {f: v[1] for f, v in acct.items() if v[0] not in guard and v[0] not in earlier},
             "D": {f: v[1] for f, v in acct.items() if v[0] in guard}}
    inst_draws, inst_info = [], {}
    for s in ("U", "D"):
        pi = pps_units(frame[s], REPRESENTATIVE[s], stream(f"instruments/{s}"))
        inst_info[f"representative/{s}"] = {"population": len(frame[s]), "formulas": sum(frame[s].values()),
                                             "drawn": len(pi), "certainty": sum(1 for v in pi.values() if v == 1.0)}
        inst_draws += [("representative", s, f, frame[s][f], p) for f, p in sorted(pi.items())]
    taken = {f for _, _, f, _, _ in inst_draws}
    unc = collections.defaultdict(lambda: collections.Counter())
    unc_lines = collections.Counter()
    for line in open(files["uncovered"], encoding="utf-8"):
        x = json.loads(line)
        unc_lines[x["file"]] += 1
        for c in constructions(x):
            unc[x["file"]][c] += 1
    assign = {}
    for f, cs in unc.items():
        assign[f] = next(c for c in CONSTRUCTIONS if cs[c])
    tpool = collections.defaultdict(list)
    for f, c in sorted(assign.items()):
        if f not in taken and f in idx:
            tpool[c].append(f)
    talloc = dict(TARGETED)
    short = 0
    for c in CONSTRUCTIONS:
        if talloc[c] > len(tpool[c]):
            short += talloc[c] - len(tpool[c])
            talloc[c] = len(tpool[c])
    for c in CONSTRUCTIONS:  # reallocate any shortfall in CONSTRUCTIONS order
        while short and talloc[c] < len(tpool[c]):
            talloc[c] += 1
            short -= 1
    for c in CONSTRUCTIONS:
        pool = tpool[c]
        pick = sorted(stream(f"instruments/targeted/{c}").sample(pool, talloc[c]))
        inst_info[f"targeted/{c}"] = {"population": len(pool), "drawn": len(pick),
                                      "lines": sum(unc[f][c] for f in pool)}
        inst_draws += [("targeted", c, f, unc_lines[f], talloc[c] / len(pool)) for f in pick]
    inst_replaced = []
    for _, _, f, _, _ in inst_draws:
        why = src.problem(f, idx[f]["issue"])
        if why:
            inst_replaced.append({"file": f, "reason": why})
    if inst_replaced:
        raise SystemExit(f"a2c6_audit_sample: instrument views unavailable {inst_replaced}; no reserve rule")

    # packets: record lines re-read by offset
    run = open(files["run"], "rb")

    def full(i):
        run.seek(recs[i]["offset"])
        b = run.read(recs[i]["length"])
        if hashlib.sha256(b.rstrip(b"\n")).hexdigest() != recs[i]["sha256"]:
            raise SystemExit("a2c6_audit_sample: the run changed while drawing")
        return json.loads(b)

    def blind(x):
        return {k: v for k, v in x.items() if k not in WITHHELD and not k.startswith("proposed_")}

    by_carrier = collections.defaultdict(list)
    want = {(recs[i]["file"], recs[i]["carrier"]) for _, i, *_ in final}
    for i, r in enumerate(recs):
        if (r["file"], r["carrier"]) in want:
            by_carrier[(r["file"], r["carrier"])].append(i)

    # the first registration's strata keep their order and numbering; E follows, shuffled alone
    first = [x for x in final if x[0][0] != "E"]
    order = list(range(len(first)))
    stream("records/order").shuffle(order)
    added = [x for x in final if x[0][0] == "E"]
    eorder = list(range(len(added)))
    stream("records/order/E").shuffle(eorder)
    sample, packets = [], []
    for c, x in enumerate([first[k] for k in order] + [added[k] for k in eorder], 1):
        cell, i, size, hits, N, n = x
        r = recs[i]
        row = idx[r["file"]]
        case = f"a6r-{c:04d}"
        v = src.bytes(src.view(r["file"]))
        line_no = v.count(b"\n", 0, r["span"]) + 1
        words = " ".join(v[r["span"]:r["span"] + 600].decode("utf-8", "replace").split()[:12])
        isp = r["issue_span"]
        pages = [src.page(row["issue_text"], isp[0]), src.page(row["issue_text"], max(isp[0], isp[1] - 1))] \
            if isp else None
        sibs = by_carrier[(r["file"], r["carrier"])]
        batch = (c - 1) // BATCH + 1
        sample.append({"case": case, "batch": batch, "stratum": cell[0], "substratum": cell[1],
                       "instrument": r["instrument"], "view": r["file"], "issue": row["issue"],
                       "run_line": r["line"], "record_id": r["id"], "record_sha256": r["sha256"],
                       "view_sha256": r["view"], "stage5_record_id": r["id5"], "carrier": r["carrier"],
                       "level": r["level"], "stage5_level": r["level5"],
                       "integrity_reasons": [BITS[b] for b in sorted(BITS) if r["bits"] >> b & 1],
                       "verified_normalisation": r["vn"], "recovered_a2c5": i in rec_set,
                       "carrier_records": [recs[j]["line"] for j in sibs],
                       "instrument_records_in_stratum": size, "hits": hits,
                       "pi_instrument": min(1.0, n * size / N), "pi_record": n / N, "weight": N / n,
                       "guard_instrument": r["instrument"] in guard,
                       "earlier_audits": sorted(earlier.get(r["instrument"], ())),
                       "earlier_cases": sorted(earlier_cases.get(r["ikey"], ())),
                       "view_line": line_no, "pdf_pages": pages})
        packets.append({"packet": case, "instrument": r["instrument"], "promulgated": row.get("date"),
                        "source": {"view": str(src.view(r["file"])), "line": line_no, "opening_words": words,
                                   "pdf": str(src.pdf(row["issue"])), "pdf_pages": pages},
                        "record": blind(full(i)),
                        "carrier_records": [dict(blind(full(j)), this_record=(j == i)) for j in sibs]})
    run.close()

    iorder = list(range(len(inst_draws)))
    stream("instruments/order").shuffle(iorder)
    isample, ipackets = [], []
    for c, k in enumerate(iorder, 1):
        kind, s, f, size, p = inst_draws[k]
        row = idx[f]
        inst = acct[f][0] if f in acct else row["key"]
        ac = acct[f][2] if f in acct else None
        case = f"a6i-{c:03d}"
        pages = [src.page(row["issue_text"], row["start"]),
                 src.page(row["issue_text"], max(row["start"], row["end"] - 1))]
        isample.append({"case": case, "kind": kind, "stratum": s, "instrument": inst, "view": f,
                        "issue": row["issue"], "view_sha256": hashlib.sha256(src.bytes(src.view(f))).hexdigest(),
                        "pdf_sha256": sha_file(src.pdf(row["issue"])), "size": size, "pi": p, "weight": 1 / p,
                        "account": ac, "uncovered_lines": unc_lines.get(f, 0),
                        "uncovered_constructions": dict(sorted(unc[f].items())) if f in unc else {},
                        "guard_instrument": inst in guard, "earlier_audits": sorted(earlier.get(inst, ())),
                        "issue_span": [row["start"], row["end"]], "pdf_pages": pages})
        ipackets.append({"packet": case, "instrument": inst, "view": str(src.view(f)),
                         "pdf": str(src.pdf(row["issue"])), "pdf_pages": pages})

    pops = collections.Counter(s for s, _ in stratum.values())
    manifest = {
        "version": "cik-a2c6-audit/2", "registration": 2, "registration_1": REGISTRATION_1,
        "seed": a.seed, "commit": COMMIT, "policy": POLICY,
        "freeze_sha256": freeze_sha, "tool_sha256": tool_sha,
        "python": f"{sys.version_info[0]}.{sys.version_info[1]}",
        "populations": {"application_qualified": n_app, "C": pops["C"], "D": pops["D"], "U": pops["U"],
                        "E": pops["E"], "earlier_cases_unsampled": pops["X"], "R": pops["R"],
                        "stage5_application_now_held": len(held5),
                        "a2c5_recovered_listed": rec_listed, "a2c5_recovered_keys_with_spare_matches": rec_ambiguous,
                        "guard_instruments": len(guard), "earlier_audit_instruments": len(earlier)},
        "record_strata": cell_info, "r_allocation": r_alloc, "replacements": replaced,
        "instrument_strata": inst_info, "targeted_allocation": talloc,
        "records": len(sample), "record_batches": math.ceil(len(sample) / BATCH),
        "instruments": len(isample), "withheld_fields": list(WITHHELD) + ["proposed_*"],
        "sample": sample,
        "reserve": [{"stratum": "/".join(cell), "order": k, "run_line": recs[i]["line"],
                     "record_id": recs[i]["id"], "instrument": recs[i]["instrument"], "view": recs[i]["file"],
                     "instrument_records_in_stratum": size, "hits": hits, "pi_record": n / N, "weight": N / n}
                    for cell, k, i, size, hits, N, n in reserves],
        "instrument_sample": isample}

    outs = {"manifest-2.json": json.dumps(manifest, ensure_ascii=False, indent=1) + "\n"}
    for b in range(0, len(packets), BATCH):
        outs[f"records/batch-{b // BATCH + 1:02d}.json"] = json.dumps(packets[b:b + BATCH], ensure_ascii=False,
                                                                       indent=1) + "\n"
    for p in ipackets:
        outs[f"instruments/{p['packet'].replace('a6i-', 'I-')}.json"] = json.dumps(p, ensure_ascii=False,
                                                                                    indent=1) + "\n"
    msha = hashlib.sha256(outs["manifest-2.json"].encode()).hexdigest()
    outs["manifest-2.sha256"] = f"{msha}  manifest-2.json\n"
    instr = ["INSTRUCTIONS-records.md", "INSTRUCTIONS-instruments.md"]
    if all((out / n).exists() for n in instr):
        reg = {n: hashlib.sha256(t.encode()).hexdigest() for n, t in outs.items() if n != "manifest-2.sha256"}
        for n in instr + ["freeze.json"]:
            reg[n] = sha_file(out / n)
        outs["registered-2.sha256"] = "".join(f"{h}  {n}\n" for n, h in sorted(reg.items()))
    clash = [n for n, t in outs.items() if (out / n).exists() and (out / n).read_text(encoding="utf-8") != t]
    if clash:
        raise SystemExit(f"a2c6_audit_sample: would overwrite registered files {clash[:5]}")
    for n, t in outs.items():
        (out / n).parent.mkdir(parents=True, exist_ok=True)
        (out / n).write_text(t, encoding="utf-8")
    print(json.dumps({"freeze_sha256": freeze_sha, "manifest_sha256": msha, "populations": manifest["populations"],
                      "record_strata": cell_info, "r_allocation": r_alloc, "replacements": len(replaced),
                      "instrument_strata": inst_info, "records": len(sample), "instruments": len(isample),
                      "registered": "registered-2.sha256" in outs}, indent=1))


if __name__ == "__main__":
    main()
