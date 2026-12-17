#!/usr/bin/env python3
"""Run an amend-dump build over every instrument of the local corpus.

Usage: corpus_run.py --dump AMEND_DUMP --out DIR [--data DIR] [--jobs N] [--witnesses DIR] [--identity IDENT.json] [--regions]
                     [--policy 3 --lexicon FILE [--no-repairs]]
       corpus_run.py --diff OLD_DIR NEW_DIR [--json] [--sample N --seed S]

Run: writes DIR/records.jsonl (each dump line with "instrument" added, in
index order) and DIR/run.json (the dump's SHA-256, counts, failures). DIR
must not exist. The corpus is local (CIK_DATA) and nothing it writes enters
Git.

Diff: matches records of two runs by instrument, carrier, operation and
targets, and reports by support change: newly refused (collateral
refusals), newly accepted, changed field values, and records present in
one run only; by instrument and by refusal reason. --identity applies the
identity gate of assurance item I (tools/index_check.py --json): every record
of an instrument whose key is ambiguous, and every record binding a target to
such a key, is refused (identity_own_key, identity_target_key). --witnesses
gives each text the identity witnesses tools/identity_witness.py issued for it:
the library qualifies every record (structurally_verified, identity_verified,
qualified_for_application), and counts are kept per level. --sample draws a
seeded, reproducible sample of the newly refused records for audit. Under --policy 3 each
issue's repair map (mk/text-repair/ISSUE.json beside the issue text) is passed to amend-dump
(--repair), so the payloads know their inserted spaces (A2c.6 § 3 A7); --no-repairs omits it.
Python standard library only.
"""
import argparse
import collections
import concurrent.futures as cf
import hashlib
import json
import os
import random
import subprocess
import sys
from pathlib import Path


POLICY = []  # A2c.6: ["--policy", "3", "--lexicon", FILE] for amend-dump --region
REPAIRS = []  # A2c.6 § 3 A7: [True] to pass each issue's repair map (--repair) under policy 3


def repair_map(issue_text):
    """the issue's repair map (tools/mk_text.py --respace): mk/text-repair/ISSUE.json beside
    mk/text-raw/ISSUE.txt, or None when the issue text has no repair"""
    p = Path(issue_text)
    m = p.parent.parent / "text-repair" / (p.stem + ".json")
    return m if m.exists() else None


def run_one(dump, key, date, path, file, wit=None, source=None, region=None):
    # source: the row's source conditions (A2c.5 stage 2, view_run.py); absent in the
    # splitter's index, where amend-dump qualifies as the baseline did. region: the kernel
    # reads the region's view of the issue text at path (amend-dump --region)
    args = ([dump] + (["--region", str(region)] + POLICY if region is not None else ["--baseline"])
            + (["--source", str(source)] if source is not None else []))
    if region is not None and POLICY and REPAIRS and repair_map(path):
        args += ["--repair", str(repair_map(path))]
    if region is not None and wit and (wit[0] / "partitions.txt").exists():
        # version-2 witnesses: the expected partition digests of every issue (stage 3)
        args += ["--partitions", str(wit[0] / "partitions.txt")]
    args += [key, date, str(path)]
    if wit:  # the identity witnesses issued for this text, and the index they were issued against
        args += [str(wit[0] / (file.replace("/", "__") + ".wit")), wit[1]]
    r = subprocess.run(args, capture_output=True)
    # invalid UTF-8 is kept visible (U+FFFD), not fatal: an older build emitted it
    return file, r.returncode, r.stdout.decode("utf-8", errors="replace")


def do_run(a):
    d, out = Path(a.data), Path(a.out)
    out.mkdir(parents=True, exist_ok=False)
    idx = [json.loads(l) for l in open(d / "mk/instruments/index.jsonl", encoding="utf-8")]
    idx = [r for r in idx if r.get("key") and r.get("file")]  # view_run.py lists unread keys
    res = {}
    with cf.ThreadPoolExecutor(a.jobs) as ex:
        # results by text file: an instrument key is not unique in the index (13 keys name
        # two texts, 2026-12-15; assurance item I)
        wit = None
        if a.witnesses:
            wd = Path(a.witnesses)
            wit = (wd, (wd / "index.sha256").read_text().strip())
        if a.regions:  # the kernel reads each region's view from the issue's text itself
            futs = [ex.submit(run_one, a.dump, r["key"], r["date"], r["issue_text"], r["file"], wit,
                              r.get("source_receipt", 0), r["region"])
                    for r in idx]
        else:
            futs = [ex.submit(run_one, a.dump, r["key"], r["date"], d / "mk/instruments" / r["file"], r["file"],
                              wit, r.get("source"))
                    for r in idx]
        for f in cf.as_completed(futs):
            k, rc, so = f.result()
            res[k] = (rc, so)
    # assurance item I: keys the index check found ambiguous (a key naming two distinct
    # instruments, or a key its own heading disagrees with): no record of such an instrument,
    # and no record binding a target to such a key, is accepted
    bad_keys = set()
    if a.identity:
        ident = json.load(open(a.identity, encoding="utf-8"))
        bad_keys = {e["key"] for e in ident.get("collision_distinct", [])} | \
                   {e["key"] for e in ident.get("heading", []) if e.get("key")}
    counts = collections.Counter()
    fails = []
    with open(out / "records.jsonl", "w", encoding="utf-8") as f:
        for r in idx:
            rc, so = res[r["file"]]
            if rc != 0:
                fails.append(r["file"])
                continue
            for line in so.splitlines():
                x = json.loads(line)
                x["instrument"] = r["key"]
                x["file"] = r["file"]
                if "operation" in x and bad_keys:
                    tkeys = {(t if isinstance(t, str) else t.get("from", "")).split(" ")[0]
                             for t in x.get("targets") or []}
                    gate = ("identity_own_key" if r["key"] in bad_keys else
                            "identity_target_key" if tkeys & bad_keys else None)
                    if gate:
                        x["support"] = "refused"
                        x["acceptance"] = "refused"
                        x["refusal"] = list(x.get("refusal") or []) + [gate]
                if "operation" in x:
                    counts["records"] += 1
                    counts["accepted" if x.get("support") == "supported" else "not_accepted"] += 1
                    if x.get("acceptance"):
                        counts["acceptance:" + x["acceptance"]] += 1
                    if x.get("qualification"):
                        counts["qualification:" + x["qualification"]["level"]] += 1
                f.write(json.dumps(x, ensure_ascii=False) + "\n")
    sha = hashlib.sha256(open(a.dump, "rb").read()).hexdigest()
    pol = {"policy": "cik-qualify/3" if POLICY else ("cik-qualify/2" if a.regions else "baseline")}
    if POLICY:
        pol["repair_maps"] = bool(REPAIRS)
    if a.lexicon:
        pol["lexicon_sha256"] = hashlib.sha256(open(a.lexicon, "rb").read()).hexdigest()
    json.dump({"dump_sha256": sha, "instruments": len(idx), "failures": fails, "counts": dict(counts),
               "identity_gate_keys": sorted(bad_keys), **pol},
              open(out / "run.json", "w"), indent=1)
    print(json.dumps({"instruments": len(idx), "failures": len(fails), **counts}))


def key_of(x):
    t = json.dumps(x.get("targets") or [], ensure_ascii=False, sort_keys=True)
    return (x.get("file") or x["instrument"], x["carrier"], x["operation"], t)


def load(p):
    recs = collections.defaultdict(list)
    for line in open(Path(p) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" in x and "carrier" in x:
            recs[key_of(x)].append(x)
    return recs


FIELDS = ("support", "commences", "old_text", "new_text", "within", "scope")


def do_diff(a):
    old, new = load(a.diff[0]), load(a.diff[1])
    c = collections.Counter()
    by_reason = collections.Counter()
    by_inst = collections.Counter()
    changed = collections.Counter()
    newly_refused, newly_accepted, only_old_acc = [], [], []
    for k in old.keys() | new.keys():
        o, n = old.get(k, []), new.get(k, [])
        for i in range(max(len(o), len(n))):
            x = o[i] if i < len(o) else None
            y = n[i] if i < len(n) else None
            if y is None:
                c["only_old"] += 1
                if x.get("support") == "supported":
                    only_old_acc.append(x)
                continue
            if x is None:
                c["only_new"] += 1
                if y.get("support") == "supported":
                    newly_accepted.append(y)
                continue
            xa, ya = x.get("support") == "supported", y.get("support") == "supported"
            if xa and not ya:
                newly_refused.append(y)
                for r in y.get("refusal") or ["(none)"]:
                    by_reason[r] += 1
                by_inst[y["instrument"]] += 1
            elif ya and not xa:
                newly_accepted.append(y)
            elif xa and ya:
                for f in FIELDS:
                    if x.get(f) != y.get(f):
                        changed[f] += 1
                if y.get("acceptance") == "accepted_after_correction":
                    c["accepted_after_correction"] += 1
            c["matched"] += 1
    rep = {"counts": dict(c), "newly_refused": len(newly_refused), "newly_accepted": len(newly_accepted),
           "accepted_only_in_old": len(only_old_acc), "changed_fields_among_accepted": dict(changed),
           "newly_refused_by_reason": dict(by_reason.most_common()),
           "newly_refused_instruments": len(by_inst),
           "newly_refused_top_instruments": by_inst.most_common(10)}
    if a.sample:
        rnd = random.Random(a.seed)
        pool = sorted(newly_refused, key=lambda x: json.dumps(key_of(x), ensure_ascii=False))
        rep["sample"] = [{k: x.get(k) for k in ("instrument", "carrier", "operation", "targets", "refusal",
                                                 "commences", "acceptance")}
                         for x in rnd.sample(pool, min(a.sample, len(pool)))]
    print(json.dumps(rep, ensure_ascii=False, indent=1))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dump")
    ap.add_argument("--out")
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--identity", help="tools/index_check.py --json output: the step-3 pipeline gate (item I); "
                    "superseded by the library's qualification with --witnesses")
    ap.add_argument("--witnesses", help="tools/identity_witness.py output: each record qualified by the library")
    ap.add_argument("--policy", choices=["2", "3"], default="2",
                    help="A2c.6: the qualification policy of --regions (3: transformation integrity)")
    ap.add_argument("--lexicon", help="A2c.6: the payload lexicon (tools/payload_lexicon.py) for --policy 3")
    ap.add_argument("--no-repairs", action="store_true",
                    help="A2c.6: under --policy 3, do not pass the issues' repair maps (reproduces runs "
                         "made before the repair provenance)")
    ap.add_argument("--regions", action="store_true",
                    help="A2c.5 stage 2: amend-dump --region on each row's issue text (view_run.py's index)")
    ap.add_argument("--diff", nargs=2)
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--seed", type=int, default=20261215)
    a = ap.parse_args()
    if a.policy == "3":
        if not a.regions:
            ap.error("--policy 3 needs --regions")
        POLICY.extend(["--policy", "3"] + (["--lexicon", a.lexicon] if a.lexicon else []))
        if not a.no_repairs:
            REPAIRS.append(True)
    if a.diff:
        do_diff(a)
    elif a.dump and a.out:
        do_run(a)
    else:
        ap.error("--dump and --out, or --diff")


if __name__ == "__main__":
    main()
