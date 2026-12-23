#!/usr/bin/env python3
"""Experimental A3, Phase 2.3: the consistency check between mode C's ledger payloads and the
primary evidence (docs/a3/mt-p23-l128.md).

A ledger payload is a reader's record: the ledger holds an operation's first and last words, and
mode C's driver (tools/mt_ledger_records.py) re-extracts the text between them from the
instrument's view. The **primary evidence** for the same carrier is the gazette extraction of
modes A and B: the events those modes give the engine (their pre-engine `events.jsonl`, built
from the qualification records by tools/mt_reconstruct_auto.py and the tool steps). The check
compares the two wherever both exist and **refuses** a ledger payload the primary evidence
contradicts.

**Payload operations.** REENACT, INSERT, REPLACE_TITLE and REPLACE_TEXT: the operations whose new
text comes from the payload. Destructive and text-removing operations carry no new text; their old
words are checked by the engine itself (an absent old text is refused there), so they are not
compared here.

**Counterpart.** A primary event p (with a new text) is a counterpart of the ledger events G when
every event of G
- has p's instrument and p's operation;
- names, in its carrier, the same section as p's carrier, when both carriers name one
  ("95. §" and "TV/2018/117 § 95"; a decision's "rendelkező rész" names none);
- has a target among p's targets (a primary event may cover several units with one payload);
- for REPLACE_TEXT: has p's old words (normalised as below).
G is the set of all such ledger events for p.

**Normalisation.** N: Unicode NFC, white-space runs to one space, trimmed, soft hyphens removed
(the preregistered comparison, mt-phase2-preregistration.md § 6). K: N with every white space and
hyphen-minus removed (the extraction's layout: lost or added word spaces, line-end hyphens).
A unit's own leading label is the label its address prints ("(2)" for § 128 (2), "128. §" for
§ 128, "b)" for a point).

**Comparison** of G's payload L (its events' new texts, in the order of p's targets, joined by a
space) with p's payload P, the first class that holds:

| class | holds when | contradiction |
| --- | --- | --- |
| `agree` | N(L) = N(P) | no |
| `agree_layout` | K(L) = K(P) | no |
| `own_label_only` | K(L') = K(P), L' being L with each event's missing own leading label prefixed | no |
| `ledger_contained` | K(L) is a proper part of K(P): the ledger omits primary text | **yes** |
| `primary_contained` | K(P) is a proper part of K(L): the ledger has text the primary lacks | **yes** |
| `differ` | anything else | **yes** |

A range target ("(3a)–(3c)") stands for the ledger's units in it (same parent, label between
its ends; a range whose labels do not parse covers its parent's units). When p has one unit,
each event of G is compared alone with P. When p has several, G is one payload in p's target
order (a unit of p the ledger lacks is then missing from L, which is a contradiction); only when
the ledger has two events for one unit is each event of G compared alone: `consistent_subset` when K of its text (or of it with
its own label) is part of K(P), else `differ`.

**Refusal (fail closed).** A ledger event is refused when any comparison with any counterpart,
in any primary stream, is a contradiction, whether that counterpart is certain or held: two
extractions of one carrier that disagree leave the payload unestablished. The refusal is the
blocker `payload_contradicted` (the event becomes uncertain), with the ledger entry, the class,
both payloads' lengths and digests, their structural labels, the first divergence and the
counterpart's id, record, carrier and primary stream. The engine holds it at operation level,
never content only (test/amend_apply.c `blocker_doubt`): a missing paragraph is a difference in
the unit's structure, not only in its words. Missing or unreadable primary input, or a primary
event without an operation, instrument or targets, stops the driver.

A ledger event without a counterpart is not refused (mode C supplies what the extraction lacks);
the census reports it.

  tools/mt_ledger_primary.py census --ledger-events C.jsonl --primary A=A.jsonl --primary B=B.jsonl --out CENSUS.json
  tools/mt_ledger_primary.py --self-test [--engine build/amend-apply]
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)
import unicodedata

PAYLOAD_OPS = ("REENACT", "INSERT", "REPLACE_TITLE", "REPLACE_TEXT")
CONTRADICTIONS = ("ledger_contained", "primary_contained", "differ")
CODE = "payload_contradicted"


def N(s):
    s = unicodedata.normalize("NFC", s or "").replace("\u00ad", "")
    return re.sub(r"\s+", " ", s).strip()


def K(s):
    return re.sub(r"[\s\-]", "", N(s))


def sha(s):
    return hashlib.sha256(N(s).encode("utf-8")).hexdigest()


def section(carrier):
    """The section number a carrier string names ("95. §", "TV/2018/117 § 95", "§ 175 (34) a)")."""
    c = N(carrier)
    m = re.search(r"§\s*(\d+(?:/[A-Z])?)\b", c) or re.search(r"(\d+(?:/[A-Z])?)\.\s*§", c)
    if not m:
        return None
    # "95. §" has its number before the sign; "TV/2018/117 § 95" after it
    m2 = re.search(r"(\d+(?:/[A-Z])?)\.\s*§", c)
    return (m2 or m).group(1)


def targets(e):
    """An event's targets; a range {"from", "to"} as a pair (from, to)."""
    ts = e.get("targets") if e.get("targets") else [e.get("target")]
    out = []
    for t in ts or []:
        if isinstance(t, dict):
            out.append((t.get("from"), t.get("to")))
        elif t:
            out.append(t)
    return out


def split_last(a):
    """("§ 158", "(1)") for "§ 158 (1)"; ("", "§ 205") for a section."""
    parts = (a or "").split(" ")
    if len(parts) <= 2:
        return "", a
    return " ".join(parts[:-1]), parts[-1]


def label_key(lab):
    x = lab.replace("§", "").strip().strip("()").rstrip(")")
    m = re.match(r"^(\d+)(?:/([A-Z]))?([a-z]*)$", x)
    if m:
        return (int(m.group(1)), m.group(2) or "", m.group(3))
    if re.match(r"^[a-z]+$", x):
        return (0, "", x)
    return None


def in_range(t, r):
    """Whether the unit t lies in the range r = (from, to): the same parent, its label between the
    two. A range whose ends do not parse covers every unit of its parent (wider pairing: more
    comparisons, never fewer)."""
    (pf, lf), (pt, lt) = split_last(r[0]), split_last(r[1])
    pu, lu = split_last(t)
    if pu != pf:
        return False
    kf, kt, ku = label_key(lf), label_key(lt), label_key(lu)
    if pf != pt or kf is None or kt is None or ku is None:
        return True
    return kf <= ku <= kt


def expand(tp, units):
    """p's targets with each range replaced by the ledger units in it, in label order."""
    out = []
    for t in tp:
        if isinstance(t, tuple):
            inside = sorted((u for u in units if in_range(u, t)),
                            key=lambda u: label_key(split_last(u)[1]) or (0, "", u))
            out += inside or [f"{t[0]}–{t[1]}"]
        else:
            out.append(t)
    return out


UNIT = re.compile(r"^§ (\d+(?:/[A-Z])?)((?: \(\d+[a-z]?\))?(?: [a-z]{1,2}\))?(?: [a-z]{2}\))?)$")


def own_label(target):
    m = UNIT.match(target or "")
    if not m:
        return None
    rest = m.group(2).split()
    return rest[-1] if rest else m.group(1) + ". §"


def with_label(text, target):
    lab = own_label(target)
    t = N(text)
    if lab is None or K(t).startswith(K(lab)):
        return t
    return lab + " " + t


LABEL = re.compile(r"(?:^|(?<=[.;:!?”\"] )|(?<=§ ))(\d+(?:/[A-Z])?\. §|\(\d+[a-z]?\)|[a-z]{1,2}\))(?= )")


def labels(text):
    """The structural labels of a payload: a section, paragraph or point label at its start or
    after a sentence's end (diagnostic only)."""
    return LABEL.findall(N(text))


def divergence(a, b):
    a, b = N(a), N(b)
    k = 0
    while k < min(len(a), len(b)) and a[k] == b[k]:
        k += 1
    return {"offset": k, "ledger": a[k:k + 60], "primary": b[k:k + 60]}


def classify(L, P, lab=None):
    if N(L) == N(P):
        return "agree"
    kl, kp = K(L), K(P)
    if kl == kp:
        return "agree_layout"
    if lab is not None and K(lab) == kp:
        return "own_label_only"
    if kl and kl in kp:
        return "ledger_contained"
    if kp and kp in kl:
        return "primary_contained"
    return "differ"


def validate(stream, events):
    for e in events:
        for k in ("id", "op", "instrument"):
            if not e.get(k):
                raise SystemExit(f"mt_ledger_primary: primary {stream}: an event without {k}: {str(e)[:200]}")
        if e["op"] in PAYLOAD_OPS and not targets(e):
            raise SystemExit(f"mt_ledger_primary: primary {stream}: event {e['id']} has no target")


def check(ledger_events, primaries):
    """ledger_events: mode C's driver events; primaries: {stream: events}. Returns
    {"by_event": {ledger event id: [comparison]}, "unpaired_primary": [...], "pairs": [...]}."""
    led = [e for e in ledger_events if e.get("op") in PAYLOAD_OPS and str(e.get("id", "")).startswith("ledger:")]
    by_event = {e["id"]: [] for e in led}
    pairs, unpaired = [], []
    for stream, evs in sorted(primaries.items()):
        validate(stream, evs)
        for p in evs:
            if p["op"] not in PAYLOAD_OPS or p.get("new") is None:
                continue
            ps = section((p.get("provenance") or {}).get("carrier") or "")
            cand = []
            for e in led:
                if e["instrument"] != p["instrument"] or e["op"] != p["op"]:
                    continue
                es = section((e.get("provenance") or {}).get("carrier") or "")
                if es is not None and ps is not None and es != ps:
                    continue
                if len(targets(e)) != 1 or not isinstance(targets(e)[0], str):
                    continue
                cand.append(e)
            tp = expand(targets(p), {targets(e)[0] for e in cand})
            G = []
            for e in cand:
                if targets(e)[0] not in tp:
                    continue
                if p["op"] == "REPLACE_TEXT" and N(e.get("old")) != N(p.get("old")):
                    continue
                G.append(e)
            if not G:
                unpaired.append({"stream": stream, "event": p["id"], "instrument": p["instrument"], "op": p["op"],
                                 "targets": tp, "carrier": (p.get("provenance") or {}).get("carrier")})
                continue
            prov = p.get("provenance") or {}
            cp = {"stream": stream, "event": p["id"], "record": prov.get("record"), "carrier": prov.get("carrier"),
                  "certain": bool(p.get("certain")), "targets": tp}
            no_payload = [e for e in G if e.get("new") is None]
            for e in no_payload:
                by_event[e["id"]].append(dict(cp, **{"class": "no_ledger_payload", "contradiction": False}))
            G = [e for e in G if e.get("new") is not None]
            if not G:
                continue
            gt = [targets(e)[0] for e in G]
            if len(tp) == 1 and not isinstance(targets(p)[0], tuple):
                # one unit: every ledger event of it is compared alone with the whole payload
                groups = [([e], classify(N(e["new"]), p["new"], with_label(e["new"], tp[0])), N(e["new"]))
                          for e in G]
            elif len(set(gt)) == len(gt):
                order = {t: k for k, t in enumerate(tp)}
                G.sort(key=lambda e: order[targets(e)[0]])
                L = " ".join(N(e["new"]) for e in G)
                Llab = " ".join(with_label(e["new"], targets(e)[0]) for e in G)
                cls = classify(L, p["new"], Llab)
                groups = [(G, cls, L)]
            else:
                groups = []
                for e in G:
                    kl, kll = K(e["new"]), K(with_label(e["new"], targets(e)[0]))
                    kp = K(p["new"])
                    cls = "consistent_subset" if (kl and kl in kp) or (kll and kll in kp) else "differ"
                    groups.append(([e], cls, N(e["new"])))
            for g, cls, L in groups:
                bad = cls in CONTRADICTIONS
                row = dict(cp, **{"class": cls, "contradiction": bad, "group": [e["id"] for e in g],
                                  "ledger_bytes": len(L.encode("utf-8")),
                                  "primary_bytes": len(N(p["new"]).encode("utf-8")),
                                  "ledger_sha256": sha(L), "primary_sha256": sha(p["new"]),
                                  "ledger_labels": labels(L), "primary_labels": labels(p["new"])})
                if cls not in ("agree",):
                    row["divergence"] = divergence(L, p["new"])
                for e in g:
                    by_event[e["id"]].append(row)
                pairs.append(row)
    return {"by_event": by_event, "unpaired_primary": unpaired, "pairs": pairs}


def refuse(ledger_events, result):
    """Adds the blocker to every ledger event a comparison contradicts. Returns the refused ids."""
    refused = []
    for e in ledger_events:
        rows = [r for r in result["by_event"].get(e.get("id"), []) if r["contradiction"]]
        if not rows:
            continue
        ledger = (e.get("provenance") or {}).get("ledger") or e["id"].split(":s")[0]
        e["blockers"] = list(e.get("blockers") or []) + [{"code": CODE, "evidence": {
            "ledger": ledger, "target": e.get("target"), "op": e["op"],
            "counterparts": [{k: r.get(k) for k in ("stream", "event", "record", "carrier", "certain", "class",
                                                     "ledger_bytes", "primary_bytes", "ledger_sha256",
                                                     "primary_sha256", "ledger_labels", "primary_labels",
                                                     "divergence")} for r in rows]}}]
        e["certain"] = False
        refused.append(e["id"])
    return refused


def summary(ledger_events, result):
    led = [e for e in ledger_events if e.get("op") in PAYLOAD_OPS and str(e.get("id", "")).startswith("ledger:")]
    per = {}
    for e in led:
        rows = result["by_event"].get(e["id"], [])
        if not rows:
            per[e["id"]] = "no_counterpart"
        elif any(r["contradiction"] for r in rows):
            per[e["id"]] = "contradicted"
        else:
            per[e["id"]] = "consistent"
    cnt = {}
    for v in per.values():
        cnt[v] = cnt.get(v, 0) + 1
    cls = {}
    for r in result["pairs"]:
        k = f'{r["stream"]}:{r["class"]}'
        cls[k] = cls.get(k, 0) + 1
    return {"ledger_payload_events": len(led), "events": cnt, "pairs_by_class": dict(sorted(cls.items())),
            "unpaired_primary": len(result["unpaired_primary"]),
            "contradicted": sorted(k for k, v in per.items() if v == "contradicted"), "per_event": per}


def jlines(p):
    try:
        return [json.loads(x) for x in open(p, encoding="utf-8") if x.strip()]
    except (OSError, ValueError) as err:
        raise SystemExit(f"mt_ledger_primary: cannot read {p}: {err}")


def file_sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_primaries(specs, G):
    """--primary STREAM=PATH, at least one; each must be a run's events (RUN/events.jsonl), read
    through the run validator (G: a3_engine_config.guard), and parse."""
    if not specs:
        raise SystemExit("mt_ledger_primary: no primary evidence given")
    out, inputs = {}, {}
    for s in specs:
        if "=" not in s:
            raise SystemExit(f"mt_ledger_primary: --primary takes STREAM=PATH, not {s}")
        k, p = s.split("=", 1)
        if k in out:
            raise SystemExit(f"mt_ledger_primary: primary stream {k} given twice")
        out[k] = G.open_events(p).events()
        if not out[k]:
            raise SystemExit(f"mt_ledger_primary: primary {k} ({p}) is empty")
        inputs[k] = {"path": os.path.realpath(p), "sha256": file_sha(p), "events": len(out[k])}
    return out, inputs


# ---- self-test -----------------------------------------------------------------------------------

def _ev(i, op, tgt, new, inst="TV/2018/117", carrier="95. §", old=None, eff="2020-01-01", prom="2018-12-20",
        certain=True, many=None):
    e = {"id": i, "instruction": f"{inst}#{carrier}", "instrument": inst, "op": op, "new": new, "old": old,
         "effective": eff, "promulgated": prom, "position": [1, 0], "certain": certain, "blockers": [],
         "scope": {"kind": "whole", "n": None}, "all_occurrences": False, "pre_commencement": False,
         "provenance": {"carrier": carrier}}
    if many:
        e["targets"] = many
    else:
        e["target"] = tgt
    return e


def self_test(engine=None):
    P1 = "128. § (1) Első bekezdés szövege, amelyet ki kell adni."
    P2 = "(2) Második bekezdés szövege, amelyet ki kell adni."
    full = P1 + " " + P2
    assert N(" a\u00adb\n\tc ") == "ab c" and K("a- b c") == "abc"
    assert section("95. §") == "95" and section("TV/2018/117 § 95") == "95" and section("§ 175 (34) a)") == "175"
    assert section("TV/2012/86 § 85 (2)") == "85" and section("rendelkező rész") is None
    assert own_label("§ 128") == "128. §" and own_label("§ 128 (2)") == "(2)" and own_label("§ 55 (1) m)") == "m)"
    assert labels(full) == ["128. §", "(1)", "(2)"], labels(full)
    assert labels("a (2) bekezdés szerint") == []
    # the § 128 case: the ledger holds (1) only, the primary (1) and (2)
    led = [_ev("ledger:203", "REENACT", "§ 128", P1)]
    pri = {"A": [_ev("a1", "REENACT", None, full, carrier="TV/2018/117 § 95", many=["§ 128"])]}
    r = check(led, pri)
    assert r["by_event"]["ledger:203"][0]["class"] == "ledger_contained", r
    ids = refuse(led, r)
    assert ids == ["ledger:203"] and led[0]["certain"] is False and led[0]["blockers"][-1]["code"] == CODE
    ev = led[0]["blockers"][-1]["evidence"]
    assert ev["ledger"] == "ledger:203" and ev["counterparts"][0]["event"] == "a1"
    assert ev["counterparts"][0]["ledger_labels"] == ["128. §", "(1)"]
    assert ev["counterparts"][0]["primary_labels"] == ["128. §", "(1)", "(2)"]
    # classes
    assert classify(full, full) == "agree"
    assert classify(full.replace("Második", "Máso- dik"), full) == "agree_layout"
    assert classify(full.replace("szövege,", "szöveg,"), full) == "differ"
    assert classify(full, P1) == "primary_contained"
    bare = "Második bekezdés szövege, amelyet ki kell adni."
    assert classify(bare, P2, with_label(bare, "§ 128 (2)")) == "own_label_only"
    # a consistent ledger payload is not refused; another section, operation, instrument or old text is no counterpart
    for p, want in ((_ev("a", "REENACT", None, full, carrier="TV/2018/117 § 95", many=["§ 128"]), "agree"),
                    (_ev("a", "REENACT", None, P1, carrier="TV/2018/117 § 96", many=["§ 128"]), None),
                    (_ev("a", "INSERT", None, P1, carrier="TV/2018/117 § 95", many=["§ 128"]), None),
                    (_ev("a", "REENACT", None, P1, inst="TV/2019/1", carrier="TV/2019/1 § 95", many=["§ 128"]),
                     None)):
        led = [_ev("ledger:1", "REENACT", "§ 128", full)]
        r = check(led, {"A": [p]})
        got = r["by_event"]["ledger:1"][0]["class"] if r["by_event"]["ledger:1"] else None
        assert got == want, (p, got)
        assert refuse(led, r) == [] and led[0]["certain"] is True
    led = [_ev("ledger:1", "REPLACE_TEXT", "§ 9 (2)", "új", old="régi szöveg")]
    assert check(led, {"A": [_ev("a", "REPLACE_TEXT", None, "más", old="más régi", many=["§ 9 (2)"])]}
                 )["by_event"]["ledger:1"] == []
    r = check(led, {"A": [_ev("a", "REPLACE_TEXT", None, "más", old="régi  szöveg", many=["§ 9 (2)"])]})
    assert r["by_event"]["ledger:1"][0]["class"] == "differ"
    # one primary payload over two units: the ledger's two events together agree; one alone is a subset
    led = [_ev("ledger:1", "REENACT", "§ 128 (1)", "(1) Első bekezdés szövege, amelyet ki kell adni."),
           _ev("ledger:2", "REENACT", "§ 128 (2)", P2)]
    two = _ev("a", "REENACT", None, "(1) Első bekezdés szövege, amelyet ki kell adni. " + P2,
              carrier="TV/2018/117 § 95", many=["§ 128 (1)", "§ 128 (2)"])
    r = check(led, {"A": [two]})
    assert [x["class"] for x in r["by_event"]["ledger:1"]] == ["agree"], r
    r = check([_ev("ledger:2", "REENACT", "§ 128 (2)", "(2) Más szöveg.")], {"A": [two]})
    assert r["by_event"]["ledger:2"][0]["class"] == "differ" and r["by_event"]["ledger:2"][0]["contradiction"]
    # a range target: the ledger's units in it, in label order, are one payload
    rng = _ev("a", "REENACT", None, "(1) Első bekezdés szövege, amelyet ki kell adni. " + P2,
              carrier="TV/2018/117 § 95", many=[{"from": "§ 128 (1)", "to": "§ 128 (2)"}])
    led = [_ev("ledger:2", "REENACT", "§ 128 (2)", P2),
           _ev("ledger:1", "REENACT", "§ 128 (1)", "(1) Első bekezdés szövege, amelyet ki kell adni.")]
    r = check(led, {"A": [rng]})
    assert [x["class"] for x in r["by_event"]["ledger:1"]] == ["agree"], r
    assert in_range("§ 99 (3b)", ("§ 99 (3a)", "§ 99 (3c)")) and not in_range("§ 99 (4)", ("§ 99 (3a)", "§ 99 (3c)"))
    assert in_range("§ 295 (1) i)", ("§ 295 (1) h)", "§ 295 (1) i)")) and in_range("§ 206", ("§ 205", "§ 206"))
    assert not in_range("§ 207", ("§ 205", "§ 206")) and not in_range("§ 98 (3b)", ("§ 99 (3a)", "§ 99 (3c)"))
    # units of the primary's payload missing from the ledger: the ledger omits primary text
    r = check([led[0]], {"A": [_ev("a", "REENACT", None, "(1) Első bekezdés szövege. " + P2 + " (3) Harmadik.",
                                   carrier="TV/2018/117 § 95",
                                   many=[{"from": "§ 128 (1)", "to": "§ 128 (3)"}])]})
    assert r["by_event"]["ledger:2"][0]["class"] == "ledger_contained", r
    r = check([led[0]], {"A": [two]})
    assert r["by_event"]["ledger:2"][0]["class"] == "ledger_contained", r
    # two ledger events for one unit of a several-unit payload: each alone, by containment
    r = check([led[0], dict(led[0], id="ledger:3")], {"A": [two]})
    assert [x["class"] for x in r["by_event"]["ledger:3"]] == ["consistent_subset"], r
    # fail closed: a held counterpart contradicts as well as a certain one; any stream suffices
    led = [_ev("ledger:203", "REENACT", "§ 128", P1)]
    r = check(led, {"A": [_ev("a", "REENACT", None, P1, carrier="TV/2018/117 § 95", many=["§ 128"])],
                    "B": [_ev("b", "REENACT", None, full, carrier="TV/2018/117 § 95", many=["§ 128"],
                              certain=False)]})
    assert refuse(led, r) == ["ledger:203"]
    # a ledger event whose payload was not found is reported, not compared
    led = [_ev("ledger:9", "REENACT", "§ 128", None)]
    r = check(led, pri)
    assert r["by_event"]["ledger:9"][0]["class"] == "no_ledger_payload" and refuse(led, r) == []
    # malformed primary evidence stops
    for bad in ({"id": "x", "op": "REENACT", "instrument": "TV/1", "new": "a"}, {"op": "REENACT"}):
        try:
            check([], {"A": [bad]})
        except SystemExit:
            pass
        else:
            raise AssertionError(f"accepted {bad}")
    if engine:
        engine_test(engine)
    print("mt_ledger_primary: self-test passed")


def engine_test(engine):
    """The refusal holds the unit at operation level in the engine: with the blocker, § 1's
    re-enactment is held and its (2) is not determined absent; without it, § 1 is determined with
    the ledger's (1) only."""
    tmp = tempfile.mkdtemp(prefix="l128-")
    try:
        base = {"format": "cik-a3-mt-base/1", "bytes": 0, "fragments": [], "named": [], "units": [
            {"address": "", "kind": "act", "state": "awaiting", "text": "", "close": "", "title": None},
            {"address": "§ 1", "kind": "section", "state": "awaiting", "text": "1. § (1) Régi egy. (2) Régi kettő.\n",
             "close": "", "title": None},
            {"address": "§ 1 (1)", "kind": "paragraph", "state": "awaiting", "text": "(1) Régi egy. ", "close": "",
             "title": None},
            {"address": "§ 1 (2)", "kind": "paragraph", "state": "awaiting", "text": "(2) Régi kettő.\n",
             "close": "", "title": None}]}
        bp = os.path.join(tmp, "base.json")
        json.dump(base, open(bp, "w", encoding="utf-8"), ensure_ascii=False)
        com = {"id": "c", "instruction": "c", "instrument": "TV/2019/1", "op": "COMMENCE", "target": "",
               "effective": "2020-01-01", "promulgated": "2019-01-01", "position": [0, 0], "certain": True,
               "blockers": [], "scope": {"kind": "whole", "n": None}, "all_occurrences": False, "new": None,
               "old": None, "pre_commencement": False}
        ledger = _ev("ledger:1", "REENACT", "§ 1", "1. § (1) Új egy.", inst="TV/2020/1", carrier="5. §",
                     eff="2021-01-01", prom="2020-06-01")
        primary = _ev("a", "REENACT", None, "1. § (1) Új egy. (2) Új kettő.", inst="TV/2020/1",
                      carrier="TV/2020/1 § 5", eff="2021-01-01", prom="2020-06-01", many=["§ 1"])
        out = {}
        for tag, refused, flags in (("plain", False, []), ("refused", True, []), ("refused-typed", True, ["--typed"])):
            led = [json.loads(json.dumps(ledger))]
            if refused:
                assert refuse(led, check(led, {"A": [primary]})) == ["ledger:1"]
            d = os.path.join(tmp, tag)
            os.makedirs(d)
            L = a3_engine_config.layout(d)
            ep = L.events
            with open(ep, "w", encoding="utf-8") as f:
                for e in (com, led[0]):
                    f.write(json.dumps(e, ensure_ascii=False) + "\n")
            dp = os.path.join(d, "dates.txt")
            open(dp, "w").write("2021-01-01\n")
            r = subprocess.run([engine, "--base", bp, "--events", ep, "--out", L.states,
                                "--dates", dp] + flags, capture_output=True, text=True, encoding="utf-8")
            if r.returncode:
                raise AssertionError(f"engine failed: {r.stderr[-2000:]}")
            G = a3_engine_config.guard("mt_ledger_primary self-test", a3_engine_config.fixture_args())
            st = G.open_states(L.states, ep, engine=a3_engine_config.engine_config(engine), unsealed=True).state("2021-01-01")
            out[tag] = st
        p = out["plain"]
        assert p["§ 1"]["determined"] and N(p["§ 1"]["text"]) == "1. § (1) Új egy.", p["§ 1"]
        assert "§ 1 (2)" not in p or p["§ 1 (2)"]["state"] not in ("in_force", "awaiting"), p.get("§ 1 (2)")
        # held at operation level (also under --typed, where a payload doubt may be content only):
        # § 1 and its paragraphs undetermined, (2) still possible
        for tag in ("refused", "refused-typed"):
            h = out[tag]
            assert not h["§ 1"]["determined"] and not h["§ 1"]["wording_determined"], (tag, h["§ 1"])
            assert not h["§ 1"]["existence_determined"], (tag, h["§ 1"])
            assert "§ 1 (2)" in h and not h["§ 1 (2)"]["determined"] and \
                not h["§ 1 (2)"]["existence_determined"], (tag, h.get("§ 1 (2)"))
            assert any(CODE in json.dumps(b, ensure_ascii=False) for b in h["§ 1"].get("blockers", [])), h["§ 1"]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--engine", help="with --self-test: also run the engine on the refusal")
    ap.add_argument("cmd", nargs="?", choices=("census",))
    ap.add_argument("--ledger-events")
    ap.add_argument("--primary", action="append", default=[], metavar="STREAM=EVENTS")
    ap.add_argument("--out")
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    if a.self_test:
        self_test(a.engine)
        return
    if a.cmd != "census" or not (a.ledger_events and a.out):
        ap.error("census needs --ledger-events, --primary and --out")
    G = a3_engine_config.guard("mt_ledger_primary", a)
    pri, inputs = load_primaries(a.primary, G)
    G.ready()
    led = jlines(a.ledger_events)
    res = check(led, pri)
    out = {"version": "cik-a3-ledger-primary/1",
           "inputs": {"ledger_events": {"path": os.path.realpath(a.ledger_events), "sha256": file_sha(a.ledger_events)},
                      "primary": inputs},
           "summary": summary(led, res), "pairs": res["pairs"], "unpaired_primary": res["unpaired_primary"],
           "by_event": res["by_event"]}
    G.dump(out, a.out, ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in out["summary"].items() if k != "per_event"}, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
