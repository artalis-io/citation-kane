#!/usr/bin/env python3
"""A3 Phase 2.2: structural repeals and the completeness census, read from gazette text.

**What it reads.** Only the instrument views of the corpus (`--index`, the views index, and the
view files next to it) and, for `records` and `census`, a corpus run's records file. Never a
ledger: any input under `eval/a3/mt-ledger/` is refused.

**Structural repeals** (`records`). A repeal clause ("Hatályát veszti …", "… hatályát veszti",
"hatályukat vesztik") whose object names a part, chapter or subtitle of one act:
- chapters: "XVII. Fejezete", "XI/A. fejezete", "IV–VI. Fejezete", "Harmadik Rész XII.
  Fejezete" (a chapter inside a part);
- parts: "Harmadik Része", "III. Része";
- subtitles: "12. alcíme", "12. §-át megelőző alcím(e)", "„…” alcíme" (by its words).
Each designation is an object only when nothing but a separator follows it ("," ";" "." "és"
"valamint" or the end of a list item): "XVII. Fejezetének címe" or "XVII. Fejezetében a
„…” szövegrész" are not structural repeals. The act is the one cited in the item itself, else
in the clause's lead-in; exactly one act must be cited there, by its number ("2012. évi I.
törvény") or by an abbreviation the instrument defines for it ("(a továbbiakban: Mt.)").

A designation becomes one **supplementary record** in the records format the drivers read
(`operation` REPEAL, `targets` ["TV/2012/1 fejezet:XVII"]), with:
- its time from the corpus run's own record of the same list item (the pipeline reads the
  time even when it refuses the target); without one, unresolved;
- `qualified_for_application` only when the act, the unit and the time are all established
  (one act, a chapter or part designation, an absolute time); a subtitle named by its words or
  by the section it precedes, a chapter inside a part, or an unresolved time stays
  `structurally_verified` (held).
Designations the run's records already target (same file, same target) are not repeated.

**Census** (`census`). Every amending instruction of the corpus whose provision cites the act
(`--act`) outside quoted payloads: each list item of a provision with an amending formula
("helyébe … lép", "hatályát veszti", "kiegészül", "szövegrész", "elhagy", "nem lép hatályba",
"megsemmisít", "számozás"), or the provision itself when it has no list. An instruction is
covered when a record of the run with a target in the act has a carrier span that overlaps it.
The uncovered ones are the silent-omission census: each must be extracted or become typed
uncertainty in the automatic path (`tools/mt_reconstruct_auto.py --guard`).

  a3_structural.py records --index I --records R --out S.jsonl [--act TV/2012/1] [--all-acts]
  a3_structural.py census  --index I --records R [--supplement S.jsonl] --out C.json [--act TV/2012/1]
"""
import argparse
import hashlib
import json
import os
import re
import sys

ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
ORD = {"első": 1, "második": 2, "harmadik": 3, "negyedik": 4, "ötödik": 5, "hatodik": 6,
       "hetedik": 7, "nyolcadik": 8, "kilencedik": 9, "tizedik": 10, "tizenegyedik": 11,
       "tizenkettedik": 12, "tizenharmadik": 13, "tizennegyedik": 14, "tizenötödik": 15}
CUTOFF = "2026-12-12"


def guard_path(p):
    rp = os.path.realpath(p)
    if "/eval/a3/mt-ledger" in rp or "/mt-ledger/" in rp:
        sys.exit(f"refused: {p} is under the reference ledger; the automatic path never reads it")
    return rp


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def roman(s):
    v, prev = 0, 0
    for ch in reversed(s):
        d = ROMAN.get(ch, 0)
        if not d:
            return 0
        v = v - d if d < prev else v + d
        prev = max(prev, d)
    return v


# ---- text -------------------------------------------------------------------------------------

class View:
    """A view: its text, the text with quoted payloads blanked, and byte offsets."""

    def __init__(self, path):
        raw = open(path, "rb").read()
        self.text = raw.decode("utf-8")
        self.byte = [0] * (len(self.text) + 1)
        b = 0
        for i, ch in enumerate(self.text):
            self.byte[i] = b
            b += len(ch.encode("utf-8"))
        self.byte[len(self.text)] = b
        # quoted payloads: „ opens, ” closes, nested; a quote left open (the gazette doubles „
        # before a title and its first section and closes once) ends at the instrument's own
        # next section ("86. §" followed by a tab) or a heading "… módosítása"
        resets = {mm.start() for mm in re.finditer(r"(?m)^(?:\d+(?:/[A-Z])?\.\s*§\t|\d+\.\s+A\s[^\n„”]*módosítása$)",
                                                   self.text)}
        m, depth = [], 0
        for i, ch in enumerate(self.text):
            if i in resets:
                depth = 0
            if ch == "„":
                depth += 1
                m.append(" ")
            elif ch == "”":
                depth = max(0, depth - 1)
                m.append(" ")
            else:
                m.append(" " if depth and ch != "\n" else ch)
        mask = "".join(m)
        # the amended act's own context words: "[…]" and, in the later drafting, a line "(Az …)"
        # after a formula: never the instrument's own designation of an act
        def blank(mm):
            return re.sub(r"[^\n]", " ", mm.group(0))
        mask = re.sub(r"\[[^\]]{0,2000}\]", blank, mask)
        mask = re.sub(r"(?m)^\((?=[A-ZÁÉÍÓÖŐÚÜŰ])[^()]{0,2000}\)", blank, mask)
        self.mask = mask

    def bspan(self, a, b):
        return [self.byte[a], self.byte[b]]


ACT_RE = re.compile(r"(\d{4})\.\s*évi\s+([IVXLCDM]+)\.\s*törvény\w*")
DEF_RE = re.compile(r"\(\s*a\s+továbbiakban\s*:?\s*([A-ZÁÉÍÓÖŐÚÜŰ][\w.\-/ ]{0,20}?\.?)\s*\)")
UP = "A-ZÁÉÍÓÖŐÚÜŰ"
SEC_RE = re.compile(r"(?m)^(\d+(?:/[A-Z])?)\.\s*§(?=[ \t]*(?:$|\(\d+[a-z]?\)\s+[" + UP + "„\\[(]|[" + UP + "„]))")
PAR_RE = re.compile(r"(?m)^\((\d+[a-z]?)\)\s(?=[" + UP + "„\\[(])")
ITEM_RE = re.compile(r"(?m)^([a-z]{1,3})\)\s")
HEAD_RE = re.compile(r"(?m)^\d+(?:/[A-Z])?\.\s+[A-ZÁÉÍÓÖŐÚÜŰ][^\n§]*$")
FORMULA_RE = re.compile(
    r"helyébe|hatályát\s+veszti|hatályukat\s+vesztik|kiegészül|egészül\s+ki|szövegr[eé]sz|elhagy|"
    r"lép\s+hatályba|megsemmisíti|számozás|módosul", re.I)
# a Constitutional Court decision's operative words (its reasoning, after "Indokolás", is no
# instruction)
DECISION_RE = re.compile(r"megsemmisíti\b|hatályát\s+veszti|nem\s+lép\s+hatályba|szöveggel\s+marad\s+hatályban", re.I)
# A3 Phase 2.2: a decision point that cites the act is recognised when it has any operative
# wording of the Court; it is then classified, and only a textually effective or an unresolved
# point is an instruction for the completeness guard (decision_class, DECISION_FEEDS)
DEC_ANY_RE = re.compile(r"alaptörvény-ellenes|megsemmisít|hatályát\s+veszt|hatályba|hatályban|alkalmazható|"
                        r"alkotmányos\s+követelmény|mulasztás|elutasít|visszautasít|megszüntet", re.I)
DEC_REJECT_RE = re.compile(r"elutasítja|visszautasítja|eljárást\s+megszünteti", re.I)
DEC_INTERP_RE = re.compile(r"alkotmányos\s+követelmény|mulasztás", re.I)
DEC_PAST_RE = re.compile(r"alaptörvény-ellenes\s+volt", re.I)
DEC_UNTIL_RE = re.compile(r"(\d{4})\.\s*(" + "|".join(("január", "február", "március", "április", "május", "június",
                          "július", "augusztus", "szeptember", "október", "november", "december")) +
                          r")\s+(\d{1,2})\.?-ig\s+hatályban\s+volt", re.I)
DEC_NONAPPL_RE = re.compile(r"nem\s+alkalmazható", re.I)
DECISION_FEEDS = ("textually_effective", "unresolved")
_MONTHS = {m: i + 1 for i, m in enumerate(("január", "február", "március", "április", "május", "június", "július",
                                            "augusztus", "szeptember", "október", "november", "december"))}


def decision_class(view, a, b):
    """The class of a decision point [a, b) (chars, masked text) that cites the act:
    (class, evidence, interpretive). Classes: textually_effective (an annulment, a repeal, a
    non-commencement, a text that remains in force), non_amending (established from the point's
    own operative words: past unconstitutionality of a provision the point states was in force
    only until a date before the decision, with no annulment; or non-application in pending
    cases), rejection (a petition rejected or dismissed, nothing else), interpretive (a
    constitutional requirement or a legislative omission, nothing else), unresolved (any other
    operative wording). Evidence: byte spans and words. `interpretive`: the point bears on
    interpretation or application (a separate field for a legal-reasoning layer)."""
    seg = view.mask[a:b]

    def ev(m, rule):
        return {"rule": rule, "span": view.bspan(a + m.start(), a + m.end()), "words": view.text[a + m.start():a + m.end()]}

    interp = []
    for rx, why in ((DEC_INTERP_RE, "constitutional_requirement_or_omission"), (DEC_NONAPPL_RE, "non_application"),
                    (re.compile(r"alaptörvény-ellenes(?!ség)", re.I), "unconstitutionality_declared")):
        m = rx.search(seg)
        if m:
            interp.append(ev(m, why))
    m = DECISION_RE.search(seg)
    if m:
        return "textually_effective", [ev(m, "textual_verb")], interp
    past, until, nonappl = DEC_PAST_RE.search(seg), DEC_UNTIL_RE.search(seg), DEC_NONAPPL_RE.search(seg)
    date = getattr(view, "date", None)
    if past and until:
        d = f"{int(until.group(1)):04d}-{_MONTHS[until.group(2).lower()]:02d}-{int(until.group(3)):02d}"
        if date and d < date:
            evs = [ev(past, "unconstitutional_in_the_past_tense"), dict(ev(until, "in_force_only_until"), date=d,
                                                                         decision_date=date)]
            if nonappl:
                evs.append(ev(nonappl, "non_application"))
            return "non_amending", evs, interp
    if nonappl and re.search(r"folyamatban\s+lévő", seg) and not re.search(r"alaptörvény-ellenes(?!\s+volt)", seg):
        return "non_amending", [ev(nonappl, "non_application_in_pending_cases")], interp
    m = DEC_REJECT_RE.search(seg)
    if m and not re.search(r"alaptörvény-ellenes(?!ség)", seg):
        return "rejection", [ev(m, "petition_rejected")], interp
    m = DEC_INTERP_RE.search(seg)
    if m:
        return "interpretive", [ev(m, "constitutional_requirement_or_omission")], interp
    return "unresolved", [], interp
# an act cited inside another act's title: "… 2012. évi I. törvény hatálybalépésével összefüggő
# … szóló 2012. évi LXXXVI. törvény"
TITLE_TAIL_RE = re.compile(r"[^§,;]{0,240}?szóló\s+\d{4}\.\s*évi\s+[IVXLCDM]+\.\s*törvény")
REPEAL_RE = re.compile(r"hatályát\s+veszti|hatályukat\s+vesztik", re.I)


def acts_in(view, a, b, abbrev):
    """Acts cited in [a, b) of the masked text: [(key, start, end)]."""
    out = []
    for m in ACT_RE.finditer(view.mask, a, b):
        tail = TITLE_TAIL_RE.match(view.mask, m.end())
        if tail and not re.search(r"ejezet|észe|alcím|mellékl|\(a\s+továbbiakban", tail.group(0)):
            continue  # inside the title of the act cited after it
        out.append((f"TV/{m.group(1)}/{roman(m.group(2))}", m.start(), m.end()))
    for ab, key in abbrev.items():
        for m in re.finditer(r"(?<![\w.])" + re.escape(ab) + r"(?=[\s,;:\-–]|$)", view.mask[a:b]):
            out.append((key, a + m.start(), a + m.end()))
    return sorted(out, key=lambda x: x[1])


def abbreviations(view):
    """Abbreviations the instrument defines for acts: "… 2012. évi I. törvény (a továbbiakban:
    Mt.)". An abbreviation defined for two acts maps to None (ambiguous)."""
    out = {}
    for m in DEF_RE.finditer(view.mask):
        before = view.mask[max(0, m.start() - 400):m.start()]
        acts = list(ACT_RE.finditer(before))
        if not acts:
            continue
        last = acts[-1]
        # the definition must follow the act's citation at once: "… 2012. évi I. törvény
        # (a továbbiakban: Mt.)"; "… törvény végrehajtásáról szóló … rendelet (a továbbiakban:
        # R.)" defines a decree, not the act
        if before[last.end():].strip():
            continue
        key = f"TV/{last.group(1)}/{roman(last.group(2))}"
        ab = m.group(1)
        if ab in out and out[ab] != key:
            out[ab] = None
        else:
            out[ab] = key
    return {k: v for k, v in out.items() if v}


def provisions(view):
    """Provisions: (start, end, label) of each section and paragraph, in document order; a
    paragraph lies inside its section's span too, so a provision is the innermost unit."""
    starts = sorted([(m.start(), "s:" + m.group(1)) for m in SEC_RE.finditer(view.mask)] +
                    [(m.start(), "p:" + m.group(1)) for m in PAR_RE.finditer(view.mask)] +
                    [(m.start(), "h") for m in HEAD_RE.finditer(view.mask) if not SEC_RE.match(view.mask, m.start())])
    out = []
    for i, (s, lab) in enumerate(starts):
        e = starts[i + 1][0] if i + 1 < len(starts) else len(view.mask)
        if lab != "h":
            out.append((s, e, lab))
    return out


HU_NEXT = {"c": ("cs", "d"), "cs": ("d",), "d": ("dz", "e"), "dz": ("dzs", "e"), "dzs": ("e",),
           "g": ("gy", "h"), "gy": ("h",), "l": ("ly", "m"), "ly": ("m",), "n": ("ny", "o"),
           "ny": ("o",), "s": ("sz", "t"), "sz": ("t",), "t": ("ty", "u"), "ty": ("u",),
           "z": ("zs",), "zs": ()}


def next_labels(lab):
    """The list labels that may follow lab (src/apply/split.c's hu_next): the next letter, or a
    Hungarian digraph after its first letter ("c) cs) d)")."""
    if lab in HU_NEXT:
        return set(HU_NEXT[lab])
    return {chr(ord(lab) + 1)} if len(lab) == 1 and lab < "z" else set()


def items(view, a, b):
    """List items of [a, b): [(start, end, label)]; the lead-in is [a, first start). Items run
    a), b), c), ... in sequence: a line that starts with another label ("g) pontját ...", a
    wrapped reference) continues the current item."""
    st, want = [], {"a"}
    for m in ITEM_RE.finditer(view.mask, a, b):
        if m.group(1) in want:
            st.append((m.start(), m.group(1)))
            want = next_labels(m.group(1))
    out = []
    for i, (s, lab) in enumerate(st):
        e = st[i + 1][0] if i + 1 < len(st) else b
        out.append((s, e, lab))
    return out


# ---- structural designations ----------------------------------------------------------------

R = r"[IVXLC]+(?:/[A-Z])?"
SEP = r"(?=\s*(?:[,;.]|és\b|valamint\b|továbbá\b|hatályát\b|hatályukat\b|$))"
CHAP_RE = re.compile(r"(?<![\w/])(" + R + r")\.?(?:\s*[–-]\s*(" + R + r"))?\.\s*(?:[Ff]ejezet|FEJEZET)(?:e|ei)\b" + SEP)
CHAP_IN_PART_RE = re.compile(r"\b(\w+)\s+[Rr]ész\s+(" + R + r")\.\s*(?:[Ff]ejezet|FEJEZET)(?:e|ei)\b" + SEP)
PART_WORD_RE = re.compile(r"\b(" + "|".join(ORD) + r")\s+[Rr]észe\b" + SEP, re.I)
PART_NUM_RE = re.compile(r"(?<![\w/])(" + R + r"|\d+)\.\s*[Rr]észe\b" + SEP)
SUB_NUM_RE = re.compile(r"(?<![\w/§])(\d+(?:/[A-Z])?)\.\s*alcíme\b" + SEP)
SUB_REL_RE = re.compile(r"(\d+(?:/[A-Z])?)\.\s*§-(?:át|a|t)\s+megelőző\s+alcím(?:e|ét)?\b" + SEP)
SUB_TITLE_RE = re.compile(r"„([^”]{1,300})”\s+(?:című\s+)?alcíme\b" + SEP)


def designations(view, a, b):
    """Structural designations in [a, b) that are objects: [(kind, unit, how, start, end)];
    kind chapter, part, subtitle; unit the engine label (or the title words); how the form."""
    out = []
    m_text = view.mask
    taken = []
    def annex(st0):
        """A designation inside an annex or a point ("1. melléklet II. fejezete"): no unit of
        the act's body."""
        ctx = m_text[max(a, st0 - 40):st0]
        return bool(re.search(r"mellékle|függelék|pontj|bekezdés", ctx))

    for m in CHAP_IN_PART_RE.finditer(m_text, a, b):
        out.append(("chapter", m.group(2), "chapter_in_part:" + m.group(1), m.start(), m.end()))
        taken.append((m.start(), m.end()))
    for m in CHAP_RE.finditer(m_text, a, b):
        if any(s <= m.start() < e for s, e in taken):
            continue
        lo, hi = m.group(1), m.group(2)
        if hi:
            out.append(("chapter", f"{lo}-{hi}", "chapter_range", m.start(), m.end()))
        else:
            out.append(("chapter", lo, "chapter", m.start(), m.end()))
    for m in PART_WORD_RE.finditer(m_text, a, b):
        out.append(("part", str(ORD[m.group(1).lower()]), "part_word", m.start(), m.end()))
    for m in PART_NUM_RE.finditer(m_text, a, b):
        g = m.group(1)
        out.append(("part", str(roman(g)) if not g.isdigit() else g, "part_number", m.start(), m.end()))
    for m in SUB_NUM_RE.finditer(m_text, a, b):
        out.append(("subtitle", m.group(1), "subtitle_number", m.start(), m.end()))
    for m in SUB_REL_RE.finditer(m_text, a, b):
        out.append(("subtitle", m.group(1), "subtitle_before_section", m.start(), m.end()))
    # a title is in quotes: read it from the text, the masked text blanks it
    for m in SUB_TITLE_RE.finditer(view.text, a, b):
        out.append(("subtitle", m.group(1), "subtitle_title", m.start(), m.end()))
    return sorted([d for d in out if not annex(d[3])], key=lambda x: x[3])


def chapter_range(lo, hi):
    """Chapters lo..hi by value; only plain numerals (no /A) expand."""
    if "/" in lo or "/" in hi:
        return None
    a, b = roman(lo), roman(hi)
    if not a or not b or b < a or b - a > 20:
        return None
    inv = [(1000, "M"), (900, "CM"), (500, "D"), (400, "CD"), (100, "C"), (90, "XC"), (50, "L"),
           (40, "XL"), (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")]
    res = []
    for n in range(a, b + 1):
        s, x = "", n
        for v, r in inv:
            while x >= v:
                s += r
                x -= v
        res.append(s)
    return res


# ---- the corpus -----------------------------------------------------------------------------

def load_index(path):
    rows = []
    for line in open(path, encoding="utf-8"):
        x = json.loads(line)
        if x.get("date", "9999") <= CUTOFF:
            rows.append(x)
    return rows


def load_records(path, files=None):
    """Records of the run by file: {file: [record]} (records only, not accounts)."""
    by = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if files is not None:
                # cheap prefilter on the file name
                k = line.find('"file": "')
                if k < 0:
                    continue
                fn = line[k + 9:line.find('"', k + 9)]
                if fn not in files:
                    continue
            r = json.loads(line)
            if "ids" not in r:
                continue
            by.setdefault(r["file"], []).append(r)
    return by


def targets_in(r, act):
    out = []
    for t in r.get("targets") or []:
        s = t["from"] if isinstance(t, dict) else t
        if s.startswith(act + " "):
            out.append(s[len(act) + 1:])
    return out


def clauses(view, abbrev):
    """Repeal clauses: (provision start, end, lead-in end, [item spans]) for each provision with
    a repeal formula outside quotes."""
    out = []
    for s, e, lab in provisions(view):
        seg = view.mask[s:e]
        mm = REPEAL_RE.search(seg)
        if not mm:
            continue
        its = items(view, s, e)
        lead_end = its[0][0] if its else e
        out.append((s, e, lead_end, its, lab))
    return out


def struct_repeals(view, abbrev):
    """Every structural designation that is the object of a repeal: dicts with the act (or
    None and the acts seen), the designation, the item span."""
    res = []
    for s, e, lead_end, its, lab in clauses(view, abbrev):
        parts = its if its else [(s, e, None)]
        lead_acts = acts_in(view, s, lead_end, abbrev)
        for a, b, il in parts:
            ds = designations(view, a, b)
            if not ds:
                continue
            own = acts_in(view, a, b, abbrev) if il else []
            if il and own:
                # an item citing its own act: the act is the item's (the last cited before the
                # designation)
                cand = {k for k, _, _ in own}
            elif il:
                cand = {k for k, _, _ in lead_acts}
            else:
                # no list: the acts cited before the first designation
                cand = {k for k, st0, _ in lead_acts if st0 < ds[0][3]}
            for kind, unit, how, ds0, de0 in ds:
                if not il or own:
                    # the act cited closest before this designation in the clause (in the item,
                    # when the item cites its own acts)
                    before = [k for k, st0, _ in acts_in(view, a if il else s, ds0, abbrev)]
                    cand_d = {before[-1]} if before else set()
                else:
                    cand_d = cand
                res.append({"provision": lab, "item": il, "span": view.bspan(a, b),
                            "chars": [a, b], "kind": kind, "unit": unit, "how": how,
                            "designation": view.text[ds0:de0], "acts": sorted(cand_d),
                            "lead": view.text[s:min(lead_end, s + 300)]})
    return res


def engine_targets(d):
    """The engine addresses of a designation, or None when they cannot be formed."""
    if d["kind"] == "chapter":
        if d["how"] == "chapter_range":
            lo, hi = d["unit"].split("-")
            r = chapter_range(lo, hi)
            return [f"fejezet:{x}" for x in r] if r else None
        return [f"fejezet:{d['unit']}"]
    if d["kind"] == "part":
        return [f"resz:{d['unit']}"]
    if d["kind"] == "subtitle" and d["how"] == "subtitle_number":
        return [f"alcim:{d['unit']}"]
    return None  # a subtitle named by its words or by the section it precedes: not formed here


def find_time(recs, bspan):
    """The time the run's own records give the list item: from a record whose carrier span
    overlaps it (refused records keep their time). (commences, record id) or (None, None)."""
    best = None
    for r in recs:
        cs = r.get("carrier_span") or r["ids"]["span"]
        if cs[0] < bspan[1] and bspan[0] < cs[1]:
            if best is None or abs(cs[0] - bspan[0]) < abs(best["carrier_span"][0] - bspan[0]):
                best = r
    if best is None:
        return None, None
    return best.get("commences"), best


def issue_pos(recs, b):
    """An issue offset for ordering: the nearest record before it, shifted."""
    near = None
    for r in recs:
        s = r["ids"]["span"][0]
        if s <= b and (near is None or s > near["ids"]["span"][0]):
            near = r
    if near is None:
        return [0, 0]
    d = b - near["ids"]["span"][0]
    return [near["issue_span"][0] + d, near["issue_span"][0] + d]


def cmd_records(a):
    vdir = os.path.dirname(guard_path(a.index))
    guard_path(a.records)
    idx = load_index(a.index)
    files = {}
    extracted = []
    for x in idx:
        if not x.get("file"):
            continue
        p = os.path.join(vdir, x["file"])
        if not os.path.exists(p):
            continue
        v = View(p)
        if not REPEAL_RE.search(v.mask):
            continue
        ab = abbreviations(v)
        for d in struct_repeals(v, ab):
            d.update(instrument=x["key"], file=x["file"])
            extracted.append(d)
            files[x["file"]] = True
    recs = load_records(a.records, set(files))
    out, census = [], []
    for d in extracted:
        acts = d["acts"]
        act = acts[0] if len(acts) == 1 else None
        rs = recs.get(d["file"], [])
        tg = engine_targets(d)
        row = dict(d, act=act, engine=tg)
        if act is None or tg is None:
            row["result"] = "unformed" if act else "act_not_established"
            census.append(row)
            continue
        if not a.all_acts and act != a.act:
            continue
        have = set()
        for r in rs:
            have.update(targets_in(r, act))
        new = [t for t in tg if t not in have]
        row["already"] = [t for t in tg if t in have]
        if not new:
            row["result"] = "already_extracted"
            census.append(row)
            continue
        com, near = find_time(rs, d["span"])
        timed = bool(com and com.get("kind") == "absolute" and com.get("date"))
        sure = (timed and d["how"] in ("chapter", "chapter_range", "part_word", "part_number")
                and d["instrument"] != act)
        if d["instrument"] == act:
            row["result"] = "own_act"
            census.append(row)
            continue
        rid = hashlib.sha256(json.dumps([d["file"], d["span"], new], ensure_ascii=False).encode()).hexdigest()
        rec = {
            "ids": {"text": sha(os.path.join(vdir, d["file"])), "span": d["span"], "group": -1, "member": 0,
                    "record": rid},
            "qualification": {"level": "qualified_for_application" if sure else "structurally_verified",
                              "reasons": 0, "all": 0, "policy": "cik-a3-p22-structural/1"},
            "source": 0, "issue_span": issue_pos(rs, d["span"][0]), "group_incomplete": False,
            "instruction": (near or {}).get("instruction"),
            "carrier": (near or {}).get("carrier"), "carrier_span": d["span"],
            "operation": "REPEAL", "targets": [f"{act} {t}" for t in new],
            "refusal": [], "verify": None, "acceptance": "p22_structural",
            "old_text": None, "new_text": None, "opening": None, "closing": None,
            "stated_result": None, "sentences": None, "commences": com if timed else (com or None),
            "instrument": d["instrument"], "file": d["file"],
            "p22": {"rule": d["how"], "designation": d["designation"], "lead": d["lead"],
                    "time_from_record": near["ids"]["record"] if near else None,
                    "held": None if sure else ("time" if not timed else "designation:" + d["how"])},
        }
        out.append(rec)
        row["result"] = "extracted" if sure else "extracted_held"
        row["record"] = rid
        census.append(row)
    with open(a.out, "w", encoding="utf-8") as f:
        for r in out:
            f.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    man = {"version": "cik-a3-p22-structural/1", "act": None if a.all_acts else a.act,
           "inputs": {"index": {"path": os.path.realpath(a.index), "sha256": sha(a.index)},
                      "records": {"path": os.path.realpath(a.records), "sha256": sha(a.records)}},
           "output": {"path": os.path.realpath(a.out), "sha256": sha(a.out), "records": len(out)},
           "designations": census}
    json.dump(man, open(a.out + ".manifest.json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps({"designations": len(census), "records": len(out),
                      "by_result": {k: sum(1 for c in census if c["result"] == k) for k in sorted({c["result"] for c in census})}}))


# ---- the census -------------------------------------------------------------------------------

def decision_points(view):
    """A Constitutional Court decision's operative part, point by point: ([(start, end,
    "decision:k")], the start of its reasoning, "Indokolás")."""
    m = re.search(r"(?m)^\s*I\s?n\s?d\s?o\s?k\s?o\s?l\s?á\s?s\s*$", view.mask)
    stop = m.start() if m else len(view.mask)
    # the operative part, point by point ("1. Az Alkotmánybíróság …"). From a point 1 that
    # starts with the Court, every point in sequence is its own ("4. A megsemmisített
    # rendelkezés … hatályát veszti" is not part of point 3, which may only reject a
    # petition); without such a point 1, the points that start with the Court (A3 Phase 2.2)
    pts = [(int(mm.group(1)), mm.start())
           for mm in re.finditer(r"(?m)^(\d{1,2})\.\s+(?=[" + UP + "])", view.mask[:stop])]
    cuts, want = [], None
    for n, p in pts:
        if want is None and n == 1 and re.match(r"\d+\.\s+Az\s+Alkotmánybíróság", view.mask[p:p + 40]):
            cuts, want = [p], 2
        elif want is not None and n == want:
            cuts.append(p)
            want += 1
    if not cuts:
        cuts = [mm.start() for mm in re.finditer(r"(?m)^\d+\.\s+(?=Az\s+Alkotmánybíróság)", view.mask[:stop])]
    cuts = [0] + cuts + [stop]
    return [(cuts[k], cuts[k + 1], f"decision:{k}") for k in range(len(cuts) - 1) if cuts[k] < cuts[k + 1]], stop


def mt_instructions(view, act, abbrev, all_decisions=False):
    """Instructions of the view that act on `act`: each list item of a provision with an
    amending formula, or the provision. The act must be cited outside quotes in the item, or
    in the provision's lead-in when the item cites no act. Returns dicts with spans."""
    out = []
    decision = getattr(view, "decision", False)
    if decision:
        provs, stop = decision_points(view)
    else:
        provs, stop = provisions(view), len(view.mask)
    for s, e, lab in provs:
        if s >= stop:
            break
        seg = view.mask[s:min(e, stop)]
        if decision:
            # a decision: the title and preamble before point 1 are no point; a point is recognised
            # with any operative wording and classified (A3 Phase 2.2); only a textually effective
            # or unresolved point is an instruction unless all_decisions
            if lab == "decision:0" and len(provs) > 1:
                continue
            if not DEC_ANY_RE.search(seg):
                continue
            if act not in [k for k, _, _ in acts_in(view, s, min(e, stop), abbrev)]:
                continue
            cls, evid, interp = decision_class(view, s, min(e, stop))
            if cls not in DECISION_FEEDS and not all_decisions:
                continue
            out.append({"provision": lab, "item": None, "chars": [s, e], "span": view.bspan(s, e),
                        "acts": sorted({k for k, _, _ in acts_in(view, s, min(e, stop), abbrev)}),
                        "text": view.text[s:min(e, s + 240)], "decision_class": cls, "decision_evidence": evid,
                        "interpretive": interp})
            continue
        if not FORMULA_RE.search(seg):
            continue
        its = items(view, s, e)
        lead_end = its[0][0] if its else e
        lead_acts = [k for k, _, _ in acts_in(view, s, lead_end, abbrev)]
        # an own-instrument clause ("E törvény …") is no amendment of another act
        if not its:
            if act in lead_acts:
                out.append({"provision": lab, "item": None, "chars": [s, e], "span": view.bspan(s, e),
                            "acts": sorted(set(lead_acts)), "text": view.text[s:min(e, s + 240)]})
            continue
        lead_formula = bool(FORMULA_RE.search(view.mask[s:lead_end]))
        for a, b, il in its:
            own = [k for k, _, _ in acts_in(view, a, b, abbrev)]
            acts = own if own else lead_acts
            if act not in acts:
                continue
            if not (lead_formula or FORMULA_RE.search(view.mask[a:b])):
                continue
            out.append({"provision": lab, "item": il, "chars": [a, b], "span": view.bspan(a, b),
                        "acts": sorted(set(acts)), "text": view.text[a:min(b, a + 240)]})
    return out


def cmd_census(a):
    vdir = os.path.dirname(guard_path(a.index))
    guard_path(a.records)
    idx = load_index(a.index)
    pat = re.compile(r"2012\.\s*évi\s+I\.\s*törvény") if a.act == "TV/2012/1" else None
    yy, nn = a.act.split("/")[1:]
    if pat is None:
        pat = re.compile(re.escape(yy) + r"\.\s*évi\s+[IVXLCDM]+\.\s*törvény")
    found = []
    for x in idx:
        # only an act or a Constitutional Court decision changes an act; a decree cannot
        if x["key"] == a.act or not x.get("file") or not (x["key"].startswith("TV/") or "/AB/" in x["key"]):
            continue
        p = os.path.join(vdir, x["file"])
        if not os.path.exists(p):
            continue
        raw = open(p, encoding="utf-8").read()
        if not pat.search(raw):
            continue
        v = View(p)
        v.decision = x.get("kind") == "decision" or "/AB/" in x["key"]
        v.date = x["date"]
        ab = abbreviations(v)
        for ins in mt_instructions(v, a.act, ab, all_decisions=True):
            ins.update(instrument=x["key"], file=x["file"], date=x["date"])
            found.append(ins)
    recs = load_records(a.records, {f["file"] for f in found})
    sup = {}
    if a.supplement:
        for line in open(guard_path(a.supplement), encoding="utf-8"):
            r = json.loads(line)
            sup.setdefault(r["file"], []).append(r)
    rows = []
    for ins in found:
        cov, cov_sup, other = [], [], []
        for r in recs.get(ins["file"], []):
            cs = r.get("carrier_span") or r["ids"]["span"]
            if not (cs[0] < ins["span"][1] and ins["span"][0] < cs[1]):
                continue
            if targets_in(r, a.act):
                cov.append(r["ids"]["record"])
            else:
                other.append({"record": r["ids"]["record"], "level": r["qualification"]["level"],
                              "targets": (r.get("targets") or [])[:3], "refusal": r.get("refusal")})
        for r in sup.get(ins["file"], []):
            cs = r["carrier_span"]
            if cs[0] < ins["span"][1] and ins["span"][0] < cs[1]:
                cov_sup.append(r["ids"]["record"])
        ins.update(covered=cov, covered_by_supplement=cov_sup, other_records=other,
                   status="covered" if cov else "covered_by_supplement" if cov_sup else "uncovered")
        rows.append(ins)
    out = {"version": "cik-a3-p22-census/1", "act": a.act,
           "inputs": {"index": {"path": os.path.realpath(a.index), "sha256": sha(a.index)},
                      "records": {"path": os.path.realpath(a.records), "sha256": sha(a.records)},
                      **({"supplement": {"path": os.path.realpath(a.supplement), "sha256": sha(a.supplement)}}
                         if a.supplement else {})},
           "counts": {k: sum(1 for r in rows if r["status"] == k) for k in ("covered", "covered_by_supplement", "uncovered")},
           "instructions": rows}
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out["counts"]))


class _TextView(View):
    def __init__(self, text):
        import tempfile
        # newline="": the views have LF line ends on every host (Windows text mode would write CRLF)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8", newline="") as f:
            f.write(text)
        super().__init__(f.name)
        os.unlink(f.name)


def self_test():
    """Synthetic controls of the extraction and the census (no corpus)."""
    def reps(text):
        v = _TextView(text)
        return [(d["kind"], d["unit"], d["how"], tuple(d["acts"])) for d in struct_repeals(v, abbreviations(v))]

    def mts(text, decision=False):
        v = _TextView(text)
        v.decision = decision
        return [(i["provision"], i["item"]) for i in mt_instructions(v, "TV/2012/1", abbreviations(v))]

    def classes(text, date):
        v = _TextView(text)
        v.decision, v.date = True, date
        return [(i["provision"], i["decision_class"]) for i in mt_instructions(v, "TV/2012/1", abbreviations(v), all_decisions=True)]

    MT_ = "a munka törvénykönyvéről szóló 2012. évi I. törvény"
    cases = [
        # the defect: a chapter in a list item, the act in the lead-in
        (reps(f"10. §\t\t\nHatályát veszti {MT_}\na) 2. § (2) bekezdés b) pontja,\nb) XVII. Fejezete.\n"),
         [("chapter", "XVII", "chapter", ("TV/2012/1",))]),
        # inflected and lower case, a range, an /A chapter, a part by word and by numeral
        (reps(f"3. § Hatályát veszti {MT_} IV–VI. fejezete.\n"), [("chapter", "IV-VI", "chapter_range", ("TV/2012/1",))]),
        (reps(f"3. § Hatályát veszti {MT_} XI/A. Fejezete.\n"), [("chapter", "XI/A", "chapter", ("TV/2012/1",))]),
        (reps(f"3. § Hatályát veszti {MT_} Harmadik Része.\n"), [("part", "3", "part_word", ("TV/2012/1",))]),
        (reps(f"3. § Hatályát veszti {MT_} III. Része.\n"), [("part", "3", "part_number", ("TV/2012/1",))]),
        # subtitles: by number, by the section they precede, by their words (held: not formed)
        (reps(f"3. § Hatályát veszti {MT_}\na) 101. alcíme,\nb) 227. §-át megelőző alcím,\nc) „Vegyes” alcíme.\n"),
         [("subtitle", "101", "subtitle_number", ("TV/2012/1",)), ("subtitle", "227", "subtitle_before_section", ("TV/2012/1",)),
          ("subtitle", "Vegyes", "subtitle_title", ("TV/2012/1",))]),
        # a chapter inside a part (chapters restart per part in some acts)
        (reps("62. § (1) Hatályát veszti a Munka Törvénykönyvéről szóló 1992. évi XXII. törvény Harmadik Rész XII. Fejezete.\n"),
         [("chapter", "XII", "chapter_in_part:Harmadik", ("TV/1992/22",))]),
        # not structural repeals: the chapter's title, words in it, an annex's chapter
        (reps("1. § A vízgazdálkodásról szóló 1995. évi LVII. törvény (a továbbiakban: Vgt.) módosul.\n"
              "8. § A Vgt. IV. Fejezete hatályát veszti.\n"), [("chapter", "IV", "chapter", ("TV/1995/57",))]),
        (reps("41. §\t\t\nHatályát veszti\n1. az illetékekről szóló 1990. évi XCIII. törvény 17. § a) pontja;\n"
              "b) bekezdése;\n11. az adókról szóló 2011. évi CLVI. törvény\nIX. fejezete;\n"), [("chapter", "IX", "chapter", ("TV/2011/156",))]),
        (reps(f"3. § Hatályát veszti {MT_} XVII. Fejezetének címe.\n"), []),
        (reps(f"3. § Hatályát veszti {MT_} XVII. Fejezetében a „munkáltató” szövegrész.\n"), []),
        (reps(f"3. § Hatályát veszti {MT_} 1. melléklet II. fejezete.\n"), []),
        # an abbreviation defined for the act; one defined for a decree that names the act is not
        (reps(f"1. § {MT_} (a továbbiakban: Mt.) szerint.\n2. § Hatályát veszti az Mt. XVII. Fejezete.\n"),
         [("chapter", "XVII", "chapter", ("TV/2012/1",))]),
        (reps(f"1. § A {MT_} végrehajtásáról szóló 1/2013. (I. 1.) Korm. rendelet (a továbbiakban: R.) szerint.\n"
              "2. § Hatályát veszti az R. II. fejezete.\n"), [("chapter", "II", "chapter", ())]),
        # census: the act inside another act's title is not cited
        (mts(f"327. §\t\t\nHatályát veszti {MT_} hatálybalépésével összefüggő átmeneti rendelkezésekről és\n"
             "törvénymódosításokról szóló 2012. évi LXXXVI. törvény 19/A. §-a.\n"), []),
        # census: payload and context words never cite
        (mts("7. §\t\t\nA Kjt. 25. § (3) bekezdés b) pontja helyébe a következő rendelkezés lép:\n"
             f"[A munkáltató köteles az Mt. 29. § szerint]\n„b) {MT_} szerint”\n"), []),
        # census: a wrapped reference is no list item; a digraph list continues
        (mts(f"5. § A{MT_[1:]}\na) 1. §-a helyébe a következő rendelkezés lép,\nb) 2. §-a hatályát veszti,\nc) 3. §-a hatályát veszti,\n"
             "cs) 4. §-a hatályát veszti,\nd) 5. § (1) bekezdés\ng) pontja hatályát veszti.\n"),
         [("s:5", "a"), ("s:5", "b"), ("s:5", "c"), ("s:5", "cs"), ("s:5", "d")]),
        # census: a Constitutional Court decision, operative part only, point by point
        (mts("Az Alkotmánybíróság 1/2099. (I. 1.) AB határozata\nh a t á r o z a t o t:\n"
             "1. Az Alkotmánybíróság megállapítja, hogy a Kúria ítélete alaptörvény-ellenes, ezért azt megsemmisíti.\n"
             f"2. Az Alkotmánybíróság {MT_} 205. § (1) bekezdése elleni panaszt visszautasítja.\n"
             f"3. Az Alkotmánybíróság {MT_} 65. § (5) bekezdését megsemmisíti.\nI n d o k o l á s\n"
             f"[1] Az Mt. 66. §-át megsemmisíti az indítvány szerint.\n", True),
         [("decision:3", None)]),
        # census: a point that rejects a petition is no instruction, and the next point (no
        # Court in its opening words) is its own, not a part of it (A3 Phase 2.2)
        (mts("Az Alkotmánybíróság 1/2099. (I. 1.) AB határozata\nh a t á r o z a t o t:\n"
             f"1. Az Alkotmánybíróság megállapítja, hogy {MT_} 146. § (2) bekezdés szövegrésze alaptörvény-ellenes, és azt megsemmisíti.\n"
             f"2. Az Alkotmánybíróság megállapítja: {MT_} 55. § (1) bekezdés alkalmazásánál alkotmányos követelmény, hogy\n"
             f"3. Az Alkotmánybíróság {MT_} 55. § (1) bekezdés a) pont fordulata megsemmisítésére irányuló indítványt elutasítja.\n"
             "4. A megsemmisített rendelkezés a határozat közzétételét követő napon hatályát veszti.\nI n d o k o l á s\n", True),
         [("decision:1", None)]),
        # census: every Court point citing the act is recognised and classified (A3 Phase 2.2)
        (classes("Az Alkotmánybíróság 1/2099. (I. 1.) AB határozata\nh a t á r o z a t o t:\n"
                 f"1. Az Alkotmánybíróság megállapítja, hogy {MT_} 2098. december 31-ig hatályban volt 294. § (1) bekezdés "
                 "g) pontja alaptörvény-ellenes volt. Az alaptörvény-ellenes rendelkezés valamennyi folyamatban lévő ügyben nem alkalmazható.\n"
                 f"2. Az Alkotmánybíróság {MT_} 66. § (9) bekezdése elleni alkotmányjogi panaszt visszautasítja.\n"
                 f"3. Az Alkotmánybíróság megállapítja: {MT_} 55. § alkalmazásánál alkotmányos követelmény, hogy a munkáltató eljár.\n"
                 f"4. Az Alkotmánybíróság megállapítja, hogy {MT_} 10. §-a alaptörvény-ellenes.\n"
                 f"5. Az Alkotmánybíróság {MT_} 12. §-át megsemmisíti.\nI n d o k o l á s\n", "2099-01-01"),
         [("decision:1", "non_amending"), ("decision:2", "rejection"), ("decision:3", "interpretive"),
          ("decision:4", "unresolved"), ("decision:5", "textually_effective")]),
        # the past-tense form is non-amending only when the in-force-until date precedes the decision
        (classes("Az Alkotmánybíróság határozata\nh a t á r o z a t o t:\n"
                 f"1. Az Alkotmánybíróság megállapítja, hogy {MT_} 2100. december 31-ig hatályban volt 5. §-a alaptörvény-ellenes volt.\n"
                 "I n d o k o l á s\n", "2099-01-01"),
         [("decision:1", "unresolved")]),
    ]
    bad = [(i, got, want) for i, (got, want) in enumerate(cases) if got != want]
    for i, got, want in bad:
        print(f"a3_structural self-test: case {i}: got {got}, want {want}")
    if bad:
        sys.exit(1)
    print(f"a3_structural self-test: {len(cases)} cases passed")


def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("records")
    r.add_argument("--index", required=True)
    r.add_argument("--records", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--act", default="TV/2012/1")
    r.add_argument("--all-acts", action="store_true")
    c = sub.add_parser("census")
    c.add_argument("--index", required=True)
    c.add_argument("--records", required=True)
    c.add_argument("--supplement")
    c.add_argument("--out", required=True)
    c.add_argument("--act", default="TV/2012/1")
    a = ap.parse_args()
    {"records": cmd_records, "census": cmd_census}[a.cmd](a)


if __name__ == "__main__":
    main()
