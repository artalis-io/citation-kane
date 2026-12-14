#!/usr/bin/env python3
"""A2b measurements, beside the frozen scorer (tools/amend_score.py, unchanged).

Usage: a2b_measure.py PREDICTIONS.jsonl --gold GOLD.jsonl [--packets FILE] [--json]
       a2b_measure.py --self-test

docs/design/a2b-acceptance.md defines the measures. Every measure counts the
parser's *accepted* output (support "supported") apart from its refusals.

Atomic edits. Every amending record is expanded to one atom per target unit
(a range of enumerable labels counts as its units, as in the scorer):
(operation, unit, old text, new text, time). The time is the A2 temporal
contract's: a date, "target_commencement", or "unresolved". A unit nested in
a chapter, part or subtitle that the same INSERT or REENACT record also
targets is implied by it and dropped (both conventions occur in the gold).
Atoms are matched exactly, as multisets, within a packet.

Per supported gold record that is not exact as a record (A2 contract):
- grouping: every atom of it is among the accepted atoms (content right,
  records grouped differently);
- incorrect: the record matched to it is accepted but wrong (with no target,
  for one), or an accepted atom has its unit but differs in a field;
- refused: the record matched to it, or every prediction with its units, is
  refused (an explicit refusal);
- omission: a unit of it occurs in no prediction at all.

Incorrect accepted records (the runner's one-to-one matching) by severity:
- critical: targets, operation, a temporal expression, or a spurious accepted
  record (no gold edit, or a gold edit the library cannot address);
- major: old or new text, after, sentence limits;
- minor: opening or closing words, within, source annex, stated result,
  support class only.

Selective risk = incorrect accepted / accepted; acceptance coverage =
accepted / supported gold; end-to-end coverage = exact accepted / supported
gold (and / all gold). Python standard library only.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import amend_score as sc  # noqa: E402

CRITICAL = {"targets", "operation", "commences", "executes"}
MAJOR = {"old_text", "new_text", "after", "sentences"}
CONTAINERS = (" fejezet:", " resz:", " alcim:")


def text(v):
    return re.sub(r"\s+", " ", v).strip() if isinstance(v, str) and v.strip() else None


def time_of(r, gold):
    if gold:
        k = sc.gold_time_kind(r)
        if k == "target_commencement":
            return "target_commencement"
        if k in ("conditional", "unresolved"):
            return "unresolved"
        return (r.get("commences") or {}).get("date")
    c = r.get("commences") or {}
    if c.get("kind") == "target_commencement":
        return "target_commencement"
    return c.get("date") or "unresolved"


def units(r):
    out = []
    for t in r.get("targets") or []:
        for u in sc.expand_range(t):
            out.append(json.dumps(u, ensure_ascii=False, sort_keys=True) if isinstance(u, dict) else u)
    if r.get("operation") in ("INSERT", "REENACT"):
        # a new chapter, part or subtitle and the units inside it: the units
        # (numbered across the act, not under the container's address) are
        # its content, implied by the container's own atom
        cont = [u for u in out if not u.startswith("{") and any(c in u for c in CONTAINERS)]
        if cont:
            insts = {c.split(" ")[0] for c in cont}
            out = [u for u in out if u in cont or
                   (json.loads(u)["from"] if u.startswith("{") else u).split(" ")[0] not in insts]
    return out


SCHEMA = 2  # schema 3 (A2b): an atom carries the structural scope


def atoms(r, gold):
    t = time_of(r, gold)
    sc_ = (r.get("scope") or "unit") if SCHEMA >= 3 else None
    return [(r.get("operation"), u, text(r.get("old_text")), text(r.get("new_text")), t, sc_) for u in units(r)]


def amending(r):
    return r.get("amending") is not False


def match(ge, pe):
    """The runner's greedy one-to-one matching (tools/reserve_eval.py)."""
    pairs, used, gi = [], set(), set()
    for s_, i, j in sorted(((sum(sc.agree(p, g).values()), i, j) for i, g in enumerate(ge)
                            for j, p in enumerate(pe)), reverse=True):
        if i in gi or j in used or s_ == 0:
            continue
        gi.add(i)
        used.add(j)
        pairs.append((i, j))
    return pairs, used


def measure(gold, pred, packets=None):
    G, P = collections.defaultdict(list), collections.defaultdict(list)
    for r in gold:
        G[sc.packet(r["id"])].append(r)
    for r in pred:
        P[sc.packet(r["id"])].append(r)
    keys = sorted(packets if packets is not None else G)
    rec = collections.Counter()
    sev = collections.Counter()
    sev_cases = collections.defaultdict(list)
    at = collections.Counter()
    nonexact = collections.Counter()
    nonexact_cases = collections.defaultdict(list)
    for k in keys:
        ge = [r for r in G.get(k, []) if amending(r)]
        pe = [r for r in P.get(k, []) if amending(r) and r.get("support") != "unrecognized"]
        acc = [r for r in pe if r.get("support") == "supported"]
        sup = [g for g in ge if g.get("support") == "supported"]
        rec["gold"] += len(ge)
        rec["supported_gold"] += len(sup)
        rec["accepted"] += len(acc)
        rec["refused"] += len(pe) - len(acc)
        ga_pk = collections.Counter(a for g in sup for a in atoms(g, True))
        # records, with the runner's matching
        pairs, used = match(ge, pe)
        exact_gold = set()
        for i, j in pairs:
            g, p = ge[i], pe[j]
            bad = {f for f, v in sc.agree_a2(p, g).items() if not v}
            if p.get("support") != "supported":
                continue
            if not bad and g.get("support") == "supported":
                rec["accepted_exact"] += 1
                exact_gold.add(i)
                continue
            if g.get("support") == "supported" and all(ga_pk[x] > 0 for x in atoms(p, False)):
                rec["accepted_grouping_only"] += 1  # its content is right: grouping, not an error
                continue
            if g.get("support") != "supported":
                bad = bad | {"support"}
            level = ("critical" if bad & CRITICAL or g.get("support") == "unsupported_target" else
                     "major" if bad & MAJOR else "minor")
            sev[level] += 1
            sev_cases[level].append({"gold": g["id"], "pred": p["id"], "fields": sorted(bad)})
        for j, p in enumerate(pe):
            if j not in used and p.get("support") == "supported":
                if atoms(p, False) and all(ga_pk[x] > 0 for x in atoms(p, False)):
                    rec["accepted_grouping_only"] += 1
                    continue
                sev["critical"] += 1
                sev_cases["critical"].append({"pred": p["id"], "fields": ["spurious"]})
        # atoms
        ga = collections.Counter(a for g in sup for a in atoms(g, True))
        ga_all = collections.Counter(a for g in ge for a in atoms(g, True))
        pa = collections.Counter(a for p in acc for a in atoms(p, False))
        pr_units = {a[1] for p in pe if p.get("support") != "supported" for a in atoms(p, False)}
        pa_units = {a[1] for a in pa}
        at["supported_gold"] += sum(ga.values())
        at["gold"] += sum(ga_all.values())
        at["accepted"] += sum(pa.values())
        at["accepted_exact"] += sum((pa & ga).values())
        at["accepted_exact_any_gold"] += sum((pa & ga_all).values())
        # per supported gold record not exact: why
        for i, g in enumerate(ge):
            if g.get("support") != "supported" or i in exact_gold:
                continue
            ga1 = atoms(g, True)
            m = next((pe[j] for i2, j in pairs if i2 == i), None)
            if ga1 and all(pa[a] > 0 for a in ga1):
                why = "grouping"
            elif m is not None:  # its own record, wrong or refused
                why = "incorrect" if m.get("support") == "supported" else "refused"
            elif any(a[1] in pa_units for a in ga1):
                why = "incorrect"
            elif any(a[1] in pr_units for a in ga1):
                why = "refused"
            else:
                why = "omission"
            nonexact[why] += 1
            nonexact_cases[why].append(g["id"])
    def ratio(a, b):
        return round(a / b, 4) if b else None
    wrong = sum(sev.values())
    return {
        "records": {
            **rec,
            "incorrect_accepted": wrong,
            "selective_risk": ratio(wrong, rec["accepted"]),
            "acceptance_coverage": ratio(rec["accepted"], rec["supported_gold"]),
            "end_to_end_coverage_supported": ratio(rec["accepted_exact"], rec["supported_gold"]),
            "end_to_end_coverage_all": ratio(rec["accepted_exact"], rec["gold"]),
        },
        "incorrect_accepted_by_severity": dict(sev),
        "incorrect_accepted_cases": dict(sev_cases),
        "atoms": {
            **at,
            "precision": ratio(at["accepted_exact_any_gold"], at["accepted"]),
            "recall_supported": ratio(at["accepted_exact"], at["supported_gold"]),
            "selective_risk": ratio(at["accepted"] - at["accepted_exact_any_gold"], at["accepted"]),
        },
        "supported_not_exact": dict(nonexact),
        "supported_not_exact_cases": dict(nonexact_cases),
    }


def self_test():
    g = [{"id": "x-001-a", "operation": "REPEAL", "targets": ["A § 1", "A § 2"], "commences": {"date": "2020-01-01"},
          "support": "supported"},
         {"id": "x-002-a", "operation": "INSERT", "targets": ["A fejezet:I/A", {"from": "A § 3/A", "to": "A § 3/B"}],
          "new_text": "I/A. FEJEZET x", "commences": {"date": "2020-01-01"}, "support": "supported"},
         {"id": "x-003", "amending": False}]
    p = [{"id": "x-001-p1", "operation": "REPEAL", "targets": ["A § 1"], "commences": {"date": "2020-01-01"},
          "support": "supported"},
         {"id": "x-001-p2", "operation": "REPEAL", "targets": ["A § 2"], "commences": {"date": "2020-01-01"},
          "support": "supported"},
         {"id": "x-002-p1", "operation": "INSERT", "targets": ["A fejezet:I/A"], "new_text": "I/A. FEJEZET x",
          "commences": {"date": "2020-01-01"}, "support": "supported"},
         {"id": "x-003-p1", "operation": "REPEAL", "targets": [], "commences": {"date": "2020-01-01"},
          "support": "refused"}]
    m = measure(g, p)
    assert m["atoms"]["supported_gold"] == 3, m          # A § 1, A § 2, the chapter (the range implied)
    assert m["atoms"]["accepted_exact"] == 3, m
    # x-001-a split per unit, x-002-a without its implied range: grouping only
    assert m["supported_not_exact"] == {"grouping": 2}, m
    assert m["incorrect_accepted_by_severity"] == {}, m  # x-001 split per unit: content right
    assert m["records"]["accepted_grouping_only"] == 3, m
    assert m["records"]["refused"] == 1, m
    # a wrong date accepted is critical; the same refused is not counted
    p2 = [dict(p[0], commences={"date": "2021-01-01"}), dict(p[1], commences={"date": "2021-01-01"},
                                                                support="unresolved_temporal")]
    m2 = measure(g[:1], p2)
    assert m2["incorrect_accepted_by_severity"] == {"critical": 1}, m2
    assert m2["supported_not_exact"] == {"incorrect": 1}, m2
    # schema 3: the scope is part of an atom
    global SCHEMA
    SCHEMA = 3
    g3 = [dict(g[0], scope="opening")]
    m3 = measure(g3, p[:2])
    assert m3["atoms"]["accepted_exact"] == 0, m3
    m3b = measure(g3, [dict(x, scope="opening") for x in p[:2]])
    assert m3b["atoms"]["accepted_exact"] == 2, m3b
    SCHEMA = 2
    assert measure(g3, p[:2])["atoms"]["accepted_exact"] == 2
    print("a2b_measure: self-test passed")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("predictions", nargs="?")
    ap.add_argument("--gold")
    ap.add_argument("--packets", help="a JSON list of packet ids to measure (default: every gold packet)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--require-no-incorrect", action="store_true",
                    help="fail if any incorrect result is accepted (the regression gate)")
    ap.add_argument("--schema", type=int, default=2, choices=(2, 3),
                    help="3: compare the structural scope (docs/gold-amendments.md)")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    global SCHEMA
    SCHEMA = a.schema
    if a.self_test:
        self_test()
        return
    gold = [json.loads(l) for l in open(a.gold, encoding="utf-8")]
    pred = [json.loads(l) for l in open(a.predictions, encoding="utf-8")]
    packets = json.load(open(a.packets, encoding="utf-8")) if a.packets else None
    m = measure(gold, pred, packets)
    if a.json:
        print(json.dumps(m, ensure_ascii=False, indent=1))
    else:
        for k in ("records", "incorrect_accepted_by_severity", "atoms", "supported_not_exact",
                  "supported_not_exact_cases", "incorrect_accepted_cases"):
            print(f"{k}: {json.dumps(m[k], ensure_ascii=False)}")
    if a.require_no_incorrect and m["records"]["incorrect_accepted"]:
        sys.exit(f"a2b_measure: {m['records']['incorrect_accepted']} incorrect results accepted")


if __name__ == "__main__":
    main()
