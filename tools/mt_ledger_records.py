#!/usr/bin/env python3
"""Experimental A3, Phase 2: mode C. Turn ledger v2 into engine events (ledger-assisted reconstruction).

**What mode C isolates.** The ledger fixes which operations apply, their units, scopes, old texts
and dates. The engine is then measured with discovery and qualification taken out. Nothing this
tool writes is an input to modes A and B, or to any qualification run.

**New text** is not taken from the ledger, which holds only its first and last words. It is
re-extracted from the instrument's view:
- the payload runs from the ledger's head to its tail, matched with whitespace normalised;
- the head must occur exactly once in the view, and the tail must follow it within 40,000
  characters, before the payload's closing quote;
- line breaks are rendered by the payload join rule (F2), against the frozen lexicon:
  - a line-end hyphen between digits is kept;
  - one before a lower-case continuation is dropped, if the joined form is attested in at least
    2 issues and the hyphenated form in none;
  - it is kept if the hyphenated form is attested in at least 2 issues and the joined form in
    none;
  - anything else is undecided;
  - every other line break is a space.

If the payload is not found, is ambiguous, or has an undecided join, the event is uncertain with
that evidence. It is never repaired by hand.

**Dates.**
- A leading ISO date in the ledger's commencement wins; otherwise the date in parentheses.
- An unresolved condition takes the date fixed by an adjudicated second-order determination
  (`second_order_reaching`, decision `reaches_mt`) for the same instrument and carrier section.
- Otherwise the time is unresolved.

**Not text changes:**
- the application ban of 8/2023 AB;
- 2024/29 § 3 (3), a commencement clause the ledger lists as OTHER.

Both go to `annotations`, not to events.

**Pre-commencement.** The Mth.'s changes worded "a következő szöveggel lép hatályba" are
pre-commencement events.

**Operation types (`--types`).** `registered` (the default) writes the ledger's operation as the
event's op, as Phase 2 registered it (byte-identical events). It loses destructive scope: an
ANNUL of words (Constitutional Court "szövegrésze … megsemmisíti") becomes the engine's
whole-unit ANNUL with old text. `typed` (A3 Phase 2.1) converts by one explicit, total table,
`CONVERSION`: (ledger operation, scope class, old text present) -> (engine type, scope). A
words annulment is ANNUL_TEXT, never ANNUL. Anything not in the table is refused: an UNKNOWN
event, always uncertain, with the blocker `conversion_refused` and its evidence. Every typed
event records its conversion in `provenance.conversion`.

  tools/mt_ledger_records.py --ledger L --index INDEX --lexicon LEX --out EVENTS.jsonl --manifest M.json [--types typed]
"""
import argparse
import hashlib
import json
import os
import re

DATE = re.compile(r"(\d{4}-\d{2}-\d{2})")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def lexicon(path):
    lex = {}
    for line in open(path, encoding="utf-8"):
        if "\t" in line:
            w, n = line.rstrip("\n").rsplit("\t", 1)
            if n.isdigit():
                lex[w] = int(n)
    return lex


def norm(s):
    return re.sub(r"\s+", " ", s or "").strip()


def instruction_words(evidence):
    """The instruction wording a reader recorded, without any quoted payload: its last 40
    characters, whitespace normalised."""
    e = norm((evidence or "").split("„")[0]).rstrip(":").strip()
    return e[-40:] if len(e) >= 12 else None


def find_payload(view, head, tail, lex, evidence=None, sec=None):
    """Locate head..tail in the view, comparing with whitespace normalised. Returns (text, evidence)."""
    pos = []
    flat = []
    for i, ch in enumerate(view):
        c = " " if ch.isspace() else ch
        if c == " " and flat and flat[-1] == " ":
            continue
        flat.append(c)
        pos.append(i)
    f = "".join(flat)
    h, t = norm(head), norm(tail)
    hits = [m.start() for m in re.finditer(re.escape(h), f)]
    if len(hits) > 1:
        # Several occurrences (an omnibus act repeats the wording for several laws): keep the
        # ones preceded, within 400 characters, by the instruction wording the reader recorded.
        # ones preceded, within 400 characters, by the Mt. unit's section designation and a
        # reference to the Mt. ("Mt.", "2012. évi I. törvény", "munka törvénykönyvéről").
        if sec:
            secre = re.compile(r"(?<![\d/])" + re.escape(sec) + r"\.\s*§")
            mtre = re.compile(r"\bMt\.|2012\. évi I\. törvény|munka törvénykönyvéről")
            hits2 = [x for x in hits if secre.search(f[max(0, x - 400):x]) and mtre.search(f[max(0, x - 400):x])]
            if len(hits2) == 1:
                hits = hits2
    if len(hits) != 1:
        return None, {"code": "payload_head", "evidence": {"head": head, "occurrences": len(hits),
                                                           "instruction": instruction_words(evidence)}}
    s = hits[0]
    e = f.find(t, s)
    if e < 0 or e - s > 40000:
        return None, {"code": "payload_tail", "evidence": {"head": head, "tail": tail}}
    vs, ve = pos[s], pos[e + len(t) - 1] + 1
    raw = view[vs:ve]
    text, und = render_simple(raw, lex)
    if und:
        return None, {"code": "payload_join", "evidence": {"undecided": und, "span": [vs, ve]}}
    return text, {"span": [vs, ve]}


def render_simple(raw, lex):
    lines = raw.split("\n")
    acc = lines[0]
    und = []
    for ln in lines[1:]:
        m1 = re.search(r"(\w+)-$", acc)
        m2 = re.match(r"(\w+)", ln)
        if m1 and m2:
            a, b = m1.group(1), m2.group(1)
            if a[-1].isdigit() and b[0].isdigit():
                acc += ln
                continue
            joined, hyph = lex.get(a + b, 0), lex.get(a + "-" + b, 0)
            if b[0].islower() and joined >= 2 and hyph == 0:
                acc = acc[:-1] + ln
                continue
            if hyph >= 2 and joined == 0:
                acc += ln
                continue
            und.append(a + "-" + b)
            acc += ln
            continue
        acc = (acc + " " + ln) if acc and ln else acc + ln
    return norm(acc), und


def scope_of(s):
    s = (s or "").lower()
    m = re.findall(r"sentence (\d+)", s)
    if m:
        return [{"kind": "sentence", "n": int(x)} for x in m]
    if s.startswith("closing"):
        return [{"kind": "closing", "n": None}]
    if s == "title" or s.startswith("title"):
        return [{"kind": "title", "n": None}]
    return [{"kind": "whole", "n": None}]


def scope_class(s):
    """The ledger scope's class: what part of the unit the operation acts on."""
    s = norm(s).lower()
    if not s:
        return "default"
    if s.startswith("words"):
        return "words"
    if re.search(r"sentence \d+", s):
        return "sentence"
    if s.startswith("closing"):
        return "closing"
    if s.startswith("title"):
        return "title"
    if s.startswith("whole"):
        return "unit"
    if s.startswith("before the title"):
        return "placement"
    if s.startswith("new subtitle") or re.match(r"subtitle \S+ replaced in full", s):
        return "compound"
    return "other"


# The conversion table (typed mode): (ledger operation, scope class, old text present) ->
# engine type. Total by refusal: a key not here is refused. Text-level sources map only to
# text-level types, unit-level sources only to unit-level types; no implicit conversion.
CONVERSION = {
    ("REPEAL", "default", False): "REPEAL",
    ("REPEAL", "unit", False): "REPEAL",
    ("REPEAL_TEXT", "default", True): "REPEAL_TEXT",
    ("REPEAL_TEXT", "words", True): "REPEAL_TEXT",
    ("ANNUL", "default", False): "ANNUL",
    ("ANNUL", "unit", False): "ANNUL",
    ("ANNUL", "words", True): "ANNUL_TEXT",
    ("ANNUL", "sentence", True): "ANNUL_TEXT",
    ("REPLACE_TEXT", "default", True): "REPLACE_TEXT",
    ("REPLACE_TEXT", "words", True): "REPLACE_TEXT",
    ("REPLACE_TEXT", "sentence", True): "REPLACE_TEXT",
    ("REPLACE_TEXT", "closing", True): "REPLACE_TEXT",
    ("REENACT", "default", False): "REENACT",
    ("REENACT", "unit", False): "REENACT",
    ("REENACT", "compound", False): "REENACT",
    ("INSERT", "default", False): "INSERT",
    ("INSERT", "placement", False): "INSERT",
    ("INSERT", "compound", False): "INSERT",
    ("INSERT", "title", False): "INSERT",
    ("REPLACE_TITLE", "title", False): "REPLACE_TITLE",
}
# The engine's text-level and unit-level types (src/apply/apply.h): the table never crosses.
TEXT_TYPES = {"REPLACE_TEXT", "REPEAL_TEXT", "ANNUL_TEXT", "REPLACE_TITLE"}
TEXT_SOURCES = {"REPLACE_TEXT", "REPEAL_TEXT", "REPLACE_TITLE"}


def check_table():
    """The table never crosses levels: a text-level source (a text operation, or an annulment
    of words: old text present) gives a text-level type, a unit-level source a unit-level one."""
    for (op, cls, old), t in CONVERSION.items():
        text_src = op in TEXT_SOURCES or (op == "ANNUL" and old)
        if text_src != (t in TEXT_TYPES) or (t in TEXT_TYPES and t != "REPLACE_TITLE") != old:
            raise SystemExit(f"conversion table crosses levels: {(op, cls, old)} -> {t}")


def convert(op, scope, old):
    """(engine type, conversion record) or (None, refusal evidence)."""
    key = (op, scope_class(scope), bool(old))
    t = CONVERSION.get(key)
    rec = {"source": op, "scope": scope, "scope_class": key[1], "old_text": bool(old)}
    if t is None:
        return None, rec
    return t, dict(rec, type=t)


def target_of(u):
    u = norm(u)
    m = re.match(r"(\d+(?:/[A-Z])?)\.\s*alcím", u)
    if m:
        return "alcim:" + m.group(1)
    m = re.match(r"([IVXLC]+)\.\s*fejezet$", u, re.I)
    if m:
        return "fejezet:" + m.group(1)
    m = re.match(r"(§\s*\d+(?:/[A-Z])?(?:\s*\(\d+[a-z]?\))?(?:\s*[a-z]{1,2}\))?(?:\s*[a-z]{2}\))?)", u)
    return norm(m.group(1)) if m else u


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--index", required=True)
    ap.add_argument("--lexicon", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--instruction", choices=("section", "carrier"), default="section",
                    help="atomic group: the carrier section (registered) or the carrier unit "
                         "(a post-hoc variant)")
    ap.add_argument("--types", choices=("registered", "typed"), default="registered",
                    help="operation types: the ledger's operation as registered, or the typed "
                         "conversion table (A3 Phase 2.1)")
    a = ap.parse_args()
    check_table()
    L = json.load(open(a.ledger))
    lex = lexicon(a.lexicon)
    idx = {}
    for line in open(a.index, encoding="utf-8"):
        x = json.loads(line)
        idx[x["key"]] = x
    vdir = os.path.dirname(a.index)
    views = {}
    det = {}
    for s in L.get("second_order_reaching", []):
        d = DATE.search(s.get("commences") or "")
        sec = re.search(r"(\d+)", s.get("amended") or "")
        if d and s.get("amended_act"):
            for u in s.get("mt_units") or []:
                det[(s["amended_act"], target_of(u))] = (d.group(1), s.get("instrument"), s.get("carrier"))
            if sec:
                det[(s["amended_act"], "§sec" + sec.group(1))] = (d.group(1), s.get("instrument"), s.get("carrier"))
    events = [{"id": "base:commence", "instruction": "base", "op": "COMMENCE", "pre_commencement": False,
               "target": None, "scope": {"kind": "whole", "n": None}, "all_occurrences": False, "old": None,
               "new": None, "effective": "2012-07-01", "promulgated": idx["TV/2012/1"]["date"],
               "instrument": "TV/2012/1", "position": [0, 0], "certain": True, "blockers": [],
               "provenance": {"clause": "298. § (1)"}}]
    annotations = []
    for n, o in enumerate(L["first_order"]):
        inst = o["instrument"]
        lid = f"ledger:{n:03d}"
        if inst == "H/2023/AB/8" or o["operation"] == "OTHER":
            annotations.append({"id": lid, "instrument": inst, "carrier": o["carrier"], "mt_unit": o["mt_unit"],
                                "operation": o["operation"], "note": o.get("scope") or o.get("evidence")})
            continue
        com = o.get("commences") or ""
        m = re.match(r"^(\d{4}-\d{2}-\d{2})", com) or re.search(r"\((\d{4}-\d{2}-\d{2})\)", com)
        eff, blockers, prov_time = (m.group(1) if m else None), [], None
        if eff is None:
            k = (inst, target_of(o["mt_unit"]))
            ks = (inst, "§sec" + str(o.get("section")))
            hit = det.get(k) or det.get(ks)
            if hit:
                eff, prov_time = hit[0], {"determination": hit[1], "carrier": hit[2]}
            else:
                blockers.append({"code": "time_unresolved", "evidence": {"ledger": lid, "commences": com}})
        op = o["operation"]
        conv = None
        if a.types == "typed":
            t, conv = convert(op, o.get("scope"), o.get("old_text"))
            if t is None:
                blockers.append({"code": "conversion_refused", "evidence": dict(conv, ledger=lid)})
                t = "UNKNOWN"
            op = t
        pre = inst == "TV/2012/86" and "lép hatályba" in (o.get("evidence") or "")
        new = None
        if (op in ("REENACT", "INSERT", "REPLACE_TITLE")
                or (op == "REPLACE_TEXT" and o.get("new_text_head"))):
            head, tail = o.get("new_text_head") or "", o.get("new_text_tail") or ""
            if op == "REPLACE_TEXT" and norm(head) == norm(tail):
                new = norm(head)
            else:
                key = inst
                vf = os.path.join(vdir, idx[key]["file"]) if key in idx else None
                if vf and vf not in views:
                    views[vf] = open(vf, encoding="utf-8").read()
                if vf:
                    msec = re.match(r"§\s*(\d+(?:/[A-Z])?)", norm(o["mt_unit"]))
                    new, ev = find_payload(views[vf], head, tail, lex, o.get("evidence"),
                                           msec.group(1) if msec else None)
                    if new is None:
                        blockers.append(dict(ev, evidence=dict(ev["evidence"], ledger=lid)))
                else:
                    blockers.append({"code": "payload_view", "evidence": {"ledger": lid, "instrument": inst}})
        for k, sc in enumerate(scope_of(o.get("scope"))):
            prov = {"ledger": lid, "carrier": o["carrier"], "packets": o.get("packets"),
                    "commences": com, "determination": prov_time}
            if conv is not None:
                prov["conversion"] = conv
            events.append({
                "id": lid + (f":s{sc['n']}" if sc["kind"] == "sentence" else ""),
                "instruction": f"{inst}#{o['carrier'] if a.instruction == 'carrier' else (o.get('section') or o['carrier'])}",
                "op": op, "pre_commencement": pre,
                "target": target_of(o["mt_unit"]), "scope": sc, "all_occurrences": False,
                "old": o.get("old_text") or None, "new": new,
                "effective": eff, "promulgated": idx[inst]["date"], "instrument": inst,
                "position": [(o.get("where") or {}).get("issue_line") or 0, n * 4 + k],
                "certain": not blockers, "blockers": blockers,
                "provenance": prov})
    with open(a.out, "w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
    man = {"version": "cik-a3-mt-ledger-events/1", "instruction": a.instruction,
           "inputs": {k: {"path": os.path.realpath(p), "sha256": sha(p)}
                      for k, p in (("ledger", a.ledger), ("index", a.index), ("lexicon", a.lexicon))},
           "annotations": annotations,
           **({"types": "typed", "conversion": {"|".join(map(str, k)): v for k, v in CONVERSION.items()}}
              if a.types == "typed" else {}),
           "output": {"path": os.path.realpath(a.out), "sha256": sha(a.out), "events": len(events),
                      "certain": sum(e["certain"] for e in events),
                      "uncertain": sum(not e["certain"] for e in events)}}
    json.dump(man, open(a.manifest, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(man["output"]))


if __name__ == "__main__":
    main()
