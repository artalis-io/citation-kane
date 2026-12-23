#!/usr/bin/env python3
"""A3 Phase 2.1, correction 7 (typed uncertainty): assess the held re-enactments.

Every certain event that the engine holds as `uncertain_input` in a mode (A, B: the 60 engine
events behind the Phase 2 report's 59 ledger operations; C) is assessed against the six
prerequisites under which a later event may establish what an earlier doubt left open, each
evaluated from the events, the engine's states and the records, never from reader answers:

1. existence: the target's existence is known at the event's effective instant (the typed engine's
   state just before the event's instruction: every event earlier in the order key applied), and
   it is live (absent, for an insertion, with its parent live);
2. structural identity: one target unit (no range), its structure known (no disputed ownership,
   no refused label), and a payload whose leading label is the target's;
3. complete replacement scope: the operation replaces or ends the whole unit (re-enactment,
   repeal, annulment), so it does not read the prior content;
4. verified payload: the record is qualified for application, every verifier verdict confirmed,
   no refusal (mode C: a certain ledger operation);
5. temporal ordering: the event and every upstream blocker have a determined effective date, no
   later than the event's, and no unresolved time covers the target;
6. independence: every unresolved upstream blocker (followed through `uncertain_input` to the held,
   refused, conflicting or undated roots) is a content-only doubt, which cannot change the
   target's existence or identity.

Verdict: recoverable under the rules when all six hold; otherwise not, with every failing
prerequisite. The typed engine's own outcome (applied or not) is reported beside it, and must
agree. Never relaxed: the existence requirement is the engine's.

  tools/mt_p21_typed_assess.py --engine BIN --phase2 DIR --records-A R --records-B R --out DIR
                               [--legacy-run REASON]

Every run (the Phase 2 modes, the sealed modes) is read through the run validator
(tools/a3_engine_config.py, docs/a3/mt-p23-guard.md); the differential's registered states and this
tool's own engine runs are read back through its witness check.
"""
import argparse
import collections
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

FORBIDDEN = ("/eval/a3/mt-ledger", "/eval/a3/phase2/readers", "/eval/a3/p21/eval")
PAYLOAD_REASONS = {"pre_payload_join", "pre_payload_repair"}
LIFE_OPS = {"REENACT", "REPEAL", "ANNUL", "COMMENCE", "REPLACE_TITLE"}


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


def day_before(d):
    return (datetime.date.fromisoformat(d) - datetime.timedelta(days=1)).isoformat()


def targets_of(e):
    if e.get("targets"):
        return e["targets"]
    return [e.get("target")]


def label_of(addr):
    """The last label of a canonical address ("§ 9 (2) a)" -> "a")."""
    if not addr:
        return ""
    last = addr.split()[-1]
    return last.strip("()").rstrip(")").rstrip(".")


LEAD = [re.compile(r"^\s*(\d+(?:/[A-Z])?)\.\s*§"), re.compile(r"^\s*\((\d+[a-z]?)\)"),
        re.compile(r"^\s*([a-z]{1,3})\)")]


def leading_label(text):
    for r in LEAD:
        m = r.match(text or "")
        if m:
            return m.group(1)
    return None


def parent_of(addr):
    parts = addr.split()
    if len(parts) <= 2:
        return ""
    return " ".join(parts[:-1])


def label_key(lab):
    m = re.match(r"^(\d+)(.*)$", lab)
    return (int(m.group(1)), m.group(2)) if m else (10 ** 9, lab)


def expand(t, state):
    """A target's units in a state: the unit, or a range's live siblings from `from` to `to`
    (the engine expands ranges at application, design § 10)."""
    if not isinstance(t, dict):
        return [t]
    pf = parent_of(t["from"])
    lo, hi = label_key(label_of(t["from"])), label_key(label_of(t["to"]))
    depth = len(t["from"].split())
    return [a for a in state if parent_of(a) == pf and len(a.split()) == depth and a != pf and
            lo <= label_key(label_of(a)) <= hi]


def blocker_class(e):
    """The typed classification of a held event (design § 3's evidence rule and the engine's
    operation guard), with the reason."""
    if e.get("effective") is None:
        return "operation-level", "time unresolved (no effective date)"
    if e["op"] not in ("REENACT", "REPLACE_TEXT", "REPEAL_TEXT"):
        return "operation-level", f"{e['op']} changes existence"
    reasons = []
    for b in e.get("blockers") or []:
        if b.get("code") in ("payload_join", "payload_head"):
            continue
        ev = b.get("evidence") or {}
        v = ev.get("verify") or {}
        if not v or any(x != "confirmed" for x in v.values()):
            reasons.append("verify: " + ", ".join(f"{k} {x}" for k, x in sorted(v.items()) if x != "confirmed"))
        if ev.get("refusal"):
            reasons.append("refusal")
        other = [r for r in ev.get("all") or [] if r not in PAYLOAD_REASONS]
        if other or not ev.get("all"):
            reasons.append("reasons: " + ", ".join(other or ["none"]))
    if not e.get("blockers"):
        reasons.append("no evidence")
    if reasons:
        return "operation-level", "; ".join(reasons)
    if e["op"] == "REENACT" and len(targets_of(e)) != 1:
        return "operation-level", "re-enactment of several units"
    if e["op"] == "REENACT" and leading_label(e.get("new")) is None:
        return "operation-level", "re-enactment whose payload has no readable label"
    return "content-only", "verified, payload reasons only" if any(
        (b.get("evidence") or {}).get("verify") for b in e["blockers"]) else "mode C payload blocker"


def order_key(e, rank):
    """The engine's order key (design § 3, model notes 3): date, phase, promulgation, instrument
    rank, position."""
    date = e.get("effective") or e["promulgated"]
    phase = 0 if e.get("pre_commencement") else 1 if e["op"] == "COMMENCE" else 2
    pos = (e.get("position") or [0, 0]) + [0, 0]
    return (date, phase, e["promulgated"], rank[e["instrument"]], pos[0], pos[1])


def before_events(evs_list, e, rank, path):
    """The events, with e's instruction and every event not before it in the order key moved to
    2999-12-31: the state just before e's instruction, on the same universe of units."""
    k = order_key(e, rank)
    grp = (e.get("instruction"), e.get("effective"))
    with open(path, "w", encoding="utf-8") as f:
        for x in evs_list:
            later = x is e or order_key(x, rank) >= k or (
                x.get("instruction") and (x.get("instruction"), x.get("effective")) == grp)
            if later:
                x = dict(x, effective="2999-12-31", promulgated="2999-12-31")
            f.write(json.dumps(x, ensure_ascii=False) + "\n")


def run_states(G, cfg, engine, base, events, dates, out, typed):
    os.makedirs(out, exist_ok=True)
    df = os.path.join(out, "dates.txt")
    with open(df, "w") as f:
        f.write("\n".join(sorted(dates)) + "\n")
    cmd = [engine, "--base", base, "--events", events, "--out", out, "--dates", df]
    if typed:
        cmd.append("--typed")
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"engine failed: {r.stderr[-2000:]}")
    return G.open_states(out, events, engine=cfg, unsealed=True)


def load(run, d):
    """run: a Run (a3_engine_config)"""
    return run.state(d)


def records_by_id(path, ids):
    found = {}
    if not path:
        return found
    with open(guard(path), encoding="utf-8") as f:
        for l in f:
            if not any(i in l for i in ids):
                continue
            r = json.loads(l)
            rid = (r.get("ids") or {}).get("record")
            if rid in ids:
                found[rid] = r
    return found


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--engine", required=True, help="amend-apply after correction 7")
    ap.add_argument("--phase2", required=True)
    ap.add_argument("--records-A")
    ap.add_argument("--records-B")
    ap.add_argument("--registered-states", help="DIR with MODE/after/DATE.jsonl (the differential's)")
    ap.add_argument("--sealed", help="eval/a3/phase2/modes: marks the events Phase 2's sealed states hold")
    ap.add_argument("--out", required=True)
    ap.add_argument("--modes", default="ABC")
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    G = a3_engine_config.guard("mt_p21_typed_assess", a)
    mode_runs, sealed_runs, reg_runs = {}, {}, {}
    for m in a.modes:
        mode_runs[m] = G.open(guard(os.path.join(a.phase2, "modes", m)))
        if a.sealed:
            sealed_runs[m] = G.open(guard(os.path.join(a.sealed, m)))
        reg_runs[m] = G.open_states(guard(os.path.join(a.registered_states, m, "after")), mode_runs[m].events_path,
                                     unsealed=True)
    G.ready()
    cfg = a3_engine_config.engine_config(a.engine)
    base = guard(os.path.join(a.phase2, "base", "mt-base.json"))
    report = {"version": "cik-a3-p21-typed-assess/1", "engine_sha256": sha(a.engine), "modes": {}}
    for m in a.modes:
        events_path = mode_runs[m].events_path
        evs_list = mode_runs[m].events()
        evs = {e["id"]: e for e in evs_list}
        rank = {k: n for n, k in enumerate(sorted({e["instrument"] for e in evs_list}, key=lambda s: s.encode()))}
        sealed = set()
        if a.sealed:
            sr = sealed_runs[m]
            for f in sr.state_dates():
                for u in sr.units(f):
                    for b in list(u["blockers"]) + [x for h in u["history"] for x in h["blockers"]]:
                        if b["code"] == "uncertain_input":
                            sealed.add(b["event"])
        # the events held as uncertain_input at some date in the registered (default) run
        reg = reg_runs[m]
        dates = reg.state_dates()
        held = {}
        for d in dates:
            for u in reg.units(d):
                for b in list(u["blockers"]) + [x for h in u["history"] for x in h["blockers"]]:
                    if b["code"] == "uncertain_input":
                        held.setdefault(b["event"], d)
        cands = sorted(held, key=lambda i: (evs[i].get("effective") or "", i))
        inst = sorted({evs[i]["effective"] for i in cands if evs[i].get("effective")} | {dates[-1]})
        out_t = os.path.join(a.out, m, "typed")
        typed_run = run_states(G, cfg, a.engine, base, events_path, inst, out_t, True)
        # the typed state just before each candidate's instruction
        pre_state = {}
        for i in cands:
            e = evs[i]
            d = e.get("effective") or e["promulgated"]
            od = os.path.join(a.out, m, "before", i[:16].replace(":", "_"))
            os.makedirs(od, exist_ok=True)
            ef = a3_engine_config.layout(od).events
            before_events(evs_list, e, rank, ef)
            pre_state[i] = load(run_states(G, cfg, a.engine, base, ef, [d], od, True), d)
        rec = records_by_id(getattr(a, f"records_{m}", None) if m in "AB" else None, set(cands))
        applied_t = {}
        for d in inst:
            for i in typed_run.applied(d):
                applied_t.setdefault(i, d)
        rows = []
        for i in cands:
            e = evs[i]
            eff = e.get("effective")
            row = {"event": i, "op": e["op"], "targets": targets_of(e), "instrument": e["instrument"],
                   "carrier": (e.get("provenance") or {}).get("carrier"), "effective": eff,
                   "first_held": held[i], "prerequisites": {}, "upstream": []}
            st = pre_state[i]
            row["phase2_sealed"] = i in sealed
            pre = row["prerequisites"]
            # 1. existence at the instant
            ok1, why1 = True, []
            for t in [x for t0 in targets_of(e) for x in (expand(t0, st) if e["op"] != "INSERT" else [t0])]:
                if isinstance(t, dict):
                    ok1, why1 = False, why1 + ["an insertion range: its units are known only at application"]
                    continue
                u = st.get(t)
                if e["op"] == "INSERT":
                    p = st.get(parent_of(t))
                    good = (u is None or (u["status"]["existence"] == "known" and u["state"] == "absent")) and \
                        p is not None and p["status"]["existence"] == "known" and p["state"] in ("awaiting", "in_force")
                else:
                    good = u is not None and u["status"]["existence"] == "known" and u["state"] in ("awaiting", "in_force")
                if not good:
                    ok1 = False
                    why1.append(f"{t}: existence " + ("unknown" if u is not None and u["status"]["existence"] != "known"
                                                      else f"known, {u['state'] if u else 'absent'}"))
            pre["1_existence"] = {"holds": ok1, "why": why1}
            # 2. structural identity
            ok2, why2 = True, []
            ts = targets_of(e)
            if any(isinstance(t, dict) for t in ts):
                ok2, why2 = False, ["a range"]
            for t in ts:
                if isinstance(t, dict):
                    continue
                u = st.get(t)
                if u is not None and u["status"]["structure"] != "known":
                    ok2 = False
                    why2.append(f"{t}: structure unknown")
            if e["op"] in ("REENACT", "INSERT") and len(ts) == 1 and not isinstance(ts[0], dict) and e.get("new"):
                lab = leading_label(e["new"])
                if lab is not None and lab != label_of(ts[0]):
                    ok2 = False
                    why2.append(f"payload label {lab} is not {label_of(ts[0])}")
            pre["2_identity"] = {"holds": ok2, "why": why2}
            # 3. complete replacement scope
            scope = (e.get("scope") or {}).get("kind", "whole")
            ok3 = e["op"] in ("REENACT", "REPEAL", "ANNUL") and scope == "whole"
            pre["3_scope"] = {"holds": ok3, "why": [] if ok3 else [
                f"{e['op']} ({scope}) reads the prior content" if e["op"] in ("REPLACE_TEXT", "REPEAL_TEXT")
                else f"{e['op']} reads its parent's value"]}
            # 4. verified payload
            if m == "C":
                ok4, why4 = bool(e.get("certain")), ["mode C: a certain ledger operation"]
            else:
                r = rec.get(i)
                if r is None:
                    ok4, why4 = False, ["no record"]
                else:
                    lvl = (r.get("qualification") or {}).get("level")
                    v = r.get("verify") or {}
                    bad = [k for k, x in v.items() if x != "confirmed"]
                    ok4 = lvl == "qualified_for_application" and not bad and not r.get("refusal")
                    why4 = [f"level {lvl}"] + ([f"verify {', '.join(bad)} not confirmed"] if bad else []) + \
                        (["refusal"] if r.get("refusal") else []) + [f"payload source {r.get('source')}"]
            pre["4_payload"] = {"holds": ok4, "why": why4}
            if e["op"] == "INSERT":
                for t in ts:
                    p = st.get(parent_of(t)) if not isinstance(t, dict) else None
                    if p is not None and not p.get("own_determined"):
                        pre["3_scope"]["why"].append(f"its parent {parent_of(t)} has unknown content")
            # 6 (and 5). upstream blockers, followed through uncertain_input to their roots
            roots, seen = [], set()
            stack = []
            for t in [x for t0 in ts for x in expand(t0, st)]:
                u = st.get(t)
                for b in (u or {}).get("blockers", []):
                    stack.append((b, t))
                if e["op"] == "INSERT":
                    for b in (st.get(parent_of(t)) or {}).get("blockers", []):
                        stack.append((b, parent_of(t)))
            while stack:
                b, t = stack.pop()
                key = (b.get("code"), b.get("event"), b.get("top"))
                if key in seen:
                    continue
                seen.add(key)
                if b["code"] == "uncertain_input":
                    up = evs[b["event"]]
                    sd = pre_state.get(b["event"], {})
                    for t2 in [x for t0 in targets_of(up) for x in expand(t0, sd)]:
                        for b2 in (sd.get(t2) or {}).get("blockers", []):
                            stack.append((b2, t2))
                        if up["op"] == "INSERT":
                            for b2 in (sd.get(parent_of(t2)) or {}).get("blockers", []):
                                stack.append((b2, parent_of(t2)))
                    continue
                if b["code"] == "ownership":
                    roots.append({"code": "ownership", "top": b.get("top"), "class": "structure",
                                  "why": "disputed ownership of a list's closing words"})
                    continue
                be = evs.get(b.get("event"), {})
                cls, why = blocker_class(be) if b["code"] == "held" else (
                    ("operation-level", f"{b['code']}" + (f" ({b.get('refusal')})" if b.get("refusal") else "")))
                if b["code"] == "time_unresolved":
                    cls, why = "operation-level", "time unresolved"
                roots.append({"code": b["code"], "event": b.get("event"), "op": be.get("op"),
                              "targets": targets_of(be) if be else None, "instrument": be.get("instrument"),
                              "carrier": (be.get("provenance") or {}).get("carrier"),
                              "effective": be.get("effective"), "class": cls, "why": why,
                              "reasons": [x for bb in be.get("blockers") or []
                                          for x in ((bb.get("evidence") or {}).get("all") or [])]})
            row["upstream"] = roots
            # 5. temporal ordering
            ok5, why5 = eff is not None, [] if eff else ["no effective date"]
            for rt in roots:
                if rt.get("event") and rt.get("effective") is None:
                    ok5 = False
                    why5.append(f"upstream {rt['carrier'] or rt['event'][:12]} has no effective date")
                elif rt.get("effective") and eff and rt["effective"] > eff:
                    ok5 = False
                    why5.append(f"upstream {rt['carrier']} takes effect later")
            for t in ts:
                u = st.get(t) if not isinstance(t, dict) else None
                if u is not None and u["status"]["time"] != "known":
                    ok5 = False
                    why5.append(f"{t}: time unresolved")
            pre["5_time"] = {"holds": ok5, "why": why5}
            bad6 = [rt for rt in roots if rt["class"] != "content-only"]
            pre["6_independence"] = {"holds": not bad6, "why": [
                f"{rt.get('carrier') or rt.get('top') or rt.get('event', '')[:12]}: {rt['class']} ({rt['why']})"
                for rt in bad6]}
            failing = [k for k, v in pre.items() if not v["holds"]]
            row["verdict"] = "recoverable" if not failing else "not recoverable"
            row["failing"] = failing
            row["typed_engine_applied"] = applied_t.get(i)
            row["consistent"] = (row["verdict"] == "recoverable") == (applied_t.get(i) is not None)
            rows.append(row)
        summary = {"events": len(rows), "phase2_sealed": sum(r["phase2_sealed"] for r in rows),
                   "by_op": dict(collections.Counter(r["op"] for r in rows)),
                   "verdict": dict(collections.Counter(r["verdict"] for r in rows)),
                   "failing_prerequisite": dict(collections.Counter(f for r in rows for f in r["failing"])),
                   "first_failing": dict(collections.Counter(r["failing"][0] for r in rows if r["failing"])),
                   "only_failing": dict(collections.Counter(r["failing"][0] for r in rows if len(r["failing"]) == 1)),
                   "upstream_roots": dict(collections.Counter(
                       (rt.get("carrier") or rt.get("top") or "?") + " | " + rt["class"]
                       for r in rows for rt in r["upstream"])),
                   "inconsistent_with_engine": [r["event"] for r in rows if not r["consistent"]]}
        report["modes"][m] = {"summary": summary, "events": rows,
                              "inputs": {"events": {"path": events_path, "sha256": sha(events_path)}}}
        print(f"mode {m}: {summary['events']} events: {summary['verdict']}; failing {summary['failing_prerequisite']}; "
              f"inconsistent {len(summary['inconsistent_with_engine'])}", flush=True)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "assessment.json"), "w", encoding="utf-8") as f:
        G.dump(report, f, ensure_ascii=False, indent=1, sort_keys=True)


if __name__ == "__main__":
    main()
