#!/usr/bin/env python3
"""A3 Phase 2.2: the frozen regression population of structural repeals in other acts.

The structural extraction (`tools/a3_structural.py records --all-acts`) found chapter, part and
subtitle repeals across the whole corpus that the A2c.6 pipeline has no record for (receipt
docs/a3/mt-p22-chapter.md § 5.2): certain ones (a chapter or part, one act, an absolute time) and
held ones. They are frozen here as **expected labels only** (instrument, carrier, act, unit,
rule, level, time; byte spans, no gazette text) in `test/fixtures/a3-structural-regression.json`.
They are never applied in any reconstruction: the drivers read structural records only for the
Mt. (`--supplement`), and this population is a test, not an input.

  a3_structural_regression.py --check-fixture F
      (make check) the fixture's own digest, its schema, its counts, no text
  a3_structural_regression.py --freeze --supplement ALL.jsonl --controls CONTROLS.json --out F
      build the fixture from the chapter workstream's extraction (once)
  a3_structural_regression.py --corpus --index I --records R --fixture F
      (local, needs the corpus) rerun the extraction and compare its labels with the fixture

Python standard library only.
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FIELDS = ("instrument", "file", "carrier", "span", "act", "unit", "rule", "level", "held", "time", "time_kind", "mt")
LEVELS = {"qualified_for_application": "certain", "structurally_verified": "held"}


def canon(units):
    return hashlib.sha256(json.dumps(units, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def labels(r, target):
    act, unit = target.split(" ", 1)
    c = r.get("commences") or {}
    return {"instrument": r["instrument"], "file": r["file"], "carrier": r.get("carrier"),
            "span": r["carrier_span"], "act": act, "unit": unit, "rule": r["p22"]["rule"],
            "level": LEVELS[r["qualification"]["level"]], "held": r["p22"]["held"],
            "time": c.get("date") if c.get("kind") == "absolute" else None, "time_kind": c.get("kind"),
            "mt": act == "TV/2012/1"}


def key(u):
    return (u["file"], u["act"], u["unit"], tuple(u["span"]))


def population(records_path, pipeline_targets):
    """Units of the supplementary records with no pipeline record of the same (file, act, unit)."""
    out = []
    for line in open(records_path, encoding="utf-8"):
        r = json.loads(line)
        for t in r["targets"]:
            act, unit = t.split(" ", 1)
            if (r["file"], act, unit) in pipeline_targets:
                continue
            out.append(labels(r, t))
    return sorted(out, key=key)


def fixture_of(units, note):
    cert = [u for u in units if u["level"] == "certain"]
    held = [u for u in units if u["level"] == "held"]
    return {"version": "cik-a3-p22-structural-regression/1", "note": note,
            "counts": {"certain": len(cert), "held": len(held), "certain_mt": sum(u["mt"] for u in cert),
                       "certain_other_acts": sum(not u["mt"] for u in cert)},
            "units_sha256": canon(units), "units": units}


def check_fixture(path):
    f = json.load(open(path, encoding="utf-8"))
    units = f["units"]
    bad = []
    if canon(units) != f["units_sha256"]:
        bad.append("digest")
    for u in units:
        if set(u) != set(FIELDS):
            bad.append(f"fields {sorted(set(u) ^ set(FIELDS))}")
        if u["level"] not in ("certain", "held") or u["level"] == "certain" and (u["held"] or not u["time"]):
            bad.append(f"level {key(u)}")
        if u["level"] == "certain" and not u["unit"].startswith(("fejezet:", "resz:")):
            bad.append(f"certain subtitle {key(u)}")
        if any(isinstance(v, str) and len(v) > 80 for v in u.values()):
            bad.append(f"text in a label {key(u)}")
    if len({key(u) for u in units}) != len(units) or units != sorted(units, key=key):
        bad.append("duplicate or unsorted units")
    c = f["counts"]
    if (c["certain"], c["held"]) != (sum(u["level"] == "certain" for u in units), sum(u["level"] == "held" for u in units)):
        bad.append("counts")
    if bad:
        print(f"a3_structural_regression: fixture FAILED: {bad[:10]}")
        sys.exit(1)
    print(f"a3_structural_regression: fixture {f['units_sha256'][:16]}: {c['certain']} certain "
          f"({c['certain_other_acts']} other acts, {c['certain_mt']} the Mt.), {c['held']} held")


def pipeline_targets(records):
    import re
    pat = re.compile(r'"(TV/\d+/\d+) (fejezet|resz|rész|alcim|alcím):')
    out = set()
    for line in open(records, encoding="utf-8"):
        if '"REPEAL"' not in line or not pat.search(line):
            continue
        r = json.loads(line)
        if r.get("operation") != "REPEAL":
            continue
        for t in r.get("targets") or []:
            s = t["from"] if isinstance(t, dict) else t
            m = re.match(r"(TV/\d+/\d+) ((?:fejezet|resz|rész|alcim|alcím):\S+)$", s)
            if m:
                out.add((r["file"], m.group(1), m.group(2).replace("rész", "resz").replace("alcím", "alcim")))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-fixture")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--corpus", action="store_true")
    ap.add_argument("--supplement")
    ap.add_argument("--controls")
    ap.add_argument("--records")
    ap.add_argument("--index")
    ap.add_argument("--fixture")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.check_fixture:
        return check_fixture(a.check_fixture)
    if a.freeze:
        ctl = json.load(open(a.controls))
        pipe = {(x["file"], x["act"], x["unit"]) for x in ctl["agree"] + ctl["pipeline_only"]}
        units = population(a.supplement, pipe)
        want = {(x["file"], x["act"], x["unit"]) for x in ctl["p22_only"]
                if x["p22"][0]["result"] in ("extracted", "extracted_held")}
        got = {(u["file"], u["act"], u["unit"]) for u in units}
        if want != got:
            sys.exit(f"freeze: population differs from the controls: {sorted(want ^ got)[:5]}")
        fx = fixture_of(units, "structural repeals the p22 extraction reads and the A2c.6 pipeline (mode A records) "
                               "has no record for; expected labels only; never applied in a reconstruction")
        json.dump(fx, open(a.out, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
        open(a.out, "a", encoding="utf-8", newline="\n").write("\n")
        return check_fixture(a.out)
    if a.corpus:
        fx = json.load(open(a.fixture, encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "all.jsonl")
            import subprocess
            subprocess.run([sys.executable, "-I", os.path.join(HERE, "a3_structural.py"), "records", "--index", a.index,
                            "--records", a.records, "--out", out, "--all-acts"], check=True, stdout=subprocess.DEVNULL)
            units = population(out, pipeline_targets(a.records))
        exp = {key(u): u for u in fx["units"]}
        got = {key(u): u for u in units}
        missing = sorted(set(exp) - set(got))
        extra = sorted(set(got) - set(exp))
        changed = sorted(k for k in set(exp) & set(got) if exp[k] != got[k])
        print(json.dumps({"expected": len(exp), "extracted": len(got), "missing": len(missing), "extra": len(extra),
                          "changed": len(changed)}))
        for k in missing[:10]:
            print("missing", k)
        for k in extra[:10]:
            print("extra", k)
        for k in changed[:10]:
            print("changed", k, exp[k], got[k])
        sys.exit(1 if missing or extra or changed else 0)
    ap.error("one of --check-fixture, --freeze, --corpus")


if __name__ == "__main__":
    main()
