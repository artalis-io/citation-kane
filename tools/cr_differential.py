#!/usr/bin/env python3
"""The carriage-return differential (A2c.5): what the undeclared newline normalisation changed.

Usage: cr_differential.py [--data DIR] [--out DIR] [--jobs N] [ISSUE ...]

mk_text.py --respace read source_text with universal newlines, so every carriage return
became a line feed in repaired_text (mk/text-raw) before the recorded spaces were inserted
(tools/extraction_receipt.py declares the step). This runs every issue whose source_text
has a carriage return and a repair map (312, 2026-12-16) in four variants:

  source    source_text as extracted, carriage returns kept, no spaces inserted
  newline   source_text with only the newline normalisation
  spaces    source_text with only the recorded spaces (carriage returns kept)
  repaired  repaired_text, both steps: the production text

and puts each variant through the whole pipeline at this commit:
  - the boundary verifier (build/ingest-dump): headings, regions, evidence;
  - the splitter (tools/mk_instruments.py): instruments and their bodies;
  - the segmenter (build/segment-dump): every provision's address and extent;
  - the amendment parser (build/amend-dump): records, their targets, texts and
    commencement.

Offsets differ between variants (spaces are inserted, a CRLF would shrink), so every
extent is compared in a variant-independent coordinate: the number of non-whitespace
characters before it. Every difference is listed and classified; nothing is sampled.

Comparisons: source/newline and spaces/repaired (the newline step alone, before and after
the spaces), newline/repaired (the spaces alone), source/repaired (both).

Anchor: the repaired variant's instrument files must be byte-identical to the archive's
mk/instruments, so the experiment reproduces production.

Writes OUT (default DIR/eval/a2c5/cr-differential): the variants' texts and outputs, and
differential.json. Nothing enters Git. Python standard library only.

--views (A2c.6 A7): the same four variants through the current pipeline instead of the
splitter: the boundary verifier (build/ingest-dump: the partition, and every established
instrument region's view, --views), then the kernel on each region's view and its
qualification under policy 2 (build/amend-dump --region R KEY DATE TEXT, which partitions
the variant's text itself, derives the region's source conditions and qualifies; the
receipt's conditions, which only the production text has, are passed as 0 to every
variant; without witnesses a record is at most structurally verified). Regions keyed only
by a printed designation ("D:…") are not read, as in tools/view_run.py. Compared in the
same variant-independent coordinate, for every pair, nothing sampled:

  partition  every region (visible start and end, class, key, evidence, why);
  views      every established region's view: byte-identical, identical but for ASCII
             spaces, or different otherwise;
  records    matched by instrument, carrier, operation and targets (in order of
             occurrence): every field the kernel reports, the rendered payloads (old, new,
             opening, closing and stated texts), the new text's raw view bytes, the
             carrier's visible extent, and the verdict (level, reasons, every reason).

Each difference is explained by the recorded space repair only when the pair differs by
it (newline/repaired, source/repaired) and a recorded inserted space lies inside the
difference's visible extent (the region, or the record's carrier); a view or payload
difference must also vanish when ASCII spaces are removed. The pairs that differ only by
the newline step (source/newline, spaces/repaired) explain nothing: there every difference
is unexplained.

Gate (design § 3, A7): (1) no record qualified (structurally verified or above) on one
variant with different payload bytes, or no counterpart, on another; (2) every difference
explained by the recorded space repair. Both are reported per pair, with every violation.
Gate 1 is reported literally over every pair and over the pairs the carriage-return step
alone separates; on the space pairs its violations are the space repair's own, each of
which gate 2 must explain. The exit status is 1 when gate 1 fails on the carriage-return
pairs or gate 2 fails anywhere. Writes OUT (default DIR/eval/a2c6/cr-differential-views):
the variants' texts, partitions, views and records, and differential.json.
"""
import argparse
import collections
import concurrent.futures as cf
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VARIANTS = ("source", "newline", "spaces", "repaired")
PAIRS = (("source", "newline"), ("spaces", "repaired"), ("newline", "repaired"), ("source", "repaired"))
WS = set(" \t\n\r\f\v            "
         "  　")
RECORD_FIELDS = ("support", "refusal", "commences", "executes", "old_text", "new_text", "within",
                 "scope", "source_annex", "after", "stated_result", "incomplete")


def visible_map(b: bytes):
    """byte offset -> non-whitespace characters before it (an array over len+1 offsets)."""
    t = b.decode("utf-8", errors="replace")
    vis = [0] * (len(b) + 1)
    pos, n = 0, 0
    for ch in t:
        w = len(ch.encode("utf-8", errors="replace")) if ch != "�" else 1
        for k in range(w):
            if pos + k <= len(b):
                vis[pos + k] = n
        pos += w
        if ch not in WS:
            n += 1
    for k in range(pos, len(b) + 1):
        vis[k] = n
    return vis


def squash(s):
    return None if s is None else "".join(ch for ch in s if ch not in WS)


def build_variants(data, out, issues):
    mk = data / "mk"
    for v in VARIANTS:
        (out / v / "mk" / "text-raw").mkdir(parents=True, exist_ok=True)
    notes = {}
    for issue in issues:
        src = (mk / "text-source" / f"{issue}.txt").read_bytes()
        rep = (mk / "text-raw" / f"{issue}.txt").read_bytes()
        m = json.loads((mk / "text-repair" / f"{issue}.json").read_text(encoding="utf-8"))
        spaces = m.get("inserted_spaces_at", [])
        text = src.decode("utf-8")
        norm = text.replace("\r\n", "\n").replace("\r", "\n")
        if "\r\n" in text:  # offsets refer to the normalised text: CRLF would shift them
            sys.exit(f"cr_differential: {issue} has CRLF; offsets cannot be mapped")

        def insert(t):
            parts, last = [], 0
            for i in spaces:
                parts.append(t[last:i])
                parts.append(" ")
                last = i
            parts.append(t[last:])
            return "".join(parts)

        texts = {"source": src, "newline": norm.encode("utf-8"), "spaces": insert(text).encode("utf-8"),
                 "repaired": rep}
        if insert(norm).encode("utf-8") != rep:
            sys.exit(f"cr_differential: {issue}: repaired_text is not the declared transformations")
        for v in VARIANTS:
            (out / v / "mk" / "text-raw" / f"{issue}.txt").write_bytes(texts[v])
        notes[issue] = {"carriage_returns": text.count("\r"), "inserted_spaces": len(spaces)}
    return notes


def run_ingest(out, v, issues):
    paths = [str(out / v / "mk" / "text-raw" / f"{i}.txt") for i in issues]
    res = {}
    for k in range(0, len(paths), 100):
        r = subprocess.run([str(ROOT / "build" / "ingest-dump")] + paths[k:k + 100], capture_output=True,
                           check=False)
        if r.returncode != 0:
            sys.exit(f"cr_differential: ingest-dump failed: {r.stderr.decode(errors='replace')[:400]}")
        for line in r.stdout.decode("utf-8").splitlines():
            x = json.loads(line)
            res[Path(x["file"]).stem] = x
    return res


def run_splitter(out, v, issues):
    r = subprocess.run([sys.executable, "-I", str(ROOT / "tools" / "mk_instruments.py"), "--data", str(out / v),
                        "--scanner", str(ROOT / "build" / "cik-scan")] + list(issues),
                       capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    if r.returncode != 0:
        sys.exit(f"cr_differential: mk_instruments failed: {r.stderr[:400]}")
    idx = [json.loads(l) for l in open(out / v / "mk" / "instruments" / "index.jsonl", encoding="utf-8")]
    return idx


def dump_one(tool, args):
    r = subprocess.run([str(ROOT / "build" / tool)] + args, capture_output=True, check=False)
    return r.returncode, r.stdout.decode("utf-8", errors="replace")


def run_downstream(out, v, idx, jobs):
    base = out / v / "mk" / "instruments"
    units, records, failures = {}, {}, []
    with cf.ThreadPoolExecutor(jobs) as ex:
        fs = {}
        for r in idx:
            if not r.get("key"):
                continue
            p = str(base / r["file"])
            fs[ex.submit(dump_one, "segment-dump", [r["key"], p])] = ("seg", r)
            fs[ex.submit(dump_one, "amend-dump", ["--baseline", r["key"], r["date"] or "", p])] = ("amd", r)
        for f in cf.as_completed(fs):
            kind, r = fs[f]
            rc, so = f.result()
            if rc != 0:
                failures.append([kind, r["file"], rc])
                continue
            lines = [json.loads(l) for l in so.splitlines() if l.strip()]
            (units if kind == "seg" else records)[r["file"]] = lines
    with open(out / v / "records.jsonl", "w", encoding="utf-8") as f:
        for file in sorted(records):
            for x in records[file]:
                f.write(json.dumps({**x, "file": file}, ensure_ascii=False) + "\n")
    return units, records, failures


def partition_view(x, vis):
    regs = []
    for s, e, cls, key, ev, why, page in x["regions"]:
        regs.append((vis[s], vis[e], cls, key, ev, why))
    return regs


def compare_partitions(a, b, va, vb):
    """Regions as (vis_start, vis_end, class, key, evidence, why); whitespace-only regions
    (empty in the visible coordinate) are ignored."""
    ra = [r for r in partition_view(a, va) if r[1] > r[0]]
    rb = [r for r in partition_view(b, vb) if r[1] > r[0]]
    if ra == rb:
        return []
    diffs = []
    sa, sb = set(ra), set(rb)
    for r in ra:
        if r not in sb:
            diffs.append({"side": "a", "region": list(r)})
    for r in rb:
        if r not in sa:
            diffs.append({"side": "b", "region": list(r)})
    return diffs


def instrument_view(idx, base):
    """per issue: [(key, heading, body without whitespace digest)]"""
    out = collections.defaultdict(list)
    for r in idx:
        body = (base / r["file"]).read_text(encoding="utf-8")
        out[r["issue"]].append((r["key"], r["heading"], r["file"],
                                hashlib.sha256(squash(body).encode()).hexdigest()[:16]))
    return out


def unit_view(lines, vis):
    return [(u["kind"], u.get("label"), u.get("address"), vis[u["start"]], vis[u["end"]]) for u in lines]


def record_key(x, vis):
    return (x.get("carrier"), x.get("operation"),
            json.dumps(x.get("targets") or [], ensure_ascii=False, sort_keys=True))


def record_fields(x):
    d = {}
    for f in RECORD_FIELDS:
        v = x.get(f)
        d[f] = v
    return d


def compare_records(ra, rb):
    """Records matched by carrier, operation and targets. A difference in a text field
    that vanishes when whitespace is removed is classified text_whitespace; any other is
    text_content."""
    def group(rs):
        g = collections.defaultdict(list)
        for x in rs:
            if "operation" in x:
                g[record_key(x, None)].append(x)
            elif "event" in x:
                g[("event", json.dumps(x["event"], ensure_ascii=False, sort_keys=True), "")].append(x)
        return g
    ga, gb = group(ra), group(rb)
    diffs = []
    for k in sorted(ga.keys() | gb.keys(), key=lambda k: json.dumps(k, ensure_ascii=False)):
        xa, xb = ga.get(k, []), gb.get(k, [])
        for i in range(max(len(xa), len(xb))):
            x = xa[i] if i < len(xa) else None
            y = xb[i] if i < len(xb) else None
            if x is None or y is None:
                z = x or y
                diffs.append({"kind": "only_a" if y is None else "only_b", "carrier": k[0], "operation": k[1],
                              "targets": k[2], "support": z.get("support")})
                continue
            if "event" in x:
                continue
            for f in RECORD_FIELDS:
                if x.get(f) != y.get(f):
                    if f in ("old_text", "new_text", "stated_result", "after") and \
                            squash(json.dumps(x.get(f), ensure_ascii=False)) == \
                            squash(json.dumps(y.get(f), ensure_ascii=False)):
                        cls = "text_whitespace"
                    else:
                        cls = f
                    diffs.append({"kind": "field", "field": f, "class": cls, "carrier": k[0],
                                  "operation": k[1], "targets": k[2], "support_a": x.get("support"),
                                  "support_b": y.get("support"), "a": x.get(f), "b": y.get(f)})
    return diffs


# ---- --views: the current pipeline (A2c.6 A7) ------------------------------------------------

SPACE_PAIRS = {("newline", "repaired"), ("source", "repaired")}  # the pairs the space repair separates
TEXT_FIELDS = ("old_text", "new_text", "opening", "closing", "stated_result")
VIEW_RECORD_FIELDS = RECORD_FIELDS + ("opening", "closing", "sentences", "instruction_acts_on",
                                      "group_incomplete", "acceptance", "verify", "verify_instrument",
                                      "source", "scope", "self_reference", "corrected")
QUALIFIED = ("structurally_verified", "identity_verified", "qualified_for_application")


def inserted_visible(data, issue):
    """The visible coordinate of every recorded inserted space (the same in every variant)."""
    m = json.loads((data / "mk" / "text-repair" / f"{issue}.json").read_text(encoding="utf-8"))
    at = sorted(m.get("inserted_spaces_at", []))
    text = (data / "mk" / "text-source" / f"{issue}.txt").read_bytes().decode("utf-8")
    out, n, j = [], 0, 0
    for i, ch in enumerate(text):
        while j < len(at) and at[j] == i:
            out.append(n)
            j += 1
        if ch not in WS:
            n += 1
    out.extend(n for _ in range(len(at) - j))
    return out


def explained_by(ins, lo, hi):
    """Whether an inserted space lies in the visible extent [lo, hi]."""
    import bisect
    k = bisect.bisect_left(ins, lo)
    return k < len(ins) and ins[k] <= hi


def run_views_issue(out, v, issue):
    """The variant's partition, its views (ingest-dump --views) and, for each established
    region with an address key, the kernel's records under policy 2 (amend-dump --region)."""
    text = out / v / "mk" / "text-raw" / f"{issue}.txt"
    vdir = out / v / "views" / issue
    vdir.mkdir(parents=True, exist_ok=True)
    rc, so = dump_one("ingest-dump", [str(text)])
    if rc:
        return {"issue": issue, "failure": ["ingest-dump", rc]}
    part = json.loads(so)
    rc, so = dump_one("ingest-dump", ["--views", str(text), str(vdir)])
    if rc:
        return {"issue": issue, "failure": ["ingest-dump --views", rc]}
    views = [json.loads(l) for l in so.splitlines() if l.strip()]
    recs, events, fails = [], [], []
    for w in views:
        key = w["key"]
        if not key or key.startswith("D:"):
            continue
        rc, so = dump_one("amend-dump", ["--region", str(w["region"]), key, part["date"], str(text)])
        if rc:
            fails.append(["amend-dump", key, rc])
            continue
        for l in so.splitlines():
            if l.strip():
                x = json.loads(l)
                if "event" in x:
                    events.append({**x, "instrument": key})
                elif "gap" not in x:
                    recs.append({**x, "instrument": key, "view_k": w["k"]})
    return {"issue": issue, "partition": part, "views": views, "records": recs, "events": events,
            "failures": fails}


def view_bytes(out, v, issue, k):
    return (out / v / "views" / issue / f"{k:02d}.txt").read_bytes()


def record_payload(x, vb):
    """The rendered payloads and the new text's raw view bytes."""
    p = {f: x.get(f) for f in TEXT_FIELDS}
    sp = x.get("new_text_span")
    p["new_text_raw"] = vb[sp[0]:sp[1]].decode("utf-8", errors="replace") if sp else None
    return p


def nospace(v):
    return None if v is None else json.dumps(v, ensure_ascii=False).replace(" ", "")


def compare_views_pair(out, va, vb, issues, res, ins):
    pair = (va, vb)
    spaces = pair in SPACE_PAIRS
    diffs = {"partition": [], "views": [], "records": []}
    gate1 = []
    for issue in issues:
        A, B = res[va][issue], res[vb][issue]
        if "failure" in A or "failure" in B:
            diffs["partition"].append({"issue": issue, "failure": [A.get("failure"), B.get("failure")],
                                       "explained": False})
            continue
        ta = (out / va / "mk" / "text-raw" / f"{issue}.txt").read_bytes()
        tb = (out / vb / "mk" / "text-raw" / f"{issue}.txt").read_bytes()
        vma, vmb = visible_map(ta), visible_map(tb)
        I = ins[issue] if spaces else []
        # partition
        for d in compare_partitions(A["partition"], B["partition"], vma, vmb):
            lo, hi = d["region"][0], d["region"][1]
            diffs["partition"].append({"issue": issue, **d, "explained": explained_by(I, lo, hi)})
        # views of established regions, matched by key and visible extent
        def vindex(P, vm):
            return {(w["key"], vm[w["start"]], vm[w["end"]]): w for w in P["views"]}
        wa, wb = vindex(A, vma), vindex(B, vmb)
        for k in sorted(wa.keys() | wb.keys()):
            x, y = wa.get(k), wb.get(k)
            if x is None or y is None:
                diffs["views"].append({"issue": issue, "key": k[0], "visible": [k[1], k[2]],
                                       "kind": "only_a" if y is None else "only_b",
                                       "explained": explained_by(I, k[1], k[2])})
                continue
            ba, bb = view_bytes(out, va, issue, x["k"]), view_bytes(out, vb, issue, y["k"])
            if ba == bb:
                continue
            kind = "spaces_only" if ba.replace(b" ", b"") == bb.replace(b" ", b"") else "content"
            diffs["views"].append({"issue": issue, "key": k[0], "visible": [k[1], k[2]], "kind": kind,
                                   "bytes": [len(ba), len(bb)],
                                   "explained": kind == "spaces_only" and explained_by(I, k[1], k[2])})
        # the instruments' lifecycle events (sunset clauses), compared whole
        ea = sorted(json.dumps(x, ensure_ascii=False, sort_keys=True) for x in A["events"])
        eb = sorted(json.dumps(x, ensure_ascii=False, sort_keys=True) for x in B["events"])
        if ea != eb:
            diffs["records"].append({"issue": issue, "kind": "events", "a": ea, "b": eb,
                                     "explained": False})
        # records
        def rindex(P):
            g = collections.defaultdict(list)
            for x in P["records"]:
                g[(x["instrument"], x.get("carrier"), x.get("operation"),
                   json.dumps(x.get("targets") or [], ensure_ascii=False))].append(x)
            return g
        ga, gb = rindex(A), rindex(B)
        for k in sorted(ga.keys() | gb.keys(), key=lambda k: json.dumps(k, ensure_ascii=False)):
            xa, xb = ga.get(k, []), gb.get(k, [])
            for i in range(max(len(xa), len(xb))):
                x = xa[i] if i < len(xa) else None
                y = xb[i] if i < len(xb) else None
                ident = {"issue": issue, "instrument": k[0], "carrier": k[1], "operation": k[2],
                         "targets": json.loads(k[3]), "occurrence": i}
                if x is None or y is None:
                    z, vm = (x, vma) if y is None else (y, vmb)
                    sp = z.get("issue_span") or [0, 0]
                    lo, hi = vm[sp[0]], vm[sp[1]]
                    lvl = z["qualification"]["level"]
                    e = {**ident, "kind": "only_a" if y is None else "only_b", "level": lvl,
                         "visible": [lo, hi], "explained": explained_by(I, lo, hi)}
                    diffs["records"].append(e)
                    if lvl in QUALIFIED:
                        gate1.append({**e, "violation": "qualified on one variant, absent on the other"})
                    continue
                spa, spb = x.get("issue_span") or [0, 0], y.get("issue_span") or [0, 0]
                lo = min(vma[spa[0]], vmb[spb[0]])
                hi = max(vma[spa[1]], vmb[spb[1]])
                fields = {}
                for f in VIEW_RECORD_FIELDS:
                    if x.get(f) != y.get(f):
                        fields[f] = [x.get(f), y.get(f)]
                qa, qb = x["qualification"], y["qualification"]
                for f in ("level", "reasons", "all"):
                    if qa.get(f) != qb.get(f):
                        fields["qualification." + f] = [qa.get(f), qb.get(f)]
                if [vma[spa[0]], vma[spa[1]]] != [vmb[spb[0]], vmb[spb[1]]]:
                    fields["carrier_visible"] = [[vma[spa[0]], vma[spa[1]]], [vmb[spb[0]], vmb[spb[1]]]]
                pa = record_payload(x, view_bytes(out, va, issue, x["view_k"]))
                pb = record_payload(y, view_bytes(out, vb, issue, y["view_k"]))
                payload_diff = {f: [pa[f], pb[f]] for f in pa if pa[f] != pb[f]}
                if not fields and not payload_diff:
                    continue
                payload_spaces_only = all(nospace(u) == nospace(w) for u, w in payload_diff.values())
                other = {f: v for f, v in fields.items() if f not in TEXT_FIELDS}
                expl = explained_by(I, lo, hi) and payload_spaces_only
                e = {**ident, "kind": "field", "level": [qa["level"], qb["level"]], "visible": [lo, hi],
                     "fields": other, "payload": payload_diff,
                     "payload_spaces_only": payload_spaces_only if payload_diff else None,
                     "explained": expl}
                diffs["records"].append(e)
                if payload_diff and (qa["level"] in QUALIFIED or qb["level"] in QUALIFIED):
                    gate1.append({**e, "violation": "qualified with different payload bytes"})
    unexplained = sum(1 for k in diffs for d in diffs[k] if not d["explained"])
    summary = {
        "differs_by": "the space repair" if spaces else "the newline normalisation only",
        "partition_differences": len(diffs["partition"]),
        "issues_partition_differs": len({d["issue"] for d in diffs["partition"]}),
        "view_differences": dict(collections.Counter(d["kind"] for d in diffs["views"])),
        "record_differences": dict(collections.Counter(d["kind"] for d in diffs["records"])),
        "record_fields_changed": dict(collections.Counter(
            f for d in diffs["records"] if d["kind"] == "field" for f in list(d["fields"]) +
            ["payload." + p for p in d["payload"]]).most_common()),
        "verdict_changes": sum(1 for d in diffs["records"] if d["kind"] == "field"
                               and any(f.startswith("qualification.") for f in d["fields"])),
        "unexplained": unexplained,
        "gate1_violations": len(gate1),
        "gate1_violations_explained": sum(1 for g in gate1 if g["explained"]),
        "gate1": "pass" if not gate1 else "fail",
        "gate2": "pass" if not unexplained else "fail",
    }
    return {"summary": summary, "gate1_violations": gate1, **diffs}


def main_views(a, data, out, issues):
    notes = build_variants(data, out, issues)
    ins = {i: inserted_visible(data, i) for i in issues}
    res = {}
    for v in VARIANTS:
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            rs = list(ex.map(lambda i, v=v: run_views_issue(out, v, i), issues))
        res[v] = {r["issue"]: r for r in rs}
        with open(out / v / "records.jsonl", "w", encoding="utf-8") as f:
            for r in rs:
                for x in r.get("records", []):
                    f.write(json.dumps({**x, "issue": r["issue"]}, ensure_ascii=False) + "\n")
        with open(out / v / "partitions.jsonl", "w", encoding="utf-8") as f:
            for r in rs:
                if "partition" in r:
                    f.write(json.dumps(r["partition"], ensure_ascii=False) + "\n")
        lv = collections.Counter(x["qualification"]["level"] for r in rs for x in r.get("records", []))
        print(f"cr_differential --views: {v}: {sum(len(r.get('views', [])) for r in rs)} views, "
              f"{sum(lv.values())} records {dict(lv)}, "
              f"{sum(len(r.get('failures', [])) + ('failure' in r) for r in rs)} failures", file=sys.stderr)
    # anchor: the repaired variant is the production text
    anchor = all((out / "repaired" / "mk" / "text-raw" / f"{i}.txt").read_bytes() ==
                 (data / "mk" / "text-raw" / f"{i}.txt").read_bytes() for i in issues)
    rep = {"version": "cik-cr-differential-views/1", "issues": len(issues),
           "carriage_returns": sum(n["carriage_returns"] for n in notes.values()),
           "inserted_spaces": sum(n["inserted_spaces"] for n in notes.values()),
           "anchor_repaired_text_is_production": anchor,
           "variants": {v: {"views": sum(len(r.get("views", [])) for r in res[v].values()),
                            "records": sum(len(r.get("records", [])) for r in res[v].values()),
                            "levels": dict(collections.Counter(
                                x["qualification"]["level"] for r in res[v].values()
                                for x in r.get("records", []))),
                            "failures": [[r["issue"], *f] for r in res[v].values()
                                         for f in r.get("failures", [])] +
                                        [[r["issue"], *r["failure"]] for r in res[v].values() if "failure" in r]}
                        for v in VARIANTS},
           "pairs": {}}
    for va, vb in PAIRS:
        rep["pairs"][f"{va}/{vb}"] = compare_views_pair(out, va, vb, issues, res, ins)
    # gate 1 literally, on every pair; on the pairs the carriage-return step alone separates;
    # and with the space repair's own violations explained (gate 2 then covers them)
    g1 = all(p["summary"]["gate1"] == "pass" for p in rep["pairs"].values())
    g1cr = all(p["summary"]["gate1"] == "pass" for k, p in rep["pairs"].items()
               if tuple(k.split("/")) not in SPACE_PAIRS)
    g2 = all(p["summary"]["gate2"] == "pass" for p in rep["pairs"].values())
    rep["gate"] = {"gate1_literal_every_pair": "pass" if g1 else "fail",
                   "gate1_carriage_return_step": "pass" if g1cr else "fail",
                   "gate2_every_difference_explained": "pass" if g2 else "fail"}
    (out / "differential.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"issues": rep["issues"], "anchor": anchor, "gate": rep["gate"],
                      "variants": {v: {k: x[k] for k in ("views", "records", "levels")}
                                   for v, x in rep["variants"].items()},
                      "pairs": {k: x["summary"] for k, x in rep["pairs"].items()}}, ensure_ascii=False, indent=1))
    return 0 if g1cr and g2 else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--out", default=None)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--views", action="store_true",
                    help="A2c.6 A7: ingest, views, kernel and policy-2 qualification instead of the splitter")
    ap.add_argument("issues", nargs="*")
    a = ap.parse_args()
    data = Path(a.data)
    out = Path(a.out) if a.out else data / "eval" / ("a2c6/cr-differential-views" if a.views
                                                     else "a2c5/cr-differential")
    if out.exists():
        sys.exit(f"cr_differential: {out} exists")
    mk = data / "mk"
    issues = a.issues or sorted(
        p.stem for p in (mk / "text-source").glob("*.txt")
        if (mk / "text-repair" / f"{p.stem}.json").exists() and b"\r" in p.read_bytes())
    if a.views:
        sys.exit(main_views(a, data, out, issues))
    notes = build_variants(data, out, issues)
    parts, idxs, units, records, fails, vis = {}, {}, {}, {}, {}, {}
    for v in VARIANTS:
        parts[v] = run_ingest(out, v, issues)
        idxs[v] = run_splitter(out, v, issues)
        units[v], records[v], fails[v] = run_downstream(out, v, idxs[v], a.jobs)
        print(f"cr_differential: {v}: {len(idxs[v])} instruments, "
              f"{sum(1 for rs in records[v].values() for x in rs if 'operation' in x)} records, "
              f"{len(fails[v])} failures", file=sys.stderr)
    # anchor: the repaired variant reproduces production
    anchor = {"files": 0, "identical": 0, "different": []}
    for r in idxs["repaired"]:
        anchor["files"] += 1
        mine = (out / "repaired" / "mk" / "instruments" / r["file"]).read_bytes()
        prod = mk / "instruments" / r["file"]
        if prod.exists() and prod.read_bytes() == mine:
            anchor["identical"] += 1
        else:
            anchor["different"].append(r["file"])
    # instrument files identical across variants (byte digests)
    file_digests = {v: {r["file"]: hashlib.sha256((out / v / "mk" / "instruments" / r["file"]).read_bytes())
                        .hexdigest() for r in idxs[v]} for v in VARIANTS}
    rep = {"version": "cik-cr-differential/1", "issues": len(issues),
           "carriage_returns": sum(n["carriage_returns"] for n in notes.values()),
           "variants": {v: {"instruments": len(idxs[v]),
                            "records": sum(1 for rs in records[v].values() for x in rs if "operation" in x),
                            "accepted": sum(1 for rs in records[v].values() for x in rs
                                            if x.get("support") == "supported"),
                            "failures": fails[v]} for v in VARIANTS},
           "anchor_repaired_equals_production": anchor, "pairs": {}}
    for va, vb in PAIRS:
        p = {"instrument_files_byte_identical": file_digests[va] == file_digests[vb],
             "partition": {}, "instruments": {}, "units": {}, "records": {}}
        # visible maps per issue (texts) and per instrument file
        for issue in issues:
            ta = (out / va / "mk" / "text-raw" / f"{issue}.txt").read_bytes()
            tb = (out / vb / "mk" / "text-raw" / f"{issue}.txt").read_bytes()
            d = compare_partitions(parts[va][issue], parts[vb][issue], visible_map(ta), visible_map(tb))
            if d:
                p["partition"][issue] = d
        ia = instrument_view(idxs[va], out / va / "mk" / "instruments")
        ib = instrument_view(idxs[vb], out / vb / "mk" / "instruments")
        for issue in issues:
            if ia.get(issue) != ib.get(issue):
                p["instruments"][issue] = {"a": ia.get(issue), "b": ib.get(issue)}
        if not p["instrument_files_byte_identical"]:
            files = sorted(set(units[va]) | set(units[vb]))
            for file in files:
                fa = out / va / "mk" / "instruments" / file
                fb = out / vb / "mk" / "instruments" / file
                if fa.exists() and fb.exists() and fa.read_bytes() == fb.read_bytes():
                    continue
                vma = visible_map(fa.read_bytes()) if fa.exists() else None
                vmb = visible_map(fb.read_bytes()) if fb.exists() else None
                ua = unit_view(units[va].get(file, []), vma) if vma else None
                ub = unit_view(units[vb].get(file, []), vmb) if vmb else None
                if ua != ub:
                    sa, sb = set(map(tuple, ua or [])), set(map(tuple, ub or []))
                    p["units"][file] = {"only_a": sorted(sa - sb), "only_b": sorted(sb - sa)}
                rd = compare_records(records[va].get(file, []), records[vb].get(file, []))
                if rd:
                    p["records"][file] = rd
        cls = collections.Counter()
        for file, ds in p["records"].items():
            for d in ds:
                cls[d.get("class") or d["kind"]] += 1
        p["summary"] = {"issues_partition_differs": len(p["partition"]),
                        "partition_region_differences": sum(len(x) for x in p["partition"].values()),
                        "issues_instruments_differ": len(p["instruments"]),
                        "files_units_differ": len(p["units"]),
                        "unit_differences": sum(len(x["only_a"]) + len(x["only_b"]) for x in p["units"].values()),
                        "files_records_differ": len(p["records"]),
                        "record_differences_by_class": dict(cls.most_common()),
                        "accepted_records_affected": sum(
                            1 for ds in p["records"].values() for d in ds
                            if "supported" in (d.get("support"), d.get("support_a"), d.get("support_b")))}
        rep["pairs"][f"{va}/{vb}"] = p
    (out / "differential.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"issues": rep["issues"], "anchor": {k: anchor[k] for k in ("files", "identical")},
                      "variants": {v: {k: x[k] for k in ("instruments", "records", "accepted")}
                                   for v, x in rep["variants"].items()},
                      "pairs": {k: {"files_identical": x["instrument_files_byte_identical"], **x["summary"]}
                                for k, x in rep["pairs"].items()}}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
