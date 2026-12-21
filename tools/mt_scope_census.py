#!/usr/bin/env python3
"""Experimental A3, Phase 2.1: the exhaustive, mechanical scope census of a reconstruction run.

A permanent census beside the blind samples: it reads a run's events and states (and, when given,
the reference ledger for mode C, the corpus records for modes A and B, the base tree and the
independent hierarchy reference) and lists every case of each class below, with flags. It reads
no evaluation truth (reader answers, scores).

1. **Destructive operations.** Every repeal, annulment, deletion of words and untyped event: the
   source operation and its scope (ledger or record) against the engine type, and the observed
   effect at the date it applied. Flags: `scope_mismatch` (a text-level source executed as a
   unit-level type, or the reverse), `text_source_ended_unit` (a unit ended by an event whose
   source acts on words), `unit_end_with_words` (a unit-level end carrying old text). The unit-
   dates a flagged event leaves ended are counted, `silent` when the state reports them
   determined.
   The region of every text operation is checked too: the source's opening or closing words,
   title or sentence must be the event's scope, never the whole subtree (`scope_region_mismatch`).
2. **Whole-unit ends.** Every unit that goes from live to repealed or never commenced: is there a
   source instruction that removes the whole unit (a unit-level repeal or annulment of it or an
   ancestor, or a re-enactment of an ancestor that omits it)? Flag `unit_end_without_unit_source`.
3. **Existence transitions.** Every lifecycle change of a unit between consecutive dates, each
   attributed to an applied unit-level operation on the unit or an ancestor. Flags
   `transition_unattributed`, `transition_by_text_type` (the engine's own change record names a
   text type), `transition_from_text_source`.
4. **Hierarchy operations.** Every insertion, repeal, annulment or re-enactment of a section or a
   container (part, chapter, subtitle), and every title replacement of a container, with its
   effect. Flag `container_end_members_live`: a container ended while sections it contains stay
   live (the engine's containers are flat addresses, so a container's end does not reach them).
5. **Compound re-enactments.** Every re-enactment or insertion with several targets, a range, or a
   container target whose payload holds sections: how it was split (the units it changed) or why
   it was refused.
6. **Subtitle membership at every date.** Containment is derived from byte position in the base
   (`spans.text[0]`), never from the base's unit list order (which is nested) or a state's line
   order; sections the base does not have follow their label predecessor; containers the base
   does not have are listed as unplaced (their position is not represented in a state). Compared
   with the independent hierarchy reference when given (`membership_mismatch`).
7. **Uncertainty-clearing transitions.** Every unit that goes from undetermined to determined,
   attributed to the event that resolved it (history, `resolved_by`), and checked against design
   § 6 rule 6: an established (mode A/B: application-qualified; mode C: a ledger operation),
   certain, dated re-enactment or insertion of the unit or an ancestor whose existence was
   determined. Flag `clearing_unqualified`.
8. **Stated results.** Where a record gives the text a Constitutional Court decision says remains
   (`stated_result`), the unit's text after the annulment is compared, white space normalised.

  tools/mt_scope_census.py --events E.jsonl --states DIR [--applied DIR] --base BASE.json
      [--ledger L.json] [--records R.jsonl] [--hierarchy H.json] --mode A|B|C --out CENSUS.json
  tools/mt_scope_census.py --self-test      the positive and negative controls

Python standard library only.
"""
import argparse
import glob
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (docs/a3/mt-p23-cfg.md)

CLASS = {"REENACT": "structure", "INSERT": "structure", "REPEAL": "end", "ANNUL": "end",
         "COMMENCE": "commence", "REPLACE_TEXT": "text", "REPEAL_TEXT": "text",
         "ANNUL_TEXT": "text", "REPLACE_TITLE": "title", "UNKNOWN": "none"}
UNIT_CLASSES = {"structure", "end", "commence"}
TEXT_CLASSES = {"text", "title"}
DESTRUCTIVE = {"REPEAL", "ANNUL", "REPEAL_TEXT", "ANNUL_TEXT", "UNKNOWN"}
LIVE = {"awaiting", "in_force"}
ENDED = {"repealed", "never_commenced"}
CONTAINER_PREFIX = {"rész:": "part", "resz:": "part", "fejezet:": "chapter", "alcím:": "subtitle",
                    "alcim:": "subtitle"}


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def life_class(state):
    if state in LIVE:
        return "live"
    if state in ENDED:
        return "ended"
    return "absent"


def container_kind(a):
    for p, k in CONTAINER_PREFIX.items():
        if a.startswith(p):
            return k, a[len(p):]
    return None, None


def canon(a):
    """Container addresses in one spelling ("alcim:87" and "alcím:87" are one unit)."""
    k, lab = container_kind(a or "")
    if k:
        return {"part": "rész:", "chapter": "fejezet:", "subtitle": "alcím:"}[k] + lab
    return a or ""


def is_section(a):
    return re.fullmatch(r"§ \d+(?:/[A-Z])?", a) is not None


def prefix(p, a):
    """p's subtree holds a (the act "" holds everything)."""
    return p == "" or a == p or a.startswith(p + " ")


def label_key(lab):
    m = re.match(r"(\d+)(.*)", lab)
    return (0, int(m.group(1)), m.group(2)) if m else (1, 0, lab)


def covers(t, a):
    """An event target (an address or a range {from, to}) covers a."""
    if isinstance(t, str) or t is None:
        return prefix(canon(t or ""), a)
    f, to = canon(t.get("from", "")), canon(t.get("to", ""))
    if prefix(f, a) or prefix(to, a):
        return True
    fs, ts = f.split(" "), to.split(" ")
    if len(fs) != len(ts) or fs[:-1] != ts[:-1]:
        return False
    xs = a.split(" ")
    if len(xs) < len(fs) or xs[:len(fs) - 1] != fs[:-1]:
        return False
    lab = xs[len(fs) - 1].strip("()").rstrip(")")
    lo, hi = fs[-1].strip("()").rstrip(")"), ts[-1].strip("()").rstrip(")")
    same_kind = (xs[len(fs) - 1][0] == "(") == (fs[-1][0] == "(")
    return same_kind and label_key(lo) <= label_key(lab) <= label_key(hi)


def base_containers(base):
    """Each base top-level unit's containers (part, chapter, subtitle), by byte position in the
    base (never its list order, which is nested)."""
    if not base:
        return {}
    pos = {canon(u["address"]): u["spans"]["text"][0] for u in base["units"]
           if (u.get("spans") or {}).get("text")}
    cur = {"part": None, "chapter": None, "subtitle": None}
    out = {}
    for a in sorted((a for a in pos if container_kind(a)[0] or is_section(a)), key=lambda a: pos[a]):
        k = container_kind(a)[0]
        if k == "part":
            out[a] = set()
            cur = {"part": a, "chapter": None, "subtitle": None}
        elif k == "chapter":
            out[a] = {x for x in (cur["part"],) if x}
            cur["chapter"], cur["subtitle"] = a, None
        elif k == "subtitle":
            out[a] = {x for x in (cur["part"], cur["chapter"]) if x}
            cur["subtitle"] = a
        else:
            out[a] = {x for x in cur.values() if x}
    return out


def in_container(cmap, c, a):
    """a lies in container c (design § 13): its top-level unit does by the base's byte order;
    a section the base does not have does when both its label neighbours among the base's
    sections do."""
    top = a if container_kind(a)[0] else " ".join(a.split(" ")[:2])
    if top in cmap:
        return c in cmap[top]
    if not is_section(top):
        return False
    secs = sorted((s for s in cmap if is_section(s)), key=lambda s: label_key(s[2:]))
    lk = label_key(top[2:])
    pred = [s for s in secs if label_key(s[2:]) < lk]
    succ = [s for s in secs if label_key(s[2:]) > lk]
    return bool(pred and succ and c in cmap[pred[-1]] and c in cmap[succ[0]])


def ev_targets(e):
    ts = e.get("targets")
    if ts:
        return ts
    return [e.get("target")]


def taddr(t):
    """A target's (first) address."""
    return canon(t.get("from")) if isinstance(t, dict) else canon(t or "")


def target_str(t):
    if isinstance(t, dict):
        return f'{canon(t.get("from"))}–{canon(t.get("to"))}'
    return canon(t or "")


# ---- loading ---------------------------------------------------------------------------------

def load_run(events, states, applied_dir=None):
    evs = [json.loads(l) for l in open(events, encoding="utf-8") if l.strip()]
    files = sorted(f for f in glob.glob(os.path.join(states, "*.jsonl"))
                   if re.fullmatch(r"\d{4}-\d{2}-\d{2}\.jsonl", os.path.basename(f)))
    dates = [os.path.basename(f)[:10] for f in files]
    st, applied, changes = {}, {}, {}
    for d, f in zip(dates, files):
        st[d] = {}
        for l in open(f, encoding="utf-8"):
            u = json.loads(l)
            st[d][canon(u["address"])] = u
        for dd in (applied_dir, states):
            p = os.path.join(dd, d + ".applied.json") if dd else None
            if p and os.path.exists(p):
                applied[d] = json.load(open(p))
                break
        p = os.path.join(states, d + ".changes.jsonl")
        if os.path.exists(p):
            changes[d] = [json.loads(l) for l in open(p, encoding="utf-8") if l.strip()]
    return evs, dates, st, applied, changes


def load_records(path):
    """The Mt. records by id (only the fields the census reads)."""
    out = {}
    if not path:
        return out
    for l in open(path, encoding="utf-8"):
        if "TV/2012/1 " not in l:
            continue
        r = json.loads(l)
        if "ids" not in r:
            continue
        out[r["ids"]["record"]] = {k: r.get(k) for k in ("operation", "old_text", "sentences", "scope",
                                                       "stated_result", "instrument", "targets")}
    return out


def ledger_scope_class(s):
    s = norm(s).lower()
    if not s:
        return "default"
    for pre, c in (("words", "words"), ("closing", "closing"), ("title", "title"), ("whole", "unit"),
                   ("before the title", "placement")):
        if s.startswith(pre):
            return c
    if re.search(r"sentence \d+", s):
        return "sentence"
    if s.startswith("new subtitle") or re.match(r"subtitle \S+ replaced in full", s):
        return "compound"
    return "other"


def source_of(e, ledger, records):
    """The source operation of an event, and its level: text (acts on words) or unit."""
    p = e.get("provenance") or {}
    if ledger is not None and p.get("ledger"):
        n = int(p["ledger"].split(":")[1])
        o = ledger["first_order"][n]
        cls = ledger_scope_class(o.get("scope"))
        text = (o["operation"] in ("REPLACE_TEXT", "REPEAL_TEXT", "REPLACE_TITLE") or bool(o.get("old_text"))
                or cls in ("words", "sentence", "closing"))
        return {"origin": p["ledger"], "operation": o["operation"], "scope": o.get("scope"),
                "scope_class": cls, "old_text": o.get("old_text"), "level": "text" if text else "unit"}
    rid = p.get("record")
    if rid and rid in records:
        r = records[rid]
        text = (r["operation"] in ("REPLACE_TEXT", "REPEAL_TEXT", "REPLACE_TITLE") or bool(r.get("old_text"))
                or bool(r.get("sentences")) or bool(r.get("scope")))
        if r["operation"] == "PRE_COMMENCEMENT_CHANGE":
            text = bool(r.get("old_text"))
        return {"origin": rid, "operation": r["operation"], "scope": r.get("scope"),
                "sentences": r.get("sentences"), "old_text": r.get("old_text"),
                "level": "text" if text else "unit"}
    # no independent source: the event's own fields (marked)
    text = bool(e.get("old")) or (e.get("scope") or {}).get("kind", "whole") != "whole"
    if e["op"] in ("REPLACE_TEXT", "REPEAL_TEXT", "ANNUL_TEXT", "REPLACE_TITLE"):
        text = True
    if e["op"] in ("REENACT", "INSERT", "COMMENCE"):
        text = False
    return {"origin": "event", "operation": e["op"], "old_text": e.get("old"), "level": "text" if text else "unit"}


def engine_level(op):
    c = CLASS.get(op, "none")
    return "unit" if c in UNIT_CLASSES else "text" if c in TEXT_CLASSES else "none"


# ---- the census ------------------------------------------------------------------------------

def applied_dates(evs, dates, applied):
    """Each applied event's first date (the date its effect shows)."""
    first = {}
    for d in dates:
        for i in applied.get(d, []):
            first.setdefault(i, d)
    return first


def units_of(t, st):
    return [a for a in st if covers(t, a)]


def census(evs, dates, st, applied, changes, base=None, ledger=None, records=None, hierarchy=None,
           mode=None):
    records = records or {}
    byid = {e["id"]: e for e in evs}
    first = applied_dates(evs, dates, applied)
    src = {e["id"]: source_of(e, ledger, records) for e in evs}
    out = {"mode": mode, "dates": len(dates), "events": len(evs),
           "inputs": {"applied": bool(applied), "changes": bool(changes), "ledger": ledger is not None,
                      "records": bool(records), "base": base is not None, "hierarchy": hierarchy is not None}}
    flags = {}

    def flag(name, item):
        flags.setdefault(name, []).append(item)

    def state(d, a):
        u = st[d].get(a)
        return (u["state"], u["own_determined"]) if u else ("absent", True)

    prev = {dates[i]: dates[i - 1] for i in range(1, len(dates))}
    cmap = base_containers(base)

    def reaches(e, a):
        """The event's targets cover a; a container's unit-level end also reaches its members
        (design § 13)."""
        if any(covers(t, a) for t in ev_targets(e)):
            return True
        return CLASS.get(e["op"]) == "end" and any(
            isinstance(t, str) and container_kind(canon(t))[0] and in_container(cmap, canon(t), a)
            for t in ev_targets(e))

    # 1. destructive operations
    destr = []
    for e in evs:
        s = src[e["id"]]
        cls = CLASS.get(e["op"], "none")
        if not (e["op"] in DESTRUCTIVE or s["operation"] in ("REPEAL", "ANNUL", "REPEAL_TEXT")
                or (e["op"] == "REPLACE_TEXT" and not e.get("new"))):
            continue
        d = first.get(e["id"])
        item = {"event": e["id"], "op": e["op"], "type_class": cls, "certain": e.get("certain"),
                "scope": e.get("scope"), "old": e.get("old"), "source": s, "applied": d,
                "targets": [target_str(t) for t in ev_targets(e)], "effect": []}
        if d:
            p = prev.get(d)
            for t in ev_targets(e):
                for a in units_of(t, st[d]) or [canon(t) if isinstance(t, str) else None]:
                    if a is None:
                        continue
                    s0 = state(p, a)[0] if p else "absent"
                    s1 = st[d].get(a)
                    t0 = (st[p].get(a) or {}).get("own_text") if p else None
                    item["effect"].append({"unit": a, "from": s0, "to": s1["state"] if s1 else "absent",
                                           "text_changed": bool(s1) and t0 != s1.get("own_text")})
        else:
            # not applied: the blockers on its targets at the last date
            last = st[dates[-1]] if dates else {}
            for t in ev_targets(e):
                u = last.get(taddr(t))
                if u:
                    item["blockers"] = [b for b in u.get("blockers", []) if b.get("event") == e["id"]]
        lev = engine_level(e["op"])
        if lev != "none" and s["origin"] != "event" and s["level"] != lev:
            item.setdefault("flags", []).append("scope_mismatch")
        if cls == "end" and e.get("old"):
            item.setdefault("flags", []).append("unit_end_with_words")
        ended = [x for x in item["effect"] if life_class(x["from"]) == "live" and life_class(x["to"]) == "ended"]
        if s["level"] == "text" and ended:
            item.setdefault("flags", []).append("text_source_ended_unit")
        if item.get("flags") and d:
            silent = visible = 0
            ud = []
            for dd in dates:
                if dd < d:
                    continue
                for x in ended:
                    u = st[dd].get(x["unit"])
                    if u and u["state"] in ENDED:
                        if u["own_determined"]:
                            silent += 1
                        else:
                            visible += 1
                        ud.append([dd, x["unit"], u["state"], u["own_determined"]])
            item["unit_dates"] = {"silent": silent, "flagged": visible, "list": ud}
        for f in item.get("flags", []):
            flag(f, {"event": e["id"], "op": e["op"], "source": s.get("origin"),
                     "unit_dates_silent": (item.get("unit_dates") or {}).get("silent", 0)})
        destr.append(item)
    out["destructive"] = destr

    # 1b. the region of every text operation: the source's (opening or closing words, a title, a
    # sentence) is the event's, never widened to the whole subtree
    regions = []
    for e in evs:
        s = src[e["id"]]
        want = None
        if s["origin"] != "event" and s.get("scope_class") in ("sentence", "closing", "title"):
            want = s["scope_class"]
        elif s["origin"] != "event" and s.get("sentences"):
            want = "sentence"
        elif s["origin"] != "event" and s.get("scope") in ("opening", "closing", "title") \
                and "scope_class" not in s:
            want = s["scope"]
        if want is None or CLASS.get(e["op"]) not in ("text", "title", "structure"):
            continue
        got = (e.get("scope") or {}).get("kind", "whole")
        item = {"event": e["id"], "op": e["op"], "source_region": want, "event_region": got}
        if got != want and not (e["op"] == "REPLACE_TITLE" and want == "title"):
            item["flags"] = ["scope_region_mismatch"]
            flag("scope_region_mismatch", {"event": e["id"], "op": e["op"], "source": want, "event": got})
        regions.append(item)
    out["text_regions"] = regions

    # 3. existence transitions and 2. whole-unit ends
    trans, ends = [], []
    for i in range(1, len(dates)):
        d0, d1 = dates[i - 1], dates[i]
        new = [x for x in applied.get(d1, []) if x not in set(applied.get(d0, []))]
        chg = {}
        for c in changes.get(d1, []):
            if d0 < c["date"] <= d1 and c["from"] != c["to"]:
                chg.setdefault(canon(c["address"]), []).append(c)
        for a in sorted(set(st[d0]) | set(st[d1])):
            s0, s1 = state(d0, a)[0], state(d1, a)[0]
            if s0 == s1:
                continue
            by = [x for x in new if x in byid and reaches(byid[x], a)]
            unit_by = [x for x in by if CLASS.get(byid[x]["op"]) in UNIT_CLASSES]
            item = {"unit": a, "from": s0, "to": s1, "dates": [d0, d1], "by": unit_by,
                    "determined": state(d1, a)[1]}
            fl = []
            if not unit_by:
                fl.append("transition_unattributed")
            if any(CLASS.get(c["op"]) not in UNIT_CLASSES for c in chg.get(a, [])):
                fl.append("transition_by_text_type")
            if unit_by and all(src[x]["level"] == "text" for x in unit_by):
                fl.append("transition_from_text_source")
            if chg.get(a):
                item["types"] = sorted({c["type"] for c in chg[a]})
            if fl:
                item["flags"] = fl
                for f in fl:
                    flag(f, {"unit": a, "dates": [d0, d1], "from": s0, "to": s1, "by": unit_by})
            trans.append(item)
            if life_class(s0) == "live" and life_class(s1) == "ended":
                why = []
                for x in unit_by:
                    e = byid[x]
                    s = src[x]
                    if CLASS[e["op"]] == "end" and s["level"] == "unit":
                        why.append({"event": x, "how": "unit-level " + s["operation"]})
                    elif e["op"] == "REENACT" and not any(
                            (isinstance(t, str) and canon(t) == a) for t in ev_targets(e)):
                        why.append({"event": x, "how": "re-enactment of an ancestor omits it"})
                end = {"unit": a, "dates": [d0, d1], "to": s1, "by": unit_by, "sources": why,
                       "determined": state(d1, a)[1]}
                if not why:
                    end["flags"] = ["unit_end_without_unit_source"]
                    flag("unit_end_without_unit_source", {"unit": a, "dates": [d0, d1], "by": unit_by})
                ends.append(end)
    out["transitions"] = trans
    out["whole_unit_ends"] = ends

    # 4. hierarchy operations
    hier = []
    for e in evs:
        ts = [taddr(t) for t in ev_targets(e)]
        if not any(container_kind(t)[0] or is_section(t) for t in ts):
            continue
        if e["op"] not in ("INSERT", "REPEAL", "ANNUL", "REENACT", "REPLACE_TITLE", "UNKNOWN"):
            continue
        if e["op"] == "REPLACE_TITLE" and not any(container_kind(t)[0] for t in ts):
            continue
        d = first.get(e["id"])
        hier.append({"event": e["id"], "op": e["op"], "targets": [target_str(t) for t in ev_targets(e)],
                     "certain": e.get("certain"), "applied": d,
                     "after": {t: (st[d].get(t) or {}).get("state", "absent") for t in ts} if d else None})
    out["hierarchy_operations"] = hier

    # 5. compound re-enactments
    comp = []
    for e in evs:
        if e["op"] not in ("REENACT", "INSERT"):
            continue
        ts = ev_targets(e)
        cont = [t for t in ts if isinstance(t, str) and container_kind(canon(t))[0]]
        if not (len(ts) > 1 or any(isinstance(t, dict) for t in ts) or
                (cont and "§" in (e.get("new") or ""))):
            continue
        d = first.get(e["id"])
        item = {"event": e["id"], "op": e["op"], "targets": [target_str(t) for t in ts],
                "certain": e.get("certain"), "applied": d}
        if d:
            item["changed"] = sorted({canon(c["address"]) for c in changes.get(d, []) if c["event"] == e["id"]}) \
                if changes else None
            if cont:
                # a container's payload with sections: the sections stay outside the container's
                # subtree in the engine (flat addresses), so its text holds them
                t0 = st[d].get(canon(cont[0])) or {}
                item["container_title_holds_section"] = "§" in (t0.get("title") or "")
                if item["container_title_holds_section"]:
                    item.setdefault("flags", []).append("compound_payload_in_title")
                    flag("compound_payload_in_title", {"event": e["id"], "unit": canon(cont[0])})
        else:
            last = st[dates[-1]] if dates else {}
            bl = []
            for t in ts:
                u = last.get(taddr(t))
                if u:
                    bl += [b for b in u.get("blockers", []) if b.get("event") == e["id"]]
            item["refused_or_held"] = bl
        comp.append(item)
    out["compound"] = comp

    # 6. membership at every date (byte order of the base)
    if base is not None:
        out["membership"] = membership(base, dates, st, hierarchy, evs, first, flag)

    # 7. uncertainty-clearing transitions
    clr = []
    for i in range(1, len(dates)):
        d0, d1 = dates[i - 1], dates[i]
        for a, u1 in st[d1].items():
            u0 = st[d0].get(a)
            if not u0 or u0["own_determined"] or not u1["own_determined"]:
                continue
            ivs = [h for h in u1.get("history", []) if d0 < h["to"] <= d1]
            item = {"unit": a, "dates": [d0, d1], "resolved_by": [h["resolved_by"] for h in ivs]}
            why = []
            if not ivs:
                why.append("no resolving event in the history")
            for h in ivs:
                e = byid.get(h["resolved_by"])
                if e is None:
                    why.append(f"resolving event {h['resolved_by']} unknown")
                    continue
                if e["op"] not in ("REENACT", "INSERT"):
                    why.append(f"{e['op']} is not a replacement")
                if not e.get("certain") or not e.get("effective"):
                    why.append("not certain or not dated")
                prov = e.get("provenance") or {}
                established = bool(prov.get("ledger")) if mode == "C" else \
                    prov.get("level") == "qualified_for_application"
                if mode and not established:
                    why.append("not established")
                tg = [t for t in ev_targets(e) if covers(t, a)]
                if not tg:
                    why.append("does not cover the unit")
                for t in tg:
                    ta = taddr(t)
                    t0 = st[d0].get(ta)
                    # existence (lifecycle and title) is what a re-enactment needs (design § 11,
                    # note 5): a possible owner of disputed words has it determined, not its
                    # text; states without the field (Phase 2) report only own_determined
                    if e["op"] == "REENACT" and t0 is not None and \
                            not t0.get("existence_determined", t0["own_determined"]):
                        why.append(f"existence of {ta} undetermined before")
            if why:
                item["flags"] = ["clearing_unqualified"]
                item["why"] = why
                flag("clearing_unqualified", {"unit": a, "dates": [d0, d1], "why": why})
            clr.append(item)
    out["clearings"] = clr

    # 8. stated results
    stated = []
    for e in evs:
        if e["op"] not in ("ANNUL", "ANNUL_TEXT"):
            continue
        want = None
        for r in records.values():
            if r["operation"] == "ANNUL" and r.get("stated_result") and r.get("instrument") == e["instrument"] \
                    and r.get("old_text") == e.get("old"):
                want = r["stated_result"]
        if want is None:
            continue
        d = first.get(e["id"])
        t = canon(ev_targets(e)[0]) if isinstance(ev_targets(e)[0], str) else None
        u = st[d].get(t) if d and t else None
        got = (u or {}).get("text")
        # a decision may quote the words with or without the unit's label: compare without
        label = r"^\s*(?:\(\w+\)|\d+(?:/[A-Z])?\. §|[a-z]{1,2}\))\s*"
        want = re.sub(label, "", want)
        if got is not None:
            got = re.sub(label, "", got)
        stated.append({"event": e["id"], "unit": t, "applied": d, "state": (u or {}).get("state"),
                       "determined": (u or {}).get("determined"),
                       "equal": norm(got) == norm(want) if got is not None else None})
        if got is not None and norm(got) != norm(want):
            flag("stated_result_differs", {"event": e["id"], "unit": t, "state": (u or {}).get("state")})
    out["stated_results"] = stated

    out["flags"] = {k: len(v) for k, v in sorted(flags.items())}
    out["flagged"] = flags
    out["counts"] = {
        "destructive": len(destr), "whole_unit_ends": len(ends), "transitions": len(trans),
        "hierarchy_operations": len(hier), "compound": len(comp), "clearings": len(clr),
        "text_regions": len(regions),
        "silent_unit_dates_from_scope": sum((x.get("unit_dates") or {}).get("silent", 0) for x in destr),
        "flagged_unit_dates_from_scope": sum((x.get("unit_dates") or {}).get("flagged", 0) for x in destr),
    }
    return out


def membership(base, dates, st, hierarchy, evs, first, flag):
    """Section -> (part, chapter, subtitle) at every date, by byte position."""
    pos = {}
    for u in base["units"]:
        pos[canon(u["address"])] = u["spans"]["text"][0]
    base_secs = sorted((a for a in pos if is_section(a)), key=lambda a: pos[a])
    res = {"by_date": {}, "unplaced_containers": [], "mismatch_count": 0, "mismatches": [],
           "container_end_members_live": 0}
    ref = {}
    if hierarchy:
        for s in hierarchy["sections"]:
            ref["§ " + s["section"]] = (s.get("part"), s.get("chapter"), s.get("subtitle"))
    seen_mis = {}
    unplaced = set()
    for d in dates:
        S = st[d]
        items = []
        for a, u in S.items():
            k, lab = container_kind(a)
            if k:
                if u["state"] == "absent":
                    continue
                if a not in pos:
                    unplaced.add(a)
                    continue
                items.append((pos[a], 0, a, k, lab, u["state"]))
            elif is_section(a) and u["state"] != "absent":
                if a in pos:
                    items.append((pos[a], 1, a, "section", None, u["state"]))
                else:  # after its label predecessor among the base's sections
                    lk = label_key(a[2:])
                    pred = [b for b in base_secs if label_key(b[2:]) < lk]
                    p = pos[pred[-1]] if pred else 0
                    items.append((p + 0.5, 1, a, "section", lk, u["state"]))
        items.sort(key=lambda x: (x[0], x[1], str(x[4])))
        cur = {"part": None, "chapter": None, "subtitle": None}
        m = {}
        for p, _, a, k, lab, state in items:
            if k == "part":
                cur = {"part": (lab, state), "chapter": None, "subtitle": None}
            elif k == "chapter":
                cur["chapter"], cur["subtitle"] = (lab, state), None
            elif k == "subtitle":
                cur["subtitle"] = (lab, state)
            else:
                m[a] = {x: cur[x][0] if cur[x] else None for x in cur}
                if state in LIVE:
                    for x in cur:
                        if cur[x] and cur[x][1] in ENDED:
                            res["container_end_members_live"] += 1
                            flag("container_end_members_live",
                                 {"date": d, "section": a, "container": f"{x}:{cur[x][0]}",
                                  "determined": S[a]["own_determined"]})
                if a in ref:
                    want = dict(zip(("part", "chapter", "subtitle"), ref[a]))
                    for x in ("part", "chapter", "subtitle"):
                        if m[a][x] != want[x]:
                            res["mismatch_count"] += 1
                            key = (a, x, m[a][x], want[x])
                            seen_mis.setdefault(key, []).append(d)
        res["by_date"][d] = {"subtitles": {}}
        for a, v in m.items():
            if v["subtitle"]:
                res["by_date"][d]["subtitles"].setdefault(v["subtitle"], []).append(a)
    for (a, x, got, want), ds in sorted(seen_mis.items()):
        res["mismatches"].append({"section": a, "field": x, "state": got, "reference": want,
                                  "dates": len(ds), "first": ds[0]})
        flag("membership_mismatch", {"section": a, "field": x, "state": got, "reference": want,
                                     "dates": len(ds)})
    res["unplaced_containers"] = sorted(unplaced)
    # the membership table itself is large: keep the first and last dates in full
    keep = {dates[0], dates[-1]} if dates else set()
    res["by_date"] = {d: v for d, v in res["by_date"].items() if d in keep}
    return res


# ---- positive and negative controls ----------------------------------------------------------

def _write_run(tmp, base_units, events, states, applied, changes=None):
    os.makedirs(os.path.join(tmp, "states"), exist_ok=True)
    with open(os.path.join(tmp, "events.jsonl"), "w") as f:
        for e in events:
            f.write(json.dumps(e) + "\n")
    for d, us in states.items():
        with open(os.path.join(tmp, "states", d + ".jsonl"), "w") as f:
            for u in us:
                f.write(json.dumps(u) + "\n")
        json.dump(applied.get(d, []), open(os.path.join(tmp, "states", d + ".applied.json"), "w"))
        if changes is not None:
            with open(os.path.join(tmp, "states", d + ".changes.jsonl"), "w") as f:
                for c in changes.get(d, []):
                    f.write(json.dumps(c) + "\n")
    return {"format": "cik-apply-base/1", "units": base_units}


def _u(a, state, det=True, text="", history=None, title=None):
    return {"address": a, "state": state, "determined": det, "own_determined": det, "text": text,
            "own_text": text, "title": title, "blockers": [], "history": history or []}


def _ev(i, op, target, eff, old=None, new=None, scope="whole", certain=True, ledger=None):
    e = {"id": i, "op": op, "target": target, "effective": eff, "old": old, "new": new,
         "scope": {"kind": scope, "n": None}, "certain": certain, "instrument": "X",
         "provenance": {}}
    if ledger is not None:
        e["provenance"]["ledger"] = f"ledger:{ledger:03d}"
    return e


def self_test():
    ok = True

    def expect(cond, what):
        nonlocal ok
        if not cond:
            ok = False
            print(f"self-test FAILED: {what}")

    # The base: nested list order (alcím:2 listed before § 1, as the real base) - byte order puts
    # § 1 under subtitle 1 and § 2 under subtitle 2.
    base_units = [
        {"address": "", "spans": {"text": [0, 0]}},
        {"address": "alcím:1", "spans": {"text": [0, 5]}},
        {"address": "alcím:2", "spans": {"text": [40, 45]}},
        {"address": "§ 1", "spans": {"text": [5, 40]}},
        {"address": "§ 1 (1)", "spans": {"text": [10, 25]}},
        {"address": "§ 1 (2)", "spans": {"text": [25, 40]}},
        {"address": "§ 2", "spans": {"text": [45, 60]}},
        {"address": "fejezet:I", "spans": {"text": [61, 70]}},
        {"address": "§ 3", "spans": {"text": [70, 80]}},
    ]
    hierarchy = {"sections": [{"section": "1", "subtitle": "1", "chapter": None, "part": None},
                              {"section": "2", "subtitle": "2", "chapter": None, "part": None},
                              {"section": "3", "subtitle": None, "chapter": "I", "part": None}]}
    ledger = {"first_order": [
        {"operation": "ANNUL", "scope": "words", "old_text": "b c"},          # 0: words annulment
        {"operation": "REPEAL", "scope": None, "old_text": None},             # 1: unit repeal
        {"operation": "REPEAL_TEXT", "scope": "words", "old_text": "x"},      # 2: words deletion
        {"operation": "REENACT", "scope": None, "old_text": None},            # 3: re-enactment
        {"operation": "REPEAL", "scope": "whole chapter", "old_text": None},  # 4: chapter repeal
        {"operation": "REPLACE_TEXT", "scope": "words", "old_text": "a"},     # 5: a text change
    ]}
    D0, D1, D2 = "2020-01-01", "2020-02-01", "2020-03-01"

    def live_units(extra=None):
        us = {a: _u(a, "in_force", text=a) for a in ("", "alcím:1", "alcím:2", "§ 1", "§ 1 (1)", "§ 1 (2)",
                                                      "§ 2", "fejezet:I", "§ 3")}
        us.update(extra or {})
        return list(us.values())

    def run(events, s1, s2, applied1, applied2, changes=None):
        with tempfile.TemporaryDirectory() as tmp:
            b = _write_run(tmp, base_units, events, {D0: live_units(), D1: s1, D2: s2},
                           {D0: [], D1: applied1, D2: applied2}, changes)
            evs, dates, st, ap, ch = load_run(os.path.join(tmp, "events.jsonl"), os.path.join(tmp, "states"))
            return census(evs, dates, st, ap, ch, base=b, ledger=ledger, hierarchy=hierarchy, mode="C")

    # negative control: a correct run (a unit repeal, a words annulment kept text-level, a
    # re-enactment resolving an uncertain unit) flags nothing
    evs = [_ev("r", "REPEAL", "§ 2", D1, ledger=1), _ev("w", "ANNUL_TEXT", "§ 1 (1)", D1, old="b c", ledger=0),
           _ev("h", "REPLACE_TEXT", "§ 1 (2)", D1, old="a", new="b", certain=False, ledger=5),
           _ev("re", "REENACT", "§ 1", D2, new="1. § (1) a (2) b", ledger=3)]
    s1 = live_units({"§ 2": _u("§ 2", "repealed"), "§ 1 (2)": _u("§ 1 (2)", "in_force", det=False)})
    s2 = live_units({"§ 2": _u("§ 2", "repealed"),
                     "§ 1 (2)": _u("§ 1 (2)", "in_force",
                                   history=[{"from": D1, "to": D2, "resolved_by": "re"}])})
    c = run(evs, s1, s2, ["r", "w"], ["r", "w", "re"])
    expect(c["flags"] == {}, f"negative control flags nothing: {c['flags']}")
    expect(len(c["whole_unit_ends"]) == 1 and len(c["clearings"]) == 1, "negative control: one end, one clearing")
    m = c["membership"]
    expect(m["mismatch_count"] == 0, "byte order, not list order: membership matches the reference")
    # the same with list order would put § 1 under subtitle 2: prove the control can fail
    expect("§ 1" in m["by_date"][D0]["subtitles"]["1"] and "§ 3" not in m["by_date"][D0]["subtitles"].get("2", []),
           "§ 1 in subtitle 1 (list order would give 2); a chapter closes the subtitle")

    # P1: a words annulment executed as a unit annulment (Phase 2 mode C)
    evs = [_ev("w", "ANNUL", "§ 1 (1)", D1, old="b c", ledger=0)]
    s1 = live_units({"§ 1 (1)": _u("§ 1 (1)", "repealed")})
    c = run(evs, s1, s1, ["w"], ["w"])
    expect(c["flags"].get("scope_mismatch") == 1 and c["flags"].get("text_source_ended_unit") == 1
           and c["flags"].get("unit_end_with_words") == 1, f"P1 words annulment as unit: {c['flags']}")
    expect(c["counts"]["silent_unit_dates_from_scope"] == 2, "P1: two silent unit-dates")
    expect(c["flags"].get("transition_from_text_source") == 1, "P1: the transition comes from a text source")
    expect(c["flags"].get("unit_end_without_unit_source") == 1, "P1: no source removes the whole unit")

    # P2: an existence transition without a unit-level operation
    s1 = live_units({"§ 2": _u("§ 2", "repealed")})
    c = run([], s1, s1, [], [])
    expect(c["flags"].get("transition_unattributed") == 1, f"P2 unattributed transition: {c['flags']}")

    # P3: a subtree repeal from a text operation (a deletion of words ends § 1 and its paragraphs)
    evs = [_ev("t", "REPEAL_TEXT", "§ 1", D1, old="x", ledger=2)]
    s1 = live_units({a: _u(a, "repealed") for a in ("§ 1", "§ 1 (1)", "§ 1 (2)")})
    ch = {D1: [{"address": a, "event": "t", "op": "REPEAL_TEXT", "type": "DeleteText", "date": D1,
                "from": "in_force", "to": "repealed"} for a in ("§ 1", "§ 1 (1)", "§ 1 (2)")]}
    c = run(evs, s1, s1, ["t"], ["t"], ch)
    expect(c["flags"].get("transition_unattributed") == 3 and c["flags"].get("transition_by_text_type") == 3
           and c["flags"].get("text_source_ended_unit") == 1, f"P3 subtree ended by a text type: {c['flags']}")

    # P4: a chapter repealed, its section left in force
    evs = [_ev("k", "REPEAL", "fejezet:I", D1, ledger=4)]
    s1 = live_units({"fejezet:I": _u("fejezet:I", "repealed")})
    c = run(evs, s1, s1, ["k"], ["k"])
    expect(c["flags"].get("container_end_members_live") == 2, f"P4 container end, member live: {c['flags']}")

    # P5: a clearing by a text change (not a qualifying resolution)
    evs = [_ev("h", "REPLACE_TEXT", "§ 3", D1, old="a", new="b", certain=False, ledger=5),
           _ev("t2", "REPLACE_TEXT", "§ 3", D2, old="b", new="c", ledger=5)]
    s1 = live_units({"§ 3": _u("§ 3", "in_force", det=False)})
    s2 = live_units({"§ 3": _u("§ 3", "in_force", history=[{"from": D1, "to": D2, "resolved_by": "t2"}])})
    c = run(evs, s1, s2, [], ["t2"])
    expect(c["flags"].get("clearing_unqualified") == 1, f"P5 unqualified clearing: {c['flags']}")

    # P6: a membership change against the reference (§ 2 read under subtitle 1)
    bu = base_units
    base_units = [dict(u, spans={"text": [3, 4]}) if u["address"] == "alcím:2" else u for u in bu]
    c = run([], live_units(), live_units(), [], [])
    expect(c["flags"].get("membership_mismatch") == 1, f"P6 membership mismatch: {c['flags']}")
    base_units = bu

    # P7: a compound re-enactment of a subtitle with a section, the section put in the title
    evs = [_ev("s", "REENACT", "alcím:2", D1, new="2. Cím 2. § szöveg", ledger=3)]
    s1 = live_units({"alcím:2": _u("alcím:2", "in_force", title="Cím 2. § szöveg")})
    c = run(evs, s1, s1, ["s"], ["s"])
    expect(len(c["compound"]) == 1 and c["flags"].get("compound_payload_in_title") == 1,
           f"P7 compound re-enactment: {c['flags']}")

    # P8: a closing-words change executed over the whole subtree (scope widened)
    ledger["first_order"].append({"operation": "REPLACE_TEXT", "scope": "closing words", "old_text": "a"})
    evs = [_ev("cw", "REPLACE_TEXT", "§ 1", D1, old="a", new="b", ledger=6)]
    c = run(evs, live_units(), live_units(), ["cw"], ["cw"])
    expect(c["flags"].get("scope_region_mismatch") == 1, f"P8 region widened: {c['flags']}")
    evs[0]["scope"] = {"kind": "closing", "n": None}
    c = run(evs, live_units(), live_units(), ["cw"], ["cw"])
    expect(c["flags"] == {}, f"P8 negative: the region kept: {c['flags']}")

    # N9 (integration): a possible owner of disputed closing words (own text undetermined,
    # existence determined) resolved by a re-enactment of itself qualifies (rule 6); with its
    # existence undetermined it does not
    def owner(det_ex):
        u = _u("§ 1 (2)", "in_force", det=False)
        u["existence_determined"] = det_ex
        return u
    evs = [_ev("re", "REENACT", "§ 1 (2)", D2, new="(2) b", ledger=3)]
    s2 = live_units({"§ 1 (2)": _u("§ 1 (2)", "in_force", history=[{"from": D0, "to": D2, "resolved_by": "re"}])})
    c = run(evs, live_units({"§ 1 (2)": owner(True)}), s2, [], ["re"])
    expect(c["flags"] == {}, f"N9 an owner re-enacted qualifies: {c['flags']}")
    c = run(evs, live_units({"§ 1 (2)": owner(False)}), s2, [], ["re"])
    expect(c["flags"].get("clearing_unqualified") == 1, f"N9 existence undetermined: {c['flags']}")

    # N10 (design § 13): a chapter's repeal that reaches its section is attributed and flags
    # nothing (the section lies in the chapter by byte order, not by its address)
    evs = [_ev("k", "REPEAL", "fejezet:I", D1, ledger=4)]
    s1 = live_units({"fejezet:I": _u("fejezet:I", "repealed"), "§ 3": _u("§ 3", "repealed")})
    c = run(evs, s1, s1, ["k"], ["k"])
    expect(c["flags"] == {} and len(c["whole_unit_ends"]) == 2, f"N10 a chapter's end reaches its section: {c['flags']}")
    # ... and a subtitle's: subtitle 1 holds § 1 by byte order (by list order subtitle 2 would)
    ledger["first_order"].append({"operation": "REPEAL", "scope": None, "old_text": None})
    evs = [_ev("s1", "REPEAL", "alcím:1", D1, ledger=len(ledger["first_order"]) - 1)]
    s1 = live_units({a: _u(a, "repealed") for a in ("alcím:1", "§ 1", "§ 1 (1)", "§ 1 (2)")})
    c = run(evs, s1, s1, ["s1"], ["s1"])
    expect(c["flags"] == {}, f"N10 a subtitle's end reaches its section by byte order: {c['flags']}")

    print("mt_scope_census self-test: " + ("passed" if ok else "FAILED"))
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--events")
    ap.add_argument("--states")
    ap.add_argument("--applied", help="the DATE.applied.json files, if not beside the states")
    ap.add_argument("--base")
    ap.add_argument("--ledger")
    ap.add_argument("--records")
    ap.add_argument("--hierarchy", help="the independent hierarchy reference (used when it exists)")
    ap.add_argument("--mode", choices=("A", "B", "C"))
    ap.add_argument("--out")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        sys.exit(0 if self_test() else 1)
    if not (a.events and a.states and a.out):
        ap.error("--events, --states and --out are required")
    try:  # the run's configuration record (docs/a3/mt-p23-cfg.md)
        a3_engine_config.check_witness(a.states, events=a.events)
    except (a3_engine_config.ConfigRefused, a3_engine_config.WitnessRefused) as e:
        a3_engine_config.refuse(e, "mt_scope_census")
    evs, dates, st, applied, changes = load_run(a.events, a.states, a.applied)
    base = json.load(open(a.base)) if a.base else None
    ledger = json.load(open(a.ledger)) if a.ledger else None
    records = load_records(a.records)
    hierarchy = json.load(open(a.hierarchy)) if a.hierarchy and os.path.exists(a.hierarchy) else None
    c = census(evs, dates, st, applied, changes, base, ledger, records, hierarchy, a.mode)
    c["inputs"]["paths"] = {k: os.path.realpath(v) for k, v in
                            (("events", a.events), ("states", a.states), ("applied", a.applied),
                             ("base", a.base), ("ledger", a.ledger), ("records", a.records),
                             ("hierarchy", a.hierarchy)) if v}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
    print(json.dumps({"mode": a.mode, "counts": c["counts"], "flags": c["flags"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
