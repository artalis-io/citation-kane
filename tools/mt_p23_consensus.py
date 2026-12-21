#!/usr/bin/env python3
"""Experimental A3, Phase 2.3 (P4, ownership): consensus over every admissible interpretation of
an ownership dispute, base and payload, narrowed by the drafters' characterisations
(formal/lifecycle/Lifecycle.lean, "Narrowing by the drafters' characterisations": `narrow`,
`narrow_sound`, `narrow_conflict`, `narrow_determined_sound`, `narrow_variant_sound`,
`narrow_replay_sound`, `pfix_resolves`, `pfixTable`).

**Components.** A base dispute (the Phase 2.2 component: its words cut at line starts,
mt_p22_consensus.components) or a payload dispute: a chain of an applied REENACT/INSERT payload
(`--payloads`: parts whose "own" names the same top; the holder, with "from", holds the disputed
words in its text, or in its closing words when it has children). A payload is one line, so its
words are cut at **every word boundary**: an interpretation gives each word an owner, owners
never moving inwards (the leaf's continuation, then the closing words of the next unit out),
which is the widening of Lean `splitAt`; nothing about typography is assumed. A component with
more than BOUND (base, lines) or PAYLOAD_BOUND (payload, words) interpretations is refused.

**Replay.** Each interpretation is one engine run: a base component through the base split
(mt_p22_consensus.resolve), a payload component through the event's `payload_own` input (the
engine fixes the chain; Lean `pfixTable`). Every other dispute stays disputed.

**Characterisations.** A certain text operation with confirmed identity (mt_p22_consensus.
certain_text_ops: a verifier-applied record or a mode C ledger operation) whose target is a
possible owner of the component and, for a payload component, whose date is after the payload's,
states its target and scope (whole, closing or opening words, a sentence): its drafter's
characterisation of the text in force. Under each interpretation its verdict is `fits` (applied),
`refuted` (refused `occurrence` and, run again with all occurrences allowed, still refused: its
stated scope does not contain its words there at all) or `unknown` (held, refused for another
reason, uncertain input, or its words occur more than once).

**Narrowing** (`narrow`): the interpretations no characterisation refutes; when none survives,
the characterisations conflict with each other or with every interpretation, and the set is
kept whole (the uncertainty stays). Nothing here reads how many units an interpretation
determines; coverage never selects.

**Consensus.** A unit-date undetermined in the plain run is determined iff every surviving
interpretation determines it and all agree on its full-text group (state, determined,
existence, full text, wording, entry into force); its own-text group (own text, title) is agreed
separately, and never for a possible owner of the component while two or more interpretations
survive (its closing words are not in the state line). A unit-date determined in the plain run
must keep its value in every replay (a soundness violation fails the tool). Controls: the
consensus without narrowing (every value it determines must be the main one's, the gains of
narrowing are listed), and per component the verdicts, survivors and conflicts.

  tools/mt_p23_consensus.py --run DIR --engine AMEND_APPLY --dates FILE --out DIR [--jobs N]
      [--no-payload] [--no-base] [--only COMPONENT]...
  tools/mt_p23_consensus.py --self-test
"""
import argparse
import collections
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
import mt_p22_consensus as P22  # noqa: E402

BOUND = P22.BOUND
PAYLOAD_BOUND = 64  # replays per payload component: the compute budget, fixed before any run
FORBIDDEN = P22.FORBIDDEN + ("/p22/eval-final", "/p23/heldout", "/p23/eval")
G_FULL = ("state", "determined", "existence_determined", "text", "wording_determined", "in_force",
          "in_force_determined")
G_OWN = ("own_determined", "own_text", "title")
LIVE = ("in_force", "awaiting")


def kept(p, u):
    """a replay keeps what the plain run determined. `text` is the full text (own words, live
    descendants, closing words) only for a live unit; a dead unit's `text` is its own piece, a
    value only when its own text is determined: a repealed possible owner of disputed closing
    words prints its words without them (e.g. § 227 (3), § 80 (3) after their repeal), and
    reading that as a value is a comparison error, not a replay's"""
    if p["determined"]:
        if not u.get("determined") or u.get("state") != p["state"]:
            return False
        if (p["state"] in LIVE or p["own_determined"]) and u.get("text") != p["text"]:
            return False
    if p["own_determined"] and (u.get("own_text"), u.get("title"), u.get("own_determined")) != \
            (p["own_text"], p["title"], True):
        return False
    return True


def guard(path):
    p = os.path.realpath(path)
    for f in FORBIDDEN:
        if f in p:
            sys.exit(f"refused: {path} is evaluation truth ({f})")
    return p


def jl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


# ---- payload components ------------------------------------------------------------------------

def rel_prefix(p, c):
    """p is a proper prefix of c (relative addresses as the engine prints them)"""
    a, b = p.split(), c.split()
    return len(a) < len(b) and b[: len(a)] == a


def up(a):
    return P22.up(a)


def fmt_label(kind, lab):
    return {"section": "§ " + lab, "paragraph": "(" + lab + ")", "point": lab + ")",
            "subpoint": lab + ")", "numbered": lab + "."}.get(kind, lab)


def targets_of(e):
    ts = e.get("targets") if "targets" in e else [e.get("target")]
    return [t for t in ts or [] if isinstance(t, str)]


def tokens_of(words):
    """the words cut at every word boundary (white space stays with the word before)"""
    toks = re.findall(r"\s*\S+\s*", words)
    return toks if "".join(toks) == words else None


def segments(tokens, owners, it):
    """the payload_own segments of an interpretation: consecutive words of one owner"""
    out = []
    for o, idx in enumerate(owners):
        w = "".join(t for t, x in zip(tokens, it) if x == o)
        if w:
            out.append({"owner": idx, "words": w})
    return out


def payload_components(events, payloads, applied_any):
    """the disputed chains of every applied payload; refused ones recorded"""
    comps, refused = [], []
    for p in payloads:
        eid = p["id"]
        e = events.get(eid)
        if not e or eid not in applied_any or p.get("refusal"):
            continue
        units = p.get("units") or []
        tgts = targets_of(e)
        for k, u in enumerate(units):
            parts = u.get("parts") or []
            tops = collections.defaultdict(list)
            for i, pt in enumerate(parts):
                if pt.get("own"):
                    tops[pt["own"]["top"]].append(i)
            if not tops:
                continue
            lab = fmt_label(u.get("kind"), u.get("label") or "")
            if len(units) == 1 and len(tgts) == 1:
                tgt = tgts[0]
            elif u.get("kind") == "section":
                tgt = lab
            else:
                par = up(tgts[0]) if tgts else None
                tgt = (par + " " + lab) if par else (tgts[k] if k < len(tgts) else None)

            def absol(rel):
                return (tgt + " " + rel).strip() if rel else tgt
            for rtop, idx in tops.items():
                cid = f"{eid}|{k}|{rtop}"
                T = next((i for i, pt in enumerate(parts) if pt["rel"] == rtop), None)
                H = [i for i in idx if "from" in parts[i]["own"]]
                if tgt is None or T is None or len(H) != 1:
                    refused.append({"id": cid, "why": "no address, top or single holder"})
                    continue
                H = H[0]
                field = "close" if any(rel_prefix(parts[H]["rel"], pt["rel"]) for pt in parts) else "text"
                words = parts[H][field][parts[H]["own"]["from"]:]
                toks = tokens_of(words)
                # owners innermost first: the holder, then each member above it, outwards
                owners = sorted(idx, key=lambda i: -len(parts[i]["rel"].split()))
                if owners[0] != H or toks is None or not toks or any(
                        not rel_prefix(parts[b]["rel"], parts[a]["rel"]) for a, b in zip(owners, owners[1:])):
                    refused.append({"id": cid, "why": "not a chain"})
                    continue
                inter = P22.interpretations(len(toks), len(owners))
                comps.append({"id": cid, "origin": "payload", "event": eid, "unit": k, "top_part": T,
                              "effective": e.get("effective"), "instrument": e.get("instrument"),
                              "owners": [absol(parts[i]["rel"]) for i in owners], "owner_parts": owners,
                              "chain": [absol(parts[i]["rel"]) for i in owners], "words": words,
                              "tokens": toks, "n_interpretations": len(inter),
                              "interpretations": inter if len(inter) <= PAYLOAD_BOUND else None})
    return comps, refused


def base_components(base):
    out = []
    for c in P22.components(base):
        c = dict(c, origin="base", effective=None)
        out.append(c)
    return out


# ---- replays -----------------------------------------------------------------------------------

def variant(base, events_list, comp, it, probe=None):
    """(base, events) of one interpretation; `probe`: an operation run with all occurrences"""
    b = base
    evs = events_list
    if comp["origin"] == "base":
        b = P22.resolve(base, [(comp, it)])
    if comp["origin"] == "payload" or probe:
        evs = []
        for e in events_list:
            if comp["origin"] == "payload" and e["id"] == comp["event"]:
                e = dict(e, payload_own=[{"unit": comp["unit"], "top": comp["top_part"],
                                          "segments": segments(comp["tokens"], comp["owner_parts"], it)}])
            if probe and e["id"] == probe:
                e = dict(e, all_occurrences=True)
            evs.append(e)
    return b, evs


def run_engine(engine, base, events_list, dates_file, plain, tmp):
    """one run, kept as its difference from the plain run: ({date: {address: line}}, applied by
    date, refusal codes by event over all dates)"""
    d = tempfile.mkdtemp(prefix="cik-p23o-", dir=tmp)
    try:
        bp, ep = os.path.join(d, "base.json"), os.path.join(d, "events.jsonl")
        with open(bp, "w", encoding="utf-8") as f:
            json.dump(base, f, ensure_ascii=False)
        with open(ep, "w", encoding="utf-8") as f:
            for e in events_list:
                f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
        r = subprocess.run([engine, "--base", bp, "--events", ep, "--out", os.path.join(d, "s"),
                            "--dates", dates_file], capture_output=True)
        if r.returncode:
            raise RuntimeError(r.stderr.decode("utf-8", "replace")[-2000:])
        diff, refused, applied = {}, collections.defaultdict(set), {}
        for dt in plain:
            P = plain[dt]
            dd = {}
            for u in jl(os.path.join(d, "s", dt + ".jsonl")):
                q = P.get(u["address"])
                if q is None or P22.value(q) != P22.value(u):
                    dd[u["address"]] = u
                for b in u["blockers"]:
                    if b["code"] == "refused":
                        refused[b["event"]].add(b["refusal"])
            diff[dt] = dd
            with open(os.path.join(d, "s", dt + ".applied.json"), encoding="utf-8") as f:
                applied[dt] = json.load(f)
        return {"diff": diff, "refused": {k: sorted(v) for k, v in refused.items()}, "applied": applied,
                "applied_any": sorted(set().union(*map(set, applied.values())))}
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---- characterisations, narrowing, consensus (Lean `narrow`, `consensus`) ------------------------

def survives(verdict):
    """Lean `survives`: an interpretation survives unless refuted"""
    return verdict != "refuted"


def narrow(S, verdicts):
    """Lean `narrow`: S is a list of interpretation indices; verdicts maps a characterisation to
    {index: 'fits' | 'refuted' | 'unknown'}. Returns (survivors, conflict)."""
    keep = [i for i in S if all(survives(v.get(i, "unknown")) for v in verdicts.values())]
    if not keep:
        return list(S), bool(verdicts)
    return keep, False


def agree(vals):
    return P22.agree(vals)


def group(line, keys):
    return tuple(json.dumps(line.get(k), ensure_ascii=False, sort_keys=True) for k in keys)


def decide_unit(u, lines, chain_member, n_surv):
    """the consensus line for one unit-date (None when nothing is gained): the full-text group
    when every survivor determines it and all agree; the own-text group likewise, but never for
    a possible owner of the component while several interpretations survive"""
    full = own = False
    if not u["determined"] and all(x["determined"] for x in lines) and agree([group(x, G_FULL) for x in lines]):
        full = True
    if not u["own_determined"] and (n_surv == 1 or not chain_member) and \
            all(x["own_determined"] for x in lines) and agree([group(x, G_OWN) for x in lines]):
        own = True
    if not (full or own):
        return None
    allk = full or u["determined"]
    allo = own or u["own_determined"]
    if allk and allo and agree([group(x, G_FULL + G_OWN) for x in lines]):
        return dict(lines[0])
    out = dict(u)
    if full:
        for k in G_FULL + ("partly", "uncertain_descendants"):
            if k in lines[0]:
                out[k] = lines[0][k]
        out["blockers"] = [b for b in u["blockers"] if b["code"] == "ownership"]
    if own:
        for k in G_OWN:
            out[k] = lines[0][k]
    return out


def verdict_of(op, run, probe_run):
    if op in run["applied_any"]:
        return "fits"
    if "occurrence" in run["refused"].get(op, []):
        if probe_run is not None and "occurrence" in probe_run["refused"].get(op, []) and \
                op not in probe_run["applied_any"]:
            return "refuted"
    return "unknown"


# ---- self-test ---------------------------------------------------------------------------------

def _checks():
    ok = True
    # word-boundary interpretations of a two-owner payload chain: every cut, monotone
    toks = tokens_of("vagy három esetén.")
    inter = P22.interpretations(len(toks), 2)
    ok &= toks == ["vagy ", "három ", "esetén."] and len(inter) == 4
    ok &= segments(toks, [3, 0], (0, 0, 1)) == [{"owner": 3, "words": "vagy három "},
                                                 {"owner": 0, "words": "esetén."}]
    ok &= segments(toks, [3, 0], (1, 1, 1)) == [{"owner": 0, "words": "vagy három esetén."}]
    # narrowing: refuted removed, unknown kept, a conflict keeps the whole set
    ok &= narrow([0, 1, 2], {"a": {0: "refuted", 1: "fits", 2: "unknown"}}) == ([1, 2], False)
    ok &= narrow([0, 1], {"a": {0: "refuted", 1: "fits"}, "b": {0: "fits", 1: "refuted"}}) == ([0, 1], True)
    ok &= narrow([0, 1], {}) == ([0, 1], False)
    ok &= narrow([0, 1], {"a": {0: "unknown", 1: "fits"}}) == ([0, 1], False)
    # consensus by groups: the full text of a possible owner agreed, its own text not
    base = {"determined": False, "own_determined": False, "state": "in_force", "text": None,
            "own_text": "x", "title": None, "blockers": [{"code": "ownership"}, {"code": "uncertain_input"}]}
    l1 = dict(base, determined=True, own_determined=True, text="T", own_text="a")
    l2 = dict(base, determined=True, own_determined=True, text="T", own_text="b")
    d = decide_unit(base, [l1, l2], True, 2)
    ok &= d is not None and d["determined"] and d["text"] == "T" and not d["own_determined"] and \
        d["blockers"] == [{"code": "ownership"}]
    ok &= decide_unit(base, [l1, dict(l2, text="U")], True, 2) is None
    ok &= decide_unit(base, [l1, l2], True, 1)["own_determined"] is False  # own texts differ
    ok &= decide_unit(base, [l1, dict(l1)], True, 2)["own_determined"] is False  # chain member
    ok &= decide_unit(base, [l1, dict(l1)], False, 2) == l1
    # verdicts: refuted only when the probe confirms no occurrence at all
    r_ref = {"applied_any": [], "refused": {"op": ["occurrence"]}}
    r_fit = {"applied_any": ["op"], "refused": {}}
    ok &= verdict_of("op", r_ref, r_ref) == "refuted" and verdict_of("op", r_ref, r_fit) == "unknown"
    ok &= verdict_of("op", r_ref, None) == "unknown" and verdict_of("op", r_fit, None) == "fits"
    ok &= verdict_of("op", {"applied_any": [], "refused": {"op": ["uncertain_input"]}}, r_ref) == "unknown"
    # kept (regression, own-A 2026-12-21): a repealed possible owner whose own text is
    # undetermined prints its own piece as `text`; a replay that gives it the closing words
    # keeps every value; a live determined unit's full text must be kept
    dead = {"determined": True, "own_determined": False, "state": "repealed", "text": "(3) A ",
            "own_text": None, "title": None}
    ok &= kept(dead, dict(dead, own_determined=True, text="(3) A zaro", own_text="(3) A zaro"))
    ok &= not kept(dead, dict(dead, state="in_force"))
    live = dict(dead, state="in_force", text="(3) A b) x zaro")
    ok &= not kept(live, dict(live, text="(3) A b) x"))
    ok &= not kept(dict(dead, own_determined=True, own_text="(3) A "), dict(dead, own_determined=True, own_text="(3) A z", text="(3) A z"))
    return bool(ok)


def main_self_test():
    g = globals()
    ok = _checks()
    keep = {k: g[k] for k in ("survives", "narrow", "agree", "decide_unit", "tokens_of", "verdict_of", "kept")}

    def greedy(S, verdicts):
        cur = list(S)
        for v in verdicts.values():
            nxt = [i for i in cur if v.get(i) != "refuted"]
            cur = nxt or cur
        return cur, False

    def own_chain(u, lines, chain_member, n_surv):
        return keep["decide_unit"](u, lines, False, n_surv)
    mutants = {
        "unknown-as-refuted": ("survives", lambda v: v == "fits"),
        "conflict-resolved-by-order": ("narrow", greedy),
        "conflict-as-refusal": ("narrow", lambda S, v: ([i for i in S if all(x.get(i) != "refuted" for x in v.values())], False)),
        "first-interpretation": ("agree", lambda vs: vs[0] if vs else None),
        "own-text-of-a-possible-owner": ("decide_unit", own_chain),
        "whole-span-only": ("tokens_of", lambda w: [w] if w else None),
        "kept-reads-dead-own-piece": ("kept", lambda p, u: P22.kept(p, u)),
        "kept-ignores-live-text": ("kept", lambda p, u: not p["determined"] or (u.get("determined") and u.get("state") == p["state"])),
        "refuted-without-probe": ("verdict_of", lambda op, r, p: "fits" if op in r["applied_any"] else
                                  ("refuted" if "occurrence" in r["refused"].get(op, []) else "unknown")),
    }
    rejected = 0
    for name, (k, f) in mutants.items():
        g[k] = f
        try:
            survived = _checks()
        except Exception:
            survived = False
        g.update(keep)
        if survived:
            print(f"p23 consensus self-test: mutant survived: {name}", file=sys.stderr)
        else:
            rejected += 1
    ok = ok and rejected == len(mutants)
    print(f"p23 consensus self-test: {'passed' if ok else 'FAILED'}; {rejected}/{len(mutants)} mutants rejected")
    return 0 if ok else 1


# ---- main --------------------------------------------------------------------------------------

def main():
    if "--self-test" in sys.argv:
        sys.exit(main_self_test())
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="the plain run: base.json, events.jsonl, payloads.jsonl, states/")
    ap.add_argument("--engine", required=True)
    ap.add_argument("--dates", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--no-payload", action="store_true")
    ap.add_argument("--no-base", action="store_true")
    ap.add_argument("--only", action="append", default=[], help="only these component ids (a control)")
    ap.add_argument("--tmp", default=None)
    a = ap.parse_args()
    for p in (a.run, a.engine, a.dates, a.out):
        guard(p)
    tmp = a.tmp or tempfile.mkdtemp(prefix="cik-p23own-")
    os.makedirs(tmp, exist_ok=True)
    with open(os.path.join(a.run, "base.json"), encoding="utf-8") as f:
        base = json.load(f)
    evp = os.path.join(a.run, "events.jsonl")
    events_list = jl(evp)
    events = {e["id"]: e for e in events_list}
    with open(a.dates, encoding="utf-8") as f:
        dates = [x.strip() for x in f if x.strip()]
    plain = {d: {u["address"]: u for u in jl(os.path.join(a.run, "states", d + ".jsonl"))} for d in dates}
    applied_plain = {}
    for d in dates:
        with open(os.path.join(a.run, "states", d + ".applied.json"), encoding="utf-8") as f:
            applied_plain[d] = json.load(f)
    applied_any = set().union(*map(set, applied_plain.values()))
    payloads = jl(os.path.join(a.run, "payloads.jsonl"))
    comps = [] if a.no_base else base_components(base)
    pcomps, prefused = ([], []) if a.no_payload else payload_components(events, payloads, applied_any)
    comps += pcomps
    if a.only:
        comps = [c for c in comps if c["id"] in a.only]
    ex = cf.ThreadPoolExecutor(a.jobs)
    jobs = {}
    for c in comps:
        for it in c["interpretations"] or []:
            b, evs = variant(base, events_list, c, it)
            jobs[(c["id"], it)] = ex.submit(run_engine, a.engine, b, evs, a.dates, plain, tmp)
    runs = {k: f.result() for k, f in jobs.items()}
    report = {"version": "cik-a3-p23-consensus/1", "run": a.run, "bound": BOUND, "payload_bound": PAYLOAD_BOUND,
              "inputs": {"base": P22.sha(os.path.join(a.run, "base.json")), "events": P22.sha(evp),
                         "payloads": P22.sha(os.path.join(a.run, "payloads.jsonl")), "engine": P22.sha(a.engine)},
              "payload_refused": prefused, "components": [], "violations": [], "determined": [],
              "replays": len(runs)}
    # soundness: a unit-date determined in the plain run keeps its value in every replay
    for (cid, it), R in runs.items():
        for d in dates:
            for ad, u in R["diff"][d].items():
                if ad in plain[d] and not kept(plain[d][ad], u):
                    report["violations"].append({"component": cid, "interpretation": list(it), "date": d, "unit": ad})
    # characterisations and their verdicts; probes for occurrence refusals
    chars = {}
    probes = {}
    for c in comps:
        if c["interpretations"] is None:
            continue
        cands = set(c["owners"])
        ops = []
        for e in P22.certain_text_ops(events, cands):
            if c["origin"] == "payload" and not (e["effective"] > (c["effective"] or "")):
                continue
            ops.append(e["id"])
        chars[c["id"]] = ops
        for op in ops:
            for it in c["interpretations"]:
                if "occurrence" in runs[(c["id"], it)]["refused"].get(op, []):
                    b, evs = variant(base, events_list, c, it, probe=op)
                    probes[(c["id"], it, op)] = ex.submit(run_engine, a.engine, b, evs, a.dates, plain, tmp)
    probes = {k: f.result() for k, f in probes.items()}
    report["probes"] = len(probes)
    survivors = {}
    for c in comps:
        rec = {k: c.get(k) for k in ("id", "origin", "owners", "n_interpretations", "effective", "instrument")}
        if c["interpretations"] is None:
            rec["result"] = "refused: bound"
            report["components"].append(rec)
            continue
        I = c["interpretations"]
        verdicts = {}
        for op in chars[c["id"]]:
            verdicts[op] = {i: verdict_of(op, runs[(c["id"], it)], probes.get((c["id"], it, op)))
                            for i, it in enumerate(I)}
        S0 = list(range(len(I)))
        S, conflict = narrow(S0, verdicts)
        survivors[c["id"]] = (S0, S)
        rec.update({"characterisations": [{"event": op, "instrument": events[op].get("instrument"),
                                           "carrier": (events[op].get("provenance") or {}).get("carrier")
                                           or (events[op].get("provenance") or {}).get("ledger"),
                                           "scope": (events[op].get("scope") or {}).get("kind"),
                                           "old": events[op].get("old"),
                                           "verdicts": collections.Counter(verdicts[op].values())}
                                          for op in chars[c["id"]]],
                    "survivors": len(S), "conflict": conflict,
                    "survivor_interpretations": [list(I[i]) for i in S][:8]})
        report["components"].append(rec)

    def decide(narrowed):
        decided = {}
        for c in comps:
            if c["id"] not in survivors:
                continue
            S0, S = survivors[c["id"]]
            S = S if narrowed else S0
            R = [runs[(c["id"], c["interpretations"][i])] for i in S]
            chain = set(c["chain"])
            for d in dates:
                cand = set()
                for r in R:
                    cand |= set(r["diff"][d])
                for ad in sorted(cand):
                    u = plain[d].get(ad)
                    if u is None or (u["determined"] and u["own_determined"]):
                        continue
                    lines = [r["diff"][d].get(ad, u) for r in R]
                    line = decide_unit(u, lines, ad in chain, len(S))
                    if line is None:
                        continue
                    key = (d, ad)
                    if key in decided:
                        prev = decided[key][0]
                        if group(prev, G_FULL) != group(line, G_FULL) and prev["determined"] and line["determined"]:
                            report["violations"].append({"component": c["id"], "date": d, "unit": ad,
                                                         "why": "two components disagree"})
                        continue
                    decided[key] = (line, {"components": [c["id"]], "survivors": len(S),
                                           "interpretations": len(c["interpretations"]),
                                           "narrowed": len(S) < len(S0)})
        return decided

    decided = decide(True)
    control = decide(False)
    extra = [k for k in control if k not in decided or P22.value(control[k][0]) != P22.value(decided[k][0])]
    report["controls"] = {"without_narrowing": {"unit_dates": len(control),
                                                "gained_by_narrowing": sorted([list(k) for k in decided if k not in control]),
                                                "violations": [list(k) for k in extra]}}
    if extra:
        report["violations"].append({"control": "without_narrowing", "unit_dates": [list(k) for k in extra[:20]]})
    os.makedirs(os.path.join(a.out, "states"), exist_ok=True)
    for d in dates:
        with open(os.path.join(a.out, "states", d + ".jsonl"), "w", encoding="utf-8") as f:
            for ad, u in plain[d].items():
                if (d, ad) in decided:
                    line, r = decided[(d, ad)]
                    u = dict(line, consensus=r)
                    report["determined"].append({"date": d, "unit": ad, "state": line["state"],
                                                 "determined": line["determined"],
                                                 "own_determined": line["own_determined"], **r})
                f.write(json.dumps(u, ensure_ascii=False, separators=(",", ":")) + "\n")
        # provenance: the events applied at this date in every surviving replay of a component
        # that determined a unit-date here, after the plain run's
        A = list(applied_plain[d])
        seen = set(A)
        for cid in sorted({r["components"][0] for (dd, _), (_, r) in decided.items() if dd == d}):
            c = next(x for x in comps if x["id"] == cid)
            Rs = [runs[(cid, c["interpretations"][i])]["applied"][d] for i in survivors[cid][1]]
            common = set(Rs[0]).intersection(*map(set, Rs[1:]))
            add = [e for e in Rs[0] if e in common and e not in seen]
            A += add
            seen |= set(add)
            if add:
                report.setdefault("applied_by_consensus", {}).setdefault(d, []).extend(add)
        with open(os.path.join(a.out, "states", d + ".applied.json"), "w", encoding="utf-8") as f:
            json.dump(A, f)
        src = os.path.join(a.run, "states", d + ".changes.jsonl")
        if os.path.exists(src):
            shutil.copy(src, os.path.join(a.out, "states", d + ".changes.jsonl"))
    for x in ("base.json", "events.jsonl", "payloads.jsonl"):
        if os.path.exists(os.path.join(a.run, x)):
            shutil.copy(os.path.join(a.run, x), os.path.join(a.out, x))
    with open(os.path.join(a.out, "consensus.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=1, ensure_ascii=False, default=dict)
    print(json.dumps({"components": len(comps), "replays": len(runs), "probes": len(probes),
                      "determined_unit_dates": len(report["determined"]),
                      "gained_by_narrowing": len(report["controls"]["without_narrowing"]["gained_by_narrowing"]),
                      "violations": len(report["violations"])}), file=sys.stderr)
    if a.tmp is None:
        shutil.rmtree(tmp, ignore_errors=True)
    if report["violations"]:
        sys.exit("p23 consensus: soundness violations (see consensus.json)")


if __name__ == "__main__":
    main()
