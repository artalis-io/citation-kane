#!/usr/bin/env python3
"""The A3 phase 0b corpus differential: every record whose qualification level, support, scope,
sentences, a text field or the verifier's operation check changed between two corpus runs,
classified by mechanism (adapted from tools/a3_phase0_differential.py on fix/a2c6-phase0).

Usage: a3_phase0b_differential.py --old RUN_DIR --new RUN_DIR --out SUMMARY.json
                                  [--list CHANGES.jsonl]

Records are matched by text file, carrier, operation and targets, in order (tools/corpus_run.py's
key). Each changed record gets one mechanism, judged from the new record's own evidence:

  destructive_subject    a destructive record (REPEAL, REPEAL_TEXT, CANCEL_COMMENCEMENT, ANNUL)
                         whose target the verifier no longer reads as the destructive predicate's
                         subject: the new record carries "destructive_subject" (criterion or
                         unread) and its operation check is contradicted or unread
  instruction_atomicity  the level changed by Q_PRE_INSTRUCTION, Q_PRE_GROUP or inventory
                         completeness (Q_PRE_INV_*), where another record of the same instruction
                         (carrier) is destructive_subject
  instruction_dependency the level changed by Q_PRE_INSTRUCTION in an instrument with a
                         destructive_subject record (a cross-carrier dependency, cik_q_dependent)
  unexplained            anything else: to be investigated

Python standard library only; the runs are data outside Git.
"""
import argparse
import collections
import json
from pathlib import Path

APP = "qualified_for_application"
Q_PRE_GROUP = 1 << 20
Q_PRE_INSTRUCTION = 1 << 23
Q_PRE_INV = (1 << 26) | (1 << 27) | (1 << 28)
TEXTS = ("old_text", "new_text", "opening", "closing")
DESTRUCTIVE = ("REPEAL", "REPEAL_TEXT", "CANCEL_COMMENCEMENT", "ANNUL")


def key_of(x):
    t = json.dumps(x.get("targets") or [], ensure_ascii=False, sort_keys=True)
    return (x.get("file") or x["instrument"], x["carrier"], x["operation"], t)


def load(p):
    recs = collections.defaultdict(list)
    with open(Path(p) / "records.jsonl", encoding="utf-8") as f:
        for line in f:
            x = json.loads(line)
            if "operation" in x and "carrier" in x:
                recs[key_of(x)].append(x)
    return recs


def level(x):
    return x["qualification"]["level"] if x else None


def reasons(x):
    return x["qualification"].get("reasons", 0) if x else 0


def op_check(x):
    return (x.get("verify") or {}).get("operation") if x else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--list")
    a = ap.parse_args()
    old, new = load(a.old), load(a.new)
    pairs = []
    for k in old.keys() | new.keys():
        o, n = old.get(k, []), new.get(k, [])
        for i in range(max(len(o), len(n))):
            pairs.append((k, o[i] if i < len(o) else None, n[i] if i < len(n) else None))
    direct_carriers, direct_files = set(), set()
    changed = []
    for k, x, y in pairs:
        if x and y:
            diff = [f for f in ("support", "scope", "sentences") + TEXTS if x.get(f) != y.get(f)]
            if level(x) != level(y):
                diff.append("level")
            if op_check(x) != op_check(y):
                diff.append("operation_check")
        else:
            diff = ["presence"]
        if not diff:
            continue
        mech = None
        if (y and x and k[2] in DESTRUCTIVE and y.get("destructive_subject")
                and op_check(y) in ("contradicted", "unread") and op_check(x) == "confirmed"):
            mech = "destructive_subject"
            direct_carriers.add((k[0], k[1]))
            direct_files.add(k[0])
        changed.append([k, x, y, diff, mech])
    for c in changed:
        k, x, y, diff, mech = c
        if mech:
            continue
        r = reasons(y) | reasons(x)
        if (k[0], k[1]) in direct_carriers and r & (Q_PRE_INSTRUCTION | Q_PRE_GROUP | Q_PRE_INV):
            c[4] = "instruction_atomicity"
        elif k[0] in direct_files and r & Q_PRE_INSTRUCTION and diff == ["level"]:
            c[4] = "instruction_dependency"
        else:
            c[4] = "unexplained"
    by_mech = collections.Counter(c[4] for c in changed)
    trans = collections.Counter()
    for k, x, y, diff, mech in changed:
        trans[(mech, k[2] if mech == "destructive_subject" else "", level(x) or "absent",
               level(y) or "absent")] += 1
    app_old = sum(level(x) == APP for _, x, _ in pairs if x)
    app_new = sum(level(y) == APP for _, _, y in pairs if y)

    def destr(k):
        return k[2] in DESTRUCTIVE

    unexplained = [{"file": k[0], "carrier": k[1], "operation": k[2], "targets": json.loads(k[3]),
                    "fields": diff, "old_level": level(x), "new_level": level(y)}
                   for k, x, y, diff, mech in changed if mech == "unexplained"]
    out = {"version": "cik-a3-phase0b-differential/1", "old": str(a.old), "new": str(a.new),
           "records_old": sum(1 for _, x, _ in pairs if x), "records_new": sum(1 for _, _, y in pairs if y),
           "application_old": app_old, "application_new": app_new,
           "changed": len(changed), "by_mechanism": dict(by_mech.most_common()),
           "transitions": [{"mechanism": m, "operation": o, "from": f, "to": t, "records": n}
                           for (m, o, f, t), n in sorted(trans.items(), key=lambda z: (-z[1], z[0]))],
           "left_application": sum(1 for _, x, y, _, _ in changed if level(x) == APP and level(y) != APP),
           "entered_application": sum(1 for _, x, y, _, _ in changed if level(x) != APP and level(y) == APP),
           "destructive_left_application": sum(1 for k, x, y, _, _ in changed
                                               if destr(k) and level(x) == APP and level(y) != APP),
           "destructive_entered_application": sum(1 for k, x, y, _, _ in changed
                                                  if destr(k) and level(x) != APP and level(y) == APP),
           "destructive_newly_refused": sum(1 for k, x, y, _, _ in changed if destr(k) and x and y
                                            and x["support"] == "supported" and y["support"] != "supported"),
           "unexplained": unexplained[:200], "unexplained_count": len(unexplained)}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if a.list:
        with open(a.list, "w", encoding="utf-8") as f:
            for k, x, y, diff, mech in changed:
                f.write(json.dumps({"file": k[0], "carrier": k[1], "operation": k[2],
                                    "targets": json.loads(k[3]), "mechanism": mech, "fields": diff,
                                    "old": {"support": x.get("support"), "level": level(x),
                                            "operation_check": op_check(x), "reasons": reasons(x)} if x else None,
                                    "new": {"support": y.get("support"), "level": level(y),
                                            "operation_check": op_check(y), "reasons": reasons(y),
                                            "destructive_subject": y.get("destructive_subject"),
                                            "refusal": y.get("refusal")} if y else None},
                                   ensure_ascii=False) + "\n")
    print(json.dumps({k: out[k] for k in ("records_old", "records_new", "application_old", "application_new",
                                          "changed", "by_mechanism", "left_application", "entered_application",
                                          "destructive_left_application", "destructive_entered_application",
                                          "destructive_newly_refused", "unexplained_count")}))


if __name__ == "__main__":
    main()
