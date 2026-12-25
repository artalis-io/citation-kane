#!/usr/bin/env python3
"""A3 Phase 2.3 workstream resid: the machine-readable residual inventory (docs/a3/mt-p23-residual.md,
schema docs/a3/mt-p23-residual-schema.md).

For every undetermined changed provision of a pair of final runs (modes A and C, any head) at the
profile's date, per mode, on the fixed denominators (the profile's reference populations; for the
Mt. at int4, A 510 and C 513) and on their union (the common denominator, 520 at int4):
- the grid dates at which it is undetermined;
- its blocker graph: the engine's blockers traced as mt_p22_own_breakdown's tracer traces them
  (the engine's cik_ap_full_det rule, propagation through uncertain_input, descendants), with the
  intermediate events of every propagation kept as nodes, so a chain reads
  provision -> event whose input was uncertain -> ... -> root;
- its earliest unresolved dependency: the root (held, refused or same-date event; ownership
  dispute) of its chains whose date comes first (an event's effective date, else its promulgation;
  a base dispute is at the base). Ties are an explicit multi-root list, never a choice;
- what resolving it requires: for every root it reaches, the registered route (the registry,
  docs/a3/mt-p23-residual-registry.json): the evidence required, the category (engineering,
  evidence, legal_interpretation, source_acquisition, with the reason) and the route's status
  (implemented, approved-unimplemented, deferred, none-known). A root reached only through an
  event the registry can cut (mode C's point attribution) takes the better of the two. A root the
  registry does not classify is `unclassified` (status none-known): it is listed, never guessed;
- every downstream provision of each root (the transitive closure of the blocker graph);
- provenance: run names, manifests' engine commit and binary digest, configuration records,
  digests of the events, the registry and this tool.

Also the per-root view (root -> required evidence -> affected provisions, counts per mode) and the
counterfactual levels the registry names (a provision counts at a level when every route it needs
is in the level). A level is a ceiling under the identified mechanisms and the available evidence,
not a measurement and not an intrinsic ceiling on reconstruction from the gazette.

**Statute-agnostic.** Nothing here names a statute: the statute profile
(`cik-a3-residual-profile/1`, e.g. docs/a3/mt-p23-residual-profile-mt.json) gives the statute's
instrument, the date, the population rule, each mode's fixed reference population and declared
denominator, and the instrument index. Every run's manifest must record a base text the profile
names, so a profile cannot be applied to another statute's runs. Population rules: `w5-ledger-v2`
(the registered Mt. rule, mt_p23_dep.population) and `reference` (the reference population's changed
flags, statuses from the run), so a new statute needs a profile and, at most, a population rule.

**Cause view** (`cause_view`): residual provisions by category and by independent root cause (a
semantic root key, or the cut event), with roots counted as well as provisions, shared causes (more
than one provision in a mode) and causes binding in both modes explicit, jointly caused provisions listed: for the binding
items, and for what remains outside each counterfactual level.

**Residual conservation** (`diff`): every provision determined in the new inventory and not in the
previous one must have been in the previous residual, and every route it needed there must be
`implemented` in the new inventory's routes; otherwise it is UNRECONCILED. Newly undetermined
provisions and roots whose classification changed are listed. A non-empty unreconciled or newly
undetermined set exits 1.

  mt_p23_residual.py build --data DATA --profile PROFILE --a FINAL_A --c FINAL_C --registry REG
                           --out INV.json [--graph-out GRAPH.json] [--engine ENG] [--index INDEX]
                           [--fixed MODE=POP.json ...] [--check-static MODE=STATIC.json ...]
                           [--previous PREV.json [--diff-out DIFF.json]] [--label L]
  mt_p23_residual.py diff --previous PREV.json --new NEW.json [--out DIFF.json]
  mt_p23_residual.py check INV.json
  mt_p23_residual.py --self-test
  (build takes [--legacy-run REASON])

Every run is read through the run validator (tools/a3_engine_config.py, docs/a3/mt-p23-guard.md).
The inventory holds provision addresses, instrument and carrier designations, blocker codes and
issue ids only: no gazette text. Python standard library only.
"""
import argparse
import collections
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

SCHEMA = "cik-a3-residual/2"
# /2 adds `statute`, `profile` and `cause_view`; every /1 field is unchanged, so `diff` and `check`
# read both (a /1 inventory has no cause view)
ACCEPTED = ("cik-a3-residual/1", SCHEMA)
PROFILE_SCHEMA = "cik-a3-residual-profile/1"
REGISTRY_SCHEMA = "cik-a3-residual-registry/1"
FINAL = "2026-12-31"  # self-test fixtures only; a build takes its date from the profile
STATUSES = ("implemented", "approved-unimplemented", "deferred", "none-known")
CATEGORIES = ("engineering", "evidence", "legal_interpretation", "source_acquisition")
# a binding item's category when several items share the worst status: the hardest first
HARDEST = ("source_acquisition", "legal_interpretation", "evidence", "engineering", "unclassified")
FORBIDDEN = ("/phase2/readers", "/phase2/score", "/p21/eval", "/eval-dev", "/eval-final", "/p23/heldout",
             "/p23/eval")
BASE_DATE = "0000-00-00"
# the fixed population: changed and live (the registered rule: a unit determined dead leaves it)
LIVE = ("det", "undet")
# determined (W5's rule; int3's census): det, or determined dead. `absent` (no state line) is neither
DETERMINED = ("det", "dead")


def fixed_of(g):
    """the fixed population: the reference population given to build (--fixed), else the changed
    live units of this run"""
    if g.get("fixed") is not None:
        return set(g["fixed"])
    return {u for u, s in g["population"].items() if s in LIVE}
UNKNOWN_DATE = "9999-12-31"


def guard_path(p):
    rp = os.path.realpath(p)
    for f in FORBIDDEN:
        if f in rp:
            sys.exit(f"refused: {p} is evaluation truth ({f})")
    return rp


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(p):
    with open(p, "rb") as f:
        return sha_bytes(f.read())


def jload(p):
    with open(guard_path(p), encoding="utf-8") as f:
        return json.load(f)


# ---- semantic keys (stable across heads and modes) ------------------------------------------

def norm_carrier(carrier, instrument):
    """'TV/2013/245 § 71 (1)', '§ 71 (1)', '71. § (1)' -> '§ 71 (1)'"""
    import re
    c = (carrier or "").strip()
    if instrument and c.startswith(instrument):
        c = c[len(instrument):].strip()
    m = re.match(r"^(\d+(?:/[A-Z])?)\. §\s*(.*)$", c)
    if m:
        c = ("§ " + m.group(1) + (" " + m.group(2) if m.group(2) else "")).strip()
    return c


def root_key(info):
    """the root's semantic key: kind|instrument|carrier[|top][|refusal]; base disputes O|base|top"""
    k = info["kind"]
    if k == "O" and info.get("origin") == "base":
        return f"O|base|{info['top']}"
    parts = [k, info.get("instrument") or "?", norm_carrier(info.get("carrier"), info.get("instrument")) or "?"]
    if k == "O":
        parts.append(info.get("top") or "?")
    if k == "R":
        parts.append(info.get("refusal") or "?")
    return "|".join(parts)


def event_key(info):
    return f"E|{info.get('instrument') or '?'}|{norm_carrier(info.get('carrier'), info.get('instrument')) or '?'}"


# ---- the blocker graph from a validated run -------------------------------------------------

def population_of(rule, data, fs, ref):
    """the changed population by the profile's rule: {unit: {changed, status}}"""
    import mt_p23_dep as D
    if rule == "w5-ledger-v2":  # the registered Mt. rule (mt_p23_dep.population: ledger v2's dated operations)
        pop, _ = D.population(data, fs)
        return pop
    if rule == "reference":  # statute-agnostic: the reference population's changed flags, statuses from this run
        if ref is None:
            sys.exit("mt_p23_residual: population rule `reference` needs the mode's fixed reference file")
        return {u: {"changed": x["changed"], "status": D.status(u, fs.get(u.split("#")[0]))} for u, x in ref.items()}
    sys.exit(f"mt_p23_residual: unknown population rule {rule!r}")


def trace_mode(run, mode, data, index, date=FINAL, rule="w5-ledger-v2", ref=None):
    """the blocker graph of one final run at `date`: {units, nodes, edges, population, ...}"""
    import mt_p22_own_breakdown as OB
    import mt_p23_dep as D

    R = OB.Run(run, mode)

    class ChainTracer(OB.Tracer):
        """the shared tracer, with every edge it walks recorded"""

        def __init__(s, r, date):
            super().__init__(r, date)
            s.E = set()
            s.src = []

        def edge(s, a, b, lab):
            s.E.add((a, b, lab))

        def blk_root(s, b, before=None, skip=None, seen=None):
            src = s.src[-1]
            c, ev = b["code"], b.get("event")
            lab = c + (":" + b["refusal"] if b.get("refusal") else "")
            prop = c == "uncertain_input" or (c == "refused" and b.get("refusal") == "uncertain_input")
            if c != "ownership" and prop and ev != skip and not (before is not None and s.r.ev_date(ev) > before):
                s.edge(src, "E:" + ev, lab)
                return s.ev_roots(ev, seen)
            out = super().blk_root(b, before, skip, seen)
            for rk, _ in out:
                s.edge(src, D.rid_of(rk), lab)
            return out

        def ev_roots(s, eid, seen=None):
            if eid in s.memo_ev:
                return s.memo_ev[eid]
            s.src.append("E:" + eid)
            try:
                out = super().ev_roots(eid, seen)
            finally:
                s.src.pop()
            for rk, _ in out:
                if rk[0] == "untraced":
                    s.edge("E:" + eid, D.rid_of(rk), "untraced")
            return out

        def unit_roots(s, addr, title):
            s.src.append("U:" + (addr + "#title" if title else addr))
            try:
                direct = s.unit(addr, title)
            finally:
                s.src.pop()
            return direct

    dates = run.state_dates()
    if date not in dates:
        sys.exit(f"mt_p23_residual: {run.path}: no state at {date}")
    fs = R.state(date)
    pop = population_of(rule, data, fs, ref)
    und = sorted(u for u, x in pop.items() if x["changed"] and x["status"] == "undet")
    T = ChainTracer(R, date)
    classes, direct_roots = {}, {}
    for u in und:
        direct = T.unit_roots(u.split("#")[0], u.endswith("#title"))
        rs = set()
        for _, roots in direct:
            for rk, c in roots:
                rid = D.rid_of(rk)
                rs.add(rid)
                classes.setdefault(rid, (rk, set()))[1].update(c)
        direct_roots[u] = rs
    # per-date status of every population unit (state files read once each)
    und_dates = {u: [] for u in pop}
    for d in dates:
        S = fs if d == date else run.state(d)
        for u in pop:
            if D.status(u, S.get(u.split("#")[0])) == "undet":
                und_dates[u].append(d)
    # nodes
    ev = R.events
    idx = {}
    if index:
        with open(guard_path(index), encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    x = json.loads(line)
                    idx.setdefault(x["key"], x)

    def ev_info(eid):
        e = ev.get(eid) or {}
        prov = e.get("provenance") or {}
        inst = e.get("instrument")
        i = idx.get(inst) or {}
        return {"event": eid, "instrument": inst, "op": e.get("op"),
                "carrier": prov.get("carrier") or prov.get("ledger"),
                "effective": e.get("effective"), "promulgated": e.get("promulgated"),
                "date": R.ev_date(eid) if eid in ev else UNKNOWN_DATE,
                "issue": i.get("issue"), "source_receipt": i.get("source_receipt"),
                "hold": ((e.get("blockers") or [{}])[0] or {}).get("code") if e.get("blockers") else None}
    nodes = {}
    for a, b, _ in T.E:
        for n in (a, b):
            if n in nodes:
                continue
            if n.startswith("U:"):
                nodes[n] = {"type": "unit", "unit": n[2:]}
            elif n.startswith("E:"):
                nodes[n] = dict(ev_info(n[2:]), type="event")
                nodes[n]["key"] = event_key(nodes[n])
    for rid, (rk, cls) in classes.items():
        info = {"type": "root", "rid": rid, "kind": rid[0], "classes": sorted(cls), "code": rk[0]}
        if rk[0] in ("held", "refused", "same_date"):
            info.update(ev_info(rk[1]))
            if rk[0] == "refused":
                info["refusal"] = rk[2]
            if rk[1] not in ev:
                par = rk[1].split(":§")[0].split(":title")[0]
                info.update({k: v for k, v in ev_info(par).items() if k not in ("event",)})
                info["derived_from"] = par
        elif rk[0] == "ownership":
            info.update({"top": rk[1], "origin": rk[2]})
            if rk[2] == "payload" and rk[3]:
                info.update(ev_info(rk[3]))
            else:
                info.update({"event": None, "instrument": None, "carrier": None, "date": BASE_DATE, "issue": None})
        else:
            info.update({"kind": "X", "date": UNKNOWN_DATE, "instrument": None, "carrier": None, "issue": None})
        info["key"] = root_key(info)
        nodes[rid] = info
    for u in und:
        nodes.setdefault("U:" + u, {"type": "unit", "unit": u})
    edges = sorted([list(x) for x in T.E])
    return {"mode": mode, "population": {u: pop[u]["status"] for u in sorted(pop) if pop[u]["changed"]},
            "outside_population_status": {u: pop[u]["status"] for u in sorted(pop) if not pop[u]["changed"]},
            "undetermined": und, "undetermined_dates": {u: und_dates[u] for u in sorted(pop)},
            "dates": dates, "direct_roots": {u: sorted(v) for u, v in direct_roots.items()},
            "nodes": nodes, "edges": edges, "untraced": sorted(set(T.untraced))}


# ---- graph validation and closure ---------------------------------------------------------

class GraphError(Exception):
    pass


def adjacency(g):
    adj = collections.defaultdict(set)
    for a, b, _ in g["edges"]:
        if a not in g["nodes"] or b not in g["nodes"]:
            raise GraphError(f"edge {a} -> {b}: unknown node")
        if g["nodes"][a]["type"] == "root":
            raise GraphError(f"edge from root {a}: a root has no dependency")
        adj[a].add(b)
    return adj


def check_acyclic(g, adj):
    WHITE, GREY, BLACK = 0, 1, 2
    col = collections.defaultdict(int)
    for s in sorted(g["nodes"]):
        if col[s]:
            continue
        stack = [(s, iter(sorted(adj.get(s, ()))))]
        col[s] = GREY
        while stack:
            n, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                col[n] = BLACK
                stack.pop()
            elif col[nxt] == GREY:
                raise GraphError(f"cycle through {n} -> {nxt}")
            elif col[nxt] == WHITE:
                col[nxt] = GREY
                stack.append((nxt, iter(sorted(adj.get(nxt, ())))))


def reach(adj, start, blocked=frozenset()):
    seen, todo = {start}, [start]
    while todo:
        n = todo.pop()
        for m in adj.get(n, ()):
            if m not in seen and m not in blocked:
                seen.add(m)
                todo.append(m)
    return seen


def chains(adj, nodes, start, limit=8):
    """up to `limit` paths from a unit to its roots (shortest first)"""
    out, todo = [], [[start]]
    while todo and len(out) < limit:
        p = todo.pop(0)
        n = p[-1]
        if nodes[n]["type"] == "root":
            out.append(p)
            continue
        for m in sorted(adj.get(n, ())):
            if m not in p:
                todo.append(p + [m])
    return out


def validate(g):
    """the graph's invariants: known nodes, no edge out of a root, acyclic, every undetermined
    unit reaches at least one root, and its reached roots are the tracer's own roots"""
    adj = adjacency(g)
    check_acyclic(g, adj)
    for u in g["undetermined"]:
        n = "U:" + u
        if n not in g["nodes"]:
            raise GraphError(f"{u}: undetermined but not in the graph")
        rs = {x for x in reach(adj, n) if g["nodes"][x]["type"] == "root"}
        if not rs:
            raise GraphError(f"{u}: undetermined with no root")
        if "direct_roots" in g and u in g["direct_roots"] and rs != set(g["direct_roots"][u]):
            raise GraphError(f"{u}: graph roots {sorted(rs)} differ from the tracer's {g['direct_roots'][u]}")
    return adj


# ---- the registry -----------------------------------------------------------------------

def load_registry(reg):
    if reg.get("schema") != REGISTRY_SCHEMA:
        raise ValueError(f"registry schema {reg.get('schema')!r}, expected {REGISTRY_SCHEMA}")
    for name, r in reg["routes"].items():
        if r["status"] not in STATUSES:
            raise ValueError(f"route {name}: status {r['status']!r}")
        if r["category"] not in CATEGORIES:
            raise ValueError(f"route {name}: category {r['category']!r}")
    for x in reg.get("roots", []) + reg.get("cuts", []) + reg.get("revealed", []):
        for k in ("route",):
            if x.get(k) and x[k] not in reg["routes"]:
                raise ValueError(f"{x.get('key')}: unknown route {x[k]}")
        for r in (x.get("unit_routes") or {}).values():
            if r not in reg["routes"]:
                raise ValueError(f"{x.get('key')}: unknown route {r}")
    for lv, rs in reg.get("levels", {}).items():
        for r in rs:
            if r not in reg["routes"]:
                raise ValueError(f"level {lv}: unknown route {r}")
    return reg


def _applies(x, mode):
    return not x.get("modes") or mode in x["modes"]


def root_route(reg, mode, key, unit):
    """(route name or None, registry entry) for a root key and unit"""
    for x in reg.get("roots", []):
        if x["key"] == key and _applies(x, mode):
            r = (x.get("unit_routes") or {}).get(unit, x.get("route"))
            return r, x
    return None, None


def cut_routes(reg, mode):
    return {x["key"]: x for x in reg.get("cuts", []) if _applies(x, mode)}


def rank(status):
    return STATUSES.index(status) if status in STATUSES else len(STATUSES)


def cost(item):
    """an item's cost: its status first, then its category (engineering cheapest); an unclassified
    item costs most"""
    return (rank(item["status"]), -HARDEST.index(item["category"]) if item["route"] else 99)


def item_of(reg, route, entry, extra=None):
    if route is None:
        return dict({"route": None, "status": "none-known", "category": "unclassified",
                     "reason": "root not classified in the registry", "evidence_required": None}, **(extra or {}))
    r = reg["routes"][route]
    return dict({"route": route, "status": r["status"], "category": r["category"],
                 "reason": (entry or {}).get("reason") or r.get("reason"),
                 "evidence_required": (entry or {}).get("evidence") or r["evidence"]}, **(extra or {}))


# ---- the inventory ----------------------------------------------------------------------

def inventory_mode(g, reg):
    """per-provision and per-root inventory of one mode's validated graph"""
    mode = g["mode"]
    adj = validate(g)
    N = g["nodes"]
    cuts = cut_routes(reg, mode)
    cut_nodes = {n for n, x in N.items() if x["type"] == "event" and x["key"] in cuts}
    pop = fixed_of(g)
    reached = {}
    for u in g["undetermined"]:
        reached[u] = reach(adj, "U:" + u)
    downstream = collections.defaultdict(set)
    for u, rs in reached.items():
        for n in rs:
            if N[n]["type"] == "root":
                downstream[n].add(u)
    prov = {}
    for u in g["undetermined"]:
        rs = sorted(n for n in reached[u] if N[n]["type"] == "root")
        dmin = min(N[r]["date"] for r in rs)
        earliest = [r for r in rs if N[r]["date"] == dmin]
        free = reach(adj, "U:" + u, blocked=frozenset(cut_nodes))
        items = []
        for r in rs:
            info = N[r]
            route, entry = root_route(reg, mode, info["key"], u)
            it = item_of(reg, route, entry, {"root": r, "root_key": info["key"], "via": "root"})
            if r not in free:  # every path to r passes a cuttable event
                cn = sorted(n for n in reached[u] & cut_nodes if r in reach(adj, n))
                for c in cn:
                    cx = cuts[N[c]["key"]]
                    ci = item_of(reg, cx["route"], cx, {"root": r, "root_key": info["key"], "via": "cut",
                                                        "cut_event": N[c]["key"]})
                    if cost(ci) < cost(it):
                        it = dict(ci, alternative=it)
            items.append(it)
        for x in reg.get("revealed", []):
            if _applies(x, mode) and u in x["units"] and any(N[r]["key"] == x["behind"] for r in rs):
                route = (x.get("unit_routes") or {}).get(u, x.get("route"))
                items.append(item_of(reg, route, x, {"root": None, "root_key": x["key"], "via": "revealed",
                                                     "behind": x["behind"], "revealed_by": x.get("source")}))
        worst = max(rank(i["status"]) for i in items)
        bind = [i for i in items if rank(i["status"]) == worst]
        cat = min((i["category"] for i in bind), key=HARDEST.index)
        prov[u] = {
            "provision": u, "mode": mode, "in_fixed_population": u in pop,
            "undetermined_dates": compress(g["undetermined_dates"].get(u, []), g["dates"]),
            "chains": [[n for n in p] for p in chains(adj, N, "U:" + u)],
            "roots": rs,
            "earliest_root": earliest[0] if len(earliest) == 1 else None,
            "earliest_roots": earliest,
            "earliest_date": dmin,
            "requirements": items,
            "status": STATUSES[worst] if worst < len(STATUSES) else "none-known",
            "category": cat,
            "categories": sorted({i["category"] for i in items}, key=HARDEST.index),
        }
    roots = {}
    for r, us in downstream.items():
        info = N[r]
        route, entry = root_route(reg, mode, info["key"], None)
        it = item_of(reg, route, entry)
        roots[r] = {k: info.get(k) for k in ("rid", "key", "kind", "code", "refusal", "instrument", "carrier", "op",
                                             "top", "origin", "event", "date", "issue", "source_receipt", "hold",
                                             "classes")}
        roots[r].update({"route": it["route"], "status": it["status"], "category": it["category"],
                         "evidence_required": it["evidence_required"], "reason": it["reason"],
                         "unit_routes": (entry or {}).get("unit_routes") or {},
                         "downstream": sorted(us), "downstream_n": len(us),
                         "earliest_for": sorted(u for u in us if r in prov[u]["earliest_roots"])})
    levels = {}
    for lv, rset in reg.get("levels", {}).items():
        ok = sorted(u for u, p in prov.items() if p["in_fixed_population"]
                    and all(i["route"] in rset for i in p["requirements"]))
        levels[lv] = {"routes": rset, "resolved": ok, "n": len(ok)}
    events = {n: {k: v for k, v in x.items() if k != "type"} for n, x in N.items() if x["type"] == "event"}
    return prov, roots, levels, events


def compress(ds, grid):
    """consecutive grid dates as [from, to] spans"""
    pos = {d: i for i, d in enumerate(grid)}
    out = []
    for d in ds:
        if out and pos[d] == pos[out[-1][1]] + 1:
            out[-1][1] = d
        else:
            out.append([d, d])
    return out


def summary_mode(prov, roots, levels, fixed_det, fixed_n):
    fp = [p for p in prov.values() if p["in_fixed_population"]]
    c = collections.Counter
    return {
        "fixed_denominator": fixed_n, "fixed_determined": fixed_det, "undetermined": len(fp),
        "by_category": dict(c(p["category"] for p in fp).most_common()),
        "by_status": dict(c(p["status"] for p in fp).most_common()),
        "by_binding_route": dict(c("+".join(sorted({i["route"] or "unclassified" for i in p["requirements"]
                                                    if i["status"] == p["status"]})) for p in fp).most_common()),
        "multi_root_earliest": sorted(p["provision"] for p in fp if p["earliest_root"] is None),
        "roots": len(roots),
        "roots_by_category": dict(c(r["category"] for r in roots.values()).most_common()),
        "unclassified_roots": sorted(r for r, x in roots.items() if x["route"] is None),
        "levels": {lv: {"resolved": x["n"], "determined": fixed_det + x["n"], "of": fixed_n} for lv, x in levels.items()},
    }


def cause_view(modes, level_routes=None):
    """residual provisions by category and by independent root cause. A provision's causes are its
    binding items: those of its worst status (level_routes None), or those whose route is outside the
    level (a provision with none counts as resolved at the level and is left out). A cause is a
    semantic root key, or the cut event for a cut. A cause is `shared` when it binds more than one
    provision in a mode, `both_modes` when it binds in both; a provision with several causes is listed
    in `joint` and counted under each of their categories."""
    cats = {}
    joint = {}
    n_prov = collections.Counter()
    for m, md in modes.items():
        for u, p in md["provisions"].items():
            if not p["in_fixed_population"]:
                continue
            if level_routes is None:
                bind = [i for i in p["requirements"] if i["status"] == p["status"]]
            else:
                bind = [i for i in p["requirements"] if i["route"] not in level_routes]
            if not bind:
                continue
            n_prov[m] += 1
            keys = set()
            for i in bind:
                k = i.get("cut_event") or i["root_key"]
                keys.add(k)
                c = cats.setdefault(i["category"], {})
                e = c.setdefault(k, {"cause": k, "route": i["route"], "status": i["status"], "via": i["via"],
                                     "evidence_required": i["evidence_required"], "provisions": {}})
                e["provisions"].setdefault(m, set()).add(u)
            if len(keys) > 1:
                joint.setdefault(m, {})[u] = sorted(keys)
    out = {"scope": "binding (worst status)" if level_routes is None else "outside the level",
           "level_routes": sorted(level_routes) if level_routes is not None else None,
           "provisions": dict(n_prov), "categories": {}, "joint": joint}
    for cat in sorted(cats, key=lambda c: HARDEST.index(c)):
        rows = []
        for k, e in cats[cat].items():
            e["provisions"] = {m: sorted(v) for m, v in sorted(e["provisions"].items())}
            e["n"] = {m: len(v) for m, v in e["provisions"].items()}
            e["both_modes"] = len(e["provisions"]) > 1
            e["shared"] = any(n > 1 for n in e["n"].values())
            rows.append(e)
        rows.sort(key=lambda e: (-sum(e["n"].values()), e["cause"]))
        provs = {m: len({u for e in rows for u in e["provisions"].get(m, [])}) for m in modes}
        out["categories"][cat] = {"provisions": provs, "causes": len(rows),
                                  "shared_causes": sum(1 for e in rows if e["shared"]),
                                  "single_provision_causes": sum(1 for e in rows if not e["shared"]),
                                  "by_cause": rows}
    out["causes"] = sum(x["causes"] for x in out["categories"].values())
    return out


def build_inventory(graphs, reg, provenance, label=None, date=FINAL, statute=None):
    out = {"schema": SCHEMA, "label": label, "date": date, "statute": statute,
           "framing": reg.get("framing"), "registry": {"schema": reg["schema"], "source": reg.get("source")},
           "routes": reg["routes"], "levels_defined": reg.get("levels", {}),
           "provenance": provenance, "modes": {}, "common": {}}
    for m, g in graphs.items():
        prov, roots, levels, events = inventory_mode(g, reg)
        F = fixed_of(g)
        fixed_det = sum(1 for u in F if g["population"].get(u, "absent") in DETERMINED)
        fixed_n = len(F)
        out["modes"][m] = {
            "summary": summary_mode(prov, roots, levels, fixed_det, fixed_n),
            "population": g["population"], "fixed_population": sorted(F), "fixed_source": g.get("fixed_source"), "provisions": prov, "roots": roots, "events": events,
            "levels": levels, "untraced": g.get("untraced", [])}
    if len(graphs) >= 2:
        allu = sorted(set().union(*[fixed_of(g) for g in graphs.values()]))
        cm = {}
        for u in allu:
            row = {}
            for m, g in graphs.items():
                st = g["population"].get(u) or g.get("outside_population_status", {}).get(u) or "absent"
                row[m] = {"status": st, "in_fixed_population": u in fixed_of(g)}
            cm[u] = row
        det = {m: sum(1 for u in allu if cm[u][m]["status"] in DETERMINED) for m in graphs}
        either = sum(1 for u in allu if any(cm[u][m]["status"] in DETERMINED for m in graphs))
        out["common"] = {"denominator": len(allu), "determined": det, "either": either, "units": cm,
                         "undetermined": {m: sorted(u for u in allu if cm[u][m]["status"] == "undet") for m in graphs},
                         "undetermined_outside_fixed": {m: sorted(u for u in allu if cm[u][m]["status"] == "undet"
                                                                  and not cm[u][m]["in_fixed_population"])
                                                        for m in graphs}}
    by_key = collections.defaultdict(dict)
    for m, md in out["modes"].items():
        for r, x in md["roots"].items():
            k = by_key[x["key"]]
            k.setdefault("key", x["key"])
            for f in ("route", "status", "category", "evidence_required", "issue", "instrument", "carrier", "top",
                      "refusal", "kind"):
                k.setdefault(f, x[f] if f in x else None)
            e = k.setdefault("modes", {}).setdefault(m, {"rids": [], "downstream": []})
            e["rids"] = sorted(set(e["rids"]) | {r})
            e["downstream"] = sorted(set(e["downstream"]) | set(x["downstream"]))
            e["downstream_n"] = len(e["downstream"])
            k["unit_routes"] = dict(k.get("unit_routes") or {}, **(x.get("unit_routes") or {}))
    out["root_view"] = [by_key[k] for k in sorted(by_key, key=lambda k: (-sum(v["downstream_n"] for v in by_key[k]["modes"].values()), k))]
    out["cause_view"] = {"binding": cause_view(out["modes"])}
    for lv, rs in reg.get("levels", {}).items():
        out["cause_view"]["outside:" + lv] = cause_view(out["modes"], set(rs))
    check_inventory(out)
    return out


def check_inventory(inv):
    """the inventory's own invariants (also `check`)"""
    if inv.get("schema") not in ACCEPTED:
        raise ValueError(f"schema {inv.get('schema')!r}")
    for m, md in inv["modes"].items():
        F = set(md["fixed_population"])
        und = sorted(u for u, s in md["population"].items() if s == "undet" and u in F)
        got = sorted(u for u, p in md["provisions"].items() if p["in_fixed_population"])
        if und != got:
            raise ValueError(f"{m}: provisions {len(got)} != undetermined {len(und)}")
        for u, p in md["provisions"].items():
            if not p["roots"]:
                raise ValueError(f"{m} {u}: no root")
            if (p["earliest_root"] is None) == (len(p["earliest_roots"]) == 1):
                raise ValueError(f"{m} {u}: earliest root neither single nor an explicit list")
            if not set(p["earliest_roots"]) <= set(p["roots"]):
                raise ValueError(f"{m} {u}: earliest root not among its roots")
            for r in p["roots"]:
                if u not in md["roots"][r]["downstream"]:
                    raise ValueError(f"{m} {u}: not downstream of its root {r}")
            if p["status"] not in STATUSES or p["category"] not in CATEGORIES + ("unclassified",):
                raise ValueError(f"{m} {u}: status/category")
    txt = json.dumps(inv, ensure_ascii=False)
    for bad in ("/Users/", "/home/", "/private/tmp", "/tmp/"):
        if bad in txt:
            i = txt.find(bad)
            raise ValueError(f"inventory names a local path ({bad}): ...{txt[max(0, i - 120):i + 40]}")
    return True


# ---- residual conservation (diff) ------------------------------------------------------

def diff(prev, new):
    """every newly determined provision reconciled with the previous residual"""
    out = {"schema": SCHEMA + "/diff", "previous": prev.get("label"), "new": new.get("label"), "modes": {}}
    bad = 0
    routes = new["routes"]
    for m in sorted(set(prev["modes"]) & set(new["modes"])):
        P, Nw = prev["modes"][m], new["modes"][m]
        pdet = {u for u, s in P["population"].items() if s in DETERMINED}
        ndet = {u for u, s in Nw["population"].items() if s in DETERMINED}
        newly = sorted(ndet - pdet)
        rec, unrec = [], []
        for u in newly:
            p = P["provisions"].get(u)
            if p is None:
                unrec.append({"provision": u, "why": "not in the previous residual"
                              + (" (not in the previous population)" if u not in P["population"] else "")})
                continue
            need = [{"root_key": i["root_key"], "via": i["via"], "route": i["route"],
                     "new_status": (routes.get(i["route"]) or {}).get("status") if i["route"] else None}
                    for i in p["requirements"]]
            miss = [x for x in need if x["new_status"] != "implemented"]
            row = {"provision": u, "previous_earliest_roots": p["earliest_roots"],
                   "previous_root_keys": sorted({P["roots"][r]["key"] for r in p["roots"]}),
                   "downstream_recovery": any(r for r in p["roots"] if P["roots"][r]["downstream_n"] > 1),
                   "requirements": need}
            if miss:
                row["why"] = "a required route is not implemented in the new inventory: " + \
                    ", ".join(f"{x['root_key']} ({x['route']}: {x['new_status']})" for x in miss)
                unrec.append(row)
            else:
                rec.append(row)
        newly_und = sorted(u for u, s in Nw["population"].items() if s == "undet" and P["population"].get(u) in DETERMINED)
        left = sorted(set(P["population"]) - set(Nw["population"]))
        entered = sorted(set(Nw["population"]) - set(P["population"]))
        pk = {x["key"]: x for x in P["roots"].values()}
        nk = {x["key"]: x for x in Nw["roots"].values()}
        changed = [{"key": k, "previous": {f: pk[k][f] for f in ("route", "status", "category")},
                    "new": {f: nk[k][f] for f in ("route", "status", "category")}}
                   for k in sorted(set(pk) & set(nk))
                   if any(pk[k][f] != nk[k][f] for f in ("route", "status", "category"))]
        out["modes"][m] = {"newly_determined": len(newly), "reconciled": rec, "unreconciled": unrec,
                           "newly_undetermined": newly_und, "left_population": left, "entered_population": entered,
                           "roots_resolved": sorted(set(pk) - set(nk)), "roots_new": sorted(set(nk) - set(pk)),
                           "roots_changed_classification": changed}
        bad += len(unrec) + len(newly_und)
    out["failures"] = bad
    return out


# ---- command line ----------------------------------------------------------------------

def _no_paths(x):
    """a manifest field without local paths (a path keeps its basename)"""
    if isinstance(x, dict):
        return {k: _no_paths(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_no_paths(v) for v in x]
    if isinstance(x, str) and os.path.isabs(x):
        return os.path.basename(x)
    return x


def provenance_of(run, name):
    m = run.manifest or {}
    eng = m.get("engine") or {}
    with open(run.events_path, "rb") as f:
        evsha = sha_bytes(f.read())
    return {"run": os.path.basename(run.path), "mode": name, "qualified": run.qualified,
            "manifest_version": m.get("version"), "config": m.get("config"), "mechanisms": m.get("mechanisms"),
            "ledger": _no_paths(m.get("ledger")),
            "engine_commit": eng.get("commit"), "engine_tree": eng.get("tree"),
            "engine_binary_sha256": eng.get("binary_sha256"),
            "configuration_record": run.record,
            "manifest_sha256": sha_bytes(json.dumps(m, sort_keys=True, ensure_ascii=False).encode("utf-8")),
            "events_sha256": evsha}


def load_profile(p):
    """the statute profile: the statute, its date, population rule, modes' fixed populations and
    denominators, the instrument index; paths relative to --data"""
    if p.get("schema") != PROFILE_SCHEMA:
        raise ValueError(f"profile schema {p.get('schema')!r}, expected {PROFILE_SCHEMA}")
    for k in ("statute", "date", "population", "modes", "index", "base_text_sha256"):
        if k not in p:
            raise ValueError(f"profile: no {k}")
    for v in [p["index"]] + [x.get("fixed") or "" for x in p["modes"].values()]:
        if os.path.isabs(v):
            raise ValueError(f"profile: {v}: paths are relative to the data tree")
    return p


def check_profile(prof, runs):
    """the profile is the runs' statute: each run's manifest records a base text the profile names;
    the modes are the profile's"""
    for m, r in runs.items():
        if m not in prof["modes"]:
            sys.exit(f"mt_p23_residual: mode {m} not in the profile")
        base = ((r.manifest or {}).get("base") or {}).get("text") or {}
        if base.get("sha256") not in prof["base_text_sha256"]:
            sys.exit(f"mt_p23_residual: {os.path.basename(r.path)}: its base text ({base.get('sha256')}) "
                     f"is not {prof['statute']}'s (profile)")
    return {"instrument": prof["statute"], "name": prof.get("name"), "base_text_sha256": prof["base_text_sha256"],
            "population_rule": prof["population"]["rule"],
            "denominators": {m: x.get("denominator") for m, x in prof["modes"].items()}}


def cmd_build(argv):
    ap = argparse.ArgumentParser(prog="mt_p23_residual.py build")
    ap.add_argument("--data", required=True)
    ap.add_argument("--profile", required=True, help="the statute profile (cik-a3-residual-profile/1)")
    ap.add_argument("--index", default=None, help="overrides the profile's index")
    ap.add_argument("--a", required=True)
    ap.add_argument("--c", required=True)
    ap.add_argument("--engine", default=None)
    ap.add_argument("--registry", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--graph-out", default=None)
    ap.add_argument("--fixed", action="append", default=[], metavar="MODE=POPULATION.json",
                    help="overrides the profile's reference population of the fixed denominator")
    ap.add_argument("--check-static", action="append", default=[], metavar="MODE=FILE")
    ap.add_argument("--previous", default=None)
    ap.add_argument("--diff-out", default=None)
    ap.add_argument("--label", default=None)
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args(argv)
    G = a3_engine_config.guard("mt_p23_residual", a)
    import mt_p23_dep as D
    D._G = G
    runs = {}
    for m, p in (("A", a.a), ("C", a.c)):
        r = G.open(guard_path(p), engine=a.engine)
        runs[m] = r
        D.RUNS[os.path.realpath(p)] = r
    G.ready()
    reg = load_registry(jload(a.registry))
    prof = load_profile(jload(a.profile))
    statute = check_profile(prof, runs)
    index = a.index or os.path.join(a.data, prof["index"])
    fixed = {m: os.path.join(a.data, x["fixed"]) for m, x in prof["modes"].items() if x.get("fixed")}
    fixed.update(dict(spec.split("=", 1) for spec in a.fixed))
    refs = {m: jload(f)["pop"] for m, f in fixed.items()}
    graphs = {m: trace_mode(r, m, a.data, index, prof["date"], prof["population"]["rule"], refs.get(m))
              for m, r in runs.items()}
    for m, f in fixed.items():
        ref = refs[m]
        graphs[m]["fixed"] = sorted(u for u, x in ref.items() if x["changed"] and x["status"] in LIVE)
        graphs[m]["fixed_source"] = {"file": os.path.basename(f), "sha256": sha_file(guard_path(f))}
        miss = [u for u in graphs[m]["fixed"] if u not in graphs[m]["population"]]
        if miss:
            sys.exit(f"mt_p23_residual: {m}: {len(miss)} reference units not changed in this run: {miss[:5]}")
        want = (prof["modes"].get(m) or {}).get("denominator")
        if want is not None and want != len(graphs[m]["fixed"]):
            sys.exit(f"mt_p23_residual: {m}: fixed denominator {len(graphs[m]['fixed'])}, the profile declares {want}")
    for spec in a.check_static:
        m, f = spec.split("=", 1)
        st = jload(f)
        g = graphs[m]
        if sorted(st["units"]) != g["undetermined"]:
            sys.exit(f"mt_p23_residual: {m}: undetermined set differs from {os.path.basename(f)}")
        for u in g["undetermined"]:
            if sorted(st["att"][u]["roots"]) != g["direct_roots"][u]:
                sys.exit(f"mt_p23_residual: {m} {u}: roots differ from {os.path.basename(f)}")
        print(f"{m}: graph roots equal {os.path.basename(f)} for all {len(g['undetermined'])} provisions")
    prov = {"runs": {m: provenance_of(r, m) for m, r in runs.items()},
            "registry_sha256": sha_file(guard_path(a.registry)),
            "profile_sha256": sha_file(guard_path(a.profile)),
            "tool_sha256": sha_file(os.path.abspath(__file__)),
            "validator": G.label}
    inv = build_inventory(graphs, reg, prov, a.label, prof["date"], statute)
    inv = G.labelled(inv)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(inv, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    if a.graph_out:
        G.dump(graphs, a.graph_out, ensure_ascii=False, indent=1, sort_keys=True)
    for m, md in inv["modes"].items():
        print(m, json.dumps(md["summary"], ensure_ascii=False))
    if a.previous:
        d = diff(jload(a.previous), inv)
        if a.diff_out:
            G.dump(d, a.diff_out, ensure_ascii=False, indent=1, sort_keys=True)
        report_diff(d)
        if d["failures"]:
            sys.exit(1)


def report_diff(d):
    for m, x in d["modes"].items():
        print(f"{m}: newly determined {x['newly_determined']}, reconciled {len(x['reconciled'])}, "
              f"UNRECONCILED {len(x['unreconciled'])}, newly undetermined {len(x['newly_undetermined'])}, "
              f"roots resolved {len(x['roots_resolved'])}, new {len(x['roots_new'])}, "
              f"reclassified {len(x['roots_changed_classification'])}")
        for y in x["unreconciled"]:
            print(f"  UNRECONCILED {y['provision']}: {y['why']}")
        for u in x["newly_undetermined"]:
            print(f"  NEWLY UNDETERMINED {u}")


def cmd_diff(argv):
    ap = argparse.ArgumentParser(prog="mt_p23_residual.py diff")
    ap.add_argument("--previous", required=True)
    ap.add_argument("--new", dest="new_inv", required=True)
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    prev, new = jload(a.previous), jload(a.new_inv)
    for x in (prev, new):
        q = x.get("qualification")
        if q and not q.get("qualified"):
            sys.exit("mt_p23_residual: an input inventory is legacy, not qualified")
    d = diff(prev, new)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1, sort_keys=True)
            f.write("\n")
    report_diff(d)
    sys.exit(1 if d["failures"] else 0)


# ---- self-test (planted faults on synthetic graphs) -----------------------------------------

def _graph(edges, und, pop_extra=(), dates=("2020-01-01", FINAL)):
    nodes = {}
    for a, b, _ in edges:
        for n in (a, b):
            if n.startswith("U:"):
                nodes[n] = {"type": "unit", "unit": n[2:]}
            elif n.startswith("E:"):
                nodes[n] = {"type": "event", "event": n[2:], "instrument": "TV/2000/1", "carrier": n[2:],
                            "date": "2001-01-01", "key": f"E|TV/2000/1|{n[2:]}"}
            else:
                d = {"H:early": "2001-01-01", "H:late": "2005-01-01", "H:tie": "2001-01-01"}.get(n, "2003-01-01")
                nodes[n] = {"type": "root", "rid": n, "kind": n[0], "code": "held", "instrument": "TV/2000/1",
                            "carrier": "§ " + n[2:], "date": d, "issue": "2000-001", "classes": ["payload"]}
                nodes[n]["key"] = root_key(nodes[n])
    pop = {u: "undet" for u in und}
    pop.update({u: "det" for u in pop_extra})
    return {"mode": "A", "population": pop, "undetermined": list(und), "nodes": nodes, "edges": [list(e) for e in edges],
            "undetermined_dates": {u: list(dates) for u in und}, "dates": list(dates)}


def _reg(levels=None, status_impl="approved-unimplemented"):
    return load_registry({
        "schema": REGISTRY_SCHEMA, "framing": "test",
        "routes": {"M": {"status": status_impl, "category": "engineering", "evidence": "implement M"},
                   "L": {"status": "deferred", "category": "legal_interpretation", "evidence": "legal review"},
                   "K": {"status": "deferred", "category": "engineering", "evidence": "cut"}},
        "roots": [{"key": "H|TV/2000/1|§ early", "route": "M"}, {"key": "H|TV/2000/1|§ late", "route": "L"},
                  {"key": "H|TV/2000/1|§ tie", "route": "M"}],
        "cuts": [{"key": "E|TV/2000/1|ev", "route": "K"}],
        "levels": levels or {"eng": ["M"]}})


def self_test():
    bad = []

    def expect(what, cond):
        if not cond:
            bad.append(what)

    base = [("U:p", "H:early", "held"), ("U:q", "E:ev", "uncertain_input"), ("E:ev", "H:early", "held"),
            ("U:r", "H:early", "held"), ("U:r", "H:late", "held"), ("U:s", "H:early", "held"), ("U:s", "H:tie", "held"),
            ("U:t", "H:zz", "held")]
    und = ["p", "q", "r", "s", "t"]
    g = _graph(base, und, pop_extra=["d"])
    reg = _reg()
    prov, roots, levels, _ = inventory_mode(g, reg)
    expect("downstream closure through an event", roots["H:early"]["downstream"] == ["p", "q", "r", "s"])
    expect("single earliest root", prov["r"]["earliest_root"] == "H:early")
    expect("tie is an explicit multi-root list", prov["s"]["earliest_root"] is None
           and prov["s"]["earliest_roots"] == ["H:early", "H:tie"])
    expect("every provision: one earliest root or a list",
           all((p["earliest_root"] is not None) == (len(p["earliest_roots"]) == 1) for p in prov.values()))
    expect("binding category is the worst route's", prov["r"]["category"] == "legal_interpretation"
           and prov["r"]["status"] == "deferred")
    expect("unclassified root is not guessed", prov["t"]["category"] == "unclassified"
           and roots["H:zz"]["route"] is None)
    expect("a cut is taken only when better", prov["q"]["requirements"][0]["via"] == "root")
    expect("level counts", levels["eng"]["resolved"] == ["p", "q", "s"])
    # a root removed from the graph must change the downstream sets
    g2 = _graph([e for e in base if e[1] != "H:early"] + [("U:p", "H:late", "held"), ("U:q", "H:late", "held"),
                                                         ("E:ev", "H:late", "held")], und)
    _, roots2, _, _ = inventory_mode(g2, reg)
    expect("removing a root changes the downstream sets", "H:early" not in roots2
           and roots2["H:late"]["downstream"] != roots["H:late"]["downstream"])
    # a cycle must be rejected
    try:
        inventory_mode(_graph(base + [("E:ev", "U:q", "reads")], und), reg)
        expect("a cycle is rejected", False)
    except GraphError:
        pass
    # an undetermined provision with no root must be rejected
    try:
        inventory_mode(_graph(base, und + ["orphan"]) | {"nodes": dict(_graph(base, und)["nodes"], **{"U:orphan": {"type": "unit", "unit": "orphan"}})}, reg)
        expect("a provision with no root is rejected", False)
    except GraphError:
        pass
    # an edge out of a root is rejected
    try:
        inventory_mode(_graph(base + [("H:late", "H:early", "held")], und), reg)
        expect("an edge out of a root is rejected", False)
    except GraphError:
        pass
    # the cut: a better-status cut replaces a root route
    reg_cut = _reg()
    reg_cut["routes"]["K"]["status"] = "implemented"
    pc, _, _, _ = inventory_mode(g, reg_cut)
    expect("a better cut is taken", pc["q"]["requirements"][0]["via"] == "cut" and pc["p"]["requirements"][0]["via"] == "root")
    # residual conservation
    inv0 = build_inventory({"A": g}, reg, {}, "prev")
    # new head: p and q recovered (M implemented), r still undetermined; the same graph minus p, q
    g_new = _graph([e for e in base if e[0] not in ("U:p", "U:q", "E:ev")], ["r", "s", "t"], pop_extra=["d", "p", "q"])
    inv1 = build_inventory({"A": g_new}, _reg(status_impl="implemented"), {}, "new")
    d = diff(inv0, inv1)
    expect("recoveries by an implemented route reconcile", d["failures"] == 0
           and [x["provision"] for x in d["modes"]["A"]["reconciled"]] == ["p", "q"])
    expect("a downstream recovery is attributed to its root",
           any(x["provision"] == "q" and x["previous_root_keys"] == ["H|TV/2000/1|§ early"]
               for x in d["modes"]["A"]["reconciled"]))
    inv1b = build_inventory({"A": g_new}, reg, {}, "new-unimpl")
    d = diff(inv0, inv1b)
    expect("a recovery whose route is not implemented is UNRECONCILED", d["failures"] == 2)
    g_rogue = _graph([e for e in base if e[0] not in ("U:p", "U:q", "E:ev", "U:t")], ["r", "s"], pop_extra=["d", "p", "q", "t"])
    d = diff(inv0, build_inventory({"A": g_rogue}, _reg(status_impl="implemented"), {}, "rogue"))
    expect("a recovery with no matching root (route none) is UNRECONCILED",
           [x["provision"] for x in d["modes"]["A"]["unreconciled"]] == ["t"])
    g_out = _graph(base, und, pop_extra=["d", "new_unit"])
    inv0b = build_inventory({"A": _graph(base, und, pop_extra=["d"])}, reg, {}, "p")
    g_out["population"]["new_unit"] = "det"
    d = diff(inv0b, build_inventory({"A": g_out}, reg, {}, "n"))
    expect("a determination outside the previous residual is UNRECONCILED",
           [x["provision"] for x in d["modes"]["A"]["unreconciled"]] == ["new_unit"])
    g_reg = _graph(base + [("U:d", "H:late", "held")], und + ["d"])
    d = diff(inv0b, build_inventory({"A": g_reg}, reg, {}, "n"))
    expect("a newly undetermined provision fails", d["modes"]["A"]["newly_undetermined"] == ["d"] and d["failures"] == 1)
    # a local path in an inventory is refused
    try:
        check_inventory(dict(inv0, label="/Users/x"))
        expect("a local path is refused", False)
    except ValueError:
        pass
    expect("carrier normalisation", norm_carrier("8. § (28)", "TV/2013/103") == "§ 8 (28)"
           and norm_carrier("TV/2013/245 § 71 (1)", "TV/2013/245") == "§ 71 (1)"
           and norm_carrier("64. §", "TV/2022/5") == "§ 64")
    # the cause view: roots counted, shared causes explicit, joint causes listed
    cv = cause_view(inv0["modes"])
    eng = cv["categories"]["engineering"]
    expect("cause view counts roots and provisions", eng["causes"] == 2 and eng["provisions"]["A"] == 3
           and eng["shared_causes"] == 1 and eng["single_provision_causes"] == 1)
    expect("a shared cause lists all its provisions",
           [e["provisions"]["A"] for e in eng["by_cause"] if e["cause"] == "H|TV/2000/1|§ early"] == [["p", "q", "s"]])
    expect("a jointly caused provision is listed", cv["joint"].get("A", {}).get("s") == ["H|TV/2000/1|§ early", "H|TV/2000/1|§ tie"])
    cl = cause_view(inv0["modes"], {"M"})
    expect("outside a level only the remaining causes count", set(cl["categories"]) == {"legal_interpretation", "unclassified"}
           and cl["provisions"]["A"] == 2)
    # the statute profile
    prof = {"schema": PROFILE_SCHEMA, "statute": "TV/2000/1", "date": FINAL, "population": {"rule": "reference"},
            "index": "x/index.jsonl", "base_text_sha256": ["aa"], "modes": {"A": {"fixed": "x/p.json", "denominator": 3}}}
    load_profile(prof)
    try:
        load_profile(dict(prof, index="/abs/index.jsonl"))
        expect("a profile with an absolute path is refused", False)
    except ValueError:
        pass

    class _R:
        def __init__(s, sha):
            s.manifest, s.path = {"base": {"text": {"sha256": sha}}}, "run"
    expect("the profile binds the statute to the run", check_profile(prof, {"A": _R("aa")})["instrument"] == "TV/2000/1")
    try:
        check_profile(prof, {"A": _R("bb")})
        expect("another statute's run is refused", False)
    except SystemExit:
        pass
    if bad:
        sys.exit("mt_p23_residual self-test FAILED: " + "; ".join(bad))
    print("mt_p23_residual self-test: ok (28 cases)")


def main(argv):
    if argv and argv[0] == "--self-test":
        self_test()
        return
    if not argv or argv[0] not in ("build", "diff", "check"):
        sys.exit(__doc__)
    if argv[0] == "build":
        cmd_build(argv[1:])
    elif argv[0] == "diff":
        cmd_diff(argv[1:])
    else:
        inv = jload(argv[1])
        check_inventory(inv)
        print(f"mt_p23_residual: {argv[1]}: valid {inv['schema']}")


if __name__ == "__main__":
    main(sys.argv[1:])
