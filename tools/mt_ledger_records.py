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

**Phase 2.1 corrections (experimental; off by default, so the registered output is unchanged).**

`--labels view` (correction 5) recovers a paragraph label the ledger's head starts after. For a
REENACT or INSERT on a section, paragraph, point or subpoint whose payload does not already start
with that unit's label, the payload is extended back to the label when, in the view, the head is
preceded only by white space (and at most one opening quotation mark „ or ") and before that by
exactly the label the ledger's unit requires: "(4)" for § 51 (4), "m)" for § 55 (1) m),
"204/A. §" for § 204/A. The label must itself start a line or follow an opening quotation mark.
The event's provenance records the view file, the label's byte span in it and the label. Nothing
else is recovered; a label is never synthesised.

`--instruction independent` (correction 6) splits a carrier section's atomic group into its
carrier units only where independence is established. Two candidate units (carrier units, for
example 175. § (14) and 175. § (34)) stay in one group unless all of these hold:
- C1 disjoint effects: no target of one is the same as, an ancestor of or a descendant of a
  target of the other (engine addresses; a subtitle or chapter contains its sections, from the
  base tree; an inserted section N/A is in N's containers). The ledger has no explicit order
  field, so no explicit ordering can override this.
- C2 no unresolved shared designation: no entry of either has a target the engine grammar or the
  base tree does not resolve (an inserted subtitle's extent is not known), and no range in one
  ("(3a)–(3c)") overlaps a target of the other.
- C3 no shared payload: no payload span of one overlaps a payload span of the other in the view,
  and neither has a payload_head or payload_join blocker.
- C4 independently established commencement: every event of both has an effective date (no
  time_unresolved).
- C5 complete instructions: the candidates are different instructions: their carriers differ at
  paragraph level (points of one paragraph, or of a section without paragraphs, share its
  opening words and are one instruction). An uncertain event keeps its whole candidate together;
  it does not by itself join the candidate to another.
Failing pairs are joined transitively; each component is one atomic group. The manifest records
each group's candidates, their evidence and every pair's failing criteria.

**Base fidelity (Phase 2.1 correction 4, off by default).** With `--fidelity WORDLEX`, each
view a payload is read from is first corrected by `tools/mt_base_fidelity.py` (a space is
inserted only where the PDF's word geometry and the lexicons agree; `--lexicon` is the frozen
lexicon it consults). The corrections and their evidence go to `--fidelity-log`, the manifest
binds the word lexicon and each corrected view's digest, and every payload span is also given in
original view offsets (`span_original`). A recovered label's byte span (`--labels view`) is
always in the original view file, which the driver checks; with the flag the corrected view's
character span is recorded beside it. Without the flag the output is unchanged.

**Operation types (`--types`).** `registered` (the default) writes the ledger's operation as the
event's op, as Phase 2 registered it (byte-identical events). It loses destructive scope: an
ANNUL of words (Constitutional Court "szövegrésze … megsemmisíti") becomes the engine's
whole-unit ANNUL with old text. `typed` (A3 Phase 2.1) converts by one explicit, total table,
`CONVERSION`: (ledger operation, scope class, old text present) -> (engine type, scope). A
words annulment is ANNUL_TEXT, never ANNUL. Anything not in the table is refused: an UNKNOWN
event, always uncertain, with the blocker `conversion_refused` and its evidence. Every typed
event records its conversion in `provenance.conversion`.

  tools/mt_ledger_records.py --ledger L --index INDEX --lexicon LEX --out EVENTS.jsonl --manifest M.json
      [--labels view] [--instruction section|carrier|independent --base BASE.json]
      [--fidelity WORDLEX --fidelity-log LOG.json [--pdf-dir DIR]] [--types registered|typed]
  tools/mt_ledger_records.py --self-test
"""
import argparse
import bisect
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


UNIT = re.compile(r"^§ (\d+(?:/[A-Z])?)((?: \(\d+[a-z]?\))?(?: [a-z]{1,2}\))?(?: [a-z]{2}\))?)$")


def unit_label(target):
    """The label a § address's own unit prints ("(4)", "m)", "204/A. §"); None otherwise."""
    m = UNIT.match(target) if isinstance(target, str) else None
    if not m:
        return None
    rest = m.group(2).split()
    return rest[-1] if rest else m.group(1) + ". §"


def label_re(lab):
    return re.escape(lab[:-3]) + r"\.[ \t]*§" if lab.endswith(". §") else re.escape(lab)


def recover_label(view, vs, target):
    """Correction 5: the label of `target` printed just before view[vs:] (only white space and at
    most one opening quotation mark between), itself at a line start or after an opening quotation
    mark. Returns its evidence, or None."""
    lab = unit_label(target)
    if lab is None:
        return None
    before = view[max(0, vs - 200):vs]
    m = re.search("(" + label_re(lab) + ")" + r"\s*[„\"]?\s*\Z", before)
    if not m:
        return None
    ls = vs - len(before) + m.start(1)
    le = ls + len(m.group(1))
    j = ls
    while j > 0 and view[j - 1] in " \t":
        j -= 1
    prev = view[j - 1] if j > 0 else "\n"
    if prev not in "\n„\"":
        return None
    b0 = len(view[:ls].encode("utf-8"))
    return {"label": view[ls:le], "expected": lab, "char_span": [ls, le],
            "byte_span": [b0, b0 + len(view[ls:le].encode("utf-8"))],
            "after": "line start" if prev == "\n" else prev}


def find_payload(view, head, tail, lex, evidence=None, sec=None, label=None):
    """Locate head..tail in the view, comparing with whitespace normalised. Returns (text, evidence).
    With `label` (an engine address), a missing label of that unit is recovered from the view
    (correction 5); the evidence then has "label"."""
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
    lab = None
    if label is not None and unit_label(label) is not None \
            and not re.match(label_re(unit_label(label)), f[s:]):
        lab = recover_label(view, vs, label)
        if lab:
            vs = lab["char_span"][0]
    raw = view[vs:ve]
    text, und = render_simple(raw, lex)
    if und:
        ev = {"code": "payload_join", "evidence": {"undecided": und, "span": [vs, ve]}}
        if lab:
            ev["evidence"]["label"] = lab
        return None, ev
    return text, dict({"span": [vs, ve]}, **({"label": lab} if lab else {}))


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


# ---- correction 6: instruction-level atomicity where independence is established -------------

ADDR = re.compile(r"^(?:§ \d+(?:/[A-Z])?(?: \(\d+[a-z]?\))?(?: [a-z]{1,2}\))?(?: [a-z]{2}\))?"
                  r"|(?:alcím|alcim|fejezet|rész):[0-9IVXLC]+(?:/[A-Z])?)$")
RANGE = re.compile(r"(?:§\s*(\d+(?:/[A-Z])?)\s*)?\((\d+[a-z]?)\)\s*[-–]\s*\((\d+[a-z]?)\)")


def canon(a):
    return "alcím:" + a[6:] if a.startswith("alcim:") else a


def containers(units):
    """address -> its containers (subtitle, chapter, part), from the base tree's document order.

    Document order is byte order (`spans.text[0]`). The tree's unit list is nested, not in
    document order (alcím:2 at byte 400 is listed before § 1 at byte 152)."""
    cur = {"part": None, "chapter": None, "subtitle": None}
    out = {}
    for u in sorted(units, key=lambda u: (u.get("spans") or {}).get("text", [0])[0]):
        k, a = u["kind"], u["address"]
        if k == "part":
            cur = {"part": a, "chapter": None, "subtitle": None}
            out[a] = []
        elif k == "chapter":
            cur["chapter"], cur["subtitle"] = a, None
            out[a] = [x for x in (cur["part"],) if x]
        elif k == "subtitle":
            cur["subtitle"] = a
            out[a] = [x for x in (cur["chapter"], cur["part"]) if x]
        elif k == "section":
            out[a] = [x for x in (cur["subtitle"], cur["chapter"], cur["part"]) if x]
    return out


def chain(a, cont):
    """The address and every unit containing it, or None if the engine grammar or the base tree
    does not resolve it (an inserted subtitle, a section the base does not place)."""
    a = canon(a)
    if not ADDR.match(a):
        return None
    if not a.startswith("§"):
        return [a] + cont[a] if a in cont else None
    parts = a.split(" ")
    out = [" ".join(parts[:k]) for k in range(len(parts), 1, -1)]
    sec = out[-1]
    c = cont.get(sec)
    if c is None:
        m = re.match(r"(§ \d+)/[A-Z]$", sec)
        c = cont.get(m.group(1)) if m else None
    return None if c is None else out + c


def effect_targets(o):
    """The ledger entry's units as engine addresses (a section inserted with its subtitle is both)."""
    u = norm(o["mt_unit"])
    m = re.match(r"(§ \d+(?:/[A-Z])?) \(with preceding alcím (\d+(?:/[A-Z])?)\)$", u)
    if m:
        return [m.group(1), "alcím:" + m.group(2)]
    return [canon(target_of(u))]


def entry_ranges(o, targets):
    """Ranges in the entry's unit or scope: (parent address, first label, last label)."""
    out = []
    for txt in (o.get("mt_unit") or "", o.get("scope") or ""):
        for m in RANGE.finditer(txt):
            par = "§ " + m.group(1) if m.group(1) else next(
                (re.match(r"§ \d+(?:/[A-Z])?", t).group(0) for t in targets if t.startswith("§")), None)
            out.append((par, m.group(2), m.group(3)))
    return out


def lkey(x):
    m = re.match(r"(\d+)([a-z]?)$", x)
    return (int(m.group(1)), m.group(2)) if m else None


def in_range(t, r):
    """Whether address t is, contains or lies inside the range r (unparsed: assumed to)."""
    par, a, b = r
    if par is None or lkey(a) is None or lkey(b) is None:
        return True
    if par == t or par.startswith(t + " "):
        return True
    if not t.startswith(par + " "):
        return False
    m = re.match(r"\((\d+[a-z]?)\)", t[len(par) + 1:])
    return m is None or lkey(a) <= lkey(m.group(1)) <= lkey(b)


def carrier_unit(carrier):
    """The instruction a carrier belongs to: its section and paragraph (points of one paragraph,
    or of a section without paragraphs, share its opening words). None if not parseable."""
    c = norm(carrier)
    m = re.match(r"^(?:§\s*(\d+(?:/[A-Z])?)|(\d+(?:/[A-Z])?)\.\s*§)(?:\s*(\(\d+[a-z]?\)))?", c)
    if not m:
        return None
    return "§ " + (m.group(1) or m.group(2)) + (" " + m.group(3) if m.group(3) else "")


def candidate(carrier, entries, cont):
    """One candidate unit's evidence. entries: dicts with ledger, entry (the ledger object),
    events (ids, certain, blockers codes, effective), spans ([file, start, end])."""
    c = {"carrier": carrier, "instruction_unit": carrier_unit(carrier), "ledger": [], "targets": [],
         "unresolved": [], "ranges": [], "spans": [], "payload_blockers": [], "dates": [],
         "time_unresolved": [], "uncertain": []}
    for x in entries:
        o = x["entry"]
        ts = effect_targets(o)
        c["ledger"].append(x["ledger"])
        for t in ts:
            c["targets"].append(t)
            if chain(t, cont) is None:
                c["unresolved"].append({"ledger": x["ledger"], "target": t, "unit": o["mt_unit"]})
        for r in entry_ranges(o, ts):
            c["ranges"].append({"ledger": x["ledger"], "range": list(r)})
        c["spans"] += [{"ledger": x["ledger"], "span": sp} for sp in x["spans"]]
        for ev in x["events"]:
            codes = ev["blockers"]
            c["payload_blockers"] += [{"event": ev["id"], "code": k} for k in codes
                                      if k in ("payload_head", "payload_join")]
            if ev["effective"] is None or "time_unresolved" in codes:
                c["time_unresolved"].append(ev["id"])
            else:
                c["dates"].append({"event": ev["id"], "effective": ev["effective"],
                                   "source": "determination" if ev.get("determination") else "ledger"})
            if not ev["certain"]:
                c["uncertain"].append({"event": ev["id"], "blockers": codes})
    return c


def related(a, b, cont):
    """Same unit, or one contains the other (both resolved)."""
    ca, cb = chain(a, cont), chain(b, cont)
    return ca is not None and cb is not None and (canon(a) in cb or canon(b) in ca)


def pair_criteria(A, B, cont):
    """The five criteria for keeping candidates A and B in separate groups. Each: holds, evidence."""
    out = {}
    rel = [[a, b] for a in A["targets"] for b in B["targets"] if related(a, b, cont)]
    out["C1_disjoint_effects"] = {"holds": not rel, "evidence": {"related_targets": rel,
                                                                 "ledger_order": None}}
    over = [{"range": r, "target": t} for X, Y in ((A, B), (B, A)) for r in X["ranges"]
            for t in Y["targets"] if in_range(canon(t), tuple(r["range"]))]
    unres = A["unresolved"] + B["unresolved"]
    out["C2_no_shared_designation"] = {"holds": not unres and not over,
                                       "evidence": {"unresolved": unres, "range_overlaps": over}}
    so = [[x, y] for x in A["spans"] for y in B["spans"]
          if x["span"][0] == y["span"][0] and x["span"][1] < y["span"][2] and y["span"][1] < x["span"][2]]
    pb = A["payload_blockers"] + B["payload_blockers"]
    out["C3_no_shared_payload"] = {"holds": not so and not pb,
                                   "evidence": {"span_overlaps": so, "payload_blockers": pb}}
    tu = A["time_unresolved"] + B["time_unresolved"]
    out["C4_commencement_established"] = {"holds": not tu, "evidence": {"time_unresolved": tu}}
    ia, ib = A["instruction_unit"], B["instruction_unit"]
    out["C5_complete_instructions"] = {"holds": ia is not None and ib is not None and ia != ib,
                                       "evidence": {"instruction_units": [ia, ib]}}
    return out


def group_independent(cands, cont):
    """Union of the candidates whose pair fails any criterion. Returns (components as lists of
    candidate indexes in input order, failing pairs with evidence, number of pairs that hold)."""
    n = len(cands)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    fails, held = [], 0
    for i in range(n):
        for j in range(i + 1, n):
            cr = pair_criteria(cands[i], cands[j], cont)
            bad = {k: v["evidence"] for k, v in cr.items() if not v["holds"]}
            if bad:
                fails.append({"pair": [cands[i]["carrier"], cands[j]["carrier"]], "failing": bad})
                parent[find(j)] = find(i)
            else:
                held += 1
    comps = {}
    for i in range(n):
        comps.setdefault(find(i), []).append(i)
    return sorted(comps.values()), fails, held


def to_original(ins, k):
    """A character offset of a corrected view in the original view: the inserted spaces before it
    (ins: their sorted offsets in the corrected string) are subtracted."""
    return k - bisect.bisect_left(ins, k)


def build(L, idx, vdir, lex, instruction="section", labels="off", cont=None, annul_words="whole",
          fid=None, types="registered"):
    """Ledger to engine events. Returns (events, annotations, extra manifest fields). fid: the
    base fidelity layer's state (--fidelity), or None."""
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
    annotations, recovered, side = [], [], {}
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
        words_annul = None
        conv = None
        if types == "typed":
            t, conv = convert(op, o.get("scope"), o.get("old_text"))
            if t is None:
                blockers.append({"code": "conversion_refused", "evidence": dict(conv, ledger=lid)})
                t = "UNKNOWN"
            op = t
        elif annul_words == "text" and op == "ANNUL" and (o.get("scope") or "").lower().startswith("words") \
                and (o.get("old_text") or "").strip():
            # A Constitutional Court decision that annuls words ("… szövegrésze … megsemmisíti")
            # removes those words; the unit stays in force. Passed as a whole-unit ANNUL it would
            # end the unit. Mapped to REPEAL_TEXT of the annulled words, recorded in provenance.
            op = "REPEAL_TEXT"
            words_annul = {"ledger_operation": "ANNUL", "scope": o.get("scope"), "words": o.get("old_text")}
        pre = inst == "TV/2012/86" and "lép hatályba" in (o.get("evidence") or "")
        new, spans, lab, vrel, pay = None, [], None, None, None
        if op in ("REENACT", "INSERT", "REPLACE_TITLE") or (op == "REPLACE_TEXT" and o.get("new_text_head")):
            head, tail = o.get("new_text_head") or "", o.get("new_text_tail") or ""
            if op == "REPLACE_TEXT" and norm(head) == norm(tail):
                new = norm(head)
            else:
                key = inst
                vf = os.path.join(vdir, idx[key]["file"]) if key in idx else None
                if vf and vf not in views:
                    if fid is None:
                        views[vf] = open(vf, encoding="utf-8", newline="").read()
                    else:
                        pdf = os.path.join(fid["pdf_dir"], os.path.basename(os.path.dirname(vf)) + ".pdf")
                        fixed, fev = fid["detect"](vf, pdf)
                        views[vf] = fixed.decode("utf-8")
                        raw = open(vf, "rb").read()
                        # inserted spaces as character offsets of the corrected string
                        fid["ins"][vf] = [len(raw[:o].decode("utf-8")) + k
                                          for k, o in enumerate(fev["map"]["inserted_at"])]
                        fid["views"][vf] = fev
                if vf:
                    vrel = idx[key]["file"]
                    msec = re.match(r"§\s*(\d+(?:/[A-Z])?)", norm(o["mt_unit"]))
                    want = target_of(o["mt_unit"]) if labels == "view" and op in ("REENACT", "INSERT") else None
                    new, ev = find_payload(views[vf], head, tail, lex, o.get("evidence"),
                                           msec.group(1) if msec else None, want)
                    if new is None:
                        blockers.append(dict(ev, evidence=dict(ev["evidence"], ledger=lid)))
                        sp = ev["evidence"].get("span")
                    else:
                        sp = ev["span"]
                    if sp:
                        spans.append([vrel, sp[0], sp[1]])
                        if fid is not None:
                            orig = [to_original(fid["ins"][vf], sp[0]), to_original(fid["ins"][vf], sp[1])]
                            (ev if "span" in ev else ev["evidence"])["span_original"] = orig
                            pay = {"view": vf, "span": sp, "span_original": orig}
                    lab = ev.get("label") if new is not None else None
                    if lab and fid is not None:
                        # the label was found in the corrected view: its span in the original file
                        cs = lab["char_span"]
                        orig_text = open(vf, encoding="utf-8", newline="").read()
                        oc = [to_original(fid["ins"][vf], cs[0]), to_original(fid["ins"][vf], cs[1])]
                        b0 = len(orig_text[:oc[0]].encode("utf-8"))
                        lab = dict(lab, corrected_char_span=cs, char_span=oc,
                                   byte_span=[b0, b0 + len(orig_text[oc[0]:oc[1]].encode("utf-8"))])
                    if lab:
                        raw = open(vf, "rb").read()
                        b0, b1 = lab["byte_span"]
                        if raw[b0:b1].decode("utf-8") != lab["label"]:
                            raise SystemExit(f"{lid}: label byte span does not match the view file")
                        lab = {"view": vrel, "view_sha256": sha(vf), "byte_span": lab["byte_span"],
                               "label": lab["label"], "required": lab["expected"], "after": lab["after"],
                               **({"corrected_char_span": lab["corrected_char_span"]}
                                  if "corrected_char_span" in lab else {})}
                        recovered.append(dict(lab, ledger=lid, unit=o["mt_unit"], instrument=inst,
                                              head=head, payload_start=(new or "")[:80]))
                else:
                    blockers.append({"code": "payload_view", "evidence": {"ledger": lid, "instrument": inst}})
        group = o.get("section") or o["carrier"]
        for k, sc in enumerate(scope_of(o.get("scope"))):
            prov = {"ledger": lid, "carrier": o["carrier"], "packets": o.get("packets"),
                    "commences": com, "determination": prov_time}
            if lab:
                prov["label_recovered"] = lab
            if words_annul:
                prov["annulment_of_words"] = words_annul
            if fid is not None:
                prov["payload"] = pay
            if conv is not None:
                prov["conversion"] = conv
            events.append({
                "id": lid + (f":s{sc['n']}" if sc["kind"] == "sentence" else ""),
                "instruction": f"{inst}#{o['carrier'] if instruction == 'carrier' else group}",
                "op": op, "pre_commencement": pre,
                "target": target_of(o["mt_unit"]), "scope": sc, "all_occurrences": False,
                "old": o.get("old_text") or None, "new": new,
                "effective": eff, "promulgated": idx[inst]["date"], "instrument": inst,
                "position": [(o.get("where") or {}).get("issue_line") or 0, n * 4 + k],
                "certain": not blockers, "blockers": blockers,
                "provenance": prov})
        side[lid] = {"ledger": lid, "entry": o, "group": f"{inst}#{group}", "spans": spans}
    extra = {}
    if labels == "view":
        extra["labels_recovered"] = recovered
    if instruction == "independent":
        extra["grouping"] = regroup(events, side, cont)
    return events, annotations, extra


def regroup(events, side, cont):
    """Correction 6 over the built events: rename each event's instruction to its component."""
    by = {}
    for e in events[1:]:
        lid = e["provenance"]["ledger"]
        x = side[lid]
        x.setdefault("events", []).append({"id": e["id"], "certain": e["certain"],
                                           "blockers": [b["code"] for b in e["blockers"]],
                                           "effective": e["effective"],
                                           "determination": e["provenance"]["determination"]})
        cl = by.setdefault(x["group"], {}).setdefault(e["provenance"]["carrier"], [])
        if not any(y is x for y in cl):
            cl.append(x)
    name, record = {}, []
    for g, cs in by.items():
        carriers = list(cs)
        cands = [candidate(c, cs[c], cont) for c in carriers]
        if len(cands) == 1:
            record.append({"group": g, "decision": "single candidate", "candidates": cands,
                           "components": [[carriers[0]]], "instructions": [g]})
            for x in cs[carriers[0]]:
                name[x["ledger"]] = g
            continue
        comps, fails, held = group_independent(cands, cont)
        inst = g.split("#")[0]
        names = []
        for comp in comps:
            if len(comps) == 1:
                nm = g
            elif len(comp) == 1:
                nm = f"{inst}#{carriers[comp[0]]}"
            else:
                nm = g + "/" + "+".join(carriers[i] for i in comp)
            names.append(nm)
            for i in comp:
                for x in cs[carriers[i]]:
                    name[x["ledger"]] = nm
        record.append({"group": g, "decision": "split" if len(comps) > 1 else "kept",
                       "candidates": cands, "components": [[carriers[i] for i in c] for c in comps],
                       "instructions": names, "pairs": len(cands) * (len(cands) - 1) // 2,
                       "pairs_independent": held, "pairs_failing": fails,
                       "failing_by_criterion": {k: sum(k in f["failing"] for f in fails) for k in (
                           "C1_disjoint_effects", "C2_no_shared_designation", "C3_no_shared_payload",
                           "C4_commencement_established", "C5_complete_instructions")}})
    for e in events[1:]:
        e["instruction"] = name[e["provenance"]["ledger"]]
    return record


def self_test():
    """Correction 5 and 6 rules on synthetic inputs; each criterion failing alone."""
    import tempfile
    # -- correction 5: label recovery
    v = "lép:\n„(4) A munkáltató biztosítja\nX.”\n"
    vs = v.index("A munk")
    r = recover_label(v, vs, "§ 51 (4)")
    assert r and r["label"] == "(4)" and r["after"] == "„", r
    assert v.encode("utf-8")[r["byte_span"][0]:r["byte_span"][1]] == b"(4)", r
    assert recover_label(v, vs, "§ 51 (5)") is None                    # another label: nothing
    v2 = "„(3) Első.\n(4) A munkáltató\n"
    assert recover_label(v2, v2.index("A munk"), "§ 51 (4)")["after"] == "line start"
    assert recover_label("a (4) A munk", 6, "§ 51 (4)") is None       # a reference, not a label
    assert recover_label("lép: A munk", 5, "§ 51 (4)") is None          # nothing printed
    v3 = "„ba) A munk"
    assert recover_label(v3, v3.index("A"), "§ 9 (1) a)") is None       # "a)" inside "ba)"
    v4 = "„m) az országgyűlési"
    assert recover_label(v4, v4.index("az"), "§ 55 (1) m)")["label"] == "m)"
    v5 = "ki:\n„204/A. § (1) Ha olyan"
    assert recover_label(v5, v5.index("(1) Ha"), "§ 204/A")["label"] == "204/A. §"
    assert recover_label(v, vs, "alcím:5") is None                      # not a § unit
    lex = {}
    t, ev = find_payload(v, "A munkáltató", "biztosítja", lex, label="§ 51 (4)")
    assert t == "(4) A munkáltató biztosítja" and ev["label"]["label"] == "(4)", (t, ev)
    t, ev = find_payload(v, "A munkáltató", "biztosítja", lex)
    assert t == "A munkáltató biztosítja" and "label" not in ev                # off by default
    t, ev = find_payload(v, "(4) A munkáltató", "biztosítja", lex, label="§ 51 (4)")
    assert t == "(4) A munkáltató biztosítja" and "label" not in ev            # already labelled
    # -- correction 6: the criteria
    units = [{"kind": k, "address": a} for k, a in (
        ("part", "rész:1"), ("chapter", "fejezet:I"), ("subtitle", "alcím:1"), ("section", "§ 1"),
        ("section", "§ 2"), ("subtitle", "alcím:2"), ("section", "§ 3"))]
    cont = containers(units)

    def cand(carrier, unit, n, scope=None, eff="2020-01-01", certain=True, codes=(), spans=()):
        e = {"ledger": f"ledger:{n:03d}", "entry": {"mt_unit": unit, "scope": scope},
             "events": [{"id": f"ledger:{n:03d}", "certain": certain, "blockers": list(codes),
                         "effective": eff, "determination": None}], "spans": [list(x) for x in spans]}
        return candidate(carrier, [e], cont)

    def failing(A, B):
        return sorted(k for k, v in pair_criteria(A, B, cont).items() if not v["holds"])
    A = cand("§ 5 (1)", "§ 1 (1)", 1, spans=[("v", 0, 10)])
    ok = cand("§ 5 (2)", "§ 3", 2, spans=[("v", 10, 20)])
    assert failing(A, ok) == [], failing(A, ok)
    assert failing(A, cand("§ 5 (2)", "§ 1", 2)) == ["C1_disjoint_effects"]           # ancestor
    assert failing(A, cand("§ 5 (2)", "§ 1 (1) a)", 2)) == ["C1_disjoint_effects"]    # descendant
    assert failing(A, cand("§ 5 (2)", "1. alcím", 2)) == ["C1_disjoint_effects"]      # subtitle
    assert failing(cand("§ 5 (2)", "§ 1/A", 2), cand("§ 5 (3)", "1. alcím", 3)) == ["C1_disjoint_effects"]
    assert failing(A, cand("§ 5 (2)", "2. alcím", 2)) == []                           # other subtitle
    assert failing(A, cand("§ 5 (2)", "9/A. alcím (after § 3)", 2)) == ["C2_no_shared_designation"]
    R = cand("§ 5 (2)", "§ 3 (3a)–(3c)", 2)
    assert failing(R, cand("§ 5 (3)", "§ 3 (3b)", 3)) == ["C2_no_shared_designation"]  # range
    assert failing(R, cand("§ 5 (3)", "§ 3 (4)", 3)) == []
    assert failing(A, cand("§ 5 (2)", "§ 3", 2, spans=[("v", 5, 20)])) == ["C3_no_shared_payload"]
    assert failing(A, cand("§ 5 (2)", "§ 3", 2, spans=[("w", 5, 20)])) == []          # other view
    assert failing(A, cand("§ 5 (2)", "§ 3", 2, certain=False, codes=["payload_head"])) == \
        ["C3_no_shared_payload"]
    assert failing(A, cand("§ 5 (2)", "§ 3", 2, eff=None, certain=False, codes=["time_unresolved"])) == \
        ["C4_commencement_established"]
    assert failing(cand("§ 5 a)", "§ 1 (1)", 1), cand("§ 5 b)", "§ 3", 2)) == ["C5_complete_instructions"]
    assert failing(cand("§ 5 (1) a)", "§ 1 (1)", 1), cand("§ 5 (1) b)", "§ 3", 2)) == \
        ["C5_complete_instructions"]
    assert failing(cand("rendelkező rész", "§ 1 (1)", 1), ok) == ["C5_complete_instructions"]
    # an uncertain event keeps its candidate whole but does not by itself join it to another
    U = cand("§ 5 (2)", "§ 3", 2, certain=False, codes=["payload_tail"])
    assert failing(A, U) == []
    # failing pairs join transitively
    B, C = cand("§ 5 (2)", "§ 1", 2), cand("§ 5 (3)", "§ 2", 3)
    comps, fails, held = group_independent([A, B, C], cont)
    assert comps == [[0, 1], [2]] and held == 2, (comps, fails, held)
    comps, _, _ = group_independent([A, B, cand("§ 5 (3)", "§ 1 (2)", 3)], cont)
    assert comps == [[0, 1, 2]], comps
    # -- build: both corrections on a synthetic ledger and view
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "i"))
        open(os.path.join(d, "i", "v.txt"), "w", encoding="utf-8", newline="").write(
            "1. § (1) Az Mt. 1. § (1) bekezdése helyébe a következő rendelkezés lép:\n"
            "„(1) Első szöveg.”\n(2) Az Mt. 3. §-a helyébe a következő rendelkezés lép:\n„3. § Más.”\n")
        idx = {"TV/2012/1": {"date": "2012-01-06"}, "TV/2020/1": {"date": "2020-01-01", "file": "i/v.txt"}}
        L = {"first_order": [
            {"instrument": "TV/2020/1", "carrier": "1. § (1)", "section": "1", "operation": "REENACT",
             "mt_unit": "§ 1 (1)", "scope": None, "new_text_head": "Első", "new_text_tail": "szöveg.",
             "commences": "2020-02-01", "evidence": ""},
            {"instrument": "TV/2020/1", "carrier": "1. § (2)", "section": "1", "operation": "REENACT",
             "mt_unit": "§ 3", "scope": None, "new_text_head": "3. § Más.", "new_text_tail": "Más.",
             "commences": "2020-02-01", "evidence": ""}]}
        ev, _, extra = build(L, idx, d, {}, "independent", "view", cont)
        assert ev[1]["new"] == "(1) Első szöveg." and ev[2]["new"] == "3. § Más.", ev
        lr = ev[1]["provenance"]["label_recovered"]
        assert lr["label"] == "(1)" and lr["view"] == "i/v.txt", lr
        assert [e["instruction"] for e in ev[1:]] == ["TV/2020/1#1. § (1)", "TV/2020/1#1. § (2)"], ev
        assert extra["grouping"][0]["decision"] == "split", extra
        ev, _, extra = build(L, idx, d, {}, "section", "off", None)
        assert ev[1]["new"] == "Első szöveg." and "label_recovered" not in ev[1]["provenance"]
        assert {e["instruction"] for e in ev[1:]} == {"TV/2020/1#1"} and extra == {}
    # -- annulment of words: REPEAL_TEXT only with --annul-words text, and only for "words"
    L = {"first_order": [
        {"instrument": "TV/2020/1", "carrier": "rendelkező rész", "section": None, "operation": "ANNUL",
         "mt_unit": "§ 65 (5)", "scope": "words", "old_text": "a felmondás előtt", "commences": "2020-02-01"},
        {"instrument": "TV/2020/1", "carrier": "rendelkező rész", "section": None, "operation": "ANNUL",
         "mt_unit": "§ 65 (6)", "scope": None, "old_text": None, "commences": "2020-02-01"}]}
    ev, _, _ = build(L, idx, "/nonexistent", {}, "section", "off", None, "text")
    assert [e["op"] for e in ev[1:]] == ["REPEAL_TEXT", "ANNUL"], ev
    assert ev[1]["old"] == "a felmondás előtt" and ev[1]["provenance"]["annulment_of_words"]["words"] == "a felmondás előtt"
    ev, _, _ = build(L, idx, "/nonexistent", {}, "section", "off", None)
    assert [e["op"] for e in ev[1:]] == ["ANNUL", "ANNUL"], ev
    # -- base fidelity with label recovery: provenance stays in the original view's bytes
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "i"))
        orig = "1. § Aszöveg helyébe a következő rendelkezés lép:\n„(4) Amunkáltató biztosítja.”\n"
        open(os.path.join(d, "i", "v.txt"), "w", encoding="utf-8", newline="").write(orig)
        cuts = [orig.index("Aszöveg") + 1, orig.index("Amunk") + 1]  # two glued articles

        def detect(vf, pdf):
            raw = open(vf, "rb").read()
            offs = [len(orig[:c].encode("utf-8")) for c in cuts]
            out = raw[:offs[0]] + b" " + raw[offs[0]:offs[1]] + b" " + raw[offs[1]:]
            return out, {"map": {"inserted_at": offs}}
        fid = {"pdf_dir": d, "views": {}, "ins": {}, "detect": detect}
        idx = {"TV/2012/1": {"date": "2012-01-06"}, "TV/2020/1": {"date": "2020-01-01", "file": "i/v.txt"}}
        L = {"first_order": [
            {"instrument": "TV/2020/1", "carrier": "1. §", "section": "1", "operation": "REENACT",
             "mt_unit": "§ 51 (4)", "scope": None, "new_text_head": "A munkáltató",
             "new_text_tail": "biztosítja.", "commences": "2020-02-01", "evidence": ""}]}
        ev, _, _ = build(L, idx, d, {}, "section", "view", None, "whole", fid)
        assert ev[1]["new"] == "(4) A munkáltató biztosítja.", ev[1]
        lr = ev[1]["provenance"]["label_recovered"]
        raw = open(os.path.join(d, "i", "v.txt"), "rb").read()
        assert raw[lr["byte_span"][0]:lr["byte_span"][1]] == b"(4)", lr
        assert lr["corrected_char_span"][0] == orig.index("(4)") + 1, lr  # one space inserted before it
        po = ev[1]["provenance"]["payload"]["span_original"]
        assert orig[po[0]:po[1]] == "(4) Amunkáltató biztosítja.", (po, orig[po[0]:po[1]])  # with its label
        ev, _, _ = build(L, idx, d, {}, "section", "view", None, "whole", None)
        assert ev[1]["certain"] is False and "payload" not in ev[1]["provenance"]  # glued: not found
    # -- typed conversion (A3 Phase 2.1 scope): a words annulment is ANNUL_TEXT, never ANNUL
    check_table()
    L = {"first_order": [
        {"instrument": "TV/2020/1", "carrier": "rendelkező rész", "section": None, "operation": "ANNUL",
         "mt_unit": "§ 65 (5)", "scope": "words", "old_text": "a felmondás előtt", "commences": "2020-02-01"},
        {"instrument": "TV/2020/1", "carrier": "rendelkező rész", "section": None, "operation": "ANNUL",
         "mt_unit": "§ 65 (6)", "scope": None, "old_text": None, "commences": "2020-02-01"},
        {"instrument": "TV/2020/1", "carrier": "rendelkező rész", "section": None, "operation": "REPEAL",
         "mt_unit": "§ 65 (7)", "scope": "words", "old_text": None, "commences": "2020-02-01"}]}
    idx = {"TV/2012/1": {"date": "2012-01-06"}, "TV/2020/1": {"date": "2020-01-01"}}
    ev, _, _ = build(L, idx, "/nonexistent", {}, "section", "off", None, "whole", None, "typed")
    assert [e["op"] for e in ev[1:]] == ["ANNUL_TEXT", "ANNUL", "UNKNOWN"], ev
    assert ev[3]["certain"] is False and ev[3]["blockers"][0]["code"] == "conversion_refused", ev[3]
    assert ev[1]["provenance"]["conversion"]["type"] == "ANNUL_TEXT"
    print("mt_ledger_records: self-test passed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--ledger")
    ap.add_argument("--index")
    ap.add_argument("--lexicon")
    ap.add_argument("--out")
    ap.add_argument("--manifest")
    ap.add_argument("--instruction", choices=("section", "carrier", "independent"), default="section",
                    help="atomic group: the carrier section (registered), the carrier unit (a post-hoc "
                         "variant) or the carrier units whose independence is established (correction 6)")
    ap.add_argument("--labels", choices=("off", "view"), default="off",
                    help="recover a unit label the ledger's head starts after from the view (correction 5)")
    ap.add_argument("--annul-words", choices=("whole", "text"), default="whole",
                    help="a Constitutional Court annulment of words: a whole-unit ANNUL (registered) or "
                         "REPEAL_TEXT of the annulled words (Phase 2.1)")
    ap.add_argument("--base", help="the base tree (cik-apply-base/1), for --instruction independent")
    ap.add_argument("--types", choices=("registered", "typed"), default="registered",
                    help="operation types: the ledger's operation as registered, or the typed "
                         "conversion table (A3 Phase 2.1)")
    ap.add_argument("--fidelity", metavar="WORDLEX",
                    help="correct each payload view's lost word spaces first (mt_base_fidelity.py); "
                         "off by default, the registered driver")
    ap.add_argument("--fidelity-log", help="the corrections and their evidence (with --fidelity)")
    ap.add_argument("--commencement", choices=("whole", "sections"), default="whole",
                    help="the act's commencement: one COMMENCE of the whole act (registered), or per section "
                         "as the gazette's commencement clauses say (A3 Phase 2.2, tools/mt_commencement.py; "
                         "the candidates are this run's events on 298. §, the regime is read from the views)")
    ap.add_argument("--pdf-dir", default=os.path.expanduser("~/artalis.io/data/citation-kane/mk/pdf"))
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    if not (a.ledger and a.index and a.lexicon and a.out and a.manifest):
        ap.error("--ledger, --index, --lexicon, --out and --manifest are required")
    if a.instruction == "independent" and not a.base:
        ap.error("--instruction independent needs --base")
    if a.types == "typed" and a.annul_words == "text":
        ap.error("--annul-words text and --types typed are two mappings of one annulment; use one")
    check_table()
    if a.fidelity and not a.fidelity_log:
        ap.error("--fidelity needs --fidelity-log")
    fid = None
    if a.fidelity:
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import mt_base_fidelity as mbf
        wl, fr = mbf.load_lex(a.fidelity), mbf.load_lex(a.lexicon)
        fid = {"pdf_dir": a.pdf_dir, "views": {}, "ins": {},
               "detect": lambda vf, pdf: mbf.run_detect(vf, pdf, a.fidelity, a.lexicon, wl, fr)}
    L = json.load(open(a.ledger))
    lex = lexicon(a.lexicon)
    idx = {}
    for line in open(a.index, encoding="utf-8"):
        x = json.loads(line)
        idx[x["key"]] = x
    cont = containers(json.load(open(a.base))["units"]) if a.base else None
    events, annotations, extra = build(L, idx, os.path.dirname(a.index), lex, a.instruction, a.labels, cont,
                                       a.annul_words, fid, a.types)
    regime = None
    if a.commencement == "sections":
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import mt_commencement
        cands = []
        for e in events[1:]:
            ts = [t if isinstance(t, str) else t["from"] for t in (e.get("targets") or [e.get("target")]) if t]
            if any(re.match(r"^§ 298(\s|$)", t) for t in ts):
                cands.append({"id": e["id"], "instrument": e["instrument"], "pre": e["pre_commencement"],
                              "targets": ts, "new": e.get("new"), "promulgated": e.get("promulgated")})
        regime = mt_commencement.read(a.index, cands)
        events = mt_commencement.events(regime, idx["TV/2012/1"]["date"]) + events[1:]
    with open(a.out, "w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
    inputs = (("ledger", a.ledger), ("index", a.index), ("lexicon", a.lexicon)) + \
        ((("base", a.base),) if a.base else ())
    man = {"version": "cik-a3-mt-ledger-events/1", "instruction": a.instruction,
           "inputs": {k: {"path": os.path.realpath(p), "sha256": sha(p)} for k, p in inputs},
           "annotations": annotations,
           **({"types": "typed", "conversion": {"|".join(map(str, k)): v for k, v in CONVERSION.items()}}
              if a.types == "typed" else {}),
           "output": {"path": os.path.realpath(a.out), "sha256": sha(a.out), "events": len(events),
                      "certain": sum(e["certain"] for e in events),
                      "uncertain": sum(not e["certain"] for e in events)}}
    if a.labels != "off":
        man["labels"] = a.labels
    if regime is not None:
        man["commencement"] = {"mode": "sections", "status": regime["status"], "regime": regime.get("regime"),
                               "reason": regime.get("reason"), "evidence": regime["evidence"]}
    man.update(extra)
    if fid is not None:
        log = {"version": "cik-a3-base-fidelity/1/mode-c",
               "views": {vf: {k: e[k] for k in ("inputs", "alignment", "output", "map", "corrections", "unconfirmed")}
                         for vf, e in sorted(fid["views"].items())}}
        with open(a.fidelity_log, "w", encoding="utf-8") as f:
            json.dump(log, f, ensure_ascii=False, indent=1)
        man["fidelity"] = {"wordlex": {"path": os.path.realpath(a.fidelity), "sha256": sha(a.fidelity)},
                           "log": {"path": os.path.realpath(a.fidelity_log), "sha256": sha(a.fidelity_log)},
                           "views": {vf: {"sha256": e["inputs"]["view"]["sha256"],
                                          "corrected_sha256": e["output"]["sha256"],
                                          "corrections": len(e["corrections"]),
                                          "unconfirmed": len(e["unconfirmed"])}
                                     for vf, e in sorted(fid["views"].items())}}
    json.dump(man, open(a.manifest, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(man["output"]))


if __name__ == "__main__":
    main()
