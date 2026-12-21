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

**Commands.**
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

VERSION = "cik-a3-p23-cal/1"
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
CAPS = {"cal": {"W-item": 60, "W-para": 20, "O": 30, "B": 60},
        "held": {"W-item": 60, "W-para": 30, "O": 40, "B": 80}}
MIN = {"h_cal_witem": 30,
       "F": {"cal_cont": 30, "held_cont": 59, "held_correct": 5},
       "H": {"cal_b": 30, "held_b": 59, "held_correct": 5},
       "I": {"cal_o": 10, "held_o": 20, "held_ob": 59, "held_correct": 10}}
FRAME_DEFECT_MAX = 0.10
CLASSES = ("W-item", "W-para", "O", "B")
CONT = ("W-item", "W-para", "O")

SEALED = ("eval/a3/p23/heldout", "/njt/", "phase2/readers", "phase2/scores", "p21/eval", "eval-dev")

POINT = re.compile(r"^([a-z]{1,3})\)\s")
NUMBERED = re.compile(r"^(\d{1,3})\.\s(?!§)")
PARA = re.compile(r"^\((\d+[a-z]?)\)\s")
SECTION = re.compile(r"^(\d+(?:/[A-Z])?)\.\s*§")
LINE = re.compile(r'<line xMin="([0-9.]+)" yMin="([0-9.]+)" xMax="([0-9.]+)" yMax="([0-9.]+)">(.*?)</line>', re.S)
WORDC = re.compile(r'<word xMin="([0-9.]+)" yMin="([0-9.]+)" xMax="([0-9.]+)" yMax="([0-9.]+)">(.*?)</word>', re.S)
PAGEW = re.compile(r'^\s*width="([0-9.]+)"')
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
        for lm in LINE.finditer(page):
            words = [(float(w.group(1)), float(w.group(3)), fold(w.group(5))) for w in WORDC.finditer(lm.group(5))]
            x0, y0, x1, y1 = (float(lm.group(k)) for k in (1, 2, 3, 4))
            res.append({"page": pno, "x0": x0, "y": y0, "x1": x1, "y1": y1, "pw": pw,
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
    amending-act section segment it belongs to"""
    depth, qid, nq, seg = 0, None, 0, 0
    for r in L:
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
    return L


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
            items.append({"issue": issue, "q": qid, "cls": cls, "page": Lr["page"],
                          "L": list(key(Lr)), "M": list(key(Mr)),
                          "ref": list(key(Q[ref])) if ref is not None else None,
                          "qfirst": [Q[0]["page"], round(Q[0]["y"], 1)]})
    return items


def split_of(seed, issue, qfirst):
    return "held" if sha(f"{seed}|{issue}|{qfirst[0]}|{qfirst[1]:.1f}".encode())[0] in "01234567" else "cal"


def draw_issue(seed, issue, items):
    """the sample: per split and class a seeded shuffle, at most PER_QUOTE_CAP per quotation and
    class, up to CAPS"""
    for it in items:
        it["split"] = split_of(seed, issue, it["qfirst"])
    out = []
    for sp in ("cal", "held"):
        for c in CLASSES:
            pool = sorted((it for it in items if it["split"] == sp and it["cls"] == c),
                          key=lambda it: (it["L"][0], it["L"][1], it["L"][2], it["M"][1]))
            random.Random(f"{seed}/{issue}/{sp}/{c}").shuffle(pool)
            per, took = {}, []
            for it in pool:
                if len(took) >= CAPS[sp][c]:
                    break
                if per.get(it["q"], 0) >= PER_QUOTE_CAP:
                    continue
                per[it["q"]] = per.get(it["q"], 0) + 1
                took.append(it)
            out += took
    return out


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
    e = os.path.join(data, "eval", "a3")
    logs = sorted(os.path.join(e, "p23", d, "inspected.jsonl") for d in os.listdir(os.path.join(e, "p23"))
                  if d != "heldout" and os.path.isfile(os.path.join(e, "p23", d, "inspected.jsonl")))
    carriers, digests = {}, {}
    for p in logs:
        digests[os.path.relpath(p, data)] = fsha(p)
        for ln in open(p, encoding="utf-8"):
            if not ln.strip():
                continue
            r = json.loads(ln)
            if "unit" not in r or "section" not in r:
                raise Refuse(f"{p}: an inspection line without unit and section")
            carriers.setdefault(r.get("instrument", ""), set()).add(r.get("carrier", ""))
    g = os.path.join(e, "p23", "dep", "graph.json")
    digests[os.path.relpath(g, data)] = fsha(g)
    for v in json.load(open(g, encoding="utf-8"))["modes"].values():
        for r in v["roots"].values():
            if r.get("instrument") and r.get("carrier"):
                carriers.setdefault(r["instrument"], set()).add(r["carrier"])
    return carriers, digests


def cmd_draw(a):
    seed = read_seed(a.seed_file)
    data = guard(a.data)
    out = guard(a.out)
    if os.path.exists(os.path.join(out, "manifest.json")):
        raise Refuse("a draw already exists here; never re-drawn")
    os.makedirs(out, exist_ok=True)
    import mt_p22_typography as T
    cache22 = os.path.join(data, "eval", "a3", "p22", "own", "typo", "bbox")
    calp = os.path.join(data, "eval", "a3", "p22", "own", "typo", "calibration.json")
    calibration = json.load(open(calp, encoding="utf-8"))
    carriers, digests = exclusion_sources(data)
    digests[os.path.relpath(calp, data)] = fsha(calp)
    idx = {}
    for ln in open(os.path.join(data, "eval", "a2c6", "devq", "views", "mk", "instruments", "index.jsonl"), encoding="utf-8"):
        r = json.loads(ln)
        idx.setdefault(r["key"], set()).add(r["issue"])
    tool = os.path.abspath(__file__)
    man = {"version": VERSION, "seed_sha256": SEED_SHA256, "tool_sha256": fsha(tool),
           "p22_tool_sha256": fsha(T.__file__), "pdftotext": subprocess.run(["pdftotext", "-v"], capture_output=True, text=True).stderr.splitlines()[0],
           "params": {k: globals()[k] for k in ("TOL_COL", "HANG_MIN", "HANG_SHARE", "G_FILL", "XR_MIN_WORDS", "XR_MIN_LINES", "XR_PCT",
                                              "V_PITCH", "SAME_X", "LOOKAHEAD", "MAX_QUOTE_LINES", "PER_QUOTE_CAP", "CAPS", "MIN", "FRAME_DEFECT_MAX")},
           "exclusion_sources": digests, "issues": {}, "sample": []}
    sample = []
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
        flagged, misses = mt_segments(L, cs)
        excluded_pages = sorted({r["page"] for r in L if r["seg"] in flagged})
        if not flagged:
            raise Refuse(f"{issue}: no Mt.-directed section detected (the population issue must hold one)")
        items = frame(issue, L, set(excluded_pages), used_keys)
        drawn = draw_issue(seed, issue, items)
        fc = {sp: {c: sum(1 for it in items if it["split"] == sp and it["cls"] == c) for c in CLASSES} for sp in ("cal", "held")}
        man["issues"][issue] = {"instrument": POPULATION[issue], "pdf_sha256": pdf_sha, "bbox_sha256": fsha(bp),
                                "lines": len(L), "quotations": len({r["q"] for r in L if r["q"] is not None}),
                                "mt_segments": len(flagged), "excluded_pages": excluded_pages, "detector_misses": misses,
                                "p22_lines_excluded": len(used_keys), "p22_counts_reproduced": p22,
                                "frame": fc, "sample": {sp: {c: sum(1 for it in drawn if it["split"] == sp and it["cls"] == c)
                                                             for c in CLASSES} for sp in ("cal", "held")}}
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

def score(man, lines_by_issue, answers):
    """per-issue verdicts from the manifest, the issues' lines and the readers' answers
    ({id: [answer, ...]} in reader order)"""
    res = {"issues": {}, "exposure": []}
    for issue in sorted(man["issues"]):
        L = lines_by_issue[issue]
        ki = {tuple(key(r)): r for r in L}
        xr = margins(L)
        its = [it for it in man["sample"] if it["issue"] == issue]
        conf, rej = [], {"unresolved": 0, "invalid": 0, "mt": 0, "class_differs": 0}
        for it in its:
            fc = final_class(answers.get(it["id"], []))
            if fc == "mt":
                res["exposure"].append({"id": it["id"], "issue": issue, "page": it["page"]})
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
        adm = sorted(s for s, v in sig.items() if v["admissible"])
        if defect > FRAME_DEFECT_MAX:
            adm, why = [], f"frame unreliable: {defect:.1%} of sampled items not confirmed"
        else:
            why = None if adm else "no admissible signal"
        dec = {"cont_ok": 0, "break_ok": 0, "wrong": 0, "none": 0}
        for sp, c, g in rows:
            if sp != "held":
                continue
            d = decide(g, set(adm))
            if d is None:
                dec["none"] += 1
            elif (d == "cont") == (c in CONT):
                dec["cont_ok" if d == "cont" else "break_ok"] += 1
            else:
                dec["wrong"] += 1
        if dec["wrong"]:
            adm, why = [], "combined rule wrong on the held-out split"
        res["issues"][issue] = {"admissible": bool(adm), "signals": adm, "why": why, "h": h, "h_n": hn, "h_share": hshare,
                                "confirmed": cnt, "rejected": rej, "unconfirmed_share": round(defect, 4),
                                "per_signal": sig, "held_combined": dec}
    return res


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
    print(json.dumps({i: (v["admissible"], v["signals"], v["why"]) for i, v in res["issues"].items()}, ensure_ascii=False))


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
    for q in range(1, 41):
        for k in range(6):
            big.append({"issue": "T", "q": q, "cls": "W-item", "page": q, "L": [q, 10.0 * k, 104.9, f"l{k}"],
                        "M": [q, 10.0 * k + 12, 114.9, f"m{k}"], "ref": None, "qfirst": [q, 10.0]})
    s1 = draw_issue("seed-a", "T", [dict(x) for x in big])
    s2 = draw_issue("seed-a", "T", [dict(x) for x in big])
    s3 = draw_issue("seed-b", "T", [dict(x) for x in big])
    assert [x["L"] for x in s1] == [x["L"] for x in s2] and [x["L"] for x in s1] != [x["L"] for x in s3]
    assert all(sum(1 for x in s1 if x["q"] == q and x["split"] == x2["split"]) <= PER_QUOTE_CAP for x2 in s1 for q in (x2["q"],))
    assert all(len({x["split"] for x in s1 if x["q"] == q}) <= 1 for q in range(1, 41))
    sp = [split_of("seed-a", "T", [q, 10.0]) for q in range(1, 201)]
    assert 60 <= sp.count("held") <= 140, sp.count("held")
    assert sum(1 for x in s1 if x["split"] == "cal") <= CAPS["cal"]["W-item"]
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
    assert r["issues"]["T"]["admissible"] is False and r["issues"]["T"]["rejected"]["class_differs"] == 0
    assert r["issues"]["T"]["confirmed"]["held"]["B"] == 4
    ans[man["sample"][0]["id"]] = [{"consecutive": False}, {"consecutive": False}]
    r = score(man, {"T": L}, ans)
    assert r["issues"]["T"]["why"].startswith("frame unreliable")
    print("mt_p23_cal_sample self-test: ok")


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        self_test()
        return 0
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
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
        cmd_draw(a) if a.cmd == "draw" else cmd_score(a)
    except Refuse as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
