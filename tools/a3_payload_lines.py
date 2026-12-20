#!/usr/bin/env python3
"""A3 Phase 2.3 (struct): a payload's line starts in the instrument's gazette layout.

The engine reads a REENACT's or INSERT's payload as flat text (the records and the ledger
collapse white space). The gazette sets every unit of a payload (paragraph, point, section) on a
line of its own, so the layout is evidence of where units may start; a label inside a line
("A (2) vagy a (3) bekezdés", "r) a 128–133. §-ban s) a 135. §") cannot start one. This tool
finds each payload in its instrument's gazette view and writes, for every byte of the flat
payload where the view starts a line, its offset (`payload_lines`: {"bytes", "starts"}). The
engine (cik_ap_prepare) reads the payload both flat and with these line starts and uses the
line reading only when the flat one is refused, refusing `boundary` when they disagree
(cik_ap_lines_combine); the units' texts stay the flat payload's.

Evidence rules (never a guess):
- the payload's characters, white space and the quotation marks „ ” ignored, must occur in the
  view exactly once; several occurrences are narrowed only by the event's own provenance span
  that contains exactly one of them (mode C: provenance.payload.span, the payload's characters
  in the view; modes A/B: provenance.issue_span, the amending provision's bytes in the issue,
  less the instrument's start); otherwise no line starts;
- a line start is a flat byte that starts a token (after white space, or the payload's first)
  whose view character has only blanks, tabs or an opening quotation mark before it on its line;
- the payload's first byte is always a line start (it is a unit's start by the instruction).

Usage:
  a3_payload_lines.py --events IN.jsonl --index INDEX.jsonl --out OUT.jsonl [--report R.json]
  a3_payload_lines.py --self-test

Reads only the gazette views the index names. Python standard library only.
"""
import argparse
import json
import os
import sys

QUOTES = "\u201e\u201d"


def norm_map(text):
    """the non-white-space characters of text (quotes „ ” dropped) and their positions"""
    chars, pos = [], []
    for i, c in enumerate(text):
        if c.isspace() or c in QUOTES:
            continue
        chars.append(c)
        pos.append(i)
    return "".join(chars), pos


def occurrences(p, v):
    out, i = [], v.find(p)
    while i >= 0:
        out.append(i)
        i = v.find(p, i + 1)
    return out


def line_start_in_view(view, q):
    """does view position q begin its line (only blanks, tabs, „ before it on the line)?"""
    r = q - 1
    while r >= 0 and view[r] in " \t\u201e":
        r -= 1
    return r < 0 or view[r] == "\n"


def payload_lines(payload, view, hint=None):
    """(starts as UTF-8 byte offsets of the flat payload, why) or (None, why); `hint` is a
    character span of the view that must contain the occurrence when there are several"""
    p, ppos = norm_map(payload)
    if not p:
        return None, "empty"
    v, vpos = norm_map(view)
    occ = occurrences(p, v)
    if not occ:
        return None, "not_in_view"
    if len(occ) > 1:
        if hint is None:
            return None, "several_no_hint"
        b, e = hint
        sel = [i for i in occ if vpos[i] >= b and vpos[i + len(p) - 1] < e]
        if len(sel) != 1:
            return None, "several"
        occ = sel
        why = "hint"
    else:
        why = "unique"
    i0 = occ[0]
    # character index -> byte offset in the flat payload
    boff, acc = [], 0
    for c in payload:
        boff.append(acc)
        acc += len(c.encode("utf-8"))
    starts = []
    for k, ci in enumerate(ppos):
        first = k == 0
        after_ws = ci > 0 and payload[ci - 1].isspace()
        if not (first or after_ws):
            continue
        if first or line_start_in_view(view, vpos[i0 + k]):
            starts.append(boff[ci])
    return starts, why


def byte_span_to_char(text, b, e):
    """a byte span of text to a character span (None when outside it)"""
    raw = text.encode("utf-8")
    if not (0 <= b <= e <= len(raw)):
        return None
    return len(raw[:b].decode("utf-8", "ignore")), len(raw[:e].decode("utf-8", "ignore"))


def hint_of(e, ent, view):
    """the event's own span of its payload in the view, as characters: mode C's
    provenance.payload.span (the payload itself, character offsets); modes A/B's
    provenance.issue_span (the whole amending provision, bytes of the issue text) less the
    instrument's start in its issue. Only ever used to choose among several occurrences, and
    only when it contains exactly one of them."""
    pv = (e.get("provenance") or {}).get("payload") or {}
    if pv.get("span") and pv.get("view"):
        return tuple(pv["span"])
    sp = (e.get("provenance") or {}).get("issue_span")
    if sp and ent and ent.get("start") is not None and view is not None:
        return byte_span_to_char(view, sp[0] - ent["start"], sp[1] - ent["start"])
    return None


def run(events_in, index, out, report=None):
    idx = {}
    vdir = os.path.dirname(index)
    with open(index, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                x = json.loads(line)
                idx[x["key"]] = x
    views = {}

    def view(path):
        if path not in views:
            views[path] = open(path, encoding="utf-8").read() if os.path.exists(path) else None
        return views[path]

    rows, stats = [], {}
    with open(events_in, encoding="utf-8") as f:
        evs = [json.loads(x) for x in f if x.strip()]
    for e in evs:
        if e.get("op") not in ("REENACT", "INSERT") or not e.get("new"):
            rows.append(e)
            continue
        ent = idx.get(e.get("instrument"))
        fp = (e.get("provenance") or {}).get("file") or (ent or {}).get("file")
        pv = ((e.get("provenance") or {}).get("payload") or {}).get("view")
        path = pv or (os.path.join(vdir, fp) if fp else None)
        v = view(path) if path else None
        why = "no_view"
        starts = None
        if v is not None:
            same = ent is not None and ent.get("file") == fp
            starts, why = payload_lines(e["new"], v, hint_of(e, ent if same else None, v))
        stats[why] = stats.get(why, 0) + 1
        e = dict(e)
        e.pop("payload_lines", None)
        if starts is not None:
            e["payload_lines"] = {"bytes": len(e["new"].encode("utf-8")), "starts": starts}
        rows.append(e)
    with open(out, "w", encoding="utf-8") as f:
        for e in rows:
            f.write(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n")
    rep = {"version": "cik-a3-payload-lines/1", "events": len(evs), "payloads": stats}
    if report:
        with open(report, "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
    return rep


def self_test():
    view = ("11. §\nAz Mt. 135. § (2) bekezdése helyébe a következő rendelkezés lép:\n"
            "„(2) Kollektív szerződés\na) a 86. §-ban,\np) a 127. § (5) bekezdésében,\n"
            "r) a 128–133. §-ban\ns) a 135. § (3) bekezdés második fordulatában\n"
            "foglaltaktól csak a munkavállaló javára térhet el.”\n12. §\n")
    flat = ("(2) Kollektív szerződés a) a 86. §-ban, p) a 127. § (5) bekezdésében, r) a 128–133. §-ban "
            "s) a 135. § (3) bekezdés második fordulatában foglaltaktól csak a munkavállaló javára térhet el.")
    st, why = payload_lines(flat, view)
    assert why == "unique", why
    b = flat.encode("utf-8")
    got = [b[s:s + 2].decode() for s in st]
    assert got == ["(2", "a)", "p)", "r)", "s)", "fo"], got
    # a label inside a line is no line start: "(3)" after "§"
    assert all(not b[s:].startswith(b"(3)") and not b[s:].startswith(b"(5)") for s in st)
    # absent and ambiguous payloads give nothing
    assert payload_lines("nincs ilyen szöveg", view) == (None, "not_in_view")
    twice = view + view
    assert payload_lines(flat, twice)[1] == "several_no_hint"
    st2, why2 = payload_lines(flat, twice, (len(view), len(twice)))
    assert why2 == "hint" and st2 == st, (why2, st2)
    assert payload_lines(flat, twice, (0, len(twice)))[0] is None
    cut = len(view) + view.index("(2) Koll") + 10
    assert payload_lines(flat, twice, (cut, len(twice)))[0] is None  # not contained
    assert byte_span_to_char("ő ab", 3, 5) == (2, 4) and byte_span_to_char("ab", 1, 9) is None
    # every start is 0 or follows white space (the engine's check)
    assert all(s == 0 or b[s - 1:s] in (b" ", b"\t", b"\n") for s in st)
    print("a3_payload_lines: self-test pass")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--events")
    ap.add_argument("--index")
    ap.add_argument("--out")
    ap.add_argument("--report")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()
    if a.self_test:
        self_test()
        return
    if not (a.events and a.index and a.out):
        ap.error("--events, --index and --out are required")
    rep = run(a.events, a.index, a.out, a.report)
    print(json.dumps(rep, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())
