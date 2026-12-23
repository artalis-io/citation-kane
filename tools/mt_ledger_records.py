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

`--instruction provision` (correction 8, A3 Phase 2.3, docs/a3/mt-p23-cgran.md) is correction 6
with each carrier provision located in the instrument's view (`view_layout`, `carrier_extent`):
its section label "N. §" and paragraph label "(k)" at a line start outside every quotation, the
paragraphs of the section numbered 1, 2, … with no words before the first, the quotation depth
back at zero where each extent ends (an open quotation, a printing error, leaves its section
unlocated; the next section is recognised by its number N = M + 1). A located extent is
corroborated when the ledger's recorded carrier line (where.issue_line) occurs in the view only
inside it. Two changes to the criteria:
- C3 also holds when both carriers are located, corroborated and disjoint, every located payload
  span lies inside its own carrier, and a carrier whose operations need words holds a quotation:
  a carrier's quoted payload is part of the carrier, so separate carriers share none even when a
  payload's head was not found (correction 6 joined such a carrier to every other one);
- C6 no cross-reference: both carriers located and corroborated, and neither carrier's own words
  (outside quotations and the amended act's bracketed context words) refer to a provision other
  than the amended act's unit it names ("e §", or a "bekezdés", "pont", "alpont", "mondat" with
  no section designation in its clause, not the definite "a bekezdés" taking up the unit just
  named, nor a new unit introduced by "következő").
Points of one paragraph stay one instruction (C5); every operation of one carrier stays in it.

`--instruction parts` (correction 9, A3 Phase 2.3, docs/a3/mt-p23-grp.md) is correction 8 with the
independence of two carrier provisions demonstrated from the instrument's text structure, so that
uncertainty in one part does not spread to an independent part. Every criterion of correction 8
stays (C2, C3, C5, C6 unchanged); C1 and C4 are refined and three criteria are added. Two parts are
split only when every criterion holds with positive evidence; otherwise they stay one atomic group.
- C1 disjoint effects, by footprint: a title change (REPLACE_TITLE) writes its unit's title only,
  so it is related to the other part's target only when that target is the same unit or contains
  it; every other operation writes its target's subtree (correction 6's relation). A title
  change and an operation strictly inside its unit are therefore disjoint (C8 decides whether
  the inner operation may change the unit's structure);
- C4 commencement established and independent: C4, and neither part's recorded commencement
  names the other part's carrier provision;
- C7 no ordering interaction under the within-instruction order model (`iorder`): no unit one
  part's operation touches (its target, an insertion's parent and anchor, a range's members) lies
  in the subtree of a target of the other part, except a title change and an operation strictly
  inside its unit (the engine's `title_apart`, which commute);
- C8 no renumbering or structural dependency: where C1's title footprint separated two operations,
  the inner one changes no structure (not an insertion, repeal, annulment, range, unconverted
  operation, or re-enactment at section level or above, any of which may change the unit's
  members); and neither carrier's own words renumber or re-designate units ("számozás",
  "átszámoz", "jelölés");
- C9 own complete formula: each carrier's own words (outside quotations and bracketed context
  words) name the amended act ("2012. évi I. törvény", or the abbreviation the instrument defines
  for it with "(a továbbiakban: …)") and a finite operative predicate ("lép", "egészül
  ki", "hatályát veszti", …; "helyébe" alone is not one). A part that needs introductory or closing words it does not
  hold shares them with another part and is not independent.
The manifest records each criterion's evidence for every pair, and which pairs C1's footprint
separated (`title_footprint`).

`--instruction points` (correction 10, A3 Phase 2.3, docs/a3/mt-p23-isol.md) is correction 9 with
the points of one paragraph (or of a section without paragraphs) judged by the same independence,
with their shared opening and closing words distributed to each point, instead of always joined
(C5). Modes A and B apply the same criterion to their records (tools/mt_p23_isol.py regroup).
- C5 holds for two point carriers of one formula unit when both points are located in the view
  (at quotation depth zero, labelled a, b, c, ...), they are different points (two subpoints of one
  point share that point's words: joined), and each point, with the unit's words before its first
  point and after the last quotation of its last point distributed to it, is a complete formula:
  it names the amended act and holds a finite predicate (as C9), its own words designate its
  target ("N. §", a chapter, subtitle or part), and, when its operations need words, its own
  words hold the quotation (a payload in the shared words is shared: joined).
- C9 for a point carrier is that distributed formula.
Every other criterion is correction 9's; a point that fails any of them stays with its siblings.
**The hold (parts and points):** a located, corroborated carrier whose own formula (a point's with
the shared words distributed) lacks the amended act or a finite predicate is held: every event of it
is uncertain with the blocker `formula_incomplete`. C9 no longer joins it to its siblings for that
reason (it joins only for an unlocated carrier): a part that cannot be applied from its own words is
held, never absorbed into its section.

`--payload-carrier` (A3 Phase 2.3): a payload head that the rules above leave ambiguous is resolved
only when exactly one occurrence, with its tail, lies inside the carrier provision's located and
corroborated extent (a point's own extent for a point carrier); a single occurrence outside the
extent is refused (`payload_carrier`). Recorded in the event's provenance (`carrier_position`).

`--primary STREAM=EVENTS` (A3 Phase 2.3, docs/a3/mt-p23-l128.md; repeatable, off by default): the
consistency check of tools/mt_ledger_primary.py against the primary evidence, modes A's and B's
pre-engine events. Every payload event the primary evidence contradicts is refused: it becomes
uncertain with the blocker `payload_contradicted`, naming the ledger entry and the counterpart.
The manifest records the inputs, the summary and every refusal (`primary_check`); missing or
malformed primary evidence stops the driver.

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
      [--labels view] [--instruction section|carrier|independent|provision|parts|points
       --base BASE.json]
      [--payload-carrier]
      [--fidelity WORDLEX --fidelity-log LOG.json [--pdf-dir DIR]] [--types registered|typed]
      [--primary STREAM=EVENTS ...]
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


def find_payload(view, head, tail, lex, evidence=None, sec=None, label=None, extent=None):
    """Locate head..tail in the view, comparing with whitespace normalised. Returns (text, evidence).
    With `label` (an engine address), a missing label of that unit is recovered from the view
    (correction 5); the evidence then has "label". With `extent` (the carrier provision's located
    extent, --payload-carrier), a head the rules above leave ambiguous is resolved only when
    exactly one occurrence, with its tail, lies inside the extent; a single occurrence outside it
    is refused (`payload_carrier`)."""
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
    by_carrier = None
    if extent is not None:
        allh = [m.start() for m in re.finditer(re.escape(h), f)]

        def inside(x):
            y = f.find(t, x)
            return extent[0] <= pos[x] and y >= 0 and pos[y + len(t) - 1] < extent[1]
        ins = [x for x in allh if inside(x)]
        by_carrier = {"extent": list(extent), "occurrences": len(allh), "inside": len(ins),
                      "rule_hits": len(hits)}
        if len(hits) == 1 and not inside(hits[0]):
            return None, {"code": "payload_carrier", "evidence": dict(by_carrier, head=head,
                                                                      note="the only occurrence lies outside the carrier")}
        if len(hits) != 1 and len(ins) == 1:
            hits = ins
            by_carrier["resolved"] = True
    if len(hits) != 1:
        ev = {"head": head, "occurrences": len(hits), "instruction": instruction_words(evidence)}
        if by_carrier is not None:
            ev["carrier"] = by_carrier
        return None, {"code": "payload_head", "evidence": ev}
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
    out = dict({"span": [vs, ve]}, **({"label": lab} if lab else {}))
    if by_carrier and by_carrier.get("resolved"):
        out["carrier_position"] = by_carrier
    return text, out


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


def candidate(carrier, entries, cont, cx=None, parts=False):
    """One candidate unit's evidence. entries: dicts with ledger, entry (the ledger object),
    events (ids, certain, blockers codes, effective), spans ([file, start, end]). cx (correction
    8): the carrier provisions' located extents by ledger id. parts (correction 9): each entry's
    operation, targets, ranges and commencement as well."""
    c = {"carrier": carrier, "instruction_unit": carrier_unit(carrier), "ledger": [], "targets": [],
         "unresolved": [], "ranges": [], "spans": [], "payload_blockers": [], "dates": [],
         "time_unresolved": [], "uncertain": []}
    if cx is not None:
        exs = [cx.get(x["ledger"]) or {"error": "no extent"} for x in entries]
        spans = {tuple(e["span"]) if "span" in e else None for e in exs}
        c["extent"] = exs[0] if len(spans) == 1 else {"error": "entries of one carrier located apart"}
        c["needs_quotation"] = any(
            x["entry"].get("new_text_head") or x["entry"].get("operation") in ("REENACT", "INSERT", "REPLACE_TITLE")
            for x in entries)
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
    if parts:
        c["operations"] = [{"ledger": x["ledger"], "op": x["entry"].get("operation"),
                            "targets": effect_targets(x["entry"]),
                            "ranges": [list(r) for r in entry_ranges(x["entry"], effect_targets(x["entry"]))],
                            "commences": x["entry"].get("commences")} for x in entries]
    return c


def related(a, b, cont):
    """Same unit, or one contains the other (both resolved)."""
    ca, cb = chain(a, cont), chain(b, cont)
    return ca is not None and cb is not None and (canon(a) in cb or canon(b) in ca)


def located(X):
    e = X.get("extent") or {}
    return "span" in e and e.get("corroborated") is True


def structural_payload(A, B):
    """Correction 8's C3: the payload of each carrier lies inside its own located extent, so two
    carriers whose extents are disjoint share none, whether or not a payload's head was found:
    both extents located and corroborated, disjoint in one view, every located payload span inside
    its own carrier's extent, and a carrier whose operations need words holds a quotation."""
    if not (located(A) and located(B)):
        return False, "extent not located"
    ea, eb = A["extent"], B["extent"]
    if ea["view"] != eb["view"]:
        return False, "extents in different views"
    if not (ea["span"][1] <= eb["span"][0] or eb["span"][1] <= ea["span"][0]):
        return False, "extents overlap"
    for X in (A, B):
        ex = X["extent"]
        for sp in X["spans"]:
            f, a, b = sp["span"]
            if f != ex["view"] or a < ex["span"][0] or b > ex["span"][1]:
                return False, f"payload span outside its carrier ({X['carrier']})"
        if X.get("needs_quotation") and not ex.get("quotations"):
            return False, f"no quotation in the carrier ({X['carrier']})"
    return True, "disjoint carrier extents"


def pair_criteria(A, B, cont, provision=False, parts=False, points=False):
    """The five criteria for keeping candidates A and B in separate groups (six with
    --instruction provision: C3 may hold structurally, and C6; nine with --instruction parts:
    C1 by footprint, C4 with its dependency, C7, C8, C9). Each: holds, evidence."""
    out = {}
    if parts:
        rel, apart = footprint_related(A, B, cont)
        out["C1_disjoint_effects"] = {"holds": not rel, "evidence": {"related_targets": rel,
                                                                     "title_footprint": apart,
                                                                     "ledger_order": None}}
    else:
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
    if provision and not out["C3_no_shared_payload"]["holds"] and not so:
        ok, why = structural_payload(A, B)
        out["C3_no_shared_payload"]["evidence"]["structural"] = why
        out["C3_no_shared_payload"]["holds"] = ok
    tu = A["time_unresolved"] + B["time_unresolved"]
    out["C4_commencement_established"] = {"holds": not tu, "evidence": {"time_unresolved": tu}}
    ia, ib = A["instruction_unit"], B["instruction_unit"]
    out["C5_complete_instructions"] = {"holds": ia is not None and ib is not None and ia != ib,
                                       "evidence": {"instruction_units": [ia, ib]}}
    if points and ia is not None and ia == ib:
        ok, why = distributed_points(A, B)
        out["C5_complete_instructions"] = {"holds": ok, "evidence": {"instruction_units": [ia, ib],
                                                                    "points": why}}
    if provision:
        refs = {X["carrier"]: (X.get("extent") or {}).get("cross_references") for X in (A, B)}
        out["C6_no_cross_reference"] = {
            "holds": located(A) and located(B) and not any(refs.values()),
            "evidence": {"located": [located(A), located(B)], "cross_references": refs}}
    if parts:
        dep = commencement_dependency(A, B)
        out["C4_commencement_established"]["holds"] = not tu and not dep
        out["C4_commencement_established"]["evidence"]["names_the_other"] = dep
        inter = order_interaction(A, B, cont)
        out["C7_no_order_interaction"] = {"holds": not inter, "evidence": {"interacting": inter}}
        st = structural_dependency(A, B, cont)
        out["C8_no_structural_dependency"] = {"holds": not st, "evidence": {"structural": st}}
        fa, fb = (formula_of(X, points) for X in (A, B))
        own = [f is not None for f in (fa, fb)]  # an incomplete formula holds its part (hold_incomplete)
        out["C9_own_formula"] = {"holds": located(A) and located(B) and all(own),
                                 "evidence": {"formula": {A["carrier"]: fa, B["carrier"]: fb}}}
    return out


# ---- correction 9 (A3 Phase 2.3, grp): independence from the instrument's text structure ------

TEXT_OPS = ("REPLACE_TEXT", "REPEAL_TEXT", "ANNUL_TEXT", "REPLACE_TITLE")
SECTION_OR_ABOVE = re.compile(r"^(?:§ \d+(?:/[A-Z])?|(?:alcím|fejezet|rész):[0-9IVXLC]+(?:/[A-Z])?)$")


def strictly_inside(t, x, cont):
    """t lies strictly inside unit x (both resolved; x contains t, t is not x)."""
    ct = chain(t, cont)
    return ct is not None and chain(x, cont) is not None and canon(x) in ct and canon(t) != canon(x)


def footprint_related(A, B, cont):
    """C1 by footprint: (related target pairs, pairs a title footprint separated). A title change
    writes its unit's title only: it is related to the same unit and to the units containing it,
    never to a unit strictly inside it."""
    rel, apart = [], []
    for X, Y, flip in ((A, B, False), (B, A, True)):
        for ox in X["operations"]:
            for oy in Y["operations"]:
                if flip and not (ox["op"] == "REPLACE_TITLE" or oy["op"] == "REPLACE_TITLE"):
                    continue  # plain pairs once
                for a in ox["targets"]:
                    for b in oy["targets"]:
                        if not related(a, b, cont):
                            continue
                        pr = [b, a] if flip else [a, b]
                        if ox["op"] == "REPLACE_TITLE" and strictly_inside(b, a, cont):
                            apart.append({"title": a, "inside": b, "title_ledger": ox["ledger"],
                                          "inside_ledger": oy["ledger"], "inside_op": oy["op"]})
                        elif oy["op"] == "REPLACE_TITLE" and strictly_inside(a, b, cont):
                            continue  # recorded from the other side
                        elif pr not in rel:
                            rel.append(pr)
    return rel, apart


def structural_op(o):
    """An operation that may change the structure (members, labels) of a unit containing its
    target: anything but a text operation or a re-enactment below section level."""
    if o["ranges"] or len(o["targets"]) != 1:
        return True
    if o["op"] in TEXT_OPS:
        return False
    return not (o["op"] == "REENACT" and not SECTION_OR_ABOVE.match(canon(o["targets"][0])))


RENUMBER = re.compile(r"\b(?:át)?számozás\w*|\bátszámoz\w*|\b(?:meg)?jelölés\w*", re.I)


def structural_dependency(A, B, cont):
    """C8: the inner operation of a pair C1's title footprint separated is structural, or a
    carrier's own words renumber or re-designate units."""
    out = []
    _, apart = footprint_related(A, B, cont)
    ops = {o["ledger"]: o for X in (A, B) for o in X["operations"]}
    for p in apart:
        if structural_op(ops[p["inside_ledger"]]):
            out.append({"title_and_structural": p})
    for X in (A, B):
        w = (X.get("extent") or {}).get("renumbering") or []
        if w:
            out.append({"renumbering_words": {X["carrier"]: w}})
    return out


def addr_parent(t):
    """The engine's parent of an address below section level (a section's parent is the root)."""
    t = canon(t)
    if not t.startswith("§"):
        return None
    parts = t.split(" ")
    return " ".join(parts[:-1]) if len(parts) > 2 else None


def engine_title_apart(x, y):
    """The engine's `title_apart` (src/apply/apply.c; the model's `titleApart`) on two ledger
    operations: x is a title change of one unit (no range), and every address of y lies strictly
    inside it (a container: any section-level address; a section or below: an address it
    prefixes). The two commute: the title change alters the title only."""
    if x["op"] != "REPLACE_TITLE" or len(x["targets"]) != 1 or x["ranges"]:
        return False
    t = canon(x["targets"][0])
    if t.startswith("§"):
        return all(canon(a).startswith(t + " ") for a in y["targets"])
    return all(canon(a).startswith("§") for a in y["targets"])


def order_interaction(A, B, cont):
    """C7: the iorder model's interaction (`iInt`) between an operation of A and one of B: a unit
    one touches (its target, an insertion's parent, a range's members; an unresolved address is
    assumed to) lies in the subtree of a target of the other, and the pair is not a title change
    with an operation strictly inside it (`engine_title_apart`)."""
    out = []

    def touches(o):
        ts = list(o["targets"])
        if o["op"] == "INSERT":
            ts += [p for p in (addr_parent(t) for t in o["targets"]) if p]
        return ts

    def under(u, t):
        cu, ct = chain(u, cont), chain(t, cont)
        return cu is None or ct is None or canon(t) in cu
    for oa in A["operations"]:
        for ob in B["operations"]:
            hit = None
            for x, y in ((oa, ob), (ob, oa)):
                for u in touches(x):
                    for t in y["targets"]:
                        if under(u, t):
                            hit = hit or [u, t]
                for r in x["ranges"]:
                    for t in y["targets"]:
                        if in_range(canon(t), tuple(r)):
                            hit = hit or [f"range {r}", t]
            if hit and not (engine_title_apart(oa, ob) or engine_title_apart(ob, oa)):
                out.append({"operations": [oa["ledger"], ob["ledger"]], "units": hit})
    return out


def commencement_dependency(A, B):
    """C4's dependency: a part's recorded commencement names the other part's carrier provision."""
    out = []
    for X, Y in ((A, B), (B, A)):
        m = re.match(r"^§ (\d+(?:/[A-Z])?)(?: \((\d+[a-z]?)\))?$", Y.get("instruction_unit") or "")
        if not m:
            continue
        sec, par = m.group(1), m.group(2)
        pats = [rf"\b{re.escape(sec)}\. ?§" + (rf" ?\({re.escape(par)}\)" if par else r"(?! ?\()"),
                rf"§ ?{re.escape(sec)}" + (rf" ?\({re.escape(par)}\)" if par else r"(?! ?\()")]
        for o in X["operations"]:
            c = o.get("commences") or ""
            if any(re.search(p, c) for p in pats):
                out.append({"ledger": o["ledger"], "commences": c, "names": Y["carrier"]})
    return out


# The finite predicate that closes an amendment formula ("helyébe" alone does not: "… szövegrész
# helyébe a „y”," still needs its closing "szöveg lép").
PREDICATE = re.compile(r"\b(?:lép|lépnek|egészül ki|egészülnek ki|hatályát veszti|hatályukat vesztik|"
                       r"veszti hatályát|vesztik hatályukat|módosul|módosulnak|kerül|kerülnek|"
                       r"megsemmisít\w*)\b", re.I)


AMENDED_ACT = r"2012\.\s*évi\s+I\.\s*törvény\w*"   # the ledger's amended act (the Mt.), any case form
DEFINES = re.compile(AMENDED_ACT + r"\s*\(a\s+továbbiakban:\s*([^()]{1,40})\)")


def act_abbreviations(view):
    """The abbreviations the instrument defines for the amended act ("… 2012. évi I. törvény
    (a továbbiakban: Mt.)")."""
    return sorted({norm(m.group(1)) for m in DEFINES.finditer(view)})


def own_formula(words, abbrevs):
    """C9: the carrier's own words name the amended act and hold a finite operative predicate
    (before or after it: "Hatályát veszti az Mt. …"). abbrevs: the abbreviations the instrument
    defines for it (act_abbreviations)."""
    acts = [m.start() for m in re.finditer(AMENDED_ACT, words)]
    for ab in abbrevs:
        acts += [m.start() for m in re.finditer(r"(?<![\w.])" + re.escape(ab) + r"(?![\w])", words)]
    act = min(acts) if acts else None
    preds = list(PREDICATE.finditer(words))
    return {"act": act is not None, "predicate": bool(preds),
            "act_at": act, "predicate_words": preds[-1].group(0) if preds else None}


# ---- correction 10 (A3 Phase 2.3, isol): points with their shared words distributed --------------

DESIGNATION = re.compile(r"\d+(?:/[A-Z])?\.\s*§|\b[IVXLC]+\.\s*[Ff]ejezet|\d+(?:/[A-Z])?\.\s*alcím|"
                         r"\b[A-ZÁÉÍÓÖŐÚÜŰ]\w+\s+[Rr]ész\w*")
SUBPOINT = re.compile(r"^\s*([a-z]{2})\)")
POINT_OR_SUB = re.compile(r"(?m)^([a-z]{1,2})\)(?![ \t]*(?:pont|alpont))")
NUMBERED_POINT = re.compile(r"(?m)^(\d{1,2})\.(?=[ \t])(?![ \t]*§)")


def unit_points(view, dep, span, numbered=False):
    """The points of a formula unit at quotation depth zero, with their subpoints: {label: [start,
    end]} when the single letters run a, b, c, ... (numbered: 1., 2., 3., ...) and every two-letter
    label continues the point before it (ca), cb) inside c)); None otherwise."""
    if numbered:
        labs = [(m.group(1), m.start()) for m in NUMBERED_POINT.finditer(view, span[0], span[1]) if dep[m.start()] == 0]
        if not labs or [x for x, _ in labs] != [str(k + 1) for k in range(len(labs))]:
            return None
        return {lab: [at, labs[k + 1][1] if k + 1 < len(labs) else span[1]] for k, (lab, at) in enumerate(labs)}
    labs = [(m.group(1), m.start()) for m in POINT_OR_SUB.finditer(view, span[0], span[1]) if dep[m.start()] == 0]
    pts, cur = [], None
    for lab, at in labs:
        if len(lab) == 1:
            if lab != chr(ord("a") + len(pts)):
                return None
            pts.append((lab, at))
            cur = lab
        elif cur is None or lab[0] != cur:
            return None
    if not pts:
        return None
    return {lab: [at, pts[k + 1][1] if k + 1 < len(pts) else span[1]] for k, (lab, at) in enumerate(pts)}


def point_formula(view, dep, layout, carrier, abbrevs):
    """A point carrier's formula with its formula unit's shared words distributed to it: the unit's
    words before its first point and after the last quotation of its last point, with the point's
    own words. None when the carrier names no point; {"error"} when the point is not located."""
    c = norm(carrier)
    m = CARRIER.match(c)
    num = re.match(r"\s*(\d{1,2})\.(?!\s*§)", c[m.end():]) if m and m.group(4) is None else None
    if not m or (m.group(4) is None and num is None):
        return None
    lab = m.group(4) or num.group(1)
    sub = SUBPOINT.match(c[m.end():]) if num is None else None
    ux = carrier_extent(layout, carrier)
    if "span" not in ux:
        return {"error": ux.get("error")}
    up = unit_points(view, dep, ux["span"], numbered=num is not None)
    if up is None or lab not in up:
        return {"error": "point not found"}
    ex = {"unit": ux["unit"] + (f" {lab})" if num is None else f" {lab}."), "span": up[lab]}
    pts = sorted(up.values())
    first, last = pts[0], pts[-1]
    close = [i for i in range(last[0], last[1]) if view[i] == CLOSE_Q and dep[i] == 1]
    intro = own_words(view, dep, [ux["span"][0], first[0]])
    tail = own_words(view, dep, [close[-1] + 1, last[1]]) if close else ""
    mine = own_words(view, dep, ex["span"])
    body = re.sub(r"^(?:[a-z]{1,2}\)|\d{1,2}\.)\s*", "", mine)
    return {"unit": ex["unit"], "point": lab + (")" + sub.group(1) if sub else ""),
            "span": ex["span"], "own_words": mine[:200], "intro": intro[:160], "tail": tail[:80],
            "formula": own_formula(intro + " " + mine + " " + tail, abbrevs),
            "designates": DESIGNATION.search(body) is not None,
            "quotations": quotes_in(view, dep, ex["span"])}


def distributed_points(A, B):
    """C5 for two point carriers of one formula unit (correction 10): (holds, evidence)."""
    pa, pb = ((X.get("extent") or {}).get("point") for X in (A, B))
    if not (located(A) and located(B)):
        return False, "carrier not located"
    if not pa or not pb or "error" in pa or "error" in pb:
        return False, {"not a located point": [X["carrier"] for X, p in ((A, pa), (B, pb))
                                               if not p or "error" in p]}
    if pa["point"].split(")")[0] == pb["point"].split(")")[0]:
        return False, {"one point": [pa["point"], pb["point"]]}
    bad = {}
    for X, p in ((A, pa), (B, pb)):
        why = [k for k, ok in (("no own designation", p["designates"]),
                               ("payload in shared words", p["quotations"] or not X.get("needs_quotation")))
               if not ok]
        if why:
            bad[X["carrier"]] = why
    if bad:
        return False, bad
    return True, {"points": [pa["point"], pb["point"]], "distributed": {"intro": pa["intro"], "tail": pa["tail"]}}


def incomplete_formula(X, points):
    """The hold (A3 Phase 2.3, isol): a located and corroborated carrier whose own formula (a point's
    with the shared words distributed) lacks the amended act or a finite predicate cannot be applied
    from its own words. Returns the evidence, or None (complete, or not evaluated: an unlocated
    carrier is judged by C6 and C9 as before)."""
    if not located(X):
        return None
    f = formula_of(X, points)
    if f is None:
        return None
    miss = [k for k in ("act", "predicate") if not f.get(k)]
    return {"carrier": X["carrier"], "missing": miss, "formula": f} if miss else None


def hold_incomplete(events, cands, points):
    """Holds every event of a carrier whose formula is incomplete (fail closed): uncertain, with the
    typed blocker `formula_incomplete`. It is not joined to its siblings for that (C9 no longer
    refuses on it): a part that cannot be applied is held, not absorbed. Returns the held carriers."""
    held = []
    for X in cands:
        ev = incomplete_formula(X, points)
        if ev is None:
            continue
        ids = set(X["ledger"])
        for e in events:
            if (e.get("provenance") or {}).get("ledger") in ids or e.get("id") in ids:
                e["certain"] = False
                if not any(b.get("code") == "formula_incomplete" for b in e.get("blockers") or []):
                    e.setdefault("blockers", []).append({"code": "formula_incomplete", "evidence": ev})
        held.append(ev)
    return held


def formula_of(X, points):
    """C9's formula: a point carrier's distributed formula under correction 10, else the carrier's."""
    ex = X.get("extent") or {}
    p = ex.get("point")
    if points and p and "error" not in p:
        return p["formula"]
    return ex.get("formula")


def group_independent(cands, cont, provision=False, parts=False, points=False):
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
            cr = pair_criteria(cands[i], cands[j], cont, provision, parts, points)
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


# ---- correction 8 (A3 Phase 2.3, cgran): carrier provisions located in the instrument's view ----
#
# A carrier provision (a paragraph of the amending section, or the section itself when it has no
# paragraphs) is located in the instrument's view by its structure alone: its section's label
# "N. §" and its paragraph label "(k)" at a line start outside every quotation („ … ”), the
# paragraph labels of the section running 1, 2, … with no label twice, no words between the
# section label and its first paragraph (no opening formula shared by the paragraphs), and the
# quotation depth back at zero where the extent ends. Its extent runs to the next paragraph or
# section label. Everything an extent establishes is recorded; anything else leaves it unknown.

SECTION_LABEL = re.compile(r"(?m)^(\d+)(/[A-Z])?\. §")
# A label at a line start followed by a lower-case word is a wrapped reference ("(3) bekezdéssel"),
# never a label (a paragraph or point opens with its own words); a wrong exclusion or inclusion
# breaks the consecutive sequence the layout requires, so it leaves the section unlocated.
LOWER = "a-záéíóöőúüű"
PARA_LABEL = re.compile(r"(?m)^\((\d+[a-z]?)\)(?![ \t]*[" + LOWER + r"])")
POINT_LABEL = re.compile(r"(?m)^([a-z]{1,2})\)(?![ \t]*(?:pont|alpont))")


def consecutive(labs):
    """Paragraph labels 1, 2, 3, … (an inserted "3a" may follow 3; a run of letters continues)."""
    if not labs or labs[0] != "1":
        return False
    for x, y in zip(labs, labs[1:]):
        (a, sa), (b, sb) = lkey(x), lkey(y)
        if not ((b == a + 1 and sb == "") or (b == a and sb and (sa == "" and sb == "a" or
                                                              sa and ord(sb) == ord(sa) + 1))):
            return False
    return True
OPEN_Q, CLOSE_Q = "„", "”"


def view_layout(view):
    """Sections, paragraphs and points at quotation depth zero. The depth is counted from each
    accepted section label: a label "N. §" at a line start is a section label when the depth
    counted since the previous section label is zero, or, when it is not (a quotation left open,
    a printing error), when N continues the previous label's number (N = M + 1) - the previous
    section is then unlocated. Returns {"sections": {label: {"span", "paragraphs", "points",
    "error"}}, "duplicates", "depth"} (depth: bytearray, the depth before each character)."""
    cands = {m.start(): m for m in SECTION_LABEL.finditer(view)}
    dep = bytearray(len(view) + 1)
    d, prev, starts, broken = 0, None, [], set()
    for i, ch in enumerate(view):
        m = cands.get(i)
        if m is not None:
            lab = m.group(1) + (m.group(2) or "")
            if d == 0:
                starts.append((lab, i, m.end()))
                prev = lab
            elif prev is not None and m.group(2) is None and re.fullmatch(r"\d+", prev) \
                    and int(m.group(1)) == int(prev) + 1:
                broken.add(prev)
                starts.append((lab, i, m.end()))
                prev, d = lab, 0
        dep[i] = min(d, 255)
        if ch == OPEN_Q:
            d += 1
        elif ch == CLOSE_Q and d > 0:
            d -= 1
    dep[len(view)] = min(d, 255)
    secs, dup = {}, []
    for k, (lab, s0, s1) in enumerate(starts):
        end = starts[k + 1][1] if k + 1 < len(starts) else len(view)
        if lab in secs:
            dup.append(lab)
            secs[lab]["error"] = "section label twice"
            continue
        x = {"span": [s0, end], "paragraphs": None, "points": None,
             "error": "quotation open at the end of an extent" if lab in broken else None}
        body = view[s1:end]
        paras = []
        m1 = re.match(r"[ \t]*\((\d+[a-z]?)\)", body)
        if m1:
            paras.append((m1.group(1), s1 + m1.start(1) - 1))
        for m in PARA_LABEL.finditer(view, s1, end):
            if dep[m.start()] == 0:
                paras.append((m.group(1), m.start()))
        if paras:
            labs = [p[0] for p in paras]
            if not m1:
                x["error"] = x["error"] or "words before the first paragraph"
            elif not consecutive(labs):
                x["error"] = x["error"] or "paragraph labels out of sequence"
            else:
                x["paragraphs"] = {}
                for i, (q, ps) in enumerate(paras):
                    pe = paras[i + 1][1] if i + 1 < len(paras) else end
                    x["paragraphs"][q] = [ps, pe]
        units = list((x["paragraphs"] or {"": x["span"]}).items())
        x["points"] = {}
        for q, (ps, pe) in units:
            pts = [(m.group(1), m.start()) for m in POINT_LABEL.finditer(view, ps, pe) if dep[m.start()] == 0]
            seq = [p[0] for p in pts]
            if pts and seq == [chr(ord("a") + i) for i in range(len(seq))]:
                for i, (pl, pps) in enumerate(pts):
                    x["points"][(q, pl)] = [pps, pts[i + 1][1] if i + 1 < len(pts) else pe]
        if x["error"] is None:
            for sp in ([x["span"]] + list((x["paragraphs"] or {}).values())):
                if dep[sp[1]] != 0:
                    x["error"] = "quotation open at the end of an extent"
                    break
        secs[lab] = x
    return {"sections": secs, "duplicates": dup, "depth": dep}


CARRIER = re.compile(r"^(?:§\s*(\d+(?:/[A-Z])?)|(\d+(?:/[A-Z])?)\.\s*§)(?:\s*\((\d+[a-z]?)\))?(?:\s*([a-z]{1,2})\))?")


def carrier_extent(layout, carrier, point=False):
    """The carrier provision's extent: {"unit", "span", "level"} or {"unit", "error"}. With
    point, a carrier naming a point is located at the point (payload location only; atomicity
    stays at the paragraph, criterion C5)."""
    unit = carrier_unit(carrier)
    if unit is None:
        return {"unit": None, "error": "carrier not parseable"}
    m = CARRIER.match(norm(carrier))
    seclab, para, pt = m.group(1) or m.group(2), m.group(3), m.group(4)
    sec = layout["sections"].get(seclab)
    if sec is None:
        return {"unit": unit, "error": "section not found at quotation depth zero"}
    if sec["error"]:
        return {"unit": unit, "error": sec["error"]}
    if para is not None and sec["paragraphs"] is None:
        return {"unit": unit, "error": "the section has no paragraphs"}
    if para is not None and para not in sec["paragraphs"]:
        return {"unit": unit, "error": "paragraph not found"}
    if point and pt is not None:
        sp = sec["points"].get((para or "", pt))
        if sp is None:
            return {"unit": unit, "error": "point not found"}
        return {"unit": unit + f" {pt})", "span": list(sp), "level": "point"}
    if para is None:
        return {"unit": unit, "span": list(sec["span"]), "level": "section"}
    return {"unit": unit, "span": list(sec["paragraphs"][para]), "level": "paragraph"}


XREF_WORD = re.compile(r"\b(bekezdés\w*|pont\w*|alpont\w*|mondat\w*)|\be (?=§|bekezdés|pont)")


def own_words(view, dep, span):
    """The carrier's own words: its extent outside every quotation (each quotation one space) and
    outside the amended act's context words, which the gazette prints in square brackets at
    quotation depth zero ("[Munkában töltött időnek minősül …]")."""
    out = []
    br = 0
    for i in range(span[0], span[1]):
        ch = view[i]
        if dep[i] != 0:
            continue
        if ch == "[":
            br += 1
            out.append(" ")
        elif ch == "]" and br:
            br -= 1
        elif br:
            continue
        elif ch == OPEN_Q:
            out.append(" ")
        elif ch != CLOSE_Q:
            out.append(ch)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def cross_references(words):
    """References in a carrier's own words to a provision other than the amended act's unit it
    names: "e §", "e bekezdés", "e pont", and every "bekezdés", "pont", "alpont" or "mondat" that
    does not designate a unit of the amended act. It designates one when its clause (back to a
    comma, semicolon, colon or full stop that ends no number) holds a section designation
    ("N. §", or "a §" taking up the section just named), when it is the definite "a bekezdés"
    or "a pont" taking up the unit just named, or when "következő" introduces it with its new
    label (an inserted unit)."""
    refs = []
    for m in XREF_WORD.finditer(words):
        ctx = words[max(0, m.start() - 40):m.end() + 10]
        if m.group(1) is None:
            refs.append(ctx)
            continue
        pre = words[:m.start()]
        cuts = [pre.rfind(c) for c in ",;:"] + [mm.start() for mm in re.finditer(r"(?<!\d)\.(?!\s*§)", pre)]
        clause = pre[max(cuts) + 1:]
        if re.search(r"\d+(?:/[A-Z])?\.\s*§|\ba §", clause):
            continue
        if re.search(r"\baz? $", pre) or re.search(r"következő (?:\(\d+[a-z]?\) |[a-z]{1,2}\) )?$", pre):
            continue
        refs.append(ctx)
    return refs


def corr_norm(s):
    """Line comparison for corroboration: white space normalised and the 2012 issues' Latin-1
    stand-ins for ő and ű (õ, û) read as those letters."""
    return norm(s).translate(str.maketrans("õÕûÛ", "őŐűŰ"))


def quotes_in(view, dep, span):
    return sum(1 for i in range(span[0], span[1]) if view[i] == OPEN_Q and dep[i] == 0)


def line_at(view, k):
    a = view.rfind("\n", 0, k) + 1
    b = view.find("\n", k)
    return view[a:b if b >= 0 else len(view)]


def to_original(ins, k):
    """A character offset of a corrected view in the original view: the inserted spaces before it
    (ins: their sorted offsets in the corrected string) are subtracted."""
    return k - bisect.bisect_left(ins, k)


def build(L, idx, vdir, lex, instruction="section", labels="off", cont=None, annul_words="whole",
          fid=None, types="registered", payload_carrier=False):
    """Ledger to engine events. Returns (events, annotations, extra manifest fields). fid: the
    base fidelity layer's state (--fidelity), or None. payload_carrier: --payload-carrier."""
    views = {}
    layouts, issues, vlines = {}, {}, {}

    def load_view(vf):
        if vf not in views:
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
        return views[vf]

    def extent_of(o, lid, point=False):
        """The carrier provision's located extent, corroborated by the ledger's recorded carrier
        line (where.issue_line in issue_text): that line's words occur as a line of the view, and
        every such line lies inside the extent."""
        inst = o["instrument"]
        if inst not in idx or "file" not in idx[inst]:
            return {"error": "no view"}
        vf = os.path.join(vdir, idx[inst]["file"])
        view = load_view(vf)
        if vf not in layouts:
            layouts[vf] = view_layout(view)
        ex = dict(carrier_extent(layouts[vf], o["carrier"], point), view=idx[inst]["file"])
        if "span" not in ex:
            return ex
        w = o.get("where") or {}
        it, il = o.get("issue_text"), w.get("issue_line")
        if not (it and il and os.path.exists(it)):
            ex["corroborated"] = False
            ex["corroboration"] = "no recorded carrier line"
            return ex
        if it not in issues:
            issues[it] = open(it, encoding="utf-8").read().split("\n")
        rec = corr_norm(issues[it][il - 1]) if 0 < il <= len(issues[it]) else ""
        if vf not in vlines:
            offs, k = [], 0
            for ln in view.split("\n"):
                offs.append((k, corr_norm(ln)))
                k += len(ln) + 1
            vlines[vf] = offs
        occ = [k for k, ln in vlines[vf] if rec and ln == rec]
        first = view.rfind("\n", 0, ex["span"][0]) + 1   # the line the extent starts on ("N. § (1) …")
        inside = [k for k in occ if first <= k < ex["span"][1]]
        ex["corroborated"] = bool(occ) and len(inside) == len(occ)
        ex["corroboration"] = {"issue_line": il, "recorded": rec[:120], "view_lines": len(occ),
                               "inside_extent": len(inside)}
        return ex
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
        new, spans, lab, vrel, pay, cpos = None, [], None, None, None, None
        if op in ("REENACT", "INSERT", "REPLACE_TITLE") or (op == "REPLACE_TEXT" and o.get("new_text_head")):
            head, tail = o.get("new_text_head") or "", o.get("new_text_tail") or ""
            if op == "REPLACE_TEXT" and norm(head) == norm(tail):
                new = norm(head)
            else:
                key = inst
                vf = os.path.join(vdir, idx[key]["file"]) if key in idx else None
                if vf:
                    load_view(vf)
                if vf:
                    vrel = idx[key]["file"]
                    msec = re.match(r"§\s*(\d+(?:/[A-Z])?)", norm(o["mt_unit"]))
                    want = target_of(o["mt_unit"]) if labels == "view" and op in ("REENACT", "INSERT") else None
                    pext = None
                    if payload_carrier:
                        cex = extent_of(o, lid, point=True)
                        if "span" in cex and cex.get("corroborated"):
                            pext = cex["span"]
                    new, ev = find_payload(views[vf], head, tail, lex, o.get("evidence"),
                                           msec.group(1) if msec else None, want, pext)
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
                    cpos = ev.get("carrier_position") if new is not None else None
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
            if cpos:
                prov["carrier_position"] = cpos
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
        if instruction in ("provision", "parts", "points"):
            side[lid]["extent"] = extent_of(o, lid)
    extra = {}
    if labels == "view":
        extra["labels_recovered"] = recovered
    if payload_carrier:
        extra["payload_carrier"] = [
            {"event": e["id"], "carrier": e["provenance"]["carrier"],
             **({"resolved": e["provenance"]["carrier_position"]} if "carrier_position" in e["provenance"] else {}),
             **{b["code"]: b["evidence"] for b in e["blockers"] if b["code"] in ("payload_head", "payload_carrier")}}
            for e in events[1:] if "carrier_position" in e["provenance"] or
            any(b["code"] in ("payload_head", "payload_carrier") for b in e["blockers"])]
    if instruction in ("independent", "provision", "parts", "points"):
        cx = None
        if instruction in ("provision", "parts", "points"):
            cx = {}
            for lid, x in side.items():
                ex = x["extent"]
                if "span" in ex:
                    view = views[os.path.join(vdir, ex["view"])]
                    dep = layouts[os.path.join(vdir, ex["view"])]["depth"]
                    words = own_words(view, dep, ex["span"])
                    cx[lid] = dict({k: v for k, v in ex.items()}, own_words=words[:300],
                                   cross_references=cross_references(words),
                                   quotations=quotes_in(view, dep, ex["span"]))
                    if instruction in ("parts", "points"):
                        cx[lid]["formula"] = own_formula(words, act_abbreviations(view))
                        cx[lid]["renumbering"] = [m.group(0) for m in RENUMBER.finditer(words)]
                    if instruction == "points":
                        pf = point_formula(view, dep, layouts[os.path.join(vdir, ex["view"])],
                                           x["entry"]["carrier"], act_abbreviations(view))
                        if pf is not None:
                            cx[lid]["point"] = pf
                else:
                    cx[lid] = ex
        extra["grouping"] = regroup(events, side, cont, cx, instruction in ("parts", "points"),
                                    instruction == "points")
    return events, annotations, extra


def primary_check(events, specs, G):
    """--primary: refuse the ledger payloads the primary evidence contradicts (in place). Returns the
    manifest's record: inputs, summary and the refused events with their evidence. The primary
    evidence is runs' events, read through the run validator (G, tools/a3_engine_config.py)."""
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import mt_ledger_primary as lp
    pri, inputs = lp.load_primaries(specs, G)
    res = lp.check(events, pri)
    refused = lp.refuse(events, res)
    summ = lp.summary(events, res)
    return {"tool": "tools/mt_ledger_primary.py", "code": lp.CODE, "inputs": inputs,
            "summary": {k: v for k, v in summ.items() if k != "per_event"},
            "refused": [{"event": e["id"], "evidence": e["blockers"][-1]["evidence"]}
                        for e in events if e["id"] in refused]}


def regroup(events, side, cont, cx=None, parts=False, points=False):
    """Correction 6 (correction 8 with cx: --instruction provision; correction 9 with parts:
    --instruction parts) over the built events: rename each event's instruction to its component."""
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
        cands = [candidate(c, cs[c], cont, cx, parts) for c in carriers]
        hold = hold_incomplete(events[1:], cands, points) if parts else []
        if len(cands) == 1:
            record.append({"group": g, "decision": "single candidate", "candidates": cands,
                           "components": [[carriers[0]]], "instructions": [g], "held_incomplete": hold})
            for x in cs[carriers[0]]:
                name[x["ledger"]] = g
            continue
        comps, fails, held = group_independent(cands, cont, cx is not None, parts, points)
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
        record.append({"group": g, "decision": "split" if len(comps) > 1 else "kept", "held_incomplete": hold,
                       "candidates": cands, "components": [[carriers[i] for i in c] for c in comps],
                       "instructions": names, "pairs": len(cands) * (len(cands) - 1) // 2,
                       "pairs_independent": held, "pairs_failing": fails,
                       "failing_by_criterion": {k: sum(k in f["failing"] for f in fails) for k in (
                           "C1_disjoint_effects", "C2_no_shared_designation", "C3_no_shared_payload",
                           "C4_commencement_established", "C5_complete_instructions")
                           + (("C6_no_cross_reference",) if cx is not None else ())
                           + (("C7_no_order_interaction", "C8_no_structural_dependency", "C9_own_formula")
                              if parts else ())}})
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
    # -- correction 8: carrier provisions located in the view
    v8 = ("174. § Az Mt. 2. §-a helyébe a következő rendelkezés lép:\n„2. § Más „idézet.”\n"
          "175. § (1) Az Mt. 163. § (2) bekezdése helyébe a következő rendelkezés lép, a § a következő\n"
          "(3) bekezdéssel egészül ki:\n„(2) Első.\n(3) Második.”\n"
          "(2) Az Mt. 228. §-a a következő (5) bekezdéssel egészül ki:\n„(5) Kötbér irányadó.”\n"
          "(3) Az Mt. 229. §-a a következő (8) bekezdéssel egészül ki:\n„(8) Kötbér irányadó.”\n"
          "(4) Az (2) bekezdésben foglalt szöveggel egészül ki az Mt. 230. §-a is.\n"
          "176. § Az Mt.\na) 9. §-ában a „x” szövegrész helyébe a „y”,\nb) 10. §-ában a „z” szövegrész helyébe a „w”\nszöveg lép.\n")
    lay = view_layout(v8)
    assert lay["sections"]["174"]["error"] == "quotation open at the end of an extent", lay["sections"]["174"]
    s175 = lay["sections"]["175"]                                      # recovered after the open quotation
    assert s175["error"] is None and list(s175["paragraphs"]) == ["1", "2", "3", "4"], s175  # "(3) bekezdéssel": no label
    e2 = carrier_extent(lay, "§ 175 (2)")
    assert v8[e2["span"][0]:].startswith("(2) Az Mt. 228.") and v8[e2["span"][1]:].startswith("(3) Az Mt. 229."), e2
    assert carrier_extent(lay, "§ 174")["error"] == "quotation open at the end of an extent"
    assert carrier_extent(lay, "§ 175 (9)")["error"] == "paragraph not found"
    eb = carrier_extent(lay, "176. § b)", point=True)
    assert eb["level"] == "point" and v8[eb["span"][0]:eb["span"][1]].startswith("b) 10."), eb
    assert carrier_extent(lay, "176. § b)")["level"] == "section"       # atomicity stays at the section
    dep = lay["depth"]
    assert cross_references(own_words(v8, dep, carrier_extent(lay, "§ 175 (1)")["span"])) == []
    assert cross_references(own_words(v8, dep, e2["span"])) == []
    assert cross_references(own_words(v8, dep, carrier_extent(lay, "§ 175 (4)")["span"])), "a sibling reference"
    assert cross_references("Az Mt. 5. §-a e § (1) bekezdése szerint") != []
    assert cross_references(own_words("[Az (1) bekezdés alkalmazásában] Az Mt. 3. §-a", bytearray(60), [0, 46])) == []
    t, ev = find_payload(v8, "Kötbér irányadó.", "Kötbér irányadó.", {})
    assert t is None and ev["code"] == "payload_head", ev                 # ambiguous without the carrier
    e3 = carrier_extent(lay, "§ 175 (3)")
    t, ev = find_payload(v8, "Kötbér irányadó.", "Kötbér irányadó.", {}, extent=e3["span"])
    assert t == "Kötbér irányadó." and ev["carrier_position"]["inside"] == 1 and ev["span"][0] > e3["span"][0], ev
    t, ev = find_payload(v8, "2. § Más", "Más", {}, extent=e3["span"])
    assert t is None and ev["code"] == "payload_carrier", ev              # the only occurrence lies elsewhere
    t, ev = find_payload(v8, "2. § Más", "Más", {})
    assert t == "2. § Más"                                                # off by default

    def cand8(carrier, unit, n, ext, refs=(), codes=(), spans=()):
        c = cand(carrier, unit, n, certain=not codes, codes=codes, spans=spans)
        c["extent"] = dict(ext, corroborated=True, view="v", quotations=1, cross_references=list(refs))
        c["needs_quotation"] = True
        return c
    P = cand8("§ 175 (2)", "§ 1 (1)", 1, e2, spans=[("v", e2["span"][0] + 5, e2["span"][0] + 9)])
    Q = cand8("§ 175 (3)", "§ 3", 2, e3, codes=["payload_head"])
    assert failing(P, Q) == ["C3_no_shared_payload"]                    # correction 6 joins them
    pc = pair_criteria(P, Q, cont, True)
    assert all(v["holds"] for v in pc.values()), pc                     # disjoint carriers: split
    assert not pair_criteria(P, cand8("§ 175 (3)", "§ 3", 2, e2, codes=["payload_head"]), cont, True)[
        "C3_no_shared_payload"]["holds"]                                 # one extent: shared
    assert not pair_criteria(P, cand8("§ 175 (3)", "§ 3", 2, e3, refs=["az (1) bekezdés"]), cont, True)[
        "C6_no_cross_reference"]["holds"]
    Qn = dict(Q, extent={"error": "paragraph not found"})
    pn = pair_criteria(P, Qn, cont, True)
    assert not pn["C3_no_shared_payload"]["holds"] and not pn["C6_no_cross_reference"]["holds"]
    Po = cand8("§ 175 (2)", "§ 1 (1)", 1, e2, spans=[("v", e3["span"][0] + 5, e3["span"][0] + 9)])
    assert not pair_criteria(Po, Q, cont, True)["C3_no_shared_payload"]["holds"]  # a span outside its carrier
    assert corr_norm("bekezdése a következõ szöveggel") == "bekezdése a következő szöveggel"
    # -- correction 9: independence from the text structure (positive and negative controls)
    def cand9(carrier, ops, ext=None, formula=True, renum=(), refs=()):
        """ops: (unit, operation[, commences]) per ledger entry of the carrier."""
        es = []
        for k, o in enumerate(ops):
            n = 100 + 10 * len(carrier) + k
            es.append({"ledger": f"ledger:{n:03d}",
                       "entry": {"mt_unit": o[0], "operation": o[1], "scope": None,
                                 "commences": o[2] if len(o) > 2 else "2020-01-01"},
                       "events": [{"id": f"ledger:{n:03d}", "certain": True, "blockers": [],
                                   "effective": "2020-01-01", "determination": None}], "spans": []})
        c = candidate(carrier, es, cont, None, True)
        f = {"act": formula is not False and formula != "no act", "predicate": formula is True or formula == "no act"}
        c["extent"] = dict(ext or {"span": [0, 1]}, corroborated=True, view="v", quotations=1,
                           cross_references=list(refs), formula=f, renumbering=list(renum))
        return c

    def crit(A, B):
        return {k: v["holds"] for k, v in pair_criteria(A, B, cont, True, True).items()}

    def only(A, B):
        return sorted(k for k, v in crit(A, B).items() if not v)
    T = cand9("§ 9 (3)", [("1. alcím", "REPLACE_TITLE")], {"span": [0, 10]})
    # positive: a title change and text-level operations strictly inside its subtitle are independent
    I1 = cand9("§ 9 (4)", [("§ 1 (1)", "REENACT")], {"span": [10, 20]})
    I2 = cand9("§ 9 (34)", [("§ 1 (2)", "REPLACE_TEXT"), ("§ 2", "REPLACE_TEXT"), ("§ 3", "REPLACE_TEXT")],
               {"span": [20, 30]})
    assert only(T, I1) == [] and only(T, I2) == [] and only(I1, I2) == [], (only(T, I1), only(T, I2))
    ap = pair_criteria(T, I2, cont, True, True)["C1_disjoint_effects"]["evidence"]["title_footprint"]
    assert [(x["title"], x["inside"]) for x in ap] == [("alcím:1", "§ 1 (2)"), ("alcím:1", "§ 2")], ap
    assert pair_criteria(T, I2, cont, True, False)["C1_disjoint_effects"]["holds"] is False  # correction 8 joins
    comps, _, _ = group_independent([T, I1, I2], cont, True, True)
    assert comps == [[0], [1], [2]], comps
    # negative: overlapping targets (the same unit, a containing unit, a second title change)
    assert only(T, cand9("§ 9 (5)", [("1. alcím", "REPEAL")])) == ["C1_disjoint_effects", "C7_no_order_interaction"]
    assert only(T, cand9("§ 9 (5)", [("1. alcím", "REPLACE_TITLE")])) == \
        ["C1_disjoint_effects", "C7_no_order_interaction"]
    assert only(T, cand9("§ 9 (5)", [("rész:1", "REENACT")])) == ["C1_disjoint_effects", "C7_no_order_interaction"]
    TS = cand9("§ 9 (6)", [("§ 1", "REPLACE_TITLE")])
    assert only(TS, cand9("§ 9 (5)", [("1. alcím", "REPLACE_TEXT")])) == \
        ["C1_disjoint_effects", "C7_no_order_interaction"]                # a text change of the container
    assert only(I1, cand9("§ 9 (5)", [("§ 1 (1) a)", "REPLACE_TEXT")])) == \
        ["C1_disjoint_effects", "C7_no_order_interaction"]                # payload into the other's target
    # negative: a structural operation inside the retitled unit (C1's footprint separates, C8 joins)
    for unit, op in (("§ 1/A", "INSERT"), ("§ 1", "REENACT"), ("§ 1 (1)", "REPEAL"), ("§ 1 (3)", "INSERT"),
                     ("§ 2 (1)", "ANNUL"), ("§ 1 (2)", "UNKNOWN")):
        assert only(T, cand9("§ 9 (5)", [(unit, op)])) == ["C8_no_structural_dependency"], (unit, op)
    assert only(T, cand9("§ 9 (5)", [("§ 1 (2)–(4)", "REENACT")])) != []  # a range
    assert "C8_no_structural_dependency" in only(T, cand9("§ 9 (5)", [("§ 1 (2)–(4)", "REENACT")]))
    # negative: renumbering words in a carrier's own words
    assert only(I1, cand9("§ 9 (5)", [("§ 3", "REPLACE_TEXT")], renum=["számozása"])) == \
        ["C8_no_structural_dependency"]
    # negative: an ordering interaction the footprint does not see (an insertion's parent)
    O1 = cand9("§ 9 (7)", [("§ 3 (2)", "INSERT")])
    O2 = cand9("§ 9 (8)", [("§ 3", "REPLACE_TITLE")])
    assert crit(O2, O1)["C7_no_order_interaction"] is True              # the engine's title_apart
    x = {"ledger": "x", "op": "INSERT", "targets": ["§ 3 (2)"], "ranges": []}
    y = {"ledger": "y", "op": "REPLACE_TEXT", "targets": ["§ 3"], "ranges": []}
    O3 = dict(O1, operations=[x])
    O4 = dict(cand9("§ 9 (8)", [("§ 2", "REPLACE_TEXT")]), operations=[y])
    assert order_interaction(O3, O4, cont) != [] and crit(O3, O4)["C7_no_order_interaction"] is False
    assert order_interaction(I1, I2, cont) == []
    assert engine_title_apart({"op": "REPLACE_TITLE", "targets": ["alcím:1"], "ranges": []},
                              {"targets": ["§ 3 (1)"]})       # the engine's: any section is "inside" a container
    assert not engine_title_apart({"op": "REPLACE_TITLE", "targets": ["§ 1"], "ranges": []}, {"targets": ["§ 2"]})
    assert not engine_title_apart({"op": "REPLACE_TEXT", "targets": ["§ 1"], "ranges": []}, {"targets": ["§ 1 (1)"]})
    # negative: a commencement dependency, and an unestablished commencement
    assert only(I1, cand9("§ 9 (5)", [("§ 3", "REPLACE_TEXT", "a 9. § (4) bekezdés hatálybalépését követő nap")])) == \
        ["C4_commencement_established"]
    assert only(I1, cand9("§ 9 (5)", [("§ 3", "REPLACE_TEXT", "2020-01-01")])) == []
    assert commencement_dependency(cand9("§ 9", [("§ 3", "REPEAL")]), cand9("§ 8", [("§ 2", "REPEAL", "8. § (2)")])) == []
    # negative: shared introductory or closing words (no own formula), unlocated carriers
    # an incomplete formula no longer joins: the part is held (hold_incomplete), its siblings stay apart
    assert only(I1, cand9("§ 9 (5)", [("§ 3", "REPLACE_TEXT")], formula="no act")) == []
    assert incomplete_formula(cand9("§ 9 (5)", [("§ 3", "REPLACE_TEXT")], formula="no act"), False)["missing"] == ["act"]
    assert incomplete_formula(cand9("§ 9 (5)", [("§ 3", "REPLACE_TEXT")], formula=False), False)["missing"] == \
        ["act", "predicate"]
    assert incomplete_formula(I1, False) is None
    NF = cand9("§ 9 (5)", [("§ 3", "REPLACE_TEXT")])
    NF["extent"]["formula"] = None   # no formula evaluated: C9 still joins
    assert only(I1, NF) == ["C9_own_formula"]
    HX = cand9("§ 9 (5)", [("§ 3", "REPLACE_TEXT")], formula="no act")
    HE = [{"id": HX["ledger"][0], "certain": True, "blockers": [], "provenance": {"ledger": HX["ledger"][0]}},
          {"id": "other", "certain": True, "blockers": [], "provenance": {"ledger": "other"}}]
    assert [h["carrier"] for h in hold_incomplete(HE, [HX, I1], False)] == ["§ 9 (5)"]
    assert HE[1]["certain"] is True and HE[1]["blockers"] == []
    assert HE[0]["certain"] is False and HE[0]["blockers"][0]["code"] == "formula_incomplete", HE
    U9 = cand9("§ 9 (5)", [("§ 3", "REPLACE_TEXT")])
    U9["extent"] = {"error": "words before the first paragraph"}
    assert {"C9_own_formula", "C6_no_cross_reference"} <= set(only(I1, U9))
    # negative: points of one paragraph share the paragraph's opening and closing words (C5)
    assert "C5_complete_instructions" in only(cand9("§ 9 (34) a)", [("§ 1 (2)", "REPLACE_TEXT")]),
                                                cand9("§ 9 (34) b)", [("§ 3", "REPLACE_TEXT")]))
    # dependent parts join transitively even when a third is independent of each
    comps, _, _ = group_independent([T, cand9("§ 9 (5)", [("§ 1", "REENACT")]), I2], cont, True, True)
    assert comps == [[0, 1, 2]], comps                                  # § 1 contains § 1 (2): C1
    # the formula and the act's abbreviation, from words
    assert act_abbreviations("A munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.) 6. §"
                             " … a 2013. évi V. törvény (a továbbiakban: Ptk.)") == ["Mt."]
    f = own_formula("(34) Az Mt. a) 9. § (2) bekezdésében a szövegrész helyébe a , b) 10. §-ában "
                    "a szövegrész helyébe a szöveg lép.", ["Mt."])
    assert f["act"] and f["predicate"] and f["predicate_words"] == "lép", f
    assert not own_formula("(2) a 10. § (1) bekezdésében a szövegrész helyébe a szöveg lép.", ["Mt."])["act"]
    assert not own_formula("(1) Az Mt. 9. § (2) bekezdésében a szövegrész helyébe a ,", ["Mt."])["predicate"]
    assert own_formula("(3) A 2012. évi I. törvény 5. §-a hatályát veszti.", [])["predicate"]
    f = own_formula("3. § Hatályát veszti az Mt. 101. § (1) bekezdés j) pontja.", ["Mt."])
    assert f["act"] and f["predicate"], f
    assert act_abbreviations("a munka törvénykönyvéről szóló 2012. évi I. törvényben (a továbbiakban: Mt.)") == ["Mt."]
    assert not own_formula("(3) Az Mtv. 5. §-a hatályát veszti.", ["Mt."])["act"]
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
    # -- correction 9 on a view: a retitled subtitle split from its members' text changes; shared
    # closing words across paragraphs, and points, kept
    units9 = units + [{"kind": "section", "address": "§ 1/B"}]
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "i"))
        txt = ("1. § (1) A munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.) 1. alcímének "
               "címe helyébe a következő cím lép:\n„1. Új cím”\n"
               "(2) Az Mt. 1. § (1) bekezdésében a „régi” szövegrész helyébe az „új” szöveg lép.\n"
               "2. § Az Mt.\na) 3. §-ában a „p” szövegrész helyébe a „q”,\nb) 2. §-ában a „r” szövegrész "
               "helyébe az „s”\nszöveg lép.\n"
               "3. § (1) Az Mt. 3. §-ában a „x” szövegrész helyébe az „y”,\n"
               "(2) Az Mt. 2. §-ában a „z” szövegrész helyébe a „w” szöveg lép.\n")
        open(os.path.join(d, "i", "v.txt"), "w", encoding="utf-8", newline="").write(txt)
        open(os.path.join(d, "issue.txt"), "w", encoding="utf-8").write(txt)
        idx = {"TV/2012/1": {"date": "2012-01-06"}, "TV/2020/1": {"date": "2020-01-01", "file": "i/v.txt"}}

        def ent(carrier, section, unit, op, line, old=None, new=None):
            return {"instrument": "TV/2020/1", "carrier": carrier, "section": section, "operation": op,
                    "mt_unit": unit, "scope": None, "old_text": old, "new_text_head": new, "new_text_tail": new,
                    "commences": "2020-02-01", "evidence": "", "issue_text": os.path.join(d, "issue.txt"),
                    "where": {"issue_line": line}}
        L = {"first_order": [
            ent("1. § (1)", "1", "1. alcím", "REPLACE_TITLE", 1, None, "1. Új cím"),
            ent("1. § (2)", "1", "§ 1 (1)", "REPLACE_TEXT", 3, "régi", "új"),
            ent("2. § a)", "2", "§ 3", "REPLACE_TEXT", 5, "p", "q"),
            ent("2. § b)", "2", "§ 2", "REPLACE_TEXT", 6, "r", "s"),
            ent("3. § (1)", "3", "§ 3", "REPLACE_TEXT", 8, "x", "y"),
            ent("3. § (2)", "3", "§ 2", "REPLACE_TEXT", 9, "z", "w")]}
        ev, _, extra = build(L, idx, d, {}, "parts", "off", containers(units9), types="typed")
        ins = [e["instruction"] for e in ev[1:]]
        assert ins == ["TV/2020/1#1. § (1)", "TV/2020/1#1. § (2)", "TV/2020/1#2", "TV/2020/1#2",
                       "TV/2020/1#3. § (1)", "TV/2020/1#3. § (2)"], ins
        g = {x["group"]: x for x in extra["grouping"]}
        assert g["TV/2020/1#1"]["decision"] == "split" and \
            g["TV/2020/1#1"]["pairs_independent"] == 1, g["TV/2020/1#1"]       # the title footprint
        assert g["TV/2020/1#2"]["decision"] == "kept" and \
            g["TV/2020/1#2"]["failing_by_criterion"]["C5_complete_instructions"] == 1     # points
        # 3. § (1) has no closing "lép" of its own (it shares (2)'s): held, not joined to (2)
        assert g["TV/2020/1#3"]["decision"] == "split", g["TV/2020/1#3"]
        assert [h["carrier"] for h in g["TV/2020/1#3"]["held_incomplete"]] == ["3. § (1)"]
        assert g["TV/2020/1#3"]["held_incomplete"][0]["missing"] == ["predicate"]
        assert [e["certain"] for e in ev[5:7]] == [False, True], ev[5:7]
        assert ev[5]["blockers"][-1]["code"] == "formula_incomplete" and ev[6]["blockers"] == []
        ev8, _, _ = build(L, idx, d, {}, "provision", "off", containers(units9), types="typed")
        assert ev8[1]["instruction"] == ev8[2]["instruction"], ev8[1:3]  # correction 8 keeps title and member
        # correction 10: the points of 2. § with "Az Mt." and "szöveg lép" distributed are independent
        ev10, _, x10 = build(L, idx, d, {}, "points", "off", containers(units9), types="typed")
        ins10 = [e["instruction"] for e in ev10[1:]]
        assert ins10 == ins[:2] + ["TV/2020/1#2. § a)", "TV/2020/1#2. § b)"] + ins[4:], ins10
        g10 = {x["group"]: x for x in x10["grouping"]}["TV/2020/1#2"]
        pa = g10["candidates"][0]["extent"]["point"]
        assert pa["point"] == "a" and pa["intro"] == "2. § Az Mt." and pa["tail"] == "szöveg lép.", pa
        assert pa["formula"]["act"] and pa["formula"]["predicate"] and pa["designates"] and pa["quotations"] == 2
        ca, cb = g10["candidates"][0], g10["candidates"][1]
        assert distributed_points(ca, cb)[0], distributed_points(ca, cb)
        unc = dict(cb, extent=dict(cb["extent"], corroborated=False))   # C5's own evidence, not only C6's
        assert distributed_points(ca, unc) == (False, "carrier not located")
        assert ins10[4:] == ins[4:]  # 3. §: (1) held, as under correction 9
        assert [e["certain"] for e in ev10[3:5]] == [True] * 2, ev10[3:5]  # complete distributed formulas
    # -- the hold on a view: a paragraph whose introductory words lack the act is held with a typed
    # blocker; its sibling with its own formula stays a separate, certain instruction
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "i"))
        txt = ("175. § (1) A munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.) 1. alcímének "
               "címe helyébe a következő cím lép:\n„1. Új cím”\n"
               "(2) 3. §-ában a „régi” szövegrész helyébe az „új” szöveg lép.\n"
               "(3) Az Mt. 2. §-ában a „r” szövegrész helyébe az „s” szöveg lép.\n")
        open(os.path.join(d, "i", "v.txt"), "w", encoding="utf-8", newline="").write(txt)
        open(os.path.join(d, "issue.txt"), "w", encoding="utf-8").write(txt)
        idx = {"TV/2012/1": {"date": "2012-01-06"}, "TV/2020/1": {"date": "2020-01-01", "file": "i/v.txt"}}
        L = {"first_order": [dict(ent("175. § (1)", "175", "1. alcím", "REPLACE_TITLE", 1, None, "1. Új cím"),
                                  issue_text=os.path.join(d, "issue.txt")),
                             dict(ent("175. § (2)", "175", "§ 3", "REPLACE_TEXT", 3, "régi", "új"),
                                  issue_text=os.path.join(d, "issue.txt")),
                             dict(ent("175. § (3)", "175", "§ 2", "REPLACE_TEXT", 4, "r", "s"),
                                  issue_text=os.path.join(d, "issue.txt"))]}
        for mode in ("parts", "points"):
            evh, _, xh = build(L, idx, d, {}, mode, "off", containers(units9), types="typed")
            assert [e["instruction"] for e in evh[1:]] == ["TV/2020/1#175. § (1)", "TV/2020/1#175. § (2)",
                                                            "TV/2020/1#175. § (3)"], (mode, evh)
            assert [e["certain"] for e in evh[2:]] == [False, True], (mode, evh)  # (1): an untyped title, aside
            assert evh[2]["blockers"][-1]["code"] == "formula_incomplete"
            assert evh[2]["blockers"][-1]["evidence"]["missing"] == ["act"], evh[2]
            assert xh["grouping"][0]["decision"] == "split" and \
                [h["carrier"] for h in xh["grouping"][0]["held_incomplete"]] == ["175. § (2)"], xh["grouping"][0]
    # -- correction 10 on numbered points ("1.", "2."), split as lettered points are
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "i"))
        txt = ("129. §\nA munka törvénykönyvéről szóló 2012. évi I. törvény\n1. 3. §-ában az „a” szövegrész helyébe "
               "az „b” szöveg,\n2. 2. §-ában a „c” szövegrész helyébe a „d” szöveg\nlép.\n130. § Más.\n")
        open(os.path.join(d, "i", "v.txt"), "w", encoding="utf-8", newline="").write(txt)
        open(os.path.join(d, "issue.txt"), "w", encoding="utf-8").write(txt)
        lines = txt.split("\n")
        idx = {"TV/2012/1": {"date": "2012-01-06"}, "TV/2020/1": {"date": "2020-01-01", "file": "i/v.txt"}}
        L = {"first_order": [dict(ent("129. § 1.", "129", "§ 3", "REPLACE_TEXT", 3, "a", "b"),
                                  issue_text=os.path.join(d, "issue.txt")),
                             dict(ent("129. § 2.", "129", "§ 2", "REPLACE_TEXT", 4, "c", "d"),
                                  issue_text=os.path.join(d, "issue.txt"))]}
        evn, _, xn = build(L, idx, d, {}, "points", "off", containers(units9), types="typed")
        assert [e["instruction"] for e in evn[1:]] == ["TV/2020/1#129. § 1.", "TV/2020/1#129. § 2."], evn
        assert all(e["certain"] for e in evn[1:]), evn
        pn = xn["grouping"][0]["candidates"][0]["extent"]["point"]
        assert pn["point"] == "1" and pn["designates"] and pn["tail"] == "szöveg lép.", pn
        evn, _, _ = build(L, idx, d, {}, "parts", "off", containers(units9), types="typed")
        assert evn[1]["instruction"] == evn[2]["instruction"]
    # -- correction 10's refusals on a view: subpoints of one point, a payload in the shared words, a
    # point without its own designation, an introduction without the act, no predicate; each joins
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "i"))
        txt = ("1. § A munka törvénykönyvéről szóló 2012. évi I. törvény (a továbbiakban: Mt.) 3. §-ában\n"
               "a) a „p1” szövegrész helyébe a „q1” szöveg,\nb) az „r1” szövegrész helyébe az „s1” szöveg\nlép.\n"
               "2. § Az Mt.\na) 3. §-ában,\nb) 2. §-ában\naz „x” szövegrész helyébe az „y” szöveg lép.\n"
               "3. § Az Mt.\na) 3. §-ában a „p3” szövegrész helyébe a „q3” szöveg,\nb) a „r3” szövegrész helyébe "
               "az „s3” szöveg\nlép.\n"
               "4. § A törvény\na) 3. §-ában a „p4” szövegrész helyébe a „q4” szöveg,\nb) 2. §-ában a „r4” "
               "szövegrész helyébe az „s4” szöveg\nlép.\n"
               "5. § Az Mt.\na) 3. §-ában a „p5” szövegrész helyébe a „q5”,\nb) 2. §-ában a „r5” szövegrész "
               "helyébe az „s5”.\n"
               "6. § Az Mt.\na) 2. §-ában a „p6” szövegrész helyébe a „q6” szöveg,\nb) 3. §-ában\nba) a „r6” "
               "szövegrész helyébe az „s6” szöveg,\nbb) a „t6” szövegrész helyébe az „u6” szöveg\nlép.\n")
        open(os.path.join(d, "i", "v.txt"), "w", encoding="utf-8", newline="").write(txt)
        open(os.path.join(d, "issue.txt"), "w", encoding="utf-8").write(txt)
        lines = txt.split("\n")
        idx = {"TV/2012/1": {"date": "2012-01-06"}, "TV/2020/1": {"date": "2020-01-01", "file": "i/v.txt"}}

        def ent10(carrier, section, unit, line, old, new):
            return {"instrument": "TV/2020/1", "carrier": carrier, "section": section, "operation": "REPLACE_TEXT",
                    "mt_unit": unit, "scope": None, "old_text": old, "new_text_head": new, "new_text_tail": new,
                    "commences": "2020-02-01", "evidence": "", "issue_text": os.path.join(d, "issue.txt"),
                    "where": {"issue_line": lines.index(line) + 1}}
        L = {"first_order": [
            ent10("1. § a)", "1", "§ 3", "a) a „p1” szövegrész helyébe a „q1” szöveg,", "p1", "q1"),
            ent10("1. § b)", "1", "§ 3", "b) az „r1” szövegrész helyébe az „s1” szöveg", "r1", "s1"),
            ent10("2. § a)", "2", "§ 3", "a) 3. §-ában,", "x", "y"),
            ent10("2. § b)", "2", "§ 2", "b) 2. §-ában", "x", "y"),
            ent10("3. § a)", "3", "§ 3", "a) 3. §-ában a „p3” szövegrész helyébe a „q3” szöveg,", "p3", "q3"),
            ent10("3. § b)", "3", "§ 2", "b) a „r3” szövegrész helyébe "
                  "az „s3” szöveg", "r3", "s3"),
            ent10("4. § a)", "4", "§ 3", "a) 3. §-ában a „p4” szövegrész helyébe a „q4” szöveg,", "p4", "q4"),
            ent10("4. § b)", "4", "§ 2", "b) 2. §-ában a „r4” szövegrész helyébe az „s4” szöveg", "r4", "s4"),
            ent10("5. § a)", "5", "§ 3", "a) 3. §-ában a „p5” szövegrész helyébe a „q5”,", "p5", "q5"),
            ent10("5. § b)", "5", "§ 2", "b) 2. §-ában a „r5” szövegrész helyébe az „s5”.", "r5", "s5"),
            ent10("6. § a)", "6", "§ 2", "a) 2. §-ában a „p6” szövegrész helyébe a „q6” szöveg,", "p6", "q6"),
            ent10("6. § b) ba)", "6", "§ 3", "ba) a „r6” szövegrész helyébe az „s6” szöveg,", "r6", "s6"),
            ent10("6. § b) bb)", "6", "§ 3", "bb) a „t6” szövegrész helyébe az „u6” szöveg", "t6", "u6")]}
        _, _, x10 = build(L, idx, d, {}, "points", "off", containers(units9), types="typed")
        g = {x["group"]: x for x in x10["grouping"]}
        why = {k: [f["failing"]["C5_complete_instructions"]["points"] for f in g[k]["pairs_failing"]
                   if "C5_complete_instructions" in f["failing"]] for k in g}
        assert {k: g[k]["components"] for k in g if g[k]["decision"] != "kept"} == {
            "TV/2020/1#4": [["4. § a)"], ["4. § b)"]], "TV/2020/1#5": [["5. § a)"], ["5. § b)"]],
            "TV/2020/1#6": [["6. § a)"], ["6. § b) ba)", "6. § b) bb)"]]}, {k: g[k]["components"] for k in g}
        # no act in the introduction (4. §), no predicate (5. §): every point held, none absorbed
        hi = {k: [(h["carrier"], h["missing"]) for h in g[k]["held_incomplete"]] for k in g if g[k]["held_incomplete"]}
        assert hi == {"TV/2020/1#4": [("4. § a)", ["act"]), ("4. § b)", ["act"])],
                      "TV/2020/1#5": [("5. § a)", ["predicate"]), ("5. § b)", ["predicate"])]}, hi
        assert why["TV/2020/1#1"] == [{"1. § a)": ["no own designation"], "1. § b)": ["no own designation"]}], why
        # the last point's extent runs to the unit's end, so it holds the closing words' quotation;
        # every pair with another point still fails on that point
        assert why["TV/2020/1#2"] == [{"2. § a)": ["payload in shared words"]}], why
        assert why["TV/2020/1#3"] == [{"3. § b)": ["no own designation"]}], why
        assert why["TV/2020/1#4"] == [] and why["TV/2020/1#5"] == [], why
        assert {"one point": ["b)ba", "b)bb"]} in why["TV/2020/1#6"], why
        # correction 9 on the same view: every pair joined by C5 alone where C1-C4 and C6-C8 hold
        _, _, x9 = build(L, idx, d, {}, "parts", "off", containers(units9), types="typed")
        assert all(x["decision"] == "kept" for x in x9["grouping"])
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
    # --primary: a payload the primary evidence contradicts is refused, a consistent one kept
    with tempfile.TemporaryDirectory() as td:
        import a3_engine_config
        G = a3_engine_config.guard("mt_ledger_records self-test", a3_engine_config.fixture_args())
        pr = a3_engine_config.make_run(os.path.join(td, "a"), events=[
            {"id": "a1", "op": "REENACT", "instrument": "TV/2018/117", "targets": ["§ 128"],
             "new": "128. § (1) Egy. (2) Kettő.", "old": None, "certain": True,
             "provenance": {"carrier": "TV/2018/117 § 95"}}])
        pe = G.open(pr).events_path
        evs = [{"id": "ledger:203", "op": "REENACT", "instrument": "TV/2018/117", "target": "§ 128",
                "new": "128. § (1) Egy.", "old": None, "certain": True, "blockers": [],
                "provenance": {"ledger": "ledger:203", "carrier": "95. §"}},
               {"id": "ledger:204", "op": "REENACT", "instrument": "TV/2018/117", "target": "§ 128",
                "new": "128. § (1) Egy. (2) Kettő.", "old": None, "certain": True, "blockers": [],
                "provenance": {"ledger": "ledger:204", "carrier": "95. §"}}]
        pc = primary_check(evs, ["A=" + pe], G)
        assert [r["event"] for r in pc["refused"]] == ["ledger:203"], pc
        assert evs[0]["certain"] is False and evs[0]["blockers"][0]["code"] == "payload_contradicted"
        assert evs[1]["certain"] is True and evs[1]["blockers"] == []
        nr = a3_engine_config.make_run(os.path.join(td, "n"), variant="no-configuration")
        for bad in (["A=" + os.path.join(td, "missing.jsonl")], ["A" + pe], ["A=" + a3_engine_config.layout(nr).events]):
            try:
                primary_check(evs, bad, G)
            except SystemExit:
                pass
            else:
                raise AssertionError(f"primary_check accepted {bad}")
    print("mt_ledger_records: self-test passed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--ledger")
    ap.add_argument("--index")
    ap.add_argument("--lexicon")
    ap.add_argument("--out")
    ap.add_argument("--manifest")
    ap.add_argument("--instruction", choices=("section", "carrier", "independent", "provision", "parts", "points"),
                    default="section",
                    help="atomic group: the carrier section (registered), the carrier unit (a post-hoc "
                         "variant), the carrier units whose independence is established (correction 6), or "
                         "correction 6 with the carrier provisions located in the view (correction 8, A3 "
                         "Phase 2.3): structural no-shared-payload and no cross-reference, or correction 8 with "
                         "independence demonstrated from the text structure (correction 9: footprints, order "
                         "interaction, structural dependency, own formula), or correction 9 with the points of "
                         "one paragraph judged with their shared words distributed (correction 10)")
    ap.add_argument("--payload-carrier", action="store_true",
                    help="resolve an ambiguous payload head only from the carrier provision's located and "
                         "corroborated extent; refuse a single occurrence outside it (A3 Phase 2.3)")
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
    ap.add_argument("--primary", action="append", default=[], metavar="STREAM=EVENTS",
                    help="refuse every ledger payload the primary evidence (mode A/B pre-engine events) "
                         "contradicts (tools/mt_ledger_primary.py; A3 Phase 2.3)")
    import sys
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import a3_engine_config
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    # the primary evidence is runs' events: validated before anything is read (docs/a3/mt-p23-guard.md)
    a.G = a3_engine_config.guard("mt_ledger_records", a)
    for s in a.primary:
        a.G.open_events(s.split("=", 1)[-1])
    a.G.ready()
    if not (a.ledger and a.index and a.lexicon and a.out and a.manifest):
        ap.error("--ledger, --index, --lexicon, --out and --manifest are required")
    if a.instruction in ("independent", "provision", "parts", "points") and not a.base:
        ap.error(f"--instruction {a.instruction} needs --base")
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
                                       a.annul_words, fid, a.types, a.payload_carrier)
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
    pcheck = primary_check(events, a.primary, a.G) if a.primary else None
    if pcheck is not None and not a.G.qualified:  # legacy primary evidence: the run built is marked
        pcheck["qualification"] = a.G.qualification()
        a.G.dump({"label": a3_engine_config.LEGACY_LABEL, "tool": "mt_ledger_records"},
                 os.path.join(os.path.dirname(os.path.abspath(a.out)), a3_engine_config.LEGACY_MARK))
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
    if a.payload_carrier:
        man["payload_carrier_flag"] = True
    if pcheck is not None:
        man["primary_check"] = pcheck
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
    json.dump(a.G.labelled(man), open(a.manifest, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(man["output"]))


if __name__ == "__main__":
    main()
