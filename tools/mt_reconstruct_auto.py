#!/usr/bin/env python3
"""Experimental A3, Phase 2: modes A and B. Turn a corpus run's records into engine events for the Mt.

**Isolation.** This is the automatic path. It reads only:
- the records file of a corpus run;
- the views index (promulgation dates);
- the promulgated Mt. view, for its own commencement clause.

It refuses any input under `eval/a3/mt-ledger/` and writes the SHA-256 of every input it opened
to the manifest.

**Selection.** Every record with a target in the Mt. (`TV/2012/1`), except the Mt.'s own
records.

**Events** follow the engine's event format (docs/design/mt-phase2-design.md):

| Record | Event |
| --- | --- |
| `qualified_for_application` | `certain: true` |
| any other level | `certain: false`, with a blocker naming the level, the reason bits, the refusal and the verifier's verdicts |
| PRE_COMMENCEMENT_CHANGE | a pre-commencement REENACT, or a pre-commencement REPLACE_TEXT when it has old text |
| time `target_commencement` | the Mt.'s own commencement date, read from 298. § (1) by `base_commencement` |
| time `conditional` or unresolved | `effective: null` (time unresolved) |
| `sentences` | one event per sentence, in the same instruction |
| parent opening and closing words | `context` |

**Uncovered formulas** (an amending formula the parser saw but produced no record for). For an
instrument with Mt. records, its **Mt. region** is the issue interval from the first to the last
carrier span of those records.
- **Inside the region:** the formula becomes an `UNKNOWN` event. It is always uncertain, and
  targets every Mt. unit that the instrument's records touch.
- **Outside the region:** it is an act-level **open item**. It is listed in the manifest with its
  position, but attached to no unit. An omnibus act amends many laws, and a formula outside the
  Mt.'s run of carriers is evidence about another law.

Whether an open item hid an Mt. change is scored against the ledger as a silent omission. It is
never assumed away.

**The base.** The Mt.'s commencement is a COMMENCE event for the whole act, at the date of the
act's own clause. The clause is read mechanically: "E törvény <date> lép hatályba", with no
exception. If the clause has any exception, the driver stops: the base commencement is then
not established.

**Per-section commencement (`--commencement sections`, A3 Phase 2.2).** `whole` (the default)
reproduces the registered single COMMENCE of the act. `sections` reads the Mt.'s commencement
regime from the gazette views with tools/mt_commencement.py: the Mt.'s 298. § and its
pre-commencement replacement by the Mth. 85. § (47), whose instrument and target the run's records
name (the replacement's text is read from the gazette view, not from the record). The act's
COMMENCE then carries the excepted sections ("except"), and each exception date has its own
COMMENCE of the excepted sections. A regime that cannot be read, or an amendment of the clause that
no reading explains, gives one COMMENCE of the act of unresolved date with "force_only": its
entry into force is unknown (typed T), never guessed.

**Operation types (`--types`).** `registered` (the default) reproduces Phase 2's events byte for
byte. It loses destructive scope: the frozen library has one ANNUL for a whole-unit annulment and
for an annulment of words ("szövegrésze … megsemmisíti"), told apart only by the record's
`old_text` (the annulled words) and `sentences`; the registered driver writes both as the
engine's whole-unit ANNUL. It also drops the record's `scope` (opening words, closing words,
title), so a closing-words change searches the whole subtree. `typed` (A3 Phase 2.1) converts by
one explicit, total table, `CONVERSION`: (record operation, scope, old text present, sentences
present) -> (engine type, scope). An annulment with old text is ANNUL_TEXT; a record whose scope
cannot be determined from its own fields (a sentence repeal without words, a scope and sentences
together, a REPEAL with words) is refused: an UNKNOWN event, always uncertain, with the blocker
`conversion_refused`. The frozen library is not changed.

**Structural repeals and the completeness guard (A3 Phase 2.2, both off by default).**
- `--supplement S`: records of the structural repeal extraction (`tools/a3_structural.py
  records`, read from gazette text) are read after the run's records, as further records. The
  run's records file is never changed.
- `--guard`: the completeness guard. Every amending instruction of the corpus that acts on the
  Mt. (`tools/a3_structural.py`, `mt_instructions`: a list item or provision with an amending
  formula whose own words or lead-in cite the Mt. outside quoted payloads) must be covered by a
  record with an Mt. target (from the records or the supplement) whose carrier span overlaps it.
  An uncovered instruction is never left silently in force: it becomes an `UNKNOWN` event on the
  whole act (target `""`), always uncertain, with the blocker `completeness_unextracted` naming
  the instruction; its time is the run's own record of that item when it has one (the pipeline
  reads the time even when it refuses the target), else unresolved. Its scope is the act: with
  no extracted target nothing narrower is established. The census is written to the manifest.
  The guard needs no extraction: it works on the records alone (modes A and B as frozen).
  A record overlapping several instructions covers only those citing its target's label, and an
  instruction that a record covers but that a record with no Mt. target also overlaps is
  partial (`completeness_partial`, the same UNKNOWN on the act); see `completeness_guard`.
- `--guard-partial` (with `--guard`): a covering record whose inventory reports an obligation
  no record meets, or whose group is incomplete, makes its instruction partial too.

  tools/mt_reconstruct_auto.py --records R --index INDEX --mt-view VIEW --out EVENTS.jsonl --manifest M.json [--label L] [--types typed]
                               [--supplement S.jsonl] [--guard [--guard-partial]]
"""
import argparse
import hashlib
import json
import os
import re
import sys

MT = "TV/2012/1"
REASONS = {0: "no_witness", 1: "witness_record", 2: "witness_text", 3: "witness_place",
           4: "witness_instrument", 5: "witness_stale", 6: "own_not_unique", 7: "own_date",
           8: "targets_differ", 9: "target_ambiguous", 10: "target_unknown", 11: "witness_version",
           12: "witness_partition", 13: "witness_interval", 14: "id_designation_only",
           15: "target_unestablished", 16: "pre_target_commencement", 17: "pre_second_order",
           18: "pre_division", 19: "pre_time", 20: "pre_group", 21: "pre_source",
           22: "evidence_untrusted", 23: "pre_instruction", 24: "pre_payload_join",
           25: "pre_semantics", 26: "pre_inv_missing", 27: "pre_inv_surplus",
           28: "pre_inv_unresolved", 29: "pre_payload_repair"}
MONTHS = {"január": 1, "február": 2, "március": 3, "április": 4, "május": 5, "június": 6,
          "július": 7, "augusztus": 8, "szeptember": 9, "október": 10, "november": 11, "december": 12}


# The conversion table (typed mode): (record operation, scope, old text present, sentences
# present) -> engine type. The scope is the record's own `scope` (None, "opening", "closing",
# "title"); sentences become a sentence scope. Total by refusal: a key not here is refused.
CONVERSION = {}
for _sc in (None, "opening", "closing", "title"):
    for _se in (False, True):
        if _sc is not None and _se:
            continue  # a region and sentences together: the scope is not determined
        CONVERSION[("REPLACE_TEXT", _sc, True, _se)] = "REPLACE_TEXT"
        CONVERSION[("REPEAL_TEXT", _sc, True, _se)] = "REPEAL_TEXT"
        CONVERSION[("ANNUL", _sc, True, _se)] = "ANNUL_TEXT"
        CONVERSION[("PRE_COMMENCEMENT_CHANGE", _sc, True, _se)] = "REPLACE_TEXT"
CONVERSION.update({
    ("REPEAL", None, False, False): "REPEAL",
    ("ANNUL", None, False, False): "ANNUL",
    ("REENACT", None, False, False): "REENACT",
    ("INSERT", None, False, False): "INSERT",
    ("REPLACE_TITLE", None, False, False): "REPLACE_TITLE",
    ("PRE_COMMENCEMENT_CHANGE", None, False, False): "REENACT",
})
TEXT_TYPES = {"REPLACE_TEXT", "REPEAL_TEXT", "ANNUL_TEXT", "REPLACE_TITLE"}
TEXT_SOURCES = {"REPLACE_TEXT", "REPEAL_TEXT", "REPLACE_TITLE"}


def check_table():
    """The table never crosses levels: a text-level source (a text operation, or an operation
    with old words) gives a text-level type, a unit-level source a unit-level one."""
    for (op, sc, old, se), t in CONVERSION.items():
        text_src = op in TEXT_SOURCES or old
        if text_src != (t in TEXT_TYPES) or (t in TEXT_TYPES and t != "REPLACE_TITLE") != old:
            raise SystemExit(f"conversion table crosses levels: {(op, sc, old, se)} -> {t}")


def convert(r):
    """(engine type, scope list, conversion record) or (None, None, refusal evidence)."""
    key = (r["operation"], r.get("scope"), bool(r.get("old_text")), bool(r.get("sentences")))
    rec = {"source": key[0], "scope": key[1], "old_text": key[2], "sentences": r.get("sentences")}
    t = CONVERSION.get(key)
    if t is None:
        return None, None, rec
    if key[3]:
        scopes = [{"kind": "sentence", "n": n} for n in r["sentences"]]
    else:
        scopes = [{"kind": key[1] or "whole", "n": None}]
    return t, scopes, dict(rec, type=t)


def reasons(bits):
    return [REASONS.get(i, f"bit{i}") for i in range(32) if (bits or 0) >> i & 1]


def guard(path):
    p = os.path.realpath(path)
    if "/eval/a3/mt-ledger" in p or "/mt-ledger/" in p:
        sys.exit(f"refused: {path} is under the reference ledger; modes A and B never read it")
    return p


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def mt_targets(r):
    out = []
    for t in r.get("targets") or []:
        if isinstance(t, dict):
            a, b = t.get("from", ""), t.get("to", "")
            if a.startswith(MT + " "):
                out.append({"from": a[len(MT) + 1:], "to": b[len(MT) + 1:]})
        elif t.startswith(MT + " "):
            out.append(t[len(MT) + 1:])
    return out


def base_commencement(view):
    text = open(view, encoding="utf-8").read()
    m = re.findall(r"E törvény\s+(\d{4})\.\s*(\w+)\s+(\d{1,2})\.\s*napján\s+lép\s+hatályba\.", text)
    exc = re.search(r"E törvény\s*[–-]\s*[^.]{0,200}kivétel", text)
    if len(m) != 1 or exc:
        sys.exit("base commencement not established: the act's commencement clause is not a single unconditional date")
    y, mon, d = m[0]
    return f"{int(y):04d}-{MONTHS[mon]:02d}-{int(d):02d}", m[0]


def structural_module():
    """tools/a3_structural.py, loaded by path (the driver runs with python -I)."""
    import importlib.util
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "a3_structural.py")
    spec = importlib.util.spec_from_file_location("a3_structural", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m, p


def unit_label(t):
    """The label an instruction must cite for an Mt. target: the section ("§ 146 (2)" -> 146)
    or the container's own label ("alcim:24/A" -> 24/A, "fejezet:XVII" -> XVII)."""
    s = t["from"] if isinstance(t, dict) else t
    m = re.match(r"§ (\d+(?:/[A-Z])?)", s)
    if m:
        return m.group(1)
    m = re.match(r"[^\s:]+:(\S+)", s)
    return m.group(1) if m else None


def cites_label(text, labels):
    return any(lab and re.search(r"(?<![\w/])" + re.escape(lab) + r"\.", text) for lab in labels)


def completeness_guard(a, prom, recs, by_file, events):
    """The completeness guard (A3 Phase 2.2): every Mt. instruction of the corpus covered by a
    record with an Mt. target, or an UNKNOWN on the whole act. Appends the events; returns the
    census for the manifest.

    Coverage (A3 Phase 2.2, conservation):
    - a record whose carrier overlaps several instructions covers only those whose text cites
      its target's label (section, or container label); when none does, it covers none of them;
    - an instruction covered by a record but also overlapped by a record of the run with no Mt.
      target (refused, unresolved, or bound to another act) is partial: an operation of the
      instruction is unresolved. Unless a supplementary record re-extracts that record's item
      (`p22.time_from_record`), the instruction gets the UNKNOWN on the act, blocker
      `completeness_partial`;
    - with `--guard-partial`, a covering record whose own inventory reports an obligation no
      record meets (`inventory.missing`) or whose group is incomplete makes the instruction
      partial too (an operation was read but not extracted, and its unit is not known)."""
    st, path = structural_module()
    vdir = os.path.dirname(os.path.realpath(a.index))
    pat = re.compile(r"2012\.\s*évi\s+I\.\s*törvény")
    mt_by_file = {}
    resolved = set()  # records of the run whose item a supplementary record re-extracts
    for r, ts in recs:
        mt_by_file.setdefault(r["file"], []).append((r, ts))
        if r.get("acceptance") == "p22_structural" and (r.get("p22") or {}).get("time_from_record"):
            resolved.add(r["p22"]["time_from_record"])

    def span(r):
        return r.get("carrier_span") or r["ids"]["span"]

    def ov(x, y):
        return x[0] < y[1] and y[0] < x[1]

    rows = []
    for x in st.load_index(a.index):
        # only an act or a Constitutional Court decision changes an act; a decree cannot
        if x["key"] == MT or not x.get("file") or not (x["key"].startswith("TV/") or "/AB/" in x["key"]):
            continue
        p = os.path.join(vdir, x["file"])
        if not os.path.exists(p):
            continue
        if not pat.search(open(p, encoding="utf-8").read()):
            continue
        v = st.View(p)
        v.decision = x.get("kind") == "decision" or "/AB/" in x["key"]
        v.date = x["date"]
        inss = st.mt_instructions(v, MT, st.abbreviations(v))
        cover = [[] for _ in inss]
        for r, ts in mt_by_file.get(x["file"], []):
            hit = [k for k, ins in enumerate(inss) if ov(span(r), ins["span"])]
            if len(hit) > 1:
                labs = [unit_label(t) for t in ts]
                hit = [k for k in hit if cites_label(v.text[inss[k]["chars"][0]:inss[k]["chars"][1]], labs)]
            for k in hit:
                cover[k].append(r["ids"]["record"])
        loose = [r for r in by_file.get(x["file"], []) if not mt_targets(r)]
        flagged = {r["ids"]["record"]: r for r, ts in mt_by_file.get(x["file"], [])
                   if (r.get("inventory") or {}).get("missing") or r.get("group_incomplete")}
        for k, ins in enumerate(inss):
            b = ins["span"]
            cov = cover[k]
            row = {"instrument": x["key"], "file": x["file"], "provision": ins["provision"],
                   "item": ins["item"], "span": b, "text": ins["text"], "covered": cov}
            if "decision_class" in ins:
                row["decision_class"] = ins["decision_class"]
            partial = []
            if cov:
                for r in loose:
                    if ov(span(r), b) and r["ids"]["record"] not in resolved:
                        partial.append({"record": r["ids"]["record"], "why": "other_act" if r.get("targets") else "no_target",
                                        "level": r["qualification"]["level"], "refusal": r.get("refusal")})
                if a.guard_partial:
                    for rid in cov:
                        if rid in flagged:
                            partial.append({"record": rid, "why": "inventory_missing" if (flagged[rid].get("inventory") or {}).get("missing") else "group_incomplete",
                                            "inventory": flagged[rid].get("inventory")})
            if partial:
                row["partial"] = partial
            if not cov or partial:
                com, near = st.find_time(by_file.get(x["file"], []), b)
                eff = com.get("date") if com and com.get("kind") == "absolute" else None
                eid = f"guard:{x['key']}:{b[0]}"
                code = "completeness_partial" if cov else "completeness_unextracted"
                ev = {"instrument": x["key"], "file": x["file"], "span": b,
                      "provision": ins["provision"], "item": ins["item"],
                      "time_from_record": near["ids"]["record"] if near else None}
                if partial:
                    ev["partial"] = partial
                events.append({"id": eid, "instruction": eid, "op": "UNKNOWN", "pre_commencement": False,
                               "targets": [""], "scope": {"kind": "whole", "n": None}, "all_occurrences": False,
                               "old": None, "new": None, "effective": eff, "promulgated": prom.get(x["key"]),
                               "instrument": x["key"],
                               "position": [st.issue_pos(by_file.get(x["file"], []), b[0])[0], 0],
                               "certain": False,
                               "blockers": [{"code": code, "evidence": ev}],
                               "provenance": {"file": x["file"], "guard": "K", "text": ins["text"]}})
                row["event"] = eid
                row["effective"] = eff
            rows.append(row)
    return {"module": {"path": path, "sha256": sha(path)}, "instructions": len(rows),
            "uncovered": sum(1 for r in rows if not r["covered"]),
            "partial": sum(1 for r in rows if r.get("partial")), "census": rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--records", required=True)
    ap.add_argument("--index", required=True)
    ap.add_argument("--mt-view", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--label", default="auto")
    ap.add_argument("--types", choices=("registered", "typed"), default="registered",
                    help="operation types: as registered, or the typed conversion table (A3 Phase 2.1)")
    ap.add_argument("--commencement", choices=("whole", "sections"), default="whole",
                    help="the act's commencement: one COMMENCE of the whole act (registered), or per section "
                         "as the gazette's commencement clauses say (A3 Phase 2.2, tools/mt_commencement.py)")
    ap.add_argument("--supplement", help="further records: structural repeals read from gazette text (A3 Phase 2.2)")
    ap.add_argument("--guard", action="store_true",
                    help="the completeness guard: an uncovered Mt. instruction becomes an UNKNOWN on the act (A3 Phase 2.2)")
    ap.add_argument("--guard-partial", action="store_true",
                    help="with --guard: a covering record whose inventory reports a missing obligation, or whose "
                         "group is incomplete, makes its instruction partial (an UNKNOWN on the act)")
    a = ap.parse_args()
    if a.guard_partial and not a.guard:
        ap.error("--guard-partial needs --guard")
    check_table()
    for p in (a.records, a.index, a.mt_view, a.out, a.manifest) + ((a.supplement,) if a.supplement else ()):
        guard(p)
    prom = {}
    for line in open(a.index, encoding="utf-8"):
        x = json.loads(line)
        prom[x["key"]] = x["date"]
    base_date, clause = base_commencement(a.mt_view)
    events = [{"id": "base:commence", "instruction": "base", "op": "COMMENCE", "pre_commencement": False,
               "target": None, "scope": {"kind": "whole", "n": None}, "all_occurrences": False,
               "old": None, "new": None, "effective": base_date, "promulgated": prom[MT],
               "instrument": MT, "position": [0, 0], "certain": True, "blockers": [],
               "provenance": {"clause": "298. § (1)", "read": " ".join(clause)}}]
    recs, unc, touched = [], {}, {}
    by_file = {}  # every record of a file (any target), for the guard's times
    sources = [a.records] + ([a.supplement] if a.supplement else [])
    lines = (line for src in sources for line in open(src, encoding="utf-8"))
    for line in lines:
        r = json.loads(line)
        if a.guard and "ids" in r and r.get("file"):
            by_file.setdefault(r["file"], []).append(r)
        inst = r.get("instrument")
        if "uncovered_formula" in r:
            unc.setdefault(inst, []).append(r)
            continue
        if "ids" not in r or inst == MT:
            continue
        ts = mt_targets(r)
        if ts:
            recs.append((r, ts))
            touched.setdefault(inst, []).extend(ts)
    regime = None
    if a.commencement == "sections":
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import mt_commencement
        cands = [{"id": r["ids"]["record"], "instrument": r["instrument"],
                  "pre": r["operation"] == "PRE_COMMENCEMENT_CHANGE",
                  "targets": [t if isinstance(t, str) else t["from"] for t in ts],
                  "new": r.get("new_text"), "promulgated": prom.get(r["instrument"])}
                 for r, ts in recs
                 if any(re.match(r"^§ 298(\s|$)", t if isinstance(t, str) else t["from"]) for t in ts)]
        regime = mt_commencement.read(a.index, cands)
        events = mt_commencement.events(regime, prom[MT])
    for r, ts in recs:
        q = r["qualification"]
        op = r["operation"]
        pre = op == "PRE_COMMENCEMENT_CHANGE"
        conv, scopes = None, None
        if a.types == "typed":
            op, scopes, conv = convert(r)
        elif pre:
            op = "REPLACE_TEXT" if r.get("old_text") else "REENACT"
        c = r.get("commences") or {}
        eff = c.get("date")
        if c.get("kind") == "target_commencement":
            eff = base_date
        certain = q["level"] == "qualified_for_application"
        blockers = [] if certain else [{"code": "held:" + q["level"], "evidence": {
            "record": r["ids"]["record"], "reasons": reasons(q.get("reasons")), "all": reasons(q.get("all")),
            "refusal": r.get("refusal"), "verify": r.get("verify")}}]
        if eff is None and certain:
            blockers.append({"code": "time_unresolved", "evidence": {"record": r["ids"]["record"], "commences": c}})
        if a.types == "typed" and op is None:
            certain = False
            blockers.append({"code": "conversion_refused", "evidence": dict(conv, record=r["ids"]["record"])})
            op, scopes = "UNKNOWN", [{"kind": "whole", "n": None}]
        if scopes is None:
            scopes = [{"kind": "sentence", "n": n} if n else {"kind": "whole", "n": None}
                      for n in (r.get("sentences") or [None])]
        for k, sc in enumerate(scopes):
            n = sc["n"]
            events.append({
                "id": r["ids"]["record"] + (f":s{n}" if n else ""),
                "instruction": f'{r["file"]}#{r["instruction"]}',
                "op": op, "pre_commencement": pre,
                "targets": ts,
                "scope": sc,
                "all_occurrences": False,
                "old": r.get("old_text"), "new": r.get("new_text"),
                "context": {"opening": r.get("opening"), "closing": r.get("closing")}
                if (r.get("opening") or r.get("closing")) else None,
                "effective": eff, "promulgated": prom.get(r["instrument"]),
                "instrument": r["instrument"],
                "position": [r["issue_span"][0], r["ids"]["member"] * 16 + k],
                "certain": certain and eff is not None, "blockers": blockers,
                "provenance": {"record": r["ids"]["record"], "carrier": r.get("carrier"), "file": r["file"],
                               "issue_span": r.get("issue_span"), "level": q["level"],
                               "commences": c, "acceptance": r.get("acceptance"),
                               **({"conversion": conv} if conv is not None else {})}})
    region = {}
    for r, ts in recs:
        cs = r.get("issue_span") or [0, 0]
        lo, hi = region.get(r["instrument"], (cs[0], cs[1]))
        region[r["instrument"]] = (min(lo, cs[0]), max(hi, cs[1]))
    open_items = []
    for inst, us in sorted(unc.items()):
        if inst not in touched:
            continue
        tg = []
        for t in touched[inst]:
            if t not in tg:
                tg.append(t)
        lo, hi = region[inst]
        for u in us:
            pos = u["uncovered_formula"]["issue_pos"]
            if not lo <= pos <= hi:
                open_items.append({"instrument": inst, "file": u["file"], "issue_pos": pos,
                                   "mt_region": [lo, hi], "code": "uncovered_formula_outside_mt_region"})
                continue
            events.append({"id": f'uncovered:{inst}:{u["uncovered_formula"]["issue_pos"]}',
                           "instruction": f'uncovered:{inst}:{u["uncovered_formula"]["issue_pos"]}',
                           "op": "UNKNOWN", "pre_commencement": False, "targets": tg,
                           "scope": {"kind": "whole", "n": None}, "all_occurrences": False, "old": None,
                           "new": None, "effective": None, "promulgated": prom.get(inst), "instrument": inst,
                           "position": [u["uncovered_formula"]["issue_pos"], 0], "certain": False,
                           "blockers": [{"code": "uncovered_formula",
                                         "evidence": {"instrument": inst, "file": u["file"],
                                                      "issue_pos": u["uncovered_formula"]["issue_pos"]}}],
                           "provenance": {"file": u["file"]}})
    census = None
    if a.guard:
        census = completeness_guard(a, prom, recs, by_file, events)
    with open(a.out, "w", encoding="utf-8") as f:
        for e in events:
            f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
    man = {"version": "cik-a3-mt-auto/1", "label": a.label, "base_commencement": base_date,
           **({"types": "typed", "conversion": {"|".join(map(str, k)): v for k, v in CONVERSION.items()}}
              if a.types == "typed" else {}),
           "inputs": {k: {"path": os.path.realpath(p), "sha256": sha(p)}
                      for k, p in (("records", a.records), ("index", a.index), ("mt_view", a.mt_view))},
           "open_items": open_items,
           **({"commencement": {"mode": "sections", "status": regime["status"],
                                "regime": regime.get("regime"), "reason": regime.get("reason"),
                                "evidence": regime["evidence"]}} if regime else {}),
           **({"supplement": {"path": os.path.realpath(a.supplement), "sha256": sha(a.supplement)}}
              if a.supplement else {}),
           **({"guard": census} if census is not None else {}),
           "output": {"path": os.path.realpath(a.out), "sha256": sha(a.out), "events": len(events),
                      "certain": sum(e["certain"] for e in events),
                      "uncertain": sum(not e["certain"] for e in events)}}
    json.dump(man, open(a.manifest, "w"), indent=1)
    print(json.dumps(man["output"]))


if __name__ == "__main__":
    main()
