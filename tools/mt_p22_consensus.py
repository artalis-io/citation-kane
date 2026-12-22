#!/usr/bin/env python3
"""Experimental A3, Phase 2.2 workstream 4, stage 2: ownership consensus over bounded local
interpretations, by replay (formal/lifecycle/Lifecycle.lean, "Consensus over bounded local
interpretations": `consensus`, `consensus_replay_sound`, `fixAt_resolves`, `widen_*`,
`own_text_local`).

**Components.** Each disputed list end of the base split (`fragments`, owner null): its chain of
possible owners, innermost first, and its words cut into their lines. An *interpretation* gives
each line an owner so that the owners never move inwards along the lines (the leaf's
continuation first, then the closing words of the next unit out, and so on): the two whole-span
owners of the engine's dispute, plus every boundary inside the words (the widening; the set only
grows). A component with more than BOUND interpretations is refused (no consensus).

**Replay.** For each component and interpretation the engine is run on the base with that
component fixed (its words placed with their owners, its chain's `own` cleared) and every other
dispute kept: each run is sound for every resolution of the remaining disputes
(`ownership_sound`). Unit-dates that depend on several components (their traced roots are only
base disputes, of at most BOUND joint interpretations) are replayed jointly.

**Constraints** (each recorded with its evidence; each can be switched off for the soundness
control):
- `typography`: only for an issue the calibration (tools/mt_p22_typography.py) declares
  admissible; a line's class from PDF coordinates fixes which side of the boundary it lies on.
- `instruction`: a certain text operation (identity confirmed by the verifier, or a mode C
  ledger operation) on a candidate that applies in some interpretation and is refused for its
  words (`occurrence`, `scope`) in another rules the latter out: the instrument presupposes the
  words in that unit.
- `cross_version`: a later version of the same list end with the same words and an established
  owner, whose owner no admissible interpretation gives: a contradiction, so a refusal. Never
  used to choose.

**Consensus.** A unit-date undetermined in the plain run becomes determined iff the admissible
set is non-empty and every admissible run determines it with the same value (state, full and own
text, title, existence). An empty admissible set is a typed refusal (recorded). A unit-date
determined in the plain run must have the same value in every run (checked: a soundness
violation fails the tool).

  tools/mt_p22_consensus.py --run DIR --engine AMEND_APPLY --dates FILE --out DIR
      [--calibration FILE --mk MK --index INDEX] [--without CONSTRAINT]... [--jobs N]
  tools/mt_p22_consensus.py --self-test

**Configuration** (A3 Phase 2.3, docs/a3/mt-p23-cfg.md): the plain run is a witness. Its states'
configuration record must be valid (line evidence only with the date context), of its events, and
equal to the replaying engine's; every replay's record must equal it. Otherwise the tool refuses
before replaying (exit 3: lines without the date context; exit 4: missing or mismatched record).
The output states carry the plain run's record.
"""
import argparse
import collections
import concurrent.futures as cf
import hashlib
import itertools
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
import a3_engine_config  # noqa: E402  (the configuration witness check, docs/a3/mt-p23-cfg.md)

BOUND = 16
FORBIDDEN = ("/phase2/readers", "/phase2/score", "/p21/eval", "/eval-dev")
# the value agreed on: every registered field and, with per-section commencement (A3 Phase 2.2
# integration), the wording and entry-into-force dimensions (consensus_replay_dims_sound); a
# field a run does not print is None in every run
KEYS = ("state", "determined", "own_determined", "existence_determined", "text", "own_text", "title",
        "wording_determined", "in_force", "in_force_determined")
TEXT_OPS = ("REPLACE_TEXT", "REPEAL_TEXT", "ANNUL_TEXT")
WORD_REFUSALS = ("occurrence", "scope")
CONSTRAINTS = ("typography", "instruction", "cross_version")


def guard(path):
    p = os.path.realpath(path)
    for f in FORBIDDEN:
        if f in p:
            sys.exit(f"refused: {path} is evaluation truth ({f})")
    return p


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def up(a):
    m = re.match(r"(.*\S)\s+(?:\(\d+[a-z]?\)|[a-z]{1,3}\)|\d+[a-z]?\.)$", a)
    return m.group(1) if m and a.startswith("§") else None


def lines_of(words):
    """the words cut into lines; blank lines stay with the line before"""
    out = []
    for ln in re.findall(r"[^\n]*\n|[^\n]+$", words):
        if out and not ln.strip():
            out[-1] += ln
        else:
            out.append(ln)
    return out


def interpretations(k, m):
    """monotone maps of k lines to m owners (0 = innermost): tuples of owner indices"""
    out = []
    for cuts in itertools.combinations_with_replacement(range(k + 1), m - 1):
        own = []
        prev = 0
        for i, c in enumerate(list(cuts) + [k]):
            own += [i] * (c - prev)
            prev = c
        out.append(tuple(own))
    return out


def components(base):
    """the disputed list ends of a base split"""
    units = {u["address"]: u for u in base["units"]}
    comps = []
    for f in base["fragments"]:
        if f["owner"] is not None:
            continue
        chain = [f["leaf"]]
        while chain[-1] != f["top"] and up(chain[-1]):
            chain.append(up(chain[-1]))
        if chain[-1] != f["top"]:
            continue
        owners = chain if f["evidence"] == "undecided" else chain[1:]
        holder = f["leaf"] if f["evidence"] == "undecided" else chain[1]
        field = "text" if f["evidence"] == "undecided" else "close"
        if not units[holder][field].endswith(f["words"]):
            continue
        lines = lines_of(f["words"])
        inter = interpretations(len(lines), len(owners))
        comps.append({"id": f"{f['top']}|{f['leaf']}", "top": f["top"], "leaf": f["leaf"], "owners": owners,
                      "chain": chain, "holder": holder, "field": field, "words": f["words"],
                      "lines": lines, "span": f["span"], "evidence": f["evidence"],
                      "interpretations": inter if len(inter) <= BOUND else None,
                      "n_interpretations": len(inter)})
    return comps


def resolve(base, comp_interps):
    """a copy of the base with each (component, interpretation) fixed"""
    b = json.loads(json.dumps(base))
    units = {u["address"]: u for u in b["units"]}
    for c, it in comp_interps:
        h = units[c["holder"]]
        h[c["field"]] = h[c["field"]][: len(h[c["field"]]) - len(c["words"])]
        parts = collections.defaultdict(str)
        for ln, o in zip(c["lines"], it):
            parts[c["owners"][o]] += ln
        for o in c["owners"]:
            if not parts[o]:
                continue
            u = units[o]
            if o == c["leaf"]:
                u["text"] += parts[o]
            else:
                u["close"] = parts[o] + u["close"]
        for a in c["chain"]:
            if units[a].get("own") and units[a]["own"].get("top") == c["top"]:
                units[a]["own"] = None
                units[a]["possible_close"] = False
    return b


def kept(p, u):
    """a run keeps what the plain run determined: its full text and state when determined, its
    own text when own-determined"""
    if p["determined"] and (u.get("state"), u.get("text"), u.get("determined")) != (p["state"], p["text"], True):
        return False
    if p["own_determined"] and (u.get("own_text"), u.get("title"), u.get("own_determined")) != (p["own_text"], p["title"], True):
        return False
    return True


def value(line):
    return tuple(json.dumps(line.get(k), ensure_ascii=False, sort_keys=True) for k in KEYS)


def run_engine(engine, base, events, dates, plain, cfg=None):
    """an engine run on a base, kept as its difference from the plain run: ({date: {address:
    line}} for the lines whose value differs, the applied events at the last date, event ->
    refusal codes at the last date, the applied events by date)"""
    d = tempfile.mkdtemp(prefix="cik-p22c-")
    try:
        bp = os.path.join(d, "base.json")
        json.dump(base, open(bp, "w"), ensure_ascii=False)
        r = subprocess.run([engine, "--base", bp, "--events", events, "--out", os.path.join(d, "s"),
                            "--dates", dates], capture_output=True)
        if r.returncode:
            raise RuntimeError(r.stderr.decode("utf-8", "replace"))
        if cfg is not None:  # each replay is configured as the witness was
            a3_engine_config.check_witness(os.path.join(d, "s"), expect={
                k: cfg[k] for k in ("date_context", "line_evidence")})
        diff, last = {}, None
        for x in sorted(os.listdir(os.path.join(d, "s"))):
            if x.endswith(".jsonl") and not x.endswith(".changes.jsonl"):
                dt = x[:-6]
                P = plain[dt]
                dd = {}
                for u in map(json.loads, open(os.path.join(d, "s", x), encoding="utf-8")):
                    q = P.get(u["address"])
                    if q is None or value(q) != value(u):
                        dd[u["address"]] = u
                    if dt == max(plain):
                        last = last if last is not None else collections.defaultdict(set)
                        for b in u["blockers"]:
                            if b["code"] == "refused":
                                last[b["event"]].add(b["refusal"])
                diff[dt] = dd
        by_date = {dt: json.load(open(os.path.join(d, "s", dt + ".applied.json"))) for dt in plain}
        return diff, set(by_date[max(plain)]), dict(last or {}), by_date
    finally:
        shutil.rmtree(d)


def certain_text_ops(events, cands):
    """certain, dated text operations with words on a candidate (identity confirmed: an applied
    record of the verifier, or a mode C ledger operation)"""
    out = []
    for e in events.values():
        if e.get("op") not in TEXT_OPS or not e.get("certain") or not e.get("effective") or not e.get("old"):
            continue
        ts = e.get("targets") if "targets" in e else [e.get("target")]
        if not any(isinstance(t, str) and t in cands for t in ts or []):
            continue
        pv = e.get("provenance") or {}
        if not (pv.get("ledger") or pv.get("level") in ("identity_verified", "qualified_for_application")):
            continue
        out.append(e)
    return out


def admissible(comp, runs, events, typo, without):
    """the admissible interpretations of one component, and the evidence"""
    S = list(range(len(comp["interpretations"])))
    ev = []
    if "instruction" not in without:
        ops = certain_text_ops(events, set(comp["owners"]))
        for e in ops:
            ok = [i for i in S if e["id"] in runs[i][1]]
            bad = [i for i in S if runs[i][2].get(e["id"], set()) & set(WORD_REFUSALS)]
            if ok and bad:
                S = [i for i in S if i not in bad]
                ev.append({"constraint": "instruction", "event": e["id"], "instrument": e.get("instrument"),
                           "instruction": e.get("instruction"), "old": e.get("old"),
                           "applies_in": [list(comp["interpretations"][i]) for i in ok],
                           "refused_in": [list(comp["interpretations"][i]) for i in bad]})
    if "typography" not in without and typo is not None:
        t = typo(comp)
        if t is not None:
            keep = [i for i in S if all(c is None or (c == "leaf") == (o == 0)
                                        for c, o in zip(t["classes"], comp["interpretations"][i]))]
            ev.append(dict(t, constraint="typography", kept=[list(comp["interpretations"][i]) for i in keep]))
            S = keep
    return S, ev


def _checks():
    """the rules on small cases; True when every one holds"""
    base = {"units": [
        {"address": "§ 1 (2)", "text": "(2) A\n", "close": "", "own": {"top": "§ 1 (2)", "n": 2}},
        {"address": "§ 1 (2) a)", "text": "a) b,\n", "close": "", "own": None},
        {"address": "§ 1 (2) b)", "text": "b) c\nd e\nf g.\n", "close": "", "own": {"top": "§ 1 (2)", "n": 2}}],
        "fragments": [{"leaf": "§ 1 (2) b)", "top": "§ 1 (2)", "owner": None, "n": 2, "evidence": "undecided",
                       "span": [0, 0], "words": "d e\nf g.\n"}]}
    comps = components(base)
    ok = len(comps) == 1 and sorted(comps[0]["interpretations"] or []) == [(0, 0), (0, 1), (1, 1)]
    if ok:
        b = resolve(base, [(comps[0], (0, 1))])
        U = {u["address"]: u for u in b["units"]}
        ok = U["§ 1 (2) b)"]["text"] == "b) c\nd e\n" and U["§ 1 (2)"]["close"] == "f g.\n" and \
            U["§ 1 (2)"]["own"] is None and U["§ 1 (2) b)"]["own"] is None
    ok = ok and len(interpretations(3, 3)) == 10 and len(interpretations(15, 2)) == 16
    long = {"units": [
        {"address": "§ 1 (2)", "text": "(2) A\n", "close": "", "own": {"top": "§ 1 (2)", "n": 2}},
        {"address": "§ 1 (2) a)", "text": "a) x\n" + "y\n" * 16, "close": "", "own": {"top": "§ 1 (2)", "n": 2}}],
        "fragments": [{"leaf": "§ 1 (2) a)", "top": "§ 1 (2)", "owner": None, "n": 2, "evidence": "undecided",
                       "span": [0, 0], "words": "y\n" * 16}]}
    ok = ok and components(long)[0]["interpretations"] is None
    ok = ok and agree([("x",), ("x",)]) == ("x",) and agree([("x",), ("y",)]) is None and agree([]) is None
    return ok


def main_self_test():
    """the rules, and planted mutants of them that must be rejected"""
    g = globals()
    ok = _checks()
    keep = {k: g[k] for k in ("agree", "interpretations", "BOUND")}
    mutants = {
        "first-interpretation": ("agree", lambda vs: vs[0] if vs else None),
        "empty-is-agreement": ("agree", lambda vs: None if len(set(vs)) > 1 else (vs[0] if vs else ("x",))),
        "no-boundary-widening": ("interpretations", lambda k, m: [tuple([i] * k) for i in range(m)]),
        "bound-ignored": ("BOUND", 10 ** 9),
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
            print(f"consensus self-test: mutant survived: {name}", file=sys.stderr)
        else:
            rejected += 1
    ok = ok and rejected == len(mutants)
    print(f"consensus self-test: {'passed' if ok else 'FAILED'}; {rejected}/{len(mutants)} mutants rejected")
    return 0 if ok else 1


def agree(vals):
    """the consensus of a list of values (Lifecycle.lean `consensus`)"""
    if not vals:
        return None
    return vals[0] if all(v == vals[0] for v in vals[1:]) else None


def main():
    if "--self-test" in sys.argv:
        sys.exit(main_self_test())
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, help="the plain run: base.json, events.jsonl, states/")
    ap.add_argument("--engine", required=True)
    ap.add_argument("--dates", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--calibration")
    ap.add_argument("--mk")
    ap.add_argument("--index")
    ap.add_argument("--without", action="append", default=[], choices=CONSTRAINTS)
    ap.add_argument("--jobs", type=int, default=4)
    a = ap.parse_args()
    for p in (a.run, a.engine, a.dates, a.out):
        guard(p)
    base = json.load(open(os.path.join(a.run, "base.json")))
    evp = os.path.join(a.run, "events.jsonl")
    try:
        cfg = a3_engine_config.check_witness(os.path.join(a.run, "states"), events=evp,
                                             engine=a3_engine_config.engine_config(a.engine))
    except (a3_engine_config.ConfigRefused, a3_engine_config.WitnessRefused) as e:
        a3_engine_config.refuse(e, "mt_p22_consensus")
    events = {e["id"]: e for e in map(json.loads, open(evp, encoding="utf-8"))}
    dates = [x.strip() for x in open(a.dates) if x.strip()]
    plain = {d: {u["address"]: u for u in map(json.loads, open(os.path.join(a.run, "states", d + ".jsonl"), encoding="utf-8"))}
             for d in dates}
    comps = components(base)
    typo = None
    if a.calibration:
        typo = typography_rule(json.load(open(a.calibration)), a.mk, a.index, base)
    ex = cf.ThreadPoolExecutor(a.jobs)
    jobs = {}
    for c in comps:
        if c["interpretations"] is None:
            continue
        for it in c["interpretations"]:
            jobs[(c["id"], it)] = ex.submit(run_engine, a.engine, resolve(base, [(c, it)]), evp, a.dates, plain,
                                            cfg)
    try:
        runs = {k: f.result() for k, f in jobs.items()}
    except (a3_engine_config.ConfigRefused, a3_engine_config.WitnessRefused) as e:
        a3_engine_config.refuse(e, "mt_p22_consensus")
    report = {"version": "cik-a3-p22-consensus/1", "run": a.run, "without": a.without, "bound": BOUND,
              "inputs": {"base": sha(os.path.join(a.run, "base.json")), "events": sha(evp),
                         "engine": sha(a.engine)}, "components": [], "violations": [], "determined": []}
    # soundness: a unit-date determined in the plain run keeps its value in every run
    for c in comps:
        if c["interpretations"] is None:
            continue
        for it in c["interpretations"]:
            for d in dates:
                for ad, u in runs[(c["id"], it)][0][d].items():
                    if ad in plain[d] and not kept(plain[d][ad], u):
                        report["violations"].append({"component": c["id"], "interpretation": list(it), "date": d, "unit": ad})

    chosen = {}  # component id -> admissible indices (the main consensus)

    def decide(without, recs=None):
        """(date, address) -> (line, record) for the consensus with these constraints off"""
        decided = {}
        for c in comps:
            rec = {k: c[k] for k in ("id", "top", "leaf", "owners", "n_interpretations", "evidence")}
            rec["lines"] = len(c["lines"])
            if c["interpretations"] is None:
                rec["result"] = "refused: bound"
                if recs is not None:
                    recs.append(rec)
                continue
            R = [runs[(c["id"], it)] for it in c["interpretations"]]
            S, evid = admissible(c, R, events, typo, without)
            rec.update({"admissible": [list(c["interpretations"][i]) for i in S], "evidence": evid})
            if recs is not None:
                chosen[c["id"]] = S
            if not S:
                rec["result"] = "refused: no admissible interpretation"
                if recs is not None:
                    recs.append(rec)
                continue
            n = 0
            for d in dates:
                cand = set()
                for i in S:
                    cand |= set(R[i][0][d])
                for ad in sorted(cand):
                    u = plain[d].get(ad)
                    if u is None or (u["determined"] and u["own_determined"]):
                        continue
                    # a possible owner's own value includes closing words the state line does
                    # not print (own_text is the text only): with several admissible
                    # interpretations it is never agreed
                    if len(S) > 1 and ad in c["chain"]:
                        continue
                    lines = [R[i][0][d].get(ad, u) for i in S]
                    v = agree([value(x) for x in lines])
                    if v is None:
                        continue
                    gain = (lines[0]["determined"] and not u["determined"]) or \
                        (lines[0]["own_determined"] and not u["own_determined"])
                    if not gain:
                        continue
                    if (d, ad) in decided and value(decided[(d, ad)][0]) != v:
                        report["violations"].append({"component": c["id"], "date": d, "unit": ad,
                                                     "why": "two components disagree"})
                        continue
                    decided[(d, ad)] = (lines[0], {"components": [c["id"]], "admissible": rec["admissible"],
                                                   "interpretations": [list(x) for x in c["interpretations"]],
                                                   "evidence": evid})
                    n += 1
            rec["result"] = f"{n} unit-dates determined"
            if recs is not None:
                recs.append(rec)
        return decided

    decided = decide(a.without, report["components"])
    # the soundness control: each constraint removed may only leave unit-dates undetermined,
    # never determine one or change a value
    report["controls"] = {}
    for x in CONSTRAINTS:
        if x in a.without:
            continue
        ctl = decide(set(a.without) | {x})
        extra = [k for k in ctl if k not in decided or value(ctl[k][0]) != value(decided[k][0])]
        lost = [k for k in decided if k not in ctl]
        report["controls"][x] = {"undetermined_without": len(lost), "examples": [list(k) for k in lost[:20]],
                                 "violations": [list(k) for k in extra]}
        if extra:
            report["violations"].append({"control": x, "unit_dates": [list(k) for k in extra[:20]]})
    # output states: the plain run with the consensus lines
    os.makedirs(os.path.join(a.out, "states"), exist_ok=True)
    for d in dates:
        with open(os.path.join(a.out, "states", d + ".jsonl"), "w", encoding="utf-8") as f:
            for ad, u in plain[d].items():
                if (d, ad) in decided:
                    line, r = decided[(d, ad)]
                    u = dict(line, consensus=r)
                    report["determined"].append({"date": d, "unit": ad, "state": line["state"],
                                                 "determined": line["determined"], "own_determined": line["own_determined"],
                                                 "components": r["components"], "admissible": r["admissible"],
                                                 "evidence": r["evidence"]})
                f.write(json.dumps(u, ensure_ascii=False, separators=(",", ":")) + "\n")
        # provenance: the events applied, at this date, in every admissible run of a component
        # that determined a unit-date here, after the plain run's
        A = list(json.load(open(os.path.join(a.run, "states", d + ".applied.json"))))
        seen = set(A)
        cids = sorted({r["components"][0] for (dd, _), (_, r) in decided.items() if dd == d})
        for cid in cids:
            c = next(x for x in comps if x["id"] == cid)
            Rs = [runs[(cid, c["interpretations"][i])][3][d] for i in chosen[cid]]
            common = set(Rs[0]).intersection(*map(set, Rs[1:]))
            add = [e for e in Rs[0] if e in common and e not in seen]
            A += add
            seen |= set(add)
            if add:
                report.setdefault("applied_by_consensus", {}).setdefault(d, []).extend(add)
        json.dump(A, open(os.path.join(a.out, "states", d + ".applied.json"), "w"))
        src = os.path.join(a.run, "states", d + ".changes.jsonl")
        if os.path.exists(src):
            shutil.copy(src, os.path.join(a.out, "states", d + ".changes.jsonl"))
    for x in ("base.json", "events.jsonl", "payloads.jsonl"):
        if os.path.exists(os.path.join(a.run, x)):
            shutil.copy(os.path.join(a.run, x), os.path.join(a.out, x))
    if cfg is not None:  # the states' configuration: the plain run's
        shutil.copy(os.path.join(a.run, "states", a3_engine_config.RECORD),
                    os.path.join(a.out, "states", a3_engine_config.RECORD))
    json.dump(report, open(os.path.join(a.out, "consensus.json"), "w"), indent=1, ensure_ascii=False)
    print(json.dumps({"components": len(comps), "determined_unit_dates": len(report["determined"]),
                      "violations": len(report["violations"]),
                      "results": collections.Counter(r["result"].split(":")[0] if r["result"].startswith("refused")
                                                     else "ok" for r in report["components"])}), file=sys.stderr)
    if report["violations"]:
        sys.exit("consensus: soundness violations (see consensus.json)")


def typography_rule(cal, mk, index, base):
    """the typography constraint for the base issue, or None when the issue is not admissible"""
    import mt_p22_typography as T
    issue = None
    for line in open(index, encoding="utf-8"):
        x = json.loads(line)
        if x["key"] == "TV/2012/1":
            issue = x["issue"]
    v = cal["issues"].get(issue) or {}
    if not v.get("admissible"):
        return None
    L = T.lines_of(mk, issue, os.path.join(os.path.dirname(os.path.abspath(cal.get("_path", "."))), "bbox"))
    units = {u["address"]: u for u in base["units"]}

    def rule(comp):
        if len(comp["owners"]) != 2:
            return None
        lead = T.fold(re.sub(r"\s+", " ", units[comp["leaf"]]["text"]).strip()).split(" ")[:4]
        hits = [i for i, x in enumerate(L) if x[3].split(" ")[:4] == lead]
        if len(hits) != 1:
            return None
        i = hits[0]
        p, x0 = L[i][0], L[i][1]
        cls, ev = [], []
        j = i + 1
        for ln in comp["lines"]:
            while j < len(L) and T.fold(re.sub(r"\s+", " ", ln).strip()) != L[j][3]:
                j += 1
            if j >= len(L) or L[j][0] != p:
                cls.append(None)
                continue
            c = T.classify(L[j][1] - x0)
            cls.append(c)
            ev.append({"page": p, "x": L[j][1], "y": L[j][2], "x0": x0, "class": c})
        return {"issue": issue, "classes": cls, "lines": ev}
    return rule


if __name__ == "__main__":
    main()
