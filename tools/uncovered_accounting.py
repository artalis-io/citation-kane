#!/usr/bin/env python3
"""Account for every amendment formula that produced no parser record (A2c.6, policy 3).

Usage:
  uncovered_accounting.py classify --positions POS.jsonl --records RUN/records.jsonl
                                   --views VIEWS_DIR --out OUT_DIR
  uncovered_accounting.py sample   --out OUT_DIR [--n 150] [--seed 20261218]
  uncovered_accounting.py score    --out OUT_DIR --adjudicated ADJ.jsonl [--score-out FILE]

POS.jsonl: the {"uncovered_formula": {"pos", "issue_pos"}} and {"instrument_account": …}
lines of amend-dump --region R --policy 3 (each with "instrument" and "file" added), for the
instruments whose account has an uncovered formula. pos is the formula's byte in the region's
view, which is the view file VIEWS_DIR/mk/instruments/FILE byte for byte (checked: the formula
word must start there, else the occurrence is "position_mismatch", class 5). RUN/records.jsonl
gives the account of every instrument (the covered formulas) and the targets each instrument's
records touch.

Every uncovered occurrence goes to exactly one class:
  1 confirmed_non_amendment  treaty text of a promulgation, prose (succession "X helyébe Y lép",
                             participles, conditional lapse of a permit), the reasoning of a
                             Constitutional Court or election-body decision, the instrument's own
                             provisions ("E határozat … hatályát veszti")
  2 supported_extracted      a record covers it (counted from the accounts, not classified here)
  3 supported_missed         a construction the kernel records (text replacement, re-enactment,
                             insertion, repeal of addressable units or of a whole instrument) with
                             a designated target, and no record: a completeness defect
  4 unsupported              a construction the kernel cannot record (table rows, cells and
                             columns, renumbering, amendments of Government/President/PM and
                             ministerial resolutions, which the pipeline excludes, points of OGY
                             resolutions, annexed non-law documents, budget appropriation
                             structure, annex divisions it cannot address: decimal, lettered or
                             roman points, parts, chapters, titles); the kernel addresses an annex
                             whole, its numbered points and their lettered sub-points
  5 ambiguous                the classifier could not place the instruction
  6 target_unknown           a supported construction whose target the text (and the
                             instrument's own definitions) does not establish
The classifier is fail-closed: an occurrence goes to class 1 only on a positive rule (treaty
region of a promulgation, a prose pattern, a decision's reasoning, the instrument's own
designation as the only subject); anything it cannot place goes to 5 or 6. Class 3 includes the
instructions carried in the amending instrument's own annexes ("in_amending_annex": the parser
reads carriers in sections only), kept apart by that field.

Targets: the designations in the instruction's clause at quotation depth 0 (acts "2012. évi I.
törvény" -> TV/2012/1; decrees "N/YYYY. (…) ISSUER rendelet" -> R/YYYY/ISSUER/N; resolutions
"N/YYYY. (…) ISSUER határozat" -> H/YYYY/ISSUER/N; "Alaptörvény" -> ALAPTV; "e törvény",
"ez a rendelet" … -> the instrument's own key), then short names through the instrument's own
"(a továbbiakban: X)" definitions (the nearest definition before the formula), then the list
lead and the enclosing section; else "unknown".

Output (OUT_DIR):
  reconstruction-dependencies.jsonl  one line per (amending instrument, uncovered instruction):
      {"amending", "file", "pos", "issue_pos", "formula", "class", "class_name", "reason",
       "targets": [keys] or ["unknown"], "target_basis", "restricts", "in_amending_annex",
       "clause"}; line n is the n-th uncovered position of POS.jsonl (sample ids are line numbers)
  targets.json   per target key: how many restricting lines (classes 3-6) name it, by class,
                 and the amending instruments; "unknown_by_instrument": per amending instrument
                 with "unknown" lines, their count and the targets its other records touch
  summary.json   counts per class (occurrences, instruments, affected targets) and reasons
  sample.jsonl   (sample) a seeded sample: a sixth of n per minority class, the rest class 4,
                 three per reason within a class and the rest in proportion
  score.json     (score) per-class precision and the confusion of the CURRENT classification
                 on the adjudicated sample ({"id", "class", "targets_ok"} per line)

CONTRACT (downstream reconstruction): no claim of complete reconstruction of a target
instrument T at a date may ignore (a) any line with restricts=true whose "targets" names T, or
(b) any line with restricts=true and targets ["unknown"] from an amending instrument whose other
records touch T (targets.json "unknown_by_instrument"). Such a line keeps T's reconstruction
incomplete until the instruction is resolved: recorded (class 3, 5, 6) or the gap closed
(class 4). Class 1 lines do not restrict. The classes are a mechanical classification whose
precision is measured on an adjudicated sample (score), not a proof.

Python standard library only. Nothing it reads or writes enters Git.
"""
import argparse
import bisect
import collections
import json
import random
import re
import sys
from pathlib import Path

CLASSES = {1: "confirmed_non_amendment", 2: "supported_extracted", 3: "supported_missed",
           4: "unsupported", 5: "ambiguous", 6: "target_unknown"}
RESTRICTS = {3, 4, 5, 6}

UC = "A-ZÁÉÍÓÖŐÚÜŰ"
LC = "a-záéíóöőúüű"
W = UC + LC

ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


def roman(s):
    v = 0
    for a, b in zip(s, s[1:] + " "):
        x = ROMAN[a]
        v += -x if b in ROMAN and ROMAN[b] > x else x
    return v


def strip_accents(s):
    return s.translate(str.maketrans("ÁÉÍÓÖŐÚÜŰáéíóöőúüű", "AEIOOOUUUaeiooouuu"))


RE_ACT = re.compile(r"(\d{4})\.\s+évi\s+([IVXLCDM]+)\.?\s+törvény")
RE_DEC = re.compile(r"(\d{1,4})/(\d{4})\.\s*(?:\(\s*[IVX]+\.\s*\d{1,2}\.\s*\)\s*)?"
                    r"((?:Korm\.)|[" + UC + r"][" + W + r"]{0,8}(?:[-–][" + UC + r"][" + W + r"]{0,8})*)"
                    r"\s+(?:együttes\s+)?rendelet")
RE_RES = re.compile(r"(\d{1,4})/(\d{4})\.\s*(?:\(\s*[IVX]+\.\s*\d{1,2}\.\s*\)\s*)?"
                    r"(Korm\.|OGY|KE|ME|AB|OVB|NVB)\s+határozat")
RE_SELF = re.compile(r"(?<![" + W + r"])(?:[Ee]z a|[Ee]|[Ee]zen)\s+(törvény|rendelet|határozat|utasítás)"
                     r"(?![" + W + r"])")
RE_ALAP = re.compile(r"(?<![" + W + r"])Alaptörvény(?![" + W + r"]*\s+(?:módosítás))")
RE_DEF = re.compile(r"\(\s*a\s+továbbiakban\s*:\s*([^()\n]{1,40}?)\s*\)")
# an annex heading of the amending instrument ("1. melléklet a 141/2024. (VI. 28.) Korm. rendelethez")
RE_ANNEX_HEAD = re.compile(r"(?m)^[ \t]*(?:\d+\.\s+(?:számú\s+)?)?[Mm]elléklet\s+(?:a|az)\s+[^\n]{0,160}?"
                           r"(?:törvény|rendelet|határozat|utasítás)(?:hez|höz|hoz)\b")

FORMULAS = [("helyébe", "REPLACE"), ("helyében", "REPLACE"), ("hatályát veszt", "REPEAL"),
            ("hatályukat veszt", "REPEAL"), ("egészül ki", "INSERT"), ("egészülnek ki", "INSERT"),
            ("elhagyásra kerül", "OMIT"), ("számozása", "RENUMBER")]

TREATY_MARK = re.compile(
    r"(?:szövege|fordítása|szövegét|szövegei|szövegű)\s+(?:magyar\s+nyelven\s+)?(?:a\s+)?következők?\s*:"
    r"|(?:szövege|fordítása)\s+magyar\s+nyelven\s*:"
    r"|hiteles\s+[" + LC + r"]+\s+nyelvű\s+szövege\s+és\s+(?:hivatalos\s+)?magyar\s+nyelvű\s+fordítása")
RE_SECTION_LINE = re.compile(r"(?m)^[ \t]*\d+(?:/[A-Z])?\.\s*§")

# a list or unit label at the start of a line
RE_LABEL = re.compile(r"[ \t]*(?:\d{1,3}(?:/[A-Z])?\.\s*§|\(\d{1,3}[a-z]?\)|(?:\d{1,3}[a-z]?\.){1,6}(?=\s)(?!\s+évi)"
                      r"|[a-z]{1,3}\)|[A-Z]\)|[IVX]{1,5}\.(?=\s))")
RE_TOP = re.compile(r"[ \t]*(?:\d{1,3}(?:/[A-Z])?\.\s*§|\(\d{1,3}[a-z]?\))")

TABLE = re.compile(r"(?<![" + W + r"])(?:táblázat[" + LC + r"]*|sor(?:a|ai|ában|aiban|ával|aival|ral|okkal|ok|át|ait"
                   r"|ra|ba|ban|on|ának|ainak|szám[" + LC + r"]*)?|mező[" + LC + r"]*|oszlop[" + LC + r"]*|cell[" + LC + r"]*"
                   r"|rovat[" + LC + r"]*|[A-Z]{1,2}:\d+)(?![" + W + r"])")
RENUM = re.compile(r"számozás|jelölése\s+[^.]{0,80}(?:változik|módosul)|(?:helyett|-ra|-re)\s+[^.]{0,40}jelöl")
NONLAW = re.compile(r"^(?:A|Az)\s+(Stratégi\w*|Program\w*|Terv\w*|Szabályzat\w*|Alapító\s+[Oo]kirat\w*|"
                    r"Alapszabály\w*|Koncepció\w*|Ügyrend\w*|Cselekvési\s+[Tt]erv\w*|Akcióterv\w*|"
                    r"Intézkedési\s+[Tt]erv\w*|Keretprogram\w*|Irányelv\w*|Módszertan\w*|Kézikönyv\w*|"
                    r"Útmutató\w*|Szerződés\w*|Megállapodás\w*|Alapokmány\w*)(?![" + W + r"])")
PROSE_REPEAL_NOUN = re.compile(
    r"(?<![" + W + r"])(engedély|megbízás|kijelölés|szerződés|nyilatkozat|meghatalmazás|igazolás|bizonyítvány|"
    r"tanúsítvány|kártya|regisztráció|nyilvántartásba vétel|hozzájárulás|jóváhagyás|kinevezés|döntés|végzés|"
    r"kérelem|ajánlat|jogosultság|felhatalmazás|minősítés|akkreditáció|elismerés|tagság|megállapodás|"
    r"határozat|okirat|bejelentés|kötelezettségvállalás|garancia|kezesség|biztosítás|megbízatás|igazolvány|"
    r"utasítás|rendelkezés|ítélet|jegyzék|terv|program)[" + LC + r"]*(?![" + W + r"])")
UNIT_WORDS = re.compile(r"§|bekezdés|(?<![" + W + r"])pont|alpont|mondat|melléklet|alcím|fejezet|(?<![" + W + r"])rész"
                        r"|(?<![" + W + r"])cím[" + LC + r"]*")


RE_LBL1 = r"\d{1,4}(?:/[A-Za-z]|[a-z])?\."  # one numbered point label ("8.", "7/b.", "158a.")
RE_LBLN = r"\d{1,4}(?:/[A-Za-z]|[a-z])?\.?"  # a later label of a list or range ("777–781.")


def annex_address(addr):
    """None: no annex address; True: an annex address the kernel records (the whole annex, a
    numbered point, a lettered sub-point of it, text in them); False: an annex division it
    cannot address (decimal points, parts, chapters, titles, named or lettered divisions)."""
    # an annex heading of the amending instrument glued to the clause is not an address
    addr = re.sub(r"(?:\d+\.\s+(?:számú\s+)?)?[Mm]elléklet\s+(?:a|az)\s+[^„”]{0,160}?(?:törvény|rendelet|határozat|"
                  r"utasítás)(?:hez|höz|hoz)\b", " ", addr)
    m = re.search(r"(?<![" + W + r"])[Mm]ellékle\w*", addr)
    if not m:
        return None
    tail = re.sub(r"„[^”]*”", " Q ", addr[m.end():])
    # the inserted units ("a következő 5. ponttal", "a 158. pontot követően")
    ins = re.findall(r"következő\s+(.{0,60}?)\s*(?:ponttal|pontokkal|alponttal|alpontokkal|melléklettel)", tail)
    for x in ins:
        if not re.fullmatch(r"\s*(?:" + RE_LBL1 + r"(?:\s*(?:és|–|-|,)\s*" + RE_LBLN + r")*|[a-z]{1,2}\)(?:\s*(?:és|–|-|,)\s*[a-z]{1,2}\))*)?\s*", x):
            return False
    tail = re.sub(r"(?:a|az)\s+következő\s+.{0,60}?(?:ponttal|pontokkal|alponttal|alpontokkal|rendelkezéssel|"
                  r"rendelkezésekkel|szövegrésszel|szöveggel)", " ", tail)
    tail = re.sub(r"(?:a|az)\s+(?:" + RE_LBL1 + r"|[a-z]{1,2}\))\s*(?:pontot|alpontot|pontját|alpontját)\s+"
                  r"(?:követően|megelőzően)", " ", tail)
    ok = re.fullmatch(r"\s*(?:(?:a|az)\s+)?(?:(?:" + RE_LBL1 + r"(?:\s*(?:és|–|-|,)\s*" + RE_LBLN + r")*)\s*pont\w*"
                      r"(?:\s*[a-z]{1,2}\)(?:\s*(?:és|–|-|,)\s*[a-z]{1,2}\))*\s*alpont\w*)?)?"
                      r"\s*(?:(?:a|az)\s+)?(?:Q\s*(?:(?:és|,)\s*(?:(?:a|az)\s+)?Q\s*)*szövegrész\w*)?\s*"
                      r"(?:(?:a|az)\s+)?(?:nyitó|záró|bevezető)?\s*(?:szövegrész\w*)?\s*(?:,|és)?\s*", tail)
    return bool(ok)


class Text:
    """One instrument's view: str with byte offsets, quotation depth, structure."""

    def __init__(self, raw):
        self.raw = raw
        self.s = raw.decode("utf-8", "surrogateescape")
        off, acc = [], 0
        for ch in self.s:
            off.append(acc)
            acc += len(ch.encode("utf-8", "surrogateescape"))
        self.off = off
        d, depth = [], 0
        for ch in self.s:
            if ch == "„":
                depth += 1
                d.append(depth)
            elif ch == "”":
                d.append(depth)
                if depth:
                    depth -= 1
            else:
                d.append(depth)
        self.depth = d
        self.line_starts = [0] + [m.end() for m in re.finditer("\n", self.s)]

    def char(self, byte):
        i = bisect.bisect_left(self.off, byte)
        return i if i < len(self.off) and self.off[i] == byte else None

    def line_of(self, i):
        return bisect.bisect_right(self.line_starts, i) - 1


def designations(text, a, b, own_key, defs):
    """(key, basis, char) of every designation in text.s[a:b] at quotation depth 0."""
    s, dep = text.s, text.depth
    out = []

    def ok(m):
        return dep[m.start()] == 0 if m.start() < len(dep) else False

    seg = s[a:b]
    for m in RE_ACT.finditer(seg):
        if ok_at(text, a + m.start()) and not heading_suffix(s, a + m.end()):
            out.append(("TV/%s/%d" % (m.group(1), roman(m.group(2))), "designation", a + m.start()))
    for m in RE_DEC.finditer(seg):
        if ok_at(text, a + m.start()) and not heading_suffix(s, a + m.end()):
            iss = "KORM" if m.group(3) == "Korm." else strip_accents(m.group(3)).upper().replace("–", "-")
            out.append(("R/%s/%s/%s" % (m.group(2), iss, int(m.group(1))), "designation", a + m.start()))
    for m in RE_RES.finditer(seg):
        if ok_at(text, a + m.start()) and not heading_suffix(s, a + m.end()):
            iss = "KORM" if m.group(3) == "Korm." else m.group(3)
            out.append(("H/%s/%s/%s" % (m.group(2), iss, int(m.group(1))), "designation", a + m.start()))
    out = [x for x in out if x[0] != own_key]  # its own heading or title, not a target
    for m in RE_ALAP.finditer(seg):
        if ok_at(text, a + m.start()):
            out.append(("ALAPTV", "designation", a + m.start()))
    for m in RE_SELF.finditer(seg):
        if ok_at(text, a + m.start()):
            out.append((own_key, "self", a + m.start()))
    for name, lst in defs.items():
        for m in re.finditer(r"(?<![" + W + r"0-9.])" + re.escape(name) + r"(?![" + W + r"0-9])", seg):
            p = a + m.start()
            if not ok_at(text, p):
                continue
            if any(dp <= p < de for dp, de, _ in lst):
                continue  # the definition itself
            before = [k for dp, de, k in lst if de <= p]
            keys = [before[-1]] if before else sorted({k for _, _, k in lst})
            for k in keys:
                out.append((k, "short_name", p))
    del ok
    return out


def ok_at(text, p):
    return p < len(text.depth) and text.depth[p] == 0


def heading_suffix(s, e):
    # "… rendelethez" (an annex heading naming the amending instrument)
    return s[e:e + 3] in ("hez", "höz", "hoz")


def own_definitions(text, own_key):
    """short name -> [(def_start, def_end, key)] from "(a továbbiakban: X)" at depth 0."""
    defs = collections.defaultdict(list)
    s = text.s
    for m in RE_DEF.finditer(s):
        if not ok_at(text, m.start()):
            continue
        names = [x.strip() for x in re.split(r"\s+és\s+|,\s*", m.group(1))]
        lo = max(0, m.start() - 500)
        cands = designations(text, lo, m.start(), own_key, {})
        cands = [c for c in cands if c[1] == "designation"]
        if not cands:
            continue
        key = max(cands, key=lambda c: c[2])[0]
        for nm in names:
            if 1 <= len(nm) <= 30 and nm[0].isupper():
                defs[nm].append((m.start(), m.end(), key))
    return defs


def clause_bounds(text, i):
    """The instruction clause around char i: from the line that starts its unit or list item
    (or the sentence) to the end of its line group."""
    s, dep = text.s, text.depth
    ln = text.line_of(i)
    start = text.line_starts[ln]
    # walk back lines while the current line is a continuation (no label after a finished line)
    k = ln
    while k > 0 and i - text.line_starts[k] < 3000:
        ls = text.line_starts[k]
        prev_end = text.line_starts[k] - 1
        prev = s[text.line_starts[k - 1]:prev_end].rstrip()
        if dep[ls] == 0 and RE_LABEL.match(s, ls) and (not prev or prev[-1] in ".:;,”)"):
            break
        if dep[ls] == 0 and prev and prev[-1] in ".:" and dep[max(prev_end - 1, 0)] == 0 and \
                s[ls:ls + 1].isupper():
            break
        k -= 1
    base = start = text.line_starts[k]
    # a sentence end inside the span (". Az …") starts the clause later
    # (a lower-case word: "veszti. Az …"; not a short name such as "Stabtv. Mellékletének")
    for m in re.finditer(r"(?<![" + W + r"0-9.])[" + LC + r"]+\.\s+(?=[" + UC + r"])", s[base:i]):
        if dep[base + m.start()] == 0:
            start = base + m.end()
    # end: the first depth-0 ".", ":" or ";" that ends a line after i, at most 1500 chars
    end = min(len(s), i + 1500)
    for m in re.finditer(r"[.:;](?=\s*\n)", s[i:end]):
        if dep[i + m.start()] == 0:
            end = i + m.end()
            break
    return start, end


def lead_bounds(text, start):
    """The lead of a list item (the nearest earlier line with a label of a higher kind: a
    numbered point or a section/paragraph for a lettered item, a section/paragraph for a
    numbered one), and the enclosing section."""
    s, dep = text.s, text.depth
    ln = text.line_of(start)
    own = s[start:start + 12]
    letter = bool(re.match(r"[ \t]*[a-z]{1,3}\)", own))
    lead = None
    sect = None
    k = ln - 1
    while k >= 0 and start - text.line_starts[k] < 8000:
        ls = text.line_starts[k]
        if dep[ls] == 0:
            line = s[ls:ls + 40]
            top = RE_TOP.match(s, ls)
            numbered = re.match(r"[ \t]*\d{1,3}\.(?:\s|[" + UC + r"])", line) and not re.match(r"[ \t]*\d{1,3}\.\s*§", line)
            if lead is None and (top or (letter and numbered)):
                lead = (ls, start)
            if re.match(r"[ \t]*\d{1,3}(?:/[A-Z])?\.\s*§", line):
                sect = (ls, start)
                break
        k -= 1
    return lead, sect


class Instrument:
    def __init__(self, key, kind, raw):
        self.key, self.kind = key, kind
        self.text = Text(raw)
        self.defs = own_definitions(self.text, key)
        s = self.text.s
        m = re.search(r"(?m)^[ \t]*1\.\s*§", s)
        head = s[:m.start() if m and m.start() < 6000 else 6000]
        self.promulgation = bool(re.search(r"kihirdetés\w*", head))
        self.treaty = []
        if self.promulgation:
            for m in TREATY_MARK.finditer(s):
                if not ok_at(self.text, m.start()):
                    continue
                nxt = RE_SECTION_LINE.search(s, m.end())
                self.treaty.append((m.end(), nxt.start() if nxt else len(s)))
        m = RE_ANNEX_HEAD.search(s)
        self.annex_start = m.start() if m else None
        if self.promulgation and self.annex_start is not None and re.search(
                r"(?:szöveg\w*|fordítás\w*)[^;]{0,160}?melléklet\w*\s+tartalmazz?(?:a|ák)", s[:self.annex_start]):
            # a promulgation whose annexes hold the treaty's text ("… hiteles magyar nyelvű
            # szövegét a 2. melléklet tartalmazza")
            self.treaty.append((self.annex_start, len(s)))
        self.reasoning = None
        if key.startswith("H/") and key.split("/")[2] in ("AB", "OVB", "NVB"):
            m = re.search(r"(?m)^[ \t]*(?:Indokolás|INDOKOLÁS|I\s*n\s*d\s*o\s*k\s*o\s*l\s*á\s*s)[ \t]*$", s)
            self.reasoning = m.start() if m else None

    def in_treaty(self, i):
        return any(a <= i < b for a, b in self.treaty)


def formula_at(s, i):
    low = s[i:i + 20].lower()
    for w, op in FORMULAS:
        if low.startswith(w):
            return op
    return None


def classify(ins, i, own_key):
    """(class, reason, targets, basis, clause) for the formula at char i."""
    t, s = ins.text, ins.text.s
    op = formula_at(s, i)
    if op is None:
        return 5, "position_mismatch", ["unknown"], "none", s[max(0, i - 80):i + 80], op
    a, b = clause_bounds(t, i)
    clause = s[a:b]
    pre = s[a:i]
    post = s[i:b]
    flat = re.sub(r"\s+", " ", clause)
    after = re.sub(r"\s+", " ", s[i:i + 120])
    # targets: before the formula; for a repeal that leads its list, after it (to the list end)
    tg = designations(t, a, i, own_key, ins.defs)
    basis = "clause"
    if op == "REPEAL" and not [x for x in tg if x[1] != "self"]:
        end = b
        if s[i:b].rstrip().endswith(":") or re.match(r"hatály\w+\s+veszt\w*\s*:?\s*$", s[i:b].strip(), re.I) or \
                re.match(r"\s*\n[ \t]*(?:a\)|1\.\s)", s[b:b + 12]):
            # the list after the lead: to the next section/paragraph line, at most 6000 chars
            e2 = min(len(s), b + 6000)
            m = re.compile(r"(?m)^[ \t]*(?:\d{1,3}(?:/[A-Z])?\.\s*§|\(\d{1,3}[a-z]?\))").search(s, b, e2)
            end = m.start() if m else e2
        tg = tg + designations(t, i, end, own_key, ins.defs)
        if end != b:
            flat = re.sub(r"\s+", " ", s[a:end])
    lead_text = ""
    if not tg:
        lead, sect = lead_bounds(t, a)
        if lead:
            lead_text = s[lead[0]:min(lead[1], lead[0] + 1500)]
            tg = designations(t, lead[0], min(lead[1], lead[0] + 1500), own_key, ins.defs)
            basis = "list_lead"
        if not tg and sect and sect != lead:
            tg = designations(t, sect[0], min(sect[1], sect[0] + 1500), own_key, ins.defs)
            basis = "enclosing_section"
    keys = []
    for k, why, p in sorted(tg, key=lambda x: x[2]):
        if k not in keys:
            keys.append(k)
    nonself = [k for k in keys if k != own_key]
    only_self = bool(keys) and not nonself

    # ---- class 1: positive rules only
    if ins.in_treaty(i):
        return 1, "treaty_text", [], basis, flat, op
    # the clause's own unit label ("10. § (1)", "(2)", "a)") is not an address
    pre_body = re.sub(r"^\s*(?:\d{1,3}(?:/[A-Z])?\.\s*§\s*)?(?:\(\d{1,3}[a-z]?\)\s*)?(?:[a-z]{1,3}\)\s*)?", "", pre)
    unitless_pre = not re.search(r"„|”|§|bekezdés|(?<![" + W + r"])(?:al)?pont|mellékle|szövegrész|(?<![" + W + r"])cím|"
                                 r"fejezet|mondat", pre_body, re.I)
    bare_pre = unitless_pre and not re.search(r"\d{4}\.\s+évi|/\d{4}\.", pre) and \
        not [x for x in designations(t, a, i, own_key, ins.defs) if x[1] != "self"]
    if op == "REPLACE" and unitless_pre and re.match(r"helyébe\s+lépő", after):
        # a participle ("a pénzbüntetés helyébe lépő szabadságvesztés") never instructs
        return 1, "prose_succession", [], basis, flat, op
    listing = bool(re.search(r"alábbi|:\s*$", flat))  # a payload or list follows: never prose
    if op == "REPLACE" and bare_pre and not listing and \
            not re.search(r"„|következő|szöveg|rendelkezés", s[i:min(b, i + 300)]):
        # "az NMH helyébe az OTH lép": succession or substitution in a rule, no unit, no text
        return 1, "prose_succession", [], basis, flat, op
    if op == "INSERT" and bare_pre and not listing and not re.search(r"„|következő", flat) and \
            not re.search(r"(§-sal|ponttal|bekezdéssel|alponttal|mondattal|melléklettel|alcímmel|szövegrésszel)", flat):
        return 1, "prose_extension", [], basis, flat, op
    if op == "REPLACE":
        if re.match(r"helyébe\s+(lépő|lépett|lépve|jogutódként|lépnek\s+be|lépő\w+)", after) and \
                not re.search(r"szövegrész|szöveg\s+lép|rendelkezés|következő", flat):
            return 1, "prose_succession", [], basis, flat, op
        if re.search(r"jogutód", flat) and not re.search(r"szövegrész|„|következő|rendelkezés|§|melléklet", flat):
            return 1, "prose_succession", [], basis, flat, op
    if op == "REPEAL":
        if re.match(r"hatály\w+\s+(vesztett|vesztő|vesztését|vesztéséig|vesztésének|vesztésével)", after, re.I) and \
                not re.match(r"hatály\w+\s+vesztett\s*[.,;]", after, re.I):
            return 1, "prose_participle", [], basis, flat, op
        if re.search(r"megállapítja,?\s+hogy", flat) and re.match(r"hatály\w+\s+vesztett", after, re.I):
            return 1, "declaratory_past", keys, basis, flat, op
        if not keys and not UNIT_WORDS.search(pre) and not re.search(r"\d{4}\.\s+évi|/\d{4}\.", flat) and \
                PROSE_REPEAL_NOUN.search(pre) and re.search(r"(?<![" + W + r"])(ha|amennyiben|abban az esetben|napján|"
                                                           r"esetén|elteltével|napjával|időpontjában)(?![" + W + r"])", flat):
            return 1, "prose_legal_effect", [], basis, flat, op
    if ins.reasoning is not None and i >= ins.reasoning:
        # the reasoning of a court or election-body decision: it describes law, it does not amend
        return 1, "decision_reasoning", [], basis, flat, op
    if only_self and op in ("REPEAL", "REPLACE", "INSERT") and basis == "clause":
        return 1, "own_provision", [own_key], basis, flat, op

    # ---- the construction
    tkeys = nonself or keys
    res_target = [k for k in tkeys if k.startswith("H/")]
    nonnorm_target = [k for k in res_target if k.split("/")[2] not in ("OGY", "AB")]
    amending_res = ins.key.startswith("H/") and ins.key.split("/")[2] not in ("OGY", "AB", "OVB", "NVB")
    addr = pre if op != "REPEAL" else flat
    whole = flat
    if op == "RENUMBER" or RENUM.search(whole):
        if op == "RENUMBER" and not re.search(r"változik|módosul|helyébe|helyett|lép", whole):
            return 5, "renumber_unclear", tkeys or ["unknown"], basis, flat, op
        return 4, "renumbering", tkeys or ["unknown"], basis, flat, op
    if TABLE.search(whole):
        return 4, "table", tkeys or ["unknown"], basis, flat, op
    if re.search(r"jogcím\w*|előirányzat\w*", pre) and re.search(r"(?<![" + W + r"])(?:fejezet|cím|alcím)\w*", pre):
        # the appropriation structure of a budget act's annexes (chapter, title, heading group)
        return 4, "budget_structure", tkeys or ["unknown"], basis, flat, op
    if nonnorm_target or amending_res:
        # amendments of Government, President, PM and ministerial resolutions: the pipeline
        # excludes them (run3: no record from such an instrument, two whole repeals of one)
        if amending_res and not nonnorm_target:
            # such a resolution amends only resolutions and annexed documents; a law it names
            # is its legal basis, not its target
            tk = res_target or ["unknown"]
        else:
            tk = tkeys
        return 4, "nonnormative_resolution", tk, basis, flat, op
    unit_in_addr = bool(re.search(r"pont|alpont|§|melléklet|bekezdés|alcím|fejezet|mondat", addr))
    if res_target and re.search(r"(?<![" + W + r"])pont", addr) and "§" not in addr and "melléklet" not in addr:
        return 4, "resolution_point", tkeys, basis, flat, op
    if NONLAW.search(clause.strip()) or re.search(r"(?<![" + W + r"])(Stratégia|Szabályzat|Alapító\s+Okirat|Program)"
                                                   r"(?![" + W + r"])\s+[\d.]*\s*(?:pont|alcím|fejezet)", flat):
        return 4, "non_law_document", tkeys or ["unknown"], basis, flat, op
    atext = pre if (op != "REPEAL" or re.search(r"(?i)mellékle", pre)) else s[i:b]
    if basis == "list_lead" and lead_text and not re.search(r"(?i)mellékle", atext):
        atext = lead_text + " " + atext
    av = annex_address(atext)
    if av is False:
        return 4, "annex_division", tkeys or ["unknown"], basis, flat, op
    if "§" not in atext and re.search(r"(?<![\d.])\d{1,4}\.\d{1,4}\.", re.sub(r"„[^”]*”", " ", atext)):
        return 4, "annex_division", tkeys or ["unknown"], basis, flat, op
    # supported constructions
    supported = False
    if op == "REPLACE":
        if re.search(r"szövegrész|szöveg\s+lép|szövegrészek", flat) or \
                re.search(r"(rendelkezés|rendelkezések|pont|bekezdés|alpont|melléklet|mondat|§|alcím|cím|fejezet|"
                          r"szakasz|címe|szövegrész)\w*\s+lép", re.sub(r"„[^”]*”", "", flat)) or \
                re.search(r"helyébe\s+(?:a|az)\s+(?:e|jelen)\s+(?:törvény|rendelet)", flat):
            supported = bool(unit_in_addr or re.search(r"szövegrész|szöveg\b|cím", flat))
    elif op == "INSERT":
        if re.search(r"következő\s+[^:„”]{0,60}?(§-sal|§-okkal|ponttal|pontokkal|bekezdéssel|bekezdésekkel|"
                     r"alponttal|alpontokkal|mondattal|mondatokkal|melléklettel|mellékletekkel|alcímmel|alcímekkel|"
                     r"fejezettel|fejezetekkel|résszel|részekkel|címmel|szövegrésszel|szakasszal|"
                     r"rendelkezéssel|rendelkezésekkel|szöveggel)", flat) or \
                re.search(r"(?<![" + W + r"])(§-sal|ponttal|bekezdéssel|alponttal|mondattal|melléklettel|alcímmel|"
                          r"szövegrésszel|rendelkezéssel)", flat):
            supported = True
    elif op == "REPEAL":
        if unit_in_addr or keys:
            supported = True
    elif op == "OMIT":
        supported = bool(re.search(r"szövegrész|szöveg", flat))
    if supported:
        if not tkeys:
            return 6, "target_unknown", ["unknown"], "none", flat, op
        if basis == "enclosing_section" or basis == "list_lead":
            return 3, "missed:" + op.lower() + ":" + basis, tkeys, basis, flat, op
        return 3, "missed:" + op.lower(), tkeys, basis, flat, op
    return 5, "construction_unclear:" + op.lower(), tkeys or ["unknown"], basis if tkeys else "none", flat, op


def read_positions(path):
    acc, pos = {}, collections.defaultdict(list)
    for line in open(path, encoding="utf-8"):
        x = json.loads(line)
        if "instrument_account" in x:
            acc[x["file"]] = x
        elif "uncovered_formula" in x:
            pos[x["file"]].append(x)
    return acc, pos


def read_run(path):
    accounts, touches = {}, collections.defaultdict(set)
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.startswith('{"instrument_account"'):
                x = json.loads(line)
                accounts[x["file"]] = x
            elif line.startswith('{"ids"'):
                x = json.loads(line)
                for tg in x.get("targets") or []:
                    tg = tg.get("from", "") if isinstance(tg, dict) else tg
                    k = tg.split(" ")[0]
                    if k:
                        touches[x["file"]].add(k)
    return accounts, touches


def do_classify(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    views = Path(a.views) / "mk/instruments"
    idx = {}
    for line in open(views / "index.jsonl", encoding="utf-8"):
        r = json.loads(line)
        if r.get("key") and r.get("file"):
            idx[r["file"]] = r
    pacc, pos = read_positions(a.positions)
    accounts, touches = read_run(a.records)
    # the positions must reproduce the run's accounts exactly
    bad = []
    for f, x in accounts.items():
        u = x["instrument_account"]["uncovered"]
        if u and (f not in pacc or pacc[f]["instrument_account"] != x["instrument_account"] or len(pos[f]) != u):
            bad.append(f)
    if bad:
        sys.exit("positions disagree with the run's accounts for %d instruments (e.g. %s)" % (len(bad), bad[:3]))
    lines = []
    for f in sorted(pos):
        r = idx[f]
        ins = Instrument(r["key"], r["kind"], (views / f).read_bytes())
        for x in pos[f]:
            p = x["uncovered_formula"]["pos"]
            ci = ins.text.char(p)
            if ci is None:
                cl, why, tk, basis, flat, op = 5, "position_mismatch", ["unknown"], "none", "", None
            else:
                cl, why, tk, basis, flat, op = classify(ins, ci, r["key"])
            if cl in RESTRICTS and not tk:
                tk = ["unknown"]
            lines.append({"amending": r["key"], "file": f, "kind": r["kind"], "pos": p,
                          "issue_pos": x["uncovered_formula"]["issue_pos"], "formula": op,
                          "class": cl, "class_name": CLASSES[cl], "reason": why, "targets": tk,
                          "target_basis": basis, "restricts": cl in RESTRICTS,
                          "in_amending_annex": ins.annex_start is not None and ci is not None and ci >= ins.annex_start,
                          "clause": flat[:600]})
    with open(out / "reconstruction-dependencies.jsonl", "w", encoding="utf-8") as fo:
        for l in lines:
            fo.write(json.dumps(l, ensure_ascii=False) + "\n")
    # per target
    tgt = collections.defaultdict(lambda: {"lines": 0, "by_class": collections.Counter(), "amending": set()})
    unknown = {}
    for l in lines:
        if not l["restricts"]:
            continue
        if l["targets"] == ["unknown"]:
            u = unknown.setdefault(l["amending"] + "\t" + l["file"], {"amending": l["amending"], "file": l["file"],
                                                                      "lines": 0, "by_class": collections.Counter()})
            u["lines"] += 1
            u["by_class"][str(l["class"])] += 1
            continue
        for k in l["targets"]:
            e = tgt[k]
            e["lines"] += 1
            e["by_class"][str(l["class"])] += 1
            e["amending"].add(l["amending"])
    for u in unknown.values():
        u["touches"] = sorted(touches.get(u["file"], ()))
    # unknown lines that may affect each target: through the amending instrument's other records
    may = collections.defaultdict(lambda: {"lines": 0, "by_class": collections.Counter(), "amending": set()})
    for u in unknown.values():
        for k in u["touches"]:
            m = may[k]
            m["lines"] += u["lines"]
            m["by_class"].update(u["by_class"])
            m["amending"].add(u["amending"])
    keys = set(tgt) | set(may)
    targets = {}
    for k in sorted(keys):
        e, m = tgt.get(k), may.get(k)
        targets[k] = {"named_lines": e["lines"] if e else 0,
                      "named_by_class": dict(e["by_class"]) if e else {},
                      "named_amending": len(e["amending"]) if e else 0,
                      "unknown_lines_of_amending": m["lines"] if m else 0,
                      "unknown_by_class": dict(m["by_class"]) if m else {},
                      "unknown_amending": len(m["amending"]) if m else 0,
                      "total_lines": (e["lines"] if e else 0) + (m["lines"] if m else 0)}
    json.dump({"contract": "no claim of complete reconstruction of a target may ignore restricting lines naming it, "
                           "or restricting 'unknown' lines of an amending instrument whose other records touch it",
               "targets": targets,
               "unknown_by_instrument": sorted(({**u, "by_class": dict(u["by_class"])} for u in unknown.values()),
                                               key=lambda u: -u["lines"])},
              open(out / "targets.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # summary
    covered = sum(x["instrument_account"]["covered"] for x in accounts.values())
    own = sum(x["instrument_account"]["own"] for x in accounts.values())
    formulas = sum(x["instrument_account"]["formulas"] for x in accounts.values())
    per = {}
    for c in CLASSES:
        ls = [l for l in lines if l["class"] == c]
        tk = {k for l in ls for k in l["targets"] if k != "unknown"}
        per[c] = {"name": CLASSES[c], "occurrences": len(ls), "instruments": len({l["file"] for l in ls}),
                  "targets_named": len(tk), "unknown_target_lines": sum(1 for l in ls if l["targets"] == ["unknown"]),
                  "reasons": dict(collections.Counter(l["reason"].split(":")[0] + (":" + l["reason"].split(":")[1]
                                                                                   if ":" in l["reason"] else "")
                                                      for l in ls).most_common())}
    per[2] = {"name": CLASSES[2], "occurrences": covered,
              "instruments": sum(1 for x in accounts.values() if x["instrument_account"]["covered"]),
              "note": "covered by a record's carrier or opening words (the run's accounts); not re-adjudicated"}
    summ = {"formulas": formulas, "covered": covered, "own_lifecycle_kernel": own,
            "uncovered": len(lines), "instruments_uncovered": len(pos), "classes": per,
            "restricting_lines": sum(1 for l in lines if l["restricts"]),
            "targets_named": len(tgt), "amending_with_unknown": len(unknown)}
    json.dump(summ, open(out / "summary.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in summ.items() if k != "classes"}, ensure_ascii=False))
    for c in sorted(per):
        print(c, per[c]["name"], per[c]["occurrences"], per[c]["instruments"], per[c].get("targets_named"),
              per[c].get("reasons"))


def do_sample(a):
    out = Path(a.out)
    lines = [json.loads(l) for l in open(out / "reconstruction-dependencies.jsonl", encoding="utf-8")]
    strata = collections.defaultdict(list)
    for n, l in enumerate(lines):
        strata[(l["class"], l["reason"].split(":")[0])].append(n)
    rng = random.Random(a.seed)
    # per class a budget (a fifth of n for each restricting minority class and class 1, the
    # rest for class 4, the largest), so that each class's precision is measured; within a
    # class three per reason (all of a smaller one) and the rest in proportion to size
    classes = sorted({c for c, _ in strata})
    share = {c: a.n // 6 for c in classes}
    if 4 in share:
        share[4] = a.n - sum(v for c, v in share.items() if c != 4)
    pick = []
    for c in classes:
        ks = sorted((k for k in strata if k[0] == c), key=str)
        size = sum(len(strata[k]) for k in ks)
        rest = max(0, share[c] - sum(min(3, len(strata[k])) for k in ks))
        for k in ks:
            ids = strata[k]
            q = min(3, len(ids)) + int(rest * len(ids) / size)
            pick += rng.sample(ids, min(q, len(ids)))
    rng.shuffle(pick)
    with open(out / "sample.jsonl", "w", encoding="utf-8") as fo:
        for n in pick:
            l = lines[n]
            fo.write(json.dumps({"id": n, "stratum": "%d:%s" % (l["class"], l["reason"].split(":")[0]), **l},
                                ensure_ascii=False) + "\n")
    print("sample", len(pick), "strata", len(strata))


def do_score(a):
    out = Path(a.out)
    # the sample's occurrences, with the CURRENT classification (line ids are stable: the lines
    # follow the positions file's order)
    cur = [json.loads(l) for l in open(out / "reconstruction-dependencies.jsonl", encoding="utf-8")]
    smp = {}
    for l in open(out / "sample.jsonl", encoding="utf-8"):
        x = json.loads(l)
        c = cur[x["id"]]
        if (c["file"], c["pos"]) != (x["file"], x["pos"]):
            sys.exit("sample id %d no longer names the same occurrence" % x["id"])
        smp[x["id"]] = c
    adj = {}
    for l in open(a.adjudicated, encoding="utf-8"):
        x = json.loads(l)
        adj[x["id"]] = x
    missing = sorted(set(smp) - set(adj))
    if missing:
        sys.exit("unadjudicated sample ids: %s" % missing[:10])
    conf = collections.Counter()
    tgt_ok = collections.Counter()
    for i, s in smp.items():
        conf[(s["class"], adj[i]["class"])] += 1
        if "targets_ok" in adj[i]:
            tgt_ok[(s["class"], bool(adj[i]["targets_ok"]))] += 1
    res = {"n": len(smp), "per_class": {}, "confusion": {}}
    for c in sorted({k[0] for k in conf}):
        n = sum(v for k, v in conf.items() if k[0] == c)
        res["per_class"][c] = {"name": CLASSES[c], "n": n, "correct": conf[(c, c)],
                               "precision": round(conf[(c, c)] / n, 3) if n else None,
                               "targets_ok": tgt_ok[(c, True)], "targets_wrong": tgt_ok[(c, False)]}
    for (p, t), v in sorted(conf.items()):
        res["confusion"]["%d->%d" % (p, t)] = v
    # the fail-closed direction: a restricting truth classified 1 (would hide a real instruction)
    res["hidden_instructions"] = sum(v for (p, t), v in conf.items() if p == 1 and t in RESTRICTS)
    res["overstated_restrictions"] = sum(v for (p, t), v in conf.items() if p in RESTRICTS and t == 1)
    json.dump(res, open(Path(a.score_out) if a.score_out else out / "score.json", "w", encoding="utf-8"), indent=1,
              ensure_ascii=False)
    print(json.dumps(res, indent=1, ensure_ascii=False))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("classify")
    c.add_argument("--positions", required=True)
    c.add_argument("--records", required=True)
    c.add_argument("--views", required=True)
    c.add_argument("--out", required=True)
    s = sub.add_parser("sample")
    s.add_argument("--out", required=True)
    s.add_argument("--n", type=int, default=150)
    s.add_argument("--seed", type=int, default=20261218)
    r = sub.add_parser("score")
    r.add_argument("--out", required=True)
    r.add_argument("--adjudicated", required=True)
    r.add_argument("--score-out", help="where to write the score (default OUT_DIR/score.json)")
    a = ap.parse_args()
    {"classify": do_classify, "sample": do_sample, "score": do_score}[a.cmd](a)


if __name__ == "__main__":
    main()
