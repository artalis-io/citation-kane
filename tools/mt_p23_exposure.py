#!/usr/bin/env python3
"""Experimental A3, Phase 2.3: exposure metadata for development inspection (amendment 2 of
docs/a3/mt-p23-cal-preregistration.md; see docs/a3/mt-p23-cal-amendment-2.md).

Two general mechanisms, used first by the per-issue layout calibration (tools/mt_p23_cal_sample.py):

**1. Incomplete inspection logs.** An inspection log line (`eval/a3/p23/<d>/inspected.jsonl`) is
*complete* when it names `unit`, `section` and `instrument` and has a `carrier` key (empty when the
inspection read the base text, not an amending provision). An incomplete line is never
edited: a **companion log** (`eval/a3/p23/<d>/inspected.supplement.jsonl`, any `<d>` but the
sealed one) holds a supplemental entry bound to it by the SHA-256 of the original line's exact
bytes (without its newline). The entry names structured references, and the exposure is derived
from them mechanically:
- `events`: an events file of a run and event ids (prefixes of 8+ hex digits, `ledger:N`,
  `ledger:N-M`): the events' target units, their carriers, and (shared instruction) every unit of
  any event with the same instrument and instruction in that file;
- `packet`: a reader packet and its item ids: the items' units (an item without one exposes every
  unit of the packet), the ledger entries' units, carriers and PDF pages;
- `code`: repository source paths (under `src/`, `tools/`, `include/`, `test/`): no legal text.
Every event id, ledger number and packet item named in the original line must be covered by the
references. A line is **resolved** when complete, or bound by exactly one valid supplemental entry
whose references all resolve. Any unresolved line, any supplemental entry that binds nothing, and
any entry without a binding refuse (`Refuse`).

Exposure propagates provision -> section (`§ N`) -> shared instruction, the held-out
registration's three levels.

**2. A2c.6 re-adjudication pages.** The re-adjudication packets name a view file, a carrier span
and an instrument, never a page. Pages are reconstructed without reading any outcome (verdict,
answer, key or synthesis files are never opened): the instrument's byte range in the issue text
(`mk/text-raw`, one form feed per page) from the view index, else anchors of the view located in
the issue text; the carrier's page by locating its span text. Readers were allowed to read the
whole source file, so **every page of the instrument** is excluded; where the instrument's range
cannot be reconstructed, **every page of the issue** is. Unidentified pages are never fresh.

  mt_p23_exposure.py report --data DATA --out DIR
  mt_p23_exposure.py --self-test
"""
import argparse
import bisect
import hashlib
import json
import os
import re
import sys
import tempfile

SEALED = ("eval/a3/p23/heldout", "/njt/")
COMPLETE = ("unit", "section", "instrument")  # and a "carrier" key, empty for a base-text inspection
CODE_ROOTS = ("src/", "tools/", "include/", "test/")
HEX = re.compile(r"\b[0-9a-f]{8,64}\b")
LEDGER = re.compile(r"ledger:(\d{3})(?:-(\d{3}))?")
ITEMS = re.compile(r"\b([A-Z][A-Z0-9]*)-(\d{2,4})(?:\.\.(\d{2,4}))?\b")
SECTION = re.compile(r"^(§ \d+(?:/[A-Z])?)")


class Refuse(Exception):
    pass


def sha(b):
    return hashlib.sha256(b).hexdigest()


def guard(p):
    q = os.path.abspath(p).replace(os.sep, "/")
    for s in SEALED:
        if s in q:
            raise Refuse(f"sealed or forbidden path: {p}")
    return p


def section_of(unit):
    m = SECTION.match(unit or "")
    return m.group(1) if m else None


def bare_carrier(c, instrument):
    c = (c or "").strip()
    return c[len(instrument):].strip() if instrument and c.startswith(instrument) else c


# ---- 1. inspection logs ---------------------------------------------------------------------

def log_dirs(data):
    p23 = os.path.join(data, "eval", "a3", "p23")
    return sorted(d for d in os.listdir(p23) if d != "heldout" and os.path.isdir(os.path.join(p23, d)))


def read_lines(path):
    """[(1-based number, exact bytes without the newline)] of the non-blank lines"""
    out = []
    with open(guard(path), "rb") as f:
        for n, raw in enumerate(f.read().split(b"\n"), 1):
            if raw.strip():
                out.append((n, raw))
    return out


def expand_ids(ids):
    """event id patterns -> (prefixes, ledger numbers)"""
    pre, led = [], []
    for i in ids:
        m = re.fullmatch(r"ledger:(\d{3})(?:-(\d{3}))?", i)
        if m:
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            if b < a:
                raise Refuse(f"bad ledger range {i}")
            led += [f"ledger:{k:03d}" for k in range(a, b + 1)]
        elif re.fullmatch(r"[0-9a-f]{8,64}", i):
            pre.append(i)
        else:
            raise Refuse(f"not an event id pattern: {i}")
    return pre, led


def ev_units(e):
    t = e.get("targets") if e.get("targets") is not None else ([e["target"]] if e.get("target") else [])
    out = []
    for x in t:
        if isinstance(x, dict):
            out += [x.get("from"), x.get("to")]
        else:
            out.append(x)
    return [u for u in out if u]


def resolve_events(data, ref):
    path = guard(os.path.join(data, ref["file"]))
    evs = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    pre, led = expand_ids(ref["ids"])
    hit, missing = [], []
    for p in pre:
        m = [e for e in evs if e["id"].startswith(p)]
        (hit.extend(m) if m else missing.append(p))
    for k in led:
        m = [e for e in evs if e["id"] == k or e["id"].startswith(k + ":")]
        (hit.extend(m) if m else missing.append(k))
    if missing:
        return None, f"{ref['file']}: no event for {missing}"
    units, carriers, shared = set(), set(), set()
    keys = set()
    for e in hit:
        units |= set(ev_units(e))
        c = (e.get("provenance") or {}).get("carrier")
        if c:
            carriers.add((e["instrument"], bare_carrier(c, e["instrument"])))
        keys.add((e.get("instrument"), e.get("instruction")))
    for e in evs:
        if (e.get("instrument"), e.get("instruction")) in keys:
            shared |= set(ev_units(e))
    return {"units": units, "carriers": carriers, "shared": shared, "pages": set(), "events": len(hit)}, None


def resolve_packet(data, ref):
    o = json.load(open(guard(os.path.join(data, ref["file"])), encoding="utf-8"))
    items = {it.get("item"): it for it in o.get("items", [])}
    missing = [i for i in ref["items"] if i not in items]
    if missing:
        return None, f"{ref['file']}: no item {missing}"
    led = o.get("ledger_entries", [])
    every = {it["unit"] for it in items.values() if it.get("unit")} | {e["mt_unit"] for e in led if e.get("mt_unit")}
    units = set()
    for i in ref["items"]:
        units |= {items[i]["unit"]} if items[i].get("unit") else every
    carriers = {(e["instrument"], bare_carrier(e["carrier"], e["instrument"])) for e in led}
    pages = {(os.path.basename(e["pdf"])[:-4], int(e["pdf_page"])) for e in led if e.get("pdf")}
    if o.get("base_pdf"):
        pages.add((os.path.basename(o["base_pdf"])[:-4], int(o["base_pdf_page"])))
    return {"units": units, "carriers": carriers, "shared": units | {e["mt_unit"] for e in led if e.get("mt_unit")},
            "pages": pages, "events": 0}, None


def resolve_code(_data, ref):
    bad = [p for p in ref["paths"] if not p.startswith(CODE_ROOTS) or ".." in p]
    if bad or not ref["paths"]:
        return None, f"not repository source paths: {bad}"
    return {"units": set(), "carriers": set(), "shared": set(), "pages": set(), "events": 0}, None


RESOLVERS = {"events": resolve_events, "packet": resolve_packet, "code": resolve_code}


def named_tokens(text):
    """event ids, ledger numbers and packet items named in an original line's text"""
    hexes = set(HEX.findall(text))
    led = set()
    for m in LEDGER.finditer(text):
        a, b = int(m.group(1)), int(m.group(2) or m.group(1))
        led |= {f"ledger:{k:03d}" for k in range(a, b + 1)}
    # "ledger:053, 208, 242-245": the numbers that follow a ledger: list
    for m in re.finditer(r"ledger:((?:\d{3}(?:-\d{3})?)(?:,\s*\d{3}(?:-\d{3})?)*)", text):
        for part in re.split(r",\s*", m.group(1)):
            a, _, b = part.partition("-")
            led |= {f"ledger:{k:03d}" for k in range(int(a), int(b or a) + 1)}
    items = set()
    for m in ITEMS.finditer(text):
        if m.group(1) in ("TV", "R", "H"):
            continue
        a, b = int(m.group(2)), int(m.group(3) or m.group(2))
        w = len(m.group(2))
        items |= {f"{m.group(1)}-{k:0{w}d}" for k in range(a, b + 1)}
    return hexes, led, items


def covered(text, refs):
    hexes, led, items = named_tokens(text)
    rp, rl, ri = set(), set(), set()
    for r in refs:
        if r["kind"] == "events":
            p, l2 = expand_ids(r["ids"])
            rp |= set(p)
            rl |= set(l2)
        elif r["kind"] == "packet":
            ri |= set(r["items"])
    miss = [h for h in hexes if not any(h.startswith(p) or p.startswith(h) for p in rp)]
    miss += sorted(led - rl) + sorted(items - ri)
    return miss


def resolve_logs(data):
    """every inspection log line, resolved or refused; returns (entries, digests)"""
    p23 = os.path.join(data, "eval", "a3", "p23")
    logs, sups, digests = {}, [], {}
    for d in log_dirs(data):
        for name in ("inspected.jsonl", "inspected.supplement.jsonl"):
            p = os.path.join(p23, d, name)
            if os.path.isfile(p):
                rel = f"eval/a3/p23/{d}/{name}"
                digests[rel] = sha(open(p, "rb").read())
                (logs.__setitem__(rel, read_lines(p)) if name == "inspected.jsonl" else
                 sups.extend((rel, n, json.loads(raw)) for n, raw in read_lines(p)))
    return resolve(data, logs, sups), digests


def resolve(data, logs, sups):
    by_sha = {}
    for rel, n, s in sups:
        b = s.get("binds") or {}
        if not b.get("sha256") or not b.get("log"):
            raise Refuse(f"{rel}:{n}: a supplemental entry without a binding")
        by_sha.setdefault((b["log"], b["sha256"]), []).append((rel, n, s))
    entries, used = [], set()
    for rel, lines in sorted(logs.items()):
        for n, raw in lines:
            h = sha(raw)
            r = json.loads(raw)
            base = {"log": rel, "line": n, "sha256": h}
            if all(r.get(k) for k in COMPLETE) and "carrier" in r:
                car = [[r["instrument"], bare_carrier(r["carrier"], r["instrument"])]] if r["carrier"] else []
                entries.append(dict(base, status="complete", units=[r["unit"]], sections=[r["section"]],
                                    shared=[], carriers=car, pages=[]))
                continue
            bound = by_sha.get((rel, h), [])
            if len(bound) != 1:
                raise Refuse(f"{rel}:{n}: incomplete entry with {len(bound)} supplemental bindings (sha256 {h})")
            srel, sn, s = bound[0]
            used.add((rel, h))
            if s["binds"].get("line") not in (None, n):
                raise Refuse(f"{srel}:{sn}: binds line {s['binds'].get('line')}, but the digest is line {n}'s")
            text = " ".join(str(v) for v in r.values())
            miss = covered(text, s.get("refs", []))
            if miss:
                raise Refuse(f"{rel}:{n}: unresolved: the original names {miss}, which no reference covers")
            acc = {"units": set(), "carriers": set(), "shared": set(), "pages": set()}
            for ref in s.get("refs", []):
                if ref.get("kind") not in RESOLVERS:
                    raise Refuse(f"{srel}:{sn}: unknown reference kind {ref.get('kind')}")
                got, why = RESOLVERS[ref["kind"]](data, ref)
                if got is None:
                    raise Refuse(f"{rel}:{n}: unresolved: {why}")
                for k in acc:
                    acc[k] |= got[k]
            if not s.get("refs"):
                raise Refuse(f"{rel}:{n}: unresolved: the supplemental entry names no reference")
            secs = sorted({section_of(u) for u in acc["units"] | acc["shared"]} - {None})
            entries.append(dict(base, status="supplemented", supplement=f"{srel}:{sn}", units=sorted(acc["units"]),
                                sections=secs, shared=sorted(acc["shared"] - acc["units"]),
                                carriers=sorted(list(c) for c in acc["carriers"]), pages=sorted(list(p) for p in acc["pages"])))
    orphans = [k for k in by_sha if k not in used]
    if orphans:
        raise Refuse(f"supplemental entries bound to no original line: {orphans}")
    return entries


def summary(entries):
    P = {u for e in entries for u in e["units"]}
    S = {s for e in entries for s in e["sections"]}
    I = {u for e in entries for u in e["shared"]} - P
    return {"lines": len(entries), "complete": sum(e["status"] == "complete" for e in entries),
            "supplemented": sum(e["status"] == "supplemented" for e in entries),
            "provisions": len(P), "sections": len(S), "shared_instruction_only": len(I)}


# ---- 2. A2c.6 re-adjudication pages ---------------------------------------------------------

def norm(s):
    s = s.replace("õ", "ő").replace("Õ", "Ő").replace("û", "ű").replace("Û", "Ű")
    out, idx = [], []
    for i, ch in enumerate(s):
        if ch.isalnum():
            out.append(ch.lower())
            idx.append(i)
    return "".join(out), idx


class Issue:
    def __init__(self, path):
        self.raw = open(guard(path), "rb").read()
        self.text = self.raw.decode("utf-8")
        self.n, self.idx = norm(self.text)
        self.ffb = [i for i, c in enumerate(self.raw) if c == 12]
        self.ffc = [i for i, c in enumerate(self.text) if c == "\f"]
        self.pages = len(self.ffc) + 1

    def page_of_byte(self, b):
        return 1 + bisect.bisect_right(self.ffb, b - 1) if b > 0 else 1

    def page_of_char(self, c):
        return 1 + bisect.bisect_right(self.ffc, c - 1) if c > 0 else 1

    def find(self, frag, minlen=40):
        """(first char, last char) of the unique normalized occurrence, or None"""
        f, _ = norm(frag)
        if len(f) < minlen:
            return None
        k = self.n.find(f)
        if k < 0 or self.n.find(f, k + 1) >= 0:
            return None
        return self.idx[k], self.idx[k + len(f) - 1]


def span_text(path, span):
    """the span as characters, else as bytes (the packets do not say which)"""
    b = open(guard(path), "rb").read()
    t = b.decode("utf-8")
    return [t[span[0]:span[1]], b[span[0]:span[1]].decode("utf-8", "ignore")]


def instrument_range(I, view_text, index_row):
    """(first page, last page, method) of the instrument in the issue"""
    if index_row is not None:
        return I.page_of_byte(index_row["start"]), I.page_of_byte(max(index_row["start"], index_row["end"] - 1)), "index"
    lo = hi = None
    for w in (400, 200, 120):
        for k in range(0, min(len(view_text), 4000), w):
            a = I.find(view_text[k:k + w])
            if a:
                lo = I.page_of_char(a[0]) - (1 if k else 0)
                break
        if lo:
            break
    for w in (400, 200, 120):
        for k in range(len(view_text), max(0, len(view_text) - 4000), -w):
            a = I.find(view_text[max(0, k - w):k])
            if a:
                hi = I.page_of_char(a[1]) + (1 if k < len(view_text) else 0)
                break
        if hi:
            break
    if lo and hi and lo <= hi:
        return max(1, lo), min(I.pages, hi), "anchors"
    return None


def readjudication_pages(data):
    """per packet: issue, instrument, carrier page (or None), excluded pages and method; reads
    only identifier and span fields of packets.json and packets-d.json"""
    base = guard(os.path.join(data, "eval", "a2c6", "readjudication"))
    idx = {}
    for p in (os.path.join(data, "eval", "a2c6", "devq", "views", "mk", "instruments", "index.jsonl"),
              os.path.join(data, "eval", "a2c5", "stage5", "views", "mk", "instruments", "index.jsonl")):
        for ln in open(p, encoding="utf-8"):
            r = json.loads(ln)
            if "start" in r and r.get("issue_text", "").endswith(f"mk/text-raw/{r['issue']}.txt"):
                idx.setdefault((r["key"], r["issue"]), r)
    packets = {}
    for f in ("packets.json", "packets-d.json"):
        for p in json.load(open(os.path.join(base, f), encoding="utf-8")):
            srcs = [(p["record_as_audited"]["file"], p["source"]["file"], p["record_as_audited"].get("carrier_span"))]
            srcs += [(c["record"]["file"], c["source"]["file"], c["record"].get("carrier_span")) for c in p.get("current_records", [])]
            packets[p["packet"]] = {"instrument": p["instrument"], "sources": srcs}
    issues, out = {}, {}
    for pid, p in sorted(packets.items()):
        rows = []
        for vf, src, cs in p["sources"]:
            iss = vf.split("/")[0]
            if iss not in issues:
                issues[iss] = Issue(os.path.join(data, "mk", "text-raw", iss + ".txt"))
            I = issues[iss]
            src = src if os.path.isabs(src) else os.path.join(data, src)
            view = open(guard(src), encoding="utf-8").read()
            rng = instrument_range(I, view, idx.get((p["instrument"], iss)))
            cpage = None
            if cs:
                for t in span_text(src, cs):
                    a = I.find(t)
                    if a:
                        cpage = I.page_of_char(a[0]), I.page_of_char(a[1])
                        break
            if rng is None:
                pages, method = list(range(1, I.pages + 1)), "whole issue (instrument range not reconstructed)"
            else:
                pages, method = list(range(rng[0], rng[1] + 1)), "instrument " + rng[2]
            if cpage and rng and not (rng[0] <= cpage[0] and cpage[1] <= rng[1]):
                pages = sorted(set(pages) | set(range(cpage[0], cpage[1] + 1)))
                method += " + carrier outside the range"
            rows.append({"issue": iss, "pages": pages, "method": method,
                         "carrier_pages": list(cpage) if cpage else None})
        out[pid] = {"instrument": p["instrument"], "sources": rows}
    return out


def readjudication_page_set(rp):
    """{issue: sorted pages} and its SHA-256 (canonical JSON, as E6)"""
    by = {}
    for p in rp.values():
        for r in p["sources"]:
            by.setdefault(r["issue"], set()).update(r["pages"])
    canon = {k: sorted(v) for k, v in by.items()}
    return canon, sha(json.dumps(canon, sort_keys=True, separators=(",", ":")).encode())


def readjudication_summary(rp):
    by = {}
    for pid, p in rp.items():
        for r in p["sources"]:
            by.setdefault(r["issue"], set()).update(r["pages"])
    meth = {}
    for p in rp.values():
        for r in p["sources"]:
            k = r["method"].split(" +")[0]
            meth[k] = meth.get(k, 0) + 1
    return {"packets": len(rp), "sources": sum(len(p["sources"]) for p in rp.values()),
            "carrier_page_found": sum(1 for p in rp.values() for r in p["sources"] if r["carrier_pages"]),
            "methods": meth, "issues": len(by), "pages": sum(len(v) for v in by.values()),
            "pages_by_issue": {k: sorted(v) for k, v in sorted(by.items())}}


# ---- report ---------------------------------------------------------------------------------

def cmd_report(a):
    data = guard(a.data)
    entries, digests = resolve_logs(data)
    rp = readjudication_pages(data)
    rep = {"logs": {"digests": digests, "summary": summary(entries), "entries": entries},
           "readjudication": {"packets": rp, "summary": readjudication_summary(rp)}}
    os.makedirs(guard(a.out), exist_ok=True)
    with open(os.path.join(a.out, "exposure.json"), "w", encoding="utf-8") as f:
        json.dump(rep, f, ensure_ascii=False, indent=1, sort_keys=True)
    s = dict(rep["readjudication"]["summary"])
    s.pop("pages_by_issue")
    print(json.dumps({"logs": rep["logs"]["summary"], "readjudication": s}, ensure_ascii=False))


# ---- self-test ------------------------------------------------------------------------------

def self_test():
    with tempfile.TemporaryDirectory() as d:
        p23 = os.path.join(d, "eval", "a3", "p23")
        for sub in ("x", "y", "run", "heldout"):
            os.makedirs(os.path.join(p23, sub))
        evs = [{"id": "aaaa1111bbbb", "instrument": "TV/2099/1", "instruction": "i1", "targets": ["§ 9 (3)"],
                "provenance": {"carrier": "TV/2099/1 § 4"}},
               {"id": "cccc2222dddd", "instrument": "TV/2099/1", "instruction": "i1", "targets": ["§ 12 (1) a)"],
                "provenance": {"carrier": "TV/2099/1 § 4"}},
               {"id": "ledger:007", "instrument": "TV/2099/2", "instruction": "j", "target": "§ 20",
                "provenance": {"carrier": "§ 1"}},
               {"id": "ledger:008:s2", "instrument": "TV/2099/2", "instruction": "k", "target": "§ 21 (2)",
                "provenance": {"carrier": "§ 2"}}]
        with open(os.path.join(p23, "run", "events.jsonl"), "w") as f:
            f.write("\n".join(json.dumps(e) for e in evs) + "\n")
        json.dump({"items": [{"item": "Q-00", "unit": "§ 30 (1)"}, {"item": "Q-01"}],
                   "ledger_entries": [{"instrument": "TV/2099/3", "carrier": "§ 5", "mt_unit": "§ 31", "pdf": "mk/pdf/2099-003.pdf", "pdf_page": 4}],
                   "base_pdf": "mk/pdf/2012-002.pdf", "base_pdf_page": 9}, open(os.path.join(p23, "x", "pk.json"), "w"))
        complete = '{"unit": "§ 1", "section": "§ 1", "instrument": "TV/2099/9", "carrier": "§ 3", "why": "w"}'
        based = '{"unit": "§ 2", "section": "§ 2", "instrument": "Mt. base", "carrier": "", "why": "w"}'
        orig = ['{"what": "events aaaa1111 in run; ledger:007-008", "date": "d"}',
                '{"what": "reader answers Q-00..01", "date": "d"}',
                '{"what": "src/apply/apply.c", "finding": "f", "date": "d"}']
        log = os.path.join(p23, "x", "inspected.jsonl")
        open(log, "w").write("\n".join([complete, based] + orig) + "\n")
        R = "eval/a3/p23/x/inspected.jsonl"
        sups = [{"binds": {"log": R, "line": 3, "sha256": sha(orig[0].encode())},
                 "refs": [{"kind": "events", "file": "eval/a3/p23/run/events.jsonl", "ids": ["aaaa1111", "ledger:007-008"]}]},
                {"binds": {"log": R, "line": 4, "sha256": sha(orig[1].encode())},
                 "refs": [{"kind": "packet", "file": "eval/a3/p23/x/pk.json", "items": ["Q-00", "Q-01"]}]},
                {"binds": {"log": R, "line": 5, "sha256": sha(orig[2].encode())},
                 "refs": [{"kind": "code", "paths": ["src/apply/apply.c"]}]}]
        sp = os.path.join(p23, "y", "inspected.supplement.jsonl")

        def write_sups(ss):
            open(sp, "w").write("\n".join(json.dumps(s) for s in ss) + "\n")

        def refused(why):
            try:
                resolve_logs(d)
            except Refuse:
                return
            raise AssertionError(why)
        write_sups(sups)
        entries, dg = resolve_logs(d)
        assert [e["status"] for e in entries] == ["complete", "complete", "supplemented", "supplemented", "supplemented"]
        assert entries[1]["carriers"] == [] and entries[0]["carriers"] == [["TV/2099/9", "§ 3"]]
        e1 = entries[2]
        assert e1["units"] == ["§ 20", "§ 21 (2)", "§ 9 (3)"], e1
        # shared instruction: § 12 (1) a) is amended by the same instruction as § 9 (3)
        assert e1["shared"] == ["§ 12 (1) a)"] and e1["sections"] == ["§ 12", "§ 20", "§ 21", "§ 9"], e1
        assert ["TV/2099/1", "§ 4"] in e1["carriers"] and ["TV/2099/2", "§ 1"] in e1["carriers"]
        e2 = entries[3]
        # an item without a unit exposes every unit of the packet
        assert e2["units"] == ["§ 30 (1)", "§ 31"] and ["2099-003", 4] in e2["pages"] and ["2012-002", 9] in e2["pages"], e2
        assert entries[4]["units"] == [] and summary(entries)["supplemented"] == 3
        assert "eval/a3/p23/heldout/inspected.jsonl" not in dg
        # negative control 1: a tampered original (one byte) no longer matches its binding
        open(log, "w").write("\n".join([complete, based, orig[0].replace("run", "rux")] + orig[1:]) + "\n")
        refused("a tampered original was accepted")
        open(log, "w").write("\n".join([complete, based] + orig) + "\n")
        # negative control 2: a missing binding (the entry has none; or the line has none)
        write_sups([dict(sups[0], binds={})] + sups[1:])
        refused("a supplemental entry without a binding was accepted")
        write_sups(sups[1:])
        refused("an incomplete line without a supplemental entry was accepted")
        # negative control 3: an unresolved entry (an event that does not exist; a named id not covered)
        write_sups([dict(sups[0], refs=[{"kind": "events", "file": "eval/a3/p23/run/events.jsonl", "ids": ["eeee9999", "ledger:007-008"]}])] + sups[1:])
        refused("an unresolved event reference was accepted")
        write_sups([dict(sups[0], refs=[{"kind": "events", "file": "eval/a3/p23/run/events.jsonl", "ids": ["aaaa1111", "eeee9999", "ledger:007-008"]}])] + sups[1:])
        refused("a reference to a missing event was accepted beside covering ones")
        write_sups([dict(sups[0], refs=[{"kind": "events", "file": "eval/a3/p23/run/events.jsonl", "ids": ["aaaa1111", "ledger:007"]}])] + sups[1:])
        refused("a ledger record named by the original but not referenced was accepted")
        write_sups(sups[:1] + [dict(sups[1], refs=[{"kind": "packet", "file": "eval/a3/p23/x/pk.json", "items": ["Q-00"]}])] + sups[2:])
        refused("a packet item named by the original but not referenced was accepted")
        write_sups(sups[:2] + [dict(sups[2], refs=[{"kind": "code", "paths": ["../data/x.txt"]}])])
        refused("a non-source path was accepted as code")
        write_sups(sups + [dict(sups[0], binds={"log": R, "line": 9, "sha256": "0" * 64})])
        refused("an orphan supplemental entry was accepted")
        write_sups(sups + [sups[0]])
        refused("two bindings of one line were accepted")
        write_sups([dict(sups[0], refs=[])] + sups[1:])
        refused("a supplemental entry without references was accepted")
        # a line missing its section is incomplete, whatever else it names
        open(log, "w").write("\n".join([complete.replace('"section": "§ 1", ', ""), based] + orig) + "\n")
        write_sups(sups)
        refused("a line without a section was accepted")
        open(log, "w").write("\n".join([complete, based] + orig) + "\n")
        assert resolve_logs(d)[0] == entries
        # the sealed path is never read
        try:
            guard(os.path.join(p23, "heldout", "inspected.jsonl"))
            raise AssertionError("the sealed path was accepted")
        except Refuse:
            pass
    assert named_tokens("events c288449e (x), ledger:053, 208, 242-245")[1] == {"ledger:053", "ledger:208", "ledger:242", "ledger:243", "ledger:244", "ledger:245"}
    assert named_tokens("answers S99-00..16")[2] == {f"S99-{k:02d}" for k in range(17)}
    # page reconstruction: form feeds, unique normalized anchors, byte and char offsets
    with tempfile.TemporaryDirectory() as d:
        txt = ("Első oldal fejléce és sok más szöveg itt\n" * 3 + "\f" + "A Kormány rendelete kezdődik itt, ez a második oldal szövege, árvíztűrő\n" * 2
               + "\f" + "A harmadik oldalon a hatályba lépésről szóló rendelkezés áll, végül a\nmásodik mondat.\n" + "\f" + "negyedik oldal\n")
        p = os.path.join(d, "i.txt")
        open(p, "w", encoding="utf-8").write(txt)
        I = Issue(p)
        assert I.pages == 4
        b2 = txt.encode().index("A Kormány".encode())
        assert I.page_of_byte(b2) == 2 and I.page_of_char(txt.index("A harmadik")) == 3
        assert I.find("hatályba   lépésről szóló rendelkezés áll, végül a második mondat") is not None
        assert I.find("ez a második oldal szövege") is None  # too short and repeated
        view = txt[txt.index("A Kormány"):txt.index("negyedik")].replace("\f", "")
        assert instrument_range(I, view, None)[:2] == (2, 3), instrument_range(I, view, None)
        assert instrument_range(I, view, {"start": b2, "end": len(txt.encode())}) == (2, 4, "index")
        assert instrument_range(I, "semmi ilyen szöveg nincs ebben a kiadásban sehol sem, tényleg nincs", None) is None
    # an anchor found only after the view's start widens the range by a page (conservative)
    with tempfile.TemporaryDirectory() as d:
        pages = [" ".join(f"lap{p}szó{i}" for i in range(120)) for p in range(1, 5)]
        p = os.path.join(d, "j.txt")
        open(p, "w", encoding="utf-8").write("\f".join(pages) + "\f")
        J = Issue(p)
        view = "ismeretlen bevezető " * 40 + pages[1] + " " + pages[2]
        assert instrument_range(J, view, None) == (1, 3, "anchors"), instrument_range(J, view, None)
    print("mt_p23_exposure self-test: ok")


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--self-test":
        self_test()
        return 0
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--data", required=True)
    r.add_argument("--out", required=True)
    a = ap.parse_args()
    try:
        cmd_report(a)
    except Refuse as e:
        print(f"refused: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
