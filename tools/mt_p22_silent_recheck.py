#!/usr/bin/env python3
"""A3 Phase 2.2: re-check of the registered scorer's silent-omission items against the run's own
state (the coordinator's direct recheck, made reproducible).

For each run and each item of `silent_omissions_v2` in the deterministic score file (a ledger v2
operation the scorer counted as silently omitted at a date), with the run's state at that date:
- `effect_present`: the operation's effect is in the determined state: a REPEAL or ANNUL whose
  unit is repealed or absent; any other operation whose unit is determined and whose text
  contains the operation's new text head and tail (first and last 40 characters, whitespace
  normalised);
- `superseded`: the effect is absent, but a later certain REPEAL or ANNUL of the unit or an
  ancestor, effective on or after the operation and by the date, is in the run's applied list
  (from the run's own events and applied lists) and the state reports the unit repealed, absent or
  never commenced;
- `effect_absent`: neither.
Reads only the score file named, ledger v2 and run directories; refuses reader answers and the
development evaluation's answer files. No truth beyond the ledger operation itself is read.

  mt_p22_silent_recheck.py --score SCORE.json --ledger LEDGER_V2.json --run NAME=DIR [...] --out OUT.json
  mt_p22_silent_recheck.py --self-test
"""
import argparse
import collections
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (docs/a3/mt-p23-cfg.md)

FORBIDDEN = ("/phase2/readers", "dev-eval.json", "/readers/", "/eval-dev/answers")
DEAD = ("repealed", "absent", "never_commenced")


def guard(p):
    rp = os.path.realpath(p)
    for f in FORBIDDEN:
        if f in rp:
            sys.exit(f"refused: {p} ({f})")
    return rp


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def op_date(op):
    for k in ("effective", "commences"):
        m = re.search(r"(\d{4}-\d{2}-\d{2})", str(op.get(k) or ""))
        if m:
            return m.group(1)
    return None


def recheck(items, ledger, run):
    evs = {}
    for line in open(os.path.join(run, "events.jsonl"), encoding="utf-8"):
        e = json.loads(line)
        evs[e["id"]] = e
    res, rows = collections.Counter(), []
    for it in items:
        op = ledger[int(str(it["ledger"]).split(":")[-1])]
        st = {u["address"]: u for u in map(json.loads, open(os.path.join(run, "states", it["date"] + ".jsonl"), encoding="utf-8"))}
        addr = it.get("determined_unit") or it["target"]
        u = st.get(addr) or st.get(it["target"])
        if op["operation"] in ("REPEAL", "ANNUL"):
            ok = u is not None and u["state"] in ("repealed", "absent")
        else:
            t = norm(u.get("text")) if u else ""
            h, tl = norm(op.get("new_text_head")), norm(op.get("new_text_tail"))
            ok = u is not None and u["determined"] and (not h or h[:40] in t) and (not tl or tl[-40:] in t)
        fate, by = ("effect_present", None) if ok else ("effect_absent", None)
        if not ok and u is not None and u["state"] in DEAD:
            # the run's own change log: the change that ended the unit (its own repeal, an
            # ancestor's or its container's), by a certain applied REPEAL or ANNUL dated on or
            # after the operation and by the date
            ap = os.path.join(run, "states", it["date"] + ".applied.json")
            applied = set(json.load(open(ap))) if os.path.exists(ap) else set()
            cp = os.path.join(run, "states", it["date"] + ".changes.jsonl")
            d0 = op_date(op)
            for c in (map(json.loads, open(cp, encoding="utf-8")) if os.path.exists(cp) else []):
                e = evs.get(c.get("event"))
                if c["address"] == u["address"] and c.get("to") in ("repealed", "never_commenced", "never") and \
                        e and e["op"] in ("REPEAL", "ANNUL") and e.get("certain") and e["id"] in applied and \
                        c["date"] <= it["date"] and (d0 is None or c["date"] >= d0):
                    fate, by = "superseded", e["id"]
        res[fate] += 1
        rows.append({"ledger": it["ledger"], "date": it["date"], "target": it["target"], "fate": fate,
                     "superseded_by": by, "state": (u or {}).get("state"), "determined": (u or {}).get("determined")})
    return dict(res), rows


def self_test():
    with tempfile.TemporaryDirectory() as d:
        run = os.path.join(d, "run")
        os.makedirs(os.path.join(run, "states"))
        ledger = [{"operation": "REENACT", "new_text_head": "(1) Új szöveg kezdete", "new_text_tail": "vége.", "commences": "2020-01-01"},
                  {"operation": "REPEAL", "commences": "2020-01-01"},
                  {"operation": "REENACT", "new_text_head": "(2) Másik", "new_text_tail": "zárás.", "commences": "2020-01-01"},
                  {"operation": "REENACT", "new_text_head": "(3) Harmadik", "new_text_tail": "pont.", "commences": "2020-01-01"}]
        evs = [{"id": "r", "op": "REPEAL", "target": "§ 2", "certain": True, "effective": "2021-01-01"}]
        open(os.path.join(run, "events.jsonl"), "w").write("".join(json.dumps(e) + "\n" for e in evs))
        lines = [{"address": "§ 1 (1)", "state": "in_force", "determined": True, "text": "(1) Új szöveg kezdete és vége."},
                 {"address": "§ 1 (2)", "state": "repealed", "determined": True, "text": None},
                 {"address": "§ 2 (2)", "state": "repealed", "determined": True, "text": None},
                 {"address": "§ 1 (3)", "state": "in_force", "determined": True, "text": "(3) Más."}]
        open(os.path.join(run, "states", "2022-01-01.jsonl"), "w").write("".join(json.dumps(x) + "\n" for x in lines))
        json.dump(["r"], open(os.path.join(run, "states", "2022-01-01.applied.json"), "w"))
        open(os.path.join(run, "states", "2022-01-01.changes.jsonl"), "w").write(json.dumps(
            {"address": "§ 2 (2)", "event": "r", "op": "REPEAL", "date": "2021-01-01", "from": "in_force",
             "to": "repealed"}) + "\n")
        items = [{"ledger": "v2:0", "date": "2022-01-01", "target": "§ 1 (1)"},
                 {"ledger": "v2:1", "date": "2022-01-01", "target": "§ 1 (2)"},
                 {"ledger": "v2:2", "date": "2022-01-01", "target": "§ 2 (2)"},
                 {"ledger": "v2:3", "date": "2022-01-01", "target": "§ 1 (3)"}]
        c, rows = recheck(items, ledger, run)
        fates = [r["fate"] for r in rows]
        ok = fates == ["effect_present", "effect_present", "superseded", "effect_absent"] and rows[2]["superseded_by"] == "r"
    print("mt_p22_silent_recheck self-test:", "passed" if ok else f"FAILED {fates}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--score")
    ap.add_argument("--ledger")
    ap.add_argument("--run", action="append", default=[], help="NAME=DIR (NAME as in the score file)")
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        sys.exit(0 if self_test() else 1)
    S = json.load(open(guard(a.score)))["modes"]
    L = json.load(open(guard(a.ledger)))["first_order"]
    out = {}
    for spec in a.run:
        name, d = spec.split("=", 1)
        a3_engine_config.guard_runs("mt_p22_silent_recheck", d)
        c, rows = recheck(S[name]["silent_omissions_v2"]["items"], L, guard(d))
        out[name] = {"counts": c, "items": rows}
        print(name, json.dumps(c))
    if a.out:
        json.dump(out, open(guard(a.out), "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
