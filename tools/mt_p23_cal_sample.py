#!/usr/bin/env python3
"""Experimental A3, Phase 2.3: per-issue layout calibration for payload-line ownership
(pre-registered in docs/a3/mt-p23-cal-preregistration.md; nothing here may change after the draw).

The question: can gazette layout, read from PDF coordinates, decide whether a line that follows
a list item's last line continues the item (the leaf owns it) or starts a new block (closing
words: the closer owns it)? Per issue, and for which issues.

**Frame.** For each population issue, `pdftotext -bbox-layout` of mk/pdf/ISSUE.pdf (every line
with its words' boxes, PDF points). Only quoted text is used (between „ and ”), never a page that
holds any line of a section of an amending act that names the Munka Törvénykönyve (the Mt.), nor
any line that the Phase 2.2 typography calibration used. A boundary is a pair of consecutive lines
(L, M) of one quotation on one page and column. The structure, never the layout, assigns its class:
- `W-item`: L and M lie inside one list item's text, between its label and its next sibling's
  label, with no label between (M continues the item);
- `W-para`: the same inside a paragraph without items;
- `O`: M is a line of a unit's opening words, between the unit's label line and its first item,
  whose successor sibling follows at the same column (M is the unit's, not the first item's);
- `B`: M begins with a label: the successor sibling of an earlier item or paragraph at the same
  column, or a first item whose successor follows (M starts a new block).

**Rule (three one-sided signals; parameters fixed here).** For a boundary (L, M):
- H, hyphen: L's last word ends with a hyphen (U+002D, U+00AD, U+2010) and M starts in lower
  case: M continues L's unit;
- I, indent: the issue's hanging indent h (estimated on the calibration split only) exists, and
  |xMin(M) - x0 - h| <= TOL_COL, where x0 is the reference item's label x: M is the item's;
- F, fill: slack = xR - xMax(L) - width(M's first word) >= G_FILL, where xR is the 75th
  percentile of xMax over the page column's lines with at least 6 words: M's first word would
  have fitted on L, so L ended by a hard break and M starts a new block.
F together with H or I is a conflict: no decision. Nothing else decides.

**Amendment 1** (docs/a3/mt-p23-cal-amendment-1.md, before the draw):
- E6: every page an A2c.6 audit packet names (records, instruments, matching, third reader) is
  excluded; only the packets' `pdf`, `pdf_pages` and `instrument` fields are read, and their page
  set must hash to A2C6_PAGES_SHA256;
- layout strata within an issue, from structure only (host instrument kind and annex, column
  count, page geometry); sampling, the hanging indent, admissibility and the frame-defect rule are
  per (issue, stratum), and a stratum whose sample cannot meet any signal's minima is refused
  unread;
- the score reports a geometry-disabled comparison (H only, and no layout) beside every verdict;
- `resolve` is the application rule: a layout decision counts only with agreeing independent
  structural corroboration; any conflict leaves the line uncertain with a typed blocker;
- `draw` refuses until the project lead's budget (BUDGET) is registered; `plan` reports frame
  sizes per stratum without the seed.

**Amendment 2** (docs/a3/mt-p23-cal-amendment-2.md, before the draw):
- every inspection log line is resolved through tools/mt_p23_exposure.py (incomplete lines through
  bound companion entries); an unresolved line refuses `plan` and `draw`; pages named by resolved
  entries are excluded (E4p);
- E7: every page of every instrument an A2c.6 re-adjudication packet names (reconstructed without
  outcomes; READJ_PAGES_SHA256);
- items carry their host instrument (`doc`); the score reports effective evidence by quotation,
  page and instrument, and simultaneous bounds over all qualification decisions;
- `plan` reports per (issue, stratum) the eligible and remaining frame, the roots and downstream
  provisions it could serve, the expected sample and cost, whether it can qualify, and ceilings;
- a stratum's caps are its own: unused capacity never moves to another stratum.

**Commands.**
  mt_p23_cal_sample.py plan  --data DATA --out DIR [--reference-a RUN --reference-c RUN]
  mt_p23_cal_sample.py draw  --data DATA --seed-file F --out DIR
  mt_p23_cal_sample.py score --data DATA --seed-file F --dir DIR --reading R1 --reading R2 [--reading R3]
  mt_p23_cal_sample.py --self-test
Python standard library only, plus the pdftotext binary (as tools/mt_p22_typography.py).
"""
import argparse
import hashlib
import json
import os
import random
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

VERSION = "cik-a3-p23-cal/3"
SEED_SHA256 = "e3f74cf182d5155f7143d60108cb6d6c4ec06a83270e74a4fd217f961a849a56"

# Population: the issues of the amending Acts behind the P4-payload-lines roots (W5 graph.json).
POPULATION = {
    "2012-080": "TV/2012/86", "2013-103": "TV/2013/103", "2013-222": "TV/2013/252",
    "2014-186": "TV/2014/102", "2015-041": "TV/2015/17", "2016-053": "TV/2016/23",
    "2019-210": "TV/2019/126", "2021-118": "TV/2021/79", "2022-211": "TV/2022/74",
}
EXCLUDED_ISSUES = {"2012-002"}  # the Mt. itself: every line used in Phase 2.2

# Rule parameters (points) and admissibility thresholds; fixed at registration.
TOL_COL = 1.5
HANG_MIN = 4.0
HANG_SHARE = 0.8
G_FILL = 6.0
XR_MIN_WORDS = 6
XR_MIN_LINES = 5
XR_PCT = 0.75
V_PITCH = 2.5
SAME_X = 0.5
LOOKAHEAD = 60
MAX_QUOTE_LINES = 600
PER_QUOTE_CAP = 4
# Amendment 1: caps per (issue, stratum), proposed; they bind only once BUDGET is registered.
CAPS = {"cal": {"W-item": 40, "W-para": 10, "O": 15, "B": 40},
        "held": {"W-item": 50, "W-para": 15, "O": 25, "B": 70}}
# The project lead's reading budget: None until registered by a later signed amendment, as
# {"scope": "target" | "all", "max_items": N}. `draw` refuses while it is None.
BUDGET = None
SCOPES = ("target", "all")
MIN = {"h_cal_witem": 30,
       "F": {"cal_cont": 30, "held_cont": 59, "held_correct": 5},
       "H": {"cal_b": 30, "held_b": 59, "held_correct": 5},
       "I": {"cal_o": 10, "held_o": 20, "held_ob": 59, "held_correct": 10}}
FRAME_DEFECT_MAX = 0.10
CLASSES = ("W-item", "W-para", "O", "B")
CONT = ("W-item", "W-para", "O")

# E6 (amendment 1): SHA-256 of the canonical page set {issue: [page, ...]} that the A2c.6 audit
# packets name (a2c6_pages).
A2C6_PAGES_SHA256 = "370df5a4e24d75bcb6f39356a6fc8cbce9ead43c0f9d3612a24f4626a1d8cf9e"
# E7 (amendment 2): SHA-256 of the canonical page set reconstructed for the A2c.6 re-adjudication
# packets (mt_p23_exposure.readjudication_page_set)
READJ_PAGES_SHA256 = "d394c8ded097b357f8764fdece7f33677da77789c584c6a5ae4c0f2c4aa4808b"
# Amendment 2: the simultaneous level over every qualification decision (signals x strata), and the
# int2 reference counts the plan's ceilings are stated against
ALPHA = 0.05
REFERENCE = {"A": {"determined": 405, "denominator": 510}, "C": {"determined": 416, "denominator": 513}}

SEALED = ("eval/a3/p23/heldout", "/njt/", "phase2/readers", "phase2/scores", "p21/eval", "eval-dev")

POINT = re.compile(r"^([a-z]{1,3})\)\s")
NUMBERED = re.compile(r"^(\d{1,3})\.\s(?!§)")
PARA = re.compile(r"^\((\d+[a-z]?)\)\s")
SECTION = re.compile(r"^(\d+(?:/[A-Z])?)\.\s*§")
LINE = re.compile(r'<line xMin="([0-9.]+)" yMin="([0-9.]+)" xMax="([0-9.]+)" yMax="([0-9.]+)">(.*?)</line>', re.S)
WORDC = re.compile(r'<word xMin="([0-9.]+)" yMin="([0-9.]+)" xMax="([0-9.]+)" yMax="([0-9.]+)">(.*?)</word>', re.S)
PAGEW = re.compile(r'^\s*width="([0-9.]+)"')
PAGEH = re.compile(r'^\s*width="[0-9.]+"\s+height="([0-9.]+)"')
# instrument headings outside quotations (amendment 1, strata): the heading ends its line (the
# title follows on the next), or its last word wraps to the next line
HEAD_ACT = re.compile(r"^(\d{4})\.\s*évi\s+([IVXLCDM]+)\.\s*törvény\s*$")
HEAD_OTHER = re.compile(r"^Az?\s.{0,120}?\d+/\d{4}\.\s*\([IVX]+\.\s*\d{1,2}\.\)\s.{0,80}?"
                        r"\b(rendelete|határozata|utasítása|végzése|közleménye)\s*$")
# an annex heading is the whole line "N. [számú] melléklet [a/az ...-hoz/-hez/-höz]" (amendment 2:
# a body line that merely starts with "N. számú melléklet ..." is not one)
HEAD_ANNEX = re.compile(r"^\d+\.\s*(?:számú\s+)?melléklet(?:\s+az?\s.*(?:hoz|hez|höz))?\s*$", re.I)
OTHER_KIND = {"rendelete": "decree", "határozata": "resolution", "utasítása": "other",
              "végzése": "other", "közleménye": "other"}
MT = re.compile(r"munka\s*törvénykönyv|2012\.\s*évi\s+I\.\s*törvény|(?<![\w.])Mt\.(?!\w)", re.I)
CARRIER_SEC = (re.compile(r"§\s*(\d+(?:/[A-Z])?)"), re.compile(r"(\d+(?:/[A-Z])?)\.\s*§"))
HYPHENS = ("-", "­", "‐")
OPEN_Q, CLOSE_Q = "„", "”"


class Refuse(Exception):
    pass


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fsha(p):
    with open(p, "rb") as f:
        return sha(f.read())


def guard(p):
    q = os.path.abspath(p).replace(os.sep, "/")
    for s in SEALED:
        if s in q:
            raise Refuse(f"sealed or forbidden path: {p}")
    return p


def fold(t):
    t = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")
    return t.replace("õ", "ő").replace("Õ", "Ő").replace("û", "ű").replace("Û", "Ű")


def read_seed(path):
    s = open(guard(path), encoding="utf-8").read()
    if sha(s.encode()) != SEED_SHA256:
        raise Refuse("the seed does not match the registered commitment")
    return s


# ---- lines ----------------------------------------------------------------------------------

def parse_bbox(html):
    """[line dict] in Phase 2.2's order (page, y to 0.1, x); same lines and text as
    mt_p22_typography.lines_of, plus word boxes, page width and column"""
    res = []
    for pno, page in enumerate(html.split("<page ")[1:], 1):
        m = PAGEW.match(page)
        pw = float(m.group(1)) if m else 596.0
        m = PAGEH.match(page)
        ph = float(m.group(1)) if m else 0.0
        for lm in LINE.finditer(page):
            words = [(float(w.group(1)), float(w.group(3)), fold(w.group(5))) for w in WORDC.finditer(lm.group(5))]
            x0, y0, x1, y1 = (float(lm.group(k)) for k in (1, 2, 3, 4))
            res.append({"page": pno, "x0": x0, "y": y0, "x1": x1, "y1": y1, "pw": pw, "ph": ph,
                        "text": " ".join(w[2] for w in words), "words": words,
                        "col": 0 if x0 < pw / 2 else 1})
    res.sort(key=lambda r: (r["page"], round(r["y"], 1), r["x0"]))
    for i, r in enumerate(res):
        r["i"] = i
    return res


def key(r):
    return (r["page"], round(r["y"], 1), round(r["x0"], 2), r["text"])


def furniture(r):
    t = r["text"].strip()
    return bool(re.fullmatch(r"\d{1,5}", t)) or "MAGYAR KÖZLÖNY" in t.upper()


def label_of(text):
    t = text[1:] if text.startswith(OPEN_Q) else text
    for rx, kind in ((POINT, "point"), (NUMBERED, "numbered"), (PARA, "para"), (SECTION, "section")):
        m = rx.match(t)
        if m:
            return kind, m.group(1)
    return None


def successor(kind, a, b):
    if kind in ("numbered", "section"):
        return a.isdigit() and b.isdigit() and int(b) == int(a) + 1
    if kind == "para":
        ma, mb = re.fullmatch(r"(\d+)([a-z]?)", a), re.fullmatch(r"(\d+)([a-z]?)", b)
        return bool(ma and mb) and not mb.group(2) and int(mb.group(1)) == int(ma.group(1)) + 1
    if len(a) != len(b):
        return False
    return a[:-1] == b[:-1] and ord(b[-1]) == ord(a[-1]) + 1


def first_item(lab):
    return lab is not None and lab[0] in ("point", "numbered") and lab[1] in ("a", "aa", "1")


# ---- quotations, sections, exclusions -------------------------------------------------------

def annotate(L):
    """quotation id per line (None outside), whether the quotation stays open after it, and the
    amending-act section segment it belongs to; and (amendment 1) the host instrument's kind,
    whether the line is in an annex, and the host Act's key"""
    depth, qid, nq, seg = 0, None, 0, 0
    for k, r in enumerate(L):
        if furniture(r):
            r.update(q=qid if depth > 0 else None, qopen=depth > 0, seg=seg, furn=True)
            continue
        t = r["text"]
        if depth == 0 and SECTION.match(t):
            seg += 1
        start_in = depth > 0 or t.startswith(OPEN_Q)
        if depth == 0 and t.startswith(OPEN_Q):
            nq += 1
            qid = nq
        r["q"] = qid if start_in else None
        for ch in t:
            if ch == OPEN_Q:
                if depth == 0 and not start_in:
                    nq += 1
                    qid = nq
                depth += 1
            elif ch == CLOSE_Q and depth > 0:
                depth -= 1
        r.update(qopen=depth > 0, seg=seg, furn=False)
    sizes = {}
    for r in L:
        if r["q"] is not None:
            sizes[r["q"]] = sizes.get(r["q"], 0) + 1
    for r in L:
        if r["q"] is not None and sizes[r["q"]] > MAX_QUOTE_LINES:
            r["q"] = None
    # the host instrument (amendment 2: read on lines outside any kept quotation, so an unclosed
    # quotation mark cannot hide the headings that follow it)
    kind, annex, inst, doc = "other", False, None, 0
    nxt, after = [""] * len(L), ""
    for k in range(len(L) - 1, -1, -1):
        nxt[k] = after
        if not L[k]["furn"]:
            after = L[k]["text"]
    before = ""
    for k, r in enumerate(L):
        t = r["text"]
        if not r["furn"] and r["q"] is None and not t.startswith(OPEN_Q):
            h = heading(t, nxt[k], before)
            if h is not None:
                kind, inst, annex, doc = h[0], h[1], False, doc + 1
            elif annex_heading(t, nxt[k]):
                annex = True
        r.update(kind=kind, annex=annex, inst=inst, doc=doc)
        if not r["furn"]:
            before = t
    return L


def roman(s):
    v = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
    n = 0
    for a, b in zip(s, s[1:] + " "):
        n += -v[a] if v.get(b, 0) > v[a] else v[a]
    return n


def annex_heading(t, t2):
    return any(HEAD_ANNEX.match(c) for c in (t, t + " " + (t2.split(" ")[0] if t2 else ""), t + (t2.split(" ")[0] if t2 else "")))


def heading(t, t2, prev=""):
    """(kind, Act key or None) if the line, joined with the next, opens an instrument. An Act's
    number on its own line is a citation, not a heading, when the previous line ends with "szóló"
    or the next line starts with a list label (amendment 2)"""
    m = HEAD_ACT.match(t)
    if m and (prev.rstrip().endswith("szóló") or (label_of(t2) or ("",))[0] in ("point", "numbered")):
        return None
    if m:
        return "act", f"TV/{m.group(1)}/{roman(m.group(2))}"
    for c in (t, t + " " + (t2.split(" ")[0] if t2 else "")):
        m = HEAD_OTHER.match(c)
        if m:
            return OTHER_KIND[m.group(1)], None
    return None


# ---- layout strata (amendment 1; structure only, never the outcome) ------------------------

def page_layout(L):
    """{page: (columns, geometry class)}: two columns iff at least XR_MIN_LINES lines of at least
    XR_MIN_WORDS words end left of the page centre and as many start right of it; the geometry
    class is the page size rounded to whole points"""
    by = {}
    for r in L:
        by.setdefault(r["page"], []).append(r)
    out = {}
    for p, rs in by.items():
        pw, ph = rs[0]["pw"], rs[0]["ph"]
        full = [r for r in rs if not r["furn"] and len(r["words"]) >= XR_MIN_WORDS]
        left = sum(1 for r in full if r["x1"] <= pw / 2)
        right = sum(1 for r in full if r["x0"] >= pw / 2)
        cols = 2 if left >= XR_MIN_LINES and right >= XR_MIN_LINES else 1
        out[p] = (cols, f"{round(pw)}x{round(ph)}")
    return out


def stratum_of(r, pl):
    cols, geom = pl[r["page"]]
    return f"{r['kind']}{'-annex' if r['annex'] else ''}|{cols}col|{geom}"


def target_strata(L, pl, inst, carriers):
    """the strata of the lines of the segments that carry the issue's P4-payload-lines roots: the
    segment headed by the carrier's section number inside the root instrument's own Act; returns
    (strata, carriers not located)"""
    heads = {}
    for r in L:
        if not r["furn"]:
            m = SECTION.match(r["text"])
            if m and r["seg"] not in heads and r["q"] is None:
                heads[r["seg"]] = (m.group(1), r["inst"])
    out, missing, per = set(), [], {}
    for c in carriers:
        ns = carrier_sections(c)[:1]
        segs = {s for s, (n, i) in heads.items() if ns and n == ns[0] and i == inst}
        if not segs:
            missing.append(c)
        per[c] = sorted({stratum_of(r, pl) for r in L if not r["furn"] and r["seg"] in segs})
        out |= set(per[c])
    return sorted(out), missing, per


def a2c6_pages(data):
    """E6: {issue: sorted pages} named by the A2c.6 audit packets, and its digest. Only the
    `pdf`, `pdf_pages` and `instrument` fields are read."""
    base = guard(os.path.join(data, "eval", "a2c6", "audit"))
    pages, inst = {}, {}

    def add(pdf, pr):
        if not pdf.endswith(".pdf") or len(pr) != 2 or pr[0] > pr[1]:
            raise Refuse(f"A2c.6 packet with an unreadable page identifier: {pdf} {pr}")
        s = pages.setdefault(os.path.basename(pdf)[:-4], set())
        s.update(range(int(pr[0]), int(pr[1]) + 1))

    def files(d, rx):
        return sorted(os.path.join(base, d, f) for f in os.listdir(os.path.join(base, d)) if re.fullmatch(rx, f))
    rec = files("records", r"batch-\d+\.json")
    ins = files("instruments", r"I-\d+\.json")
    if not rec or not ins:
        raise Refuse("A2c.6 audit packets missing")
    for p in rec:
        for it in json.load(open(p, encoding="utf-8")):
            add(it["source"]["pdf"], it["source"]["pdf_pages"])
    for p in ins:
        o = json.load(open(p, encoding="utf-8"))
        add(o["pdf"], o["pdf_pages"])
        inst[o["instrument"]] = o["pdf"]
    for d, rx in (("matching", r"M-\d+\.json"), ("thirdreader", r"T-\d+\.json")):
        for p in files(d, rx):
            o = json.load(open(p, encoding="utf-8"))
            if o["instrument"] not in inst:
                raise Refuse(f"{p}: instrument without an instrument packet")
            add(inst[o["instrument"]], o["pdf_pages"])
    canon = {k: sorted(v) for k, v in pages.items()}
    return canon, sha(json.dumps(canon, sort_keys=True, separators=(",", ":")).encode())


def a2c6_registered(data):
    pages, d = a2c6_pages(data)
    if d != A2C6_PAGES_SHA256:
        raise Refuse(f"the A2c.6 audit page set differs from its registration: {d}")
    return pages, d


def mt_segments(L, carriers=()):
    """segments naming the Mt. (or the old Mt.), plus segments headed by a logged carrier section
    the text check missed; returns (flagged segments, detector misses)"""
    text = {}
    head = {}
    for r in L:
        text.setdefault(r["seg"], []).append(r["text"])
        if r["seg"] not in head:
            m = SECTION.match(r["text"]) if not r["furn"] else None
            head[r["seg"]] = m.group(1) if m else None
    flagged = set()
    for s, ts in text.items():
        raw = " ".join(ts)
        joined = re.sub(r"[-­‐] ", "", raw)
        if MT.search(raw) or MT.search(joined):
            flagged.add(s)
    misses = []
    for c in carriers:
        for n in carrier_sections(c):
            for s, h in head.items():
                if h == n and s not in flagged:
                    flagged.add(s)
                    misses.append({"carrier": c, "section": n, "segment": s})
    return flagged, misses


def carrier_sections(c):
    out = []
    for rx in CARRIER_SEC:
        for m in rx.finditer(c or ""):
            if m.group(1) not in out:
                out.append(m.group(1))
    return out


def p22_used(L22):
    """the Phase 2.2 typography calibration's examples and every line it touched (label, sibling,
    first item), replicating mt_p22_typography.calibrate on its own lines (page, x, y, text)"""
    import mt_p22_typography as T
    n = len(L22)
    used, ex = set(), []
    for i in range(n):
        p, x, y, t = L22[i]
        lab = T.item_label(t)
        if lab:
            j, cont = i + 1, []
            while j < n and L22[j][0] == p and not T.is_label_line(L22[j][3]) and L22[j][2] > y:
                cont.append(j)
                j += 1
            if cont and j < n and L22[j][0] == p and abs(L22[j][1] - x) <= 0.5:
                nl = T.item_label(L22[j][3])
                if nl and nl[0] == lab[0] and T.successor(lab[0], lab[1], nl[1]):
                    used.update([i, j] + cont)
                    ex += [("leaf", L22[c][0], L22[c][1], L22[c][3]) for c in cont]
        if T.PARA.match(t) or T.SECTION.match(t) or (lab and not T.first_item(*lab)):
            j, cont = i + 1, []
            while j < n and L22[j][0] == p and not T.is_label_line(L22[j][3]):
                cont.append(j)
                j += 1
            if not cont or j >= n or L22[j][0] != p:
                continue
            fl = T.item_label(L22[j][3])
            if not fl or not T.first_item(*fl):
                continue
            x0, k, sib = L22[j][1], j + 1, None
            while k < n and L22[k][0] == p and k < j + 40:
                nl = T.item_label(L22[k][3])
                if nl and abs(L22[k][1] - x0) <= 0.5:
                    sib = k if (nl[0] == fl[0] and T.successor(fl[0], fl[1], nl[1])) else None
                    break
                if T.PARA.match(L22[k][3]) or T.SECTION.match(L22[k][3]):
                    break
                k += 1
            if sib is None or x0 <= x + 0.5:
                continue
            used.update([i, j, sib] + cont)
            ex += [("parent", L22[c][0], L22[c][1], L22[c][3]) for c in cont]
    return used, ex


def p22_check(issue, L22, used_ex, calibration):
    """the replica must reproduce Phase 2.2's registered counts exactly"""
    import mt_p22_typography as T
    theirs = sorted((w, p, x, t) for (_, w, _, p, x, _, t) in T.calibrate(issue, L22))
    if theirs != sorted(used_ex):
        raise Refuse(f"{issue}: the Phase 2.2 replica differs from mt_p22_typography.calibrate")
    reg = calibration["issues"].get(issue)
    if reg is None:
        return None
    cnt = {s: {"leaf": 0, "parent": 0} for s in ("cal", "held")}
    for (sp, w, *_rest) in T.calibrate(issue, L22):
        cnt[sp][w] += 1
    if cnt != reg["counts"]:
        raise Refuse(f"{issue}: Phase 2.2 counts not reproduced: {cnt} != {reg['counts']}")
    return cnt


# ---- frame ----------------------------------------------------------------------------------

def boundary_ok(a, b):
    return (a["page"] == b["page"] and a["col"] == b["col"] and not b["furn"] and not a["furn"]
            and 0 < b["y"] - a["y"] <= V_PITCH * max(a["y1"] - a["y"], 1.0)
            and a["q"] is not None and a["q"] == b["q"] and a["qopen"])


def next_sibling(Q, a):
    """index in Q of the successor sibling label of Q[a] (same kind, same x), or None"""
    la = Q[a]["lab"]
    for k in range(a + 1, min(len(Q), a + 1 + LOOKAHEAD)):
        lk = Q[k]["lab"]
        if lk and abs(Q[k]["x0"] - Q[a]["x0"]) <= SAME_X:
            return k if (lk[0] == la[0] and successor(la[0], la[1], lk[1])) else None
    return None


def ref_ok(r):
    return not r["text"].startswith(OPEN_Q) and len(r["words"]) >= 2


def frame(issue, L, excluded_pages, used_keys):
    """the boundary frame of one issue: [item]"""
    quotes = {}
    for r in L:
        if r["q"] is not None and not r["furn"]:
            quotes.setdefault(r["q"], []).append(r)
    items = []
    pl = page_layout(L)
    for qid, Q in sorted(quotes.items()):
        for r in Q:
            r["lab"] = label_of(r["text"])
        nxt = {a: next_sibling(Q, a) for a in range(len(Q)) if Q[a]["lab"]}
        prev = {b: a for a, b in nxt.items() if b is not None}
        labels = [a for a in range(len(Q)) if Q[a]["lab"]]
        for i in range(len(Q) - 1):
            Lr, Mr = Q[i], Q[i + 1]
            if not boundary_ok(Lr, Mr):
                continue
            if Lr["page"] in excluded_pages or key(Lr) in used_keys or key(Mr) in used_keys:
                continue
            cls, ref = None, None
            if Mr["lab"]:
                if i + 1 in prev:
                    cls, ref = "B", prev[i + 1]
                elif first_item(Mr["lab"]) and nxt.get(i + 1) is not None:
                    cls = "B"
            else:
                before = [a for a in labels if a <= i]
                if not before:
                    continue
                a = before[-1]
                b = nxt.get(a)
                kind = Q[a]["lab"][0]
                if b is not None and b > i + 1 and not any(i + 1 < c < b for c in labels):
                    cls = "W-item" if kind in ("point", "numbered") else ("W-para" if kind == "para" else None)
                    ref = a if cls == "W-item" else None
                if cls is None:
                    f = next((c for c in labels if c > i + 1), None)
                    if (f is not None and first_item(Q[f]["lab"]) and nxt.get(f) is not None
                            and Q[f]["x0"] > Q[a]["x0"] + SAME_X):
                        cls, ref = "O", f
            if cls is None:
                continue
            if ref is not None and not ref_ok(Q[ref]):
                if cls in ("W-item", "O"):
                    continue
                ref = None
            items.append({"issue": issue, "q": qid, "cls": cls, "page": Lr["page"], "stratum": stratum_of(Lr, pl), "doc": Lr["doc"],
                          "L": list(key(Lr)), "M": list(key(Mr)),
                          "ref": list(key(Q[ref])) if ref is not None else None,
                          "qfirst": [Q[0]["page"], round(Q[0]["y"], 1)]})
    return items


def split_of(seed, issue, qfirst):
    return "held" if sha(f"{seed}|{issue}|{qfirst[0]}|{qfirst[1]:.1f}".encode())[0] in "01234567" else "cal"


def sized(cnt):
    """the signals whose count minima (section 8) counts {split: {class: n}} meet, by structural
    class only; a stratum meeting none is refused unread (amendment 1)"""
    cont = {sp: cnt[sp]["W-item"] + cnt[sp]["W-para"] + cnt[sp]["O"] for sp in ("cal", "held")}
    ok = []
    if cont["cal"] >= MIN["F"]["cal_cont"] and cont["held"] >= MIN["F"]["held_cont"]:
        ok.append("F")
    if cnt["cal"]["B"] >= MIN["H"]["cal_b"] and cnt["held"]["B"] >= MIN["H"]["held_b"]:
        ok.append("H")
    if (cnt["cal"]["W-item"] >= MIN["h_cal_witem"] and cnt["cal"]["O"] >= MIN["I"]["cal_o"]
            and cnt["held"]["O"] >= MIN["I"]["held_o"] and cnt["held"]["O"] + cnt["held"]["B"] >= MIN["I"]["held_ob"]):
        ok.append("I")
    return ok


def upper_bound(items, strata):
    """seedless bound on the sample: per stratum and class, min(frame, both splits' caps)"""
    n = 0
    for st in strata:
        for c in CLASSES:
            n += min(sum(1 for it in items if it["stratum"] == st and it["cls"] == c), CAPS["cal"][c] + CAPS["held"][c])
    return n


def draw_issue(seed, issue, items, strata=None, gate=True):
    """the sample: per stratum, split and class a seeded shuffle, at most PER_QUOTE_CAP per
    quotation and class, up to CAPS; strata outside `strata` are not drawn, and with `gate` a
    stratum whose sample meets no signal's minima is refused unread. Returns (sample, refused)."""
    for it in items:
        it["split"] = split_of(seed, issue, it["qfirst"])
    out, refused = [], {}
    for st in sorted({it["stratum"] for it in items}):
        if strata is not None and st not in strata:
            continue
        took_st = []
        for sp in ("cal", "held"):
            for c in CLASSES:
                pool = sorted((it for it in items if it["stratum"] == st and it["split"] == sp and it["cls"] == c),
                              key=lambda it: (it["L"][0], it["L"][1], it["L"][2], it["M"][1]))
                random.Random(f"{seed}/{issue}/{st}/{sp}/{c}").shuffle(pool)
                per, took = {}, []
                for it in pool:
                    if len(took) >= CAPS[sp][c]:
                        break
                    if per.get(it["q"], 0) >= PER_QUOTE_CAP:
                        continue
                    per[it["q"]] = per.get(it["q"], 0) + 1
                    took.append(it)
                took_st += took
        cnt = {sp: {c: sum(1 for it in took_st if it["split"] == sp and it["cls"] == c) for c in CLASSES} for sp in ("cal", "held")}
        if gate and not sized(cnt):
            refused[st] = {"why": "too few items for any signal", "sample": cnt}
            continue
        out += took_st
    return out, refused


# ---- the rule -------------------------------------------------------------------------------

def margins(L):
    """xR per (page, column): the XR_PCT percentile of xMax over lines with >= XR_MIN_WORDS words"""
    by = {}
    for r in L:
        if not r["furn"] and len(r["words"]) >= XR_MIN_WORDS:
            by.setdefault((r["page"], r["col"]), []).append(r["x1"])
    return {k: sorted(v)[int(XR_PCT * (len(v) - 1))] for k, v in by.items() if len(v) >= XR_MIN_LINES}


def signals(Lr, Mr, ref, h, xr):
    """{'H': bool, 'I': bool, 'F': bool} for one boundary"""
    last = Lr["words"][-1][2] if Lr["words"] else ""
    first = Mr["text"][:1]
    H = last.endswith(HYPHENS) and first.isalpha() and first.islower()
    I = bool(h is not None and ref is not None and abs(Mr["x0"] - ref["x0"] - h) <= TOL_COL)
    F = False
    if xr is not None and Mr["words"]:
        w1 = Mr["words"][0][1] - Mr["words"][0][0]
        F = xr - Lr["x1"] - w1 >= G_FILL
    return {"H": H, "I": I, "F": F}


def decide(sig, admissible):
    """the combined decision with the issue's admissible signals: 'cont', 'break' or None"""
    cont = (sig["H"] and "H" in admissible) or (sig["I"] and "I" in admissible)
    brk = sig["F"] and "F" in admissible
    if cont and brk:
        return None
    return "cont" if cont else ("break" if brk else None)


GEOMETRY = ("I", "F")  # signals read from coordinates; H reads the line-end text only
CORROBORATION = ("designation", "label-sequence", "section-boundary")


def held_decisions(rows, signals_used):
    """the combined decision on each held-out row with the given signals: counts and decisions"""
    dec, per = {"cont_ok": 0, "break_ok": 0, "wrong": 0, "none": 0}, []
    for sp, c, g in rows:
        if sp != "held":
            continue
        d = decide(g, set(signals_used))
        per.append(d)
        if d is None:
            dec["none"] += 1
        elif (d == "cont") == (c in CONT):
            dec["cont_ok" if d == "cont" else "break_ok"] += 1
        else:
            dec["wrong"] += 1
    return dec, per


def resolve(layout, corroboration, view=None):
    """the application rule (amendment 1, default 4): typography alone never resolves an ownership
    dispute. `layout` is the stratum's combined decision ('cont' -> the leaf, 'break' -> the closer,
    or None); `corroboration` is [(kind, owner)] of independent structural facts, kind in
    CORROBORATION and owner in ('leaf', 'closer'); `view` is the engine's own view-line decision
    (owner or None). Returns (owner or None, blocker or None); every conflict keeps uncertainty."""
    for k, o in corroboration:
        if k not in CORROBORATION or o not in ("leaf", "closer"):
            raise Refuse(f"not a structural corroboration: {k} {o}")
    says = {o for _, o in corroboration}
    if len(says) > 1:
        return None, "structure-conflict"
    if layout is None:
        return None, "no-layout-decision"
    owner = "leaf" if layout == "cont" else "closer"
    if not says:
        return None, "no-structural-corroboration"
    if owner not in says:
        return None, "layout-structure-conflict"
    if view is not None and view != owner:
        return None, "layout-view-conflict"
    return owner, None


def hang(witems):
    """the issue's hanging indent from calibration W-item boundaries: (h or None, n, share)"""
    dx = sorted(d for d in witems)
    n = len(dx)
    if n < MIN["h_cal_witem"]:
        return None, n, None
    h = dx[n // 2] if n % 2 else (dx[n // 2 - 1] + dx[n // 2]) / 2
    share = sum(abs(d - h) <= TOL_COL for d in dx) / n
    return (round(h, 3) if h >= HANG_MIN and share >= HANG_SHARE else None), n, round(share, 4)


def cp_upper0(n):
    """exact one-sided 95% upper bound at zero events in n"""
    return 1.0 if n == 0 else 1 - 0.05 ** (1 / n)


def wrong(sig_name, cls, fired):
    if not fired:
        return False
    if sig_name == "F":
        return cls in CONT
    if sig_name == "H":
        return cls == "B"
    return cls in ("O", "B")


def correct(sig_name, cls, fired):
    if not fired:
        return False
    if sig_name == "F":
        return cls == "B"
    if sig_name == "H":
        return cls in CONT
    return cls == "W-item"


def verdict_issue(rows, h):
    """rows: [(split, cls, sig)] of reader-confirmed items; per-signal admissibility"""
    out = {}
    cnt = {sp: {c: 0 for c in CLASSES} for sp in ("cal", "held")}
    for sp, c, _ in rows:
        cnt[sp][c] += 1
    for s in ("F", "H", "I"):
        w = {sp: sum(wrong(s, c, g[s]) for p, c, g in rows if p == sp) for sp in ("cal", "held")}
        ok = sum(correct(s, c, g[s]) for p, c, g in rows if p == "held")
        why = []
        if s == "F":
            n_err = cnt["held"]["W-item"] + cnt["held"]["W-para"] + cnt["held"]["O"]
            if cnt["cal"]["W-item"] + cnt["cal"]["W-para"] + cnt["cal"]["O"] < MIN["F"]["cal_cont"]:
                why.append("too few calibration continuation items")
            if n_err < MIN["F"]["held_cont"]:
                why.append("too few held-out continuation items")
            need = MIN["F"]["held_correct"]
        elif s == "H":
            n_err = cnt["held"]["B"]
            if cnt["cal"]["B"] < MIN["H"]["cal_b"]:
                why.append("too few calibration break items")
            if n_err < MIN["H"]["held_b"]:
                why.append("too few held-out break items")
            need = MIN["H"]["held_correct"]
        else:
            n_err = cnt["held"]["O"] + cnt["held"]["B"]
            if h is None:
                why.append("no hanging indent established on the calibration split")
            if cnt["cal"]["O"] < MIN["I"]["cal_o"]:
                why.append("too few calibration opening-words items")
            if cnt["held"]["O"] < MIN["I"]["held_o"]:
                why.append("too few held-out opening-words items")
            if n_err < MIN["I"]["held_ob"]:
                why.append("too few held-out items on which the indent can err")
            need = MIN["I"]["held_correct"]
        if w["cal"] or w["held"]:
            why.append(f"wrong decisions: calibration {w['cal']}, held-out {w['held']}")
        if ok < need:
            why.append(f"inert: {ok} correct held-out decisions < {need}")
        out[s] = {"admissible": not why, "why": why, "wrong": w, "held_correct": ok,
                  "held_at_risk": n_err, "cp95_upper": round(cp_upper0(n_err), 4) if not (w["cal"] or w["held"]) else None}
    return out, cnt


# ---- readers --------------------------------------------------------------------------------

def reader_class(a):
    """a reader's answer -> class, or a reason it is not a class"""
    if a.get("mt"):
        return "mt"
    if not a.get("consecutive"):
        return "invalid"
    rel = a.get("relation")
    if a.get("m_label") and rel == "new_unit":
        return "B"
    return {"continues_item": "W-item", "continues_paragraph": "W-para", "opening_words": "O"}.get(rel, "invalid")


def final_class(answers):
    """two readers agree, or a third agrees with one of them; else unresolved"""
    cs = [reader_class(a) for a in answers]
    if "mt" in cs:
        return "mt"
    if len(cs) >= 2 and cs[0] == cs[1]:
        return cs[0]
    if len(cs) >= 3 and cs[2] in cs[:2]:
        return cs[2]
    return "unresolved"


# ---- draw -----------------------------------------------------------------------------------

def bbox_for(data, issue, outdir, cache22):
    pdf = guard(os.path.join(data, "mk", "pdf", issue + ".pdf"))
    out = os.path.join(outdir, "bbox", issue + ".bbox.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    subprocess.run(["pdftotext", "-bbox-layout", pdf, out], check=True)
    old = os.path.join(cache22, issue + ".bbox.html")
    if os.path.exists(old) and fsha(old) != fsha(out):
        raise Refuse(f"{issue}: regenerated bbox differs from the Phase 2.2 cache")
    return out, fsha(pdf)


def exclusion_sources(data):
    """carriers {instrument: set} and pages {issue: set} of every resolved inspection log line (an
    unresolved line refuses), plus every graph root's carrier; and the sources' digests"""
    import mt_p23_exposure as X
    e = os.path.join(data, "eval", "a3")
    try:
        entries, digests = X.resolve_logs(data)
    except X.Refuse as err:
        raise Refuse(f"exposure metadata: {err}")
    carriers, pages = {}, {}
    for en in entries:
        for inst, c in en["carriers"]:
            carriers.setdefault(inst, set()).add(c)
        for iss, pg in en["pages"]:
            pages.setdefault(iss, set()).add(pg)
    g = os.path.join(e, "p23", "dep", "graph.json")
    digests[os.path.relpath(g, data)] = fsha(g)
    for v in json.load(open(g, encoding="utf-8"))["modes"].values():
        for r in v["roots"].values():
            if r.get("instrument") and r.get("carrier"):
                carriers.setdefault(r["instrument"], set()).add(r["carrier"])
    return carriers, pages, digests


def readj_registered(data):
    """E7: the re-adjudication page set, which must equal its registration"""
    import mt_p23_exposure as X
    try:
        canon, d = X.readjudication_page_set(X.readjudication_pages(data))
    except X.Refuse as err:
        raise Refuse(f"re-adjudication pages: {err}")
    if d != READJ_PAGES_SHA256:
        raise Refuse(f"the re-adjudication page set differs from its registration: {d}")
    return canon, d


def p4_carriers(data):
    """{instrument: sorted carriers} of the P4-payload-lines roots in graph.json (both modes)"""
    g = os.path.join(data, "eval", "a3", "p23", "dep", "graph.json")
    out = {}
    for v in json.load(open(g, encoding="utf-8"))["modes"].values():
        for r in v["roots"].values():
            if r.get("mech") == "P4-payload-lines" and r.get("instrument") and r.get("carrier"):
                out.setdefault(r["instrument"], set()).add(r["carrier"])
    return {k: sorted(v) for k, v in out.items()}


def prepare(data, out):
    """everything the frame needs, without the seed: [(issue, lines, items, meta)], digests"""
    import mt_p22_typography as T
    cache22 = os.path.join(data, "eval", "a3", "p22", "own", "typo", "bbox")
    calp = os.path.join(data, "eval", "a3", "p22", "own", "typo", "calibration.json")
    calibration = json.load(open(calp, encoding="utf-8"))
    carriers, logpages, digests = exclusion_sources(data)
    digests[os.path.relpath(calp, data)] = fsha(calp)
    a2c6, a2c6_sha = a2c6_registered(data)
    digests["eval/a2c6/audit (page identifiers, E6)"] = a2c6_sha
    readj, readj_sha = readj_registered(data)
    digests["eval/a2c6/readjudication (reconstructed pages, E7)"] = readj_sha
    p4 = p4_carriers(data)
    idx = {}
    for ln in open(os.path.join(data, "eval", "a2c6", "devq", "views", "mk", "instruments", "index.jsonl"), encoding="utf-8"):
        r = json.loads(ln)
        idx.setdefault(r["key"], set()).add(r["issue"])
    res = []
    for issue in sorted(POPULATION):
        bp, pdf_sha = bbox_for(data, issue, out, cache22)
        html = open(bp, encoding="utf-8").read()
        L = annotate(parse_bbox(html))
        L22 = T.lines_of(os.path.join(data, "mk"), issue, os.path.join(out, "bbox"))
        if [(r["page"], r["x0"], r["y"], r["text"]) for r in L] != L22:
            raise Refuse(f"{issue}: line parse differs from Phase 2.2's")
        used_idx, used_ex = p22_used(L22)
        p22 = p22_check(issue, L22, used_ex, calibration)
        # an issue Phase 2.2 never calibrated had no line used
        used_keys = {key(L[i]) for i in used_idx} if p22 is not None else set()
        cs = [c for inst, cc in carriers.items() if issue in idx.get(inst, ()) for c in cc]
        text_flagged, _ = mt_segments(L, ())
        flagged, misses = mt_segments(L, cs)
        if not text_flagged:
            raise Refuse(f"{issue}: no Mt.-directed section detected (the population issue must hold one)")
        named = named_pages(issue, a2c6, readj, logpages)
        excluded_pages, mt_pages, named_set = exclusions(L, flagged, named)
        e6 = set(a2c6.get(issue, ())) & {r["page"] for r in L}
        e7 = set(readj.get(issue, ())) & {r["page"] for r in L}
        e4p = set(logpages.get(issue, ())) & {r["page"] for r in L}
        text_pages = {r["page"] for r in L if r["seg"] in text_flagged}
        pl = page_layout(L)
        tgt, tmiss, tper = target_strata(L, pl, POPULATION[issue], p4.get(POPULATION[issue], []))
        items = frame(issue, L, set(excluded_pages), used_keys)
        # the eligible frame: quoted text of other laws (E1, E3 by the text detector) before any
        # exposure exclusion (E2, E4, E4p, E6, E7)
        eligible = frame(issue, L, text_pages, set())
        strata_pages = {}
        for pg in sorted({r["page"] for r in L}):
            for st in sorted({stratum_of(r, pl) for r in L if r["page"] == pg and not r["furn"]}):
                strata_pages.setdefault(st, []).append(pg)

        def by_stratum(its):
            return {st: {c: sum(1 for it in its if it["stratum"] == st and it["cls"] == c) for c in CLASSES}
                    for st in sorted({it["stratum"] for it in its})}
        meta = {"instrument": POPULATION[issue], "pdf_sha256": pdf_sha, "bbox_sha256": fsha(bp),
                "lines": len(L), "pages": len({r["page"] for r in L}), "quotations": len({r["q"] for r in L if r["q"] is not None}),
                "mt_segments": len(flagged), "excluded_pages": excluded_pages,
                "excluded_mt_pages": len(mt_pages), "excluded_mt_text_pages": len(text_pages),
                "excluded_a2c6_pages": len(e6), "excluded_readj_pages": len(e7), "excluded_log_pages": len(e4p),
                "excluded_a2c6_only": len(e6 - mt_pages), "excluded_named_only": len(named_set - mt_pages),
                "detector_misses": misses, "p22_lines_excluded": len(used_keys), "p22_counts_reproduced": p22,
                "strata_pages": {k: len(v) for k, v in strata_pages.items()},
                "target_strata": tgt, "target_carriers_not_located": tmiss, "target_strata_by_carrier": tper,
                "eligible_by_stratum": by_stratum(eligible), "frame_by_stratum": by_stratum(items)}
        res.append((issue, L, items, meta))
    return res, digests


def named_pages(issue, a2c6, readj, logpages):
    """the pages an exposure source names in an issue: E6, E7 and E4p"""
    return set(a2c6.get(issue, ())) | set(readj.get(issue, ())) | set(logpages.get(issue, ()))


def exclusions(L, flagged, audit):
    """E3/E4 pages (any line of a flagged segment) and pages named by an exposure source (E4p, E6,
    E7)"""
    mt = {r["page"] for r in L if r["seg"] in flagged}
    au = set(audit) & {r["page"] for r in L}
    return sorted(mt | au), mt, au


def geometry_disabled(adm):
    """the admissible signals that read no coordinate (default 5's comparison)"""
    return [x for x in adm if x not in GEOMETRY]


def in_scope(meta, scope):
    return set(meta["target_strata"]) if scope == "target" else set(meta["frame_by_stratum"])


def expected_sample(cnt, caps=None):
    """seedless expectation per split and class: half the frame each, capped (the per-quotation cap
    can only lower it)"""
    caps = caps or CAPS
    return {sp: {c: min(cnt.get(c, 0) / 2, caps[sp][c]) for c in CLASSES} for sp in ("cal", "held")}


def can_qualify(cnt, caps=None):
    """(signals whose count minima the capped expectation meets, signals whose minima even the
    uncapped half-frame meets): a signal outside the second can never qualify in that stratum"""
    capped = expected_sample(cnt, caps)
    full = {sp: {c: cnt.get(c, 0) / 2 for c in CLASSES} for sp in ("cal", "held")}
    return sized(capped), sized(full)


def _need(x):
    return -(-x * 10 // 9)  # x / 0.9, rounded up: the registered 10% unconfirmed allowance


def allocate(cnt, total=265):
    """proposed (amendment 2) class-adaptive caps for one stratum, from its frame only (never an
    outcome): the drawn minima of every signal the half-frame could support, inflated for 10%
    unconfirmed, continuation minima filled W-item, then W-para, then O; at most `total` items.
    Returns caps {split: {class: n}} (all zero when no signal is supportable)."""
    half = {c: cnt.get(c, 0) / 2 for c in CLASSES}
    feas = sized({"cal": half, "held": half})
    caps = {sp: {c: 0 for c in CLASSES} for sp in ("cal", "held")}

    def take(sp, classes, n):
        for c in classes:
            k = min(n - sum(caps[sp][x] for x in classes), int(half[c]) - caps[sp][c])
            if k > 0:
                caps[sp][c] += k
    if "I" in feas:
        caps["cal"]["W-item"] = max(caps["cal"]["W-item"], _need(MIN["h_cal_witem"]))
        caps["cal"]["O"] = max(caps["cal"]["O"], _need(MIN["I"]["cal_o"]))
        caps["held"]["O"] = max(caps["held"]["O"], _need(MIN["I"]["held_o"]))
        caps["held"]["W-item"] = max(caps["held"]["W-item"], min(int(half["W-item"]), 16))  # 10 firings at r = 0.8
        caps["held"]["B"] = max(caps["held"]["B"], _need(MIN["I"]["held_ob"]) - caps["held"]["O"])
    if "H" in feas:
        caps["cal"]["B"] = max(caps["cal"]["B"], _need(MIN["H"]["cal_b"]))
        caps["held"]["B"] = max(caps["held"]["B"], _need(MIN["H"]["held_b"]))
        take("held", ("W-item", "W-para", "O"), 37)  # 5 hyphen firings at r = 0.2
    if "F" in feas:
        take("cal", ("W-item", "W-para", "O"), _need(MIN["F"]["cal_cont"]))
        take("held", ("W-item", "W-para", "O"), _need(MIN["F"]["held_cont"]))
        caps["held"]["B"] = max(caps["held"]["B"], 14)  # 5 F firings at r = 0.5
    for sp in caps:
        for c in CLASSES:
            caps[sp][c] = min(caps[sp][c], int(half[c]))
    n = sum(caps[sp][c] for sp in caps for c in CLASSES)
    if n > total:
        raise Refuse(f"the adaptive allocation needs {n} > {total} items")
    return caps


def reference_status(data, runs):
    """per mode, the provisions of the fixed denominator not determined at FINAL in the reference
    runs (the int2 runs), by the registered population rule (W5's population)"""
    import mt_p23_dep as W5
    out = {}
    for m, run in runs.items():
        st = {u["address"]: u for u in (json.loads(x) for x in open(os.path.join(guard(run), "states", "2026-12-31.jsonl"), encoding="utf-8") if x.strip())}
        pop, _ = W5.population(data, st)
        status = {u: x["status"] for u, x in pop.items() if x["changed"]}
        popf = json.load(open(os.path.join(data, "eval", "a3", "p23", "dep", f"population-{m}.json"), encoding="utf-8"))
        base = [u for u, x in popf["pop"].items() if x["changed"] and x["status"] in ("det", "undet")]
        det = [u for u in base if status.get(u) in ("det", "dead")]
        if len(det) != REFERENCE[m]["determined"] or len(base) != REFERENCE[m]["denominator"]:
            raise Refuse(f"reference run {run}: {len(det)}/{len(base)} is not {REFERENCE[m]}")
        out[m] = sorted(set(base) - set(det))
    return out


def downstream(graph, undet, roots):
    """provisions undetermined in the reference that the roots could release: `loose` (some
    sufficient set contains one of them) and `strict` (some sufficient set is made of them only)"""
    R = set(roots)
    loose, strict = set(), set()
    for u in undet:
        for S in graph["provisions"].get(u, {}).get("sufficient_sets", []):
            if set(S) & R:
                loose.add(u)
            if S and set(S) <= R:
                strict.add(u)
    return sorted(strict), sorted(loose)


def plan_strata(res, graph, undet):
    """the planning rows per (issue, stratum) and the ceilings per option"""
    rows = []
    roots = {m: {k: r for k, r in graph[m]["roots"].items() if r["mech"] == "P4-payload-lines"} for m in graph}
    for issue, _L, items, meta in res:
        inst = meta["instrument"]
        strata = sorted(set(meta["eligible_by_stratum"]) | set(meta["frame_by_stratum"]) | set(meta["target_strata"]))
        for st in strata:
            cnt = meta["frame_by_stratum"].get(st, {c: 0 for c in CLASSES})
            capped, uncapped = can_qualify(cnt)
            # a stratum is read only if its sample passes the size gate (otherwise refused unread)
            exp = expected_sample(cnt)
            n_exp = sum(exp[sp][c] for sp in exp for c in CLASSES) if capped else 0
            ad = allocate(cnt)
            ad_q, _ = can_qualify(cnt, ad)
            n_ad = sum(ad[sp][c] for sp in ad for c in CLASSES) if ad_q else 0
            served = {}
            for m in ("A", "C"):
                rs = sorted(k for k, r in roots[m].items() if r["instrument"] == inst
                            and st in meta["target_strata_by_carrier"].get(r["carrier"], []))
                strict, loose = downstream(graph[m], undet[m], rs) if m in undet else ([], [])
                served[m] = {"roots": rs, "roots_layout_decided": sorted(k for k in rs if roots[m][k]["verdict"] == "achievable-with-calibration"),
                             "provisions_strict": strict, "provisions_loose": loose}
            target = st in meta["target_strata"]
            rows.append({"issue": issue, "instrument": inst, "stratum": st, "pages": meta["strata_pages"].get(st, 0),
                         "option_A": target, "option_B": True, "target": target,
                         "eligible": meta["eligible_by_stratum"].get(st, {c: 0 for c in CLASSES}), "remaining": cnt,
                         "can_qualify_signals": capped, "could_qualify_uncapped": uncapped, "can_qualify": bool(capped),
                         "expected_sample": round(n_exp, 1), "reading_cost": round(2 * n_exp, 1),
                         "cap": sum(CAPS[sp][c] for sp in CAPS for c in CLASSES),
                         "adaptive_caps": ad, "adaptive_can_qualify_signals": ad_q, "adaptive_sample": n_ad,
                         "adaptive_reading_cost": 2 * n_ad, "served": served})
    ceil = {}
    for opt in ("A", "B"):
        sel = [r for r in rows if r["option_" + opt] and r["can_qualify"]]
        ceil[opt] = {"sample": round(sum(r["expected_sample"] for r in rows if r["option_" + opt]), 1),
                     "reading_cost": round(sum(r["reading_cost"] for r in rows if r["option_" + opt]), 1),
                     "adaptive_sample": sum(r["adaptive_sample"] for r in rows if r["option_" + opt]),
                     "adaptive_qualifying_strata": sum(1 for r in rows if r["option_" + opt] and r["adaptive_can_qualify_signals"]),
                     "strata": sum(1 for r in rows if r["option_" + opt]), "qualifying_strata": len(sel)}
        for m in ("A", "C"):
            rs = sorted({k for r in sel for k in r["served"][m]["roots"]})
            strict, loose = downstream(graph[m], undet.get(m, []), rs) if m in undet else ([], [])
            ref = REFERENCE[m]
            ceil[opt][m] = {"roots": len(rs), "provisions_strict": len(strict), "provisions_loose": len(loose),
                            "ceiling_strict": f"{ref['determined'] + len(strict)}/{ref['denominator']}",
                            "ceiling_loose": f"{ref['determined'] + len(loose)}/{ref['denominator']}"}
    allr = {}
    for m in ("A", "C"):
        rs = sorted(roots[m])
        strict, loose = downstream(graph[m], undet.get(m, []), rs) if m in undet else ([], [])
        ref = REFERENCE[m]
        allr[m] = {"roots": len(rs), "ceiling_strict": f"{ref['determined'] + len(strict)}/{ref['denominator']}",
                   "ceiling_loose": f"{ref['determined'] + len(loose)}/{ref['denominator']}"}
    ceil["every_P4_payload_lines_root"] = allr
    return rows, ceil


def cmd_plan(a):
    """the planning report: per issue and stratum, without the seed"""
    data, out = guard(a.data), guard(a.out)
    os.makedirs(out, exist_ok=True)
    res, digests = prepare(data, out)
    graph = json.load(open(os.path.join(data, "eval", "a3", "p23", "dep", "graph.json"), encoding="utf-8"))["modes"]
    undet = reference_status(data, {"A": a.reference_a, "C": a.reference_c}) if a.reference_a and a.reference_c else {}
    rows, ceil = plan_strata(res, graph, undet)
    plan = {"version": VERSION, "tool_sha256": fsha(os.path.abspath(__file__)), "exclusion_sources": digests,
            "caps": CAPS, "issues": {}, "ceilings": ceil,
            "note": "ceilings assume every eligible stratum qualifies; they are bounds, not projections"}
    for issue, _L, items, meta in res:
        plan["issues"][issue] = dict(meta, bound={sc: upper_bound(items, in_scope(meta, sc)) for sc in SCOPES})
    plan["bound"] = {sc: sum(v["bound"][sc] for v in plan["issues"].values()) for sc in SCOPES}
    with open(os.path.join(out, "plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1, sort_keys=True)
    strata = {"version": VERSION, "tool_sha256": plan["tool_sha256"], "plan_sha256": fsha(os.path.join(out, "plan.json")),
              "reference": REFERENCE, "caps_per_stratum": CAPS, "rows": rows, "ceilings": ceil,
              "note": plan["note"] + "; reading cost is two independent readers per item, before third-reader adjudication"}
    with open(os.path.join(out, "plan-strata.json"), "w", encoding="utf-8") as f:
        json.dump(strata, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(json.dumps({"bound": plan["bound"], "ceilings": ceil}, ensure_ascii=False))


def cmd_draw(a):
    if BUDGET is None or BUDGET.get("scope") not in SCOPES or not isinstance(BUDGET.get("max_items"), int):
        raise Refuse("the reading budget is not registered (BUDGET): the project lead decides it before the draw")
    data = guard(a.data)
    out = guard(a.out)
    if os.path.exists(os.path.join(out, "manifest.json")):
        raise Refuse("a draw already exists here; never re-drawn")
    os.makedirs(out, exist_ok=True)
    import mt_p22_typography as T
    res, digests = prepare(data, out)
    bound = sum(upper_bound(items, in_scope(meta, BUDGET["scope"])) for _i, _L, items, meta in res)
    if bound > BUDGET["max_items"]:
        raise Refuse(f"the sample bound {bound} exceeds the registered budget {BUDGET['max_items']}")
    seed = read_seed(a.seed_file)
    tool = os.path.abspath(__file__)
    man = {"version": VERSION, "seed_sha256": SEED_SHA256, "tool_sha256": fsha(tool),
           "p22_tool_sha256": fsha(T.__file__), "pdftotext": subprocess.run(["pdftotext", "-v"], capture_output=True, text=True).stderr.splitlines()[0],
           "params": {k: globals()[k] for k in ("TOL_COL", "HANG_MIN", "HANG_SHARE", "G_FILL", "XR_MIN_WORDS", "XR_MIN_LINES", "XR_PCT",
                                              "V_PITCH", "SAME_X", "LOOKAHEAD", "MAX_QUOTE_LINES", "PER_QUOTE_CAP", "CAPS", "MIN",
                                              "FRAME_DEFECT_MAX", "BUDGET")},
           "bound": bound, "exclusion_sources": digests, "issues": {}, "sample": []}
    sample = []
    for issue, _L, items, meta in res:
        drawn, refused = draw_issue(seed, issue, items, in_scope(meta, BUDGET["scope"]))
        fc = {st: {sp: {c: sum(1 for it in items if it["stratum"] == st and it["split"] == sp and it["cls"] == c) for c in CLASSES}
                   for sp in ("cal", "held")} for st in meta["frame_by_stratum"]}
        man["issues"][issue] = dict(meta, frame=fc, strata_refused=refused,
                                    sample={st: {sp: {c: sum(1 for it in drawn if it["stratum"] == st and it["split"] == sp and it["cls"] == c)
                                                      for c in CLASSES} for sp in ("cal", "held")}
                                            for st in sorted({it["stratum"] for it in drawn})})
        sample += drawn
    order = list(range(len(sample)))
    random.Random(f"{seed}/packets").shuffle(order)
    for n, k in enumerate(order, 1):
        sample[k]["id"] = f"c23-{n:04d}"
    sample.sort(key=lambda it: it["id"])
    man["sample"] = sample
    write_packets(data, out, sample)
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=1, sort_keys=True)
    with open(os.path.join(out, "manifest.sha256"), "w") as f:
        f.write(fsha(os.path.join(out, "manifest.json")) + "  manifest.json\n")
    print(json.dumps({i: v["sample"] for i, v in man["issues"].items()}))


def write_packets(data, out, sample, batch=25):
    """reader packets: text and page only; no class, split, coordinate, rule or engine output"""
    lines = {}
    for it in sample:
        if it["issue"] not in lines:
            L = annotate(parse_bbox(open(os.path.join(out, "bbox", it["issue"] + ".bbox.html"), encoding="utf-8").read()))
            lines[it["issue"]] = L
    os.makedirs(os.path.join(out, "packets"), exist_ok=True)
    for b in range(0, len(sample), batch):
        items = []
        for it in sample[b:b + batch]:
            L = lines[it["issue"]]
            ki = {tuple(key(r)): r["i"] for r in L}
            li, mi = ki[tuple(it["L"])], ki[tuple(it["M"])]
            # the item's own page only: a neighbouring page may be an excluded (Mt.) page
            ctx = [r for r in L[max(0, li - 8):mi + 5] if not r["furn"] and r["page"] == it["page"]]
            items.append({"id": it["id"], "issue": it["issue"], "pdf": os.path.join("mk", "pdf", it["issue"] + ".pdf"),
                          "page": it["page"],
                          "context": [{"mark": "L" if r["i"] == li else ("M" if r["i"] == mi else ""), "text": r["text"]} for r in ctx]})
        with open(os.path.join(out, "packets", f"batch-{b // batch + 1:03d}.json"), "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=1)


# ---- score ----------------------------------------------------------------------------------

def score_stratum(its, ki, xr, answers, exposure):
    """the verdict of one (issue, stratum) from its sampled items"""
    conf, rej = [], {"unresolved": 0, "invalid": 0, "mt": 0, "class_differs": 0}
    for it in its:
        fc = final_class(answers.get(it["id"], []))
        if fc == "mt":
            exposure.append({"id": it["id"], "issue": it["issue"], "page": it["page"]})
        if fc in rej:
            rej[fc] += 1
            continue
        if fc != it["cls"]:
            rej["class_differs"] += 1
            continue
        conf.append(it)
    defect = (sum(rej.values()) - rej["mt"]) / len(its) if its else 1.0
    dx = [ki[tuple(it["M"])]["x0"] - ki[tuple(it["ref"])]["x0"] for it in conf
          if it["split"] == "cal" and it["cls"] == "W-item" and it["ref"]]
    h, hn, hshare = hang(dx)
    rows = []
    for it in conf:
        Lr, Mr = ki[tuple(it["L"])], ki[tuple(it["M"])]
        ref = ki[tuple(it["ref"])] if it["ref"] else None
        rows.append((it["split"], it["cls"], signals(Lr, Mr, ref, h, xr.get((Lr["page"], Lr["col"])))))
    sig, cnt = verdict_issue(rows, h)
    for x in sig:
        sig[x]["evidence"] = evidence([it for it in conf if it["split"] == "held"], x)
    adm = sorted(s for s, v in sig.items() if v["admissible"])
    if defect > FRAME_DEFECT_MAX:
        adm, why = [], f"frame unreliable: {defect:.1%} of sampled items not confirmed"
    else:
        why = None if adm else "no admissible signal"
    dec, per_all = held_decisions(rows, adm)
    if dec["wrong"]:
        adm, why = [], "combined rule wrong on the held-out split"
    # geometry-disabled comparison (default 5): the same rows with I and F off, and with no layout
    nogeom = geometry_disabled([x for x in sig if sig[x]["admissible"]])
    dec_ng, per_ng = held_decisions(rows, nogeom)
    changed = sum(1 for x, y in zip(per_all, per_ng) if x is not None and y is not None and x != y)
    added = sum(1 for x, y in zip(per_all, per_ng) if x is not None and y is None)
    lost = sum(1 for x, y in zip(per_all, per_ng) if x is None and y is not None)
    comparison = {"geometry_disabled_signals": nogeom, "held_geometry_disabled": dec_ng,
                  "held_no_layout": {"cont_ok": 0, "break_ok": 0, "wrong": 0, "none": len(per_all)},
                  "decided_only_with_geometry": added, "decided_only_without_geometry": lost,
                  "changed_by_geometry": changed}
    return {"admissible": bool(adm), "signals": adm, "why": why, "h": h, "h_n": hn, "h_share": hshare,
            "confirmed": cnt, "rejected": rej, "sampled": len(its), "unconfirmed_share": round(defect, 4),
            "per_signal": sig, "held_combined": dec, "comparison": comparison}


AT_RISK = {"F": CONT, "H": ("B",), "I": ("O", "B")}


def bound0(n, alpha=ALPHA):
    """exact one-sided upper bound at zero events in n, at level 1 - alpha"""
    return 1.0 if n <= 0 else 1 - alpha ** (1 / n)


def evidence(held, sig_name):
    """the held-out items on which a signal could err, counted as items and as distinct
    quotations, pages and host instruments, each with its zero-error 95% bound (a cluster bound
    treats a cluster as one observation: valid when errors cluster, conservative otherwise)"""
    its = [it for it in held if it["cls"] in AT_RISK[sig_name]]
    n = {"items": len(its), "quotations": len({(it["issue"], it["q"]) for it in its}),
         "pages": len({(it["issue"], it["page"]) for it in its}), "instruments": len({(it["issue"], it.get("doc")) for it in its})}
    return {"n": n, "bound95": {k: round(bound0(v), 4) for k, v in n.items()}}


def simultaneous(res):
    """the number K of qualification decisions (signals x scored strata) and, per signal, the
    Bonferroni bound at level 1 - ALPHA/K by items and by distinct quotations"""
    K = sum(3 for v in res["issues"].values() for x in v["strata"].values() if "per_signal" in x)
    for v in res["issues"].values():
        for x in v["strata"].values():
            for sg in (x.get("per_signal") or {}).values():
                n = sg["evidence"]["n"]
                sg["evidence"]["simultaneous95"] = {k: round(bound0(n[k], ALPHA / K), 4) for k in ("items", "quotations")} if K else None
    res["decisions"] = K
    return res


def score(man, lines_by_issue, answers):
    """per (issue, stratum) verdicts from the manifest, the issues' lines and the readers'
    answers ({id: [answer, ...]} in reader order)"""
    res = {"issues": {}, "exposure": []}
    for issue in sorted(man["issues"]):
        L = lines_by_issue[issue]
        ki = {tuple(key(r)): r for r in L}
        xr = margins(L)
        its = [it for it in man["sample"] if it["issue"] == issue]
        strata = {}
        for st in sorted({it["stratum"] for it in its}):
            strata[st] = score_stratum([it for it in its if it["stratum"] == st], ki, xr, answers, res["exposure"])
        meta = man["issues"][issue]
        for st, v in (meta.get("strata_refused") or {}).items():
            strata[st] = {"admissible": False, "signals": [], "why": v["why"], "sampled": 0}
        res["issues"][issue] = {"strata": strata, "admissible_strata": sorted(s for s, v in strata.items() if v["admissible"]),
                                "target_strata": meta.get("target_strata", []),
                                "admissible": any(v["admissible"] for v in strata.values())}
    return simultaneous(res)


def cmd_score(a):
    seed = read_seed(a.seed_file)
    d = guard(a.dir)
    man = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
    want = open(os.path.join(d, "manifest.sha256")).read().split()[0]
    if fsha(os.path.join(d, "manifest.json")) != want or man["seed_sha256"] != sha(seed.encode()):
        raise Refuse("manifest changed since the draw")
    answers = {}
    for p in a.reading:
        for ln in open(guard(p), encoding="utf-8"):
            if ln.strip():
                r = json.loads(ln)
                answers.setdefault(r["id"], []).append(r)
    lines = {}
    for issue, v in man["issues"].items():
        bp = os.path.join(d, "bbox", issue + ".bbox.html")
        if fsha(bp) != v["bbox_sha256"]:
            raise Refuse(f"{issue}: bbox changed since the draw")
        lines[issue] = annotate(parse_bbox(open(bp, encoding="utf-8").read()))
    res = score(man, lines, answers)
    res["manifest_sha256"] = want
    out = os.path.join(d, "verdicts.json")
    if os.path.exists(out):
        raise Refuse("verdicts already written")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, sort_keys=True)
    print(json.dumps({i: {s: (x["admissible"], x["signals"], x["why"]) for s, x in v["strata"].items()}
                      for i, v in res["issues"].items()}, ensure_ascii=False))


# ---- self-test ------------------------------------------------------------------------------

def _bbox(pages):
    """synthetic bbox html: pages = [[(x, y, [(word, width)...]), ...], ...]"""
    out = ['<doc>']
    for lines in pages:
        out.append('<page width="596.000000" height="842.000000"><flow><block>')
        for x, y, words in lines:
            ws, cx = [], x
            for w, wd in words:
                ws.append(f'<word xMin="{cx:.6f}" yMin="{y:.6f}" xMax="{cx + wd:.6f}" yMax="{y + 10:.6f}">{w}</word>')
                cx += wd + 2.5
            out.append(f'<line xMin="{x:.6f}" yMin="{y:.6f}" xMax="{cx - 2.5:.6f}" yMax="{y + 10:.6f}">{"".join(ws)}</line>')
        out.append('</block></flow></page>')
    return "".join(out) + "</doc>"


def _w(text, full=False):
    """words with widths; a full line reaches x 490 from x 104.9 + indent"""
    toks = text.split(" ")
    if not full:
        return [(t, 5.0 * len(t)) for t in toks]
    span = 380.0 - 2.5 * (len(toks) - 1)
    tot = sum(len(t) for t in toks)
    return [(t, span * len(t) / tot) for t in toks]


def _page(prefix_mt=False, hang=10.0, closing_at_text=False):
    """one page: an amending section with a quotation holding a paragraph with opening words,
    a list a) b) c) with continuation lines, and closing words"""
    X, T = 104.9, 104.9 + hang
    y = [90.0]

    def ln(x, text, full=False):
        y[0] += 12.0
        return (x, y[0], _w(text, full))
    sec = "Az Mt. 99. §-a helyébe a következő rendelkezés lép:" if prefix_mt else "A Ptk. 9. §-a helyébe a következő rendelkezés lép:"
    rows = [ln(89.4, "12. § " + sec),
            ln(89.4, "„(1) A munkáltató a következő esetekben köteles a dolgozót tájékoztatni rendszeresen", True),
            ln(89.4, "és írásban minden körülmény fennállása esetén", True),
            ln(X, "a) ha a dolgozó kéri és a munkáltató a kérelmet nem utasítja el saját döntése", True),
            ln(T, "alapján, illetve ha tájékoztatás szükséges", False),
            ln(X, "b) ha a feltételek változnak és a dolgozót ennek megfelelően kell értesí-", True),
            ln(T, "teni a munkáltató székhelyén", False),
            ln(X, "c) ha jogszabály előírja,", False),
            ln(T if closing_at_text else X, "feltéve hogy a felek másként nem állapodnak meg.", False),
            ln(89.4, "(2) A tájékoztatás nyelve a magyar.”", False)]
    return rows


def self_test():
    # parse, quotations, Mt. sections and page exclusion
    html = _bbox([_page(prefix_mt=True), _page()])
    L = annotate(parse_bbox(html))
    flagged, misses = mt_segments(L)
    pages = {r["page"] for r in L if r["seg"] in flagged}
    assert pages == {1}, pages
    assert not misses
    # a logged carrier the text check missed is excluded by its section number
    flagged2, misses2 = mt_segments(L, ["TV/2099/1 § 12 (3)"])
    assert {r["page"] for r in L if r["seg"] in flagged2} == {1, 2} and misses2
    assert carrier_sections("8. § (11)") == ["8"] and carrier_sections("TV/2013/252 § 175 (34) b)") == ["175"]
    # frame on the non-Mt. page: classes as the structure fixes them
    items = frame("T", L, pages, set())
    assert all(it["page"] == 2 for it in items)
    got = sorted((it["cls"], it["M"][3][:12]) for it in items)
    want = sorted([("O", "és írásban m"), ("B", "a) ha a dolg"), ("W-item", "alapján, ill"), ("B", "b) ha a felt"),
                   ("W-item", "teni a munká"), ("B", "c) ha jogsza"), ("B", "(2) A tájéko")])
    assert got == want, got
    by = {it["M"][3][:12]: it for it in items}
    assert by["és írásban m"]["ref"][3].startswith("a) ha") and by["alapján, ill"]["ref"][3].startswith("a) ha")
    # closing words after the last item are never a calibration item
    assert not any(it["M"][3].startswith("feltéve") for it in items)
    # a label led by the opening quotation mark has no measurable x: never a reference
    ql = [("„a)", 15.0)] + _w("ha a dolgozó kéri és a munkáltató a kérelmet nem utasítja el", True)[1:]
    Lq = annotate(parse_bbox(_bbox([[(104.9, 100.0, _w("A Ptk. 3. §-a helyébe lép:")), (104.9, 112.0, ql),
                                     (114.9, 124.0, _w("alapján szükséges")), (104.9, 136.0, _w("b) ha a feltételek változnak.”"))]])))
    fq = frame("Q", Lq, set(), set())
    assert [it["cls"] for it in fq] == ["B"] and fq[0]["ref"] is None, fq
    # the line parse and the Phase 2.2 replica agree with mt_p22_typography on its own lines
    import mt_p22_typography as T
    with tempfile.TemporaryDirectory() as d:
        open(os.path.join(d, "T.bbox.html"), "w", encoding="utf-8").write(html)
        L22 = T.lines_of(d, "T", d)
    assert [(r["page"], r["x0"], r["y"], r["text"]) for r in L] == L22
    used_idx, used_ex = p22_used(L22)
    assert used_ex and sorted(used_ex) == sorted((w, p, x, t) for (_, w, _, p, x, _, t) in T.calibrate("T", L22))
    assert p22_check("T", L22, used_ex, {"issues": {}}) is None
    reg = {"cal": {"leaf": 0, "parent": 0}, "held": {"leaf": 0, "parent": 0}}
    for (sp, w, *_r) in T.calibrate("T", L22):
        reg[sp][w] += 1
    assert p22_check("T", L22, used_ex, {"issues": {"T": {"counts": reg}}}) == reg
    bad = {"cal": dict(reg["cal"]), "held": dict(reg["held"])}
    bad["cal"]["leaf"] += 1
    try:
        p22_check("T", L22, used_ex, {"issues": {"T": {"counts": bad}}})
        raise AssertionError("unreproduced Phase 2.2 counts were accepted")
    except Refuse:
        pass
    try:
        p22_check("T", L22, used_ex[1:], {"issues": {}})
        raise AssertionError("a differing replica was accepted")
    except Refuse:
        pass
    # Phase 2.2 lines are excluded
    used = {tuple(it["M"]) for it in items if it["cls"] == "W-item"}
    assert not any(it["cls"] == "W-item" for it in frame("T", L, pages, used))
    # the rule: hyphen, indent, fill; a conflict decides nothing
    ki = {tuple(key(r)): r for r in L}
    xr = margins(L)
    assert xr == {} or all(v > 400 for v in xr.values())
    xr = {(2, 0): 490.0}
    s_w = signals(ki[tuple(by["teni a munká"]["L"])], ki[tuple(by["teni a munká"]["M"])], ki[tuple(by["teni a munká"]["ref"])], 10.0, 490.0)
    assert s_w == {"H": True, "I": True, "F": False}, s_w
    s_b = signals(ki[tuple(by["c) ha jogsza"]["L"])], ki[tuple(by["c) ha jogsza"]["M"])], None, 10.0, 490.0)
    assert s_b["F"] and not s_b["H"] and not s_b["I"], s_b
    assert decide({"H": True, "I": False, "F": True}, {"H", "F"}) is None
    assert decide({"H": True, "I": False, "F": True}, {"F"}) == "break"
    assert decide({"H": False, "I": True, "F": False}, {"F", "H"}) is None
    assert decide({"H": False, "I": True, "F": False}, {"I"}) == "cont"
    # hanging indent estimation
    assert hang([10.0] * 29)[0] is None
    assert hang([10.0] * 30)[0] == 10.0
    assert hang([10.0] * 20 + [0.0] * 10)[0] is None
    assert hang([0.0] * 40)[0] is None
    assert abs(cp_upper0(59) - 0.0495) < 1e-3
    # sampling: deterministic, seeded, per-quotation cap, split by quotation
    big = []
    for q in range(1, 81):
        for k in range(6):
            big.append({"issue": "T", "q": q, "cls": "W-item", "page": q, "L": [q, 10.0 * k, 104.9, f"l{k}"], "stratum": "A" if q <= 40 else "B",
                        "M": [q, 10.0 * k + 12, 114.9, f"m{k}"], "ref": None, "qfirst": [q, 10.0]})
    s1, _ = draw_issue("seed-a", "T", [dict(x) for x in big], gate=False)
    s2, _ = draw_issue("seed-a", "T", [dict(x) for x in big], gate=False)
    s3, _ = draw_issue("seed-b", "T", [dict(x) for x in big], gate=False)
    assert [x["L"] for x in s1] == [x["L"] for x in s2] and [x["L"] for x in s1] != [x["L"] for x in s3]
    assert all(sum(1 for x in s1 if x["q"] == q and x["split"] == x2["split"]) <= PER_QUOTE_CAP for x2 in s1 for q in (x2["q"],))
    assert all(len({x["split"] for x in s1 if x["q"] == q}) <= 1 for q in range(1, 81))
    sp = [split_of("seed-a", "T", [q, 10.0]) for q in range(1, 201)]
    assert 60 <= sp.count("held") <= 140, sp.count("held")
    # caps bind per stratum (amendment 1): each stratum fills its own cap
    for st in ("A", "B"):
        n = sum(1 for x in s1 if x["split"] == "cal" and x["stratum"] == st)
        assert n <= CAPS["cal"]["W-item"] and n >= min(CAPS["cal"]["W-item"], 30), (st, n)
    sa, _ = draw_issue("seed-a", "T", [dict(x) for x in big], strata={"A"}, gate=False)
    assert sa and {x["stratum"] for x in sa} == {"A"}
    # the size gate: W-item alone meets no signal's minima, so every stratum is refused unread
    sg, ref = draw_issue("seed-a", "T", [dict(x) for x in big])
    assert sg == [] and set(ref) == {"A", "B"} and ref["A"]["why"].startswith("too few"), ref
    z = {c: 0 for c in CLASSES}
    assert sized({"cal": dict(z, **{"W-item": 30}), "held": dict(z, **{"W-item": 59})}) == ["F"]
    assert sized({"cal": dict(z, **{"W-item": 30}), "held": dict(z, **{"W-item": 58})}) == []
    assert sized({"cal": dict(z, B=30), "held": dict(z, B=59)}) == ["H"]
    assert sized({"cal": dict(z, **{"W-item": 30, "O": 10}), "held": dict(z, O=20, B=39)}) == ["I"]
    assert sized({"cal": dict(z, **{"W-item": 29, "O": 10}), "held": dict(z, O=20, B=39)}) == []
    assert sized({"cal": dict(z, **{"W-item": 30, "O": 10}), "held": dict(z, **{"W-item": 39, "O": 20, "B": 39})}) == ["F", "I"]
    assert upper_bound(big, {"A"}) == min(240, CAPS["cal"]["W-item"] + CAPS["held"]["W-item"])
    assert upper_bound(big, set()) == 0
    # seed commitment and sealed paths
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "seed.txt")
        open(p, "w").write("not the seed")
        try:
            read_seed(p)
            raise AssertionError("a wrong seed was accepted")
        except Refuse:
            pass
    for bad in ("/x/eval/a3/p23/heldout/heldout.json", "/x/njt/a.html"):
        try:
            guard(bad)
            raise AssertionError("a sealed path was accepted")
        except Refuse:
            pass
    # readers
    assert reader_class({"consecutive": True, "m_label": True, "relation": "new_unit"}) == "B"
    assert reader_class({"consecutive": True, "relation": "closing_words"}) == "invalid"
    assert final_class([{"consecutive": True, "relation": "continues_item"}, {"consecutive": True, "relation": "opening_words"}]) == "unresolved"
    assert final_class([{"consecutive": True, "relation": "continues_item"}, {"consecutive": True, "relation": "opening_words"},
                        {"consecutive": True, "relation": "opening_words"}]) == "O"
    assert final_class([{"consecutive": True, "relation": "continues_item"}, {"mt": True}]) == "mt"
    # verdicts: a clean synthetic issue is admissible for F and H; one wrong decision refuses
    def rows_for(wrong_f=False, n=70):
        R = []
        for sp in ("cal", "held"):
            for k in range(n):
                R.append((sp, "W-item", {"H": k % 5 == 0, "I": True, "F": wrong_f and sp == "held" and k == 3}))
                R.append((sp, "B", {"H": False, "I": False, "F": k % 2 == 0}))
                R.append((sp, "O", {"H": False, "I": False, "F": False}))
        return R
    v, _ = verdict_issue(rows_for(), 10.0)
    assert v["F"]["admissible"] and v["H"]["admissible"] and v["I"]["admissible"], v
    v, _ = verdict_issue(rows_for(wrong_f=True), 10.0)
    assert not v["F"]["admissible"] and v["H"]["admissible"]
    R = rows_for()
    R.append(("cal", "O", {"H": False, "I": False, "F": True}))
    v, _ = verdict_issue(R, 10.0)
    assert not v["F"]["admissible"] and v["F"]["wrong"]["cal"] == 1
    R = rows_for()
    R.append(("held", "O", {"H": False, "I": True, "F": False}))
    v, _ = verdict_issue(R, 10.0)
    assert not v["I"]["admissible"] and v["F"]["admissible"]
    v, _ = verdict_issue(rows_for(n=20), 10.0)
    assert not any(x["admissible"] for x in v.values())
    v, _ = verdict_issue(rows_for(), None)
    assert not v["I"]["admissible"]
    # score end to end on the synthetic page: readers confirm, too few items -> refused, no guess
    man = {"issues": {"T": {}}, "sample": [dict(it, split="held", id=f"c23-{n:04d}") for n, it in enumerate(items, 1)]}
    ans = {}
    for it in man["sample"]:
        rel = {"W-item": "continues_item", "W-para": "continues_paragraph", "O": "opening_words", "B": "new_unit"}[it["cls"]]
        a = {"consecutive": True, "m_label": it["cls"] == "B", "relation": rel}
        ans[it["id"]] = [a, a]
    r = score(man, {"T": L}, ans)
    st = items[0]["stratum"]
    rs = r["issues"]["T"]["strata"][st]
    assert r["issues"]["T"]["admissible"] is False and rs["rejected"]["class_differs"] == 0
    assert rs["confirmed"]["held"]["B"] == 4
    assert rs["comparison"]["held_no_layout"]["none"] == len(items) and "held_geometry_disabled" in rs["comparison"]
    ans[man["sample"][0]["id"]] = [{"consecutive": False}, {"consecutive": False}]
    r = score(man, {"T": L}, ans)
    assert r["issues"]["T"]["strata"][st]["why"].startswith("frame unreliable")
    # verdicts are per stratum: items of one stratum never count in another
    man2 = {"issues": {"T": {}}, "sample": [dict(it, stratum=("s1" if k % 2 else "s2")) for k, it in enumerate(man["sample"])]}
    r2 = score(man2, {"T": L}, ans)["issues"]["T"]["strata"]
    assert {k: v["sampled"] for k, v in r2.items()} == {"s1": len(items) // 2, "s2": len(items) - len(items) // 2}, r2
    # effective evidence: items, quotations, pages and instruments, with bounds; simultaneous bounds
    ev = r2["s1"]["per_signal"]["H"]["evidence"]
    assert set(ev["n"]) == {"items", "quotations", "pages", "instruments"} and ev["n"]["items"] >= ev["n"]["quotations"] >= 1
    assert ev["simultaneous95"]["items"] > ev["bound95"]["items"]
    assert abs(bound0(50) - 0.0582) < 1e-4 and abs(bound0(100) - 0.0295) < 1e-4 and abs(bound0(149) - 0.0199) < 1e-4
    assert abs(bound0(213) - 0.0140) < 1e-4 and abs(bound0(265) - 0.0112) < 1e-4 and bound0(0) == 1.0
    held = [{"issue": "T", "q": 1, "page": 1, "doc": 1, "cls": "B"}, {"issue": "T", "q": 1, "page": 1, "doc": 1, "cls": "B"},
            {"issue": "T", "q": 2, "page": 2, "doc": 1, "cls": "B"}, {"issue": "T", "q": 3, "page": 2, "doc": 2, "cls": "W-item"}]
    assert evidence(held, "H")["n"] == {"items": 3, "quotations": 2, "pages": 2, "instruments": 1}
    assert evidence(held, "F")["n"]["items"] == 1 and evidence(held, "I")["n"]["items"] == 3
    # planning: the adaptive allocation meets the minima of every supportable signal within 265
    fw = {"W-item": 0, "W-para": 700, "O": 0, "B": 500}
    ad = allocate(fw)
    assert can_qualify(fw)[0] == ["H"] and can_qualify(fw, ad)[0] == ["F", "H"], (can_qualify(fw), ad)
    assert sum(ad[sp][c] for sp in ad for c in CLASSES) <= 265
    assert allocate({"W-item": 40, "W-para": 0, "O": 0, "B": 30}) == {sp: {c: 0 for c in CLASSES} for sp in ("cal", "held")}
    rich = {"W-item": 400, "W-para": 100, "O": 80, "B": 400}
    assert can_qualify(rich, allocate(rich))[0] == ["F", "H", "I"]
    try:
        allocate(rich, total=100)
        raise AssertionError("an allocation over the stratum total was accepted")
    except Refuse:
        pass
    # E7, E6 and logged pages are all excluded
    assert named_pages("I", {"I": [1]}, {"I": [2], "J": [9]}, {"I": [3]}) == {1, 2, 3}
    import mt_p23_exposure as X
    orig = X.readjudication_pages
    X.readjudication_pages = lambda data: {"R-1": {"sources": [{"issue": "2099-001", "pages": [1]}]}}
    try:
        readj_registered("/nonexistent")
        raise AssertionError("an unregistered re-adjudication page set was accepted")
    except Refuse:
        pass
    finally:
        X.readjudication_pages = orig
    # an unresolved inspection log line refuses the exclusion sources (and so plan and draw)
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "eval", "a3", "p23", "x"))
        open(os.path.join(d, "eval", "a3", "p23", "x", "inspected.jsonl"), "w").write('{"what": "something", "date": "d"}\n')
        try:
            exclusion_sources(d)
            raise AssertionError("an unresolved inspection line was accepted")
        except Refuse:
            pass
    # planning: capped expectation, qualification, downstream provisions
    big_b = {"W-item": 200, "W-para": 0, "O": 60, "B": 200}
    assert can_qualify(big_b)[0] == ["F", "H", "I"]
    assert can_qualify({"W-item": 70, "W-para": 0, "O": 0, "B": 0}) == ([], [])
    assert can_qualify({"W-item": 200, "W-para": 0, "O": 0, "B": 0}) == ([], ["F"])
    assert expected_sample(big_b)["held"]["B"] == CAPS["held"]["B"] and expected_sample({"B": 10})["cal"]["B"] == 5
    g = {"provisions": {"p1": {"sufficient_sets": [["r1"], ["x", "r2"]]}, "p2": {"sufficient_sets": [["x"]]},
                        "p3": {"sufficient_sets": [["r1", "r2"]]}}}
    assert downstream(g, ["p1", "p2", "p3"], ["r1"]) == (["p1"], ["p1", "p3"])
    assert downstream(g, ["p1", "p2", "p3"], ["r1", "r2"]) == (["p1", "p3"], ["p1", "p3"])
    assert downstream(g, ["p2"], ["r1"]) == ([], [])
    # a stratum refused at the draw stays refused in the score, never admissible
    man["issues"]["T"] = {"strata_refused": {"x|1col|596x842": {"why": "too few items for any signal"}}}
    r = score(man, {"T": L}, ans)
    assert r["issues"]["T"]["strata"]["x|1col|596x842"]["admissible"] is False
    # strata from structure only: kind of the host instrument, annex, columns, page geometry
    assert roman("LXXXVI") == 86 and roman("XIV") == 14 and roman("MCMXC") == 1990
    assert heading("2099. évi XII. törvény", "a valamiről") == ("act", "TV/2099/12")
    assert heading("A Kormány 12/2099. (I. 5.) Korm.", "rendelete a valamiről") == ("decree", None)
    assert heading("Az Országgyűlés 3/2099. (II. 1.) OGY határozata", "") == ("resolution", None)
    assert heading("A Ptk. 9. §-a helyébe lép:", "") is None
    assert annex_heading("1. melléklet a 2099. évi I. törvényhez", "") and annex_heading("2. melléklet", "")
    assert annex_heading("1. melléklet a 310/2099. (XII. 18.) Korm. rendelet-", "hez a")
    assert not annex_heading("5. számú melléklet V. pontjában a „szöveg” szövegrész helyébe", "")
    assert not annex_heading("melléklet szerinti összeg", "")
    assert heading("2012. évi I. törvény (a továbbiakban: Mt.) 99. §-a", "") is None
    assert heading("2011. évi CLXIV. törvény", "a) ha", "A nemzeti valamiről szóló") is None
    assert heading("2011. évi CLXIV. törvény", "módosítása", "A nemzeti valamiről szóló") is None
    assert heading("2011. évi CLXIV. törvény", "a valamiről", "Törvények") == ("act", "TV/2011/164")
    assert heading("A Kormány 12/2099. (I. 5.) Korm. rendelete alapján a", "miniszter") is None
    pg = _page()
    act = [(89.4, 60.0, _w("2099. évi I. törvény")), (89.4, 72.0, _w("a próbáról"))] + pg
    two = [(60.0, 100.0 + 12 * k, _w("egy kettő három négy öt hat hét")) for k in range(6)] + \
          [(320.0, 100.0 + 12 * k, _w("egy kettő három négy öt hat hét")) for k in range(6)]
    anx = [(89.4, 90.0, _w("1. melléklet a 2099. évi I. törvényhez"))] + _page()[1:]
    Ls = annotate(parse_bbox(_bbox([act, two, anx])))
    pls = page_layout(Ls)
    assert pls[1] == (1, "596x842") and pls[2] == (2, "596x842") and pls[3][0] == 1, pls
    assert {stratum_of(r, pls) for r in Ls if r["page"] == 1 and not r["furn"]} == {"act|1col|596x842"}
    assert {stratum_of(r, pls) for r in Ls if r["page"] == 3 and not r["furn"]} == {"act-annex|1col|596x842"}
    # a heading inside a quotation never changes the host
    qh = [(89.4, 60.0, _w("2099. évi I. törvény")), (89.4, 72.0, _w("12. § A Ptk. a következő 3. §-sal egészül ki:")),
          (89.4, 84.0, _w("„3. § A szöveg itt kezdődik és")), (89.4, 96.0, _w("2098. évi V. törvény")), (89.4, 108.0, _w("vége.”"))]
    Lh = annotate(parse_bbox(_bbox([qh])))
    assert {r["inst"] for r in Lh if not r["furn"]} == {"TV/2099/1"}, [(r["text"], r["inst"]) for r in Lh]
    # an unclosed quotation mark (a dropped, over-long quotation) does not hide later headings
    pages_u = [[(89.4, 60.0, _w("„nyitva marad"))] + [(89.4, 70.0 + 0.5 * k, _w("sor")) for k in range(MAX_QUOTE_LINES)]]
    pages_u.append([(89.4, 60.0, _w("2099. évi VII. törvény")), (89.4, 72.0, _w("a próbáról"))])
    Lu = annotate(parse_bbox(_bbox(pages_u)))
    assert Lu[-1]["inst"] == "TV/2099/7" and Lu[-1]["doc"] == 1 and Lu[0]["q"] is None, Lu[-1]
    assert in_scope({"target_strata": ["a"], "frame_by_stratum": {"a": {}, "b": {}}}, "target") == {"a"}
    assert in_scope({"target_strata": ["a"], "frame_by_stratum": {"a": {}, "b": {}}}, "all") == {"a", "b"}
    fs = frame("S", Ls, set(), set())
    assert {it["stratum"] for it in fs} == {"act|1col|596x842", "act-annex|1col|596x842"}
    tg, tm, tp = target_strata(Ls, pls, "TV/2099/1", ["TV/2099/1 § 12 (1)"])
    # the carrier segment runs from its heading to the next section heading, over pages 1-3
    assert tg == ["act-annex|1col|596x842", "act|1col|596x842", "act|2col|596x842"] and not tm, (tg, tm)
    assert tp == {"TV/2099/1 § 12 (1)": tg}
    tg, tm, tp = target_strata(Ls, pls, "TV/2099/2", ["TV/2099/2 § 12 (1)"])
    assert tg == [] and tm == ["TV/2099/2 § 12 (1)"] and tp == {"TV/2099/2 § 12 (1)": []}
    # host instruments are counted for clustering: the heading opens a new one
    assert {r["doc"] for r in Ls if not r["furn"]} == {1} and {it["doc"] for it in fs} == {1}
    # E6: pages named by A2c.6 packets are excluded, with the Mt. pages
    assert exclusions(L, flagged, [2, 99])[0] == [1, 2] and exclusions(L, flagged, [])[0] == [1]
    assert not frame("T", L, set(exclusions(L, flagged, [2])[0]), set())
    with tempfile.TemporaryDirectory() as d:
        b = os.path.join(d, "eval", "a2c6", "audit")
        for sub in ("records", "instruments", "matching", "thirdreader"):
            os.makedirs(os.path.join(b, sub))
        json.dump([{"source": {"pdf": "/x/mk/pdf/2099-001.pdf", "pdf_pages": [3, 5]}}], open(os.path.join(b, "records", "batch-01.json"), "w"))
        json.dump({"instrument": "TV/2099/1", "pdf": "/x/mk/pdf/2099-002.pdf", "pdf_pages": [7, 7]}, open(os.path.join(b, "instruments", "I-001.json"), "w"))
        json.dump({"instrument": "TV/2099/1", "pdf_pages": [8, 9]}, open(os.path.join(b, "matching", "M-001.json"), "w"))
        pgs, dg = a2c6_pages(d)
        assert pgs == {"2099-001": [3, 4, 5], "2099-002": [7, 8, 9]} and len(dg) == 64, pgs
        try:
            a2c6_registered(d)
            raise AssertionError("an unregistered A2c.6 page set was accepted")
        except Refuse:
            pass
        json.dump({"instrument": "TV/2099/9", "pdf_pages": [1, 1]}, open(os.path.join(b, "thirdreader", "T-001.json"), "w"))
        try:
            a2c6_pages(d)
            raise AssertionError("a third-reader packet without an instrument packet was accepted")
        except Refuse:
            pass
    # default 4: typography alone never resolves; conflicts keep uncertainty
    assert resolve("break", [("designation", "closer")]) == ("closer", None)
    assert resolve("cont", [("label-sequence", "leaf")]) == ("leaf", None)
    assert resolve("break", []) == (None, "no-structural-corroboration")
    assert resolve(None, [("designation", "closer")]) == (None, "no-layout-decision")
    assert resolve("cont", [("designation", "closer")]) == (None, "layout-structure-conflict")
    assert resolve("break", [("designation", "closer"), ("section-boundary", "leaf")]) == (None, "structure-conflict")
    assert resolve("break", [("designation", "closer")], view="leaf") == (None, "layout-view-conflict")
    assert resolve("break", [("designation", "closer")], view="closer") == ("closer", None)
    for badc in ([("typography", "closer")], [("hanging-indent", "leaf")], [("designation", "parent")]):
        try:
            resolve("break", badc)
            raise AssertionError("a non-structural corroboration was accepted")
        except Refuse:
            pass
    # default 5: the comparison drops exactly the coordinate signals
    assert geometry_disabled(["F", "H", "I"]) == ["H"] and geometry_disabled(["F", "I"]) == []
    dec, per = held_decisions([("held", "B", {"H": False, "I": False, "F": True}), ("cal", "B", {"H": False, "I": False, "F": True})], ["F"])
    assert dec == {"cont_ok": 0, "break_ok": 1, "wrong": 0, "none": 0} and per == ["break"]
    dec, _ = held_decisions([("held", "B", {"H": False, "I": False, "F": True})], geometry_disabled(["F"]))
    assert dec["none"] == 1
    # the draw refuses until the lead's budget is registered
    if BUDGET is None:
        try:
            cmd_draw(argparse.Namespace(data="/nonexistent", out="/nonexistent", seed_file="/nonexistent"))
            raise AssertionError("a draw without a registered budget was accepted")
        except Refuse:
            pass
    print("mt_p23_cal_sample self-test: ok")


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        self_test()
        return 0
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    pl = sub.add_parser("plan")
    pl.add_argument("--data", required=True)
    pl.add_argument("--out", required=True)
    pl.add_argument("--reference-a")
    pl.add_argument("--reference-c")
    d = sub.add_parser("draw")
    d.add_argument("--data", required=True)
    d.add_argument("--seed-file", required=True)
    d.add_argument("--out", required=True)
    s = sub.add_parser("score")
    s.add_argument("--data", required=True)
    s.add_argument("--seed-file", required=True)
    s.add_argument("--dir", required=True)
    s.add_argument("--reading", action="append", required=True)
    a = ap.parse_args()
    try:
        {"plan": cmd_plan, "draw": cmd_draw, "score": cmd_score}[a.cmd](a)
    except Refuse as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
