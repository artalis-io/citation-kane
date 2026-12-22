#!/usr/bin/env python3
"""Experimental A3, Phase 2.3 workstream W5 (`dep`): dependency analysis of the undetermined
changed provisions of the final Phase 2.2 runs. Analytical only: no engine or production
configuration changes; every counterfactual run is an oracle configuration that exists only in a
temporary directory and is never a production input.

**Population.** The registered final-determination population at 2026-12-31 (the rule of
`tools/mt_phase2_score.py` as replicated per unit by the coordinator's `p23/pre/popcompare.py`):
universe units present in the state, a determined dead unit outside, a title unit by
`own_determined`, any other by `determined`; "changed" by ledger v2's dated operations (the
population definition only; the ledger is never evidence and never reaches an engine input).

**Static attribution.** The roots of each undetermined unit come from `mt_p22_own_breakdown`'s
tracer (the engine's `cik_ap_full_det` rule, propagation through `uncertain_input`, descendants),
run on the final consensus run's states. Root kinds: held event (`H:`), refused certain event
(`R:`), same-date conflict pair (`Q:`), ownership dispute (`O:`, base split or payload).

**Counterfactual oracle.** Resolving a root means a sound mechanism has established the true
fact. The truth is unknown, so a root is resolved by *every candidate truth* (its worlds) and a
provision counts as determined by a set R only if it is determined in every combination of the
worlds of R's roots (`robust`; full product up to CAP combinations, else the default world plus
each alternative world one at a time, flagged). Worlds:

| Root | Worlds (default first) | Why faithful |
| --- | --- | --- |
| held event, dated | `asread` (certain, as extracted); `inert` too when the hold names instruction or identity doubt | the engine's completions of a held event are any operation on its target or none (Lean `completion_allowed`); a resolved fact is one of them; as-read stands for every certain operation of the same type on the same target (determination does not depend on the words) |
| held event, undated | `at_promulgation`, `at_cutoff` (2026-12-31), `inert` | an unresolved date may take effect at any later step (`deferred_allowed`); the boundary dates and "not by the cutoff" |
| held event without payload text (mode C) | `textA`: the automatic path's text of the same operation (gazette view), when one exists | a payload resolution needs the words; none is invented |
| refused `label`/`compound` | `lines`: the payload re-read with the gazette view's line structure (labels at line starts), when the view holds it | the splitter already reads the base this way; the instrument's own layout establishes the unit starts |
| refused `context` | `nocontext`, `inert` | the context check fails: the instruction does not apply as read, or applies without the context words |
| refused `occurrence`, `absent` | `inert` | the instruction as read does not fit; the alternative (a corrected certain operation on the same target) is listed as a note |
| same-date pair | `posterior` (the later promulgated applies last), `prior` | the truth is one order; both are completions |
| base ownership | every interpretation of the component (`mt_p22_consensus.components`, at most 16) | `ownership_sound`: the engine stands for every resolution |
| payload ownership | `leaf` (the words joined to the leaf's line), `closer` (a block break before them) | the splitter's own evidence rules in a multi-line payload give exactly that owner; only the disputed unit's slice becomes multi-line |

A counterfactual determination says nothing about correctness. Every world run is also checked
against the plain run: a unit determined there must keep its value (`violations`; a non-empty list
would be an engine defect and is reported, not fixed).

**Outputs** (`--out`): `population.json`, `attribution.json` (per provision: direct routes, roots,
classes, P-class), `roots.json` (catalogue, worlds, evidence verdicts, costs), `sufficient.json`
(per provision the minimal sufficient sets found by counterfactual search), `graph.json`,
`gains.json` (sole and in-combination marginal gains per root and per cause class),
`classification.json`, `optimisation.json`, `exclusive.json`, `cache.jsonl` (every engine world
run, keyed by its assignment), `summary.md`.

  tools/mt_p23_dep.py run --data DATA --engine AMEND_APPLY --out DIR [--jobs N] [--mode A|C ...]
  tools/mt_p23_dep.py census DATA | differential OUT | tables OUT
  tools/mt_p23_dep.py --self-test
  (every command takes [--legacy-run REASON])

Every run (the final and plain Phase 2.2 runs) is read through the run validator
(tools/a3_engine_config.py, docs/a3/mt-p23-guard.md); the world runs are read back through its
witness check. Under --legacy-run every JSON output and summary line is labelled "legacy, not
qualified"; outputs so labelled (stages, caches) are refused as inputs without it.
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

_G = None  # the validator's session (main)
RUNS = {}  # path -> the validated Run


def vrun(path, engine=None):
    """the Run main opened for path"""
    k = os.path.realpath(path)
    if k not in RUNS:
        raise RuntimeError(f"{path}: not opened through the run validator")
    return RUNS[k]


def unlabelled_inputs(obj, what):
    """refuses a labelled legacy output as an input outside legacy mode"""
    q = obj.get("qualification") if isinstance(obj, dict) else None
    if q and not q.get("qualified") and (_G is None or _G.legacy is None):
        sys.stderr.write(f"mt_p23_dep: run refused (inconsistent): {what} is {a3_engine_config.LEGACY_LABEL}; "
                         "reading it needs --legacy-run\n")
        sys.exit(a3_engine_config.EXIT_WITNESS)
    return obj

FINAL = "2026-12-31"
CAP = 64
FORBIDDEN = ("/phase2/readers", "/phase2/score", "/p21/eval", "/eval-dev", "/eval-final", "/p23/heldout",
             "/p23/eval")
LEDGER_V2 = "1a669e19153427dd8d0c27bd828391f5cee825768cfd39bf2fdffefee90d96ee"
MTH = "TV/2012/86"
DEAD = ("repealed", "absent", "never_commenced")
KEYS = ("state", "determined", "own_determined", "existence_determined", "text", "own_text", "title",
        "wording_determined", "in_force", "in_force_determined")
LOWER = "abcdefghijklmnopqrstuvwxyzáéíóöőúüű"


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


def jload(path):
    with open(guard(path), encoding="utf-8") as f:
        return json.load(f)


def jlines(path):
    with open(guard(path), encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def jdump(obj, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(_G.labelled(obj) if _G else obj, f, ensure_ascii=False, indent=1, sort_keys=False)
        f.write("\n")


def day_after(d):
    import datetime
    return (datetime.date.fromisoformat(d) + datetime.timedelta(days=1)).isoformat()


# ---- pure helpers (self-tested) -------------------------------------------------------------

def norm_map(text):
    """the non-white-space characters of text (quotes „ ” dropped) and their positions"""
    chars, pos = [], []
    for i, c in enumerate(text):
        if c.isspace() or c in "„”":
            continue
        chars.append(c)
        pos.append(i)
    return "".join(chars), pos


def find_in_view(payload, view):
    """the span of the view holding the payload's characters in order, white space and quotes
    ignored; None when absent or not unique"""
    p, _ = norm_map(payload)
    v, pos = norm_map(view)
    if not p:
        return None
    i = v.find(p)
    if i < 0 or v.find(p, i + 1) >= 0:
        return None
    return pos[i], pos[i + len(p) - 1] + 1


def view_payload(payload, view):
    """the payload re-read from the view with the view's line breaks; None when not found"""
    sp = find_in_view(payload, view)
    if sp is None:
        return None
    t = view[sp[0]:sp[1]]
    return re.sub(r"[ \t]+\n", "\n", t)


def leaf_break(leaf_text, width=80):
    """where a block break may follow the leaf's first word: the first word boundary after it
    whose next word starts in lower case and keeps the line within the block width; None when
    there is none (the closer world is then not expressible as text)"""
    toks = leaf_text.strip().split(" ")
    for i in range(2, len(toks)):
        head = " ".join(toks[:i])
        if toks[i][:1] and toks[i][0] in LOWER and len(head) + 1 + len(toks[i]) <= width:
            return head, " ".join(toks[i:])
    return None


def minimal_sets(sets):
    """the inclusion-minimal sets of a family"""
    out = []
    for s in sorted({frozenset(x) for x in sets}, key=lambda x: (len(x), sorted(x))):
        if not any(o <= s for o in out):
            out.append(s)
    return out


def covered(unit_sets, S):
    """the units with some sufficient set inside S"""
    S = set(S)
    return {u for u, fam in unit_sets.items() if any(set(r) <= S for r in fam)}


def min_cost_cover(unit_sets, root_mechs, cost, target, base_units=()):
    """every subset of mechanisms, cheapest first: a root is resolved when every mechanism it
    needs is chosen (root_mechs: root -> set of mechanisms); the cheapest subsets reaching
    `target` newly covered units, and the frontier (best coverage at each cost)"""
    names = sorted(set().union(*root_mechs.values())) if root_mechs else []
    res = []
    for k in range(len(names) + 1):
        for combo in itertools.combinations(names, k):
            cs = set(combo)
            roots = {r for r, ms in root_mechs.items() if ms <= cs}
            c = sum(cost[m] for m in combo)
            res.append((c, len(covered(unit_sets, roots) - set(base_units)), combo))
    res.sort(key=lambda x: (x[0], -x[1], x[2]))
    frontier, best = [], -1
    for c, d, combo in res:
        if d > best:
            frontier.append({"cost": c, "D": d, "mechanisms": list(combo)})
            best = d
    feas = [x for x in res if x[1] >= target]
    opt = None
    if feas:
        cmin = feas[0][0]
        opt = [{"cost": c, "D": d, "mechanisms": list(m)} for c, d, m in feas if c == cmin]
    return opt, frontier


# ---- population -----------------------------------------------------------------------------

def population(data, final_state):
    """per universe unit: det / undet / dead / absent at FINAL, and the changed flag (the
    registered rule, as popcompare.py replicates it)"""
    import mt_phase2_score as SC
    from mt_phase2_samples import address, effective
    p2 = data + "/eval/a3/phase2"
    base = jload(p2 + "/base/mt-base.json")
    base_addr = {u["address"] for u in base["units"]}
    cont = SC.containers(base["units"])
    universe = jload(p2 + "/samples/samples.json")["universe"]
    lp = data + "/eval/a3/mt-ledger/consolidated/mt-ledger.v2.json"
    if sha(lp) != LEDGER_V2:
        sys.exit("refused: not ledger v2")
    L = jload(lp)
    det = {}
    for s in L.get("second_order_reaching", []):
        dm = re.search(r"(\d{4}-\d{2}-\d{2})", s.get("commences") or "")
        if not (dm and s.get("amended_act")):
            continue
        for u in s.get("mt_units") or []:
            m = re.match(r"(\d+(?:/[A-Z])?)\. alcím", u)
            if m:
                det[(s["amended_act"], "alcím:" + m.group(1))] = dm.group(1)
        sec = re.search(r"(\d+)", s.get("amended") or "")
        if sec:
            det[(s["amended_act"], "§sec" + sec.group(1))] = dm.group(1)
    ops = []
    for o in L["first_order"]:
        if o["operation"] == "OTHER" or o["instrument"] == "H/2023/AB/8":
            continue
        eff = effective(o, det)
        if eff:
            ops.append({"targets": address(o["mt_unit"]), "effective": eff})

    def changed(unit):
        anc = set(SC.ancestry(unit, cont))
        b = unit.split("#")[0]
        ins = unit not in base_addr and not unit.endswith("#title")
        return any(o["effective"] <= FINAL and any(t in anc or (ins and t.startswith(b + " ")) for t in o["targets"])
                   for o in ops)
    out = {}
    for u in universe:
        unit = u["unit"]
        s = final_state.get(unit.split("#")[0])
        out[unit] = {"changed": changed(unit), "status": status(unit, s)}
    return out, universe


def status(unit, s):
    if s is None:
        return "absent"
    if s["state"] in DEAD and s["determined"]:
        return "dead"
    return "det" if (s["own_determined"] if unit.endswith("#title") else s["determined"]) else "undet"


# ---- one mode -------------------------------------------------------------------------------

class Mode:
    def __init__(self, name, final_dir, plain_dir, engine, tmp, view_dir, index, a_events=None):
        import mt_p22_own_breakdown as OB
        self.name, self.engine, self.tmp, self.view_dir = name, engine, tmp, view_dir
        self.final = OB.Run(vrun(guard(final_dir)), name, _G)
        self.plain_dir = guard(plain_dir)
        P = vrun(plain_dir)
        self.base = jload(P.file("base.json"))
        self.events = P.events()
        self.ev = {e["id"]: e for e in self.events}
        self.payloads = {p["id"]: p for p in jlines(P.file("payloads.jsonl"))}
        self.plain = P.state(FINAL)
        self.cfg = a3_engine_config.engine_config(engine)
        self.index = {x["key"]: x for x in jlines(index)}
        self.a_events = a_events or []
        self.roots = {}
        self.views = {}
        import mt_p22_consensus as CO
        self.comps = {c["top"]: c for c in CO.components(self.base)}
        self.lock = __import__("threading").Lock()
        self.cache = {}
        self.cache_file = None
        self.S0 = {}
        for u in self.plain.values():
            bl = tuple(sorted({(b["code"], b.get("event") or b.get("top") or "", b.get("refusal") or "")
                               for b in u["blockers"]}))
            self.S0[u["address"]] = (u["state"], u["determined"], u["own_determined"], bl)

    def load_cache(self, path):
        if os.path.exists(path):
            for x in jlines(path):
                unlabelled_inputs(x, path)
                y = x["res"]
                y["D"] = {a: tuple(t[:3]) + (tuple(tuple(b) for b in t[3]),) for a, t in y["D"].items()}
                self.cache[x["key"]] = y
        self.cache_file = open(path, "a", encoding="utf-8")

    def view(self, instrument, file=None):
        f = file or (self.index.get(instrument) or {}).get("file")
        if not f:
            return None
        if f not in self.views:
            p = os.path.join(self.view_dir, f)
            self.views[f] = open(guard(p), encoding="utf-8").read() if os.path.exists(p) else None
        return self.views[f]


def rid_of(rk):
    k = rk[0]
    if k == "held":
        return "H:" + rk[1]
    if k == "refused":
        return f"R:{rk[1]}:{rk[2]}"
    if k == "same_date":
        return "Q:" + rk[1]
    if k == "ownership":
        return f"O:{rk[1]}@{rk[2]}:{rk[3]}"
    return f"X:{':'.join(str(x) for x in rk[1:])}"


# ---- root catalogue and worlds --------------------------------------------------------------

def p_class(classes, kind):
    """the Phase 2.3 candidate cause of a root: P1 structural refusals, P2 holds from other
    amending Acts, P3 remaining Mth. holds, P4 ownership; else the residual class"""
    c = set(classes)
    if kind == "O":
        return "P4"
    if c == {"structural"}:
        return "P1"
    if c == {"inventory_mth"}:
        return "P3"
    if c == {"inventory_other"}:
        return "P2"
    return "+".join(sorted(c))


def catalogue_root(M, rid, rk, cls):
    import mt_p21_mth_blockers as MB
    info = {"rid": rid, "kind": rid[0], "classes": sorted(cls)}
    if rid[0] in "HRQ" and rk[1] not in M.ev:
        # an operation the compound-split oracle derived (its id carries the parent's): a
        # refusal of it means the split itself does not apply; no further world
        par = rk[1].split(":§")[0].split(":title")[0]
        p = M.ev.get(par) or {}
        info.update({"event": rk[1], "derived_from": par, "instrument": p.get("instrument"), "op": None,
                     "carrier": (p.get("provenance") or {}).get("carrier"), "targets": [], "worlds": [],
                     "refusal": rk[2] if rid[0] == "R" else None, "pclass": p_class(cls, rid[0])})
        return info
    if rid[0] in "HRQ":
        e = M.ev[rk[1]]
        prov = e.get("provenance") or {}
        info.update({"event": e["id"], "instrument": e["instrument"], "op": e["op"],
                     "carrier": prov.get("carrier") or prov.get("ledger"),
                     "targets": [t if isinstance(t, str) else f"{t['from']}–{t['to']}" for t in
                                 (e.get("targets") if "targets" in e else [e.get("target")]) or []],
                     "effective": e.get("effective"), "promulgated": e.get("promulgated"),
                     "commences": prov.get("commences")})
        bl = (e.get("blockers") or [{}])[0] if e.get("blockers") else {}
        ev = bl.get("evidence") or {}
        info["hold"] = {"code": bl.get("code"), "reasons": sorted(set(ev.get("all") or []) | set(ev.get("reasons") or [])),
                        "verify": ev.get("verify"), "refusal": ev.get("refusal")}
        info["raw_classes"] = sorted(MB.classes(e)) if not e.get("certain") else []
    if rid[0] == "H":
        e = M.ev[rk[1]]
        raw = set(info["raw_classes"])
        if not (e.get("new") or "") and e["op"] in ("REENACT", "INSERT", "REPLACE_TEXT", "REPLACE_TITLE"):
            w = ["textA"] if a_text(M, e) else []
        elif e.get("effective") is None:
            w = ["at_promulgation", "at_cutoff", "inert"]
        else:
            w = ["asread"] + (["inert"] if raw & {"instruction", "identity"} else [])
        info["worlds"] = w
    elif rid[0] == "R":
        code = rk[2]
        info["refusal"] = code
        if code == "compound":
            info["worlds"] = ["compound_split"] if compound_split(M, M.ev[rk[1]]) else []
        elif code in ("label", "boundary", "membership", "anchor"):
            info["worlds"] = ["lines"] if lines_text(M, M.ev[rk[1]]) else []
        elif code == "context":
            info["worlds"] = ["nocontext", "inert"]
        else:
            info["worlds"] = ["inert"]
    elif rid[0] == "Q":
        info["worlds"] = ["posterior", "prior"]
    elif rid[0] == "O":
        top, origin, eid = rk[1], rk[2], rk[3]
        info.update({"top": top, "origin": origin, "event": eid or None})
        if origin == "base":
            c = M.comps.get(top)
            n = len(c["interpretations"] or []) if c else 0
            info["owners"] = c["owners"] if c else None
            info["worlds"] = [f"i{k}" for k in range(n)]
        else:
            enc = payload_encodings(M, eid, top)
            info["owners_n"] = enc["n"] if enc else None
            info["worlds"] = [w for w in ("leaf", "closer") if enc and enc.get(w)]
            info["closer_analytic"] = bool(enc) and not enc.get("closer")
            info["side_effect_tops"] = enc.get("other_tops") if enc else None
            e = M.ev.get(eid) or {}
            info.update({"instrument": e.get("instrument"), "carrier": (e.get("provenance") or {}).get("carrier")
                         or (e.get("provenance") or {}).get("ledger"), "op": e.get("op")})
    else:
        info["worlds"] = []
    info["pclass"] = p_class(cls, rid[0])
    return info


def a_text(M, e):
    """the automatic path's payload of the same operation (mode C held events without text)"""
    tg = json.dumps(e.get("targets") if "targets" in e else [e.get("target")], sort_keys=True)
    for x in M.a_events:
        xt = json.dumps(x.get("targets") if "targets" in x else [x.get("target")], sort_keys=True)
        if x["instrument"] == e["instrument"] and x["op"] == e["op"] and xt == tg and x.get("new"):
            return x["new"]
    # the same instrument and op, targets differing only in the "alcim"/"alcím" spelling
    return None


def lines_text(M, e):
    v = M.view(e["instrument"], (e.get("provenance") or {}).get("file"))
    if v is None or not e.get("new"):
        return None
    t = view_payload(e["new"], v)
    if t is None:
        v2 = M.view(e["instrument"])
        t = view_payload(e["new"], v2) if v2 is not None and v2 is not v else None
    return q_gap(t) if t is not None else None


def q_gap(t):
    """the gazette's point lists run p) r) (no q)); the splitter's sequence has no such gap, so
    the oracle stands a placeholder q) line in for the missing sequence rule (an oracle device:
    the placeholder's own text and its list's full text are not values, only what the other
    units' determination needs)"""
    return re.sub(r"(\np\) [^\n]*(?:\n(?![a-z]{1,2}\) |\(\d)[^\n]*)*)\n(r\) )", "\\1\nq) \u2026\n\\2", t)


def compound_split(M, e, cur=None):
    """a subtitle re-enactment whose payload holds fewer sections than the subtitle heads,
    expressed as the operations the instrument states (the oracle device for the missing
    semantics): the title replaced, each payload section re-enacted, each section of the replaced
    subtitle the payload omits repealed. None when the payload's sections are not a subset of the
    covered ones."""
    cur = cur or e
    t = cur.get("new") or ""
    m = re.match(r"\s*(\d+(?:/[A-Z])?)\.\s+(.*?)\s+(?=\d+(?:/[A-Z])?\. § )", t, re.S)
    if not m or cur["op"] != "REENACT":
        return None
    title = f"{m.group(1)}. {m.group(2).strip()}"
    body = t[m.end():]
    starts = [x for x in re.finditer(r"(?:(?<=\s)|^)(\d+(?:/[A-Z])?)\. § ", body)]
    secs = []
    for i, x in enumerate(starts):
        secs.append(("§ " + x.group(1), body[x.start(): starts[i + 1].start() if i + 1 < len(starts) else len(body)].strip()))
    covered = sorted({a for a, u in M.plain.items() if re.fullmatch(r"§ \d+(?:/[A-Z])?", a) and
                      any(b.get("event") == e["id"] for b in u["blockers"])})
    names = [a for a, _ in secs]
    if not secs or not set(names) <= set(covered) or len(set(names)) != len(names):
        return None
    tgts = cur.get("targets") if "targets" in cur else [cur.get("target")]
    if not tgts or not isinstance(tgts[0], str):
        return None
    base = {k: v for k, v in cur.items() if k not in ("target", "targets")}
    out = [dict(base, id=cur["id"] + ":title", op="REPLACE_TITLE", targets=[tgts[0]], new=title)]
    for a, txt in secs:
        out.append(dict(base, id=cur["id"] + ":" + a, op="REENACT", targets=[a], new=txt))
    for a in covered:
        if a not in names:
            out.append(dict(base, id=cur["id"] + ":" + a + ":repeal", op="REPEAL", targets=[a], new=None))
    return out


def payload_encodings(M, eid, top):
    """the event's text with the unit whose list end is `top` made multi-line: `leaf` (the words
    on the leaf's line) and `closer` (a block break before them), and the other disputed tops of
    the same unit that the encoding also settles"""
    import mt_p22_own_breakdown as OB
    e = M.ev.get(eid)
    p = M.payloads.get(eid)
    if not e or not p or not e.get("new"):
        return None
    comps = OB.payload_comps(M.final, eid)
    hit = [c for c in comps if c["top"] == top]
    if not hit:
        return None
    if hit[0]["evidence"] != "undecided":
        return None
    k = next((i for i, u in enumerate(p["units"]) if any(x.get("own") and x["text"] == hit[0]["leaf_text"]
                                                          for x in u["parts"])), None)
    if k is None:
        return None
    u = p["units"][k]
    parts = u["parts"]
    own = [i for i, x in enumerate(parts) if x.get("own")]
    if not own:
        return None
    leaf = own[-1]
    n = parts[leaf]["own"]["n"]
    flat = "".join(x["text"] + x["close"] for x in parts)
    new = e["new"]
    i = new.find(flat.rstrip())
    if i < 0:
        return None
    j = i + len(flat.rstrip())
    tops = sorted({x["own"]["top"] for x in parts if x.get("own")})
    lines = [x["text"].strip() + ("\n" + x["close"].strip() if x["close"].strip() else "") for x in parts]
    leaf_lines = list(lines)
    out = {"n": n, "unit": k, "other_tops": [t for t in tops if t != parts[leaf]["own"]["top"]]}
    out["leaf"] = new[:i] + "\n".join(leaf_lines) + "\n" + new[j:].lstrip()
    br = leaf_break(parts[leaf]["text"]) if n == 2 else None
    if br:
        cl = list(lines)
        cl[leaf] = br[0] + "\n" + br[1]
        out["closer"] = new[:i] + "\n".join(cl) + "\n" + new[j:].lstrip()
    return out


def apply_assign(M, assign):
    """(base, events) for an assignment {rid: world}"""
    import mt_p22_consensus as CO
    ev = {e["id"]: e for e in M.events}
    order = [e["id"] for e in M.events]
    drop = set()
    base_fix = []
    split = []
    for rid, w in sorted(assign.items()):
        r = M.roots[rid]
        if r["kind"] == "H":
            e = dict(ev[r["event"]], certain=True, blockers=[])
            if w == "inert":
                drop.add(e["id"])
                continue
            if w == "at_promulgation":
                e["effective"] = e["promulgated"]
            elif w == "at_cutoff":
                e["effective"] = FINAL
            elif w == "textA":
                e["new"] = a_text(M, M.ev[r["event"]])
            ev[e["id"]] = e
        elif r["kind"] == "R":
            e = dict(ev[r["event"]])
            if w == "inert":
                drop.add(e["id"])
                continue
            if w == "lines":
                e["new"] = lines_text(M, M.ev[r["event"]])
            elif w == "compound_split":
                split.append(e["id"])
            elif w == "nocontext":
                e["context"] = None
            ev[e["id"]] = e
        elif r["kind"] == "Q":
            a, b = r["pair"]
            ea, eb = ev[a], ev[b]
            later = a if (ea["promulgated"], a) > (eb["promulgated"], b) else b
            first = b if later == a else a
            shift = later if w == "posterior" else first
            ev[shift] = dict(ev[shift], effective=day_after(ev[shift]["effective"]))
        elif r["kind"] == "O":
            if r["origin"] == "base":
                c = M.comps[r["top"]]
                base_fix.append((c, c["interpretations"][int(w[1:])]))
            else:
                enc = payload_encodings(M, r["event"], r["top"])
                ev[r["event"]] = dict(ev[r["event"]], new=enc[w])
    base = CO.resolve(M.base, base_fix) if base_fix else M.base
    out = []
    for i in order:
        if i in drop:
            continue
        if i in split:
            out += compound_split(M, M.ev[i], ev[i]) or [ev[i]]
        else:
            out.append(ev[i])
    return base, out


def akey(assign):
    return hashlib.sha256(json.dumps(sorted(assign.items()), ensure_ascii=False).encode()).hexdigest()


def run_world(M, assign, keep=None):
    """one engine run at FINAL; returns {addr: compact line} for every unit and the
    violations against the plain run"""
    k = akey(assign)
    with M.lock:
        if k in M.cache and keep is None:
            return M.cache[k]
    base, events = apply_assign(M, assign)
    d = keep or tempfile.mkdtemp(prefix="cik-p23dep-", dir=M.tmp)
    try:
        L = a3_engine_config.layout(d)
        os.makedirs(L.states, exist_ok=True)
        bp, ep = os.path.join(d, "base.json"), L.events
        with open(bp, "w", encoding="utf-8") as f:
            json.dump(base, f, ensure_ascii=False)
        with open(ep, "w", encoding="utf-8") as f:
            for e in events:
                f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
        r = subprocess.run([M.engine, "--base", bp, "--events", ep, "--out", L.states,
                            "--date", FINAL, "--payloads", os.path.join(d, "payloads.jsonl")], capture_output=True)
        if r.returncode:
            raise RuntimeError(r.stderr.decode("utf-8", "replace")[-2000:])
        W = _G.open_states(L.states, ep, engine=M.cfg, unsealed=True)
        S = {}
        viol = []
        refused = {}
        applied = set(W.applied(FINAL))
        for u in W.units(FINAL):
            bl = tuple(sorted({(b["code"], b.get("event") or b.get("top") or "", b.get("refusal") or "")
                               for b in u["blockers"]}))
            S[u["address"]] = (u["state"], u["determined"], u["own_determined"], bl)
            for b in u["blockers"]:
                if b["code"] == "refused":
                    refused[b["event"]] = b["refusal"]
            q = M.plain.get(u["address"])
            if q is not None and q["determined"] and not same_value(q, u):
                viol.append(u["address"])
        for a, q in M.plain.items():
            if a not in S and q["determined"]:
                viol.append(a)
        S0 = M.S0
        res = {"D": {a: t for a, t in S.items() if S0.get(a) != t}, "missing": sorted(set(S0) - set(S)),
               "violations": sorted(viol), "applied": sorted(applied), "refused": refused}
    finally:
        if keep is None:
            shutil.rmtree(d, ignore_errors=True)
    with M.lock:
        M.cache[k] = res
        if M.cache_file:
            M.cache_file.write(_G.dumps({"key": k, "assign": assign, "res": res}, ensure_ascii=False) + "\n")
            M.cache_file.flush()
    return res


def line_of(M, res, addr):
    if addr in res["missing"]:
        return None
    t = res["D"].get(addr)
    return tuple(t) if t is not None else M.S0.get(addr)


def same_value(q, u):
    """a unit determined in the plain run keeps every known component of its value (white
    space in texts aside: a re-read payload's line breaks are layout, not words); a component
    the plain run did not know may become known"""
    def w(x):
        return " ".join(x.split()) if isinstance(x, str) else x
    if not u["determined"] or u["state"] != q["state"]:
        return False
    # `text` is the unit's own piece (with its closing words): a value only when own-determined
    if q["own_determined"] and w(u["text"]) != w(q["text"]):
        return False
    if q["own_determined"] and (not u["own_determined"] or w(u["own_text"]) != w(q["own_text"])
                                or w(u.get("title")) != w(q.get("title"))):
        return False
    if q.get("in_force_determined") and (not u.get("in_force_determined") or u.get("in_force") != q.get("in_force")):
        return False
    if q.get("existence_determined") and not u.get("existence_determined"):
        return False
    return True


RESOLVED = ("det", "dead", "absent")


def unit_status(M, res, unit):
    s = line_of(M, res, unit.split("#")[0])
    if s is None:
        return "absent"
    st, det, own, _ = s
    if st in DEAD and det:
        return "dead"
    return "det" if (own if unit.endswith("#title") else det) else "undet"


def combos(M, R):
    """the world assignments that stand for resolving every root of R"""
    R = sorted(R)
    ws = [M.roots[r]["worlds"] for r in R]
    if any(not w for w in ws):
        return None, "no_world"
    n = 1
    for w in ws:
        n *= len(w)
    if n <= CAP:
        return [dict(zip(R, c)) for c in itertools.product(*ws)], "product"
    d = {r: w[0] for r, w in zip(R, ws)}
    out = [d]
    for r, w in zip(R, ws):
        for x in w[1:]:
            out.append(dict(d, **{r: x}))
    return out, "one_at_a_time"


def inconsistent(M, default, res, R):
    """a world contradicts certain evidence when an event certain in the input, applied in the
    default world, is refused there for its own precondition (the instrument presupposes what
    the world denies; the consensus `instruction` constraint's reasoning)"""
    own = {M.roots[r].get("event") for r in R}
    for ev, code in res["refused"].items():
        e = M.ev.get(ev)
        if e and e.get("certain") and ev not in own and ev in set(default["applied"]) and \
                code in ("occurrence", "absent", "exists", "state", "label", "context"):
            return ev
    return None


def robust(M, R, units, pool):
    """the units (of `units`) resolved (determined, determined dead, or absent: outside the
    population) in every consistent world combination of R; how the worlds were combined;
    violations; the worlds excluded as inconsistent"""
    cs, how = combos(M, R)
    if cs is None:
        return set(), how, [], []
    res = list(pool.map(lambda a: run_world(M, a), cs))
    ok = set(units)
    viol, excl = set(), []
    for a, r in zip(cs, res):
        x = inconsistent(M, res[0], r, R) if r is not res[0] else None
        if x:
            excl.append({"world": a, "contradicts": x})
            continue
        ok = {u for u in ok if unit_status(M, r, u) in RESOLVED}
        viol |= set(r["violations"])
    return ok, how, sorted(viol), excl


# ---- the driver --------------------------------------------------------------------------

def setup(name, a, a_events):
    import mt_p22_own_breakdown as OB
    rf = os.path.join(a.data, "eval/a3/p22/runs-final")
    views = os.path.join(a.data, "eval/a2c6/devq/views/mk/instruments")
    M = Mode(name, f"{rf}/p22int-{name}", f"{rf}/p22int-noconsensus-{name}", a.engine, a.tmp, views,
             views + "/index.jsonl", a_events=a_events)
    fs = vrun(f"{rf}/p22int-{name}").state(FINAL)
    pop, _ = population(a.data, fs)
    und = sorted(u for u, x in pop.items() if x["changed"] and x["status"] == "undet")
    M.units = und
    M.pair = pairs_of(M.plain.values())
    Tr = OB.Tracer(M.final, FINAL)
    att = {}
    for u in und:
        direct = Tr.unit(u.split("#")[0], u.endswith("#title"))
        roots = set().union(*[r for _, r in direct]) if direct else set()
        rs = {}
        for rk, c in roots:
            rid, rk = norm_root(M, rk)
            rs[rid] = sorted(c)
            ensure_root(M, rid, rk, c)
        att[u] = {"routes": sorted({k for k, _ in direct}), "roots": rs,
                  "classes": sorted(set().union(*[set(c) for c in rs.values()])) if rs else []}
    return M, pop, att


def pairs_of(lines):
    pair = {}
    for u in lines:
        q = sorted({b["event"] for b in u["blockers"] if b["code"] == "same_date_conflict"})
        if len(q) == 2:
            for x in q:
                pair[x] = tuple(q)
    return pair


def norm_root(M, rk):
    if rk[0] == "same_date":
        p = M.pair.get(rk[1], (rk[1],))
        return "Q:" + "|".join(p), ("same_date", rk[1])
    return rid_of(rk), rk


def ensure_root(M, rid, rk, cls):
    if rid in M.roots:
        return M.roots[rid]
    info = catalogue_root(M, rid, rk, cls)
    if rid.startswith("Q:"):
        info["pair"] = rid[2:].split("|")
        if len(info["pair"]) != 2:
            info["worlds"] = []
    M.roots[rid] = info
    return info


def trace_units(M, assign, units):
    """the roots of the units still unresolved in one world (the breakdown's tracer on the
    world's own states)"""
    import mt_p22_own_breakdown as OB
    d = tempfile.mkdtemp(prefix="cik-p23trace-", dir=M.tmp)
    try:
        run_world(M, assign, keep=d)
        r = OB.Run(d, "trace:" + akey(assign))
        Tr = OB.Tracer(r, FINAL)
        pair = pairs_of(Tr.S.values())
        out = {}
        for u in units:
            s = Tr.S.get(u.split("#")[0])
            if s is None or status(u, s) in RESOLVED:
                out[u] = {}
                continue
            direct = Tr.unit(u.split("#")[0], u.endswith("#title"))
            rs = {}
            for rk, c in (set().union(*[x for _, x in direct]) if direct else set()):
                if rk[0] == "same_date":
                    p = pair.get(rk[1], (rk[1],))
                    rid = "Q:" + "|".join(p)
                else:
                    rid = rid_of(rk)
                rs[rid] = (rk, c)
            out[u] = rs
        return out
    finally:
        shutil.rmtree(d, ignore_errors=True)


class Robust:
    """robust(R) over every target unit, cached by R"""

    def __init__(self, M, pool):
        self.M, self.pool, self.memo = M, pool, {}

    def __call__(self, R):
        R = frozenset(R)
        if R not in self.memo:
            ok, how, viol, excl = robust(self.M, R, self.M.units, self.pool)
            self.memo[R] = {"ok": ok, "how": how, "violations": viol, "excluded": excl}
        return self.memo[R]


def search_unit(M, rob, u, R0, singles, budget=160):
    R = set(R0)
    log = []
    ok = rob(R)
    it = 0
    while u not in ok["ok"] and it < 8:
        it += 1
        cs, how = combos(M, R)
        if cs is None:
            log.append({"step": it, "stuck": "no_world", "roots": sorted(r for r in R if not M.roots[r]["worlds"])})
            break
        res0 = run_world(M, cs[0])
        fail = None
        for a in cs:
            r = run_world(M, a)
            if r is not res0 and inconsistent(M, res0, r, R):
                continue
            if unit_status(M, r, u) not in RESOLVED:
                fail = a
                break
        if fail is None:
            break
        tr = trace_units(M, fail, [u])[u]
        new = {}
        for rid, (rk, c) in tr.items():
            if rid not in R:
                info = ensure_root(M, rid, rk, c)
                new[rid] = info["worlds"]
        log.append({"step": it, "world": fail, "revealed": sorted(new)})
        if not new:
            log[-1]["stuck"] = "no_new_root"
            break
        R |= set(new)
        ok = rob(R)
    if u not in ok["ok"]:
        return {"status": "insufficient", "tried": sorted(R), "log": log, "sets": []}
    for r in sorted(R):
        if len(R) > 1 and u in rob(R - {r})["ok"]:
            R = R - {r}
    found = [frozenset(R)]
    pool = set(R0) | set(R) | {r for r, res in singles.items() if u_changed(M, res, u)}
    pool = sorted(pool)[:12]
    checks = 0
    for k in range(1, min(len(R) + 1, 3) + 1):
        for S in itertools.combinations(pool, k):
            S = frozenset(S)
            if any(f <= S for f in found) or checks >= budget:
                continue
            checks += 1
            if u in rob(S)["ok"]:
                found.append(S)
    found = minimal_sets(found)
    return {"status": "sufficient", "sets": [sorted(f) for f in found], "log": log,
            "how": sorted({rob(f)["how"] for f in found}),
            "excluded": sum(len(rob(f)["excluded"]) for f in found)}


def u_changed(M, res, u):
    a = u.split("#")[0]
    return line_of(M, res, a) != M.S0.get(a)


# ---- mechanisms, evidence and costs --------------------------------------------------------

# Rough engineering cost per mechanism in engineer-days (the basis: each Phase 2.2 workstream,
# Lean first + C + controls + census, took on the order of 5-10 days of focused work; driver-only
# changes with existing engine semantics are cheaper; case-by-case manual work is per instance).
# Relative estimates for ranking, not plans.
MECH = {
    "P1-lines": (3, "re-read refused payloads with the gazette view's line structure (driver; the splitter already reads multi-line text); structural census as control"),
    "P1-qgap": (5, "label sequence p) r) without q) (the gazette's drafting convention): splitter rule + structure model in Lean + census"),
    "P2-inventory": (10, "instrument-level inventory for every amending Act (generalised Mth. inventory, four-component evidence), qualified with structural repeals and the guard"),
    "P2-identity": (4, "verifier: read the target address the record left unread (no witness / refused record)"),
    "P2-time": (4, "commencement reading for the amending Act's own provisions (the verifier's unread time)"),
    "P2-payload": (3, "payload repair from quotation boundaries for other Acts"),
    "P2-conditional": (6, "conditional commencement (an event fixed by another instrument: the end of an emergency, a repeal); Lean first; evidence instrument cited"),
    "P3-payload": (3, "Mth. payload repair from the gazette's quotation boundaries (inventory payload)"),
    "P3-time": (2, "Mth. 85. § (10): timing under the postponed sections"),
    "P4-payload-lines": (6, "payload ownership from the amending Act's line structure, block width calibrated per issue, in the consensus framework"),
    "P4-base-typography": (8, "base ownership by PDF typography: fresh pre-registered calibration (failed in Phase 2.2)"),
    "same-date-order": (4, "ordering rule for non-commuting same-day instructions of different Acts (lex posterior / express reference), Lean first"),
    "P1-compound": (5, "membership-changing subtitle replacement (sections the new subtitle omits end), Lean first, with the guard's historical membership"),
    "application": (1, "per refused instruction: establish that it does not apply as read (manual adjudication of one refusal)"),
    "source": (2, "source-level hold: the record's source provenance"),
}


def mechanism(M, r):
    """the mechanism that would resolve a root, whether admissible evidence for the needed fact
    exists in the data directory now, and the evidence source (or why none exists)"""
    k, cls = r["kind"], set(r["classes"])
    reasons = set((r.get("hold") or {}).get("reasons") or [])
    if k == "O":
        if r["origin"] == "base":
            return ("P4-base-typography", "theoretical",
                    "base gazette issue PDF (mk) exists, but the typography calibration failed in Phase 2.2 (no admissible rule); "
                    "consensus constraints did not decide it")
        lv = r.get("layout")
        if lv == "decided":
            return ("P4-payload-lines", "achievable-with-calibration",
                    "the amending Act's gazette view sets the disputed words on their own line (block break / one line); "
                    "the block width is calibrated on the base view only, per-issue calibration needed")
        return ("P4-payload-lines", "theoretical",
                f"gazette view layout does not decide the dispute ({lv}); no other independent constraint applies")
    if k == "R":
        code = r.get("refusal")
        if code == "compound":
            return ("P1-compound", "achievable-needs-semantics" if r["worlds"] else "theoretical",
                    "the instrument re-enacts a subtitle whose payload omits a section the subtitle heads; the engine has "
                    "no membership-changing compound replacement (unsupported semantics); text from the gazette")
        if code in ("label", "boundary", "membership", "anchor"):
            if not r["worlds"]:
                return ("P1-lines", "theoretical", "the payload was not found in the instrument's gazette view")
            if r.get("qgap"):
                return ("P1-qgap", "achievable-needs-semantics",
                        "gazette view line structure (labels at line starts) + the drafting convention p) r); "
                        "the splitter's sequence rule has no q) gap (unsupported semantics)")
            return ("P1-lines", "achievable", "gazette view line structure of the instrument (labels at line starts)")
        if code in ("occurrence", "absent", "context", "exists", "state"):
            return ("application", "theoretical",
                    f"refusal `{code}`: no independent evidence that the instruction does not apply as read (or of a corrected reading)")
        return ("application", "theoretical", f"refusal `{code}`")
    if k == "Q":
        return ("same-date-order", "achievable-needs-semantics",
                "promulgation order and the later Act's wording are in the corpus; the engine has no ordering rule (unsupported semantics)")
    if k == "H":
        if "inventory_mth" in cls:
            if reasons & {"pre_payload_repair", "pre_payload_join"} and not reasons & {"pre_target_commencement"}:
                return ("P3-payload", "achievable", "TV/2012/86 gazette view: the inventory's quotation-boundary payload")
            if "pre_target_commencement" in reasons and reasons & {"pre_payload_repair"}:
                return ("P3-time", "theoretical",
                        "Mth. 85. § (10): target in a section 85. § (47) postpones and payload repair; the postponed commencement is held")
            return ("P3-payload", "achievable", "TV/2012/86 gazette view (inventory)")
        if derived(r):
            return ("P1-compound", "theoretical", "operation derived by the compound-split oracle")
        view = M.view(r["instrument"]) is not None
        ms, ev, verdict = [], [], "achievable" if view else "theoretical"
        if "source" in cls:
            ms.append("source")
            ev.append("pre_source hold: the record's source is not established")
            verdict = "theoretical"
        if "inventory_other" in cls:
            ms.append("P2-inventory")
            ev.append("the amending Act's gazette view (provision classification)")
        if "identity" in cls:
            ms.append("P2-identity")
            ev.append("the instrument's own text names the target (the verifier left it unread / no witness)")
        if "payload" in cls:
            ms.append("P2-payload")
            ev.append("the instrument's gazette view (quotation boundaries)")
        if "commencement" in cls:
            if r.get("effective") is None or (r.get("commences") or {}).get("kind") == "conditional":
                ms.append("P2-conditional")
                c = CONDITIONAL.get(r["instrument"])
                ev.append(c or "conditional commencement; no instrument in the data directory found that fixes the condition")
                if not c:
                    verdict = "missing-evidence"
            else:
                ms.append("P2-time")
                ev.append("the instrument's commencement provision (gazette view)")
        if ms:
            return ("+".join(sorted(ms)), verdict, "; ".join(ev))
    return ("unassigned", "theoretical", "")


def derived(r):
    return bool(r.get("derived_from"))


# conditional commencements whose condition an instrument in the data directory fixes
CONDITIONAL = {
    "TV/2021/130": "H/2022/ME/30 (2022-094/16), the Prime Minister's determination under TV/2021/130 104. § (6): "
                   "the commencement condition (end of the 27/2021. (I. 29.) Korm. emergency) occurred on 2022-06-01 for "
                   "subtitles 39-41 among others; corroborated by R/2022/KORM/181 (2022-085/02), in force 2022-06-01",
    "TV/2022/5": "H/2022/ME/30 (2022-094/16), b): TV/2022/5 commences on 2022-06-01 (its 118. § (5) determination)",
}


def mech_of_root(M, rid):
    r = M.roots[rid]
    if "mech" not in r:
        if r["kind"] == "O" and r["origin"] == "payload":
            r["layout"] = payload_layout(M, r)
        if r["kind"] == "R" and r["worlds"] == ["lines"]:
            raw = view_payload(M.ev[r["event"]]["new"], M.view(r["instrument"], (M.ev[r["event"]].get("provenance") or {}).get("file")) or "") \
                or view_payload(M.ev[r["event"]]["new"], M.view(r["instrument"]) or "")
            r["qgap"] = bool(raw) and q_gap(raw) != raw
        m, v, src = mechanism(M, r)
        r.update({"mech": m, "verdict": v, "evidence": src, "cost_basis": MECH.get(m, (None, ""))[1]})
    return r["mech"]


def payload_layout(M, r):
    """does the amending Act's gazette view decide a payload dispute under the engine's own
    block rule? (the event's payload re-read with the view's lines, split, the top's ownership)"""
    import mt_p22_own_breakdown as OB
    e = M.ev.get(r["event"])
    if not e or not e.get("new"):
        return "no-payload"
    t = lines_text(M, e)
    if t is None:
        return "not-in-view"
    d = tempfile.mkdtemp(prefix="cik-p23lay-", dir=M.tmp)
    try:
        ev2 = dict(e, new=t, certain=True, blockers=[])
        os.makedirs(os.path.join(d, "s"))
        ep = a3_engine_config.layout(d).events
        with open(ep, "w", encoding="utf-8") as f:
            for x in M.events:
                f.write(json.dumps(ev2 if x["id"] == e["id"] else x, ensure_ascii=False, sort_keys=True) + "\n")
        bp = os.path.join(d, "base.json")
        with open(bp, "w", encoding="utf-8") as f:
            json.dump(M.base, f, ensure_ascii=False)
        pp = os.path.join(d, "p.jsonl")
        r = subprocess.run([M.engine, "--base", bp, "--events", ep, "--out", os.path.join(d, "s"), "--date", FINAL,
                            "--payloads", pp], capture_output=True)
        if r.returncode == 0:  # the payloads of a run the witness check accepts
            _G.open_states(os.path.join(d, "s"), ep, engine=M.cfg, unsealed=True)
        P = {x["id"]: x for x in jlines(pp)}
        p = P.get(e["id"])
        if not p or p.get("refusal"):
            return "refused-when-re-read"
        run = type("R", (), {})()
        run.name, run.payloads, run.events = "lay:" + r["rid"], {e["id"]: p}, {e["id"]: ev2}
        run.targets = M.final.targets
        comps = OB.payload_comps(run, e["id"])
        return "undecided" if any(c["top"] == r["top"] for c in comps) else "decided"
    finally:
        shutil.rmtree(d, ignore_errors=True)


# ---- analysis -------------------------------------------------------------------------------

STATIC_GROUPS = [
    ("Non-Mth. inventory holds only", lambda c: c == {"inventory_other"}),
    ("Mth. holds only", lambda c: c == {"inventory_mth"}),
    ("Structural refusals only", lambda c: c == {"structural"}),
    ("Ownership only", lambda c: c == {"ownership"}),
    ("Mth. + non-Mth. inventory (± ownership)", lambda c: {"inventory_mth", "inventory_other"} <= c <= {"inventory_mth", "inventory_other", "ownership"}),
    ("Mth. + ownership", lambda c: c == {"inventory_mth", "ownership"}),
    ("Ownership + structural", lambda c: c == {"ownership", "structural"}),
    ("Commencement-identity + non-Mth. inventory (± payload, application)",
     lambda c: "inventory_other" in c and c & {"commencement", "identity"} and c <= {"commencement", "identity", "inventory_other", "payload", "application"}),
    ("Payload (C), alone or with structural/ownership", lambda c: "payload" in c and c <= {"payload", "structural", "ownership", "inventory_other"}),
    ("Other (application, same-date, source)", lambda c: True),
]
P4SET = ("P1", "P2", "P3", "P4")


def static_group(c):
    c = set(c)
    for name, f in STATIC_GROUPS:
        if f(c):
            return name
    return "Other"


def analyse(M, pop, att, suff, rob, singles, a):
    U = M.units
    for rid in list(M.roots):
        mech_of_root(M, rid)
    roots = M.roots
    fan = collections.Counter(r for u in U for r in att[u]["roots"])
    # every root seen in a sufficient set or a trace
    in_sets = collections.Counter(r for u in U for f in suff[u]["sets"] for r in f)
    allr = sorted(set(fan) | set(in_sets))
    unit_sets = {u: [frozenset(f) for f in suff[u]["sets"]] for u in U}

    def D(S):
        return rob(S)["ok"] & set(U)
    # sole and in-combination gains per root
    ALL = frozenset(r for r in allr if roots[r]["worlds"])
    d_all = D(ALL)
    gains = {}
    for r in allr:
        sole = D({r}) if roots[r]["worlds"] else set()
        comb = d_all - D(ALL - {r}) if r in ALL else set()
        gains[r] = {"static_units": fan.get(r, 0), "in_sufficient_sets": in_sets.get(r, 0),
                    "sole": len(sole), "sole_units": sorted(sole), "combination_loss": len(comb),
                    "combination_units": sorted(comb)}
    # cause classes
    pc = collections.defaultdict(set)
    for r in allr:
        pc[roots[r]["pclass"]].add(r)
    cls_gain = {}
    for c, rs in sorted(pc.items()):
        rs = frozenset(x for x in rs if roots[x]["worlds"])
        cls_gain[c] = {"roots": len(pc[c]), "sole": len(D(rs)) if rs else 0,
                       "combination_loss": len(d_all - D(ALL - rs)) if rs else 0}
    p_union = frozenset(r for r in ALL if roots[r]["pclass"] in P4SET)
    combos_p = {}
    for k in range(1, 5):
        for cmb in itertools.combinations(P4SET, k):
            rs = frozenset(r for r in ALL if roots[r]["pclass"] in cmb)
            combos_p["+".join(cmb)] = len(D(rs)) if rs else 0
    # per-unit classification
    cls_units = {}
    for u in U:
        fam = unit_sets[u]
        pcs = [frozenset(roots[r]["pclass"] for r in f) for f in fam]
        if not fam:
            cat = "no sufficient set (oracle)"
        elif any(len(p) == 1 and next(iter(p)) in P4SET for p in pcs):
            cat = min(next(iter(p)) for p in pcs if len(p) == 1 and next(iter(p)) in P4SET)
        elif any(p <= set(P4SET) for p in pcs):
            cat = "combination " + "+".join(sorted(min((p for p in pcs if p <= set(P4SET)), key=lambda x: (len(x), sorted(x)))))
        else:
            cat = "outside P1-P4"
        outside = None
        if cat in ("outside P1-P4", "no sufficient set (oracle)"):
            outside = residual(M, u, fam, att[u])
        cls_units[u] = {"class": cat, "static_group": static_group(att[u]["classes"]),
                        "sets_pclasses": [sorted(p) for p in pcs], "residual": outside}
    # achievable vs theoretical
    ach = {r for r in allr if roots[r]["verdict"] in ("achievable",)}
    ach_c = {r for r in allr if roots[r]["verdict"].startswith("achievable")}
    D_ach = D(frozenset(r for r in ach if roots[r]["worlds"]))
    D_achc = D(frozenset(r for r in ach_c if roots[r]["worlds"]))
    # optimisation over mechanisms (achievable roots only, and the theoretical frontier)
    def root_mechs(filter_):
        return {r: set(roots[r]["mech"].split("+")) for r in allr if filter_(roots[r]) and roots[r]["mech"] != "unassigned"}
    cost = {m: c for m, (c, _) in MECH.items()}
    target = 177 if M.name == "A" else max(0, int(0.95 * (len(U) + sum(1 for x in pop.values() if x["changed"] and x["status"] == "det")) + 0.999999)
                                           - sum(1 for x in pop.values() if x["changed"] and x["status"] == "det"))
    opt = {}
    for name, flt in (("achievable", lambda r: r["verdict"] == "achievable"),
                      ("achievable+semantics+calibration", lambda r: r["verdict"].startswith("achievable")),
                      ("theoretical", lambda r: True)):
        rm = root_mechs(flt)
        o, fr = min_cost_cover(unit_sets, rm, {m: cost.get(m, 5) for m in set().union(*rm.values())}, target)
        for x in fr + (o or []):
            S = frozenset(r for r, ms in rm.items() if ms <= set(x["mechanisms"]) and roots[r]["worlds"])
            x["D_engine"] = len(D(S)) if S else 0
        best = max(fr, key=lambda x: (x["D_engine"], -x["cost"])) if fr else {"cost": 0, "D": 0, "D_engine": 0, "mechanisms": []}
        opt[name] = {"target": target, "feasible_by_sets": bool(o),
                     "feasible_by_engine": any(x["D_engine"] >= target for x in fr + (o or [])),
                     "optimum": o, "frontier": fr, "best": best,
                     "root_mechanisms": {r: sorted(ms) for r, ms in rm.items()}}
    det0 = sum(1 for x in pop.values() if x["changed"] and x["status"] == "det")
    n0 = det0 + len(U)
    out = {"mode": M.name, "population": {"determined": det0, "units": n0, "undetermined": len(U)},
           "all_roots_resolved": {"D": len(d_all), "how": rob(ALL)["how"], "excluded_worlds": len(rob(ALL)["excluded"]),
                                  "violations": rob(ALL)["violations"]},
           "union_P1_P4": {"D": len(D(p_union)), "units": sorted(D(p_union))}, "pclass_combinations": combos_p,
           "class_gains": cls_gain, "root_gains": gains, "classification": cls_units,
           "achievable": {"strict": {"roots": sorted(ach), "D": len(D_ach)},
                          "with_semantics_or_calibration": {"roots": sorted(ach_c), "D": len(D_achc)}},
           "optimisation": opt}
    return out


def residual(M, u, fam, at):
    """why a provision lies outside P1-P4: the residual roots of its cheapest sufficient set
    and the category of each"""
    best = min(fam, key=lambda f: (sum(1 for r in f if M.roots[r]["pclass"] not in P4SET), len(f))) if fam else \
        frozenset(at["roots"])
    out = []
    for r in sorted(best):
        x = M.roots[r]
        if x["pclass"] in P4SET:
            continue
        out.append({"root": r, "pclass": x["pclass"], "mechanism": x.get("mech"), "verdict": x.get("verdict"),
                    "category": category(x), "evidence": x.get("evidence")})
    return out


def category(x):
    if x.get("verdict") == "missing-evidence":
        return "missing evidence"
    cats = [CATEGORY.get(m, "deferred engineering") for m in (x.get("mech") or "").split("+")]
    for c in ("fundamental source limitation", "missing evidence", "unsupported semantics", "deferred engineering"):
        if c in cats:
            return c
    return "deferred engineering"


CATEGORY = {
    "P1-compound": "unsupported semantics",
    "P2-identity": "deferred engineering",
    "P2-time": "deferred engineering",
    "P2-payload": "deferred engineering",
    "P2-conditional": "deferred engineering",
    "same-date-order": "unsupported semantics",
    "application": "missing evidence",
    "source": "missing evidence",
    "P1-qgap": "unsupported semantics",
}


def exclusive(data, stages, pops):
    """item 7: popcompare's mode-exclusive determinations, each with the losing side's cause"""
    pc = jload(os.path.join(data, "eval/a3/p23/pre/popcompare.json"))
    rf = os.path.join(data, "eval/a3/p22/runs-final")
    st = {m: vrun(f"{rf}/p22int-{m}").state(FINAL) for m in "AC"}
    out = {}

    def cause(m, u):
        S = stages[m]
        at = S["att"].get(u)
        if at is None:
            return {"status": pops[m]["pop"].get(u, {}).get("status")}
        roots = S["roots"]
        rs = sorted(at["roots"])
        return {"roots": rs, "pclasses": sorted({roots[r]["pclass"] for r in rs}),
                "mechanisms": sorted({roots[r].get("mech") for r in rs}),
                "summary": sorted({describe(roots[r]) for r in rs}),
                "sufficient_sets": S["suff"][u]["sets"]}
    for key, lose in (("P22_only_A", "C"), ("P22_only_C", "A")):
        rows = {}
        for u in pc[key]:
            rows[u] = {"losing_side": lose, "winner_status": pops["A" if lose == "C" else "C"]["pop"][u]["status"],
                       **cause(lose, u)}
        out[key] = rows
    mm = {}
    for u in pc["P22_live_mismatch"]:
        a, c = st["A"].get(u.split("#")[0]), st["C"].get(u.split("#")[0])
        f = (lambda s: None if s is None else {"state": s["state"], "determined": s["determined"],
                                                "blockers": sorted({(b["code"], b.get("event") or b.get("top") or "") for b in s["blockers"]})})
        mm[u] = {"A": f(a), "C": f(c), "A_status": pops["A"]["pop"][u]["status"], "C_status": pops["C"]["pop"][u]["status"]}
    out["P22_live_mismatch"] = mm
    agg = {}
    for key in ("P22_only_A", "P22_only_C"):
        agg[key] = dict(collections.Counter(" + ".join(r.get("summary") or [r.get("status") or "?"]) for r in out[key].values()))
    out["aggregate"] = agg
    return out


def census_ac(data):
    """A4: the units both modes determine (changed, 2026-12-31) compared exactly at every grid
    date where both determine them: wording, structure, existence, temporal state"""
    from mt_phase2_samples import MAIN
    rf = os.path.join(data, "eval/a3/p22/runs-final")
    pc = jload(os.path.join(data, "eval/a3/p23/pre/popcompare.json"))
    popA, _ = population(data, vrun(f"{rf}/p22int-A").state(FINAL))
    popC, _ = population(data, vrun(f"{rf}/p22int-C").state(FINAL))
    common = sorted(u for u in popA if popA[u]["changed"] and popA[u]["status"] == "det" and popC[u]["status"] == "det")

    def w(x):
        return " ".join(x.split()) if isinstance(x, str) else x

    def kids(S, a):
        return sorted(x for x in S if x.startswith(a + " ") and " " not in x[len(a) + 1:].strip()
                      and S[x]["state"] not in DEAD) if a.startswith("§") else None
    rows, dates_compared = [], collections.Counter()
    for d in MAIN:
        SA = vrun(f"{rf}/p22int-A").state(d)
        SC_ = vrun(f"{rf}/p22int-C").state(d)
        for unit in common:
            a = unit.split("#")[0]
            x, y = SA.get(a), SC_.get(a)
            if x is None and y is None:
                continue
            if x is None or y is None:
                rows.append({"unit": unit, "date": d, "field": "presence", "A": x is not None, "C": y is not None})
                continue
            title = unit.endswith("#title")
            dx = x["own_determined"] if title else x["determined"]
            dy = y["own_determined"] if title else y["determined"]
            if not (dx and dy):
                continue
            dates_compared[d] += 1
            diffs = []
            for f in ("state", "existence_determined", "kind"):
                if x.get(f) != y.get(f):
                    diffs.append((f, x.get(f), y.get(f)))
            if not title and w(x["text"]) != w(y["text"]):
                diffs.append(("text", x["text"], y["text"]))
            elif not title and x["text"] != y["text"]:
                diffs.append(("text_whitespace_only", x["text"], y["text"]))
            if x["own_determined"] and y["own_determined"]:
                if w(x["own_text"]) != w(y["own_text"]):
                    diffs.append(("own_text", x["own_text"], y["own_text"]))
                if w(x.get("title")) != w(y.get("title")):
                    diffs.append(("title", x.get("title"), y.get("title")))
            if x.get("in_force_determined") and y.get("in_force_determined") and x.get("in_force") != y.get("in_force"):
                diffs.append(("in_force", x.get("in_force"), y.get("in_force")))
            if x.get("in_force_determined") != y.get("in_force_determined"):
                diffs.append(("in_force_determined", x.get("in_force_determined"), y.get("in_force_determined")))
            if not title and kids(SA, a) != kids(SC_, a):
                diffs.append(("children", kids(SA, a), kids(SC_, a)))
            if x.get("history") != y.get("history"):
                diffs.append(("history", x.get("history"), y.get("history")))
            for f, va, vc in diffs:
                rows.append({"unit": unit, "date": d, "field": f, "A": va, "C": vc})
    by = collections.Counter(r["field"] for r in rows)
    units = collections.defaultdict(set)
    for r in rows:
        units[r["field"]].add(r["unit"])
    return {"common_units": len(common), "unit_dates_compared": sum(dates_compared.values()),
            "by_date": dict(dates_compared), "disagreements_by_field": dict(by),
            "units_by_field": {k: sorted(v) for k, v in units.items()}, "rows": rows,
            "popcompare_both": pc["AvsC/P22"].get("det|det")}


def covers(t, a):
    """target t covers unit address a (a is t, under t, or t under a)"""
    t = re.sub(r"^alcim:", "alcím:", t)
    return a == t or a.startswith(t + " ") or t.startswith(a + " ")


def ev_targets(e):
    ts = e.get("targets") if "targets" in e else [e.get("target")]
    out = []
    for t in ts or []:
        if isinstance(t, dict):
            out += [t["from"], t["to"]]
        elif t:
            out.append(t)
    return out


def differential(data, stages):
    """A1-A3: the A/C differential on fixed populations, each exclusive determination classified
    by its causal mechanism on the losing side, with evidence"""
    rf = os.path.join(data, "eval/a3/p22/runs-final")
    pc = jload(os.path.join(data, "eval/a3/p23/pre/popcompare.json"))
    ev = {m: vrun(f"{rf}/p22int-{m}").events() for m in "AC"}
    evid = {m: {e["id"]: e for e in ev[m]} for m in "AC"}
    stt = {m: vrun(f"{rf}/p22int-{m}").state(FINAL) for m in "AC"}

    def acting(m, a):
        return {e["id"]: e for e in ev[m] if e["op"] != "COMMENCE" and any(covers(t, a) for t in ev_targets(e))
                and (e.get("effective") or "0000") <= FINAL}

    def brief(e, m):
        bl = [b.get("code") for b in e.get("blockers") or []]
        return {"id": e["id"], "instrument": e["instrument"], "carrier": (e.get("provenance") or {}).get("carrier"),
                "op": e["op"], "targets": ev_targets(e), "effective": e.get("effective"), "certain": e.get("certain"),
                "has_text": bool(e.get("new")), "blockers": bl}
    out = {}
    for key, lose in (("P22_only_A", "C"), ("P22_only_C", "A")):
        win = "A" if lose == "C" else "C"
        S = stages[lose]
        rows = {}
        for u in pc[key]:
            a = u.split("#")[0]
            at = S["att"].get(u) or {"roots": {}}
            roots = {r: S["roots"][r] for r in at["roots"]}
            la, wa = acting(lose, a), acting(win, a)
            inst_l = {e["instrument"] for e in la.values()}
            inst_w = {e["instrument"] for e in wa.values()}
            prim, sec, notes = classify_case(lose, roots, la, wa, evid[lose], inst_l, inst_w, a)
            row = {"losing_side": lose, "primary": prim, "secondary": sec, "notes": notes,
                   "losing_state": {k: (stt[lose].get(a) or {}).get(k) for k in ("state", "determined", "blockers")},
                   "winning_state": {k: (stt[win].get(a) or {}).get(k) for k in ("state", "determined")},
                   "losing_roots": [describe(r) for r in roots.values()],
                   "losing_events": [brief(e, lose) for e in la.values()],
                   "winning_events": [brief(e, win) for e in wa.values()],
                   "instruments_only_losing": sorted(inst_l - inst_w), "instruments_only_winning": sorted(inst_w - inst_l)}
            if lose == "A":
                row["automatic_recovery"] = auto_recovery(roots)
            else:
                row["c_undetermination"] = c_verdict(roots, prim)
            rows[u] = row
        out[key] = rows
    for key in ("P22_only_A", "P22_only_C"):
        out[key + "_primary"] = dict(collections.Counter(r["primary"] for r in out[key].values()))
    out["P22_only_C_automatic"] = dict(collections.Counter(r["automatic_recovery"]["verdict"] for r in out["P22_only_C"].values()))
    out["P22_only_A_c_verdict"] = dict(collections.Counter(r["c_undetermination"]["verdict"] for r in out["P22_only_A"].values()))
    out["fixed_populations"] = {"live_in_A_or_C": pc["AvsC/P22"], "live_in_all_six": pc["fixed_live_in_all"]["changed"]}
    return out


def classify_case(lose, roots, la, wa, evl, inst_l, inst_w, addr=None):
    """one primary and secondary causal class for an exclusive determination, from the losing
    side's roots and the two sides' events on the unit"""
    sec, notes = [], []
    kinds = {r["kind"] for r in roots.values()}
    cls = set().union(*[set(r["classes"]) for r in roots.values()]) if roots else set()
    if inst_w - inst_l:
        sec.append("missing extraction")
        notes.append("instruments acting on the unit only on the winning side: " + ", ".join(sorted(inst_w - inst_l)))
    tl = {(e["instrument"], tuple(sorted(ev_targets(e)))) for e in la.values()}
    tw = {(e["instrument"], tuple(sorted(ev_targets(e)))) for e in wa.values()}
    if any(i in inst_w and (i, t) not in tw for i, t in tl):
        sec.append("different operation granularity")
    def reach(r):
        ts = [t.split("–")[0] for t in (r.get("targets") or [])] + ([r["top"]] if r.get("top") else [])
        return addr is not None and any(covers(t, addr) for t in ts)
    if roots and addr and not any(reach(r) for r in roots.values()):
        # no root acts on the unit, an ancestor or a descendant: the hold reaches it through
        # the grouping of operations into instructions (C: atomic_union over a ledger
        # instruction) or through propagation
        kind = "different atomicity constraints" if lose == "C" else "different uncertainty propagation"
        sub, _, nts = classify_case(lose, roots, la, wa, evl, inst_l, inst_w, None)
        notes.append("no losing-side root acts on the unit or its subtree; the roots: " +
                     "; ".join(sorted({describe(r) for r in roots.values()})))
        return kind, sorted(set(sec + [sub]) - {kind}), notes + nts
    if lose == "C":
        ph = [r for r in roots.values() if r["kind"] == "H" and "payload" in r["classes"]]
        if ph and addr and not any(covers(t.split("–")[0], addr) for r in ph for t in r.get("targets") or []):
            prim = "different atomicity constraints"
            sec.append("missing extraction")
            notes.append("the unit's own operation is not held: a ledger operation without payload words elsewhere in the same "
                         "ledger instruction (" + ", ".join(sorted({f"{r.get('instrument')} {r.get('carrier')} -> {','.join(r.get('targets') or [])}" for r in ph}))
                         + ") holds the whole instruction (atomic_union); the automatic path's instructions are per provision")
        elif ph:
            prim = "missing extraction"
            notes.append("ledger operation without payload words (payload head ambiguous or join undecided); the automatic record carries the words")
        elif any(r["kind"] == "R" and r.get("refusal") == "compound" for r in roots.values()):
            prim = "different atomicity constraints"
            notes.append("compound subtitle re-enactment refused (payload omits a section the subtitle heads); A holds the same event on time instead")
        elif any(r["kind"] == "R" and r.get("refusal") in ("label", "boundary") for r in roots.values()):
            prim = "different payload interpretation"
            notes.append("the ledger payload is refused by the splitter (label sequence / boundary) where the automatic payload applies")
        elif "O" in kinds:
            prim = "different payload interpretation"
            notes.append("payload ownership disputed in the ledger's single-line payload; the automatic payload's split differs")
        elif "Q" in kinds:
            prim = "different uncertainty propagation"
        else:
            prim = "other"
    else:
        if any(r["kind"] == "H" and r.get("effective") is None for r in roots.values()):
            prim = "missing temporal evidence"
        elif "inventory_mth" in cls:
            prim = "ledger-specific evidence"
            notes.append("Mth. change held by the automatic inventory (payload repair / postponed timing); the ledger supplies the adjudicated operation")
        elif cls & {"inventory_other", "identity", "commencement"} and "H" in kinds:
            prim = "ledger-specific evidence" if "inventory_other" in cls else "missing temporal evidence"
            if "commencement" in cls:
                sec.append("missing temporal evidence")
            notes.append("held for unclassified provision / unread target or time; the ledger adjudicates the provision")
        elif any(r["kind"] == "R" and r.get("refusal") in ("label", "compound", "boundary") for r in roots.values()):
            prim = "different payload interpretation"
            notes.append("automatic payload refused by the splitter; the ledger payload applies")
        elif any(r["kind"] == "R" for r in roots.values()):
            prim = "different payload interpretation"
            notes.append("application refusal (" + ",".join(sorted({r.get('refusal') for r in roots.values() if r['kind'] == 'R'})) + ") of the automatic reading")
        elif "O" in kinds:
            prim = "different payload interpretation"
            notes.append("ownership disputed on the automatic side (base or payload split)")
        elif "Q" in kinds:
            prim = "different uncertainty propagation"
        elif "source" in cls:
            prim = "other"
            notes.append("source-provenance hold (pre_source) on the automatic record")
        else:
            prim = "other"
    if any(r["kind"] in "R" and r.get("refusal") == "uncertain_input" for r in roots.values()):
        sec.append("different uncertainty propagation")
    return prim, sorted(set(sec) - {prim}), notes


def auto_recovery(roots):
    """C-only: recoverable automatically from primary evidence (no ledger)?"""
    vs = [r.get("verdict") for r in roots.values()]
    srcs = sorted({f"{r.get('mech')}: {r.get('evidence')}" for r in roots.values()})
    if vs and all(v == "achievable" for v in vs):
        v = "yes"
    elif any(v and v.startswith("achievable") for v in vs):
        v = "partly"
    else:
        v = "no"
    return {"verdict": v, "sources": srcs}


def c_verdict(roots, prim=None):
    """A-only: is C's undetermination justified, unnecessary conservatism, or a ledger-path defect?"""
    reasons = []
    v = "justified"
    if prim == "different atomicity constraints":
        v = "unnecessary conservatism"
        reasons.append("the unit's own operations are not in doubt: the ledger driver groups a whole amending section "
                       "(e.g. TV/2013/252 § 175 (1)-(34), TV/2018/116 § 11-...) into one instruction (`instruction` "
                       "field), so one held or refused sibling operation holds every unit the instruction touches; the "
                       "instrument's own instructions are its numbered provisions, as the automatic path groups them")
    for r in roots.values():
        if r["kind"] == "H" and "payload" in r["classes"]:
            v = "unnecessary conservatism"
            reasons.append("the ledger path holds an operation whose words the gazette view holds (the automatic record has them): "
                           "the ledger head occurs twice and the path does not use the carrier position to choose; and the "
                           "ledger instruction groups a whole amending section, so the hold reaches every operation in it")
        elif r["kind"] == "R" and r.get("refusal") == "compound":
            reasons.append("compound refusal: engine semantics (no membership-changing subtitle replacement) apply to both modes")
        elif r["kind"] == "R":
            reasons.append(f"engine refusal `{r.get('refusal')}` of the ledger payload")
        elif r["kind"] == "O":
            reasons.append("ownership dispute in the ledger payload under the engine's rule (single-line payload)")
        elif r["kind"] == "Q":
            reasons.append("same-date conflict")
    return {"verdict": v, "reasons": sorted(set(reasons))}


def describe(r):
    m = r.get("mech") or r["pclass"]
    if r["kind"] == "H":
        return f"{m}: held {r.get('instrument')} {r.get('carrier') or ''} {r.get('op')} {','.join(r.get('targets') or [])}".strip()
    if r["kind"] == "R":
        return f"{m}: refused {r.get('refusal')} {r.get('instrument')} {r.get('carrier') or ''} {','.join(r.get('targets') or [])}".strip()
    if r["kind"] == "Q":
        return f"{m}: same-date pair"
    return f"{m}: ownership {r.get('top')} ({r.get('origin')})"


def short(rid, roots):
    r = roots[rid]
    return f"{rid[:2]}{rid[2:12]} {describe(r)}"


def tables(out):
    """summary.md and graph.json from the analysis files"""
    L = ["# A3 Phase 2.3 W5 (dep): generated tables", ""]
    graph = {"version": "cik-a3-p23-dep-graph/1", "modes": {}}
    for m in "AC":
        p = os.path.join(out, f"analysis-{m}.json")
        if not os.path.exists(p):
            continue
        an, st = unlabelled_inputs(jload(p), p), unlabelled_inputs(jload(os.path.join(out, f"stage-{m}.json")), m)
        roots, att, suff = st["roots"], st["att"], st["suff"]
        pop = an["population"]
        L += [f"## Mode {m}", "", f"Population: {pop['determined']}/{pop['units']} determined, {pop['undetermined']} undetermined.", ""]
        sts = collections.Counter(x["status"] for x in suff.values())
        L += [f"Sufficient set found by counterfactual search: {sts.get('sufficient', 0)}; none: {sts.get('insufficient', 0)}.",
              f"All roots resolved together: D = {an['all_roots_resolved']['D']} ({an['all_roots_resolved']['how']}); "
              f"union of P1-P4 roots: D = {an['union_P1_P4']['D']}.", ""]
        L += ["### Static groups (traced root classes) and counterfactual classification", "",
              "| Static group | Units |", "| --- | ---: |"]
        for k, v in collections.Counter(x["static_group"] for x in an["classification"].values()).most_common():
            L.append(f"| {k} | {v} |")
        L += ["", "| Counterfactual class | Units |", "| --- | ---: |"]
        for k, v in collections.Counter(x["class"] for x in an["classification"].values()).most_common():
            L.append(f"| {k} | {v} |")
        res = collections.Counter()
        for x in an["classification"].values():
            for y in x["residual"] or []:
                res[(y["category"], y["mechanism"])] += 1
        if res:
            L += ["", "Residual roots of the provisions outside P1-P4 (provision-root pairs):", "",
                  "| Category | Mechanism | Pairs |", "| --- | --- | ---: |"]
            for (c, mm), v in res.most_common():
                L.append(f"| {c} | {mm} | {v} |")
        L += ["", "### Cause classes: marginal gain", "", "| P-class | Roots | Sole D | Loss when removed from all |",
              "| --- | ---: | ---: | ---: |"]
        for c, g in sorted(an["class_gains"].items(), key=lambda kv: -kv[1]["sole"]):
            L.append(f"| {c} | {g['roots']} | {g['sole']} | {g['combination_loss']} |")
        L += ["", "P-class combinations (counterfactual D): " + ", ".join(f"{k} {v}" for k, v in an["pclass_combinations"].items()), ""]
        L += ["### Roots (shared prerequisites first)", "",
              "| Root | P-class | Mechanism | Verdict | Static units | In sets | Sole D | Combination loss | Worlds |",
              "| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |"]
        rg = an["root_gains"]
        for rid in sorted(rg, key=lambda r: (-rg[r]["in_sufficient_sets"], -rg[r]["static_units"], r)):
            r, g = roots[rid], rg[rid]
            L.append(f"| {short(rid, roots)} | {r['pclass']} | {r.get('mech')} | {r.get('verdict')} | {g['static_units']} | "
                     f"{g['in_sufficient_sets']} | {g['sole']} | {g['combination_loss']} | {','.join(r['worlds']) or '-'} |")
        L += ["", "### Theoretical and achievable recovery", "",
              f"- achievable now (evidence and semantics in place): D = {an['achievable']['strict']['D']}",
              f"- achievable with a semantic extension or a per-issue calibration: D = {an['achievable']['with_semantics_or_calibration']['D']}",
              f"- theoretical (every root resolved by the oracle): D = {an['all_roots_resolved']['D']}", ""]
        L += ["### Optimisation", ""]
        for name, o in an["optimisation"].items():
            L.append(f"**{name}** (target D ≥ {o['target']}): feasible by sufficient sets {o['feasible_by_sets']}, by engine "
                     f"{o['feasible_by_engine']}; best engine D {o['best']['D_engine']} at cost {o['best']['cost']} "
                     f"({', '.join(o['best']['mechanisms'])}).")
            if o["optimum"]:
                L.append("Minimum-cost sets: " + "; ".join(f"{x['cost']} d: {', '.join(x['mechanisms'])} (D sets {x['D']}, engine {x['D_engine']})" for x in o["optimum"][:3]))
            L += ["", "| Cost (d) | D (sets) | D (engine) | Mechanisms |", "| ---: | ---: | ---: | --- |"]
            for x in o["frontier"]:
                L.append(f"| {x['cost']} | {x['D']} | {x['D_engine']} | {', '.join(x['mechanisms'])} |")
            L.append("")
        g = {"roots": {rid: {k: roots[rid].get(k) for k in ("kind", "pclass", "classes", "mech", "verdict", "evidence",
                                                           "instrument", "carrier", "op", "targets", "top", "origin", "worlds")}
                       | {"gain": rg.get(rid)} for rid in roots},
             "provisions": {u: {"static_roots": sorted(att[u]["roots"]), "routes": att[u]["routes"],
                                "sufficient_sets": suff[u]["sets"], "class": an["classification"][u]["class"]} for u in att},
             "edges_static": [[r, u] for u in att for r in sorted(att[u]["roots"])],
             "hyperedges_sufficient": [[sorted(f), u] for u in att for f in suff[u]["sets"]]}
        graph["modes"][m] = g
    if os.path.exists(os.path.join(out, "exclusive.json")):
        ex = jload(os.path.join(out, "exclusive.json"))
        L += ["## Mode-exclusive determinations (losing side's cause)", ""]
        for k, v in ex["aggregate"].items():
            L += [f"### {k}", "", "| Cause on the losing side | Units |", "| --- | ---: |"]
            for c, n in sorted(v.items(), key=lambda kv: -kv[1]):
                L.append(f"| {c} | {n} |")
            L.append("")
    jdump(graph, os.path.join(out, "graph.json"))
    with open(os.path.join(out, "summary.md"), "w", encoding="utf-8") as f:
        f.write(_G.text("\n".join(L) + "\n") if _G else "\n".join(L) + "\n")


def open_runs(G, data, names, engine=None):
    """opens (validates) the Phase 2.2 final runs this tool reads"""
    rf = os.path.join(data, "eval/a3/p22/runs-final")
    for n in names:
        p = os.path.realpath(guard(f"{rf}/{n}"))
        RUNS[p] = G.open(p, engine=engine if "noconsensus" in n else None)


def main(argv):
    global _G
    pre = argparse.ArgumentParser(add_help=False)
    a3_engine_config.add_legacy_argument(pre)
    la, argv = pre.parse_known_args(argv)
    _G = a3_engine_config.guard("mt_p23_dep", la)
    if argv and argv[0] in ("census", "differential"):
        data = argv[1] if argv[0] == "census" else os.path.realpath(os.path.join(argv[1], "../../../../.."))
        open_runs(_G, data, ["p22int-A", "p22int-C"])
        _G.ready()
    elif argv and argv[0] == "tables":
        _G.ready()
    if argv and argv[0] == "census":
        r = census_ac(argv[1])
        jdump(r, os.path.join(argv[1], "eval/a3/p23/dep/work/census-ac.json"))
        print(json.dumps({k: v for k, v in r.items() if k not in ("rows", "units_by_field")}, ensure_ascii=False))
        return
    if argv and argv[0] == "differential":
        out = argv[1]
        stages = {m: unlabelled_inputs(jload(os.path.join(out, f"stage-{m}.json")), m) for m in "AC"}
        r = differential(os.path.realpath(os.path.join(out, "../../../../..")), stages)
        jdump(r, os.path.join(out, "differential.json"))
        print(json.dumps({k: v for k, v in r.items() if not k.startswith("P22_only_") or k.endswith(("_primary", "_automatic", "_verdict"))}, ensure_ascii=False))
        return
    if argv and argv[0] == "tables":
        tables(argv[1])
        return
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run"])
    ap.add_argument("--data", required=True)
    ap.add_argument("--engine", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tmp", default=None)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--mode", action="append", default=[])
    a = ap.parse_args(argv)
    guard(a.out)
    modes = a.mode or ["A", "C"]
    open_runs(_G, a.data, sorted({"p22int-A", "p22int-C"} | {f"p22int-{m}" for m in modes}
                                 | {f"p22int-noconsensus-{m}" for m in modes}), engine=a.engine)
    _G.ready()
    os.makedirs(a.out, exist_ok=True)
    a.tmp = a.tmp or tempfile.mkdtemp(prefix="cik-p23dep-")
    os.makedirs(a.tmp, exist_ok=True)
    rf = os.path.join(a.data, "eval/a3/p22/runs-final")
    a_events = vrun(f"{rf}/p22int-A").events()
    pool = cf.ThreadPoolExecutor(a.jobs)
    report = {}
    for name in modes:
        M, pop, att = setup(name, a, a_events)
        M.load_cache(os.path.join(a.out, f"cache-{name}.jsonl"))
        rob = Robust(M, pool)
        singles = {}
        for rid in sorted(M.roots):
            cs, _ = combos(M, {rid})
            if cs:
                singles[rid] = run_world(M, cs[0])
        suff = {}
        for u in M.units:
            suff[u] = search_unit(M, rob, u, att[u]["roots"], singles)
            print(name, u, suff[u]["status"], suff[u]["sets"][:2], file=sys.stderr, flush=True)
        jdump({"roots": M.roots, "att": att, "suff": suff}, os.path.join(a.out, f"stage-{name}.json"))
        report[name] = analyse(M, pop, att, suff, rob, singles, a)
        jdump({"roots": M.roots, "att": att, "suff": suff}, os.path.join(a.out, f"stage-{name}.json"))
        jdump(report[name], os.path.join(a.out, f"analysis-{name}.json"))
        jdump({"units": M.units, "pop": pop}, os.path.join(a.out, f"population-{name}.json"))
    pool.shutdown()
    if set(report) == {"A", "C"}:
        stages = {m: unlabelled_inputs(jload(os.path.join(a.out, f"stage-{m}.json")), m) for m in "AC"}
        pops = {m: jload(os.path.join(a.out, f"population-{m}.json")) for m in "AC"}
        jdump(exclusive(a.data, stages, pops), os.path.join(a.out, "exclusive.json"))
        jdump(differential(a.data, stages), os.path.join(a.out, "differential.json"))


def main_self_test():
    v = "x\n„104. § (1) A napi\nmunka (2) bekezdés\n(2) B”\ny"
    assert find_in_view("104. § (1) A napi munka (2) bekezdés (2) B", v) is not None
    assert view_payload("104. § (1) A napi munka (2) bekezdés (2) B", v).endswith("(2) B")
    assert "\n(2) B" in view_payload("104. § (1) A napi munka (2) bekezdés (2) B", v)
    assert find_in_view("nincs", v) is None
    assert leaf_break("e) a 134. §-ban foglaltaktól nem térhet el.") == ("e) a 134. §-ban", "foglaltaktól nem térhet el.")
    assert leaf_break("e) a 134. §-ban") is None
    assert minimal_sets([{1, 2}, {1}, {3, 4}, {1, 3}]) == [frozenset({1}), frozenset({3, 4})]
    us = {"p": [{"a"}], "q": [{"a", "b"}, {"c"}], "r": [{"d"}]}
    assert covered(us, {"a"}) == {"p"} and covered(us, {"a", "c"}) == {"p", "q"}
    rm = {"a": {"m1"}, "b": {"m2"}, "c": {"m2"}, "d": {"m3"}}
    opt, fr = min_cost_cover(us, rm, {"m1": 1, "m2": 5, "m3": 2}, 2)
    assert opt[0]["mechanisms"] == ["m1", "m3"] and opt[0]["cost"] == 3, opt
    assert fr[0]["D"] == 0 and fr[-1]["D"] == 3
    opt, fr = min_cost_cover({"p": [{"a"}]}, {"a": {"m1", "m2"}}, {"m1": 1, "m2": 1}, 1)
    assert opt[0]["mechanisms"] == ["m1", "m2"], opt
    assert day_after("2020-01-01") == "2020-01-02" and day_after("2020-12-31") == "2021-01-01"
    assert p_class(["structural"], "R") == "P1" and p_class(["inventory_mth"], "H") == "P3"
    assert p_class(["commencement", "identity", "inventory_other"], "H") == "commencement+identity+inventory_other"
    assert guard("/tmp/x") and status("§ 1", None) == "absent"
    print("mt_p23_dep self-test: ok")


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        main_self_test()
        sys.exit(0)
    main(sys.argv[1:])
