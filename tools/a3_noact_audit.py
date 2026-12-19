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
    spans, tgts, sigs = {}, {}, {}
    for line in open(a.records, encoding="utf-8"):
        if '"ids"' not in line:
            continue
        k = line.find('"record": "')
        rid = line[k + 11:k + 75]
        if rid in want:
            x = json.loads(line)
            spans[rid] = x.get("carrier_span") or x["ids"]["span"]
            tgts[rid] = x.get("targets")
            sigs[rid] = [x.get("operation"), x.get("targets"), x.get("old_text"), x.get("new_text"), x.get("sentences")]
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
                     "targets": tgts.get(mid), "sig": sigs.get(mid),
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


MIN_SPAN = 8                   # bytes: shorter marked spans are implausible carriers
MARKERS = ("⁅", "⁆")           # new packets; the registered audit used ⟦ ⟧ (and named them in its header)
REGISTERED_MARKERS = ("⟦", "⟧")


def preflight(items, markers=MARKERS):
    """Checks a packet set before it is sealed. items: dicts with packet (id), text (the packet),
    view (the view's bytes), span ([b0, b1] bytes), record (id), targets (the record's targets or
    None). Returns (errors, labels): an error blocks sealing; a label records an allowed case.
    - duplicate record: one record in two packets (error);
    - shared span: two records with the same span; siblings (a different operation, target, old or
      new text: the `sig`) are labelled, an identical operation is a true duplicate (error);
    - span bounds: 0 <= b0 < b1 <= len(view), both on character boundaries (error);
    - short span: fewer than MIN_SPAN bytes (error);
    - marker collision: each marker exactly once in the packet, and never in the view (error);
    - recoverability: the marked words equal the view's bytes [b0, b1) exactly (error)."""
    errors, labels = [], []
    seen, spans = {}, {}
    for it in items:
        p = it["packet"]
        if it["record"] in seen:
            errors.append({"packet": p, "check": "duplicate_record", "detail": {"also": seen[it["record"]]}})
        seen.setdefault(it["record"], p)
        key = (it.get("file"), tuple(it["span"]))
        for q in spans.get(key, []):
            same = it.get("sig") is not None and it.get("sig") == q.get("sig")
            (errors if same else labels).append(
                {"packet": p, "check": "duplicate_operation" if same else "sibling_operation_shared_span",
                 "detail": {"with": q["packet"], "span": list(key[1]), "targets": [it.get("targets"), q.get("targets")],
                            "same_operation": same}})
        spans.setdefault(key, []).append(it)
        b0, b1 = it["span"]
        view = it["view"]
        ok = 0 <= b0 < b1 <= len(view)
        try:
            words = view[b0:b1].decode("utf-8") if ok else None
        except UnicodeDecodeError:
            words, ok = None, False
        if not ok:
            errors.append({"packet": p, "check": "span_bounds", "detail": {"span": [b0, b1], "view_bytes": len(view)}})
        if b1 - b0 < MIN_SPAN:
            errors.append({"packet": p, "check": "short_span", "detail": {"bytes": b1 - b0, "words": words}})
        text = it["text"]
        counts = [text.count(m) for m in markers]
        in_view = [m for m in markers if m.encode("utf-8") in view]
        if counts != [1, 1] or in_view:
            errors.append({"packet": p, "check": "marker_collision", "detail": {"counts": counts, "in_view": in_view}})
        # recoverability: the marked words of the instruction section (after its heading)
        sec = text.rfind("## The instruction")
        body = text[sec:] if sec >= 0 else text
        i, j = body.find(markers[0]), body.find(markers[1])
        got = body[i + len(markers[0]):j] if 0 <= i < j else None
        if words is None or got != words.strip() and got != words:
            errors.append({"packet": p, "check": "not_recoverable",
                           "detail": {"marked": (got or "")[:80], "view": (words or "")[:80]}})
    return errors, labels


def cmd_preflight(a):
    """Preflight of an existing packet set (report only; the registered audit is not regenerated)."""
    cen = {r["id"]: r for r in json.load(open(a.census))["members"]}
    sealed = json.load(open(a.sealed))["classifications"]
    vdir = os.path.dirname(os.path.realpath(a.index))
    want = {x["id"] for x in sealed}
    targets = {}
    for line in open(a.records, encoding="utf-8"):
        if '"ids"' not in line:
            continue
        k = line.find('"record": "')
        if line[k + 11:k + 75] in want:
            x = json.loads(line)
            targets[x["ids"]["record"]] = (x.get("targets"), [x.get("operation"), x.get("targets"), x.get("old_text"),
                                                              x.get("new_text"), x.get("sentences")])
    items = []
    for x in sealed:
        r = cen[x["id"]]
        items.append({"packet": x["packet"], "record": x["id"], "file": r["file"], "span": r["span"],
                      "targets": (targets.get(x["id"]) or (None, None))[0], "sig": (targets.get(x["id"]) or (None, None))[1],
                      "view": open(os.path.join(vdir, r["file"]), "rb").read(),
                      "text": open(os.path.join(a.packets, x["packet"] + ".md"), encoding="utf-8").read()})
    markers = tuple(a.markers.split(",")) if a.markers else REGISTERED_MARKERS
    errors, labels = preflight(items, markers)
    by = _count(e["check"] for e in errors)
    out = {"version": "cik-a3-p22-noact-preflight/1", "packets": len(items),
           "unique_records": len({i["record"] for i in items}),
           "unique_spans": len({(i["file"], tuple(i["span"])) for i in items}),
           "errors_by_check": by, "labels_by_check": _count(l_["check"] for l_ in labels),
           "errors": errors, "labels": labels}
    json.dump(out, open(a.out, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({k: out[k] for k in ("packets", "unique_records", "unique_spans", "errors_by_check", "labels_by_check")},
                     ensure_ascii=False))


def cmd_packets(a):
    cen = {r["id"]: r for r in json.load(open(a.census))["members"]}
    draw = json.load(open(a.draw))
    views = Views(a.index)
    os.makedirs(a.dir, exist_ok=True)
    sealed, pending = [], []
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
        excerpt = v.text[s:c0] + MARKERS[0] + v.text[c0:c1] + MARKERS[1] + v.text[c1:e]
        defs = [v.text[max(0, m.start() - 200):m.end()] for m in st.DEF_RE.finditer(v.mask)][:10]
        heads = [m for m in HEADING_MOD.finditer(v.mask, 0, c0)]
        prev = [m for m in st.ACT_RE.finditer(v.mask, 0, c0)]
        pid = f"P{k:03d}"
        body = [f"# Packet {pid}",
                "",
                "Question: does the marked operation (between the two bracket signs in the last section) act on "
                "the Labour Code, the munka "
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
        pending.append((pid, "\n".join(body), r, open(os.path.join(views.vdir, r["file"]), "rb").read()))
        sealed.append({"packet": pid, "id": r["id"], "instrument": r["instrument"], "stratum": r["stratum"],
                       "class": r["class"], "rule": r["rule"]})
    # preflight before anything is written or sealed
    errors, labels = preflight([{"packet": pid, "text": text, "view": view, "span": r["span"], "record": r["id"],
                                 "file": r["file"], "targets": r.get("targets"), "sig": r.get("sig")}
                                for pid, text, r, view in pending])
    if errors:
        print(json.dumps({"preflight_errors": errors[:20], "count": len(errors)}, ensure_ascii=False))
        sys.exit("packets: preflight failed; nothing written or sealed")
    for pid, text, r, view in pending:
        with open(os.path.join(a.dir, pid + ".md"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    index = [{"packet": s_["packet"], "instrument": s_["instrument"]} for s_ in sealed]
    json.dump({"packets": index, "instruction": "Adjudicate each packet from its own text only."},
              open(os.path.join(a.dir, "INDEX.json"), "w"), indent=1, ensure_ascii=False)
    json.dump({"version": "cik-a3-p22-noact-sealed/1", "draw": {"path": os.path.realpath(a.draw), "sha256": sha(a.draw)},
               "classifications": sealed}, open(a.sealed, "w"), indent=1, ensure_ascii=False)
    print(json.dumps({"packets": len(sealed), "sealed_sha256": sha(a.sealed)}))


PRINCIPLE = ("Structural context provides candidate evidence of target identity; the operative expression establishes "
             "the actual target. A subtitle naming the Mt. cannot by itself establish either relevance or irrelevance.")


def check_target_fixture(path, index=None):
    """The § 90 (3) regression fixture (labels only): its digest and schema; a synthetic
    reproduction of its context (an Mt. subtitle earlier, the closing subtitles later); and, with
    the views index, the real view."""
    f = json.load(open(path, encoding="utf-8"))
    units, bad = f["units"], []
    if hashlib.sha256(json.dumps(units, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest() \
            != f["units_sha256"]:
        bad.append("digest")
    if f.get("principle") != PRINCIPLE:
        bad.append("principle")
    for u in units:
        if u["acts_on_mt"] or u["expected"]["mt_evidence"] or u["expected"]["noact_class"] != "unresolved" \
                or u["governing_heading"]["names_mt"] or not any(c["names_mt"] for c in u["candidate_headings"]):
            bad.append(f"labels {u['record'][:12]}")
    mt = "a munka törvénykönyvéről szóló 2012. évi I. törvény"
    text = (f"65. A{mt[1:]} módosítása\n85. § (1) Az Mt. 46. §-a helyébe a következő rendelkezés lép:\n„46. § Új.”\n"
            "67. Záró rendelkezések\n87. § E törvény 2012. július 1. napján lép hatályba.\n"
            "68. Az Alaptörvény sarkalatosságra vonatkozó követelményének való megfelelés\n"
            "88. § (1) E törvény 73. §-a sarkalatosnak minősül.\n"
            "90. § (3) Hatályát veszti a 26. § (18), (20) és (22) bekezdése, az 57. § (2) bekezdése.\n")
    v = st._TextView(text)
    v.provs = st.provisions(v)
    c0 = v.text.index("(3) Hatályát")
    c1 = v.text.index("\n", c0)
    feat = features(v, c0, c1, "TV/2099/1", {"f"}, "f")
    gh = feat["governing_heading"]
    if not gh or not gh["words"].startswith("68.") or gh["names_mt"] or classify(feat) != ("unresolved", None):
        bad.append(f"synthetic: {gh and gh['words'][:20]} {classify(feat)}")
    # the first pass's reading (the Mt. subtitle as the governing heading) is positive evidence, never irrelevance
    feat65 = dict(feat, governing_heading=dict(gh, acts=[MT], names_mt=True))
    if classify(feat65)[0] != "mt_evidence":
        bad.append("an Mt. subtitle must be positive evidence, not irrelevance")
    if index:
        rows = {x["file"]: x for x in st.load_index(index) if x.get("file")}
        vdir = os.path.dirname(os.path.realpath(index))
        for u in units:
            rv = st.View(os.path.join(vdir, u["file"]))
            rv.provs = st.provisions(rv)
            a0, a1 = bisect.bisect_left(rv.byte, u["carrier_span"][0]), bisect.bisect_left(rv.byte, u["carrier_span"][1])
            ft = features(rv, a0, a1, rows[u["file"]]["key"], {u["file"]}, u["file"])
            g = ft["governing_heading"]
            if not g or g["span"] != u["governing_heading"]["span"] or classify(ft) != ("unresolved", None):
                bad.append(f"corpus {u['record'][:12]}: {g and g['span']} {classify(ft)}")
    if bad:
        print(f"a3_noact_audit target fixture FAILED: {bad}")
        sys.exit(1)
    print(f"a3_noact_audit target fixture {f['units_sha256'][:16]}: {len(units)} cases"
          + (", corpus checked" if index else ", synthetic context checked"))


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
    view = "Előtte. (3) Hatályát veszti a 26. § (18) bekezdése. Utána.".encode("utf-8")
    b0 = view.index("(3)".encode())
    b1 = view.index(" Utána".encode())
    words = view[b0:b1].decode()

    def pk(pid, rec, span=(b0, b1), marked=None, targets=("X § 1",), header="Question: the marked operation?"):
        m = view[span[0]:span[1]].decode("utf-8", "replace") if marked is None else marked
        return {"packet": pid, "record": rec, "file": "f", "span": list(span), "targets": list(targets),
                "sig": ["REPEAL", list(targets)], "view": view,
                "text": f"{header}\n## The instruction\nElőtte. {MARKERS[0]}{m}{MARKERS[1]} Utána."}
    good = pk("P1", "r1")
    checks = [
        ([good], set(), set()),
        ([good, pk("P2", "r1")], {"duplicate_record", "duplicate_operation"}, set()),
        ([good, pk("P2", "r2", targets=("X § 2",))], set(), {"sibling_operation_shared_span"}),
        ([pk("P1", "r1", span=(b0, b0 + 1))], {"short_span"}, set()),
        ([pk("P1", "r1", span=(b0, len(view) + 5))], {"span_bounds", "not_recoverable"}, set()),
        ([pk("P1", "r1", header=f"Question: between {MARKERS[0]} and {MARKERS[1]}?")], {"marker_collision"}, set()),
        ([pk("P1", "r1", marked=words[:-3])], {"not_recoverable"}, set()),
    ]
    for k, (items, want_e, want_l) in enumerate(checks):
        e, l_ = preflight(items)
        if {x["check"] for x in e} != want_e or {x["check"] for x in l_} != want_l:
            print("a3_noact_audit self-test: preflight case", k, [x["check"] for x in e], [x["check"] for x in l_])
            sys.exit(1)
    # a one-byte span inside a multi-byte character is out of bounds
    v2 = "á".encode()
    e, _ = preflight([{"packet": "P1", "record": "r", "file": "f", "span": [0, 1], "targets": None, "view": v2,
                       "text": f"## The instruction {MARKERS[0]}x{MARKERS[1]}"}])
    if "span_bounds" not in {x["check"] for x in e}:
        print("a3_noact_audit self-test: preflight character boundary")
        sys.exit(1)
    bad = [(i, classify(f), w) for i, (f, w) in enumerate(cases) if classify(f) != w]
    for b in bad:
        print("a3_noact_audit self-test: case", b)
    if bad:
        sys.exit(1)
    print(f"a3_noact_audit self-test: {len(cases)} classification cases and 8 preflight cases passed")


def main():
    if sys.argv[1:] == ["--self-test"]:
        return self_test()
    if sys.argv[1:2] == ["--check-target-fixture"]:
        return check_target_fixture(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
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
    q = sub.add_parser("preflight")
    q.add_argument("--packets", required=True)
    q.add_argument("--sealed", required=True)
    q.add_argument("--census", required=True)
    q.add_argument("--index", required=True)
    q.add_argument("--records", required=True)
    q.add_argument("--markers", help="comma-separated pair (default: the registered audit's ⟦,⟧)")
    q.add_argument("--out", required=True)
    a = ap.parse_args()
    {"census": cmd_census, "draw": cmd_draw, "packets": cmd_packets, "preflight": cmd_preflight}[a.cmd](a)


if __name__ == "__main__":
    main()
