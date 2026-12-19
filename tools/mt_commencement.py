#!/usr/bin/env python3
"""A3 Phase 2.2: the Mt.'s per-section commencement, read from the gazette text.

The Mt. (TV/2012/1) says when it enters into force in its own 298. §. Before that date the
Mth. (TV/2012/86) 85. § (47) replaced 298. § ("Az Mt. 298. §-a a következő szöveggel lép
hatályba"): a general commencement on 2012-07-01 "with the exception of (2)", and (2) puts
§§ 53, 115-131, 133 and 148-152 into force on 2013-01-01. This module reads that regime from
the gazette views only. It is used by the automatic path (modes A and B,
tools/mt_reconstruct_auto.py) and by mode C (tools/mt_ledger_records.py); it never reads the
ledger.

**What it reads.**
1. The promulgated Mt.'s 298. §, from the Mt.'s view.
2. Every replacement of that section the run knows of (the caller's candidates: records or
   ledger operations whose target is 298. § or one of its commencement paragraphs, or whose new
   text says "lép hatályba"). A candidate is used only when it is a pre-commencement replacement
   of the whole section, promulgated before the commencement date it replaces, and its
   instrument's view has the formula "Az Mt. 298. §-a a következő szöveggel lép hatályba:"
   exactly once; the new text is then read from the gazette view (the quotation after the
   formula), not from the candidate.
3. A corpus check: every view of an instrument promulgated from the Mt. on is searched for an
   amending formula on the Mt.'s 298. § as a whole or on a commencement paragraph. A formula
   that no used candidate explains makes the regime unresolved: an amendment of the commencement
   clause the run cannot read is never assumed away.

**The grammar** (one paragraph each, whitespace normalised; anything else that says "hatályba"
makes the regime unresolved):
- general: "E törvény [– a (N) bekezdés szerinti|ben foglalt kivétellel –] <date> lép hatályba."
- exception: "E törvény <items> <date> lép hatályba.", items "a) 53. §-a," "115–131. §-a", joined
  by commas, "és" and point labels; a range covers every section of the Mt. view numbered in it.
The exception paragraphs must be exactly those the general paragraph names.

**The result** is a regime: `established` (the general date, the exceptions with their dates and
their sections, the provenance) or `unresolved` (with the reason). `events()` turns it into engine
events: a COMMENCE of the act on the general date with "except" (the excepted sections), and one
COMMENCE of the excepted sections per exception date; or, unresolved, one COMMENCE of the act of
unresolved date from the earliest date any reading gives, with "force_only" (the doubt is the date
only: the engine keeps the wording and marks the entry into force unknown, typed T).

  tools/mt_commencement.py --index INDEX [--self-test]   prints the regime as JSON
"""
import argparse
import hashlib
import json
import os
import re
import sys

MT = "TV/2012/1"
MONTHS = {"január": 1, "február": 2, "március": 3, "április": 4, "május": 5, "június": 6,
          "július": 7, "augusztus": 8, "szeptember": 9, "október": 10, "november": 11, "december": 12}
DATE = r"(\d{4})\.\s*(január|február|március|április|május|június|július|augusztus|szeptember|október|" \
       r"november|december)\s+(\d{1,2})\.?\s*(?:napján|-(?:án|én|jén|ján|ei|ai))"
GENERAL = re.compile(r"^E törvény(?:\s*[–-]\s*a\s+\((\d+)\)(?:\s*(?:és|–|-)\s*\((\d+)\))?\s+bekezdés(?:ben\s+foglalt|"
                     r"\s+szerinti)\s+kivétellel\s*[–-])?\s+" + DATE + r"\s+lép\s+hatályba\.$")
EXCEPTION = re.compile(r"^E törvény\s+(.+?)\s+" + DATE + r"\s+lép\s+hatályba\.$")
ITEM = re.compile(r"^(\d+)(?:\s*[–-]\s*(\d+))?\.\s*§-a$")
FORMULA = re.compile(r"Az\s+Mt\.\s+298\.\s*§-a\s+a\s+következő\s+szöveggel\s+lép\s+hatályba:")
# an amending formula on the Mt.'s 298. § (whole, or a paragraph), anywhere in the corpus
MENTION = re.compile(r"(?:\bMt\.|munka\s+törvénykönyvéről\s+szóló\s+2012\.\s+évi\s+I\.\s+törvény(?:\s*\(a\s+"
                     r"továbbiakban:\s+Mt\.\))?)\s+298\.\s*§(-a|\s*\((\d+)\)\s*bekezdés\w*)?")
VERBS = re.compile(r"helyébe|lép\s+hatályba|hatályát\s+veszti|kiegészül|elhagy|szövegrész|módosul|"
                   r"hatályon\s+kívül")


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


def iso(y, mon, d):
    return f"{int(y):04d}-{MONTHS[mon]:02d}-{int(d):02d}"


def section_of(view_text, n):
    """The text of n. § of an act view: from its heading to the next section's."""
    m = re.search(r"(?m)^" + str(n) + r"\. § ", view_text)
    if not m:
        return None, None
    e = re.search(r"(?m)^" + str(n + 1) + r"\. § ", view_text[m.end():])
    return view_text[m.start():m.end() + (e.start() if e else len(view_text) - m.end())], m.start()


def paragraphs(sec):
    """A section's paragraphs, numbered in sequence: a line that starts "(k) " starts paragraph
    k only when k is the next number and the text before it ends a sentence (a wrapped
    cross-reference "(2) bekezdés" is not one)."""
    lines = sec.split("\n")
    first = re.match(r"^„?\d+\. §\s*(\((\d+)\)\s*)?(.*)$", lines[0])
    if not first:
        return None
    if not first.group(1):
        return {0: norm(" ".join([first.group(3)] + lines[1:]))}
    out, cur, k = {}, [first.group(3)], int(first.group(2))
    for ln in lines[1:]:
        m = re.match(r"^\((\d+)\)\s+(.*)$", ln)
        if m and int(m.group(1)) == k + 1 and norm(" ".join(cur)).endswith((".", ":")):
            out[k] = norm(" ".join(cur))
            k, cur = k + 1, [m.group(2)]
        else:
            cur.append(ln)
    out[k] = norm(" ".join(cur))
    return out


def mt_sections(mt_view_text):
    """The section labels of the Mt. view, by number: {53: ["53"], 120: ["120", "120/A"], ...}."""
    out = {}
    for m in re.finditer(r"(?m)^(\d+)(/[A-Z])?\. § ", mt_view_text):
        out.setdefault(int(m.group(1)), []).append(m.group(1) + (m.group(2) or ""))
    return out


def parse_regime(text, secs):
    """A 298. § text to (general date, [ {date, paragraph, sections} ]) or a reason string."""
    ps = paragraphs(text)
    if ps is None:
        return "the section's paragraphs cannot be read"
    gen, exc, other = [], {}, []
    for k, p in ps.items():
        if "hatályba" not in p:
            continue
        g = GENERAL.match(p)
        if g:
            gen.append((k, g))
            continue
        x = EXCEPTION.match(p)
        if x:
            exc[k] = x
            continue
        other.append(k)
    if other:
        return f"paragraph(s) {other} say \"hatályba\" in a form the grammar does not read"
    if len(gen) != 1:
        return f"{len(gen)} general commencement paragraphs"
    k0, g = gen[0]
    named = sorted(int(x) for x in (g.group(1), g.group(2)) if x)
    if g.group(2) and g.group(2) != g.group(1):
        named = list(range(int(g.group(1)), int(g.group(2)) + 1))
    if sorted(exc) != named:
        return f"the general paragraph names exceptions {named}, the section has {sorted(exc)}"
    out = []
    for k in sorted(exc):
        x = exc[k]
        items = re.sub(r"(?:(?<=^)|(?<=\s))[a-z]\)\s*", "", x.group(1))
        parts = [s.strip() for s in re.split(r",|\s+és\s+", items) if s.strip()]
        labels = []
        for it in parts:
            m = ITEM.match(it)
            if not m:
                return f"exception item {it!r} of paragraph ({k}) is not a section or a range of sections"
            lo, hi = int(m.group(1)), int(m.group(2) or m.group(1))
            if hi < lo:
                return f"exception range {it!r} is empty"
            for n in range(lo, hi + 1):
                if n not in secs:
                    return f"exception section {n} is not a section of the Mt."
                labels.extend(secs[n])
        out.append({"paragraph": k, "date": iso(*x.groups()[1:4]), "sections": labels, "read": x.group(0)})
    return {"general": iso(*g.groups()[2:5]), "general_paragraph": k0, "general_read": g.group(0),
            "exceptions": out}


def quoted_after(view_text, end):
    """The quotation that starts right after a formula ending at `end`: its text and span."""
    m = re.match(r"\s*„", view_text[end:])
    if not m:
        return None, None
    s = end + m.end()
    e = view_text.find("”", s)
    if e < 0:
        return None, None
    return view_text[s:e], (s, e)


def label_at(view_text, pos):
    """The section and paragraph labels of the carrier unit at a position of a view: the last
    section heading before it outside a quotation, and the paragraph label that starts its line."""
    sec = [m for m in re.finditer(r"(?m)^(\d+)\. §", view_text[:pos])  # outside quotations only
           if view_text.count("„", 0, m.start()) == view_text.count("”", 0, m.start())]
    line = view_text[view_text.rfind("\n", 0, pos) + 1:pos]
    par = re.match(r"^(?:\d+\. §\s*)?\((\d+)\)\s*$", line)
    return (sec[-1].group(1) + ". §" if sec else "?") + (f" ({par.group(1)})" if par else "")


def sha_text(t):
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


def read(index_path, candidates, scan=True):
    """The regime from the gazette views. candidates: dicts {id, instrument, pre, targets, new,
    promulgated} of the run (records or ledger operations) on the Mt.'s 298. §."""
    vdir = os.path.dirname(os.path.abspath(index_path))
    idx = {}
    for line in open(index_path, encoding="utf-8"):
        x = json.loads(line)
        idx[x["key"]] = x
    mt = idx[MT]
    mt_text = open(os.path.join(vdir, mt["file"]), encoding="utf-8").read()
    secs = mt_sections(mt_text)
    sec, at = section_of(mt_text, 298)
    ev = {"mt_view": {"file": mt["file"], "sha256": sha_text(mt_text), "298_at": at}, "replacements": [],
          "ignored": [], "corpus_mentions": []}
    if sec is None:
        return {"status": "unresolved", "reason": "298. § not found in the Mt. view", "evidence": ev}
    reg = parse_regime(sec, secs)
    if isinstance(reg, str):
        return {"status": "unresolved", "reason": "Mt. 298. §: " + reg, "evidence": ev}
    reg["clause"] = "Mt. 298. §"
    first_general = reg["general"]
    explained = set()
    for c in sorted(candidates, key=lambda c: (c.get("promulgated") or "", c["instrument"], c["id"])):
        whole = "§ 298" in c["targets"]
        para = any(re.match(r"^§ 298 \((\d+)\)", t) and
                   int(re.match(r"^§ 298 \((\d+)\)", t).group(1)) in
                   [reg["general_paragraph"]] + [x["paragraph"] for x in reg["exceptions"]]
                   for t in c["targets"])
        says = "hatályba" in (c.get("new") or "") and any(re.match(r"^§ 298(\s|$)", t) for t in c["targets"])
        if not (whole or para or says):
            ev["ignored"].append({"id": c["id"], "targets": c["targets"], "why": "not a commencement paragraph"})
            continue
        if not (whole and c.get("pre")):
            return {"status": "unresolved", "reason": f"candidate {c['id']} ({c['instrument']}) changes the "
                    "commencement clause in a form other than a pre-commencement replacement of 298. §",
                    "evidence": ev, "earliest": first_general}
        if (c.get("promulgated") or "9999") > reg["general"]:
            return {"status": "unresolved", "reason": f"candidate {c['id']} replaces the commencement clause "
                    f"after the date it set ({reg['general']})", "evidence": ev, "earliest": first_general}
        ent = idx.get(c["instrument"])
        if not ent:
            return {"status": "unresolved", "reason": f"no view of {c['instrument']}", "evidence": ev,
                    "earliest": first_general}
        vt = open(os.path.join(vdir, ent["file"]), encoding="utf-8").read()
        fm = list(FORMULA.finditer(vt))
        if len(fm) != 1:
            return {"status": "unresolved", "reason": f"{c['instrument']}: the replacement formula occurs "
                    f"{len(fm)} times", "evidence": ev, "earliest": first_general}
        q, span = quoted_after(vt, fm[0].end())
        if q is None:
            return {"status": "unresolved", "reason": f"{c['instrument']}: no quotation after the formula",
                    "evidence": ev, "earliest": first_general}
        new = parse_regime(q, secs)
        if isinstance(new, str):
            return {"status": "unresolved", "reason": f"{c['instrument']} replacement: " + new, "evidence": ev,
                    "earliest": min(first_general, c.get("promulgated") or first_general)}
        agree = norm(c.get("new") or "")[:60] == norm(q)[:60] if c.get("new") else None
        ev["replacements"].append({"id": c["id"], "instrument": c["instrument"], "file": ent["file"],
                                   "view_sha256": sha_text(vt), "formula_at": fm[0].start(), "quote_span": span,
                                   "carrier": label_at(vt, fm[0].start()), "candidate_payload_agrees": agree,
                                   "promulgated": c.get("promulgated")})
        new["clause"] = f"Mt. 298. § as replaced by {c['instrument']} {label_at(vt, fm[0].start())}"
        explained.add(c["instrument"])
        reg = new
    if scan:
        for key, ent in sorted(idx.items()):
            if key == MT or not ent.get("file") or (ent.get("date") or "") < mt["date"]:
                continue
            p = os.path.join(vdir, ent["file"])
            if not os.path.exists(p):
                continue
            vt = open(p, encoding="utf-8").read()
            if "298" not in vt:
                continue
            flat = norm(vt)
            for m in MENTION.finditer(flat):
                k = int(m.group(2)) if m.group(2) else None
                tail = flat[m.end():m.end() + 300].split(". ")[0]
                if not VERBS.search(tail):
                    continue
                relevant = k is None or k in [reg["general_paragraph"]] + [x["paragraph"] for x in reg["exceptions"]]
                ev["corpus_mentions"].append({"instrument": key, "file": ent["file"], "paragraph": k,
                                              "relevant": relevant, "explained": key in explained,
                                              "read": flat[m.start():m.end() + 80]})
                if relevant and key not in explained:
                    return {"status": "unresolved", "reason": f"{key} ({ent['file']}) amends the Mt.'s commencement "
                            "clause and no reading explains it", "evidence": ev, "earliest": first_general}
    return {"status": "established", "regime": reg, "evidence": ev}


def events(res, promulgated):
    """Engine events from a regime (see the module's doc)."""
    if res["status"] != "established":
        return [{"id": "base:commence", "instruction": "base", "op": "COMMENCE", "pre_commencement": False,
                 "target": None, "scope": {"kind": "whole", "n": None}, "all_occurrences": False, "old": None,
                 "new": None, "effective": None, "promulgated": res.get("earliest") or promulgated,
                 "instrument": MT, "position": [0, 0], "certain": False, "force_only": True,
                 "blockers": [{"code": "commencement_unresolved", "evidence": {"reason": res["reason"]}}],
                 "provenance": {"commencement": "unresolved", "reason": res["reason"]}}]
    reg = res["regime"]
    exc = [f"§ {s}" for x in reg["exceptions"] for s in x["sections"]]
    out = [{"id": "base:commence", "instruction": "base", "op": "COMMENCE", "pre_commencement": False,
            "target": None, "except": exc, "scope": {"kind": "whole", "n": None}, "all_occurrences": False,
            "old": None, "new": None, "effective": reg["general"], "promulgated": promulgated, "instrument": MT,
            "position": [0, 0], "certain": True, "blockers": [],
            "provenance": {"clause": f"{reg['clause']} ({reg['general_paragraph']})", "read": reg["general_read"],
                           "replacements": res["evidence"]["replacements"]}}]
    for n, x in enumerate(reg["exceptions"]):
        out.append({"id": f"base:commence:{x['date']}:{x['paragraph']}", "instruction": f"base:{x['paragraph']}",
                    "op": "COMMENCE", "pre_commencement": False, "targets": [f"§ {s}" for s in x["sections"]],
                    "scope": {"kind": "whole", "n": None}, "all_occurrences": False, "old": None, "new": None,
                    "effective": x["date"], "promulgated": promulgated, "instrument": MT, "position": [0, 1 + n],
                    "certain": True, "blockers": [],
                    "provenance": {"clause": f"{reg['clause']} ({x['paragraph']})", "read": x["read"],
                                   "replacements": res["evidence"]["replacements"]}})
    return out


def self_test():
    secs = {n: [str(n)] for n in range(1, 300)}
    r = parse_regime("298. § (1) E törvény 2012. július 1. napján lép hatályba.\n(2) Az e törvényhez", secs)
    assert r["general"] == "2012-07-01" and r["exceptions"] == [], r
    t = ("298. § (1) E törvény – a (2) bekezdés szerinti kivétellel – 2012. július 1. napján lép hatályba.\n"
         "(2) E törvény\na) 53. §-a,\nb) 115–131. §-a,\nc) 133. §-a,\nd) 148–152. §-a\n"
         "2013. január 1. napján lép hatályba.\n(3) Az e törvényhez kapcsolódó")
    r = parse_regime(t, secs)
    assert r["general"] == "2012-07-01", r
    assert r["exceptions"][0]["date"] == "2013-01-01", r
    assert r["exceptions"][0]["sections"] == ["53"] + [str(n) for n in range(115, 132)] + ["133"] + \
        [str(n) for n in range(148, 153)], r
    # a wrapped cross-reference is not a paragraph start
    r = parse_regime("298. § (1) E törvény – a\n(2) bekezdés szerinti kivétellel – 2012. július 1. napján lép "
                     "hatályba.\n(2) E törvény 53. §-a 2013. január 1. napján lép hatályba.", secs)
    assert r["exceptions"][0]["sections"] == ["53"], r
    # unreadable forms are unresolved, never guessed
    for bad in ("298. § (1) E törvény a kihirdetését követő napon lép hatályba.",
                "298. § (1) E törvény – a (2) bekezdés szerinti kivétellel – 2012. július 1. napján lép hatályba.\n"
                "(2) E törvény 53. § (2) bekezdése 2013. január 1. napján lép hatályba.",
                "298. § (1) E törvény – a (2) bekezdés szerinti kivétellel – 2012. július 1. napján lép hatályba.",
                "298. § (1) E törvény 2012. július 1. napján lép hatályba.\n(2) E törvény 53. §-a 2013. január 1. "
                "napján lép hatályba."):
        assert isinstance(parse_regime(bad, secs), str), bad
    r = parse_regime("298. § (1) E törvény – a (2) bekezdés szerinti kivétellel – 2012. július 1. napján lép "
                     "hatályba.\n(2) E törvény 53. §-a 2012. július 2-án lép hatályba.", secs)
    assert r["exceptions"][0]["date"] == "2012-07-02", r
    ev = events({"status": "unresolved", "reason": "x", "earliest": "2012-07-01"}, "2012-01-06")
    assert ev[0]["effective"] is None and ev[0]["force_only"] and ev[0]["promulgated"] == "2012-07-01"
    print("mt_commencement self-test: ok")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--index")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    if not a.index:
        ap.error("--index is required")
    json.dump(read(a.index, []), sys.stdout, indent=1, ensure_ascii=False)
    print()


if __name__ == "__main__":
    main()
