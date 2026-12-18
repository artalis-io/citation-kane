#!/usr/bin/env python3
"""Experimental A3, Phase 2.1: engine counts for mode C runs, from the engine's own outputs.

For each run (an events file, its state directory and the applied-event lists the harness writes
beside the states) and each date:

**Events.** Each event effective by the date is exactly one of:
- applied: in DATE.applied.json;
- refused, by code: a unit's `refused` blocker names it;
- held, own input: a `held` blocker names it (the driver marked it uncertain);
- held, uncertain input: an `uncertain_input` blocker names it;
- held, same-date conflict: a `same_date_conflict` blocker names it;
- held, atomic: none of the above (held with its atomic group).
Events with no effective date, or one after the date, are counted apart.

**Determination.** Over the units in the state that are not determined-ended (repealed, absent,
never commenced): how many are determined. "Changed" units are those whose address, or a unit
containing it (base containers, as the driver's correction 6), is an event's target.

This is not the registered determination measure (pre-registration §7, over the sample universe);
it is reported beside it for development only.

  tools/mt_modec_counts.py --base BASE.json --date D [--date D2] --run NAME=EVENTS:STATES[:APPLIED]...
"""
import argparse
import collections
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mt_ledger_records import canon, chain, containers  # noqa: E402

ENDED = ("repealed", "absent", "never_commenced")


def count(events, states, applied_dir, date, cont):
    ev = [json.loads(x) for x in open(events, encoding="utf-8")]
    S = [json.loads(x) for x in open(os.path.join(states, date + ".jsonl"), encoding="utf-8")]
    A = set(json.load(open(os.path.join(applied_dir, date + ".applied.json"))))
    named = collections.defaultdict(dict)
    for u in S:
        for b in u["blockers"]:
            named[b["event"]].setdefault(b["code"], b.get("refusal"))
    cls = collections.Counter()
    per = {}
    for e in ev:
        if e["id"] == "base:commence":
            continue
        if e["effective"] is None or e["effective"] > date:
            c = "not_effective" if e["effective"] else "undated"
        elif e["id"] in A:
            c = "applied"
        elif "refused" in named[e["id"]]:
            c = "refused:" + named[e["id"]]["refused"]
        elif "held" in named[e["id"]]:
            c = "held:own_input"
        elif "uncertain_input" in named[e["id"]]:
            c = "held:uncertain_input"
        elif "same_date_conflict" in named[e["id"]]:
            c = "held:same_date_conflict"
        else:
            c = "held:atomic"
        cls[c] += 1
        per[e["id"]] = c
    targets = {canon(e["target"]) for e in ev if isinstance(e.get("target"), str) and e["target"]}
    det = collections.Counter()
    for u in S:
        if u["state"] in ENDED and u["determined"]:
            continue
        ch = chain(u["address"], cont) or [u["address"]]
        changed = any(a in targets for a in ch) or any(u["address"].startswith(t + " ") for t in targets)
        for g in ("all", "changed") if changed else ("all",):
            det[g + ":n"] += 1
            det[g + ":determined"] += bool(u["determined"])
    return {"events": dict(sorted(cls.items())), "events_total": sum(cls.values()),
            "applied": cls["applied"], "refused": sum(v for k, v in cls.items() if k.startswith("refused")),
            "held": sum(v for k, v in cls.items() if k.startswith("held")),
            "determination": {g: {"units": det[g + ":n"], "determined": det[g + ":determined"]}
                              for g in ("all", "changed")}}, per


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--date", action="append", required=True)
    ap.add_argument("--run", action="append", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    cont = containers(json.load(open(a.base))["units"])
    out = {"version": "cik-a3-p21-modec-counts/1", "runs": {}}
    for r in a.run:
        name, spec = r.split("=", 1)
        parts = spec.split(":")
        events, states = parts[0], parts[1]
        applied = parts[2] if len(parts) > 2 else states
        out["runs"][name] = {}
        for d in a.date:
            if not os.path.exists(os.path.join(states, d + ".jsonl")):
                continue
            res, per = count(events, states, applied, d, cont)
            out["runs"][name][d] = dict(res, per_event=per)
    if a.out:
        json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False, sort_keys=True)
    for name, ds in out["runs"].items():
        for d, res in ds.items():
            dt = res["determination"]
            print(f"{name} {d}: applied {res['applied']} refused {res['refused']} held {res['held']} "
                  f"of {res['events_total']}; {json.dumps(res['events'])}; determined all "
                  f"{dt['all']['determined']}/{dt['all']['units']}, changed "
                  f"{dt['changed']['determined']}/{dt['changed']['units']}")


if __name__ == "__main__":
    main()
