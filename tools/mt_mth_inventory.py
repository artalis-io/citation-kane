#!/usr/bin/env python3
"""Experimental A3, Phase 2.2: the Mth. instruction inventory (docs/a3/mt-p22-mth.md).

The Mth. (TV/2012/86) is the Mt.'s (TV/2012/1) transitional and amending act. This tool reads
the Mth.'s own text (its view), independently of the record pipeline, and gives every provision
that mentions the Mt. exactly one class:

| Class | Meaning | Engine (amend-apply, `inventory`) |
| --- | --- | --- |
| `amendment` | (a) a change of the Mt.'s wording (re-enactment, replacement, insertion) | applied only with all four components |
| `transitional` | (b) which law applies to which relationships or time; the Mt.'s text is not changed | inert |
| `reference` | (c) a reference to an existing provision (a criterion, another act's text) | inert |
| `commencement` | (d) a commencement instruction for Mt. provisions | its wording change as (a); its lifecycle effect is exported (`--commencement`), not applied |
| `repeal` | (e) a repeal of Mt. provisions | applied only with all four components and a destructive type |
| `unclassified` | the rules do not decide, or two rules disagree | held |

Every other provision is listed with class `none` (it does not mention the Mt.).

**What is read, and how.** The view is cut into provisions (sections; their paragraphs; annexes)
outside quotations only: a section starts a line with the next section number, a paragraph with
the next paragraph number of its section, so a number inside a quotation (a payload of another
act) or a continuation line ("(19) bekezdése …") starts nothing. A mention of the Mt. is "Mt."
(not "Mth."), "munka törvénykönyv…" not followed by the 1992 act, or "2012. évi I." Each mention
is located inside or outside a quotation, and its designation chain and the word after it are
read. The classes, in this order:

1. **A change formula on the Mt.** (outside quotations): "Az Mt. <designation> a következő /
   az alábbi szöveggel lép hatályba:", "… helyébe a következő rendelkezés lép", "… szöveg lép",
   "… egészül ki", "Hatályát veszti az Mt. …", "… nem lép hatályba". The formula's act is the Mt.
   only when "Az Mt." (or "az Mt.") is the formula's subject at the start of the provision. A
   wording change whose payload is a commencement clause ("E törvény … lép hatályba") is
   `commencement`; a destructive verb whose subject is an Mt. designation is `repeal`; any other
   change is `amendment`. A designation the target grammar cannot read leaves the target
   component unestablished (the event is held), never guessed.
2. **A destructive verb outside quotations without an Mt. change formula**: `transitional` only
   when every Mt. designation is a criterion (followed by a criterion word, or in an oblique
   case) and the verb's subject is not an Mt. designation; otherwise `unclassified`. A
   reference to a provision is never evidence of a destructive operation.
3. **Applicability language outside quotations** (alkalmaz…, irányadó, érteni, tekinteni, a
   date, hatálybalépés…): `transitional`.
4. **Any other mention** (in another act's payload, a citation): `reference`.

**The four components** of a change (classes a, d, e), each with its text span:
- operation: the formula ("… szöveggel lép hatályba": a pre-commencement re-enactment of the
  whole designated unit);
- target: the designation, read by one closed grammar (`desig_targets`);
- payload: the quotation that follows the formula, whitespace-collapsed;
- timing: the Mth.'s commencement clause (87. § (1), one date, its exceptions (2)-(4) read for
  every section number they name), with the provision's section not among them; and the Mt.'s
  own promulgated commencement (298. § (1)), which the change does not follow.

**Matching events** (`--events`, any mode): an event is matched to its provision by its carrier.
- Modes A and B (records): each component is established when the inventory's reading equals
  the event's (operation and pre-commencement flag; targets as address sets; the payload
  whitespace-collapsed; the effective date). When all four are, the inventory resolves the
  record's inventory and timing reasons (`pre_inv_unresolved`, `pre_target_commencement`) and
  the verifier's unread time; the event becomes certain only if nothing else holds it (the
  record identity verified, every other verdict confirmed, no refusal, no other reason).
- Mode C (the ledger): the ledger's operations are adjudicated facts; the inventory adds no
  evidence. It may only contradict one: a component the inventory reads differently (the
  payload compared without whitespace, so a repair space is no contradiction) is withdrawn.
- Payload geometry (A3 Phase 2.3a, `--payload-geometry`, modes A and B): `pre_payload_repair`
  (a payload resting on a space the text repair inserted) is resolved only by an *established*
  payload of tools/a3_payload_geometry.py for the provision (same view, same span, same text; the
  recovered payload differs from the view in spaces only). The event then carries the recovered
  payload (every in-line space set by the PDF's glyph geometry) and keeps the record's text as
  `provenance.payload_geometry.original_new`. Without an established geometry the hold stays,
  typed C, with the geometry's reason.
- An event whose carrier has no class, or whose class has no change, is `unclassified` (held)
  or inert (b, c). A change provision with no matching event becomes a held UNKNOWN event on its
  targets (`inventory_unmatched`): never a silent omission.

**Isolation.** Reads only the Mth. view, the Mt.'s promulgated view and an event file. Refuses
the reference ledger directory, the Phase 2 readers and scores and the Phase 2.1 evaluation.

  tools/mt_mth_inventory.py --mth-view V --mt-view V --out INVENTORY.json
      [--commencement COMMENCEMENT.json]
      [--events IN.jsonl --mode A|B|C --events-out OUT.jsonl --manifest M.json]
      [--payload-geometry GEOMETRY.json]
"""
import argparse
import hashlib
import json
import os
import re
import sys

MTH = "TV/2012/86"
FORBIDDEN = ("/eval/a3/mt-ledger", "/phase2/readers", "/phase2/score", "/p21/eval")
MONTHS = {"január": 1, "február": 2, "március": 3, "április": 4, "május": 5, "június": 6,
          "július": 7, "augusztus": 8, "szeptember": 9, "október": 10, "november": 11, "december": 12}
LOWER = "a-záéíóöőúüű"
CRITERION = ("alapján", "szerint", "szerinti", "értelmében", "tekintetében", "vonatkozásában",
             "tekintettel", "alapuló", "foglalt", "foglaltak", "foglaltakat", "foglaltaktól",
             "meghatározott", "megjelölt", "említett", "előírt", "rögzített", "felsorolt",
             "kivételével", "alkalmazásában", "alkalmazásakor", "alkalmazása", "alkalmazni",
             "alkalmazandó", "rendelkezéseit", "rendelkezéseinek", "rendelkezései", "előtti",
             "utáni", "megelőző", "megelőzően", "követő", "követően", "tartozó", "kapcsolódó",
             "megállapított", "hatálybalépését", "hatálybalépése", "hatálybalépésekor",
             "hatályba", "eltérően")
OBLIQUE = re.compile(r"(?:-?(?:[aáeéoóöő]?(?:ra|re|val|vel|hoz|hez|höz|tól|től|ig|ban|ben|ból|ből|nak|nek|ként)))$")
APPLICABILITY = re.compile(r"alkalmaz|irányadó|érteni|tekinteni|hatálybalép|hatályba lép|"
                           r"\d{4}\. (?:" + "|".join(MONTHS) + r")|\d{4}\. év|eltérően|megilleti|illeti meg|figyelembe venni|"
                           r"vélelmezni|jogosult")
DESTRUCTIVE = re.compile(r"hatályát veszti|hatályukat vesztik|hatályon kívül|nem lép hatályba|elhagy")
CHANGE = re.compile(r"(?:a következő|az alábbi) szöveggel lép hatályba|helyébe a következő|"
                    r"szöveg lép|szövegrész helyébe|egészül ki|hatályát veszti|nem lép hatályba", re.I)


def guard(path):
    p = os.path.realpath(path).replace("\\", "/")  # Windows separators
    for f in FORBIDDEN:
        if f in p:
            sys.exit(f"refused: {path} is outside this tool's inputs ({f})")
    return p


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def ws(s):
    return " ".join(s.split())


# ---- provisions ---------------------------------------------------------------------------

SEC = re.compile(r"(\d+)(?:/([A-Z]))?\. §")
PAR = re.compile(r"\((\d+)([a-z]?)\)(?![–-])(?! bekezdés)")
ANNEX = re.compile(r"(\d+)\. melléklet a 2012\. évi LXXXVI\. törvényhez")
PART = re.compile(r"(ELSŐ|MÁSODIK|HARMADIK) RÉSZ$")
SUBTITLE = re.compile(r"(\d+)\. [A-ZÁÉÍÓÖŐÚÜŰ]")


def provisions(t):
    """(provisions in order, the per-character quotation depth, quotation anomalies).

    The depth is counted line by line. A quotation left open (an unclosed „) would hide every
    later provision, so at a line where a quotation is open the count is reset when the line is
    the next subtitle of the act and the next section starts within three lines: that heading
    and section can only be the act's own. Each reset is reported, with the provision whose
    quotation was left open; that provision is unclassified (`quotation_unbalanced`)."""
    lines, pos = [], 0
    for ln in t.split("\n"):
        lines.append((pos, ln))
        pos += len(ln) + 1
    dep = [0] * (len(t) + 1)
    anomalies = []
    starts = []  # (offset, section, paragraph, kind)
    sec, par, sub, annex_n = 0, 0, 0, 0
    headings = []
    d = 0
    for li, (off, ln) in enumerate(lines):
        if d > 0 and SUBTITLE.match(ln) and int(SUBTITLE.match(ln).group(1)) == sub + 1 and \
                any(x[1].startswith(f"{sec + 1}. §") for x in lines[li + 1:li + 4]):
            anomalies.append({"at": off, "line": li + 1, "open_depth": d,
                              "in_provision_from": starts[-1][0] if starts else None})
            d = 0
        for k, ch in enumerate(ln):
            dep[off + k] = d
            if ch == "„":
                d += 1
            elif ch == "”":
                d = max(0, d - 1)
        if off + len(ln) < len(dep):
            dep[off + len(ln)] = d
        if dep[off] != 0 or not ln:
            continue
        m = SEC.match(ln)
        if m and m.group(2) is None and int(m.group(1)) == sec + 1:
            sec, par = int(m.group(1)), 0
            rest = ln[m.end():].lstrip()
            pm = PAR.match(rest)
            if pm and int(pm.group(1)) == 1:
                par = 1
                starts.append((off, sec, 1, "par"))
            else:
                starts.append((off, sec, None, "sec"))
            continue
        pm = PAR.match(ln)
        if pm and sec and int(pm.group(1)) == par + 1 and not pm.group(2):
            par += 1
            starts.append((off, sec, par, "par"))
            continue
        am = ANNEX.match(ln)
        if am and int(am.group(1)) == annex_n + 1:
            annex_n += 1
            starts.append((off, None, annex_n, "annex"))
            continue
        if PART.match(ln.strip()):
            headings.append((off, ln.strip()))
            continue
        sm = SUBTITLE.match(ln)
        if sm and int(sm.group(1)) == sub + 1 and not SEC.match(ln):
            sub += 1
            headings.append((off, ln.strip()))
    out = []
    for k, (off, s, p, kind) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(t)
        # a heading line between two provisions ends the earlier one
        for hoff, _ in headings:
            if off < hoff < end:
                end = hoff
                break
        if kind == "annex":
            key = f"melléklet {p}"
        else:
            key = f"{s}" + (f" ({p})" if p else "")
        h = [x for x in headings if x[0] < off]
        out.append({"key": key, "section": s, "paragraph": p, "kind": kind, "span": [off, end],
                    "heading": h[-1][1] if h else None,
                    "part": next((x[1] for x in reversed(h) if PART.match(x[1])), None),
                    "quotation_unbalanced": any(off <= x["in_provision_from"] < end or
                                                (x["in_provision_from"] is not None and
                                                 x["in_provision_from"] <= off < x["at"])
                                                for x in anomalies)})
    return out, dep, anomalies


# ---- mentions -----------------------------------------------------------------------------

MENTION = re.compile(r"(?<![A-Za-zÁ-ű])Mt\.(?!h)|[Mm]unka\s+[Tt]örvénykönyv[" + LOWER + r"]*"
                     r"|2012\.\s+évi\s+I\.(?![IVXLC])")
OLD_ACT = re.compile(r"\s+szóló\s+1992\.")
TOK = re.compile(r"\s*(\d+(?:/[A-Z])?\.(?:–\d+(?:/[A-Z])?\.)?\s*§(?:-[" + LOWER + r"]+)?|\(\d+[a-z]?\)(?:–\(\d+[a-z]?\))?"
                 r"|bekezdés[" + LOWER + r"]*|[a-z]{1,2}\)(?:–[a-z]{1,2}\))?|pont[" + LOWER + r"]*|alpont[" + LOWER + r"]*"
                 r"|[IVXLC]+\.|fejezet[" + LOWER + r"]*|mondat[" + LOWER + r"]*|–|,|és|valamint|illetve|vagy)")


def chain_after(s, i):
    """the designation chain after a mention ending at i: (chain text, end, next word)"""
    j, parts = i, []
    while True:
        m = TOK.match(s, j)
        if not m or not m.group(1):
            break
        parts.append(m.group(1))
        j = m.end()
    # trailing connectors belong to the sentence, not the chain
    while parts and parts[-1] in ("–", ",", "és", "valamint", "illetve", "vagy"):
        parts.pop()
    chain = " ".join(parts)
    k = i
    if parts:
        k = s.index(parts[-1], i) + len(parts[-1])
    nw = re.match(r"\s*([" + LOWER + r"A-ZÁÉÍÓÖŐÚÜŰ\-]+)", s[k:])
    return chain, k, nw.group(1) if nw else None


def role(chain, nxt):
    """subject (a nominative designation), criterion, object, act (no designation)"""
    if not chain:
        return "act"
    last = chain.split()[-1]
    if nxt and (nxt in CRITERION or nxt.startswith(("alkalmaz", "hatályb", "szerint"))):
        return "criterion"
    if OBLIQUE.search(last) and not last.endswith(("pontja", "bekezdése", "§-a", "-a", "-e")):
        return "criterion"
    if last.endswith("t"):
        return "object"
    return "subject"


def mentions(t, dep, b, e):
    out = []
    s = t[b:e]
    for m in MENTION.finditer(s):
        a = b + m.start()
        if m.group(0)[0] in "Mm" and m.group(0) != "Mt." and OLD_ACT.match(s, m.end()):
            continue  # the 1992 Labour Code, not the Mt.
        chain, k, nxt = chain_after(ws(s[m.end():m.end() + 300]), 0) if m.group(0) == "Mt." else ("", 0, None)
        out.append({"at": a, "text": m.group(0), "quoted": dep[a] > 0, "designation": chain or None,
                    "next": nxt, "role": role(chain, nxt) if m.group(0) == "Mt." else "act"})
    return out


def unquoted(t, dep, b, e):
    return "".join(ch if dep[b + k] == 0 and ch not in "„”" else " " for k, ch in enumerate(t[b:e]))


# ---- targets ------------------------------------------------------------------------------

DESIG = re.compile(r"^(\d+)(?:–(\d+))?\. §(?:-a)?(?: \((\d+)\)(?:(–| és )\((\d+)\))? bekezdés(?:e)?"
                   r"(?: ([a-z])\) pontja)?)?$")


def desig_targets(d):
    """the Mt. addresses a formula's designation names, or None when the grammar cannot read it"""
    m = DESIG.match(d or "")
    if not m:
        return None
    s1, s2, p1, conj, p2, pt = m.groups()
    if s2:
        if p1:
            return None
        return [f"§ {x}" for x in range(int(s1), int(s2) + 1)]
    if not p1:
        return [f"§ {s1}"]
    if p2:
        if pt:
            return None
        lo, hi = int(p1), int(p2)
        ps = list(range(lo, hi + 1)) if conj == "–" else [lo, hi]
        return [f"§ {s1} ({x})" for x in ps]
    return [f"§ {s1} ({p1})" + (f" {pt})" if pt else "")]


def date_of(y, mon, d):
    return f"{int(y):04d}-{MONTHS[mon]:02d}-{int(d):02d}"


# ---- timing -------------------------------------------------------------------------------

CLAUSE = re.compile(r"^(?:\d+\. § )?\(1\) E törvény – a \((\d+)\)–\((\d+)\) bekezdésben foglalt kivétellel – "
                    r"(\d{4})\. (\w+) (\d{1,2})\. napján lép hatályba\.")


def mth_timing(t, provs, dep):
    """The act's own commencement clause (87. § (1) in the Mth.): the one provision, outside
    quotations, reading "E törvény – a (k)–(n) bekezdésben foglalt kivétellel – DATE napján lép
    hatályba."; its date, and the sections its exception paragraphs (k)-(n) name"""
    found = [p for p in provs if p["kind"] != "annex" and CLAUSE.match(ws(unquoted(t, dep, *p["span"])))]
    if len(found) != 1:
        return None
    p1 = found[0]
    s = ws(t[p1["span"][0]:p1["span"][1]])
    m = CLAUSE.match(s)
    if not m or m.group(4) not in MONTHS:
        return None
    lo, hi = int(m.group(1)), int(m.group(2))
    exc, named = [], set()
    for k in range(lo, hi + 1):
        q = next((p for p in provs if p["key"] == f"{p1['section']} ({k})"), None)
        if not q:
            return None
        qs = ws(t[q["span"][0]:q["span"][1]])
        exc.append({"key": q["key"], "span": q["span"], "text": qs})
        named |= {int(x) for x in re.findall(r"(\d+)\. §", qs)}
    return {"clause": f"{p1['section']}. § (1)", "span": p1["span"], "text": s, "date": date_of(*m.group(3, 4, 5)),
            "exceptions": exc, "sections_excepted": sorted(named)}


def mt_commencement(mt_view):
    text = open(mt_view, encoding="utf-8").read()
    m = re.findall(r"298\. § \(1\) E törvény\s+(\d{4})\.\s*(\w+)\s+(\d{1,2})\.\s*napján\s+lép\s+hatályba\.", text)
    if len(m) != 1:
        return None
    return {"clause": "Mt. 298. § (1) (promulgated)", "date": date_of(*m[0])}


# ---- classification -----------------------------------------------------------------------

FORMULA = re.compile(r"^(?:\(\d+\)\s*)?(?:\d+\. §\s*(?:\(\d+\)\s*)?)?Az Mt\. (.+?) (a következő|az alábbi) szöveggel lép hatályba:")


def classify(t, dep, p, timing, mtc):
    b, e = p["span"]
    ms = mentions(t, dep, b, e)
    rec = dict(p, mentions=ms)
    if not ms:
        rec["class"] = "none"
        return rec
    un = ws(unquoted(t, dep, b, e))
    full = ws(t[b:e])
    evid = {"provision_text": full[:600], "unquoted": un[:600]}
    if p.get("quotation_unbalanced"):
        rec.update({"class": "unclassified", "evidence": evid,
                    "uncertainty": {"code": "quotation_unbalanced", "typed": ["E", "C"],
                                    "why": "a quotation is left open: what is quoted cannot be told"}})
        return rec
    fm = FORMULA.match(full)
    mt_formula = bool(re.match(r"^(?:\(\d+\)\s*)?(?:\d+\. §\s*(?:\(\d+\)\s*)?)?(?:Az|az|Hatályát veszti az) Mt\. ", full)) \
        and bool(CHANGE.search(un))
    if fm:
        desig = fm.group(1)
        targets = desig_targets(desig)
        # the payload: the first quotation after the formula, to its matching close
        qb = t.index("„", b + len(t[b:e]) - len(t[b:e].lstrip()))
        q = qb + 1
        d = 1
        while q < e and d:
            d += t[q] == "„"
            d -= t[q] == "”"
            q += 1
        payload = t[qb + 1:q - 1] if d == 0 else None
        ctx = re.search(r"szöveggel lép hatályba:\s*\(([^„]*)\)\s*$", ws(t[b:qb]))
        op = {"formula": fm.group(0), "type": "REENACT", "pre_commencement": True,
              "span": [b, b + len(fm.group(0))]}
        tgt = {"designation": desig, "addresses": targets} if targets else None
        pay = {"span": [qb + 1, q - 1], "text": ws(payload)} if payload is not None else None
        tim = None
        if timing and mtc and p["section"] not in timing["sections_excepted"] and \
                timing["date"] <= mtc["date"]:
            tim = {"date": timing["date"], "carrier": {k: timing[k] for k in ("clause", "date", "sections_excepted")},
                   "provision_not_excepted": p["section"], "target_act_commencement": mtc,
                   "relation": "the change takes effect on or before the target act's own commencement"}
        cls = "commencement" if payload and re.search(r"E törvény[^„”]{0,200}lép hatályba", payload) else "amendment"
        rec.update({"class": cls, "evidence": dict(evid, op=op, target=tgt, payload=pay, time=tim,
                                                   context=ctx.group(1) if ctx else None)})
        if cls == "commencement":
            rec["commencement"] = commencement_of(payload)
        rec["missing"] = [k for k in ("op", "target", "payload", "time") if not rec["evidence"][k]]
        return rec
    unq_ms = [m for m in ms if not m["quoted"]]
    if mt_formula:
        # an Mt. change formula of another shape: the grammar reads only the formula above
        rec.update({"class": "unclassified", "evidence": evid,
                    "uncertainty": {"code": "formula_unread", "typed": ["E", "C"]}})
        return rec
    if DESTRUCTIVE.search(un):
        crit = all(m["role"] in ("criterion", "act") for m in unq_ms)
        if crit:
            rec.update({"class": "transitional", "evidence": dict(
                evid, destructive_verb=DESTRUCTIVE.search(un).group(0),
                roles=[{"designation": m["designation"], "next": m["next"], "role": m["role"]} for m in unq_ms],
                rule="destructive verb; every Mt. designation a criterion: the verb's subject is not an Mt. unit")})
        else:
            rec.update({"class": "unclassified", "evidence": evid,
                        "uncertainty": {"code": "destructive_subject_unread", "typed": ["E"]}})
        return rec
    if unq_ms and APPLICABILITY.search(un):
        rec.update({"class": "transitional", "evidence": dict(
            evid, applicability=APPLICABILITY.search(un).group(0),
            roles=[{"designation": m["designation"], "next": m["next"], "role": m["role"]} for m in unq_ms])})
        return rec
    rec.update({"class": "reference", "evidence": dict(
        evid, where="quotation" if not unq_ms else "citation",
        rule="mentions only in another act's quoted text" if not unq_ms else "a citation without a change formula")})
    return rec


def commencement_of(payload):
    s = ws(payload)
    m = re.search(r"\(2\) E törvény (.+?) (\d{4})\. (\w+) (\d{1,2})\. napján lép hatályba", s)
    m1 = re.search(r"\(1\) E törvény(?: – [^–]+ –)? (\d{4})\. (\w+) (\d{1,2})\. napján lép hatályba", s)
    secs = []
    if m:
        for a, b2 in re.findall(r"(\d+)(?:–(\d+))?\. §", m.group(1)):
            secs += [f"§ {x}" for x in range(int(a), int(b2 or a) + 1)]
    return {"act_from": date_of(*m1.groups()) if m1 else None,
            "postponed": {"sections": secs, "from": date_of(*m.group(2, 3, 4))} if m else None,
            "note": "exported for the commencement workstream; not applied here"}


def postponed_timing(recs, mode="withhold"):
    """A change whose target lies in a section whose commencement a commencement instruction of
    the act changes: the target's commencement is not the act's own, and the instruction is not
    applied here, so the change's timing against its target is not established (T). Applied as
    read, the target would come into force with the act on a date it awaited (the postponed
    commencement, docs/a3/mt-p21-report.md § 4.2).

    mode "pre" (A3 Phase 2.2 integration, `--postponed pre`; only with the drivers'
    `--commencement sections`, which applies the postponement): a pre-commencement change of the
    whole wording ("... a következő szöveggel lép hatályba") of a postponed section, read to take
    effect on the act's date, which is before the postponed date, keeps its timing: it changes
    the wording of a unit that still awaits its own commencement. The engine applies it only if
    the target is awaiting on that date (else refused, uncertain)."""
    post = {}
    for r in recs:
        if r["class"] == "commencement" and (r["commencement"] or {}).get("postponed"):
            for x in r["commencement"]["postponed"]["sections"]:
                post[x] = (r["key"], r["commencement"]["postponed"]["from"])
    for r in recs:
        if r["class"] not in ("amendment", "commencement", "repeal"):
            continue
        ts = (r["evidence"].get("target") or {}).get("addresses") or []
        hit = [(x, post[re.match(r"§ \d+(?:/[A-Z])?", x).group(0)]) for x in ts
               if re.match(r"§ \d+(?:/[A-Z])?", x) and re.match(r"§ \d+(?:/[A-Z])?", x).group(0) in post]
        if hit and r["evidence"].get("time") and mode == "pre" and \
                (r["evidence"].get("op") or {}).get("pre_commencement") and \
                all(r["evidence"]["time"]["date"] < h[1][1] for h in hit):
            r["evidence"]["time_postponed_target"] = {
                "why": "a pre-commencement change of a section a commencement instruction postpones: "
                       "it changes the wording while the target awaits its own commencement",
                "instruction": hit[0][1][0], "target_commences": hit[0][1][1],
                "change_effective": r["evidence"]["time"]["date"], "rule": "--postponed pre"}
            continue
        if hit and r["evidence"].get("time"):
            r["evidence"]["time_withheld"] = {
                "why": "the target's section is postponed by a commencement instruction not applied here",
                "instruction": hit[0][1][0], "target_commences": hit[0][1][1],
                "read": r["evidence"]["time"]}
            r["evidence"]["time"] = None
            r["missing"] = sorted(set(r.get("missing", [])) | {"time"})
    return recs


# ---- events -------------------------------------------------------------------------------

INV_REASONS = {"pre_inv_unresolved", "pre_target_commencement"}
# resolved only by an established payload geometry (tools/a3_payload_geometry.py, A3 Phase 2.3a)
GEOM_REASONS = {"pre_payload_repair"}


def geometry_entry(geometry, key, pe):
    """the provision's established payload geometry, or (None, why)"""
    if not geometry:
        return None, None
    g = geometry.get(key)
    if not g:
        return None, "no payload geometry for the provision"
    if not g.get("established"):
        return None, g.get("why") or "payload geometry not established"
    if not pe.get("payload") or g.get("original_ws") != pe["payload"]["text"] or \
            list(g.get("span") or []) != list(pe["payload"]["span"]):
        return None, "the geometry's payload is not the inventory's (span or text)"
    if "".join(g["recovered_ws"].split()) != "".join(g["original_ws"].split()):
        return None, "the recovered payload differs from the view in more than spaces"
    return g, None


def carrier_key(e):
    c = (e.get("provenance") or {}).get("carrier") or ""
    c = c.replace(MTH, "").strip()
    m = re.match(r"^§ (\d+)(?: \((\d+)\))?", c)
    return (m.group(1) + (f" ({m.group(2)})" if m.group(2) else "")) if m else None


def ev_targets(e):
    out = []
    for t in e.get("targets") or [e.get("target")]:
        if isinstance(t, dict):
            a, b = t["from"], t["to"]
            ma, mb = re.match(r"^§ (\d+)(?: \((\d+)\))?$", a), re.match(r"^§ (\d+)(?: \((\d+)\))?$", b)
            if not ma or not mb:
                return None
            if ma.group(2) and mb.group(2) and ma.group(1) == mb.group(1):
                out += [f"§ {ma.group(1)} ({x})" for x in range(int(ma.group(2)), int(mb.group(2)) + 1)]
            elif not ma.group(2) and not mb.group(2):
                out += [f"§ {x}" for x in range(int(ma.group(1)), int(mb.group(1)) + 1)]
            else:
                return None
        else:
            out.append(t)
    return out


def segment(payload, targets, want):
    """the payload's part for the targets `want` (a subset, in order), by the targets' labels"""
    if want == targets:
        return payload
    labels = [re.sub(r"^§ \d+ ", "", x) if "(" in x else x.replace("§ ", "") + ". §" for x in targets]
    pos = []
    for lb in labels:
        k = payload.find(lb, pos[-1] + 1 if pos else 0)
        if k < 0:
            return None
        pos.append(k)
    pos.append(len(payload))
    idx = [targets.index(w) for w in want]
    if idx != list(range(idx[0], idx[-1] + 1)):
        return None
    return payload[pos[idx[0]]:pos[idx[-1] + 1]].strip()


def annotate(events, inv, mode, geometry=None):
    """geometry: {provision key: payload entry of tools/a3_payload_geometry.py} (modes A and B)"""
    by_key = {p["key"]: p for p in inv["provisions"]}
    out, log = [], []
    matched = set()
    for e in events:
        if e.get("instrument") != MTH:
            out.append(e)
            continue
        key = carrier_key(e)
        p = by_key.get(key)
        e = json.loads(json.dumps(e))
        ent = {"event": e["id"], "carrier": key}
        if not p or p["class"] in ("none", "unclassified"):
            cls = "unclassified"
            e["inventory"] = {"class": cls, "provision": key, "evidence": {}}
            e["certain"] = False
            e["blockers"] = (e.get("blockers") or []) + [{"code": "inventory", "evidence": {
                "class": cls, "provision": key, "why": "no class for the carrier" if not p else p.get("uncertainty"),
                "typed": ["E", "C"]}}]
            ent.update(cls=cls, outcome="held")
            out.append(e)
            log.append(ent)
            continue
        cls = p["class"]
        if cls in ("transitional", "reference"):
            e["inventory"] = {"class": cls, "provision": key, "evidence": {
                "rule": p["evidence"].get("rule"), "roles": p["evidence"].get("roles"),
                "applicability": p["evidence"].get("applicability"),
                "destructive_verb": p["evidence"].get("destructive_verb")}}
            ent.update(cls=cls, outcome="inert", op=e["op"], targets=e.get("targets") or [e.get("target")])
            out.append(e)
            log.append(ent)
            continue
        matched.add(key)
        pe = p["evidence"]
        comp = {}
        tg = ev_targets(e)
        it = (pe.get("target") or {}).get("addresses")
        if mode in ("A", "B"):
            comp["op"] = pe["op"] if pe.get("op") and e["op"] == pe["op"]["type"] and \
                e.get("pre_commencement") == pe["op"]["pre_commencement"] else None
            comp["target"] = pe["target"] if it and tg == it else None
            comp["payload"] = pe["payload"] if pe.get("payload") and \
                ws(e.get("new") or "") == pe["payload"]["text"] else None
            comp["time"] = pe["time"] if pe.get("time") and e.get("effective") == pe["time"]["date"] else None
        else:
            led = {"op": "ledger", "target": "ledger", "payload": "ledger", "time": "ledger"}
            contra = []
            if pe.get("op") and (e["op"] != pe["op"]["type"] or e.get("pre_commencement") != pe["op"]["pre_commencement"]):
                contra.append("op")
            if it and (tg is None or not set(tg) <= set(it)):
                contra.append("target")
            if pe.get("payload") and it and tg and set(tg) <= set(it):
                seg = segment(pe["payload"]["text"], it, [x for x in it if x in tg])
                if seg is not None and seg.replace(" ", "") != ws(e.get("new") or "").replace(" ", ""):
                    contra.append("payload")
            if pe.get("time") and e.get("effective") != pe["time"]["date"]:
                contra.append("time")
            comp = {k: (None if k in contra else {"source": led[k], "inventory": bool(pe.get(k))})
                    for k in ("op", "target", "payload", "time")}
            ent["contradicted"] = contra
        e["inventory"] = {"class": cls, "provision": key, "evidence": comp}
        missing = [k for k, v in comp.items() if v is None]
        ent.update(cls=cls, missing=missing)
        g, gwhy = geometry_entry(geometry, key, pe) if mode in ("A", "B") else (None, None)
        resolvable = INV_REASONS | (GEOM_REASONS if g else set())
        if mode in ("A", "B") and not missing:
            # the inventory establishes what the record's inventory and timing reasons hold; an
            # established payload geometry establishes the payload a repair space held
            rest, ok = [], True
            for b in e.get("blockers") or []:
                ev = dict(b.get("evidence") or {})
                if b["code"].startswith("held:"):
                    allr = [r for r in ev.get("all") or [] if r not in resolvable]
                    v = dict(ev.get("verify") or {})
                    if v.get("time") == "unread":
                        v["time"] = "inventory"
                    others = [k for k, x in v.items() if k != "time" and x != "confirmed"]
                    ok &= b["code"] == "held:identity_verified" and not allr and not ev.get("refusal") \
                        and not others
                    ev.update(all=allr, reasons=[r for r in ev.get("reasons") or [] if r not in resolvable],
                              verify=v, resolved_by_inventory=sorted(INV_REASONS & set(b["evidence"].get("all") or [])))
                    if g and GEOM_REASONS & set(b["evidence"].get("all") or []):
                        ev["resolved_by_geometry"] = sorted(GEOM_REASONS & set(b["evidence"].get("all") or []))
                    elif gwhy and GEOM_REASONS & set(allr):
                        ev["payload_geometry"] = {"why": gwhy, "typed": ["C"]}
                    rest.append(dict(b, evidence=ev))
                else:
                    ok = False
                    rest.append(b)
            if ok and e.get("effective"):
                e["certain"] = True
                e["blockers"] = []
                e.setdefault("provenance", {})["inventory_resolution"] = {
                    "provision": key, "resolved": sorted(INV_REASONS), "components": ["op", "target", "payload", "time"]}
                if g:
                    # the payload as printed: the view's text with every in-line space set by the
                    # glyph geometry; the record's text is kept as the pre-repair evidence
                    e["provenance"]["payload_geometry"] = {
                        "provision": key, "span": g["span"], "version": geometry.get("_version"),
                        "geometry_sha256": geometry.get("_sha256"), "original_new": e.get("new"),
                        "recovered_new": g["recovered_ws"], "changed": e.get("new") != g["recovered_ws"],
                        "counts": g["counts"], "boundary": g["boundary"],
                        "pages": sorted({x["page"] for x in g["lines"]}),
                        "corrections": [d for d in g["decisions"] if d.get("kind") != "repair_confirmed"]}
                    e["new"] = g["recovered_ws"]
                    ent["payload_geometry"] = {"changed": e["provenance"]["payload_geometry"]["changed"],
                                               "counts": g["counts"]}
                ent["outcome"] = "certain"
            else:
                e["blockers"] = rest
                ent["outcome"] = "held (other blockers)"
        elif missing:
            e["certain"] = False
            e["blockers"] = (e.get("blockers") or []) + [{"code": "inventory", "evidence": {
                "class": cls, "provision": key, "missing": missing,
                "typed": sorted({"op": "E", "target": "E", "payload": "C", "time": "T"}[k] for k in missing)}}]
            ent["outcome"] = "held"
        else:
            ent["outcome"] = "as given"
        out.append(e)
        log.append(ent)
    # change provisions without an event: never a silent omission
    unmatched = []
    for p in inv["provisions"]:
        if p["class"] in ("amendment", "commencement", "repeal") and p["key"] not in matched:
            ts = (p["evidence"].get("target") or {}).get("addresses")
            ev = {"id": f"inventory:{MTH}:{p['key']}", "instruction": f"inventory:{MTH}:{p['key']}",
                  "op": "UNKNOWN", "pre_commencement": False, "targets": ts or [""],
                  "scope": {"kind": "whole", "n": None}, "all_occurrences": False, "old": None, "new": None,
                  "effective": None, "promulgated": "2012-06-28", "instrument": MTH,
                  "position": [p["span"][0], 0], "certain": False,
                  "blockers": [{"code": "inventory_unmatched", "evidence": {
                      "provision": p["key"], "class": p["class"], "typed": ["E", "C", "T"]}}],
                  "provenance": {"inventory": p["key"]}}
            out.append(ev)
            unmatched.append(p["key"])
    return out, log, unmatched


def structural_refusal(manifest):
    """The inventory recovers changes the frozen path held; without structural repeal extraction
    or the completeness guard such a recovery can determine a unit in force after its container
    was repealed (test/fixtures/a3-p22-inventory-chapter.json: Mt. § 227 (1) b) on 2026-12-31,
    chapter XVII repealed from 2016-09-01 by TV/2016/49 § 10 b)). None when admissible, else why."""
    if not manifest:
        return "modes A and B need --driver-manifest (the inventory is admissible only with --supplement or --guard)"
    m = json.load(open(guard(manifest)))
    if not (m.get("supplement") or m.get("guard") is not None):
        return ("the driver ran without --supplement and without --guard: the inventory alone is not admissible "
                "(test/fixtures/a3-p22-inventory-chapter.json)")
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mth-view", required=True)
    ap.add_argument("--mt-view", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--commencement")
    ap.add_argument("--events")
    ap.add_argument("--mode", choices=("A", "B", "C"))
    ap.add_argument("--events-out")
    ap.add_argument("--manifest")
    ap.add_argument("--driver-manifest", help="the driver's manifest of the events (modes A and B): it must show "
                    "--supplement or --guard (test/fixtures/a3-p22-inventory-chapter.json)")
    ap.add_argument("--allow-without-structural", action="store_true",
                    help="annotate A/B events without structural repeals or the guard: measurement only, "
                         "not admissible for production (the § 227 (1) b) counterexample)")
    ap.add_argument("--payload-geometry", help="tools/a3_payload_geometry.py's output for the Mth. view (modes A "
                    "and B): an established payload resolves pre_payload_repair and is applied as recovered")
    ap.add_argument("--postponed", choices=("withhold", "pre"), default="withhold",
                    help="changes of sections a commencement instruction postpones: withhold their "
                         "timing (default) or read them as pre-commencement wording changes (only "
                         "with the drivers' --commencement sections)")
    a = ap.parse_args()
    for p in (a.mth_view, a.mt_view, a.out, a.commencement, a.events, a.events_out, a.manifest, a.payload_geometry):
        if p:
            guard(p)
    t = open(a.mth_view, encoding="utf-8").read()
    provs, dep, anomalies = provisions(t)
    timing = mth_timing(t, provs, dep)
    mtc = mt_commencement(a.mt_view)
    recs = postponed_timing([classify(t, dep, p, timing, mtc) for p in provs], a.postponed)
    counts = {}
    for r in recs:
        counts[r["class"]] = counts.get(r["class"], 0) + 1
    inv = {"version": "cik-a3-p22-mth-inventory/1", "instrument": MTH,
           "inputs": {"mth_view": {"path": os.path.realpath(a.mth_view), "sha256": sha(a.mth_view)},
                      "mt_view": {"path": os.path.realpath(a.mt_view), "sha256": sha(a.mt_view)},
                      "tool_sha256": sha(__file__)},
           "timing": timing, "mt_commencement": mtc, "quotation_anomalies": anomalies,
           "counts": counts, "provisions": recs}
    json.dump(inv, open(a.out, "w"), ensure_ascii=False, indent=1)
    if a.commencement:
        cm = [{"provision": r["key"], "instruction": r["commencement"],
               "target": (r["evidence"].get("target") or {}).get("addresses"),
               "span": r["span"]} for r in recs if r["class"] == "commencement"]
        json.dump({"version": "cik-a3-p22-mth-commencement/1", "instrument": MTH, "instructions": cm},
                  open(a.commencement, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(counts, ensure_ascii=False))
    if a.events:
        if a.mode in ("A", "B") and not a.allow_without_structural:
            refusal = structural_refusal(a.driver_manifest)
            if refusal:
                sys.exit("mt_mth_inventory: " + refusal)
        events = [json.loads(x) for x in open(a.events, encoding="utf-8") if x.strip()]
        geometry = None
        if a.payload_geometry:
            gj = json.load(open(a.payload_geometry, encoding="utf-8"))
            if gj["inputs"]["view"]["sha256"] != sha(a.mth_view):
                sys.exit("mt_mth_inventory: the payload geometry was made on another view")
            geometry = dict(gj["payloads"], _version=gj["version"], _sha256=sha(a.payload_geometry))
        out, log, unmatched = annotate(events, inv, a.mode, geometry)
        with open(a.events_out, "w", encoding="utf-8") as f:
            for e in out:
                f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
        man = {"version": "cik-a3-p22-mth-annotate/1", "mode": a.mode,
               "inputs": {"events": {"path": os.path.realpath(a.events), "sha256": sha(a.events)},
                          "inventory": {"path": os.path.realpath(a.out), "sha256": sha(a.out)}}
               | ({"payload_geometry": {"path": os.path.realpath(a.payload_geometry),
                                        "sha256": sha(a.payload_geometry)}} if a.payload_geometry else {}),
               "events": log, "unmatched_provisions": unmatched,
               "output": {"path": os.path.realpath(a.events_out), "sha256": sha(a.events_out),
                          "events": len(out)}}
        json.dump(man, open(a.manifest, "w"), ensure_ascii=False, indent=1)
        oc = {}
        for x in log:
            oc[f'{x["cls"]}:{x.get("outcome")}'] = oc.get(f'{x["cls"]}:{x.get("outcome")}', 0) + 1
        print(json.dumps({"annotated": len(log), "outcomes": oc, "unmatched": unmatched}, ensure_ascii=False))


if __name__ == "__main__":
    main()
