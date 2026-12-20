#!/usr/bin/env python3
"""Experimental A3, Phase 2.3 (2.3a): payload recovery from the gazette PDF's glyph geometry
(docs/a3/mt-p23-mth.md).

**The problem.** On tightly justified pages pdftotext's raw mode drops word spaces; the repair
(tools/mk_text.py --respace, `cik-repair-policy/1`) puts back the word boundaries pdftotext's
default mode finds, and a record whose payload rests on such a space inside its quotation is
held (`pre_payload_repair`): the text alone cannot tell a glued pair from a split word. The
repair also leaves some glued pairs alone on purpose ("asaját": a lone letter before a
lowercase word is never split), so the repaired payload can lack spaces the print has.

**The evidence.** The PDF's content streams position every glyph (tools/a3_pdf_glyphs.py). This
tool decides, for every pair of consecutive non-space characters on one line of a payload,
whether the print separates them, from the horizontal distance between the first glyph's end
(its advance width) and the second glyph's start, in units of the font size (em):

| Gap g (em) | Decision |
| --- | --- |
| g < LOW (0.05) | no space (letter spacing, kerning) |
| g >= HIGH (0.10) | a space |
| otherwise | ambiguous: the payload is not established (typed C) |

The thresholds are checked per issue: the issue's whole glyph-gap histogram must have a valley
there (at most VALLEY_MAX of all same-line pairs in [LOW, HIGH)), else every payload of the issue
abstains (`uncalibrated`). On 2012-080 (TV/2012/86) 1 of 246,000 pairs lies in the band (a word
gap at 0.106 em), intra-word gaps run up to 0.05, word gaps from 0.106.

**Payload boundaries.** The payload is the quotation the inventory (or any caller) names, by its
character span in the instrument's view. The tool establishes, independently of the text repair:
- the opening mark („ or ") immediately before the span and the closing mark (” or ") right after
  it, each aligned to a glyph of the PDF (`boundary`), so the span's ends are printed marks;
- the line structure: every view line of the span is located, in order, as a whole line of the
  repaired issue text (view folds õ û → ő ű undone), lines between them only page furniture
  (running heads, page numbers, empty lines, footnotes) at a page break;
- each line's page (form feeds of the source text) and each character's glyph (sequence
  alignment of the page's source characters with the page's glyphs; a payload character without
  a glyph, or a glyph pair split across baselines or font sizes within one text line, abstains).
Line breaks are kept as the view has them (the pipeline's treatment of line ends is unchanged);
only spaces inside a line are decided.

**Output** per payload: `established` (bool), the uncertainty (`typed` ["C"] and why) when not,
the original (view) text, the recovered text (view text with every in-line space set by the
geometry), the whitespace-collapsed forms of both, and every decision that differs from the
repaired text or rests on a repair insertion: `kind` in
`repair_confirmed` (an inserted space the print has), `repair_refuted` (an inserted space the
print lacks), `missing_space` (the print separates, the text does not), `source_refuted` (a
space of the untouched extraction the print lacks), with page, gap, glyph x and characters. The
pre-repair evidence (source text line, repair offsets) is kept with each line.

  tools/a3_payload_geometry.py --mk DIR --issue 2012-080 --view VIEW --inventory INV.json --out GEOM.json
  tools/a3_payload_geometry.py --self-test
"""
import argparse
import bisect
import difflib
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_pdf_glyphs  # noqa: E402

VERSION = "cik-a3-p23-payload-geometry/1"
LOW, HIGH = 0.05, 0.10
VALLEY_MAX = 1e-4
FOLD = {"õ": "ő", "Õ": "Ő", "û": "ű", "Û": "Ű", " ": " "}
OPEN, CLOSE = "„\"", "”\""


def fold(c):
    return FOLD.get(c, c) if c else c


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def ws(s):
    return " ".join(s.split())


# ---- the issue: source, repair, pages, glyphs ------------------------------------------------

class Issue:
    def __init__(self, mk, issue, glyph_pages=None):
        self.key = issue
        self.paths = {"pdf": os.path.join(mk, "pdf", issue + ".pdf"),
                      "source": os.path.join(mk, "text-source", issue + ".txt"),
                      "repaired": os.path.join(mk, "text-raw", issue + ".txt"),
                      "repair": os.path.join(mk, "text-repair", issue + ".json")}
        self.source = open(self.paths["source"], encoding="utf-8").read()
        self.repaired = open(self.paths["repaired"], encoding="utf-8").read()
        ins = []
        if os.path.exists(self.paths["repair"]):
            rm = json.load(open(self.paths["repair"], encoding="utf-8"))
            if rm["repaired_sha256"] != hashlib.sha256(self.repaired.encode()).hexdigest():
                raise ValueError("the repair map does not describe the repaired text")
            ins = rm["inserted_spaces_at"]
        # repaired index -> source index (None for an inserted space)
        self.rep2src, k, j = [], 0, 0
        insset = sorted(ins)
        p = 0
        for i, c in enumerate(self.repaired):
            if p < len(insset) and insset[p] + p == i and c == " ":
                self.rep2src.append(None)
                p += 1
            else:
                self.rep2src.append(j)
                j += 1
        if j != len(self.source) or p != len(insset):
            raise ValueError("repaired text is not the source plus the mapped spaces")
        self.inserted = len(insset)
        self.ff = [i for i, c in enumerate(self.source) if c == "\f"]
        self.glyphs = glyph_pages if glyph_pages is not None else a3_pdf_glyphs.glyphs(self.paths["pdf"])
        self._align = {}

    def page_of(self, src):
        return bisect.bisect_right(self.ff, src) + 1

    def page_range(self, page):
        a = self.ff[page - 2] + 1 if page >= 2 else 0
        b = self.ff[page - 1] if page - 1 < len(self.ff) else len(self.source)
        return a, b

    def align(self, page):
        """source index -> glyph index on the page, for non-space source characters"""
        if page in self._align:
            return self._align[page]
        g = self.glyphs.get(page)
        if g is None or isinstance(g, str):
            self._align[page] = None
            return None
        a, b = self.page_range(page)
        sidx = [i for i in range(a, b) if not self.source[i].isspace()]
        s = "".join(fold(self.source[i]) for i in sidx)
        gidx = [k for k, x in enumerate(g) if not (x["ch"] or "\x00").isspace()]
        gs = "".join(fold(g[k]["ch"]) or "\x00" for k in gidx)
        m = {}
        for blk in difflib.SequenceMatcher(None, s, gs, autojunk=False).get_matching_blocks():
            for t in range(blk.size):
                m[sidx[blk.a + t]] = gidx[blk.b + t]
        self._align[page] = m
        return m

    def histogram_check(self):
        n = band = 0
        for g in self.glyphs.values():
            if isinstance(g, str):
                continue
            for x, y in zip(g, g[1:]):
                if not same_line(x, y) or (x["ch"] or "").isspace() or (y["ch"] or "").isspace():
                    continue
                gap = (y["x0"] - x["x1"]) / x["size"]
                n += 1
                band += LOW <= gap < HIGH
        return {"pairs": n, "in_band": band, "share": band / n if n else None,
                "calibrated": bool(n) and band / n <= VALLEY_MAX}


def same_line(x, y):
    return abs(x["y"] - y["y"]) <= 0.2 * x["size"] and abs(x["size"] - y["size"]) < 0.01 and x["size"] > 0


# ---- locating a view span in the issue ----------------------------------------------------------

def unfold_eq(view_line, issue_line):
    if len(view_line) != len(issue_line):
        return False
    return all(a == b or a == fold(b) for a, b in zip(view_line, issue_line))


def locate_lines(issue, view, b, e):
    """the view lines covering [b, e) as (view_start, issue_start, length) of whole issue lines,
    in order; None with a reason when a line is not found or not unique"""
    ls = view.rfind("\n", 0, b) + 1
    out = []
    rep = issue.repaired
    starts = [0] + [i + 1 for i, c in enumerate(rep) if c in "\n\f"]
    ends = {}
    for s in starts:
        k = s
        while k < len(rep) and rep[k] not in "\n\f":
            k += 1
        ends[s] = k
    pos = None
    while ls < e:
        le = view.find("\n", ls)
        le = len(view) if le < 0 else le
        line = view[ls:le]
        if not line.strip():  # an empty view line (kept at a page break) carries no character
            ls = le + 1
            continue
        if pos is None:
            cand = [s for s in starts if unfold_eq(line, rep[s:ends[s]])]
            if len(cand) != 1:
                return None, f"first line found {len(cand)} times in the issue text"
            pos = cand[0]
        else:
            k = bisect.bisect_right(starts, pos)
            skipped = 0
            while k < len(starts) and not unfold_eq(line, rep[starts[k]:ends[starts[k]]]):
                skipped += 1
                k += 1
                if skipped > 12:
                    return None, "a view line is not the next issue line (more than 12 lines between)"
            if k >= len(starts):
                return None, "a view line is not in the issue text"
            between = rep[ends[pos]:starts[k] + 1]
            if skipped and "\f" not in between and len(ws(between)) > 0:
                return None, "lines between two payload lines without a page break"
            pos = starts[k]
        out.append((ls, pos, le - ls))
        ls = le + 1
    return out, None


# ---- deciding the spaces ---------------------------------------------------------------------------

def decide(issue, view, b, e):
    lines, why = locate_lines(issue, view, b, e)
    res = {"span": [b, e], "established": False, "original": view[b:e]}
    if lines is None:
        res.update(typed=["C"], why="line structure: " + why)
        return res
    decisions, line_ev = [], []
    newtext = list(view[b:e])
    abstain = None
    for vs, is_, n in lines:
        lo, hi = max(vs, b), min(vs + n, e)
        # (view index, repaired index) of the non-space characters of the line inside the span
        chars = [(v, is_ + (v - vs)) for v in range(lo, hi) if not view[v].isspace()]
        src0 = issue.rep2src[is_] if issue.rep2src[is_] is not None else issue.rep2src[is_ + 1]
        page = issue.page_of(src0)
        line_ev.append({"view": [vs, vs + n], "issue_line": [is_, is_ + n], "page": page,
                        "source_line": issue.source[src0:src0 + n].split("\n")[0],
                        "inserted_in_line": [r - is_ for r in range(is_, is_ + n) if issue.rep2src[r] is None]})
        m = issue.align(page)
        if m is None:
            abstain = abstain or f"page {page}: {issue.glyphs.get(page)}"
            continue
        g = issue.glyphs[page]
        for (v1, r1), (v2, r2) in zip(chars, chars[1:]):
            s1, s2 = issue.rep2src[r1], issue.rep2src[r2]
            k1, k2 = m.get(s1), m.get(s2)
            between = range(r1 + 1, r2)
            text_space = len(between) > 0
            inserted = any(issue.rep2src[r] is None for r in between)
            d = {"view": [v1, v2], "page": page, "chars": view[v1] + view[v2], "text_space": text_space,
                 "inserted": inserted}
            if k1 is None or k2 is None:
                d["decision"] = "unaligned"
                abstain = abstain or f"page {page}: a character without a glyph at view {v1 if k1 is None else v2}"
                decisions.append(d)
                continue
            x, y = g[k1], g[k2]
            if not same_line(x, y) or k2 < k1:
                d["decision"] = "cross"
                abstain = abstain or f"page {page}: glyphs of one text line on two baselines at view {v1}"
                decisions.append(d)
                continue
            gap = (y["x0"] - x["x1"]) / x["size"]
            d.update(gap=round(gap, 4), x=[round(x["x1"], 2), round(y["x0"], 2)])
            if gap < LOW:
                d["decision"] = "none"
            elif gap >= HIGH:
                d["decision"] = "space"
            else:
                d["decision"] = "ambiguous"
                abstain = abstain or f"page {page}: gap {gap:.3f} em between {view[v1]!r} and {view[v2]!r}"
            sp = d["decision"] == "space"
            if d["decision"] in ("none", "space"):
                kind = None
                if inserted:
                    kind = "repair_confirmed" if sp else "repair_refuted"
                elif sp and not text_space:
                    kind = "missing_space"
                elif text_space and not sp:
                    kind = "source_refuted"
                d["kind"] = kind
                for v in range(v1 + 1, v2):
                    newtext[v - b] = None
                if sp:
                    newtext[v2 - b] = " " + view[v2]
            decisions.append(d)
    # the boundaries: the marks before and after the span, each a printed glyph
    bound = {}
    for side, vi, marks in (("open", b - 1, OPEN), ("close", e, CLOSE)):
        ok = 0 <= vi < len(view) and view[vi] in marks
        gl = None
        if ok:
            vs = [ln for ln in lines if ln[0] <= vi <= ln[0] + ln[2]]
            if vs:
                ri = vs[0][1] + (vi - vs[0][0])
                si = issue.rep2src[ri]
                pg = issue.page_of(si)
                mm = issue.align(pg) or {}
                if si in mm:
                    gx = issue.glyphs[pg][mm[si]]
                    gl = {"page": pg, "glyph": fold(gx["ch"]), "x0": round(gx["x0"], 2), "y": round(gx["y"], 2)}
        bound[side] = {"mark": view[vi] if 0 <= vi < len(view) else None, "glyph": gl}
        if not (ok and gl):
            abstain = abstain or f"boundary: no printed {side} mark aligned at view {vi}"
    rec = "".join(c for c in newtext if c is not None)
    res.update(lines=line_ev, boundary=bound,
               decisions=[d for d in decisions if d.get("kind") or d["decision"] not in ("none", "space")],
               counts={k: sum(1 for d in decisions if d.get("kind") == k) for k in
                       ("repair_confirmed", "repair_refuted", "missing_space", "source_refuted")} |
               {"pairs": len(decisions), "spaces": sum(1 for d in decisions if d["decision"] == "space"),
                  "source_spaces_confirmed": sum(1 for d in decisions if d["decision"] == "space" and d["text_space"]
                                                 and not d["inserted"]), "undecided": sum(1 for d in decisions if d["decision"] not in ("none", "space"))})
    if abstain:
        res.update(typed=["C"], why=abstain)
        return res
    res.update(established=True, recovered=rec, original_ws=ws(view[b:e]), recovered_ws=ws(rec))
    return res


def run(mk, issue_key, view_path, spans, glyph_pages=None):
    issue = Issue(mk, issue_key, glyph_pages)
    view = open(view_path, encoding="utf-8").read()
    cal = issue.histogram_check()
    out = {"version": VERSION, "issue": issue_key, "thresholds_em": {"low": LOW, "high": HIGH, "valley_max": VALLEY_MAX},
           "calibration": cal,
           "inputs": {k: {"path": os.path.realpath(p), "sha256": sha(p)} for k, p in issue.paths.items() if os.path.exists(p)}
           | {"view": {"path": os.path.realpath(view_path), "sha256": sha(view_path)},
              "tool_sha256": sha(__file__), "glyph_tool_sha256": sha(a3_pdf_glyphs.__file__)},
           "unsupported_pages": {str(k): v for k, v in issue.glyphs.items() if isinstance(v, str)},
           "payloads": {}}
    for key, (b, e) in spans.items():
        if not cal["calibrated"]:
            out["payloads"][key] = {"span": [b, e], "established": False, "typed": ["C"],
                                    "why": "uncalibrated: the issue's glyph gaps have no valley at the thresholds",
                                    "original": view[b:e]}
        else:
            out["payloads"][key] = decide(issue, view, b, e)
    return out


def inventory_spans(inv):
    sp = {}
    for p in inv["provisions"]:
        pl = (p.get("evidence") or {}).get("payload")
        if p["class"] in ("amendment", "commencement", "repeal") and pl and pl.get("span"):
            sp[p["key"]] = tuple(pl["span"])
    return sp


# ---- self-test ----------------------------------------------------------------------------------

def self_test():
    import tempfile
    d = tempfile.mkdtemp()
    for sub in ("pdf", "text-source", "text-raw", "text-repair"):
        os.makedirs(os.path.join(d, sub))
    # source: "Az Mt. 1. §-a a következő:" / "„(1) Amunka bérszabály" / "asaját.”" ; repair inserts one space
    src = "Fej\nAz Mt. a következő:\n„(1) Amunkabérszabály\nasaját.”\n(2) Vége\n"
    ins_at = src.index("bérszabály")
    rep = src[:ins_at] + " " + src[ins_at:]
    open(os.path.join(d, "text-source", "t.txt"), "w", encoding="utf-8").write(src)
    open(os.path.join(d, "text-raw", "t.txt"), "w", encoding="utf-8").write(rep)
    json.dump({"source_sha256": hashlib.sha256(src.encode()).hexdigest(),
               "repaired_sha256": hashlib.sha256(rep.encode()).hexdigest(), "tool": "test",
               "inserted_spaces_at": [ins_at]}, open(os.path.join(d, "text-repair", "t.json"), "w", encoding="utf-8"))
    open(os.path.join(d, "pdf", "t.pdf"), "wb").write(b"%PDF-1.4\n")
    view = "Az Mt. a következő:\n„(1) Amunka bérszabály\nasaját.”\n(2) Vége\n"
    open(os.path.join(d, "v.txt"), "w", encoding="utf-8").write(view)

    def glyph_line(text, y, gaps):
        out, x = [], 0.0
        for i, c in enumerate(text):
            if c == " ":
                continue
            out.append({"ch": c, "x0": x, "x1": x + 5.0, "y": y, "size": 10.0, "code": 0, "font": "F", "run": 0})
            x += 5.0 + gaps.get(i, 0.0)
        return out

    def page(word_gap_after, ambiguous_after=None):
        g = []
        g += glyph_line("Fej", 700, {})
        g += glyph_line("Az Mt. a következő:", 690, {1: 2.0, 5: 2.0, 7: 2.0})
        l3 = "„(1) Amunkabérszabály"
        gaps = {l3.index(")"): 2.0}
        gaps.update({l3.index(k) - 1: word_gap_after for k in ("munka",)})
        gaps.update({l3.index("bér") - 1: 0.0})  # the repair space: no gap in this print
        if ambiguous_after:
            gaps[l3.index("szabály") - 1] = ambiguous_after
        else:
            gaps[l3.index("szabály") - 1] = 2.0
        g += glyph_line(l3, 680, gaps)
        g += glyph_line("asaját.”", 670, {0: 2.0})
        g += glyph_line("(2) Vége", 660, {2: 2.0})
        # filler pairs for the calibration histogram
        g += glyph_line("x" * 20000, 600, {})
        return g

    b = view.index("(1)")
    e = view.index("”")
    r = run(d, "t", os.path.join(d, "v.txt"), {"k": (b, e)}, {1: page(2.0)})
    p = r["payloads"]["k"]
    assert r["calibration"]["calibrated"], r["calibration"]
    assert p["established"], p
    assert p["recovered_ws"] == "(1) A munkabér szabály a saját.", p["recovered_ws"]
    assert p["counts"]["repair_refuted"] == 1 and p["counts"]["missing_space"] == 3, p["counts"]
    assert p["boundary"]["open"]["glyph"]["glyph"] == "„" and p["boundary"]["close"]["glyph"]["glyph"] == "”"
    # an ambiguous gap abstains with typed C, the decision recorded as ambiguous
    p = run(d, "t", os.path.join(d, "v.txt"), {"k": (b, e)}, {1: page(2.0, 0.7)})["payloads"]["k"]
    assert not p["established"] and p["typed"] == ["C"] and "gap" in p["why"], p
    assert [x["decision"] for x in p["decisions"] if x["decision"] not in ("none", "space")] == ["ambiguous"], p
    # an unsupported page abstains
    p = run(d, "t", os.path.join(d, "v.txt"), {"k": (b, e)}, {1: "unsupported: test", 2: page(2.0)})["payloads"]["k"]
    assert not p["established"], p
    # a span not ending at a printed closing mark abstains
    p = run(d, "t", os.path.join(d, "v.txt"), {"k": (b, e - 1)}, {1: page(2.0)})["payloads"]["k"]
    assert not p["established"] and "boundary" in p["why"], p
    # a view line absent from the issue abstains (line structure)
    open(os.path.join(d, "v2.txt"), "w", encoding="utf-8").write(view.replace("asaját", "asajat"))
    p = run(d, "t", os.path.join(d, "v2.txt"), {"k": (b, e)}, {1: page(2.0)})["payloads"]["k"]
    assert not p["established"] and "line structure" in p["why"], p
    # no valley: every payload abstains
    bad = page(2.0)
    bad += [{"ch": "y", "x0": i * 5.7, "x1": i * 5.7 + 5.0, "y": 500, "size": 10.0, "code": 0, "font": "F", "run": 0}
            for i in range(200)]
    p = run(d, "t", os.path.join(d, "v.txt"), {"k": (b, e)}, {1: bad})["payloads"]["k"]
    assert not p["established"] and "uncalibrated" in p["why"], p
    # a payload over three pages (running head and page number at each break): an unsupported
    # middle page abstains although both boundary marks are printed
    src3 = ("Az Mt. a következő:\n„(1) Amunka\nHEAD 1\n\fszabály\nnem\n2\n\fvége.”\n(2) Más\n")
    open(os.path.join(d, "text-source", "m.txt"), "w", encoding="utf-8").write(src3)
    open(os.path.join(d, "text-raw", "m.txt"), "w", encoding="utf-8").write(src3)
    view3 = "Az Mt. a következő:\n„(1) Amunka\nszabály\nnem\nvége.”\n(2) Más\n"
    open(os.path.join(d, "v3.txt"), "w", encoding="utf-8").write(view3)
    filler = glyph_line("x" * 20000, 600, {})
    pg1 = glyph_line("Az Mt. a következő:", 690, {1: 2.0, 5: 2.0, 7: 2.0}) + \
        glyph_line("„(1) Amunka", 680, {3: 2.0, 5: 2.0}) + glyph_line("HEAD 1", 100, {3: 2.0}) + filler
    pg2 = glyph_line("szabály", 690, {}) + glyph_line("nem", 680, {}) + glyph_line("2", 100, {})
    pg3 = glyph_line("vége.”", 690, {}) + glyph_line("(2) Más", 680, {2: 2.0})
    b3, e3 = view3.index("(1)"), view3.index("”")
    p = run(d, "m", os.path.join(d, "v3.txt"), {"k": (b3, e3)}, {1: pg1, 2: pg2, 3: pg3})["payloads"]["k"]
    assert p["established"] and p["recovered_ws"] == "(1) A munka szabály nem vége." and \
        [x["page"] for x in p["lines"]] == [1, 2, 2, 3], p
    p = run(d, "m", os.path.join(d, "v3.txt"), {"k": (b3, e3)}, {1: pg1, 2: "unsupported: test", 3: pg3})["payloads"]["k"]
    assert not p["established"] and "unsupported" in p["why"], p
    # a first line found twice in the issue text: not located, abstain
    src4 = src3.replace("Az Mt. a következő:\n", "„(1) Amunka\nAz Mt. a következő:\n")
    open(os.path.join(d, "text-source", "m.txt"), "w", encoding="utf-8").write(src4)
    open(os.path.join(d, "text-raw", "m.txt"), "w", encoding="utf-8").write(src4)
    p = run(d, "m", os.path.join(d, "v3.txt"), {"k": (b3, e3)}, {1: pg1, 2: pg2, 3: pg3})["payloads"]["k"]
    assert not p["established"] and "found 2 times" in p["why"], p
    print("a3_payload_geometry self-test: ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--mk")
    ap.add_argument("--issue")
    ap.add_argument("--view")
    ap.add_argument("--inventory", help="the payload spans of every change provision of an inventory")
    ap.add_argument("--out")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    inv = json.load(open(a.inventory, encoding="utf-8"))
    out = run(a.mk, a.issue, a.view, inventory_spans(inv))
    out["inputs"]["inventory"] = {"path": os.path.realpath(a.inventory), "sha256": sha(a.inventory)}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    est = sum(1 for p in out["payloads"].values() if p["established"])
    print(json.dumps({"payloads": len(out["payloads"]), "established": est, "calibration": out["calibration"]}))


if __name__ == "__main__":
    main()
