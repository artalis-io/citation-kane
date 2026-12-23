#!/usr/bin/env python3
"""A3 Phase 2.3 (`order`): same-day ordering evidence, permutation test and census.

The engine (src/apply/apply.c, formal/lifecycle `stepBlock`) applies the instructions of one
date and phase in any order that respects the precedences the events state ("after"), and keeps
a unit determined only when every such order gives it the same value; the order key's
promulgation, instrument rank and position are never evidence of the order. This tool supplies
the precedences that an independent rule establishes, each with its provenance, and never one
from file order, instrument numbering, publication or processing order.

  edges     --events IN --base BASE --engine ENG --out OUT [--report R] [--rules R1,R2] [--tmp D]
            adds "after" to the events of an instruction that an ordering rule places after
            another instruction of the same block, and reports every same-day pair of
            interacting instructions with its decision.
  permute   --base BASE --events EV --engine ENG --dates DATES --states REF --seed N [--tmp D]
            the permutation test: the events in a shuffled line order, every dated event's
            promulgation set to one day, instruments renamed at random and carrier positions
            redrawn per instruction (the key's tie-breaks permuted); every determined value of
            every unit at every date must equal the reference run's.
  census    --run DIR --ref DIR [--out F]   unit-level changes between two runs' states.
  --self-test --engine ENG

Rules (each edge names its rule, authority and evidence):
  R1 supplement-presupposes-division. An instruction that supplements a unit P with a new
     lower-level unit (INSERT of P's child) presupposes that P is divided: an undivided unit
     cannot be supplemented with a lower-level unit, it must be re-enacted (R/2009/IRM/61, the
     drafting decree, § 108 (1) d) and § 106 (2) c); its numbering, § 37 (1)). When P is
     undivided in the state before the block (determined, live, no live or possible child) and
     another instruction of the block re-enacts P (or an ancestor) with lower-level units of P,
     the supplement follows that re-enactment.
  R2 express-reference. An instruction whose own words name another instrument of the block
     with "megállapított", "módosított" or "beiktatott" (the text as established, amended or
     inserted by it) follows that instrument's instructions on the units both touch.

Reads no evaluation truth (refused paths as in tools/mt_p23_dep.py) and no ledger in modes A/B
(it reads only the events it is given). Python standard library only.
"""
import argparse
import datetime
import hashlib
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (docs/a3/mt-p23-cfg.md)

FORBIDDEN = ("/phase2/readers", "/phase2/score", "/p21/eval", "/eval-dev", "/eval-final", "/p23/heldout",
             "/p23/eval")
DATA = os.path.expanduser("~/artalis.io/data/citation-kane")
R1_AUTH = "R/2009/IRM/61 § 108 (1) d), § 106 (2) c), § 37 (1)"
R2_AUTH = "the later instrument's own words"
LIVE = ("in_force", "awaiting")
ROMAN = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
         (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
R2_WORDS = r"(?:megállapított|módosított|beiktatott|megállapítva|módosítva|beiktatva)"
KEYS = ("determined", "own_determined", "existence_determined", "wording_determined", "in_force_determined")


def guard(path):
    p = os.path.realpath(path)
    for f in FORBIDDEN:
        if f in p:
            sys.exit(f"refused: {path} is evaluation truth ({f})")
    return p


def jlines(path):
    with open(guard(path), encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


_G = None  # the run validator's session (main, self_test)


def jdump(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_G.labelled(obj) if _G else obj, f, ensure_ascii=False, indent=1)
        f.write("\n")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def day_before(d):
    return (datetime.date.fromisoformat(d) - datetime.timedelta(days=1)).isoformat()


def roman(n):
    out = ""
    for v, s in ROMAN:
        while n >= v:
            out += s
            n -= v
    return out


def designation(instrument):
    """the act's citation form ('2018. évi CXVII. törvény'); None for other instruments"""
    m = re.fullmatch(r"TV/(\d{4})/(\d+)", instrument or "")
    return f"{m.group(1)}. évi {roman(int(m.group(2)))}. törvény" if m else None


def targets(e):
    t = e.get("targets")
    if t:
        return [x if isinstance(x, str) else x.get("from") for x in t]
    t = e.get("target")
    if t is None:
        return []
    return [t if isinstance(t, str) else t.get("from")]


def toks(a):
    return a.split(" ") if a else []


def prefix(a, b):
    """a is b or an ancestor of b (addresses of the base's form, '§ 128 (3) a)')"""
    ta, tb = toks(a), toks(b)
    return len(ta) <= len(tb) and tb[:len(ta)] == ta


def parent(a):
    t = toks(a)
    return " ".join(t[:-1]) if len(t) >= 3 and t[0] == "§" else None


def phase(e):
    return 0 if e.get("pre_commencement") else 1 if e.get("op") == "COMMENCE" else 2


def blocks(events):
    """(effective, phase) -> {instruction: [event indices]} over dated events"""
    out = {}
    for i, e in enumerate(events):
        if not e.get("effective"):
            continue
        out.setdefault((e["effective"], phase(e)), {}).setdefault(e.get("instruction") or e["id"], []).append(i)
    return out


def interact(events, g, h):
    """a proxy of the engine's `interact` for reporting: some target of one under some target of
    the other, or an insertion's parent under the other's target"""
    tg = [t for i in g for t in targets(events[i]) if t is not None]
    th = [t for i in h for t in targets(events[i]) if t is not None]
    return any(prefix(x, y) or prefix(y, x) for x in tg for y in th)


# ---- the engine -------------------------------------------------------------------------------

def run_engine(engine, base, events, dates, tmp, payloads=False):
    """the engine's states, read back through the validator's witness check (a Run)"""
    os.makedirs(tmp, exist_ok=True)
    L = a3_engine_config.layout(tmp)
    ev = L.events
    with open(ev, "w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    df = os.path.join(tmp, "dates.txt")
    with open(df, "w", encoding="utf-8") as f:
        f.write("".join(d + "\n" for d in sorted(set(dates))))
    out = L.states
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
    cmd = [engine, "--base", base, "--events", ev, "--out", out, "--dates", df]
    if payloads:
        cmd += ["--payloads", os.path.join(tmp, "payloads.jsonl")]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        sys.exit(f"mt_p23_order: engine failed: {r.stderr[-2000:]}")
    return _G.open_states(out, ev, engine=a3_engine_config.engine_config(engine), unsealed=True)


def load_state(run, d):
    """run: a Run (a3_engine_config)"""
    return run.state(d)


# ---- the rules --------------------------------------------------------------------------------

def r1_premise(state, P):
    """P undivided before the block: determined, live, and no child live or possibly existing"""
    u = state.get(P)
    if not u or u.get("state") not in LIVE or not u.get("existence_determined") or not u.get("wording_determined"):
        return None
    kids = [a for a, v in state.items() if parent(a) == P]
    for a in kids:
        v = state[a]
        if v.get("state") in LIVE or not v.get("existence_determined"):
            return None
    return {"unit": P, "state": u.get("state"), "children_listed": sorted(kids),
            "children_live_or_possible": []}


def divides(e, split, P):
    """the REENACT e re-enacts P (or an ancestor) with lower-level units of P (its split)"""
    if e.get("op") != "REENACT" or not split or split.get("refusal"):
        return []
    ts = targets(e)
    if len(ts) != 1 or ts[0] is None or not prefix(ts[0], P):
        return []
    made = []
    for unit in split.get("units") or []:
        for part in unit.get("parts") or []:
            rel = part.get("rel") or ""
            a = (ts[0] + " " + rel).strip() if rel else ts[0]
            if parent(a) == P:
                made.append(a)
    return sorted(set(made))


def rule_r1(events, blk, state, splits):
    """R1 edges in one block: [(before_instruction, after_instruction, provenance)]"""
    out = []
    pre_targets = None
    for gy, iy in blk.items():
        for i in iy:
            e = events[i]
            if e.get("op") != "INSERT":
                continue
            ts = targets(e)
            if len(ts) != 1 or not ts[0] or not parent(ts[0]):
                continue
            P = parent(ts[0])
            prem = r1_premise(state, P)
            if not prem:
                continue
            for gx, ix in blk.items():
                if gx == gy:
                    continue
                for j in ix:
                    made = divides(events[j], splits.get(events[j]["id"]), P)
                    if not made:
                        continue
                    out.append((gx, gy, {
                        "rule": "R1 supplement-presupposes-division", "authority": R1_AUTH,
                        "supplement": {"event": e["id"], "instrument": e.get("instrument"),
                                       "carrier": (e.get("provenance") or {}).get("carrier"),
                                       "inserted": ts[0]},
                        "division": {"event": events[j]["id"], "instrument": events[j].get("instrument"),
                                     "carrier": (events[j].get("provenance") or {}).get("carrier"),
                                     "target": targets(events[j])[0], "creates": made},
                        "premise": prem}))
    return out


def carrier_text(e, mk):
    """the instruction's own words around its carrier: the issue text at the record's span (A, B),
    or the view before the payload (C); None when the events give neither"""
    p = e.get("provenance") or {}
    if p.get("issue_span") and p.get("file") and mk:
        issue = p["file"].split("/")[0]
        path = os.path.join(mk, "text-raw", issue + ".txt")
        if os.path.exists(path):
            b = open(guard(path), "rb").read()
            s0, s1 = p["issue_span"]
            return b[max(0, s0 - 600):s1].decode("utf-8", "replace")
    pay = p.get("payload") or {}
    if pay.get("view") and pay.get("span") and os.path.exists(pay["view"]):
        t = open(guard(pay["view"]), encoding="utf-8").read()
        s0, s1 = pay["span"]
        return t[max(0, s0 - 600):s0]
    return None


def rule_r2(events, blk, mk, text_of=carrier_text):
    out = []
    for gy, iy in blk.items():
        insts = {events[i].get("instrument") for i in iy}
        for gx, ix in blk.items():
            if gx == gy or not interact(events, ix, iy):
                continue
            x_inst = {events[j].get("instrument") for j in ix} - insts
            for xi in sorted(x for x in x_inst if x):
                des = designation(xi)
                if not des:
                    continue
                # "törvény" doubles its last consonant in suffixed forms ("törvénnyel")
                pat = re.compile(re.escape(des[:-1]) + r"\w*[^.;:„”\"]{0,80}?" + R2_WORDS)
                for i in iy:
                    t = text_of(events[i], mk)
                    m = pat.search(t) if t else None
                    if m:
                        out.append((gx, gy, {"rule": "R2 express-reference", "authority": R2_AUTH,
                                             "event": events[i]["id"], "instrument": events[i].get("instrument"),
                                             "names": xi, "quote": m.group(0)}))
                        break
    return out


def derive(events, base, engine, tmp, rules=("R1", "R2"), mk=None):
    """the edges and the report; events are not modified"""
    bl = blocks(events)
    pairs = []
    for (d, ph), blk in sorted(bl.items()):
        gs = sorted(blk)
        for a in range(len(gs)):
            for b in range(a + 1, len(gs)):
                if interact(events, blk[gs[a]], blk[gs[b]]):
                    pairs.append({"date": d, "phase": ph, "instructions": [gs[a], gs[b]],
                                  "instruments": sorted({events[i].get("instrument")
                                                         for i in blk[gs[a]] + blk[gs[b]]})})
    cand = sorted({p["date"] for p in pairs if p["phase"] == 2})
    edges = []
    cur = [dict(e) for e in events]
    while cand:
        st_dir = run_engine(engine, base, cur, [day_before(d) for d in cand], tmp, payloads=True)
        splits = {s["id"]: s for s in jlines(os.path.join(tmp, "payloads.jsonl"))}
        found_at = None
        for d in cand:
            blk = bl.get((d, 2), {})
            new = []
            if "R1" in rules:
                st = load_state(st_dir, day_before(d))
                # a pre-commencement change of the same day could re-enact P first: no edge then
                pre = {t for (dd, ph), b0 in bl.items() if dd == d and ph == 0
                       for ix in b0.values() for i in ix for t in targets(events[i]) if t}
                new += [x for x in rule_r1(events, blk, st, splits)
                        if not any(prefix(t, x[2]["premise"]["unit"]) or prefix(x[2]["premise"]["unit"], t)
                                   for t in pre)]
            if "R2" in rules:
                new += rule_r2(events, blk, mk)
            if new:
                found_at = d
                for gx, gy, prov in new:
                    edges.append({"date": d, "before": gx, "after": gy, **prov})
                    for i in blk[gy]:
                        aft = cur[i].setdefault("after", [])
                        if not any(a.get("instruction") == gx for a in aft):
                            aft.append({"instruction": gx, "rule": prov["rule"], "authority": prov["authority"]})
                break
        cand = [d for d in cand if found_at and d > found_at]
    for p in pairs:
        p["edges"] = [e["rule"] for e in edges if e["date"] == p["date"] and
                      {e["before"], e["after"]} == set(p["instructions"])]
        p["decision"] = ("ordered: " + ", ".join(p["edges"])) if p["edges"] else "consensus of every order"
    return cur, edges, pairs


# ---- the permutation test ---------------------------------------------------------------------

def permuted(events, seed):
    rnd = random.Random(seed)
    ev = [dict(e) for e in events]
    rnd.shuffle(ev)
    names = sorted({e.get("instrument") for e in ev})
    fresh = [f"X/{rnd.random():.12f}" for _ in names]
    ren = dict(zip(names, fresh))
    carriers = {}
    for e in ev:
        e["instrument"] = ren[e.get("instrument")]
        if e.get("effective"):
            e["promulgated"] = "2000-01-01"
        pos = list(e.get("position") or [0, 0])
        k = e.get("instruction") or e["id"]
        if k not in carriers:
            carriers[k] = rnd.randrange(1 << 30)
        e["position"] = [carriers[k]] + pos[1:]
    return ev


def determined_view(u):
    """what a run determines of a unit: each determination flag, and the values determined"""
    out = {k: bool(u.get(k)) for k in KEYS}
    if u.get("determined"):
        out["text"] = u.get("text")
    if u.get("own_determined"):
        out["own_text"] = u.get("own_text")
    if u.get("existence_determined"):
        out["state"] = u.get("state")
        out["title"] = u.get("title")
    if u.get("in_force_determined"):
        out["in_force"] = u.get("in_force")
    return out


def compare_states(a_dir, b_dir, dates=None):
    """a_dir, b_dir: Runs (a3_engine_config)"""
    diffs = []
    for f in a_dir.state_dates():
        if dates and f[:10] not in dates:
            continue
        A, B = load_state(a_dir, f), load_state(b_dir, f)
        for k in sorted(set(A) | set(B)):
            x, y = A.get(k), B.get(k)
            if x is None or y is None or determined_view(x) != determined_view(y):
                diffs.append({"date": f[:10], "unit": k, "ref": x and determined_view(x),
                              "permuted": y and determined_view(y)})
    return diffs


# ---- the census ---------------------------------------------------------------------------------

def census(run, ref, dates=None):
    """per unit and date: newly determined, newly undetermined, changed determined value (in each
    of the determination dimensions)"""
    rows = {"newly_determined": [], "newly_undetermined": [], "changed_value": [], "presence": []}
    for f in ref.state_dates():
        if dates and f[:10] not in dates:
            continue
        A, B = load_state(ref, f), load_state(run, f)
        for k in sorted(set(A) | set(B)):
            x, y = A.get(k), B.get(k)
            if x is None or y is None:
                rows["presence"].append({"date": f[:10], "unit": k, "ref": x is not None, "run": y is not None})
                continue
            vx, vy = determined_view(x), determined_view(y)
            for key in KEYS:
                if vx[key] and not vy[key]:
                    rows["newly_undetermined"].append({"date": f[:10], "unit": k, "dimension": key})
                elif vy[key] and not vx[key]:
                    rows["newly_determined"].append({"date": f[:10], "unit": k, "dimension": key})
            for v in ("text", "own_text", "state", "title", "in_force"):
                if v in vx and v in vy and vx[v] != vy[v]:
                    rows["changed_value"].append({"date": f[:10], "unit": k, "field": v, "ref": vx[v], "run": vy[v]})
    return rows


# ---- self-test ----------------------------------------------------------------------------------

def self_test(engine):
    global _G
    _G = a3_engine_config.guard("mt_p23_order self-test", a3_engine_config.fixture_args())
    tmp = tempfile.mkdtemp(prefix="p23order-")
    try:
        assert designation("TV/2018/117") == "2018. évi CXVII. törvény" and designation("R/2009/IRM/61") is None
        assert parent("§ 128 (3)") == "§ 128" and parent("§ 128") is None and prefix("§ 12", "§ 12 (1)")
        assert not prefix("§ 12", "§ 128")
        base = {"format": "cik-a3-mt-base/1", "bytes": 0, "fragments": [], "named": [], "units": [
            {"address": "", "kind": "act", "state": "awaiting", "text": "", "close": "", "title": None},
            {"address": "§ 1", "kind": "section", "state": "awaiting", "text": "1. § Egy.\n", "close": "",
             "title": None},
            {"address": "§ 2", "kind": "section", "state": "awaiting", "text": "2. § (1) Kettő.\n", "close": "",
             "title": None},
            {"address": "§ 2 (1)", "kind": "paragraph", "state": "awaiting", "text": "(1) Kettő.\n", "close": "",
             "title": None}]}
        bp = os.path.join(tmp, "base.json")
        jdump(base, bp)

        def ev(i, ins, op, tgt, new=None, inst="TV/2020/1", prom="2020-01-01", eff="2021-01-01", old=None):
            return {"id": i, "instruction": ins, "instrument": inst, "op": op, "target": tgt, "new": new, "old": old,
                    "effective": eff, "promulgated": prom, "position": [1, 0], "certain": True,
                    "scope": {"kind": "whole", "n": None}, "all_occurrences": False}
        com = {"id": "c", "instruction": "c", "instrument": "TV/2019/1", "op": "COMMENCE", "target": "",
               "effective": "2020-01-01", "promulgated": "2019-01-01", "position": [0, 0], "certain": True}
        # § 1 undivided: the re-enactment divides it, the supplement with (3) follows it (R1)
        es = [com, ev("x", "X#1", "REENACT", "§ 1", "1. § (1) Első. (2) Második.", inst="TV/2020/1",
                      prom="2020-03-01"),
              ev("y", "Y#1", "INSERT", "§ 1 (3)", "(3) Harmadik.", inst="TV/2020/2", prom="2020-06-01")]
        cur, edges, pairs = derive(es, bp, engine, os.path.join(tmp, "w1"))
        assert len(edges) == 1 and edges[0]["before"] == "X#1" and edges[0]["after"] == "Y#1", edges
        assert cur[2]["after"][0]["instruction"] == "X#1" and "after" not in cur[1]
        assert pairs[0]["decision"].startswith("ordered")
        # the order is the content's, not the key's: the supplement promulgated first still follows
        es2 = [com, ev("x", "X#1", "REENACT", "§ 1", "1. § (1) Első. (2) Második.", inst="TV/2020/9",
                       prom="2020-09-01"),
               ev("y", "Y#1", "INSERT", "§ 1 (3)", "(3) Harmadik.", inst="TV/2020/2", prom="2020-02-01")]
        _, edges2, _ = derive(es2, bp, engine, os.path.join(tmp, "w2"))
        assert [(e["before"], e["after"]) for e in edges2] == [("X#1", "Y#1")]
        # § 2 already divided: no premise, no edge; the pair is left to the consensus
        es3 = [com, ev("x", "X#1", "REENACT", "§ 2", "2. § (1) Első. (2) Második."),
               ev("y", "Y#1", "INSERT", "§ 2 (3)", "(3) Harmadik.", inst="TV/2020/2", prom="2020-06-01")]
        _, edges3, pairs3 = derive(es3, bp, engine, os.path.join(tmp, "w3"))
        assert edges3 == [] and pairs3[0]["decision"] == "consensus of every order"
        # two text changes of one unit by two instruments: no rule, never the promulgation order
        es4 = [com, ev("x", "X#1", "REPLACE_TEXT", "§ 1", "Kettő", old="Egy"),
               ev("y", "Y#1", "REPLACE_TEXT", "§ 1", "Három", old="Egy", inst="TV/2020/2", prom="2020-06-01")]
        _, edges4, pairs4 = derive(es4, bp, engine, os.path.join(tmp, "w4"))
        assert edges4 == [] and len(pairs4) == 1
        # R2: the later instrument names the earlier one's text as established by it
        blk = {"X#1": [1], "Y#1": [2]}
        es5 = [com, ev("x", "X#1", "REENACT", "§ 2", "2. § Új.", inst="TV/2018/117"),
               ev("y", "Y#1", "REPLACE_TEXT", "§ 2", "b", old="a", inst="TV/2019/126")]
        txt = {"y": "Az Mt. 2018. évi CXVII. törvénnyel megállapított 2. §-ában az „a” szövegrész helyébe"}
        r2 = rule_r2(es5, blk, None, text_of=lambda e, mk: txt.get(e["id"]))
        assert [(a, b) for a, b, _ in r2] == [("X#1", "Y#1")], r2
        txt = {"y": "Az Mt. 2. §-ában a 2018. évi CXVII. törvény szerinti „a” szövegrész helyébe"}
        assert rule_r2(es5, blk, None, text_of=lambda e, mk: txt.get(e["id"])) == []
        # the engine with the edge: (3) determined; without it, uncertain; the permutation keeps both
        dates = ["2021-01-01"]
        for evs, det3 in ((cur, True), (es, False)):
            sd = run_engine(engine, bp, evs, dates, os.path.join(tmp, "e"))
            s = load_state(sd, "2021-01-01")
            assert bool(s["§ 1 (3)"]["determined"]) == det3, (det3, s["§ 1 (3)"])
            assert s["§ 1 (1)"]["determined"] and s["§ 1 (1)"]["text"].startswith("(1) Első")
            ref = os.path.join(tmp, "ref")
            shutil.rmtree(ref, ignore_errors=True)
            shutil.copytree(sd.states_dir, ref)
            ref = _G.open_states(ref, sd.events_path, unsealed=True)
            for seed in range(4):
                pd = run_engine(engine, bp, permuted(evs, seed), dates, os.path.join(tmp, "p"))
                assert compare_states(ref, pd) == [], seed
        c = census(ref, ref)
        assert not any(c.values())
        print("mt_p23_order: self-test passed")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", nargs="?")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--engine")
    ap.add_argument("--events")
    ap.add_argument("--base")
    ap.add_argument("--out")
    ap.add_argument("--report")
    ap.add_argument("--rules", default="R1,R2")
    ap.add_argument("--mk", default=os.path.join(DATA, "mk"))
    ap.add_argument("--tmp")
    ap.add_argument("--dates")
    ap.add_argument("--states")
    ap.add_argument("--seed", type=int, action="append")
    ap.add_argument("--run")
    ap.add_argument("--ref")
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args(argv)
    if a.self_test:
        self_test(a.engine)
        return 0
    global _G
    _G = a3_engine_config.guard("mt_p23_order", a)
    if a.cmd == "edges":  # a run driver's step: the events of the run it builds, before the engine
        _G.ready()
    tmp = a.tmp or tempfile.mkdtemp(prefix="p23order-")
    if a.cmd == "edges":
        events = jlines(a.events)
        cur, edges, pairs = derive(events, a.base, a.engine, tmp, tuple(a.rules.split(",")), a.mk)
        with open(a.out, "w", encoding="utf-8") as f:
            for e in cur:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")  # run-guard: engine input
        rep = {"version": "cik-a3-p23-order/1", "events": {"path": a.events, "sha256": sha(a.events)},
               "out": {"path": a.out, "sha256": sha(a.out)}, "rules": a.rules.split(","),
               "authority": {"R1": R1_AUTH, "R2": R2_AUTH},
               "pairs": pairs, "edges": edges,
               "summary": {"same_day_interacting_pairs": len(pairs), "edges": len(edges),
                           "ordered_pairs": sum(1 for p in pairs if p["edges"])}}
        if a.report:
            jdump(rep, a.report)
        print(json.dumps(rep["summary"]))
        return 0
    if a.cmd == "permute":
        # the reference is a witness of the engine's configuration (docs/a3/mt-p23-cfg.md): a sealed
        # run's states are validated as the run, with this engine's digest
        ref = _G.open_states(a.states, a.events, engine=a3_engine_config.engine_config(a.engine), binary=a.engine)
        _G.ready()
        ref_cfg = ref.record
        events = ref.events()
        dates = [x.strip() for x in open(a.dates, encoding="utf-8") if x.strip()]
        res = {}
        for seed in a.seed or [1]:
            pd = run_engine(a.engine, a.base, permuted(events, seed), dates, os.path.join(tmp, f"s{seed}"))
            if ref_cfg is not None and {k: pd.record[k] for k in ("date_context", "line_evidence")} != \
                    {k: ref_cfg[k] for k in ("date_context", "line_evidence")}:
                a3_engine_config.refuse(a3_engine_config.WitnessRefused(
                    f"{pd.path}: a permuted run of another configuration than the reference"), "mt_p23_order")
            d = compare_states(ref, pd)
            res[seed] = {"differences": len(d), "first": d[:20]}
        out = {"version": "cik-a3-p23-order-permute/1", "events": a.events, "reference": a.states, "seeds": res}
        if a.out:
            jdump(out, a.out)
        print(json.dumps({k: v["differences"] for k, v in res.items()}))
        return 1 if any(v["differences"] for v in res.values()) else 0
    if a.cmd == "census":
        # runs of other valid configurations are compared, never runs the validator refuses; a run
        # is named by its directory or its states
        rr = [_G.open(os.path.dirname(os.path.realpath(s)) if os.path.basename(os.path.realpath(s)) ==
                      a3_engine_config.STATES else s) for s in (a.run, a.ref)]
        _G.ready()
        c = census(*rr)
        if a.out:
            jdump(c, a.out)
        print(json.dumps({k: len(v) for k, v in c.items()}))
        return 0
    ap.error("a command: edges, permute, census, or --self-test")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
