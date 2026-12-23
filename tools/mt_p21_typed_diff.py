#!/usr/bin/env python3
"""A3 Phase 2.1, correction 7 (typed uncertainty): the corpus differential.

Runs the registered event files of modes A, B and C through the engine before the correction
(`--before`, built from ade692e) and after it (`--after`): after with the registered defaults,
and after with `--typed` (each held event's own evidence decides whether its doubt is content
only). Every after run gets the completeness items (`--conditional`): the four missing gazette
issues, from the date of the issue before each, and in modes A and B the drivers' open items,
from their instruments' publication dates. Then it compares, per mode and unit-date:

- before against after (registered defaults), on every field the before engine writes: what the
  engine change does by itself (typed refusals);
- after against typed: units and unit-dates newly determined, and every component (existence,
  content, structure, time) that goes from unknown to known, with the event that justifies it:
  the re-enactment that resolved the unit, or the held events whose doubt the evidence rule made
  content only.

It reads only the registered events, the base, the dates, the drivers' manifests (open items)
and the views index (dates). It refuses the reference ledger, the readers, the scores and the
Phase 2.1 evaluation truth. Python standard library only.

  tools/mt_p21_typed_diff.py --before BIN --after BIN --phase2 DIR --index INDEX --out DIR
                             [--legacy-run REASON]

The modes' runs are read through the run validator (tools/a3_engine_config.py,
docs/a3/mt-p23-guard.md); the engine runs are read back through its witness check.
"""
import argparse
import collections
import hashlib
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

FORBIDDEN = ("/eval/a3/mt-ledger", "/eval/a3/phase2/readers", "/eval/a3/p21/eval")
FIELDS = ("address", "kind", "state", "determined", "own_determined", "partly", "text", "own_text",
          "title", "blockers", "history", "resolved_by", "context_unchecked", "uncertain_descendants")
# The missing issues (docs/validation/q1-archive-2026-12-13.md) and the date of the issue before
# each in the views index: the earliest date each could have been published.
MISSING = {"2019/100": "2019-06-13", "2022/1": "2022-01-01", "2026/120": "2026-08-27",
           "2026/142": "2026-09-29"}
COMPONENTS = ("existence", "content", "structure", "time")


def guard(path):
    p = os.path.realpath(path)
    if any(f in p for f in FORBIDDEN) or os.path.basename(p).startswith("score"):
        sys.exit(f"refused: {path} is evaluation truth or the reference ledger")
    return p


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def jl(path):
    with open(guard(path), encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def conditional(mode_run, index, out):
    """The completeness items of a mode (a validated Run): missing issues and the driver's open
    items."""
    items = [{"id": f"missing:{k}", "from": v} for k, v in MISSING.items()]
    drv = json.load(open(guard(mode_run.file("driver.json")), encoding="utf-8"))
    dates = {}
    if drv.get("open_items"):
        for r in jl(index):
            dates[r["key"]] = r.get("date")
        seen = set()
        for o in drv["open_items"]:
            if o["instrument"] in seen:
                continue
            seen.add(o["instrument"])
            if not dates.get(o["instrument"]):
                sys.exit(f"no date for the open item's instrument {o['instrument']}")
            items.append({"id": f"open:{o['instrument']}", "from": dates[o["instrument"]]})
    with open(out, "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it, ensure_ascii=False) + "\n")
    return items


def run(G, binary, base, events, out, dates, extra):
    os.makedirs(out, exist_ok=True)
    r = subprocess.run([binary, "--base", base, "--events", events, "--out", out, "--dates", dates, *extra],
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"engine failed: {r.stderr[-2000:]}")
    with open(os.path.join(out, "engine.log"), "w") as f:
        f.write(r.stderr)
    return G.open_states(out, events, unsealed=True)


def load_state(run, d):
    """run: a Run (a3_engine_config)"""
    return run.state(d)


def comp_known(u, c):
    return u is not None and u.get("status", {}).get(c) == "known"


def comp_blockers(u, c):
    s = (u or {}).get("status", {}).get(c)
    return [] if s in (None, "known") else s.get("unknown", [])


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--phase2", required=True, help="eval/a3/phase2 (base, dates, modes)")
    ap.add_argument("--index", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--extra-date", default="2026-12-12")
    ap.add_argument("--modes", default="ABC")
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    G = a3_engine_config.guard("mt_p21_typed_diff", a)
    mode_runs = {m: G.open(guard(os.path.join(a.phase2, "modes", m))) for m in a.modes}
    G.ready()
    os.makedirs(a.out, exist_ok=True)
    base = guard(os.path.join(a.phase2, "base", "mt-base.json"))
    dates = [l.strip() for l in open(guard(os.path.join(a.phase2, "dates.txt"))) if l.strip()]
    if a.extra_date not in dates:
        dates = sorted(dates + [a.extra_date])
    dates_file = os.path.join(a.out, "dates.txt")
    with open(dates_file, "w") as f:
        f.write("\n".join(dates) + "\n")
    manifest = {"version": "cik-a3-p21-typed-diff/1", "base": {"path": base, "sha256": sha(base)},
                "dates": {"path": dates_file, "n": len(dates)},
                "engines": {"before": {"path": a.before, "sha256": sha(a.before)},
                            "after": {"path": a.after, "sha256": sha(a.after)}},
                "index": {"path": a.index, "sha256": sha(guard(a.index))}, "modes": {}}
    report = {"modes": {}}
    for m in a.modes:
        mr = mode_runs[m]
        events = guard(mr.events_path)
        evs = {e["id"]: e for e in mr.events()}
        cond = os.path.join(a.out, f"conditional-{m}.jsonl")
        items = conditional(mr, a.index, cond)
        od = os.path.join(a.out, m)
        rb = run(G, a.before, base, events, os.path.join(od, "before"), dates_file, [])
        ra = run(G, a.after, base, events, os.path.join(od, "after"), dates_file, ["--conditional", cond])
        rt = run(G, a.after, base, events, os.path.join(od, "typed"), dates_file, ["--typed", "--conditional", cond])
        manifest["modes"][m] = {"events": {"path": events, "sha256": sha(events)},
                                "conditional": {"path": cond, "items": len(items)}}
        r = {"before_vs_after": {"unit_dates_differing": 0, "fields": collections.Counter(), "examples": []},
             "after_vs_typed": {"newly_determined_unit_dates": 0, "newly_own_determined_unit_dates": 0,
                                "newly_determined_units": set(), "lost_determined_unit_dates": 0,
                                "cleared": collections.Counter(), "raised": collections.Counter(),
                                "transitions": []},
             "applied": {}, "completeness": {}}
        for d in dates:
            sb = load_state(rb, d)
            sa = load_state(ra, d)
            st = load_state(rt, d)
            ab = rb.applied(d)
            aa = ra.applied(d)
            at = rt.applied(d)
            r["applied"][d] = {"before": len(ab), "after": len(aa), "typed": len(at),
                               "newly_applied_typed": sorted(set(at) - set(aa)),
                               "newly_applied_after": sorted(set(aa) - set(ab)),
                               "dropped_typed": sorted(set(aa) - set(at))}
            # completeness: one label per date (it reaches every unit)
            anyu = next(iter(sa.values()))
            r["completeness"][d] = anyu.get("conditional_on", [])
            bva = r["before_vs_after"]
            for addr in sorted(set(sb) | set(sa)):
                x, y = sb.get(addr), sa.get(addr)
                diffs = [f for f in FIELDS if (x or {}).get(f) != (y or {}).get(f)]
                if diffs:
                    bva["unit_dates_differing"] += 1
                    for f in diffs:
                        bva["fields"][f] += 1
                    if len(bva["examples"]) < 40:
                        bva["examples"].append({"date": d, "unit": addr, "fields": diffs,
                                                "before_blockers": (x or {}).get("blockers"),
                                                "after_blockers": (y or {}).get("blockers")})
            avt = r["after_vs_typed"]
            for addr in sorted(set(sa) | set(st)):
                x, y = sa.get(addr), st.get(addr)
                if x is None or y is None:
                    avt["transitions"].append({"date": d, "unit": addr, "component": "listed",
                                               "after": x is not None, "typed": y is not None})
                    continue
                if not x["determined"] and y["determined"]:
                    avt["newly_determined_unit_dates"] += 1
                    avt["newly_determined_units"].add(addr)
                if x["determined"] and not y["determined"]:
                    avt["lost_determined_unit_dates"] += 1
                if not x["own_determined"] and y["own_determined"]:
                    avt["newly_own_determined_unit_dates"] += 1
                for c in COMPONENTS:
                    kx, ky = comp_known(x, c), comp_known(y, c)
                    if kx == ky:
                        continue
                    if ky:
                        avt["cleared"][c] += 1
                        just = {}
                        if y.get("own_determined") and y.get("history"):
                            last = y["history"][-1]
                            just["resolved_by"] = last["resolved_by"]
                            ev = evs.get(last["resolved_by"], {})
                            just["resolving_op"] = ev.get("op")
                            just["resolving_instrument"] = ev.get("instrument")
                        held = sorted({b["event"] for b in comp_blockers(x, c) if "event" in b and
                                       b["event"] not in {bb.get("event") for bb in comp_blockers(y, c)}})
                        just["cleared_blockers"] = held
                        avt["transitions"].append({"date": d, "unit": addr, "component": c,
                                                   "after_blockers": comp_blockers(x, c),
                                                   "typed_blockers": comp_blockers(y, c), **just})
                    else:
                        avt["raised"][c] += 1
                        avt["transitions"].append({"date": d, "unit": addr, "component": c, "raised": True,
                                                   "after_blockers": comp_blockers(x, c),
                                                   "typed_blockers": comp_blockers(y, c)})
        avt = r["after_vs_typed"]
        avt["newly_determined_units"] = sorted(avt["newly_determined_units"])
        for k in ("cleared", "raised"):
            avt[k] = dict(avt[k])
        r["before_vs_after"]["fields"] = dict(r["before_vs_after"]["fields"])
        r["content_only_events"] = sorted(
            {b for t in avt["transitions"] for b in t.get("cleared_blockers", [])})
        report["modes"][m] = r
        print(f"mode {m}: before/after differ at {r['before_vs_after']['unit_dates_differing']} unit-dates; "
              f"typed: {avt['newly_determined_unit_dates']} unit-dates newly determined "
              f"({len(avt['newly_determined_units'])} units), cleared {avt['cleared']}, raised {avt['raised']}",
              flush=True)
    with open(os.path.join(a.out, "diff.json"), "w", encoding="utf-8") as f:
        G.dump(report, f, ensure_ascii=False, indent=1, sort_keys=True)
    with open(os.path.join(a.out, "manifest.json"), "w", encoding="utf-8") as f:
        G.dump(manifest, f, ensure_ascii=False, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
