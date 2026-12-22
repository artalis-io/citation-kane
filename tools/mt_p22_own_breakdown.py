#!/usr/bin/env python3
"""Experimental A3, Phase 2.2 workstream 4, stage 1: the quantitative blocker breakdown of the
undetermined unit-dates of the cumulative Phase 2.1 runs, before any ownership recovery.

**Isolation.** Reads only engine outputs (a run's `states/DATE.jsonl`, `DATE.applied.json`,
`events.jsonl`, `payloads.jsonl`, `base.json`), the Phase 2 base tree and the samples' unit
universe (`samples.json`, key `universe` only) and, for the changed-provision population only,
ledger v2 (SHA-256 checked). The ledger defines which units count as changed, exactly as the
registered measure does (`tools/mt_phase2_score.py`, `strata`); it is never read as evidence of
any blocker. Refuses any path under the Phase 2 readers or scores or the Phase 2.1 evaluation.

**Population.** The registered measure's (`final_determination`), at each grid date D
(`mt_phase2_samples.MAIN`): every universe unit present in the state at D, except a
determined dead unit; a title unit (`#title`) counts by `own_determined`, any other by
`determined`. "Changed" at D: a dated ledger v2 operation effective by D on the unit, an
ancestor, or (for an inserted unit) a descendant. Also `engine`: every state line at every run
date (the engine's own denominator, for the cross-check with the Phase 2.1 counterfactuals).

**Why a unit-date is undetermined.** The engine's rule (`cik_ap_full_det`): the unit and every
descendant determined, except possible owners of disputed words whose chain lies inside the
unit. So the unit's *direct* blockers are the blockers of the unit and of its undetermined
descendants, less ownership blockers whose chain top lies inside the unit. Each direct blocker
is a root or a propagation:
- `ownership` (top, owners): a root, keyed by its chain and origin (the base split, or the
  payload of the latest applied re-enactment or insertion of the top or an ancestor);
- `held`, `time_unresolved` (event): a root, classed by the event's evidence (below);
- `refused` (event, refusal): a root, classed by the refusal, except refusal `uncertain_input`;
- `same_date_conflict` (event): a root;
- `uncertain_input` (event X), `refused`/`uncertain_input` (event X): propagation. X could not
  apply because a unit it reads was undetermined. Its roots are traced through the units X
  reads in the same state (its targets, ranges expanded, their subtrees, an insertion's
  parent): their blockers named by events effective no later than X, other than X,
  recursively. A propagation with no traceable root is the root `untraced`.
- a unit with `own_determined` false and no blocker, or an undetermined unit whose existence
  is uncertain and no blocker: root `unexplained`.

**Root classes** (a root may need several):
- `ownership`;
- held or time-unresolved events: Mth. (TV/2012/86) events are `inventory_mth` (the Mth.
  workstream resolves their inventory and timing together); any other event takes the classes
  of `mt_p21_mth_blockers.classes` mapped `time`->`commencement`, `instruction`->
  `inventory_other`, `payload`, `identity`, `source`; mode C's `payload_head`/`payload_join`
  are `payload`; `time_unresolved` adds `commencement`;
- refusals: `scope`, `boundary` -> `scope`; `compound`, `membership`, `label`, `anchor` ->
  `structural`; `absent`, `exists`, `state`, `occurrence`, `context` -> `application`;
- `same_date`; `untraced`; `unexplained`.

**Measures.** For each class X: *sole* = unit-dates whose direct blockers are all roots of
class exactly {X} (no propagation, no other class); *closure* = unit-dates whose traced root
classes, over every route, are a subset of {X} (X resolved and everything only downstream of
it). The share if X alone were resolved is (determined + count) / units. Overlaps: the sets of
root classes, counted. Workstreams: every subset of {ownership, commencement, chapter, Mth.}.

**Ownership components.** One per dispute: a base chain whose words have no established owner
(`fragments`, owner null), or a payload chain (`payloads.jsonl`, parts with `own`), with its
candidate owners (n). Per section and date, the joint interpretations are the product of its
live disputes' n. For each component, the counts of independent constraints that could bear on
it (nothing is decided here).

**Validation** (`--engine`): where a cause can be resolved through the engine's inputs (the base
split's disputes removed; held events made certain), the engine is re-run and the unit-dates it
resolves are compared with the static closure's prediction.

**Layout** (`--mk`): the gazette PDFs are laid out with `pdftotext -layout` (cached under
OUT/layout) to count where the typography could bear on a dispute.

  tools/mt_p22_own_breakdown.py --runs DIR --config int-all-A --config int-all-B
      --config int-all-C --phase2 DIR --ledger V2 --index INDEX --out DIR [--mk MK]
      [--engine AMEND_APPLY]
"""
import argparse
import collections
import hashlib
import itertools
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(__file__))
from mt_p21_mth_blockers import classes as mth_classes  # noqa: E402
from mt_phase2_samples import MAIN, address, effective  # noqa: E402
from mt_phase2_score import ancestry, containers, label_key, up  # noqa: E402
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

LEDGER_V2 = "1a669e19153427dd8d0c27bd828391f5cee825768cfd39bf2fdffefee90d96ee"
FORBIDDEN = ("/phase2/readers", "/phase2/score", "/p21/eval", "/eval-dev")
MTH = "TV/2012/86"
CLASS_MAP = {"time": "commencement", "instruction": "inventory_other", "payload": "payload",
             "identity": "identity", "source": "source"}
REFUSAL = {"scope": "scope", "boundary": "scope", "compound": "structural",
           "membership": "structural", "label": "structural", "anchor": "structural",
           "absent": "application", "exists": "application", "state": "application",
           "occurrence": "application", "context": "application"}
CLASSES = ["ownership", "inventory_mth", "commencement", "structural", "payload", "scope",
           "inventory_other", "identity", "source", "application", "same_date", "untraced",
           "unexplained"]
GROUP = {"ownership": "ownership", "inventory_mth": "Mth. inventory", "commencement":
         "commencement/lifecycle", "structural": "chapter/structural", "payload": "payload",
         "scope": "scope/typed refusals", "inventory_other": "other", "identity": "other",
         "source": "other", "application": "other", "same_date": "other", "untraced": "other",
         "unexplained": "other"}
# Phase 2.2 workstreams and the root classes each resolves. The chapter workstream (report
# § 4.1) addresses a silent defect: no blocker names it; it changes the denominator only.
WORKSTREAMS = {"ownership": {"ownership"}, "commencement": {"commencement"}, "chapter": set(),
               "mth": {"inventory_mth"}}
DEAD = ("repealed", "absent", "never_commenced")
TEXT_OPS = ("REPLACE_TEXT", "REPEAL_TEXT", "ANNUL_TEXT")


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


def norm(a):
    return re.sub(r"^alcim:", "alcím:", a)


def ws(t):
    return re.sub(r"\s+", " ", t or "").strip()


def under(top, a):
    """a is top or lies under it (string form of the engine's prefix for § addresses)"""
    return a == top or (top != "" and a.startswith(top + " ")) or top == ""


def label_kind(lbl):
    if re.fullmatch(r"\(\d+[a-z]?\)", lbl):
        return "paragraph"
    if re.fullmatch(r"[a-z]\)", lbl):
        return "point"
    if re.fullmatch(r"[a-z]{2}\)", lbl):
        return "subpoint"
    if re.fullmatch(r"\d+[a-z]?\.", lbl):
        return "numbered"
    if lbl.startswith("§"):
        return "section"
    return "other"


def addr_kind(a):
    if not a.startswith("§"):
        return a.split(":")[0]
    parts = re.findall(r"\(\d+[a-z]?\)|[a-z]{1,2}\)|\d+[a-z]?\.", a.split(" ", 2)[2] if a.count(" ") >= 2 else "")
    return label_kind(parts[-1]) if parts else "section"


def ledger_ops(path, prom):
    """the registered measure's ledger operations (tools/mt_phase2_score.py, ledger_ops)"""
    L = json.load(open(path))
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
    for n, o in enumerate(L["first_order"]):
        if o["operation"] == "OTHER" or o["instrument"] == "H/2023/AB/8":
            continue
        eff = effective(o, det)
        ops.append({"targets": address(o["mt_unit"]), "effective": eff or prom[o["instrument"]],
                    "dated": eff is not None})
    return ops


class Run:
    """one configuration's engine outputs (vrun: a run the validator accepted, a3_engine_config)"""

    def __init__(self, vrun, name, G=None):
        self.name = name
        self.v = vrun
        self.G = G
        self.d = vrun.path
        self.events = {}
        for e in vrun.events():
            self.events[e["id"]] = e
        self.base = vrun.json("base.json")
        self.payloads = {}
        if vrun.has_file("payloads.jsonl"):
            for x in vrun.jsonl("payloads.jsonl"):
                self.payloads[x["id"]] = x
        self._states, self._applied = {}, {}
        self.index, self.views, self.mk, self.layout_dir, self.base_units = None, None, None, None, {}
        self.base_tops = {f["top"] for f in self.base["fragments"] if f["owner"] is None}

    def state(self, date):
        if date not in self._states:
            self._states[date] = self.v.state(date)
        return self._states[date]

    def applied(self, date):
        if date not in self._applied:
            self._applied[date] = self.v.applied(date)
        return self._applied[date]

    def drop(self, date):
        self._states.pop(date, None)
        self._applied.pop(date, None)

    def ev_date(self, eid):
        e = self.events.get(eid) or {}
        return e.get("effective") or e.get("promulgated") or "9999-12-31"

    def targets(self, eid, S=None):
        e = self.events.get(eid) or {}
        ts = e.get("targets") if "targets" in e else [e.get("target")]
        out = []
        for t in ts or []:
            if isinstance(t, dict):
                f, to = norm(t["from"]), norm(t["to"])
                pf = up(f)
                kf, kt = label_key(f), label_key(to)
                out += [f, to]
                if S is not None and pf is not None and kf is not None and kt is not None:
                    out += [x for x in S if up(x) == pf and label_key(x) is not None and kf <= label_key(x) <= kt]
            elif t is not None:
                out.append(norm(t))
        return sorted(set(out))


def event_classes(e):
    if e is None:
        return frozenset({"unexplained"})
    if e.get("instrument") == MTH:
        return frozenset({"inventory_mth"})
    out = {CLASS_MAP[c] for c in mth_classes(e)}
    for b in e.get("blockers") or []:
        if b.get("code") in ("payload_head", "payload_join"):
            out.add("payload")
    return frozenset(out or {"unexplained"})


class Tracer:
    """the roots of the undetermined unit-dates of one run at one date"""

    def __init__(self, run, date):
        self.r = run
        self.date = date
        self.S = run.state(date)
        self.A = run.applied(date)
        self.memo_ev = {}
        self.origin = {}
        self.untraced = []
        self.carriers = collections.Counter()
        for v in self.S.values():
            for b in v["blockers"]:
                if b["code"] == "ownership":
                    self.carriers[(b["top"], b["owners"], v["state"])] += 1

    def chain_in(self, addr, v, b):
        """the engine's chainIn: the chain is intact (every carrier present, one lifecycle) and
        its top lies inside addr"""
        return b["code"] == "ownership" and v["existence_determined"] and under(addr, b["top"]) and \
            self.carriers[(b["top"], b["owners"], v["state"])] == b["owners"] and \
            sum(n for (t, o, _), n in self.carriers.items() if t == b["top"] and o == b["owners"]) == b["owners"]

    def own_origin(self, top):
        """the chain's origin: the latest applied event whose payload split disputes this top,
        else the base split when it disputes it, else unknown"""
        if top not in self.origin:
            o = ("unknown", "")
            for eid in reversed(self.A):
                if eid in self.r.payloads and any(c["top"] == top for c in payload_comps(self.r, eid)):
                    o = ("payload", eid)
                    break
            else:
                if top in self.r.base_tops:
                    o = ("base", "")
            self.origin[top] = o
        return self.origin[top]

    def blk_root(self, b, before=None, skip=None, seen=None):
        """roots of one blocker: a set of (root key, class frozenset)"""
        c = b["code"]
        if c == "ownership":
            o = self.own_origin(b["top"])
            # behind a propagation the dispute counts whatever its origin's date: a later
            # re-enactment re-disputes the same chain that held the earlier event
            return {(("ownership", b["top"], o[0], o[1]), frozenset({"ownership"}))}
        ev = b.get("event")
        if ev == skip:
            return set()
        if before is not None and self.r.ev_date(ev) > before:
            return set()
        if c in ("uncertain_input",) or (c == "refused" and b.get("refusal") == "uncertain_input"):
            return self.ev_roots(ev, seen)
        if c == "held":
            return {(("held", ev), event_classes(self.r.events.get(ev)))}
        if c == "time_unresolved":
            return {(("held", ev), event_classes(self.r.events.get(ev)) | {"commencement"})}
        if c == "refused":
            return {(("refused", ev, b["refusal"]), frozenset({REFUSAL.get(b["refusal"], "application")}))}
        if c == "same_date_conflict":
            return {(("same_date", ev), frozenset({"same_date"}))}
        return {(("unexplained", ev), frozenset({"unexplained"}))}

    def ev_roots(self, eid, seen=None):
        """the roots behind event X's uncertain input: the blockers of what X reads"""
        if eid in self.memo_ev:
            return self.memo_ev[eid]
        seen = set(seen or ()) | {eid}
        d = self.r.ev_date(eid)
        e = self.r.events.get(eid) or {}
        ts = self.r.targets(eid, self.S)
        reads = set(ts)
        if e.get("op") == "INSERT":
            reads |= {up(t) for t in ts if up(t)}
        for t in ts:
            reads |= {a for a in self.S if a.startswith(t + " ")}
        out = set()
        for a in sorted(reads):
            u = self.S.get(a)
            if u is None or u["own_determined"]:
                continue
            for b in u["blockers"]:
                if b.get("event") in seen and b["code"] != "ownership":
                    continue
                out |= self.blk_root(b, before=d, skip=eid, seen=seen)
        if not out:
            out = {(("untraced", eid), frozenset({"untraced"}))}
            self.untraced.append(eid)
        self.memo_ev[eid] = out
        return out

    def unit(self, addr, title=False):
        """(direct blocker summary, roots) of an undetermined unit-date"""
        u = self.S[addr]
        direct = []  # (kind, roots) kind: root/propagation/descendant
        cands = [u] if title else [u] + [self.S[v] for v in u["uncertain_descendants"] if v in self.S]
        for v in cands:
            if v["own_determined"] and v is not u:
                continue
            if v is u and v["own_determined"] and not title:
                continue
            bl = [b for b in v["blockers"] if title or not self.chain_in(addr, v, b)]
            if not bl:
                own_only = any(b["code"] == "ownership" for b in v["blockers"])
                if not own_only:
                    direct.append(("descendant" if v is not u else "root",
                                   {(("unexplained", v["address"]), frozenset({"unexplained"}))}))
                continue
            for b in bl:
                prop = b["code"] == "uncertain_input" or (b["code"] == "refused" and b.get("refusal") == "uncertain_input")
                kind = "descendant" if v is not u else ("propagation" if prop else "root")
                direct.append((kind, self.blk_root(b)))
        return direct


def classes_of(roots):
    out = set()
    for _, c in roots:
        out |= c
    return frozenset(out)


def summarise(n, det, sets_direct, sets_closure):
    """sole and closure per class, and the overlaps"""
    out = {"units": n, "determined": det, "undetermined": n - det,
           "share": round(det / n, 4) if n else None, "sole": {}, "closure": {}}
    for x in CLASSES:
        s = sum(1 for d in sets_direct if d == frozenset({x}))
        c = sum(1 for d in sets_closure if d == frozenset({x}))
        out["sole"][x] = {"unit_dates": s, "share_if_resolved": round((det + s) / n, 4) if n else None}
        out["closure"][x] = {"unit_dates": c, "share_if_resolved": round((det + c) / n, 4) if n else None}
    s = sum(1 for d in sets_direct if d == frozenset({"propagation"}))
    out["sole"]["propagation_only"] = {"unit_dates": s}
    s = sum(1 for d in sets_direct if d == frozenset({"descendant"}))
    out["sole"]["descendant_only"] = {"unit_dates": s}
    out["overlap_closure"] = [{"classes": sorted(k), "unit_dates": v} for k, v in
                              sorted(collections.Counter(sets_closure).items(), key=lambda kv: (-kv[1], sorted(kv[0])))]
    out["overlap_direct"] = [{"classes": sorted(k), "unit_dates": v} for k, v in
                             sorted(collections.Counter(sets_direct).items(), key=lambda kv: (-kv[1], sorted(kv[0])))]
    present = collections.Counter()
    for d in sets_closure:
        for x in d:
            present[x] += 1
    out["involved_closure"] = dict(present)
    ws = {}
    names = sorted(WORKSTREAMS)
    for k in range(1, len(names) + 1):
        for combo in itertools.combinations(names, k):
            cov = set().union(*[WORKSTREAMS[w] for w in combo])
            c = sum(1 for d in sets_closure if d and d <= cov)
            ws["+".join(combo)] = {"unit_dates": c, "share_if_resolved": round((det + c) / n, 4) if n else None}
    out["workstreams"] = ws
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", required=True)
    ap.add_argument("--config", action="append", required=True)
    ap.add_argument("--phase2", required=True)
    ap.add_argument("--ledger", required=True, help="ledger v2: the changed-provision population only")
    ap.add_argument("--index", required=True, help="instrument index (promulgation dates)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--mk", help="the gazette issues (mk/: pdf/ISSUE.pdf), for the layout constraint")
    ap.add_argument("--engine", help="amend-apply: validate the static closure by counterfactual runs")
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    for p in (a.runs, a.phase2, a.ledger, a.index, a.out):
        guard(p)
    G = a3_engine_config.guard("mt_p22_own_breakdown", a)
    vruns = {cfg: G.open(guard(os.path.join(a.runs, cfg)), engine=a.engine) for cfg in a.config}
    G.ready()
    if sha(a.ledger) != LEDGER_V2:
        sys.exit("refused: --ledger is not ledger v2")
    os.makedirs(a.out, exist_ok=True)
    pbase = json.load(open(os.path.join(a.phase2, "base", "mt-base.json")))
    base_addr = {u["address"] for u in pbase["units"]}
    cont = containers(pbase["units"])
    universe = json.load(open(os.path.join(a.phase2, "samples", "samples.json")))["universe"]
    prom = {}
    for line in open(a.index, encoding="utf-8"):
        x = json.loads(line)
        prom[x["key"]] = x["date"]
    ops = ledger_ops(a.ledger, prom)

    memo = {}

    def changed(unit, d):
        if (unit, d) in memo:
            return memo[(unit, d)]
        anc = set(ancestry(unit, cont))
        b = unit.split("#")[0]
        ins = unit not in base_addr and not unit.endswith("#title")
        memo[(unit, d)] = any(o["dated"] and o["effective"] <= d and
                              any(t in anc or (ins and t.startswith(b + " ")) for t in o["targets"]) for o in ops)
        return memo[(unit, d)]

    dates_all = [x.strip() for x in open(os.path.join(a.runs, "dates.txt")) if x.strip()]
    report = {"version": "cik-a3-mt-p22-own-breakdown/1",
              "inputs": {"runs": a.runs, "configs": a.config, "ledger_v2_sha256": LEDGER_V2,
                         "phase2_base_sha256": sha(os.path.join(a.phase2, "base", "mt-base.json")),
                         "samples_sha256": sha(os.path.join(a.phase2, "samples", "samples.json"))},
              "grid": MAIN, "classes": CLASSES, "groups": GROUP,
              "workstreams": {k: sorted(v) for k, v in WORKSTREAMS.items()}, "configs": {}}
    detail = open(os.path.join(a.out, "unit-dates.jsonl"), "w", encoding="utf-8")
    for cfg in a.config:
        run = Run(vruns[cfg], cfg, G)
        run.index = {json.loads(x)["key"]: json.loads(x) for x in open(a.index, encoding="utf-8")}
        run.views = os.path.dirname(a.index)
        run.mk = a.mk
        run.layout_dir = os.path.join(a.out, "layout")
        run.base_units = {u["address"]: u for u in run.base["units"]}
        for k in (a3_engine_config.EVENTS, "base.json", "payloads.jsonl"):
            report["inputs"].setdefault("sha256", {})[f"{cfg}/{k}"] = sha(run.v.events_path if k == a3_engine_config.EVENTS
                                                                           else run.v.file(k))
        R = {"by_date": {}, "aggregate": {}, "engine": {}}
        agg = {g: {"n": 0, "det": 0, "direct": [], "closure": []} for g in ("all", "changed")}
        root_dep = collections.defaultdict(lambda: collections.Counter())
        untraced = collections.Counter()
        corpus = collections.Counter()
        preds = {}
        chap = collections.defaultdict(collections.Counter)
        for d in dates_all:
            T = Tracer(run, d)
            S = T.S
            if d in MAIN:
                per = {g: {"n": 0, "det": 0, "direct": [], "closure": []} for g in ("all", "changed")}
                for u in universe:
                    ad = u["unit"].split("#")[0]
                    title = u["unit"].endswith("#title")
                    s = S.get(ad)
                    if s is None:
                        continue
                    if s["state"] in DEAD and s["determined"]:
                        continue
                    det = s["own_determined"] if title else s["determined"]
                    grps = ("all", "changed") if changed(u["unit"], d) else ("all",)
                    if "fejezet:XVII" in ancestry(u["unit"], cont) and d >= "2016-09-01":
                        for g in grps:
                            chap[d][g + ("/det" if det else "/undet")] += 1
                            if s["state"] not in DEAD:
                                chap[d][g + "/live"] += 1
                    if det:
                        for g in grps:
                            per[g]["n"] += 1
                            per[g]["det"] += 1
                        continue
                    direct = T.unit(ad, title)
                    roots = set().union(*[r for _, r in direct]) if direct else \
                        {(("unexplained", ad), frozenset({"unexplained"}))}
                    dset = set()
                    for kind, rs in direct:
                        if kind == "root":
                            dset |= classes_of(rs)
                        else:
                            dset.add(kind)
                    dset = frozenset(dset or {"unexplained"})
                    cset = classes_of(roots)
                    if s.get("conditional_on"):
                        corpus[d] += 1
                    for g in grps:
                        per[g]["n"] += 1
                        per[g]["direct"].append(dset)
                        per[g]["closure"].append(cset)
                    preds[(d, u["unit"])] = ({rk for rk, _ in roots}, grps)
                    for rk, _ in roots:
                        root_dep[json.dumps(rk, ensure_ascii=False)][d] += 1
                    detail.write(G.dumps({"config": cfg, "date": d, "unit": u["unit"], "changed": "changed" in grps,
                                          "direct": sorted(dset), "closure": sorted(cset),
                                          "routes": sorted({k for k, _ in direct}),
                                          "roots": sorted(json.dumps(rk, ensure_ascii=False) for rk, _ in roots)},
                                         ensure_ascii=False) + "\n")
                R["by_date"][d] = {g: summarise(per[g]["n"], per[g]["det"], per[g]["direct"], per[g]["closure"])
                                   for g in per}
                for g in per:
                    for k in ("n", "det"):
                        agg[g][k] += per[g][k]
                    agg[g]["direct"] += per[g]["direct"]
                    agg[g]["closure"] += per[g]["closure"]
            # the engine's own denominator: every state line, every run date
            n = det = 0
            dl, cl = [], []
            for ad, s in S.items():
                n += 1
                if s["determined"]:
                    det += 1
                    continue
                direct = T.unit(ad)
                roots = set().union(*[r for _, r in direct]) if direct else {(("unexplained", ad), frozenset({"unexplained"}))}
                dset = set()
                for kind, rs in direct:
                    dset |= classes_of(rs) if kind == "root" else {kind}
                dl.append(frozenset(dset or {"unexplained"}))
                cl.append(classes_of(roots))
            e = R["engine"].setdefault("acc", {"n": 0, "det": 0, "direct": [], "closure": []})
            e["n"] += n
            e["det"] += det
            e["direct"] += dl
            e["closure"] += cl
            for x in T.untraced:
                untraced[x] += 1
            run.drop(d)
        R["aggregate"] = {g: summarise(agg[g]["n"], agg[g]["det"], agg[g]["direct"], agg[g]["closure"]) for g in agg}
        e = R["engine"].pop("acc")
        R["engine"] = summarise(e["n"], e["det"], e["direct"], e["closure"])
        R["engine"]["dates"] = len(dates_all)
        R["untraced_events"] = dict(untraced)
        R["chapter_xvii_population"] = {d: dict(v) for d, v in sorted(chap.items())}
        R["corpus_conditional_unit_dates"] = dict(corpus)
        # the roots and the unit-dates (grid, universe) that depend on each
        R["roots"] = sorted(({"root": json.loads(k), "unit_dates": sum(v.values()), "by_date": dict(v)}
                             for k, v in root_dep.items()), key=lambda x: -x["unit_dates"])
        for x in R["roots"]:
            k = x["root"]
            if k[0] == "held":
                ev = run.events.get(k[1]) or {}
                x.update({"instrument": ev.get("instrument"), "carrier": (ev.get("provenance") or {}).get("carrier"),
                          "op": ev.get("op"), "targets": run.targets(k[1]), "effective": ev.get("effective"),
                          "classes": sorted(event_classes(ev))})
        R["components"] = components(run, dates_all)
        if a.engine:
            R["counterfactual"] = counterfactual(a.engine, run, dates_all, preds,
                                                 lambda st: grid(st, universe, changed))
        report["configs"][cfg] = R
        print(cfg, json.dumps({g: {k: v for k, v in R["aggregate"][g].items() if k in ("units", "determined", "share")}
                               for g in R["aggregate"]}), file=sys.stderr)
    detail.close()
    report["unit_dates_sha256"] = sha(os.path.join(a.out, "unit-dates.jsonl"))
    G.dump(report, os.path.join(a.out, "breakdown.json"), indent=1, ensure_ascii=False)
    open(os.path.join(a.out, "tables.md"), "w", encoding="utf-8").write(
        G.text(tables(report, os.path.join(a.out, "unit-dates.jsonl"))))


# ---- counterfactual validation of the static closure ----------------------------------------

def grid(state, universe, changed):
    """(date, unit) -> (counted, determined, groups) for the registered population"""
    out = {}
    for d in MAIN:
        S = state(d)
        for u in universe:
            ad = u["unit"].split("#")[0]
            s = S.get(ad)
            if s is None:
                continue
            gs = ("all", "changed") if changed(u["unit"], d) else ("all",)
            if s["state"] in DEAD and s["determined"]:
                out[(d, u["unit"])] = (True, gs, False)  # determined dead: outside the population
                continue
            det = s["own_determined"] if u["unit"].endswith("#title") else s["determined"]
            out[(d, u["unit"])] = (det, gs, True)
    return out


def counterfactual(engine, run, dates, preds, grid_of):
    """resolve a set of roots in the engine's inputs, re-run, and compare the unit-dates gained
    with the static closure's prediction (the unit-dates all of whose roots are resolved)"""
    import shutil
    import subprocess
    import tempfile
    held = {k for k, e in run.events.items() if not e.get("certain") or not e.get("effective")}
    mth = {k for k in held if run.events[k].get("instrument") == MTH and run.events[k].get("effective")}
    resolvable = {k for k in held if run.events[k].get("effective")}
    scen = {"base_ownership": (True, set()), "held_resolvable": (False, resolvable),
            "base_ownership+held_resolvable": (True, resolvable)}
    if mth:
        scen["mth"] = (False, mth)
        scen["base_ownership+mth"] = (True, mth)

    def ok(rk, own, ids):
        if rk[0] == "ownership":
            return own and rk[2] == "base"
        if rk[0] == "held":
            return rk[1] in ids
        return False

    base_grid = grid_of(run.state)
    out = {}
    for name, (own, ids) in scen.items():
        tmp = tempfile.mkdtemp(prefix="cik-p22own-")
        try:
            b = json.loads(json.dumps(run.base))
            if own:
                for u in b["units"]:
                    u["own"] = None
            bp, ep = os.path.join(tmp, "base.json"), a3_engine_config.layout(tmp).events
            json.dump(b, open(bp, "w"), ensure_ascii=False)
            with open(ep, "w", encoding="utf-8") as f:
                for e in run.v.events():
                    if e["id"] in ids:
                        e = dict(e, certain=True, blockers=[])
                    f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
            df = os.path.join(tmp, "dates.txt")
            open(df, "w").write("\n".join(MAIN) + "\n")
            r = subprocess.run([engine, "--base", bp, "--events", ep, "--out", os.path.join(tmp, "s"),
                                "--dates", df], capture_output=True)
            if r.returncode:
                raise RuntimeError(r.stderr.decode("utf-8", "replace"))

            out_run = run.G.open_states(os.path.join(tmp, "s"), ep, engine=a3_engine_config.engine_config(engine),
                                       unsealed=True)

            def st(d):
                return out_run.state(d)
            cache = {}
            g = grid_of(lambda d: cache.setdefault(d, st(d)))
        finally:
            shutil.rmtree(tmp)
        res = {}
        for grp in ("all", "changed"):
            for scope, ds in (("final", {MAIN[-1]}), ("aggregate", set(MAIN))):
                pred = {k for k, (rs, gs) in preds.items() if k[0] in ds and grp in gs and rs and all(ok(rk, own, ids) for rk in rs)}
                # resolved: undetermined before, determined after (a determined dead unit leaves
                # the population, which the shares show)
                gain = {k for k, (det, gs, _) in g.items() if k[0] in ds and grp in gs and det and k in base_grid and not base_grid[k][0]}
                left = {k for k in gain if not g[k][2]}
                loss = {k for k, (det, gs, _) in g.items() if k[0] in ds and grp in gs and not det and k in base_grid and base_grid[k][0]}
                n = sum(1 for k, (det, gs, c) in g.items() if k[0] in ds and grp in gs and c)
                dt = sum(1 for k, (det, gs, c) in g.items() if k[0] in ds and grp in gs and det and c)
                n0 = sum(1 for k, (det, gs, c) in base_grid.items() if k[0] in ds and grp in gs and c)
                d0 = sum(1 for k, (det, gs, c) in base_grid.items() if k[0] in ds and grp in gs and det and c)
                res[f"{grp}/{scope}"] = {"predicted": len(pred), "gained": len(gain), "lost": len(loss),
                                         "resolved_dead": len(left),
                                         "predicted_and_gained": len(pred & gain),
                                         "predicted_not_gained": sorted(pred - gain)[:40],
                                         "n_predicted_not_gained": len(pred - gain),
                                         "gained_not_predicted": sorted(gain - pred)[:40],
                                         "n_gained_not_predicted": len(gain - pred),
                                         "share_before": round(d0 / n0, 4) if n0 else None,
                                         "share_after": round(dt / n, 4) if n else None,
                                         "units_before": n0, "units_after": n}
        out[name] = {"resolved_events": len(ids), "base_ownership_removed": own, "measures": res}
        print(run.name, name, json.dumps({k: {x: v[x] for x in ("predicted", "gained", "lost", "predicted_and_gained", "share_before", "share_after")}
                                          for k, v in res.items()}), file=sys.stderr)
    return out


# ---- ownership components -------------------------------------------------------------------

def fmt_label(kind, lab):
    return {"section": "§ " + lab, "paragraph": "(" + lab + ")", "point": lab + ")",
            "subpoint": lab + ")", "numbered": lab + "."}.get(kind, lab)


PCOMPS = {}


def payload_comps(run, eid):
    """the disputes of one event's payload split, with absolute addresses (the engine's: the
    operation's target, then the part's relative address)"""
    key = (run.name, eid)
    if key in PCOMPS:
        return PCOMPS[key]
    p = run.payloads.get(eid) or {}
    e = run.events.get(eid) or {}
    tgts = run.targets(eid)
    units = p.get("units") or []
    out = []
    for k, u in enumerate(units):
        parts = u.get("parts") or []
        groups = collections.defaultdict(list)
        for part in parts:
            if part.get("own"):
                groups[part["own"]["top"]].append(part)
        if not groups:
            continue
        lab = fmt_label(u.get("kind"), u.get("label") or "")
        if len(units) == 1 and len(tgts) == 1:
            tgt = tgts[0]
        elif u.get("kind") == "section":
            tgt = lab
        else:
            par = up(tgts[0]) if tgts else None
            tgt = (par + " " + lab) if par else (tgts[k] if k < len(tgts) else "?")
        for rtop, ps in groups.items():
            deepest = max(ps, key=lambda x: len(x["rel"]))
            block = any(q["rel"].startswith(deepest["rel"] + " ") for q in parts if deepest["rel"])

            def absol(rel):
                return (tgt + " " + rel).strip() if rel else tgt
            cands = sorted({absol(q["rel"]) for q in ps}, key=len)
            words = deepest.get("close") or ""
            if not block:
                t = deepest.get("text") or ""
                m = re.match(r"\S+\s+\S+\s*", t)
                words = t[m.end():] if m else ""
            out.append({"origin": "payload", "event": eid, "instrument": e.get("instrument"),
                        "effective": e.get("effective"), "top": absol(rtop),
                        "leaf": absol(deepest["rel"]) if not block else None,
                        "leaf_text": deepest.get("text") or "", "candidates": cands,
                        "n": ps[0]["own"]["n"], "evidence": "block_break" if block else "undecided",
                        "words": words, "line_start": False})
    PCOMPS[key] = out
    return out


def components(run, dates):
    """every dispute (base or payload), its candidates and the constraints that could bear on it"""
    base_units = {u["address"]: u for u in run.base["units"]}
    comps = []
    for f in run.base["fragments"]:
        if f["owner"] is not None:
            continue
        top, leaf = f["top"], f["leaf"]
        chain = [leaf]
        while chain[-1] != top and up(chain[-1]):
            chain.append(up(chain[-1]))
        cands = chain if f["evidence"] == "undecided" else chain[1:]
        comps.append({"origin": "base", "event": None, "top": top, "leaf": leaf, "candidates": cands,
                      "n": f["n"], "evidence": f["evidence"], "words": f["words"],
                      "line_start": True, "effective": None})
    for eid in run.payloads:
        comps += payload_comps(run, eid)
    # live: the dispute carries an ownership blocker at some date, with this origin
    live = collections.defaultdict(set)
    joint = collections.Counter()   # joint interpretations per section-date
    per_sec = collections.defaultdict(int)
    for d in dates:
        T = Tracer(run, d)
        secs = collections.defaultdict(dict)
        for ad, s in T.S.items():
            for b in s["blockers"]:
                if b["code"] == "ownership":
                    o = T.own_origin(b["top"])
                    live[(b["top"], o[1] if o[0] == "payload" else o[0])].add(d)
                    sec = " ".join(b["top"].split(" ")[:2]) if b["top"].startswith("§") else b["top"]
                    secs[sec][b["top"]] = b["owners"]
        for sec, tops in secs.items():
            p = 1
            for n in tops.values():
                p *= n
            joint[p] += 1
            per_sec[sec] = max(per_sec[sec], p)
        run.drop(d)
    applied_final = set(run.applied(dates[-1]))
    evs = list(run.events.values())
    for c in comps:
        c["live_dates"] = len(live.get((c["top"], c["event"] or "base"), ()))
        c["applied"] = c["event"] is None or c["event"] in applied_final
        c["constraints"] = constraints(run, c, evs, base_units, comps)
    return {"components": comps,
            "joint_by_section_date": {str(k): v for k, v in sorted(joint.items())},
            "joint_by_section_max": {str(k): v for k, v in sorted(collections.Counter(per_sec.values()).items())},
            "live_keys_without_component": sorted(f"{t} @ {o}" for t, o in live
                                                  if not any(c["top"] == t and (c["event"] or "base") == o for c in comps))}


def constraints(run, c, evs, base_units, comps):
    """which independent constraints could bear on the dispute (counts; nothing decided)"""
    top, cands, leaf = c["top"], c["candidates"], c["leaf"]
    after = c["effective"] or "0000"
    words = ws(c["words"])
    out = {"hierarchy": True}
    # enumeration continuity: an insertion or re-enactment of an item after the leaf in its list
    enum = []
    if leaf and up(leaf) and label_key(leaf):
        for e in evs:
            if e.get("op") not in ("INSERT", "REENACT") or (e.get("effective") or "9999") < after:
                continue
            for t in run.targets(e["id"]):
                if up(t) == up(leaf) and label_key(t) and label_key(t) > label_key(leaf):
                    enum.append(e["id"])
    out["enumeration_continuity"] = len(set(enum))
    # typography: the words begin a line of their own in the source: the base (lines mode),
    # or, for a payload, the amending instrument's gazette text (its view)
    out["typography_line"] = bool(c["line_start"])
    out["typography_pdf"] = layout_evidence(run, c)
    # the words begin with a list label: an item the split did not recognise (enumeration)
    out["words_start_with_label"] = bool(re.match(r"^\s*(\(\d+[a-z]?\)|[a-z]{1,2}\))\s", c["words"] or ""))
    if c["origin"] == "payload":
        out["typography_source"] = source_line(run, c)
    else:
        out["typography_source"] = "line_start"
    # later amendment designations: an operation on the closing or opening words of a candidate
    # (scope "closing"/"opening"), or a re-enactment of one candidate alone
    desig, reen = [], []
    for e in evs:
        if (e.get("effective") or "9999") < after or e["id"] == c["event"]:
            continue
        ts = run.targets(e["id"])
        if (e.get("scope") or {}).get("kind") in ("closing", "opening") and any(t in cands for t in ts):
            desig.append(e["id"])
        if e.get("op") == "REENACT" and any(t in cands and t != top for t in ts):
            reen.append(e["id"])
    out["designation_scope"] = len(set(desig))
    out["candidate_reenactment"] = len(set(reen))
    # text-substitution preconditions: a text operation on a candidate whose old words occur in
    # the disputed words (and so bear on who holds them)
    sub, disc = [], []
    for e in evs:
        if e.get("op") not in TEXT_OPS or (e.get("effective") or "9999") < after:
            continue
        ts = run.targets(e["id"])
        if not any(t in cands or under(t, top) or under(top, t) for t in ts):
            continue
        old = ws(e.get("old"))
        if old and words and (old in words or words in old):
            sub.append(e["id"])
            u = base_units.get(ts[0]) if ts else None
            rest = ws((u or {}).get("text", "")).replace(words, "") if u else ""
            if old not in rest:
                disc.append(e["id"])
    out["text_substitution"] = len(set(sub))
    out["text_substitution_discriminating"] = len(set(disc))
    # cross-version consistency: another version of the chain (a later re-enactment of the top
    # or an ancestor) and whether its payload decides the owner
    vers, decided = [], []
    for e in evs:
        if e.get("op") not in ("REENACT", "INSERT") or e["id"] == c["event"] or (e.get("effective") or "9999") <= after:
            continue
        ts = run.targets(e["id"])
        if not any(under(t, top) for t in ts):
            continue
        vers.append(e["id"])
        p = run.payloads.get(e["id"])
        if p and not p.get("refusal") and not any(part.get("own") for u in p.get("units") or [] for part in u.get("parts") or []):
            decided.append(e["id"])
    out["later_versions"] = len(set(vers))
    out["later_versions_without_dispute"] = len(set(decided))
    # cross-version: another version of the same list end (the base split, or another payload)
    # whose owner is established, with the same words
    other = 0
    for f in run.base["fragments"]:
        if f["top"] == top and f["owner"] is not None and words and ws(f["words"]) == words:
            other += 1
    out["other_version_established_same_words"] = other
    return out


VIEWS = {}


def source_line(run, c):
    """the disputed list end in the amending instrument's gazette text (its view): "one_line"
    when the leaf's whole text, words included, stands on one line (the base split's
    `one_line` rule would give them to the leaf), "multi_line" when a line break falls inside
    it (the base split's block-break test could apply), "not_found" or "no_source" otherwise"""
    if c["evidence"] != "undecided":
        return "block_break"
    e = run.events.get(c["event"]) or {}
    f = (e.get("provenance") or {}).get("file")
    if not f and run.index:
        f = (run.index.get(e.get("instrument")) or {}).get("file")
    if not f or not run.views:
        return "no_source"
    path = os.path.join(run.views, f)
    if path not in VIEWS:
        VIEWS[path] = open(path, encoding="utf-8").read() if os.path.exists(path) else None
    t = VIEWS[path]
    if t is None:
        return "no_source"
    w = ws(c.get("leaf_text")).split(" ")
    if len(w) < 2:
        return "no_words"
    pat = r"\s+".join(re.escape(x) for x in w)
    hits = list(re.finditer(pat, t))
    if not hits:
        return "not_found"
    kinds = {"multi_line" if "\n" in m.group(0) else "one_line" for m in hits}
    return "+".join(sorted(kinds)) + ("" if len(hits) == 1 else " (several)")


LAYOUT = {}
LABEL_RE = re.compile(r"^(\s*)(\(\d+[a-z]?\)|[a-z]{1,2}\)|\d+[a-z]?\.(?: §)?)\s")


def fold(t):
    """the gazette fonts' substitutes (õ for ő, û for ű) and case, for matching only"""
    return t.replace("õ", "ő").replace("Õ", "Ő").replace("û", "ű").replace("Û", "Ű")


def layout(run, issue):
    """the issue's PDF as laid-out lines (pdftotext -layout), cached under the output"""
    if issue not in LAYOUT:
        pdf = os.path.join(run.mk, "pdf", issue + ".pdf")
        cache = os.path.join(run.layout_dir, issue + ".txt")
        if not os.path.exists(cache) and os.path.exists(pdf):
            import subprocess
            os.makedirs(run.layout_dir, exist_ok=True)
            subprocess.run(["pdftotext", "-layout", pdf, cache], check=True)
        LAYOUT[issue] = fold(open(cache, encoding="utf-8").read()).split("\n") if os.path.exists(cache) else None
    return LAYOUT[issue]


def layout_evidence(run, c):
    """can the PDF layout bear on the list end? The leaf's label line is found in the issue's
    laid-out text; the lines after it, to the next label or blank line, are classed by their
    indentation: a continuation (indented past the leaf's label) or aligned with the leaf's
    label or further left (where the gazette sets closing words). Counts only: nothing here
    assigns an owner."""
    if c["origin"] == "base":
        issue = (run.index.get("TV/2012/1") or {}).get("issue")
        leaf_text = (run.base_units.get(c["leaf"]) or {}).get("text") or ""
    else:
        issue = (run.index.get(c.get("instrument")) or {}).get("issue")
        leaf_text = c.get("leaf_text") or ""
    if not issue or not run.mk:
        return "no_source"
    L = layout(run, issue)
    if L is None:
        return "no_pdf"
    w = fold(ws(leaf_text)).split(" ")
    if len(w) < 3:
        return "no_words"
    head = r"\s+".join(re.escape(x) for x in w[:4])
    hits = [i for i, line in enumerate(L) if re.search(r"^\s*" + head, line)]
    if not hits:
        hits = [i for i, line in enumerate(L) if re.search(r"^\s*" + r"\s+".join(re.escape(x) for x in w[:3]), line)]
    if not hits:
        return "not_located"
    if len(hits) > 1:
        return "ambiguous_location"
    i = hits[0]
    col = len(L[i]) - len(L[i].lstrip())
    kinds = []
    for line in L[i + 1:i + 40]:
        if not line.strip() or LABEL_RE.match(line) or re.match(r"^\s*\d+\. §", line):
            break
        ind = len(line) - len(line.lstrip())
        kinds.append("continuation" if ind > col + 1 else "aligned")
    if not kinds:
        return "one_line"
    if all(k == "continuation" for k in kinds):
        return "continuation_only"
    if kinds[0] == "aligned":
        return "aligned_only" if all(k == "aligned" for k in kinds) else "mixed"
    return "continuation_then_aligned" if kinds == sorted(kinds, key=lambda k: k == "aligned") else "mixed"


# ---- tables (markdown, for the receipt) -----------------------------------------------------

def pct(x):
    return "–" if x is None else f"{100 * x:.1f}%"


def tables(report, detail_path):
    cf = report["configs"]
    modes = list(cf)
    out = []
    w = out.append
    same = len(modes) > 1 and all(json.dumps(cf[m]["aggregate"], sort_keys=True) == json.dumps(cf[modes[0]]["aggregate"], sort_keys=True)
                                  for m in modes if m.endswith("-B") or m.endswith("-A"))
    w(f"B identical to A in every aggregate: {same}\n")
    for scope in ("final", "aggregate"):
        for grp in ("changed", "all"):
            w(f"\n### {grp} units, {'2026-12-31' if scope == 'final' else 'aggregated over the 12 grid dates'}\n")
            hdr = "| Cause (class) | " + " | ".join(f"{m[-1]} sole | {m[-1]} closure" for m in modes) + " |"
            w(hdr)
            w("| --- | " + " | ".join("---: | ---:" for _ in modes) + " |")
            S = {m: (cf[m]["by_date"]["2026-12-31"] if scope == "final" else cf[m]["aggregate"])[grp] for m in modes}
            w("| *determined now* | " + " | ".join(f"{S[m]['determined']}/{S[m]['units']} ({pct(S[m]['share'])}) | " for m in modes) + "|")
            for x in CLASSES:
                if not any(S[m]["closure"][x]["unit_dates"] or S[m]["sole"][x]["unit_dates"] for m in modes):
                    continue
                w(f"| {GROUP[x]} ({x}) | " + " | ".join(
                    f"+{S[m]['sole'][x]['unit_dates']} → {pct(S[m]['sole'][x]['share_if_resolved'])} | +{S[m]['closure'][x]['unit_dates']} → {pct(S[m]['closure'][x]['share_if_resolved'])}"
                    for m in modes) + " |")
            w("| upstream propagation only (direct) | " + " | ".join(f"{S[m]['sole']['propagation_only']['unit_dates']} | –" for m in modes) + " |")
            w("| descendants only (direct) | " + " | ".join(f"{S[m]['sole']['descendant_only']['unit_dates']} | –" for m in modes) + " |")
            w("| corpus limitations | " + " | ".join("0 | 0" for _ in modes) + " |")
            w("| *undetermined* | " + " | ".join(f"{S[m]['undetermined']} | " for m in modes) + "|")
    # overlaps
    for scope in ("final", "aggregate"):
        for grp in ("changed", "all"):
            w(f"\n### Overlaps (traced root classes), {grp}, {'2026-12-31' if scope == 'final' else 'aggregate'}\n")
            for m in modes:
                if m.endswith("-B") and same:
                    continue
                S = (cf[m]["by_date"]["2026-12-31"] if scope == "final" else cf[m]["aggregate"])[grp]
                w(f"\n{m}:\n\n| Classes | Unit-dates |\n| --- | ---: |")
                for o in S["overlap_closure"]:
                    w(f"| {' + '.join(o['classes'])} | {o['unit_dates']} |")
    # routes
    w("\n### Direct blocker sets (before tracing), changed, aggregate\n")
    for m in modes:
        if m.endswith("-B") and same:
            continue
        S = cf[m]["aggregate"]["changed"]
        w(f"\n{m}:\n\n| Direct | Unit-dates |\n| --- | ---: |")
        for o in S["overlap_direct"][:15]:
            w(f"| {' + '.join(o['classes'])} | {o['unit_dates']} |")
    # workstreams
    w("\n### Workstreams (static closure)\n")
    w("| Workstreams resolved | " + " | ".join(f"{m[-1]} changed final | {m[-1]} changed agg. | {m[-1]} all final | {m[-1]} all agg." for m in modes if not (m.endswith('-B') and same)) + " |")
    ms = [m for m in modes if not (m.endswith("-B") and same)]
    w("| --- | " + " | ".join("---: | ---: | ---: | ---:" for _ in ms) + " |")
    for k in cf[ms[0]]["aggregate"]["changed"]["workstreams"]:
        cells = []
        for m in ms:
            for scope, grp in (("f", "changed"), ("a", "changed"), ("f", "all"), ("a", "all")):
                S = (cf[m]["by_date"]["2026-12-31"] if scope == "f" else cf[m]["aggregate"])[grp]["workstreams"][k]
                cells.append(f"+{S['unit_dates']} → {pct(S['share_if_resolved'])}")
        w(f"| {k} | " + " | ".join(cells) + " |")
    # counterfactual
    w("\n### Counterfactual engine runs (validation of the static closure)\n")
    w("| Mode | Scenario | Scope | Predicted | Resolved | of which dead | Both | Lost | Share before → after |")
    w("| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- |")
    for m in ms:
        for sc, v in (cf[m].get("counterfactual") or {}).items():
            for k, x in v["measures"].items():
                w(f"| {m[-1]} | {sc} | {k} | {x['predicted']} | {x['gained']} | {x['resolved_dead']} | {x['predicted_and_gained']} | {x['lost']} | {pct(x['share_before'])} → {pct(x['share_after'])} |")
    # ownership kinds from the detail
    comp_kind = {}
    for m in modes:
        for c in cf[m]["components"]["components"]:
            shape = f"{addr_kind(c['leaf']) if c['leaf'] else '?'}→{addr_kind(c['top'])}"
            comp_kind[(m, c["top"], c["event"] or "")] = f"{c['origin']}:{c['evidence']}:n={c['n']}:{shape}"
    kinds = collections.defaultdict(collections.Counter)
    for line in open(detail_path, encoding="utf-8"):
        x = json.loads(line)
        if "ownership" not in x["closure"]:
            continue
        ks = set()
        for r in x["roots"]:
            r = json.loads(r)
            if r[0] == "ownership":
                ks.add(comp_kind.get((x["config"], r[1], r[3] if r[2] == "payload" else ""), f"{r[2]}:?"))
        only = x["closure"] == ["ownership"]
        for k in ks:
            for grp in (("all", "changed") if x["changed"] else ("all",)):
                kinds[(x["config"], grp, "final" if x["date"] == "2026-12-31" else "other")][(k, only)] += 1
    w("\n### Ownership disputes by kind (unit-dates whose traced roots include one; aggregate over the grid)\n")
    for m in ms:
        for grp in ("changed", "all"):
            tot = collections.Counter()
            for sc in ("final", "other"):
                tot.update(kinds[(m, grp, sc)])
            w(f"\n{m}, {grp}:\n\n| Kind (origin:evidence:n:shape) | Involved | Ownership only |\n| --- | ---: | ---: |")
            ks = sorted({k for k, _ in tot}, key=lambda k: -(tot[(k, True)] + tot[(k, False)]))
            for k in ks:
                w(f"| {k} | {tot[(k, True)] + tot[(k, False)]} | {tot[(k, True)]} |")
    # components
    w("\n### Ownership components\n")
    w("| Mode | Components (live) | n=2 | n=3 | ≤2 | ≤4 | ≤8 | ≤16 | base | payload |")
    w("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for m in ms:
        cs = [c for c in cf[m]["components"]["components"] if c["live_dates"] > 0]
        nn = collections.Counter(c["n"] for c in cs)
        w(f"| {m[-1]} | {len(cs)} | {nn[2]} | {nn[3]} | " + " | ".join(str(sum(1 for c in cs if c['n'] <= k)) for k in (2, 4, 8, 16)) +
          f" | {sum(1 for c in cs if c['origin'] == 'base')} | {sum(1 for c in cs if c['origin'] == 'payload')} |")
    w("\nJoint interpretations per section and date (product of the live disputes' n in the section):\n")
    w("| Mode | Section-dates by product | ≤2 | ≤4 | ≤8 | ≤16 | >16 | Sections by their largest product |")
    w("| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |")
    for m in ms:
        j = {int(k): v for k, v in cf[m]["components"]["joint_by_section_date"].items()}
        mx = cf[m]["components"]["joint_by_section_max"]
        w(f"| {m[-1]} | {', '.join(f'{k}: {v}' for k, v in sorted(j.items()))} | " +
          " | ".join(str(sum(v for k2, v in j.items() if k2 <= k)) for k in (2, 4, 8, 16)) +
          f" | {sum(v for k2, v in j.items() if k2 > 16)} | {', '.join(f'{k}: {v}' for k, v in mx.items())} |")
    w("\nConstraints that could bear on each live component (counts; nothing decided):\n")
    w("| Constraint | " + " | ".join(f"{m[-1]} base | {m[-1]} payload" for m in ms) + " |")
    w("| --- | " + " | ".join("---: | ---:" for _ in ms) + " |")
    keys = [("hierarchy (chain; already applied)", lambda c: c["constraints"]["hierarchy"]),
            ("typography: PDF layout located, continuation lines only", lambda c: c["constraints"]["typography_pdf"] == "continuation_only"),
            ("typography: PDF layout located, aligned lines only", lambda c: c["constraints"]["typography_pdf"] == "aligned_only"),
            ("typography: PDF layout located, continuation then aligned", lambda c: c["constraints"]["typography_pdf"] == "continuation_then_aligned"),
            ("typography: PDF layout located, leaf on one line", lambda c: c["constraints"]["typography_pdf"] == "one_line"),
            ("typography: PDF layout located, mixed", lambda c: c["constraints"]["typography_pdf"] == "mixed"),
            ("typography: PDF layout not located or ambiguous", lambda c: c["constraints"]["typography_pdf"] in ("not_located", "ambiguous_location", "no_pdf", "no_source", "no_words")),
            ("typography: gazette view text, leaf on one line", lambda c: str(c["constraints"].get("typography_source", "")).startswith("one_line")),
            ("typography: gazette view text, leaf over several lines", lambda c: str(c["constraints"].get("typography_source", "")).startswith("multi_line")),
            ("enumeration: words begin with a list label", lambda c: c["constraints"]["words_start_with_label"]),
            ("enumeration: a later item inserted or re-enacted after the leaf", lambda c: c["constraints"]["enumeration_continuity"] > 0),
            ("designation: an operation on closing/opening words of a candidate", lambda c: c["constraints"]["designation_scope"] > 0),
            ("designation: a re-enactment of one candidate alone", lambda c: c["constraints"]["candidate_reenactment"] > 0),
            ("text substitution: old words inside the disputed words", lambda c: c["constraints"]["text_substitution"] > 0),
            ("text substitution: … and nowhere else in the target", lambda c: c["constraints"]["text_substitution_discriminating"] > 0),
            ("cross-version: a later version of the chain", lambda c: c["constraints"]["later_versions"] > 0),
            ("cross-version: a later version without a dispute", lambda c: c["constraints"]["later_versions_without_dispute"] > 0),
            ("cross-version: another version with an established owner, same words", lambda c: c["constraints"]["other_version_established_same_words"] > 0)]
    for name, f in keys:
        cells = []
        for m in ms:
            cs = [c for c in cf[m]["components"]["components"] if c["live_dates"] > 0]
            cells.append(f"{sum(1 for c in cs if c['origin'] == 'base' and f(c))} | {sum(1 for c in cs if c['origin'] == 'payload' and f(c))}")
        w(f"| {name} | " + " | ".join(cells) + " |")
    w("\nComponents with at least one constraint beyond the hierarchy:\n")
    for m in ms:
        cs = [c for c in cf[m]["components"]["components"] if c["live_dates"] > 0]
        cnt = collections.Counter()
        for c in cs:
            k = sum(1 for name, f in keys[1:] if f(c) and "not located" not in name and "view text" not in name)
            cnt[min(k, 3)] += 1
        w(f"- {m}: " + ", ".join(f"{k}{'+' if k == 3 else ''} constraints: {v}" for k, v in sorted(cnt.items())))
    # chapter XVII
    w("\n### Chapter XVII units in the population from 2016-09-01 (grid dates)\n")
    for m in ms:
        w(f"- {m}: " + "; ".join(f"{d}: {json.dumps(v, sort_keys=True)}" for d, v in cf[m]["chapter_xvii_population"].items()))
    # per-date closure, changed
    w("\n### Per grid date, changed provisions: determined, ownership and Mth. closure\n")
    w("| Date | " + " | ".join(f"{m[-1]} det. | {m[-1]} own. | {m[-1]} Mth. | {m[-1]} undet." for m in ms) + " |")
    w("| --- | " + " | ".join("---: | ---: | ---: | ---:" for _ in ms) + " |")
    for d in MAIN:
        cells = []
        for m in ms:
            S = cf[m]["by_date"][d]["changed"]
            cells.append(f"{S['determined']}/{S['units']} | +{S['closure']['ownership']['unit_dates']} | +{S['closure']['inventory_mth']['unit_dates']} | {S['undetermined']}")
        w(f"| {d} | " + " | ".join(cells) + " |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    main()
