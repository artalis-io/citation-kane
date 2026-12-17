#!/usr/bin/env python3
"""The A3 phase 0 corpus differential: every record whose qualification level, scope, sentences,
support or a text field changed between two corpus runs, classified by mechanism.

Usage: a3_phase0_differential.py --old RUN_DIR --new RUN_DIR --views DIR --out SUMMARY.json
                                 [--list CHANGES.jsonl]

Records are matched by text file, carrier, operation and targets, in order (tools/corpus_run.py's
key). Each changed record gets one mechanism, judged from the new record's own evidence:

  scope_binding        the scope changed, or the new record's scope words are unbound (refused)
  sentence_binding     the sentences changed under a list's sentence words (scope_binding set)
  pair_frame           a record of a carrier whose words before its first quotation hold a scope
                       word ("… bekezdés nyitó szövegrészében, …"; the views, --views): that word
                       no longer ends the pair frame, so the designations before it are read (a
                       record present in one run only, or a field read from another pair; lists
                       of more than AM_TARGETS_MAX designations keep a different first eight)
  typography_rendered  a text field changed and the new field has established script sites
  typography_held      the level fell and a new field has an undecided script site
  semantics_after_binding  the level fell by Q_PRE_SEMANTICS on a record bound by the rule (the
                       independent reading reads the other conjunct's scope words)
  instruction_atomicity the level changed by Q_PRE_INSTRUCTION, or by inventory completeness
                       (Q_PRE_INV_*), where another record of the same instruction (carrier) has
                       one of the mechanisms above
  identity             the level changed only through identity (witness) reasons in a carrier
                       with one of the mechanisms above
  unexplained          anything else: to be investigated

Python standard library only; the runs are data outside Git.
"""
import argparse
import collections
import json
from pathlib import Path

APP = "qualified_for_application"
Q_PRE_INSTRUCTION = 1 << 23
Q_PRE_PAYLOAD_JOIN = 1 << 24
Q_PRE_SEMANTICS = 1 << 25
Q_PRE_INV = (1 << 26) | (1 << 27) | (1 << 28)
TEXTS = ("old_text", "new_text", "opening", "closing")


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


def scripts(x):
    return [k for v in (x.get("payload") or {}).values() for k in v.get("scripts", [])]


def level(x):
    return x["qualification"]["level"] if x else None


def reasons(x):
    return x["qualification"].get("reasons", 0) if x else 0


def qualifier_frame(text):
    """a scope word ("szövegrész…" not naming a quotation) outside quotations in the carrier"""
    out, depth = [], 0
    for ch in text:
        if ch == "\u201e":
            depth += 1
        elif ch in "\u201d\u201c" and depth:
            depth -= 1
            out.append("\u201d")
        elif not depth:
            out.append(ch)
    bare = "".join(out)
    i = bare.find("szövegrész")
    while i >= 0:
        j = i - 1
        while j >= 0 and bare[j].isspace():
            j -= 1
        if j < 0 or bare[j] != "\u201d":
            return True
        i = bare.find("szövegrész", i + 1)
    return False


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--views", required=True, help="the views the runs read (mk/instruments/FILE)")
    ap.add_argument("--list")
    a = ap.parse_args()
    old, new = load(a.old), load(a.new)
    pairs = []
    for k in old.keys() | new.keys():
        o, n = old.get(k, []), new.get(k, [])
        for i in range(max(len(o), len(n))):
            pairs.append((k, o[i] if i < len(o) else None, n[i] if i < len(n) else None))
    # carriers the rule acted on: a new record with scope words bound
    bound_carriers = {(k[0], k[1]) for k, _, y in pairs if y and y.get("scope_binding")}
    frame_cache = {}

    def frame(x, y):
        r = y or x
        k = (r.get("file"), r["carrier"])
        if k not in frame_cache:
            a_, b_ = r["carrier_span"]
            t = (Path(a.views) / "mk/instruments" / r["file"]).read_bytes()[a_:b_]
            frame_cache[k] = qualifier_frame(t.decode("utf-8", "replace"))
        return frame_cache[k]

    direct = {}
    changed = []
    for k, x, y in pairs:
        if x and y:
            diff = [f for f in ("support", "scope", "sentences") + TEXTS if x.get(f) != y.get(f)]
            if level(x) != level(y):
                diff.append("level")
        else:
            diff = ["presence"]
        if not diff:
            continue
        mech = None
        if x is None or y is None:
            if (k[0], k[1]) in bound_carriers or frame(x, y):
                mech = "pair_frame"
        elif "scope" in diff or y.get("scope") == "unbound":
            mech = "scope_binding"
        elif "sentences" in diff and y.get("scope_binding"):
            mech = "sentence_binding"
        elif any(f in diff for f in TEXTS) and any(s[2] != "UNDECIDED" for s in scripts(y)):
            mech = "typography_rendered"
        elif (level(y) != APP and level(x) == APP and any(s[2] == "UNDECIDED" for s in scripts(y))
              and reasons(y) & Q_PRE_PAYLOAD_JOIN):
            mech = "typography_held"
        elif level(x) != level(y) and reasons(y) & Q_PRE_SEMANTICS and y.get("scope_binding"):
            mech = "semantics_after_binding"
        elif any(f in diff for f in ("support",) + TEXTS) and frame(x, y):
            mech = "pair_frame"
        if mech:
            direct[(k[0], k[1])] = direct.get((k[0], k[1]), set()) | {mech}
        changed.append([k, x, y, diff, mech])
    for c in changed:
        k, x, y, diff, mech = c
        if mech:
            continue
        carrier = (k[0], k[1])
        if carrier in direct or carrier in bound_carriers:
            r = reasons(y) | reasons(x)
            if r & (Q_PRE_INSTRUCTION | Q_PRE_INV):
                c[4] = "instruction_atomicity"
            elif diff == ["level"]:
                c[4] = "identity"
        if not c[4] and y and scripts(y) and diff == ["level"]:
            c[4] = "typography_held" if any(s[2] == "UNDECIDED" for s in scripts(y)) else "identity"
        if not c[4]:
            c[4] = "unexplained"
    by_mech = collections.Counter(c[4] for c in changed)
    trans = collections.Counter()
    for k, x, y, diff, mech in changed:
        trans[(mech, level(x) or "absent", level(y) or "absent")] += 1
    app_old = sum(level(x) == APP for _, x, _ in pairs if x)
    app_new = sum(level(y) == APP for _, _, y in pairs if y)
    unexplained = [{"file": k[0], "carrier": k[1], "operation": k[2], "targets": json.loads(k[3]),
                    "fields": diff, "old_level": level(x), "new_level": level(y)}
                   for k, x, y, diff, mech in changed if mech == "unexplained"]
    out = {"version": "cik-a3-phase0-differential/1", "old": str(a.old), "new": str(a.new),
           "records_old": sum(1 for _, x, _ in pairs if x), "records_new": sum(1 for _, _, y in pairs if y),
           "application_old": app_old, "application_new": app_new,
           "changed": len(changed), "by_mechanism": dict(by_mech.most_common()),
           "transitions": [{"mechanism": m, "from": f, "to": t, "records": n}
                           for (m, f, t), n in sorted(trans.items(), key=lambda z: (-z[1], z[0]))],
           "left_application": sum(1 for _, x, y, _, _ in changed if level(x) == APP and level(y) != APP),
           "entered_application": sum(1 for _, x, y, _, _ in changed if level(x) != APP and level(y) == APP),
           "unexplained": unexplained[:200], "unexplained_count": len(unexplained)}
    Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if a.list:
        with open(a.list, "w", encoding="utf-8") as f:
            for k, x, y, diff, mech in changed:
                f.write(json.dumps({"file": k[0], "carrier": k[1], "operation": k[2],
                                    "targets": json.loads(k[3]), "mechanism": mech, "fields": diff,
                                    "old": {fl: x.get(fl) for fl in ("support", "scope", "sentences") + TEXTS} | {"level": level(x)} if x else None,
                                    "new": {fl: y.get(fl) for fl in ("support", "scope", "scope_binding", "sentences") + TEXTS} | {"level": level(y), "reasons": reasons(y), "scripts": scripts(y)} if y else None},
                                   ensure_ascii=False) + "\n")
    print(json.dumps({k: out[k] for k in ("records_old", "records_new", "application_old", "application_new",
                                          "changed", "by_mechanism", "left_application", "entered_application",
                                          "unexplained_count")}))


if __name__ == "__main__":
    main()
