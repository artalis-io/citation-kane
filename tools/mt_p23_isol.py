#!/usr/bin/env python3
"""Fault isolation of instruction grouping (A3 Phase 2.3, workstream `isol`, docs/a3/mt-p23-isol.md).

The grouping rule splits an amending provision into separately applied instructions only where its
parts are independent. Isolation is what that buys: a fault in one part must hold that part (and
every part atomically joined to it), and leave every independent sibling eligible. This tool shows it
by fault injection on the engine's own input, one part and one fault at a time.

Faults (each applied to one part, the "faulted part", in a copy of the engine's input events):
- `payload`: one operation's payload is corrupt and refused as the primary-evidence check refuses a
  contradicted payload (the payload changed, `certain: false`, blocker `payload_contradicted`); a
  part without a payload (a repeal) has none to corrupt;
- `target`: one operation's target is removed: it names a unit that does not exist (the section,
  subtitle, chapter or part number replaced by 997); the engine must refuse it;
- `ambiguous`: one replacement becomes ambiguous. A text operation's old words become a word that
  occurs at least twice in the target's text before the date (the engine's `occurrence` refusal); a
  re-enactment or title change gets a second, conflicting replacement of the same target in the
  same part (its orders disagree: `instruction_order`, confined to the contested unit); an
  insertion gets a second insertion of the same unit (refused in every order: `exists`); a
  whole-unit repeal has no replacement to make ambiguous;
- `intro`: the shared introductory words are removed. In mode C the driver's own rule decides: the
  act's designation is removed from the recorded formula of every carrier of the faulted part's
  formula unit (the paragraph, or the section without paragraphs, whose opening words its points
  share), and every carrier the driver's hold then finds incomplete is held (`formula_incomplete`,
  tools/mt_ledger_records.py hold_incomplete); whether the driver would regroup is recorded. In A
  and B (no driver evidence) every operation of the formula unit is held (`held`).

Groupings compared (`--variant`): `asrun` (the input's instructions), `atomic` (every part of the
group one instruction: no isolation), and `alt` (the instructions of another events file by event
id, `--alt EVENTS`: for example the grouping before `grp`).

Expected behaviour (the rule): the faulted part is held; a part applied in the same group as it (one
instruction, date and phase: the engine's atomic unit) is held (atomicity); for `intro`, every part of the same formula unit is held; a part whose target lies
strictly inside the faulted part's title change is held (the engine's fail-closed marking: a held or
refused title change marks its unit's subtree, docs/a3/mt-p23-grp.md § 2.2); every other part stays
eligible. A part held before any fault (the baseline) is reported, not compared. Observed: a part is
eligible when every one of its operations is applied at its date, else held, with the blockers on its
targets. Any difference between expected and observed is a mismatch.

  mt_p23_isol.py inject --engine E --base BASE.json --events EVENTS.jsonl --mode A|B|C
      [--driver DRIVER.json (C)] [--group G ...]
      [--variant asrun|atomic|alt ...] [--alt EVENTS.jsonl] [--faults payload,target,ambiguous,intro]
      --out OUT.json [--jobs N] [--tmp DIR] [--legacy-run REASON]
  mt_p23_isol.py regroup --events RECORDS.jsonl --index INDEX.jsonl --base BASE.json --out OUT.jsonl
      --manifest MANIFEST.json [--scope points|sections]
  mt_p23_isol.py --self-test --engine E

inject reads runs only through the run validator (tools/a3_engine_config.py,
docs/a3/mt-p23-guard.md): EVENTS.jsonl (and --alt) must be a sealed run's events, opened before
anything is read; BASE.json defaults to that run's base.json. The engine's states for each injection
are written through the validator's layout and read back through its witness check (unsealed: the
tool's own engine output). regroup is a run driver's step: its --events are the pre-engine records of
the run the driver builds, not run output.
"""
import argparse
import collections
import concurrent.futures
import copy
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

FAULTS = ("payload", "target", "ambiguous", "intro")
TEXT_OPS = ("REPLACE_TEXT", "REPEAL_TEXT", "ANNUL_TEXT")
PAYLOAD_OPS = ("REENACT", "INSERT", "REPLACE_TITLE", "REPLACE_TEXT")
POINT = re.compile(r"^(.*?§\s*\d+(?:/[A-Z])?(?:\s*\(\d+[a-z]?\))?)\s+([a-z]{1,2})\)(?:\s+[a-z]{2}\))?$")


def jl(p):
    with open(p, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def canon(a):
    """The state's spelling of an address (the ledger writes "alcim:" for "alcím:")."""
    return "alcím:" + a[6:] if a.startswith("alcim:") else a


def targets(e):
    ts = e.get("targets") if e.get("targets") is not None else [e.get("target")]
    return [canon(t["from"] if isinstance(t, dict) else t) for t in ts if t is not None]


# ---- the population ------------------------------------------------------------------------------

def population_c(events, driver):
    """Mode C: every carrier section with several carrier provisions (the driver's grouping): its parts
    are the carrier provisions, each with its events and its formula unit (the carrier's paragraph, or
    its section without paragraphs)."""
    by_ledger = collections.defaultdict(list)
    for e in events:
        lid = (e.get("provenance") or {}).get("ledger")
        if lid:
            by_ledger[lid].append(e["id"])
    out = []
    for g in driver.get("grouping") or []:
        if len(g["candidates"]) < 2:
            continue
        parts = []
        for c in g["candidates"]:
            ids = [i for lid in c["ledger"] for i in by_ledger.get(lid, [])]
            if ids:
                parts.append({"part": c["carrier"], "events": ids, "unit": c["instruction_unit"] or c["carrier"]})
        if len(parts) > 1:
            out.append({"group": g["group"], "decision": g["decision"], "parts": parts,
                        "candidates": g["candidates"], "points": driver.get("instruction") == "points"})
    return out


def population_ab(events):
    """Modes A and B: every paragraph (or section without paragraphs) whose points (lettered or
    numbered) the run gives as separate instructions: its parts are those instructions, and they share
    one formula unit."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mt_ledger_records as R
    units = collections.OrderedDict()
    for e in events:
        car = (e.get("provenance") or {}).get("carrier")
        inst = e.get("instrument") or ""
        if not car or e["op"] in ("COMMENCE", "UNKNOWN") or not car.startswith(inst + " "):
            continue
        c = R.norm(car[len(inst) + 1:])
        m = R.CARRIER.match(c)
        if not m or (m.group(4) is None and not re.match(r"\s*\d{1,2}\.(?!\s*§)", c[m.end():])):
            continue
        u = units.setdefault(f"{inst} {R.carrier_unit(c)}", collections.OrderedDict())
        x = u.setdefault(e["instruction"], {"carriers": set(), "events": []})
        x["carriers"].add(car)
        x["events"].append(e["id"])
    out = []
    for unit, ins in units.items():
        if len(ins) < 2:
            continue
        parts = [{"part": " + ".join(sorted(x["carriers"])), "instruction": k, "events": x["events"], "unit": unit}
                 for k, x in ins.items()]
        out.append({"group": unit, "decision": "points apart", "parts": parts})
    return out


# ---- groupings and faults -----------------------------------------------------------------------

def variant(events, group, kind, alt=None):
    """The events with the group's instructions as the variant gives them; "after" references follow."""
    ids = {i for p in group["parts"] for i in p["events"]}
    evs = copy.deepcopy(events)
    if kind == "asrun":
        return evs
    ren = {}
    for e in evs:
        if e["id"] not in ids:
            continue
        new = group["group"] + "#isol-atomic" if kind == "atomic" else alt[e["id"]]
        ren.setdefault(e["instruction"], new)
        e["instruction"] = new
    for e in evs:
        if e.get("after"):
            e["after"] = [dict(a, instruction=ren.get(a["instruction"], a["instruction"])) if isinstance(a, dict)
                          else ren.get(a, a) for a in e["after"]]
    return evs


def absent(t):
    """A unit that does not exist: the section, subtitle, chapter or part number replaced by 997."""
    if t.startswith("§"):
        return re.sub(r"^§ \d+(?:/[A-Z])?", "§ 997", t)
    m = re.match(r"^(alcím|alcim|fejezet|rész):", t)
    return (m.group(1) + ":997") if m else "§ 997"


def repeated_word(text):
    """A word of the text that occurs at least twice (the longest such, then the first), or None."""
    if not text:
        return None
    words = re.findall(r"\w{3,}", text)
    c = collections.Counter(words)
    rep = [w for w in words if c[w] >= 2 and text.count(w) >= 2]
    return max(rep, key=len) if rep else None


def apply_fault(events, group, part, kind, pretext, cont=None):
    """(events with the fault, description) or None when the fault does not apply to the part."""
    evs = copy.deepcopy(events)
    byid = {e["id"]: e for e in evs}
    mine = [byid[i] for i in part["events"] if i in byid]
    if kind == "payload":
        e = next((x for x in mine if x["op"] in PAYLOAD_OPS and x.get("new")), None)
        if e is None:
            return None
        e["new"] = e["new"] + " [isol: corrupt]"
        e.pop("payload_lines", None)  # the line evidence was the original payload's
        e["certain"] = False
        e["blockers"] = list(e.get("blockers") or []) + [
            {"code": "payload_contradicted", "evidence": {"isol": "fault injection: payload corrupted"}}]
        return evs, {"event": e["id"], "op": e["op"]}
    if kind == "target":
        e = next((x for x in mine if targets(x)), None)
        if e is None:
            return None
        if e.get("targets") is not None:
            e["targets"] = [dict(t, **{"from": absent(t["from"]), "to": absent(t["to"])}) if isinstance(t, dict)
                            else absent(t) for t in e["targets"]]
        else:
            t = e["target"]
            e["target"] = dict(t, **{"from": absent(t["from"]), "to": absent(t["to"])}) if isinstance(t, dict) \
                else absent(t)
        return evs, {"event": e["id"], "op": e["op"], "target": targets(e)}
    if kind == "ambiguous":
        for e in mine:
            if e["op"] in TEXT_OPS and e.get("old"):
                w = None
                for t in targets(e):
                    w = repeated_word(pretext.get(t))
                    if w:
                        break
                if w:
                    e["old"] = w
                    e["all_occurrences"] = False
                    return evs, {"event": e["id"], "op": e["op"], "variant": "old words occur twice", "old": w}
        e = next((x for x in mine if x["op"] in ("REENACT", "INSERT", "REPLACE_TITLE") and x.get("new")), None)
        if e is None:
            return None
        variant = "a second insertion of the same unit" if e["op"] == "INSERT" else "a conflicting second replacement"
        d = copy.deepcopy(e)
        d["id"] = e["id"] + ":isol-conflict"
        d["new"] = e["new"].rstrip() + " [isol: another reading]"
        d.pop("payload_lines", None)
        pos = list(d.get("position") or [0, 0])
        d["position"] = pos[:-1] + [pos[-1] + 1] if pos else [0, 1]
        evs.insert(evs.index(e) + 1, d)
        return evs, {"event": e["id"], "op": e["op"], "variant": variant, "added": d["id"]}
    if kind == "intro":
        held = [p for p in group["parts"] if p["unit"] == part["unit"]]
        code, ev0, regroup = "held", {"isol": "fault injection: shared introductory words removed",
                                      "unit": part["unit"]}, None
        if group.get("candidates"):
            # mode C: the driver's own rule decides, on its recorded evidence with the act removed from
            # the formula unit: which carriers it holds (formula_incomplete) and whether it regroups
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import mt_ledger_records as R
            cc = copy.deepcopy(group["candidates"])
            for X in cc:
                if (X["instruction_unit"] or X["carrier"]) == part["unit"]:
                    ex = X.get("extent") or {}
                    for f in (ex.get("formula"), (ex.get("point") or {}).get("formula")):
                        if f:
                            f["act"] = False
            pts = group.get("points", False)
            hold = {X["carrier"]: R.incomplete_formula(X, pts) for X in cc}
            held = [p for p in group["parts"] if hold.get(p["part"])]
            code, ev0 = "formula_incomplete", None
            regroup = {"held_by_driver": [p["part"] for p in held]}
            if cont is not None:
                regroup["regrouped"] = (R.group_independent(cc, cont, True, True, pts)[0] !=
                                        R.group_independent(group["candidates"], cont, True, True, pts)[0])
        n = 0
        for p in held:
            for i in p["events"]:
                if i in byid:
                    x = byid[i]
                    x["certain"] = False
                    x["blockers"] = list(x.get("blockers") or []) + [
                        {"code": code, "evidence": ev0 or hold[p["part"]]}]
                    n += 1
        return evs, {"unit": part["unit"], "parts_held": [p["part"] for p in held], "events_held": n,
                     **({"driver": regroup} if regroup else {})}
    raise ValueError(kind)


# ---- the engine ----------------------------------------------------------------------------------

_G = None     # the validator's session (a3_engine_config.guard), set by main or the self-test
_ENGINE = {}  # engine path -> its configuration (a3_engine_config.engine_config), read once


def engine_config(engine):
    if engine not in _ENGINE:
        _ENGINE[engine] = a3_engine_config.engine_config(engine)
    return _ENGINE[engine]


def run_engine(engine, base, events, dates, tmp):
    """the engine's states at the dates, written through the validator's layout and read back through
    its witness check (unsealed: this tool's own engine output): {date: (applied ids, units)}"""
    os.makedirs(tmp, exist_ok=True)
    L = a3_engine_config.layout(tmp)
    with open(L.events, "w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
    shutil.rmtree(L.states, ignore_errors=True)
    os.makedirs(L.states)
    cmd = [engine, "--base", base, "--events", L.events, "--out", L.states]
    for d in sorted(set(dates)):
        cmd += ["--date", d]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(f"engine exit {r.returncode}: {r.stderr[-800:]}")
    run = _G.open_states(L.states, L.events, engine=engine_config(engine), unsealed=True)
    res = {}
    for d in sorted(set(dates)):
        res[d] = (set(run.applied(d)), run.state(d))
    shutil.rmtree(tmp, ignore_errors=True)
    return res


def observe(part, byid, res, orig=None):
    """eligible (every operation applied at its date and every target determined) or held, with the
    blockers on its targets (the original targets as well, when the fault moved one)."""
    mine = [byid[i] for i in part["events"] if i in byid]
    dated = [e for e in mine if e.get("effective")]
    if not dated:
        return {"status": "no date", "blockers": []}
    ok, blk, det = True, set(), []
    for e in dated:
        applied, units = res[e["effective"]]
        if e["id"] not in applied:
            ok = False
        ts = targets(e) + [t for t in targets((orig or {}).get(e["id"]) or {}) if t not in targets(e)]
        for t in ts:
            u = units.get(t)
            if u is not None:
                det.append(bool(u.get("determined")))
                blk |= {b["code"] for b in u.get("blockers") or []}
    ok = ok and all(det)
    return {"status": "eligible" if ok else "held", "blockers": sorted(blk), "targets_determined": det}


# ---- expectations --------------------------------------------------------------------------------

def strictly_inside(t, x, cont):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mt_ledger_records as R
    return R.strictly_inside(t, x, cont)


def expected(group, fpart, q, kind, ins, byid, cont, desc):
    """What the rule expects of part q when part fpart has the fault: (status, why). A conflicting
    second reading (desc variant "a conflicting second replacement") is no refusal: the engine's order
    rule for one instruction's operations (iorder) applies the instruction and leaves only the units
    its orders disagree on undetermined, so it holds no other part, joined or not."""
    if q is fpart:
        return "held", "the faulted part"
    contest = desc.get("variant") == "a conflicting second replacement"
    if contest:
        hit = set(targets(byid.get(desc["event"]) or {}))
        if any(set(targets(byid.get(j) or {})) & hit for j in q["events"]):
            return "held", "shares the contested target"
        return "eligible", "a contested unit holds no other unit (iorder)"
    if ins[q["part"]] & ins[fpart["part"]]:
        return "held", "same instruction, date and phase (atomicity)"
    if kind == "intro" and q["unit"] == fpart["unit"]:
        return "held", "shares the removed introductory words"
    for i in fpart["events"]:
        e = byid.get(i)
        if kind == "target" or e is None or e["op"] != "REPLACE_TITLE":
            continue  # a title change moved to an absent unit marks nothing of its own unit
        for x in targets(e):
            for j in q["events"]:
                for t in targets(byid.get(j) or {}):
                    if cont is not None and strictly_inside(t, x, cont):
                        return "held", "inside the faulted part's title change (fail-closed marking)"
    return "eligible", "independent sibling"


def phase(e):
    """The engine's phase of an event within its date (pre-commencement, commencement, amendment)."""
    return 0 if e.get("pre_commencement") else 1 if e["op"] == "COMMENCE" else 2


def day_before(d):
    return (datetime.date.fromisoformat(d) - datetime.timedelta(days=1)).isoformat()


def inject(engine, base, events, groups, variants, faults, alt=None, jobs=6, tmp=None, cont=None):
    """The fault matrix: for every group, variant, faulted part and fault, every part's expected and
    observed status, with each part's baseline."""
    tmp = tmp or tempfile.mkdtemp(prefix="isol-")
    tasks, meta = [], []
    out = []
    for g in groups:
        ids = {i for p in g["parts"] for i in p["events"]}
        dates = sorted({e["effective"] for e in events if e["id"] in ids and e.get("effective")})
        if not dates:
            out.append({"group": g["group"], "skipped": "no dated operation"})
            continue
        # the targets' texts before the group's first date (for the ambiguous replacement)
        pre = run_engine(engine, base, events, [day_before(dates[0])], os.path.join(tmp, "pre"))
        units = pre[day_before(dates[0])][1]
        pretext = {a: u.get("text") or u.get("own_text") for a, u in units.items()}
        rec = {"group": g["group"], "decision": g["decision"], "dates": dates,
               "parts": [{"part": p["part"], "unit": p["unit"], "events": p["events"]} for p in g["parts"]],
               "variants": {}}
        out.append(rec)
        for v in variants:
            evs = variant(events, g, v, alt)
            byid = {e["id"]: e for e in evs}
            ins = {p["part"]: {(byid[i]["instruction"], byid[i].get("effective"), phase(byid[i]))
                               for i in p["events"] if i in byid} for p in g["parts"]}
            rv = {"instructions": {k: sorted({x[0] for x in s}) for k, s in ins.items()}, "baseline": None,
                  "faults": []}
            rec["variants"][v] = rv
            k = len(tasks)
            tasks.append((evs, dates, os.path.join(tmp, f"t{k}")))
            meta.append(("base", rv, g, None, None, None, byid, ins, byid))
            for fp in g["parts"]:
                for f in faults:
                    r = apply_fault(evs, g, fp, f, pretext, cont)
                    if r is None:
                        rv["faults"].append({"part": fp["part"], "fault": f, "applicable": False})
                        continue
                    fe, desc = r
                    k = len(tasks)
                    tasks.append((fe, dates, os.path.join(tmp, f"t{k}")))
                    item = {"part": fp["part"], "fault": f, "applicable": True, "injected": desc}
                    rv["faults"].append(item)
                    meta.append(("fault", rv, g, fp, f, item, {e["id"]: e for e in fe}, ins, byid))
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
        results = list(ex.map(lambda t: run_engine(engine, base, *t), tasks))
    for (kind, rv, g, fp, f, item, byid, ins, orig), res in zip(meta, results):
        if kind == "base":
            rv["baseline"] = {p["part"]: observe(p, byid, res) for p in g["parts"]}
    for (kind, rv, g, fp, f, item, byid, ins, orig), res in zip(meta, results):
        if kind != "fault":
            continue
        rows = []
        for q in g["parts"]:
            base_q = rv["baseline"][q["part"]]
            obs = observe(q, byid, res, orig)
            if base_q["status"] != "eligible":
                rows.append({"part": q["part"], "baseline": base_q["status"], "baseline_blockers": base_q["blockers"],
                             "observed": obs["status"], "blockers": obs["blockers"], "expected": None,
                             "match": None})
                continue
            st, why = expected(g, fp, q, f, ins, orig, cont, item["injected"])
            rows.append({"part": q["part"], "baseline": "eligible", "expected": st, "why": why,
                         "observed": obs["status"], "blockers": obs["blockers"], "match": st == obs["status"]})
        item["siblings"] = rows
    shutil.rmtree(tmp, ignore_errors=True)
    return out


def summary(matrix):
    s = collections.Counter()
    mism = []
    for g in matrix:
        for v, rv in (g.get("variants") or {}).items():
            for it in rv["faults"]:
                if not it["applicable"]:
                    s[(v, "not applicable")] += 1
                    continue
                for r in it["siblings"]:
                    if r["match"] is None:
                        s[(v, "held at baseline")] += 1
                        continue
                    self_ = r["part"] == it["part"]
                    key = ("faulted" if self_ else "sibling") + f" expected {r['expected']} observed {r['observed']}"
                    s[(v, key)] += 1
                    if not r["match"]:
                        mism.append({"group": g["group"], "variant": v, "faulted": it["part"], "fault": it["fault"],
                                     "part": r["part"], "expected": r["expected"], "why": r["why"],
                                     "observed": r["observed"], "blockers": r["blockers"]})
    by = collections.defaultdict(dict)
    for (v, k), n in sorted(s.items()):
        by[v][k] = n
    base = collections.defaultdict(collections.Counter)
    per = []
    for g in matrix:
        row = {"group": g["group"], "parts": len(g.get("parts") or [])}
        for v, rv in (g.get("variants") or {}).items():
            c = collections.Counter(x["status"] for x in rv["baseline"].values())
            base[v].update(c)
            row[v] = c.get("eligible", 0)
        per.append(row)
    return {"counts": dict(by), "baseline_parts": {v: dict(c) for v, c in base.items()},
            "baseline_eligible_by_group": per, "mismatches": mism}


# ---- the shared criterion in modes A and B (correction 10) -----------------------------------------

def expand_range(fr, to):
    """The members of a range {from, to} whose last labels are numbers or single letters under one
    parent (§ 205-§ 206, § 158 (1)-(2), § 295 (1) h)-i)); None when they cannot be enumerated."""
    pf, pt = fr.rsplit(" ", 1) if " " in fr else ("", fr), to.rsplit(" ", 1) if " " in to else ("", to)
    (fa, la), (ta, lb) = pf, pt
    if fa != ta:
        return None
    for pat, fmt in ((r"^(\d+)$", "{}"), (r"^\((\d+)\)$", "({})"), (r"^([a-z])\)$", "{})")):
        ma, mb = re.match(pat, la), re.match(pat, lb)
        if ma and mb:
            a, b = ma.group(1), mb.group(1)
            seq = [str(k) for k in range(int(a), int(b) + 1)] if a.isdigit() else \
                [chr(k) for k in range(ord(a), ord(b) + 1)]
            if not seq or len(seq) > 60:
                return None
            return [(fa + " " if fa else "") + fmt.format(x) for x in seq]
    return None


def regroup_ab(events, idx, vdir, cont, scope="points"):
    """Modes A and B: the records (instructions) of one amending section judged by correction 10's
    criterion (tools/mt_ledger_records.py pair_criteria with parts and points). Records that fail any
    criterion become one instruction (transitively); a record whose (distributed) formula lacks the act
    or a predicate is held (`formula_incomplete`, the driver's hold), not joined. scope "points" (the
    default): only the records whose carriers are points of one formula unit are judged (with each
    other); every other record stays its own instruction. scope "sections": every record of an
    amending section, as the driver judges ledger carriers (at section level the ledger's carriers,
    not a dependency between points, decide what C joins). Returns (events with their instructions, the grouping record)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mt_ledger_records as R
    views, layouts, issues, vlines = {}, {}, {}, {}
    groups = collections.OrderedDict()
    for e in events:
        car = (e.get("provenance") or {}).get("carrier")
        if e["op"] in ("COMMENCE", "UNKNOWN") or not car or not e.get("instrument"):
            continue
        c = car[len(e["instrument"]) + 1:] if car.startswith(e["instrument"] + " ") else car
        unit = R.carrier_unit(c)
        sec = re.match(r"§ (\S+)", unit).group(1) if unit else c
        if scope != "points":
            g = groups.setdefault(f'{e["instrument"]}#{sec}', collections.OrderedDict())
        else:
            m = R.CARRIER.match(R.norm(c))
            if not m or (m.group(4) is None and not re.match(r"\s*\d{1,2}\.(?!\s*§)", R.norm(c)[m.end():])):
                continue
            g = groups.setdefault(f'{e["instrument"]}#{unit}', collections.OrderedDict())
        g.setdefault(e["instruction"], {"carrier": c, "events": []})["events"].append(e)

    def extent(inst, carrier, ev0):
        x = idx.get(inst) or {}
        if "file" not in x:
            return {"unit": R.carrier_unit(carrier), "error": "no view"}
        vf = os.path.join(vdir, x["file"])
        if vf not in views:
            views[vf] = open(vf, encoding="utf-8", newline="").read()
            layouts[vf] = R.view_layout(views[vf])
            offs, k = [], 0
            for ln in views[vf].split("\n"):
                offs.append((k, R.corr_norm(ln)))
                k += len(ln) + 1
            vlines[vf] = offs
        view, lay = views[vf], layouts[vf]
        ex = dict(R.carrier_extent(lay, carrier), view=x["file"])
        if "span" not in ex:
            return ex
        it, sp = x.get("issue_text"), (ev0.get("provenance") or {}).get("issue_span")
        if not (it and sp and os.path.exists(it)):
            ex["corroborated"], ex["corroboration"] = False, "no record span"
        else:
            if it not in issues:
                issues[it] = open(it, "rb").read()
            raw = issues[it]
            a = raw.rfind(b"\n", 0, sp[0]) + 1
            b = raw.find(b"\n", sp[0])
            rec = R.corr_norm(raw[a:b if b >= 0 else len(raw)].decode("utf-8", "replace"))
            occ = [k for k, ln in vlines[vf] if rec and ln == rec]
            first = view.rfind("\n", 0, ex["span"][0]) + 1
            inside = [k for k in occ if first <= k < ex["span"][1]]
            ex["corroborated"] = bool(occ) and len(inside) == len(occ)
            ex["corroboration"] = {"record_line": rec[:120], "view_lines": len(occ), "inside_extent": len(inside)}
        dep = lay["depth"]
        words = R.own_words(view, dep, ex["span"])
        ab = R.act_abbreviations(view)
        ex.update(own_words=words[:300], cross_references=R.cross_references(words),
                  quotations=R.quotes_in(view, dep, ex["span"]), formula=R.own_formula(words, ab),
                  renumbering=[m.group(0) for m in R.RENUMBER.finditer(words)])
        pf = R.point_formula(view, dep, lay, carrier, ab)
        if pf is not None:
            ex["point"] = pf
        return ex

    record, name, held = [], {}, {}
    for gk, recs in groups.items():
        keys = list(recs)
        cands = []
        for k in keys:
            r = recs[k]
            evs = r["events"]
            c = {"carrier": r["carrier"], "instruction_unit": R.carrier_unit(r["carrier"]), "ledger": [k],
                 "targets": [], "unresolved": [], "ranges": [], "spans": [], "payload_blockers": [], "dates": [],
                 "time_unresolved": [], "uncertain": [], "operations": [],
                 "needs_quotation": any(e["op"] in ("REENACT", "INSERT", "REPLACE_TITLE") or e.get("new")
                                        for e in evs)}
            for e in evs:
                ts, rs = [], []
                for t in (e.get("targets") if e.get("targets") is not None else [e.get("target")]):
                    if isinstance(t, dict):
                        mem = expand_range(t["from"], t["to"])
                        ts += mem if mem else [t["from"], t["to"]]
                        if mem is None:
                            rs.append([None, t["from"], t["to"]])
                    elif t is not None:
                        ts.append(t)
                ts = [R.canon(t) for t in ts]
                c["targets"] += ts
                c["unresolved"] += [{"ledger": e["id"], "target": t} for t in ts if R.chain(t, cont) is None]
                c["ranges"] += [{"ledger": e["id"], "range": x} for x in rs]
                if e.get("effective") is None:
                    c["time_unresolved"].append(e["id"])
                else:
                    c["dates"].append({"event": e["id"], "effective": e["effective"], "source": "record"})
                if not e.get("certain", True):
                    c["uncertain"].append({"event": e["id"], "blockers": [b["code"] for b in e.get("blockers") or []]})
                # the record's commencement is its determined date (no wording to name another part)
                cm = (e.get("provenance") or {}).get("commences")
                c["operations"].append({"ledger": e["id"], "op": e["op"], "targets": ts, "ranges": [x for x in rs],
                                        "commences": cm if isinstance(cm, str) or cm is None else
                                        json.dumps(cm, ensure_ascii=False, sort_keys=True)})
            c["extent"] = extent(evs[0]["instrument"], r["carrier"], evs[0])
            cands.append(c)
        for k, X in zip(keys, cands):
            ev = R.incomplete_formula(X, True)
            if ev is not None:
                for e in recs[k]["events"]:
                    held[e["id"]] = ev
        if len(cands) == 1:
            continue
        comps, fails, npairs = R.group_independent(cands, cont, True, True, True)
        names = []
        for comp in comps:
            ks = [keys[i] for i in comp]
            nm = ks[0] if len(ks) == 1 else ks[0] + "+" + "+".join(k.split("#")[-1] for k in ks[1:])
            names.append(nm)
            for k in ks:
                name[k] = nm
        record.append({"group": gk, "decision": "split" if len(comps) > 1 else "kept", "candidates": cands,
                       "components": [[cands[i]["carrier"] for i in c] for c in comps], "instructions": names,
                       "pairs": len(cands) * (len(cands) - 1) // 2, "pairs_independent": npairs,
                       "pairs_failing": fails})
    out = copy.deepcopy(events)
    for e in out:
        if e["id"] in held:
            e["certain"] = False
            e["blockers"] = list(e.get("blockers") or []) + [{"code": "formula_incomplete", "evidence": held[e["id"]]}]
        if e["instruction"] in name:
            e["instruction"] = name[e["instruction"]]
        if e.get("after"):
            e["after"] = [dict(a, instruction=name.get(a["instruction"], a["instruction"])) if isinstance(a, dict)
                          else name.get(a, a) for a in e["after"]]
    return out, record


# ---- self-test -------------------------------------------------------------------------------------

def fixture():
    """A synthetic act: subtitle 5 holding § 9 with three paragraphs and § 10; § 59 outside it. One
    amending section: (3) retitles subtitle 5, (4) re-enacts § 9 (1), (34) a)-c) replace words in
    § 9 (2), § 9 (3) and § 59 (points of one paragraph)."""
    def u(a, k, text, title=None, at=0):
        return {"address": a, "kind": k, "state": "awaiting", "text": text, "close": "", "title": title,
                "spans": {"text": [at, at + 1], "close": [at + 1, at + 1]}}
    units = [u("", "act", "", at=0),
             u("alcím:5", "subtitle", "5. ", "A személyhez fűződő jogok védelme\n", at=10),
             u("§ 9", "section", "9. § ", at=20),
             u("§ 9 (1)", "paragraph", "(1) A munkavállaló személyhez fűződő jogát védeni kell.\n", at=21),
             u("§ 9 (2)", "paragraph", "(2) A munkavállaló személyhez fűződő joga korlátozható, ha a korlátozás "
               "szükséges; a korlátozás arányos.\n", at=22),
             u("§ 9 (3)", "paragraph", "(3) A személyhez fűződő jogáról a munkavállaló lemondhat, ha a lemondás "
               "írásban történik.\n", at=23),
             u("§ 10", "section", "10. § A munkáltató a munkavállaló adatait kezelheti, ha az adatok kezelése "
               "szükséges.\n", at=30),
             u("alcím:6", "subtitle", "6. ", "Egyéb rendelkezések\n", at=40),
             u("§ 59", "section", "59. § A 127–133. §-ban foglaltakat a munkavállaló a 127–133. §-ban írt módon "
               "alkalmazza.\n", at=50)]
    base = {"format": "cik-a3-mt-base/1", "bytes": 0, "fragments": [], "named": [], "units": units}

    def ev(i, ins, op, tgt, new=None, old=None, pos=0, eff="2014-03-15", carrier=None):
        return {"id": i, "instruction": ins, "instrument": "TV/2013/252", "op": op, "target": tgt, "new": new,
                "old": old, "effective": eff, "promulgated": "2013-12-30", "position": [100, pos], "certain": True,
                "blockers": [], "scope": {"kind": "title" if op == "REPLACE_TITLE" else "whole", "n": None},
                "all_occurrences": False, "provenance": {"ledger": i, "carrier": carrier}}
    com = {"id": "c", "instruction": "base", "instrument": "TV/2012/1", "op": "COMMENCE", "target": "",
           "effective": "2012-07-01", "promulgated": "2012-01-06", "position": [0, 0], "certain": True, "blockers": []}
    S = "TV/2013/252#"
    events = [com,
              ev("t3", S + "§ 175 (3)", "REPLACE_TITLE", "alcim:5", "5. A személyiségi jogok védelme", pos=1,
                 carrier="§ 175 (3)"),
              ev("r4", S + "§ 175 (4)", "REENACT", "§ 9 (1)", "(1) A munkavállaló személyiségi jogát védeni kell.\n",
                 pos=2, carrier="§ 175 (4)"),
              ev("a", S + "§ 175 (34)", "REPLACE_TEXT", "§ 9 (2)", "személyiségi joga", "személyhez fűződő joga",
                 pos=3, carrier="§ 175 (34) a)"),
              ev("b", S + "§ 175 (34)", "REPLACE_TEXT", "§ 9 (3)", "személyiségi jogáról",
                 "személyhez fűződő jogáról", pos=4, carrier="§ 175 (34) b)"),
              ev("d", S + "§ 175 (34)", "REPLACE_TEXT", "§ 59", "a 127–132. §-ban", "a 127–133. §-ban", pos=5,
                 carrier="§ 175 (34) d)")]
    return base, events


def self_test(engine):
    global _G
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mt_ledger_records as R
    _G = a3_engine_config.guard("mt_p23_isol self-test", a3_engine_config.fixture_args())
    tmp = tempfile.mkdtemp(prefix="isol-test-")
    try:
        assert absent("§ 9 (2)") == "§ 997 (2)" and absent("alcím:5") == "alcím:997" and absent("§ 11/A") == "§ 997"
        assert repeated_word("a b korlátozás x korlátozás") == "korlátozás" and repeated_word("egy kettő") is None
        base, events = fixture()
        bp = os.path.join(tmp, "base.json")
        with open(bp, "w", encoding="utf-8") as f:
            json.dump(base, f, ensure_ascii=False)
        cont = R.containers(base["units"])
        # the paragraph-level grouping (grp): (3), (4) and (34) apart, (34)'s points one instruction
        par = {"group": "TV/2013/252#175", "decision": "split", "parts": [
            {"part": "§ 175 (3)", "events": ["t3"], "unit": "§ 175 (3)"},
            {"part": "§ 175 (4)", "events": ["r4"], "unit": "§ 175 (4)"},
            {"part": "§ 175 (34)", "events": ["a", "b", "d"], "unit": "§ 175 (34)"}]}
        m = inject(engine, bp, events, [par], ["asrun", "atomic"], FAULTS, jobs=4, tmp=os.path.join(tmp, "w1"),
                   cont=cont)
        s = summary(m)
        assert not s["mismatches"], s["mismatches"]
        rv = m[0]["variants"]
        assert all(x["status"] == "eligible" for x in rv["asrun"]["baseline"].values()), rv["asrun"]["baseline"]

        def row(v, part, fault, q):
            it = next(x for x in rv[v]["faults"] if x["part"] == part and x["fault"] == fault)
            return next(r for r in it["siblings"] if r["part"] == q)
        # split: a fault in (34) leaves (3) and (4) eligible; atomic: it holds them
        for f in ("payload", "target", "ambiguous", "intro"):
            assert row("asrun", "§ 175 (34)", f, "§ 175 (4)")["observed"] == "eligible", f
            assert row("asrun", "§ 175 (34)", f, "§ 175 (3)")["observed"] == "eligible", f
            assert row("atomic", "§ 175 (34)", f, "§ 175 (4)")["observed"] == "held", f
            assert row("asrun", "§ 175 (34)", f, "§ 175 (34)")["observed"] == "held", f
        # a fault in (4) leaves (34) eligible when split; the title change (3) held marks subtitle 5's
        # subtree, so (4) and (34)'s § 9 points are held too (fail closed), § 59 is outside it
        assert row("asrun", "§ 175 (4)", "target", "§ 175 (34)")["observed"] == "eligible"
        r = row("asrun", "§ 175 (3)", "payload", "§ 175 (4)")
        assert r["expected"] == "held" and r["observed"] == "held" and "inside" in r["why"], r
        # the ambiguous replacement: a text operation's old words occur twice; a title change gets a
        # conflicting second reading (its orders disagree)
        it = next(x for x in rv["asrun"]["faults"] if x["part"] == "§ 175 (34)" and x["fault"] == "ambiguous")
        assert it["injected"]["variant"] == "old words occur twice", it
        it = next(x for x in rv["asrun"]["faults"] if x["part"] == "§ 175 (3)" and x["fault"] == "ambiguous")
        assert it["injected"]["variant"] == "a conflicting second replacement", it
        r = row("asrun", "§ 175 (3)", "ambiguous", "§ 175 (3)")
        assert r["observed"] == "held" and "instruction_order" in r["blockers"], r
        # the point-level grouping: (34) a), b), d) apart, sharing the paragraph's words
        ev2 = copy.deepcopy(events)
        for e in ev2:
            if e["id"] in ("a", "b", "d"):
                e["instruction"] = "TV/2013/252#" + e["provenance"]["carrier"]
        pts = {"group": "TV/2013/252 § 175 (34)", "decision": "points apart", "parts": [
            {"part": "§ 175 (34) a)", "events": ["a"], "unit": "§ 175 (34)"},
            {"part": "§ 175 (34) b)", "events": ["b"], "unit": "§ 175 (34)"},
            {"part": "§ 175 (34) d)", "events": ["d"], "unit": "§ 175 (34)"}]}
        m2 = inject(engine, bp, ev2, [pts], ["asrun", "atomic"], FAULTS, jobs=4, tmp=os.path.join(tmp, "w2"), cont=cont)
        s2 = summary(m2)
        assert not s2["mismatches"], s2["mismatches"]
        rv = m2[0]["variants"]
        assert row("asrun", "§ 175 (34) a)", "payload", "§ 175 (34) d)")["observed"] == "eligible"
        assert row("asrun", "§ 175 (34) a)", "intro", "§ 175 (34) d)")["expected"] == "held"
        assert row("asrun", "§ 175 (34) a)", "intro", "§ 175 (34) d)")["observed"] == "held"
        assert row("atomic", "§ 175 (34) a)", "payload", "§ 175 (34) d)")["observed"] == "held"
        # the comparison catches a mismatch: an isolation the engine does not give is reported
        bad = copy.deepcopy(m2)
        it = next(x for x in bad[0]["variants"]["asrun"]["faults"] if x["fault"] == "payload")
        r = next(r for r in it["siblings"] if r["part"] != it["part"])
        r["observed"], r["match"] = "held", False
        assert len(summary(bad)["mismatches"]) == 1
        # population readers
        drv = {"grouping": [{"group": "G", "decision": "split", "candidates": [
            {"carrier": "§ 1 (1)", "instruction_unit": "§ 1 (1)", "ledger": ["t3"]},
            {"carrier": "§ 1 (2)", "instruction_unit": "§ 1 (2)", "ledger": ["r4"]}]},
            {"group": "H", "decision": "single candidate", "candidates": [
                {"carrier": "§ 2", "instruction_unit": "§ 2", "ledger": ["a"]}]}]}
        pc = population_c(events, drv)
        assert [g["group"] for g in pc] == ["G"] and pc[0]["parts"][1]["events"] == ["r4"]
        pe = copy.deepcopy(events)
        for e, car in zip(pe[1:], ("§ 175 (3)", "§ 175 (4)", "§ 175 (34) a)", "§ 175 (34) b)", "§ 176 1.")):
            e["provenance"]["carrier"] = "TV/2013/252 " + car
            e["instruction"] = "v#" + e["id"]
        pe.append(dict(pe[-1], id="e", instruction="v#e", provenance={"carrier": "TV/2013/252 § 176 2."}))
        pa = population_ab(pe)
        assert [(g["group"], [p["events"] for p in g["parts"]]) for g in pa] == [
            ("TV/2013/252 § 175 (34)", [["a"], ["b"]]), ("TV/2013/252 § 176", [["d"], ["e"]])], pa
        # regroup (modes A and B, correction 10): independent points apart, subpoints of one point joined
        d = os.path.join(tmp, "rg")
        os.makedirs(os.path.join(d, "i"))
        txt = ("1. § A munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.) 5. §-a hatályát "
               "veszti.\n2. § Az Mt.\na) 3. §-ában a „p” szövegrész helyébe a „q” szöveg,\nb) 2. §-ában a „r” "
               "szövegrész helyébe az „s” szöveg,\nc) 4. §-ában\nca) a „t” szövegrész helyébe az „u” szöveg,\n"
               "cb) a „v” szövegrész helyébe a „w” szöveg\nlép.\n")
        with open(os.path.join(d, "i", "v.txt"), "w", encoding="utf-8", newline="") as f:
            f.write(txt)
        with open(os.path.join(d, "issue.txt"), "w", encoding="utf-8", newline="") as f:
            f.write(txt)
        raw = txt.encode("utf-8")
        idx = {"TV/2020/1": {"key": "TV/2020/1", "file": "i/v.txt", "issue_text": os.path.join(d, "issue.txt")}}

        def rec(i, car, line, tgt, old, new):
            at = raw.index(line.encode("utf-8"))
            return {"id": i, "instruction": "v.txt#" + i, "instrument": "TV/2020/1", "op": "REPLACE_TEXT",
                    "targets": [tgt], "old": old, "new": new, "effective": "2021-01-01", "certain": True,
                    "provenance": {"carrier": "TV/2020/1 " + car, "issue_span": [at, at + len(line.encode("utf-8"))],
                                   "commences": {"date": "2021-01-01", "kind": "absolute"}}}
        ab = [events[0], rec("1", "§ 2 a)", "a) 3. §-ában", "§ 3", "p", "q"), rec("2", "§ 2 b)", "b) 2. §-ában", "§ 2", "r", "s"),
              rec("3", "§ 2 c) ca)", "ca) a „t”", "§ 4", "t", "u"), rec("4", "§ 2 c) cb)", "cb) a „v”", "§ 4", "v", "w")]
        cont = R.containers([{"kind": "section", "address": a} for a in ("§ 2", "§ 3", "§ 4", "§ 5")])
        out, rg = regroup_ab(ab, idx, d, cont, "sections")
        assert [e["instruction"] for e in out[1:]] == ["v.txt#1", "v.txt#2", "v.txt#3+4", "v.txt#3+4"], out
        assert all(e["certain"] for e in out[1:])
        assert rg[0]["components"] == [["§ 2 a)"], ["§ 2 b)"], ["§ 2 c) ca)", "§ 2 c) cb)"]], rg[0]["components"]
        f = rg[0]["pairs_failing"][-1]["failing"]
        assert set(f) == {"C1_disjoint_effects", "C5_complete_instructions", "C7_no_order_interaction"}, f
        # a record not corroborated by the view (its line nowhere in it): every pair fails, all joined
        bad = copy.deepcopy(ab)
        bad[2]["provenance"]["issue_span"] = [0, 5]   # the line "1. § A munka ..." lies outside § 2
        out, rg = regroup_ab(bad, idx, d, cont, "sections")
        assert {e["instruction"] for e in out[1:]} == {"v.txt#1+2+3+4"}, out
        # scope "points": a paragraph record of the section is not judged; the points are as before
        par = copy.deepcopy(ab) + [rec("5", "§ 1", "1. § A munka", "§ 5", "x", "y")]
        par[5]["provenance"]["carrier"] = "TV/2020/1 § 2"
        out, rg = regroup_ab(par, idx, d, cont)  # the default scope: points
        assert [e["instruction"] for e in out[1:]] == ["v.txt#1", "v.txt#2", "v.txt#3+4", "v.txt#3+4", "v.txt#5"], out
        out, _ = regroup_ab(par, idx, d, cont, "sections")
        assert len({e["instruction"] for e in out[1:]}) == 1, out  # sections: the uncorroborated § 2 joins all
        # the hold in A and B: a point whose shared introduction lacks the act is held, not joined
        txt2 = txt.replace("2. § Az Mt.", "2. § A törvény")
        with open(os.path.join(d, "i", "v.txt"), "w", encoding="utf-8", newline="") as f:
            f.write(txt2)
        with open(os.path.join(d, "issue.txt"), "w", encoding="utf-8", newline="") as f:
            f.write(txt2)
        raw = txt2.encode("utf-8")
        ab2 = [events[0], rec("1", "§ 2 a)", "a) 3. §-ában", "§ 3", "p", "q"), rec("2", "§ 2 b)", "b) 2. §-ában", "§ 2", "r", "s")]
        out, _ = regroup_ab(ab2, idx, d, cont)
        assert [e["instruction"] for e in out[1:]] == ["v.txt#1", "v.txt#2"], out
        assert [e["certain"] for e in out[1:]] == [False, False] and out[1]["blockers"][-1]["code"] == "formula_incomplete"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("mt_p23_isol: self-test passed")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", nargs="?", choices=["inject", "regroup"])
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--engine")
    ap.add_argument("--base")
    ap.add_argument("--events")
    ap.add_argument("--mode", choices=["A", "B", "C"])
    ap.add_argument("--driver")
    ap.add_argument("--group", action="append", default=[])
    ap.add_argument("--variant", action="append", default=[])
    ap.add_argument("--alt")
    ap.add_argument("--faults", default=",".join(FAULTS))
    ap.add_argument("--out")
    ap.add_argument("--jobs", type=int, default=6)
    ap.add_argument("--tmp")
    ap.add_argument("--index")
    ap.add_argument("--manifest")
    ap.add_argument("--scope", choices=["sections", "points"], default="points",
                    help="regroup: only the points of one formula unit (default), or every record of an amending "
                         "section")
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    if a.self_test:
        self_test(a.engine or "build/amend-apply")
        return
    if a.cmd is None:
        ap.error("inject, regroup or --self-test")
    global _G
    _G = a3_engine_config.guard("mt_p23_isol", a)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mt_ledger_records as R
    if a.cmd == "regroup":  # a run driver's step: the pre-engine records of the run it builds
        _G.ready()
        idx = {}
        with open(a.index, encoding="utf-8") as f:
            for line in f:
                x = json.loads(line)
                idx[x["key"]] = x
        with open(a.base, encoding="utf-8") as f:
            cont = R.containers(json.load(f)["units"])
        events = jl(a.events)
        out, rec = regroup_ab(events, idx, os.path.dirname(a.index), cont, a.scope)
        with open(a.out, "w", encoding="utf-8") as f:
            for e in out:
                f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
        changed = sorted({(e["instruction"], x["instruction"]) for e, x in zip(events, out)
                          if e["instruction"] != x["instruction"]})
        man = {"version": "cik-a3-p23-isol-regroup/1", "scope": a.scope, "criterion": "correction 10 (mt_ledger_records.py "
               "pair_criteria, parts and points)", "inputs": {"events": a.events, "index": a.index, "base": a.base},
               "groups": len(rec), "split": sum(g["decision"] == "split" for g in rec),
               "kept": sum(g["decision"] == "kept" for g in rec),
               "joined": [{"instructions": [g["instructions"][k] for k, c in enumerate(g["components"])
                                            if len(c) > 1], "group": g["group"]} for g in rec
                          if any(len(c) > 1 for c in g["components"])],
               "renamed": [list(x) for x in changed],
               "held_incomplete": sorted(e["id"] for e in out if any(b.get("code") == "formula_incomplete"
                                                                      for b in e.get("blockers") or [])),
               "grouping": rec}
        with open(a.manifest, "w", encoding="utf-8") as f:
            json.dump(man, f, ensure_ascii=False, indent=1, sort_keys=True)
        print(json.dumps({k: man[k] for k in ("groups", "split", "kept", "joined")}, ensure_ascii=False, indent=1))
        return
    if not (a.events and a.engine and a.mode and a.out):
        ap.error("inject needs --engine, --events, --mode and --out")
    run = _G.open_events(a.events)
    alt_run = _G.open_events(a.alt) if a.alt else None
    _G.ready()
    base = a.base or run.file("base.json")
    events = run.events()
    if a.mode == "C":
        with open(a.driver or run.file("driver.json"), encoding="utf-8") as f:
            groups = population_c(events, json.load(f))
    else:
        groups = population_ab(events)
    if a.group:
        groups = [g for g in groups if g["group"] in a.group]
    alt = {e["id"]: e["instruction"] for e in alt_run.events()} if alt_run else None
    with open(base, encoding="utf-8") as f:
        cont = R.containers(json.load(f)["units"])
    m = inject(a.engine, base, events, groups, a.variant or ["asrun", "atomic"], a.faults.split(","), alt,
               a.jobs, a.tmp, cont)
    rep = {"version": "cik-a3-p23-isol-faults/1", "mode": a.mode, "inputs": {
        "engine": a.engine, "base": base, "events": a.events, "driver": a.driver, "alt": a.alt},
        "faults": a.faults.split(","), "summary": summary(m), "matrix": m}
    _G.dump(rep, a.out, ensure_ascii=False, indent=1)
    print(_G.dumps(rep["summary"]["counts"], ensure_ascii=False, indent=1))
    print("mismatches:", len(rep["summary"]["mismatches"]))


if __name__ == "__main__":
    main()
