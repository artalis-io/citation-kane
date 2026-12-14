#!/usr/bin/env python3
"""Score amendment-parser output against the amending-provision gold set (A2).

Usage: amend_score.py PREDICTIONS.jsonl [--gold test/gold/amendments.jsonl] [--json]

PREDICTIONS has the gold format (docs/gold-amendments.md): one record per
atomic edit, or a negative (`"amending": false`) per section read, with
`support` set (`unrecognized` where the parser saw nothing it could parse
in a section the gold says amends).

Records are grouped by **packet**: the gold id's packet (`mt-0042`,
`gen-rank-017`), which predictions must carry as the prefix of their own
ids. Within a packet, predicted and gold edits are matched one to one,
greedily by the number of agreeing fields. Reported per slice (`mt`,
`gen`, and any other id prefix), never pooled across slices:

- **classification** (general slice: does a section amend?): precision,
  recall over sections;
- **edits found**: recall (gold edits matched) and precision (predicted
  edits matched), with unsupported, unresolved and ambiguous gold edits
  counted as positives: an edit the parser leaves `unrecognized` or misses
  is a miss, never a negative;
- per field, over matched edits: operation, targets, old text, new text,
  opening, closing, `after`, commencement, execution, `within`,
  `sentences`, `stated_result`, `source_annex`, the `support` class, and
  the grouping of atomic edits by `source_operation_id`;
- **complete-record exact match**: every field above equal;
- **coverage of unsupported, unresolved and ambiguous gold edits**: how
  many the parser recognised, and how many it marked with the right
  `support` class.

Text fields are compared exactly after collapsing whitespace runs to one
space; no other normalisation. Targets are compared as sets, a range of
enumerable labels ("(6a)"–"(6b)", "a)"–"c)", "§ 15/C"–"§ 15/W") counting as
the list of its units: lossless shorthand. Python standard library only.
"""
import argparse
import collections
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("operation", "targets", "old_text", "new_text", "opening", "closing", "after", "commences", "executes",
          "within", "sentences", "stated_result", "source_annex", "support")


def packet(rid):
    m = re.match(r"(mt-\d{4}|gen-rank-\d{3}|[a-z]+-[\w-]*?\d+)", rid)
    return m.group(1) if m else rid


def slice_of(rid):
    return rid.split("-")[0]


LABEL = re.compile(r"^(.*?)(\((\d+)([a-z]?)\)|(\d+)\.|([a-z])\)|§ (\d+)/([A-Z]))$")


def expand_range(t):
    """A range of enumerable labels as the list of its units (lossless: the
    reviewer's rule, a range is shorthand); otherwise the range itself."""
    if not isinstance(t, dict):
        return [t]
    a, b = LABEL.match(t.get("from", "")), LABEL.match(t.get("to", ""))
    if not a or not b or a.group(1) != b.group(1):
        return [t]
    pre = a.group(1)
    if a.group(3) and b.group(3):
        if a.group(3) == b.group(3) and a.group(4) and b.group(4):  # (6a)–(6b)
            return [f"{pre}({a.group(3)}{chr(c)})" for c in range(ord(a.group(4)), ord(b.group(4)) + 1)]
        if not a.group(4) and not b.group(4):
            return [f"{pre}({n})" for n in range(int(a.group(3)), int(b.group(3)) + 1)]
    if a.group(5) and b.group(5):
        return [f"{pre}{n}." for n in range(int(a.group(5)), int(b.group(5)) + 1)]
    if a.group(6) and b.group(6):
        return [f"{pre}{chr(c)})" for c in range(ord(a.group(6)), ord(b.group(6)) + 1)]
    if a.group(7) and b.group(7) and a.group(7) == b.group(7):  # § 15/C–§ 15/W
        return [f"{pre}§ {a.group(7)}/{chr(c)}" for c in range(ord(a.group(8)), ord(b.group(8)) + 1)]
    return [t]


def norm(f, v):
    if v is None or v == "" or v == []:
        return None
    if f in ("commences", "executes"):
        return v.get("date") or ("unresolved" if "unresolved" in v else None)
    if f == "targets":
        return tuple(sorted(json.dumps(x, ensure_ascii=False, sort_keys=True) for t in v for x in expand_range(t)))
    if isinstance(v, str):
        return re.sub(r"\s+", " ", v).strip()
    return json.dumps(v, ensure_ascii=False, sort_keys=True)


def gold_time_kind(g):
    """What the gold's time is, as a kind: A2 extracts the expression; a
    later stage resolves a target's or a condition's time."""
    if g.get("operation") == "PRE_COMMENCEMENT_CHANGE":
        return "target_commencement"
    c = g.get("commences") or {}
    if "unresolved" in c:
        return "conditional" if "conditional" in c["unresolved"] else "unresolved"
    return "dated"


def temporal_ok(p, g):
    """A2's temporal contract: the expression right. A dated time must give
    the same date (by an absolute, relative or statutory expression); a
    target's or a condition's time must be recognised as such."""
    k = gold_time_kind(g)
    pc = p.get("commences") or {}
    if k == "target_commencement":
        return pc.get("kind") == "target_commencement"
    if k == "conditional":
        return pc.get("kind") == "conditional"
    if k == "unresolved":
        return "unresolved" in pc
    return pc.get("date") is not None and pc.get("date") == (g.get("commences") or {}).get("date")


def agree(p, g):
    return {f: norm(f, p.get(f)) == norm(f, g.get(f)) for f in FIELDS}


def agree_a2(p, g):
    """agree(), with the dates replaced by the A2 temporal contract."""
    a = agree(p, g)
    t = temporal_ok(p, g)
    a["commences"] = t
    a["executes"] = t
    return a


def groups(recs):
    """Partition of a packet's edits by source_operation_id, as sets of target keys."""
    by = collections.defaultdict(set)
    for r in recs:
        by[r.get("source_operation_id") or r["id"]].add(norm("targets", r.get("targets")))
    return {frozenset(v) for v in by.values()}


def score(gold, pred):
    G, P = collections.defaultdict(list), collections.defaultdict(list)
    for r in gold:
        G[packet(r["id"])].append(r)
    for r in pred:
        P[packet(r["id"])].append(r)
    report = {}
    for sl in sorted({slice_of(k) for k in G}):
        keys = [k for k in G if slice_of(k) == sl]
        s = collections.Counter()
        field_ok = collections.Counter()
        tk = collections.Counter()
        cov = collections.Counter()
        for k in keys:
            ge = [r for r in G[k] if r.get("amending") is not False]
            pe = [r for r in P.get(k, []) if r.get("amending") is not False and r.get("support") != "unrecognized"]
            g_amend, p_amend = bool(ge), bool(pe)
            s["sections"] += 1
            s["tp_sec"] += g_amend and p_amend
            s["fp_sec"] += (not g_amend) and p_amend
            s["fn_sec"] += g_amend and not p_amend
            s["gold_edits"] += len(ge)
            s["sup_gold"] += sum(1 for g in ge if g.get("support") == "supported")
            s["pred_edits"] += len(pe)
            # greedy one-to-one matching by agreeing fields
            pairs, used = [], set()
            cand = sorted(((sum(agree(p, g).values()), i, j) for i, g in enumerate(ge) for j, p in enumerate(pe)),
                          reverse=True)
            gi_used = set()
            for score, i, j in cand:
                if i in gi_used or j in used or score == 0:
                    continue
                gi_used.add(i)
                used.add(j)
                pairs.append((ge[i], pe[j]))
            s["matched"] += len(pairs)
            for g, p in pairs:
                ag = agree(p, g)
                for f, ok in ag.items():
                    field_ok[f] += ok
                s["exact_record"] += all(ag.values())
                a2 = agree_a2(p, g)
                field_ok["temporal_expression"] += a2["commences"]
                s["exact_record_a2"] += all(a2.values())
                if g.get("support") == "supported":
                    s["sup_matched"] += 1
                    s["sup_exact_a2"] += all(a2.values())
                    s["sup_targets"] += a2["targets"]
                k = gold_time_kind(g)
                tk[k + " matched"] += 1
                tk[k + " expression right"] += a2["commences"]
                if k == "target_commencement":
                    others = [f for f, ok in a2.items() if not ok]
                    tk["target_commencement exact under A2"] += not others
                    for f in others:
                        tk["target_commencement also failing: " + f] += 1
            if ge and pe:
                s["grouping_packets"] += 1
                s["grouping_ok"] += groups(ge) == groups(pe)
            for i, g in enumerate(ge):
                if g.get("support") in ("unsupported_target", "unresolved_temporal", "ambiguous"):
                    cov["gold"] += 1
                    p = next((p for gg, p in pairs if gg is g), None)
                    cov["recognised"] += p is not None
                    cov["same_support"] += p is not None and p.get("support") == g.get("support")
        pr = lambda n, d: round(n / d, 4) if d else None
        report[sl] = {
            "sections": s["sections"],
            "classification": {"precision": pr(s["tp_sec"], s["tp_sec"] + s["fp_sec"]),
                               "recall": pr(s["tp_sec"], s["tp_sec"] + s["fn_sec"])},
            "edits": {"gold": s["gold_edits"], "predicted": s["pred_edits"], "matched": s["matched"],
                      "recall": pr(s["matched"], s["gold_edits"]), "precision": pr(s["matched"], s["pred_edits"])},
            "fields_over_matched": {f: pr(field_ok[f], s["matched"]) for f in FIELDS + ("temporal_expression",)},
            "grouping": pr(s["grouping_ok"], s["grouping_packets"]),
            "complete_record_exact": {"of_matched": pr(s["exact_record"], s["matched"]),
                                      "of_gold": pr(s["exact_record"], s["gold_edits"]),
                                      "count": s["exact_record"]},
            "complete_record_exact_a2_contract": {"of_matched": pr(s["exact_record_a2"], s["matched"]),
                                                  "of_gold": pr(s["exact_record_a2"], s["gold_edits"]),
                                                  "count": s["exact_record_a2"]},
            "temporal_kinds": dict(sorted(tk.items())),
            "supported": {"gold": s["sup_gold"], "matched": s["sup_matched"],
                          "complete_record_exact_a2": {"count": s["sup_exact_a2"],
                                                       "of_gold": pr(s["sup_exact_a2"], s["sup_gold"])},
                          "targets": pr(s["sup_targets"], s["sup_matched"])},
            "unsupported_coverage": {"gold": cov["gold"], "recognised": cov["recognised"],
                                     "same_support_class": cov["same_support"]},
        }
    return report


def mutants(gold):
    """Deliberate corruptions of the gold, each with the measure that must
    drop below 1.0 in its slice: the scorer's own qualification."""
    import copy
    edits = [i for i, r in enumerate(gold) if r.get("amending") is not False]
    def first(pred):
        return next(i for i in edits if pred(gold[i]))
    def mut(fn):
        g = copy.deepcopy(gold)
        fn(g)
        return g
    def setf(i, f, v):
        return lambda g: g[i].__setitem__(f, v)
    i_par = first(lambda r: any(isinstance(t, str) and re.search(r"\(\d+\)$", t) for t in r.get("targets") or []))
    i_open = first(lambda r: r.get("opening") and r.get("closing") != r.get("opening"))
    i_within = first(lambda r: r.get("within"))
    i_text = first(lambda r: re.search("[őűáé]", r.get("new_text") or ""))
    i_date = first(lambda r: (r.get("commences") or {}).get("date"))
    i_ins = first(lambda r: r.get("operation") == "INSERT" and any(isinstance(t, dict) for t in r["targets"]))
    i_uns = first(lambda r: r.get("support") == "unsupported_target")
    pk = packet(gold[edits[0]]["id"])
    i_m1 = edits[0]
    i_m2 = next(i for i in edits if packet(gold[i]["id"]) == packet(gold[i_m1]["id"]) and i != i_m1) \
        if sum(packet(gold[i]["id"]) == packet(gold[i_m1]["id"]) for i in edits) > 1 else \
        next(j for j in edits if sum(packet(gold[k]["id"]) == packet(gold[j]["id"]) for k in edits) > 1 and
             any(packet(gold[k]["id"]) == packet(gold[j]["id"]) and k != j for k in edits))
    i_m1 = next(k for k in edits if packet(gold[k]["id"]) == packet(gold[i_m2]["id"]) and k != i_m2)
    import datetime as dt
    d = gold[i_date]["commences"]["date"]
    shifted = (dt.date.fromisoformat(d) + dt.timedelta(days=1)).isoformat()
    t = gold[i_par]["targets"]
    new_t = [re.sub(r"\((\d+)\)$", lambda m: f"({int(m.group(1)) + 1})", x) if isinstance(x, str) else x for x in t]
    nt = gold[i_text]["new_text"]
    ch = re.search("[őűáé]", nt)
    swapped = nt[:ch.start()] + {"ő": "ö", "ű": "ü", "á": "a", "é": "e"}[ch.group(0)] + nt[ch.end():]
    def merge(g):
        a_, b_ = g[i_m1], g[i_m2]
        a_["targets"] = list(a_.get("targets") or []) + list(b_.get("targets") or [])
        del g[i_m2]
    def split_insert(g):
        r = g[i_ins]
        rng = next(x for x in r["targets"] if isinstance(x, dict))
        r2 = copy.deepcopy(r)
        r["targets"] = [rng["from"]]
        r2["targets"] = [rng["to"]]
        r2["id"] = r["id"] + "-split"
        g.insert(i_ins + 1, r2)
    def to_negative(g):
        r = g[i_uns]
        g[i_uns] = {"id": r["id"], "carrier": r["carrier"], "amending": False, "note": "mutant", "support": "non_amending"}
    sl = lambda i: slice_of(gold[i]["id"])
    return [
        ("remove one edit", lambda g: g.__delitem__(edits[0]), sl(edits[0]), "edits.recall"),
        ("duplicate one edit", lambda g: g.insert(edits[0] + 1, dict(g[edits[0]], id=g[edits[0]]["id"] + "-dup")),
         sl(edits[0]), "edits.precision"),
        ("change a target paragraph", setf(i_par, "targets", new_t), sl(i_par), "fields_over_matched.targets"),
        ("change an operation", setf(edits[0], "operation", "REPEAL" if gold[edits[0]]["operation"] != "REPEAL" else "INSERT"),
         sl(edits[0]), "fields_over_matched.operation"),
        ("shift a commencement by one day", setf(i_date, "commences", {"date": shifted}), sl(i_date),
         "fields_over_matched.commences"),
        ("swap opening and closing words", lambda g: (g[i_open].__setitem__("opening", gold[i_open].get("closing")),
                                                      g[i_open].__setitem__("closing", gold[i_open].get("opening"))),
         sl(i_open), "fields_over_matched.opening"),
        ("drop an annex subdivision", setf(i_within, "within", None), sl(i_within), "fields_over_matched.within"),
        ("change one Hungarian diacritic", setf(i_text, "new_text", swapped), sl(i_text), "fields_over_matched.new_text"),
        ("merge two independent edits", merge, sl(i_m2), "edits.recall"),
        ("split one insertion incorrectly", split_insert, sl(i_ins), "edits.precision"),
        ("turn an unsupported edit into a negative", to_negative, sl(i_uns), "unsupported_coverage"),
        ("omit an entire packet", lambda g: g.__setitem__(slice(None), [r for r in g if packet(r["id"]) != pk]),
         slice_of(pk), "edits.recall"),
    ]


def self_test(gold):
    fails = 0
    base = score(gold, gold)
    for name, fn, sl, measure in mutants(gold):
        import copy
        pred = copy.deepcopy(gold)
        fn(pred)
        r = score(gold, pred)[sl]
        if measure == "unsupported_coverage":
            u = r["unsupported_coverage"]
            detected = u["recognised"] < u["gold"] or u["same_support_class"] < u["gold"]
        else:
            part, _, f = measure.partition(".")
            detected = r[part][f] is not None and r[part][f] < 1.0
        print(("rejected " if detected else "SURVIVED ") + f"{name} ({sl}: {measure})")
        fails += not detected
    ok = all(v["complete_record_exact"]["of_gold"] == 1.0 for v in base.values())
    print(f"amend_score self-test: gold against itself {'1.0' if ok else 'NOT 1.0'}; "
          f"{12 - fails}/12 mutants rejected")
    return fails + (not ok)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("predictions", nargs="?")
    ap.add_argument("--gold", default=str(ROOT / "test/gold/amendments.jsonl"))
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    gold = [json.loads(l) for l in open(a.gold, encoding="utf-8")]
    if a.self_test:
        raise SystemExit(1 if self_test(gold) else 0)
    pred = [json.loads(l) for l in open(a.predictions, encoding="utf-8")]
    report = score(gold, pred)
    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return
    for sl, r in report.items():
        print(f"== {sl}: {r['sections']} packets")
        print(f"  classification  P {r['classification']['precision']}  R {r['classification']['recall']}")
        e = r["edits"]
        print(f"  edits           gold {e['gold']}  predicted {e['predicted']}  matched {e['matched']}  "
              f"R {e['recall']}  P {e['precision']}")
        print("  fields (of matched): " + ", ".join(f"{f} {v}" for f, v in r["fields_over_matched"].items()))
        print(f"  grouping {r['grouping']}  complete-record exact (resolved dates): {r['complete_record_exact']}")
        print(f"  complete-record exact (A2 temporal contract): {r['complete_record_exact_a2_contract']}")
        print(f"  temporal kinds: {r['temporal_kinds']}")
        sp = r["supported"]
        print(f"  supported edits: {sp['gold']}; complete-record exact (A2) {sp['complete_record_exact_a2']}; "
              f"targets {sp['targets']}")
        print(f"  unsupported/unresolved/ambiguous coverage: {r['unsupported_coverage']}")


if __name__ == "__main__":
    main()
