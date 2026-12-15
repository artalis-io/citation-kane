#!/usr/bin/env python3
"""Scores the A2c comprehensive qualification audit as pre-registered
(docs/validation/a2c-qualification-audit-design-2026-12-15.md).

Usage: qualification_audit_score.py AUDIT_DIR [--cases]

Each record (for the collateral stratum: its step-3 version) is matched to the auditor
edit that fits it best, and scored field by field: carrier, instrument (the target's key),
target (with scope: an auditor scope finer than the record's target is a target error),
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


def score(rec, ed, carrier):
    f = {}
    tg = [addr(tstr(t)) for t in rec.get("targets") or []]
    at = addr(ed.get("target"))
    f["carrier"] = addr(carrier) == addr(rec.get("carrier"))
    f["instrument"] = bool(tg) and at.split(" ")[0] == tg[0].split(" ")[0]
    rng = [t for t in rec.get("targets") or [] if not isinstance(t, str)]
    f["target"] = at in tg or any(addr(r.get("from")) == at or addr(r.get("to")) == at for r in rng)
    if (ed.get("scope") or "").strip() and not any(w in (ed.get("scope") or "").lower() for w in ("unit", "whole")):
        f["target"] = False  # the source acts on less than the record's unit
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


def main():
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
