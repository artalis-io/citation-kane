#!/usr/bin/env python3
"""Scores the A2c comprehensive qualification audit as pre-registered
(docs/validation/a2c-qualification-audit-design-2026-12-15.md).

Usage: qualification_audit_score.py AUDIT_DIR [--cases]
       qualification_audit_score.py --self-test

Each record (for the collateral stratum: its step-3 version) is matched to the auditor
edit that fits it best, and scored field by field: carrier, instrument (the target's key),
target (with scope, `scope_class`: an auditor scope finer than the unit is right only when
the record holds the same scope: opening or closing words or the title in the record's
`scope`, a sentence in its `sentences`, or words for a text-part operation on the unit;
rows, cells, parts and any scope not classified stay target errors; corrected 2026-12-18,
the first version never read the record's scope),
operation, old text, new text (first and last words), commencement. Complete record: every
field right. Per stratum: field and complete-record proportions with Wilson 95% intervals;
for the estimate also a cluster bootstrap by instrument and the instrument-level count;
reconstruction-critical: application-qualified records with any wrong field. Groups:
whether the group's records are exactly the auditor's edits for the instruction.
Collateral: a refused record whose step-3 version is right in every field. Notation is
normalised (annexes, issuer case and accents, whitespace, quotation marks); nothing else.
Python standard library only.
"""
import collections
import glob
import json
import math
import random
import re
import sys
from pathlib import Path

FOLD = str.maketrans({"ü": "U", "Ü": "U", "ö": "O", "Ö": "O", "ő": "O", "ű": "U", "é": "E", "á": "A", "í": "I",
                      "ó": "O", "ú": "U"})


def wilson(k, n, z=1.96):
    if n == 0:
        return None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(max(0.0, c - h), 4), round(min(1.0, c + h), 4)]


def addr(s):
    s = re.sub(r"\s+", " ", (s or "").strip())
    s = re.sub(r"(\d+)\. (?:számú )?melléklet", r"melleklet:\1", s)
    s = re.sub(r"(\d+(?:/[A-Z])?)\. alcím", r"alcim:\1", s)
    head, sp, rest = s.partition(" ")
    return head.translate(FOLD).upper() + sp + rest


def norm(s):
    s = (s or "")
    for q in "„”“\"»«":
        s = s.replace(q, "")
    return re.sub(r"\s+", " ", s).strip()


def words(s):
    return norm(s).split(" ") if norm(s) else []


def tstr(t):
    return t if isinstance(t, str) else (t.get("from") or "")


# The auditors' free-text scopes, classified conservatively (both audits' answers were read,
# 2026-12-18). The Hungarian words are the source's: "nyitó/bevezető szövegrész" and the
# auditors' "felvezető szöveg" (opening words), "záró szövegrész" (closing words).
SCOPE_OPENING = re.compile(r"^(?:opening (?:words|text)|(?:nyitó|bevezető) szövegrész|felvezető szöveg)"
                           r"(?: \((?:(?:nyitó|bevezető) szövegrész|felvezető szöveg)\))?$")
SCOPE_CLOSING = re.compile(r"^(?:closing (?:words|text)|záró szövegrész)(?: \(záró szövegrész\))?$")
SCOPE_TITLE = re.compile(r"^(?:title|cím)$")
SCOPE_SENTENCE = re.compile(r"^sentences? (\d+(?:(?:, | and )\d+)*)$")
SCOPE_WORDS = re.compile(r"^(?:words|szövegrész)$")
SCOPE_FINER = re.compile(r"\b(?:rows?|columns?|cells?|parts?|header|sora?|oszlop|cell[aá]|rész)\b")
TEXT_OPS = ("REPLACE_TEXT", "REPEAL_TEXT")


def scope_class(s):
    """('whole',) for no scope or a whole unit; ('opening',), ('closing',), ('title',),
    ('sentence', [n, ...]), ('words',); ('finer',) for what no record can hold (rows, columns,
    cells, parts); ('unclassified',) for everything else."""
    s = re.sub(r"\s+", " ", (s or "").strip()).lower()
    if not s or "unit" in s or "whole" in s:
        return ("whole",)
    if SCOPE_OPENING.match(s):
        return ("opening",)
    if SCOPE_CLOSING.match(s):
        return ("closing",)
    if SCOPE_TITLE.match(s):
        return ("title",)
    m = SCOPE_SENTENCE.match(s)
    if m:
        return ("sentence", sorted(int(n) for n in re.findall(r"\d+", m.group(1))))
    if SCOPE_WORDS.match(s):
        return ("words",)
    if SCOPE_FINER.search(s):
        return ("finer",)
    return ("unclassified",)


def scope_ok(rec, ed):
    """whether the record holds the auditor's scope (the address is judged separately)"""
    cls = scope_class(ed.get("scope"))
    rs = rec.get("scope") or "unit"
    sent = sorted(int(n) for n in rec.get("sentences") or [])
    if cls[0] == "whole":
        return True
    if cls[0] in ("opening", "closing", "title"):
        return rs == cls[0] and not sent
    if cls[0] == "sentence":
        return rs == "unit" and sent == cls[1]
    if cls[0] == "words":  # the words are the operation's own scope
        return rec.get("operation") in TEXT_OPS and rs == "unit" and not sent
    return False


def score(rec, ed, carrier):
    f = {}
    tg = [addr(tstr(t)) for t in rec.get("targets") or []]
    at = addr(ed.get("target"))
    f["carrier"] = addr(carrier) == addr(rec.get("carrier"))
    f["instrument"] = bool(tg) and at.split(" ")[0] == tg[0].split(" ")[0]
    rng = [t for t in rec.get("targets") or [] if not isinstance(t, str)]
    f["target"] = at in tg or any(addr(r.get("from")) == at or addr(r.get("to")) == at for r in rng)
    f["target"] = f["target"] and scope_ok(rec, ed)
    op = ed.get("operation")
    if op == "REPLACE" or (op == "REPLACE_TEXT" and not (ed.get("old_text") or "").strip()):
        op = "REENACT"  # amendment 1: a whole-unit replacement, before operations were defined
    f["operation"] = rec.get("operation") == op
    if rec.get("operation") in ("REPLACE_TEXT", "REPEAL_TEXT"):
        f["old_text"] = norm(rec.get("old_text")) == norm(ed.get("old_text"))
    else:
        f["old_text"] = True
    if rec.get("operation") in ("REPLACE_TEXT", "REENACT", "INSERT", "PRE_COMMENCEMENT_CHANGE"):
        nw, h, t = words(rec.get("new_text")), words(ed.get("new_text_head")), words(ed.get("new_text_tail"))
        f["new_text"] = bool(nw) and bool(h) and nw[:len(h)] == h and (not t or nw[-len(t):] == t)
    else:
        f["new_text"] = True
    c = rec.get("commences") or {}
    a = (ed.get("commences") or "").strip()
    if a == "target_commencement":
        f["commences"] = c.get("kind") in ("target_commencement",)
    else:
        f["commences"] = bool(c.get("date")) and c.get("date") == a[:10]
    return f


def _case(rec_scope, sentences, operation, scope, target="A § 1 (1)", old="x"):
    rec = {"carrier": "B § 1", "targets": ["A § 1 (1)"], "operation": operation, "scope": rec_scope,
           "sentences": sentences, "old_text": old, "new_text": "y", "commences": {"date": "2020-01-01"}}
    ed = {"operation": operation, "target": target, "scope": scope, "old_text": old, "new_text_head": "y",
          "new_text_tail": "y", "commences": "2020-01-01"}
    return rec, ed


# (name, record scope, record sentences, operation, auditor scope, auditor target, target right?)
SELF_CASES = [
    ("opening words", "opening", None, "REPLACE_TEXT", "opening words (nyitó szövegrész)", None, True),
    ("opening words, felvezető", "opening", None, "REPLACE_TEXT", "opening words (felvezető szöveg)", None, True),
    ("opening words, reenactment", "opening", None, "REENACT", "opening words", None, True),
    ("closing words", "closing", None, "REPEAL_TEXT", "closing text (záró szövegrész)", None, True),
    ("closing words, replacement", "closing", None, "REPLACE_TEXT", "closing words (záró szövegrész)", None, True),
    ("title", "title", None, "REPLACE_TEXT", "title", None, True),
    ("sentence", None, [2], "REPEAL_TEXT", "sentence 2", None, True),
    ("sentences", None, [1, 3], "REPEAL_TEXT", "sentences 1 and 3", None, True),
    ("text part, replacement", None, None, "REPLACE_TEXT", "words", None, True),
    ("text part, deletion", None, None, "REPEAL_TEXT", "words", None, True),
    ("whole unit", None, None, "REPLACE_TEXT", "whole decree", None, True),
    ("no scope", None, None, "REPLACE_TEXT", None, None, True),
    ("opening, record whole unit", None, None, "REPLACE_TEXT", "opening words (nyitó szövegrész)", None, False),
    ("closing, record whole unit", None, None, "REPEAL_TEXT", "closing text (záró szövegrész)", None, False),
    ("closing, record opening", "opening", None, "REPLACE_TEXT", "closing words (záró szövegrész)", None, False),
    ("opening, record closing", "closing", None, "REPLACE_TEXT", "opening words (nyitó szövegrész)", None, False),
    ("title, record whole unit", None, None, "REPLACE_TEXT", "title", None, False),
    ("title, record opening", "opening", None, "REPLACE_TEXT", "title", None, False),
    ("opening, record title", "title", None, "REPLACE_TEXT", "opening words", None, False),
    ("sentence, record another", None, [1], "REPEAL_TEXT", "sentence 2", None, False),
    ("sentence, record whole unit", None, None, "REPEAL_TEXT", "sentence 2", None, False),
    ("whole unit, record a sentence", None, [2], "REPLACE_TEXT", "words", None, False),
    ("opening, record opening and a sentence", "opening", [1], "REPLACE_TEXT", "opening words", None, False),
    ("text part, whole-unit operation", None, None, "REENACT", "words", None, False),
    ("text part, record opening", "opening", None, "REPLACE_TEXT", "words", None, False),
    ("row", None, None, "REPLACE_TEXT", "row 4 of the table", None, False),
    ("table cell", None, None, "REPLACE_TEXT", "table cell B:29", None, False),
    ("part", None, None, "REPEAL", "part marked „13412”", None, False),
    ("unclassified", None, None, "REPLACE_TEXT", "every occurrence", None, False),
    ("unclassified sentence", None, [1], "REPEAL_TEXT", "sentence", None, False),
    ("opening, other unit", "opening", None, "REPLACE_TEXT", "opening words", "A § 2 (1)", False),
]

# Each mutant of the correction (old text, new text in this file) must fail a case.
SELF_MUTANTS = [
    ("the original rule: any finer auditor scope is a target error",
     "    if cls[0] in (\"opening\", \"closing\", \"title\"):\n        return rs == cls[0] and not sent",
     "    if cls[0] in (\"opening\", \"closing\", \"title\"):\n        return False"),
    ("the record's scope ignored", "return rs == cls[0] and not sent", "return not sent"),
    ("closing read as opening", "        return (\"closing\",)", "        return (\"opening\",)"),
    ("opening read as closing", "        return (\"opening\",)", "        return (\"closing\",)"),
    ("the title ignored", "        return (\"title\",)", "        return (\"whole\",)"),
    ("sentences ignored", "return rs == \"unit\" and sent == cls[1]", "return rs == \"unit\""),
    ("a sentence-level record taken for its unit",
     "        return rec.get(\"operation\") in TEXT_OPS and rs == \"unit\" and not sent",
     "        return rec.get(\"operation\") in TEXT_OPS and rs == \"unit\""),
    ("text-part words a target error", "    if cls[0] == \"words\":", "    if cls[0] == \"never\":"),
    ("text-part operation not checked", "return rec.get(\"operation\") in TEXT_OPS and rs", "return rs"),
    ("rows held by the unit", "        return (\"finer\",)", "        return (\"whole\",)"),
    ("unclassified scopes right", "    return (\"unclassified\",)", "    return (\"whole\",)"),
    ("the address ignored", "f[\"target\"] = f[\"target\"] and scope_ok(rec, ed)", "f[\"target\"] = scope_ok(rec, ed)"),
]


def _run_cases(ns):
    failed = []
    for name, rsc, sent, op, sc, tgt, want in SELF_CASES:
        rec, ed = _case(rsc, sent, op, sc, tgt or "A § 1 (1)")
        f = ns["score"](rec, ed, "B § 1")
        if f["target"] != want or not all(v for k, v in f.items() if k != "target"):
            failed.append(name)
    return failed


def self_test():
    failed = _run_cases(globals())
    for name in failed:
        print(f"qualification_audit_score self-test: case failed: {name}")
    src = Path(__file__).read_text(encoding="utf-8")
    body = src[:src.index("\n# (name, record scope")]  # the scorer, without the test tables
    survived = 0
    for name, old, new in SELF_MUTANTS:
        if body.count(old) != 1:
            print(f"qualification_audit_score self-test: mutant not applicable: {name}")
            survived += 1
            continue
        ns = {"__name__": "mutant"}
        exec(compile(body.replace(old, new), "mutant", "exec"), ns)
        if not _run_cases(ns):
            print(f"qualification_audit_score self-test: mutant survived: {name}")
            survived += 1
    print(f"qualification_audit_score self-test: {len(SELF_CASES) - len(failed)}/{len(SELF_CASES)} cases, "
          f"{len(SELF_MUTANTS) - survived}/{len(SELF_MUTANTS)} mutants caught")
    return not failed and not survived


def main():
    if "--self-test" in sys.argv:
        sys.exit(0 if self_test() else 1)
    d = Path(sys.argv[1])
    man = json.load(open(d / "manifest.json", encoding="utf-8"))
    ans = {}
    for f in sorted(glob.glob(str(d / "answers-*.json"))):
        for x in json.load(open(f, encoding="utf-8")):
            ans[x["case"]] = x
    tally = collections.defaultdict(collections.Counter)
    est, crit, rows = [], [], []
    groups = collections.defaultdict(list)
    for s in man["sample"]:
        if s["case"] not in ans:
            continue
        a = ans[s["case"]]
        coll = "collateral" in s["strata"]
        rec = s["step3_record"] if coll else s["record"]
        best, bn = None, -1
        for ed in a.get("edits") or []:
            f = score(rec, ed, a.get("carrier"))
            n = sum(f.values()) + (2 if f["target"] and f["operation"] else 0)
            if n > bn:
                best, bn = f, n
        if best is None:
            best = {k: False for k in ("carrier", "instrument", "target", "operation", "old_text", "new_text", "commences")}
        complete = all(best.values())
        lvl = (s["record"].get("qualification") or {}).get("level")
        for st in s["strata"]:
            t = tally[st]
            t["n"] += 1
            for k, v in best.items():
                t[k] += v
            t["complete"] += complete
            if coll:
                t["collateral" if complete else "prevented"] += 1
        if "estimate" in s["strata"]:
            est.append((s["record"]["instrument"], complete))
        if lvl == "qualified_for_application" and not complete and not coll:
            crit.append({"case": s["case"], "strata": s["strata"], "carrier": rec.get("carrier"),
                         "wrong": [k for k, v in best.items() if not v]})
        if "groups" in s["strata"]:
            groups[(s["record"]["file"], s["record"]["ids"]["group"])].append((s["case"], complete, a))
        rows.append({"case": s["case"], "strata": s["strata"], "complete": complete,
                     "wrong": [k for k, v in best.items() if not v], "level": lvl})
    rep = {}
    for st, t in sorted(tally.items()):
        n = t["n"]
        rep[st] = {"n": n, **{k: f"{t[k]}/{n}" for k in ("carrier", "instrument", "target", "operation",
                                                          "old_text", "new_text", "commences", "complete")},
                   "complete_95": wilson(t["complete"], n)}
        if st == "collateral":
            rep[st]["collateral_refusals"] = t["collateral"]
            rep[st]["prevented_errors"] = t["prevented"]
    if est:
        by = collections.defaultdict(list)
        for inst, ok in est:
            by[inst].append(ok)
        insts = list(by)
        rnd = random.Random(1)
        boots = []
        for _ in range(2000):
            pick = [by[rnd.choice(insts)] for _ in insts]
            flat = [o for g in pick for o in g]
            boots.append(sum(flat) / len(flat))
        boots.sort()
        rep["estimate_cluster_bootstrap_95"] = [round(boots[49], 4), round(boots[1949], 4)]
        rep["estimate_instruments"] = len(insts)
        rep["estimate_instruments_with_error"] = sum(1 for v in by.values() if not all(v))
    rep["reconstruction_critical"] = len(crit)
    rep["groups_exact"] = sum(1 for v in groups.values() if all(c for _, c, _ in v))
    rep["groups_audited"] = len(groups)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    if "--cases" in sys.argv:
        for c in crit:
            print(json.dumps(c, ensure_ascii=False))


if __name__ == "__main__":
    main()
