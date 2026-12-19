#!/usr/bin/env python3
"""A3 Phase 2.2: the residual-risk population of the conservation check's `no_act` class.

`tools/a3_conservation.py check` calls a record or formula irrelevant with reason `no_act` when
its provision cites no act by number or abbreviation and neither its section nor the heading line
before the section designates the Mt. That is the weakest of its proofs. This tool treats the
class as a separate population:

- `census`: every member is classified by explicit, stated rules into **demonstrably irrelevant**
  (with the rule that proves it) or **relevance unresolved**; the two are never merged. Strata:
  instrument type, an earlier governing designation in the instrument (the nearest subtitle
  heading "… módosítása", the nearest earlier act citation), declared abbreviations in the
  carrier, shared opening words (a lead-in ending in ":" with no act, "közös szabály"), annexes
  and tables, malformed or unresolved references, own-instrument clauses.
- `draw`: a stratified sample (at least 150, spread over as many instruments as possible), with
  the seed, the method and the drawn ids written, and their digest printed, before any packet.
- `packets`: one blind adjudication packet per drawn member (the instrument's heading and
  preamble, its abbreviation definitions, the nearest earlier designation, the instruction with
  the carrier marked), with **no** automated classification; the automated classifications of the
  sample are sealed in a separate file whose digest is printed.

It reads views, the records file and a conservation check output; never a ledger, never
evaluation truth.

  a3_noact_audit.py census --check CHECK.json --records R --index I --out CENSUS.json
  a3_noact_audit.py draw --census CENSUS.json --n 150 --seed S --out DRAW.json
  a3_noact_audit.py packets --census CENSUS.json --draw DRAW.json --index I --dir PACKETS --sealed SEALED.json
  a3_noact_audit.py --self-test

Python standard library only.
"""
import argparse
import bisect
import hashlib
import json
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MT = "TV/2012/1"


def load(name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, name + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


st = load("a3_structural")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


HEADING_MOD = re.compile(r"(?m)^(?:\d+(?:/[A-Z])?\.\s+)?[A-ZÁÉÍÓÖŐÚÜŰ][^\n§]{0,400}?módosítás(?:a|áról)\s*$")
ANNEX = re.compile(r"(?m)^\d+\.\s*(?:számú\s+)?melléklet\s+a[z]?\s+[^\n]{0,120}(?:törvényhez|határozathoz)")
OWN = re.compile(r"(?<![\w])(?:E|Ez\s+a|e)\s+törvény\b")
SHARED = re.compile(r"közös\s+szabály", re.I)
ABBR_TOKEN = re.compile(r"(?<![\w.])([A-ZÁÉÍÓÖŐÚÜŰ][\w\-]{0,12}\.?)(?=\s+\d+(?:/[A-Z])?\.\s*(?:§|melléklet)|\s+[IVXLC]+\.\s*[Ff]ejezet)")
UNIT = re.compile(r"\d+(?:/[A-Z])?\.\s*§|\(\d+[a-z]?\)\s*bekezdés|[a-z]\)\s*pont|melléklet")


def all_abbreviations(v):
    """Every abbreviation the instrument declares, with the act cited before it when one is
    (looser than a3_structural.abbreviations: the definition need not follow the citation at once)."""
    out = {}
    for m in st.DEF_RE.finditer(v.mask):
        before = v.mask[max(0, m.start() - 400):m.start()]
        acts = list(st.ACT_RE.finditer(before))
        key = f"TV/{acts[-1].group(1)}/{st.roman(acts[-1].group(2))}" if acts else None
        out.setdefault(m.group(1).strip(), set()).add(key)
    return out


SUBHEAD = re.compile(r"\d+(?:/[A-Z])?\.\s+[A-ZÁÉÍÓÖŐÚÜŰ]")


def governing_heading(v, cbeg):
    """The subtitle heading that governs the section holding cbeg: walking back over section
    starts, the first one with a numbered heading block (one to three lines, no "§", not ending in
    punctuation) right above it. (start, end) in chars, or None. Unlike the nearest heading that
    merely names an amendment, a later heading of any kind ("Záró rendelkezések") governs."""
    secs = [m.start() for m in st.SEC_RE.finditer(v.mask, 0, cbeg + 1)]
    for s0 in reversed(secs):
        pos, lines = s0, []
        for _ in range(3):
            ls = v.mask.rfind("\n", 0, max(0, pos - 1)) + 1
            line = v.mask[ls:pos].strip()
            if not line or ls >= pos:
                break
            lines.insert(0, ls)
            pos = ls
            if SUBHEAD.match(line):
                block = v.mask[ls:s0].rstrip()
                if "§" not in block and block[-1] not in ".,;:”":
                    return ls, len(v.mask[:s0].rstrip())
                break
    return None


def features(v, cbeg, cend, inst, census_files, f):
    """The strata and the evidence for one member at chars [cbeg, cend)."""
    feat = {"instrument_type": "act" if inst.startswith("TV/") else "decision" if "/AB/" in inst else "other"}
    prov = [p for p in v.provs if p[0] <= cbeg < p[1]]
    s, e = (prov[-1][0], prov[-1][1]) if prov else (max(0, cbeg - 400), min(len(v.mask), cend + 400))
    its = st.items(v, s, e) if prov else []
    lead = v.mask[s:its[0][0]] if its else ""
    # a formula word (one character): its provision is the carrier
    own = v.mask[cbeg:cend] if cend - cbeg > 1 else v.mask[s:e]
    gh = governing_heading(v, cbeg)
    feat["governing_heading"] = None
    if gh:
        h0, h1 = gh
        words = v.mask[h0:h1]
        acts = [f"TV/{m.group(1)}/{st.roman(m.group(2))}" for m in st.ACT_RE.finditer(v.mask, h0, h1)]
        between = v.mask[h1:cbeg]
        feat["governing_heading"] = {"span": v.bspan(h0, h1), "words": v.text[h0:h1][:240], "acts": acts,
                                     "modification": bool(re.search(r"módosítás", words)),
                                     "names_mt": MT in acts or bool(re.search(r"(?<![\w.])Mt\.", words)),
                                     "mt_after_heading": bool(re.search(r"2012\.\s*évi\s+I\.\s*törvény|(?<![\w.])Mt\.", between))}
    prev = [m for m in st.ACT_RE.finditer(v.mask, 0, cbeg)]
    feat["nearest_earlier_act"] = (f"TV/{prev[-1].group(1)}/{st.roman(prev[-1].group(2))}" if prev else None)
    feat["nearest_earlier_act_span"] = v.bspan(prev[-1].start(), prev[-1].end()) if prev else None
    abbr = all_abbreviations(v)
    toks = [m.group(1) for m in ABBR_TOKEN.finditer(v.mask, s, max(cend, s + 1))]
    feat["declared_abbreviations"] = sorted(abbr)[:20]
    feat["carrier_abbreviations"] = [{"token": t, "acts": sorted(a for a in abbr.get(t, abbr.get(t + ".", set())) if a)}
                                     for t in toks if t in abbr or t + "." in abbr]
    feat["undeclared_tokens"] = [t for t in toks if t not in abbr and t + "." not in abbr]
    feat["shared_opening"] = bool(SHARED.search(v.mask[max(0, s - 300):e]) or (lead.rstrip().endswith(":") and not st.ACT_RE.search(lead)))
    annex = [m for m in ANNEX.finditer(v.mask, 0, cbeg)]
    secs_after = [m for m in st.SEC_RE.finditer(v.mask, annex[-1].end(), cbeg)] if annex else []
    feat["in_annex"] = bool(annex) and not secs_after
    feat["own_instrument_clause"] = bool(OWN.search(own))
    feat["unit_designated"] = bool(UNIT.search(own))
    feat["malformed_reference"] = bool(UNIT.search(own)) and not feat["carrier_abbreviations"] and not st.ACT_RE.search(v.mask[s:e])
    feat["instrument_has_mt_instruction"] = f in census_files
    return feat


def classify(feat):
    """(class, rule). Positive Mt. evidence first (the governing heading names the Mt.: never a
    proof of irrelevance); then demonstrably irrelevant only by one of the four rules below;
    anything else is relevance unresolved."""
    gh = feat["governing_heading"]
    if gh and gh.get("names_mt"):
        return "mt_evidence", "governing_heading_names_mt"
    if feat["carrier_abbreviations"]:
        acts = {a for c in feat["carrier_abbreviations"] for a in c["acts"]}
        if acts and MT not in acts and all(c["acts"] for c in feat["carrier_abbreviations"]):
            return "irrelevant", "declared_abbreviation_of_another_act"
    if feat["own_instrument_clause"] and not feat["instrument_has_mt_instruction"]:
        return "irrelevant", "own_instrument_clause_in_an_instrument_without_mt_instruction"
    if (gh and gh.get("modification", True) and gh["acts"] and MT not in gh["acts"] and not gh["mt_after_heading"]
            and not feat["in_annex"]):
        return "irrelevant", "governing_heading_names_another_act"
    if not feat["unit_designated"] and not feat["instrument_has_mt_instruction"]:
        return "irrelevant", "no_unit_and_no_mt_instruction_in_the_instrument"
    return "unresolved", None


def stratum(feat, cls):
    gh = feat["governing_heading"]
    return "|".join([feat["instrument_type"], cls[0], cls[1] or "-",
                     "heading_mt" if gh and gh.get("names_mt") else "heading_other_act" if gh and gh["acts"]
                     else "heading_without_act" if gh else "no_heading",
                     "abbr" if feat["carrier_abbreviations"] else "undeclared_token" if feat["undeclared_tokens"] else "no_token",
                     "shared" if feat["shared_opening"] else "-", "annex" if feat["in_annex"] else "-",
                     "unit_without_act" if feat["malformed_reference"] else "-", "own" if feat["own_instrument_clause"] else "-"])


class Views:
    def __init__(self, index):
        self.vdir = os.path.dirname(os.path.realpath(index))
        self.rows = {x["file"]: x for x in st.load_index(index) if x.get("file")}
        self.cache = {}

    def get(self, f):
        if f not in self.cache:
            v = st.View(os.path.join(self.vdir, f))
            v.provs = st.provisions(v)
            self.cache = {f: v}  # one at a time: members are grouped by file
        return self.cache[f]


def cmd_census(a):
    chk = json.load(open(a.check))
    # the no_act members: irrelevant by a rule ("no_act:<rule>"), relevance unresolved, or (first
    # pass) the undivided "no_act" reason
    members = [r for r in chk["irrelevant"] if (r.get("reason") or "").startswith("no_act")] + \
        [r for r in chk.get("relevance_unresolved", []) if r.get("reason") == "no_act"] + \
        [r for r in chk.get("unaccounted", []) if "(governing heading names the Mt.)" in json.dumps(r.get("detail"), ensure_ascii=False)]
    want = {r["record"] for r in members if "record" in r}
    spans = {}
    for line in open(a.records, encoding="utf-8"):
        if '"ids"' not in line:
            continue
        k = line.find('"record": "')
        rid = line[k + 11:k + 75]
        if rid in want:
            x = json.loads(line)
            spans[rid] = x.get("carrier_span") or x["ids"]["span"]
    cen = json.load(open(a.census_json)) if a.census_json else None
    census_files = {i["file"] for i in cen["instructions"]} if cen else set()
    views = Views(a.index)
    rows = []
    for r in sorted(members, key=lambda r: (r["file"], r.get("record", ""), json.dumps(r.get("formula")))):
        v = views.get(r["file"])
        if "record" in r:
            b0, b1 = spans[r["record"]]
            mid = r["record"]
        else:
            b0 = r["formula"]["pos"]
            b1 = b0 + 1
            mid = f'formula:{r["file"]}:{b0}'
        c0, c1 = bisect.bisect_left(v.byte, b0), bisect.bisect_left(v.byte, b1)
        feat = features(v, c0, c1, r["instrument"], census_files, r["file"])
        cls = classify(feat)
        rows.append({"id": mid, "kind": "record" if "record" in r else "formula", "instrument": r["instrument"],
                     "file": r["file"], "carrier": r.get("carrier"), "operation": r.get("operation"), "span": [b0, b1],
                     "class": cls[0], "rule": cls[1], "stratum": stratum(feat, cls), "features": feat})
    out = {"version": "cik-a3-p22-noact-census/1",
           "inputs": {"check": {"path": os.path.realpath(a.check), "sha256": sha(a.check)},
                      "records": {"path": os.path.realpath(a.records), "sha256": sha(a.records)},
                      "tool": {"path": os.path.abspath(__file__), "sha256": sha(os.path.abspath(__file__))}},
           "counts": {"members": len(rows), "instruments": len({r["instrument"] for r in rows}),
                      "irrelevant": sum(r["class"] == "irrelevant" for r in rows),
                      "unresolved": sum(r["class"] == "unresolved" for r in rows),
                      "by_rule": dict(sorted(_count(r["rule"] or "-" for r in rows).items())),
                      "by_stratum": dict(sorted(_count(r["stratum"] for r in rows).items()))},
           "members": rows}
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps(out["counts"], ensure_ascii=False, indent=1))


def _count(xs):
    o = {}
    for x in xs:
        o[x] = o.get(x, 0) + 1
    return o


def cmd_draw(a):
    """Stratified draw: every stratum gets max(2, proportional share) members (all if fewer); within
    a stratum, members of instruments not yet drawn first, in seeded random order."""
    cen = json.load(open(a.census))
    rows = cen["members"]
    rng = random.Random(a.seed)
    by = {}
    for r in rows:
        by.setdefault(r["stratum"], []).append(r)
    n = len(rows)
    quota = {s: min(len(m), max(2, round(a.n * len(m) / n))) for s, m in by.items()}
    while sum(quota.values()) < a.n:
        s = max((s for s in by if quota[s] < len(by[s])), key=lambda s: len(by[s]) - quota[s])
        quota[s] += 1
    seen, drawn = set(), []
    for s in sorted(by):
        pool = sorted(by[s], key=lambda r: r["id"])
        rng.shuffle(pool)
        pool.sort(key=lambda r: r["instrument"] in seen)  # stable: unseen instruments first
        for r in pool[:quota[s]]:
            drawn.append({"id": r["id"], "instrument": r["instrument"], "stratum": s})
            seen.add(r["instrument"])
    out = {"version": "cik-a3-p22-noact-draw/1", "seed": a.seed, "n_requested": a.n,
           "method": "strata from the census; quota max(2, proportional), all members of a smaller stratum; "
                     "within a stratum seeded shuffle, members of instruments not yet drawn first",
           "census": {"path": os.path.realpath(a.census), "sha256": sha(a.census)},
           "drawn": len(drawn), "instruments": len({d["instrument"] for d in drawn}),
           "strata": {s: {"members": len(by[s]), "drawn": quota[s]} for s in sorted(by)}, "sample": drawn}
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({"drawn": out["drawn"], "instruments": out["instruments"], "draw_sha256": sha(a.out)}))


def cmd_packets(a):
    cen = {r["id"]: r for r in json.load(open(a.census))["members"]}
    draw = json.load(open(a.draw))
    views = Views(a.index)
    os.makedirs(a.dir, exist_ok=True)
    sealed = []
    for k, d in enumerate(sorted(draw["sample"], key=lambda d: (cen[d["id"]]["file"], d["id"])), 1):
        r = cen[d["id"]]
        v = views.get(r["file"])
        row = views.rows[r["file"]]
        c0, c1 = bisect.bisect_left(v.byte, r["span"][0]), bisect.bisect_left(v.byte, r["span"][1])
        prov = [p for p in v.provs if p[0] <= c0 < p[1]]
        s, e = (prov[-1][0], prov[-1][1]) if prov else (max(0, c0 - 1500), min(len(v.text), c1 + 500))
        s = max(0, min(s, c0 - 300))
        e = min(len(v.text), max(e, c1 + 200))
        if e - s > 6000:
            s, e = max(s, c0 - 3000), min(e, c1 + 3000)
        excerpt = v.text[s:c0] + "⟦" + v.text[c0:c1] + "⟧" + v.text[c1:e]
        defs = [v.text[max(0, m.start() - 200):m.end()] for m in st.DEF_RE.finditer(v.mask)][:10]
        heads = [m for m in HEADING_MOD.finditer(v.mask, 0, c0)]
        prev = [m for m in st.ACT_RE.finditer(v.mask, 0, c0)]
        pid = f"P{k:03d}"
        body = [f"# Packet {pid}",
                "",
                "Question: does the marked operation (between ⟦ and ⟧) act on the Labour Code, the munka "
                "törvénykönyvéről szóló 2012. évi I. törvény (Mt.)? Answer yes, no or cannot tell, with the words "
                "of the text that decide it.",
                "",
                f"Instrument: {row['key']} — {row.get('heading', '')} {row.get('title', '')}".rstrip(),
                f"Promulgated: {row['date']}; view {r['file']}; marked span bytes {r['span'][0]}–{r['span'][1]}",
                "",
                "## Opening of the instrument (title, preamble)",
                "", v.text[:900].rstrip(), "",
                "## Abbreviations the instrument defines", ""]
        body += [f"- …{x.strip()}" for x in defs] or ["(none found)"]
        body += ["", "## Nearest earlier designations", ""]
        if heads:
            body.append("Nearest earlier subtitle heading: " + v.text[heads[-1].start():heads[-1].end()].strip())
        if prev:
            p0 = prev[-1].start()
            body.append("Nearest earlier act citation: …" + v.text[max(0, p0 - 200):prev[-1].end() + 100].strip() + "…")
        if not heads and not prev:
            body.append("(none found)")
        body += ["", "## The instruction (the marked operation in context)", "", excerpt.strip(), ""]
        with open(os.path.join(a.dir, pid + ".md"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(body))
        sealed.append({"packet": pid, "id": r["id"], "instrument": r["instrument"], "stratum": r["stratum"],
                       "class": r["class"], "rule": r["rule"]})
    index = [{"packet": s_["packet"], "instrument": s_["instrument"]} for s_ in sealed]
    json.dump({"packets": index, "instruction": "Adjudicate each packet from its own text only."},
              open(os.path.join(a.dir, "INDEX.json"), "w"), indent=1, ensure_ascii=False)
    json.dump({"version": "cik-a3-p22-noact-sealed/1", "draw": {"path": os.path.realpath(a.draw), "sha256": sha(a.draw)},
               "classifications": sealed}, open(a.sealed, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({"packets": len(sealed), "sealed_sha256": sha(a.sealed)}))


def self_test():
    base = {"instrument_type": "act", "governing_heading": None, "carrier_abbreviations": [], "own_instrument_clause": False,
            "instrument_has_mt_instruction": True, "in_annex": False, "unit_designated": True}
    cases = [
        (dict(base, carrier_abbreviations=[{"token": "Tpt.", "acts": ["TV/2001/120"]}]), ("irrelevant", "declared_abbreviation_of_another_act")),
        (dict(base, carrier_abbreviations=[{"token": "Mt.", "acts": [MT]}]), ("unresolved", None)),
        (dict(base, carrier_abbreviations=[{"token": "Kjt.", "acts": []}]), ("unresolved", None)),
        (dict(base, own_instrument_clause=True), ("unresolved", None)),
        (dict(base, own_instrument_clause=True, instrument_has_mt_instruction=False),
         ("irrelevant", "own_instrument_clause_in_an_instrument_without_mt_instruction")),
        (dict(base, governing_heading={"acts": ["TV/1992/33"], "mt_after_heading": False}), ("irrelevant", "governing_heading_names_another_act")),
        (dict(base, governing_heading={"acts": ["TV/1992/33"], "mt_after_heading": True}), ("unresolved", None)),
        (dict(base, governing_heading={"acts": [MT], "mt_after_heading": False}), ("unresolved", None)),
        (dict(base, governing_heading={"acts": [MT], "names_mt": True, "mt_after_heading": False}),
         ("mt_evidence", "governing_heading_names_mt")),
        (dict(base, governing_heading={"acts": [], "modification": False, "names_mt": False, "mt_after_heading": False}),
         ("unresolved", None)),
        (dict(base, unit_designated=False), ("unresolved", None)),
        (dict(base, unit_designated=False, instrument_has_mt_instruction=False), ("irrelevant", "no_unit_and_no_mt_instruction_in_the_instrument")),
    ]
    bad = [(i, classify(f), w) for i, (f, w) in enumerate(cases) if classify(f) != w]
    for b in bad:
        print("a3_noact_audit self-test: case", b)
    if bad:
        sys.exit(1)
    print(f"a3_noact_audit self-test: {len(cases)} cases passed")


def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("census")
    c.add_argument("--check", required=True)
    c.add_argument("--records", required=True)
    c.add_argument("--index", required=True)
    c.add_argument("--census-json", help="the Mt. census (a3_structural.py census): which instruments have an Mt. instruction")
    c.add_argument("--out", required=True)
    d = sub.add_parser("draw")
    d.add_argument("--census", required=True)
    d.add_argument("--n", type=int, default=150)
    d.add_argument("--seed", type=int, required=True)
    d.add_argument("--out", required=True)
    p = sub.add_parser("packets")
    p.add_argument("--census", required=True)
    p.add_argument("--draw", required=True)
    p.add_argument("--index", required=True)
    p.add_argument("--dir", required=True)
    p.add_argument("--sealed", required=True)
    a = ap.parse_args()
    {"census": cmd_census, "draw": cmd_draw, "packets": cmd_packets}[a.cmd](a)


if __name__ == "__main__":
    main()
