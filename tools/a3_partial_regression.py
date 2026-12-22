#!/usr/bin/env python3
"""A3 Phase 2.2: the frozen regression material for partial extraction.

The completeness guard with `--guard-partial` (tools/mt_reconstruct_auto.py) makes an Mt.
instruction partial when a covering record's own inventory reports an obligation no record meets
(`inventory.missing`) or its group is incomplete. In modes A and B (frozen records) that is 23
instructions; whole-act uncertainty from each is the opt-in, separately measured configuration
(receipt docs/a3/mt-p22-conservation.md). These 23 are frozen here, **labels only** (instrument,
provision, item, byte span, the covering records' ids, carriers, Mt. targets, inventory counts,
the guard's time; no gazette text), in `test/fixtures/a3-partial-regression.json`, as permanent
regression material for a future bounded-effect semantics. Nothing reads the fixture on the
automatic path.

  a3_partial_regression.py --check-fixture F                     (make check)
  a3_partial_regression.py --freeze --manifest DRIVER.json --records R --out F
  a3_partial_regression.py --corpus --index I --records R --mt-view V --fixture F   (local)

Python standard library only.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import a3_engine_config  # noqa: E402  (a driver run's layout; nothing here reads a run's output)
MT = "TV/2012/1"
FIELDS = ("instrument", "file", "provision", "item", "span", "effective", "records")
RFIELDS = ("record", "why", "carrier", "operation", "mt_targets", "inventory", "group_incomplete", "level")


def canon(units):
    return hashlib.sha256(json.dumps(units, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def labels(manifest, records):
    rows = [r for r in json.load(open(manifest))["guard"]["census"] if r.get("partial")]
    want = {p["record"] for r in rows for p in r["partial"]}
    recs = {}
    for line in open(records, encoding="utf-8"):
        if '"ids"' not in line:
            continue
        k = line.find('"record": "')
        if k < 0 or line[k + 11:k + 75] not in want:
            continue
        x = json.loads(line)
        recs[x["ids"]["record"]] = x
    out = []
    for r in rows:
        rs = []
        for p in r["partial"]:
            x = recs[p["record"]]
            ts = [t for t in x.get("targets") or [] if (t["from"] if isinstance(t, dict) else t).startswith(MT + " ")]
            rs.append({"record": p["record"], "why": p["why"], "carrier": x.get("carrier"), "operation": x["operation"],
                       "mt_targets": ts, "inventory": x.get("inventory"), "group_incomplete": bool(x.get("group_incomplete")),
                       "level": x["qualification"]["level"]})
        out.append({"instrument": r["instrument"], "file": r["file"], "provision": r["provision"], "item": r["item"],
                    "span": r["span"], "effective": r.get("effective"), "records": rs})
    return sorted(out, key=lambda u: (u["file"], u["span"]))


def check_fixture(path):
    f = json.load(open(path, encoding="utf-8"))
    units, bad = f["units"], []
    if canon(units) != f["units_sha256"]:
        bad.append("digest")
    for u in units:
        if set(u) != set(FIELDS) or not u["records"]:
            bad.append(f"fields {u.get('instrument')}")
        for r in u["records"]:
            if set(r) != set(RFIELDS) or r["why"] not in ("inventory_missing", "group_incomplete"):
                bad.append(f"record fields {r.get('record')}")
            if r["why"] == "inventory_missing" and not (r["inventory"] or {}).get("missing"):
                bad.append(f"flag {r['record'][:12]}")
    if units != sorted(units, key=lambda u: (u["file"], u["span"])) or len(units) != f["counts"]["instructions"]:
        bad.append("order or count")
    if bad:
        print(f"a3_partial_regression: fixture FAILED: {bad[:10]}")
        sys.exit(1)
    print(f"a3_partial_regression: fixture {f['units_sha256'][:16]}: {len(units)} instructions, "
          f"{sum(len(u['records']) for u in units)} records")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-fixture")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--corpus", action="store_true")
    ap.add_argument("--manifest")
    ap.add_argument("--records")
    ap.add_argument("--index")
    ap.add_argument("--mt-view")
    ap.add_argument("--fixture")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.check_fixture:
        return check_fixture(a.check_fixture)
    if a.freeze:
        units = labels(a.manifest, a.records)
        fx = {"version": "cik-a3-p22-partial-regression/1",
              "note": "Mt. instructions made partial by --guard-partial in modes A and B (identical); labels only; "
                      "regression material for a future bounded-effect semantics, never an input",
              "counts": {"instructions": len(units), "records": sum(len(u["records"]) for u in units)},
              "units_sha256": canon(units), "units": units}
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(fx, f, indent=1, ensure_ascii=False)
            f.write("\n")
        return check_fixture(a.out)
    if a.corpus:
        fx = json.load(open(a.fixture, encoding="utf-8"))
        with tempfile.TemporaryDirectory() as d:
            m = os.path.join(d, "driver.json")
            subprocess.run([sys.executable, "-I", os.path.join(HERE, "mt_reconstruct_auto.py"), "--records", a.records,
                            "--index", a.index, "--mt-view", a.mt_view, "--out", a3_engine_config.layout(d).events,
                            "--manifest", m, "--types", "typed", "--guard", "--guard-partial"],
                           check=True, stdout=subprocess.DEVNULL)
            units = labels(m, a.records)
        same = canon(units) == fx["units_sha256"]
        print(json.dumps({"expected": len(fx["units"]), "found": len(units), "identical": same}))
        sys.exit(0 if same else 1)
    ap.error("one of --check-fixture, --freeze, --corpus")


if __name__ == "__main__":
    main()
