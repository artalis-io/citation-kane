#!/usr/bin/env python3
"""The stage-2 gate (A2c.5): records read from views against the baseline.

Usage: stage2_gate.py --run RUN_DIR [--baseline RUN_DIR] [--data DIR] [--out FILE]

RUN_DIR is a corpus run over the views (tools/view_run.py, then tools/corpus_run.py with
identity witnesses); the baseline defaults to eval/a2c-corpus/run-step4c. Records are
matched by instrument, carrier, operation and targets (the files differ). Checks:

  1. the wrong commencements (test/regress/a2c5-source-integrity.json, wrong_commencement):
     each record exists and commences on its expected date;
  2. the positive controls (positive_controls): each record exists, with its operation,
     targets, texts and commencement unchanged; its qualification is reported, and any
     change is explained by a source condition (Q_PRE_SOURCE) or, under policy 2, by an
     identity reason (structural: a target known by its designation only);
  3. the populations: records per qualification level in both runs, and the records
     qualified for application in the baseline that are not now, by the reason now
     holding them (Q_PRE_SOURCE and its conditions, or others), and the reverse.

Exits 1 if 1 or 2 fails. Python standard library only.
"""
import argparse
import collections
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("operation", "targets", "old_text", "new_text", "commences", "executes", "within", "scope",
          "support")
Q_PRE_SOURCE = 1 << 21
REASONS = {1 << 16: "target_commencement", 1 << 17: "second_order", 1 << 18: "division", 1 << 19: "time",
           1 << 20: "group", Q_PRE_SOURCE: "source"}
SRC = {2: "unresolved", 4: "garbled", 8: "no_receipt", 16: "receipt", 32: "owner"}


def tkey(x):
    return (x.get("instrument"), x.get("carrier"), x.get("operation"),
            json.dumps(x.get("targets") or [], ensure_ascii=False, sort_keys=True))


def load(run):
    recs = collections.defaultdict(list)
    for line in open(Path(run) / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if "operation" in x:
            recs[tkey(x)].append(x)
    return recs


def level(x):
    return (x.get("qualification") or {}).get("level", "refused")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--run", required=True)
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--baseline", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    data = Path(a.data)
    base_dir = Path(a.baseline) if a.baseline else data / "eval" / "a2c-corpus" / "run-step4c"
    new, base = load(a.run), load(base_dir)
    reg = json.loads((ROOT / "test" / "regress" / "a2c5-source-integrity.json").read_text(encoding="utf-8"))
    fails = []

    wrong = []
    for w in reg["wrong_commencement"]:
        k = (w["instrument"], w["carrier"], w["operation"], json.dumps(w["targets"], ensure_ascii=False,
                                                                           sort_keys=True))
        xs = new.get(k, [])
        got = [x["commences"].get("date") for x in xs]
        ok = bool(xs) and all(d == w["expected_commences"] for d in got)
        wrong.append({"carrier": w["carrier"], "targets": w["targets"], "expected": w["expected_commences"],
                      "got": got, "levels": [level(x) for x in xs], "ok": ok})
        if not ok:
            fails.append(f"wrong commencement not fixed: {w['carrier']} {w['targets']} -> {got}")

    controls = []
    for c in reg["positive_controls"]["records"]:
        k = (c["instrument"], c["carrier"], c["operation"], json.dumps(c["targets"], ensure_ascii=False,
                                                                           sort_keys=True))
        xs, bs = new.get(k, []), base.get(k, [])
        entry = {"instrument": c["instrument"], "carrier": c["carrier"], "found": len(xs),
                 "baseline": len(bs)}
        if not xs or len(xs) != len(bs):
            entry["ok"] = False
            fails.append(f"positive control missing: {c['carrier']} {c['targets']} ({len(xs)} vs {len(bs)})")
        else:
            changed = sorted({f for x, b in zip(xs, bs) for f in FIELDS if x.get(f) != b.get(f)})
            entry["changed_fields"] = changed
            entry["levels"] = [level(x) for x in xs]
            entry["reasons"] = [(x.get("qualification") or {}).get("reasons", 0) for x in xs]
            entry["source"] = [x.get("source") for x in xs]
            # a level change must come from the source conditions alone
            # under policy 2 (stage 3) a control may also stop at identity: structural, with an
            # identity reason (a designation-only target)
            unexplained = [x for x in xs if level(x) != "qualified_for_application"
                           and not ((x.get("qualification") or {}).get("reasons", 0) & Q_PRE_SOURCE)
                           and not (level(x) == "structurally_verified"
                                    and (x.get("qualification") or {}).get("reasons", 0) & 0xFFFF)]
            entry["ok"] = not changed and not unexplained
            if changed:
                fails.append(f"positive control changed: {c['carrier']} {c['targets']}: {changed}")
            if unexplained:
                fails.append(f"positive control lost application without a source or identity reason: {c['carrier']}")
        controls.append(entry)

    def levels(recs):
        return dict(collections.Counter(level(x) for xs in recs.values() for x in xs))

    lost, gained = collections.Counter(), collections.Counter()
    lost_src = collections.Counter()
    for k in base.keys() | new.keys():
        bs, xs = base.get(k, []), new.get(k, [])
        bq = sum(level(x) == "qualified_for_application" for x in bs)
        nq = sum(level(x) == "qualified_for_application" for x in xs)
        if bq > nq:
            if not xs:
                lost["record absent"] += bq - nq
                continue
            for x in xs:
                if level(x) == "qualified_for_application":
                    continue
                r = (x.get("qualification") or {}).get("reasons", 0)
                why = ("refused" if level(x) == "refused" else
                       "+".join(n for b, n in REASONS.items() if r & b) or f"identity:{r}")
                lost[why] += 1
                if r & Q_PRE_SOURCE:
                    lost_src["+".join(n for b, n in SRC.items() if (x.get("source") or 0) & b)] += 1
        elif nq > bq:
            gained["record new" if not bs else "qualified now"] += nq - bq
    rep = {"version": "cik-stage2-gate/1", "run": str(a.run), "baseline": str(base_dir),
           "wrong_commencement": wrong, "positive_controls": {
               "records": len(controls), "ok": sum(1 for c in controls if c.get("ok")),
               "lost_application_by_source": sum(1 for c in controls for lv, s in zip(c.get("levels", []), c.get("source", []))
                                                 if lv != "qualified_for_application"),
               "entries": controls},
           "levels": {"baseline": levels(base), "views": levels(new)},
           "application_lost": dict(lost.most_common()), "application_lost_source": dict(lost_src.most_common()),
           "application_gained": dict(gained), "failures": fails}
    out = Path(a.out) if a.out else Path(a.run) / "stage2-gate.json"
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("levels", "application_lost", "application_lost_source",
                                          "application_gained")}, indent=1))
    print(f"wrong commencements fixed: {sum(w['ok'] for w in wrong)}/{len(wrong)}; positive controls "
          f"unchanged: {rep['positive_controls']['ok']}/{len(controls)}; failures: {len(fails)}")
    for f in fails[:20]:
        print("  " + f)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
