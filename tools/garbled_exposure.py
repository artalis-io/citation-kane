#!/usr/bin/env python3
"""Garbled-page exposure (A2c.5): which qualified records depend on pages nobody can read.

Usage: garbled_exposure.py [--data DIR] [--run DIR] [--out FILE]

A page whose extracted text is more than 5% control characters (a font without a usable
encoding) is garbled: tools/extraction_receipt.py declares it, and tools/mk_instruments.py
replaces it by the line "[[garbled page]]". Equal page counts prove only that the page
exists, not what it says. This locates every garbled page and every application-qualified
record of a run (default: the baseline, eval/a2c-corpus/run-step4c) that depends on one:

  - where each garbled page lies: in the contents, in an instrument (and which), in another
    region, or before the first instrument; from the receipts, the stage-1 partitions
    (eval/a2c5/ingest/partitions.jsonl) and the splitter's files;
  - direct: a record whose carrier, new text or target evidence spans a garbled page;
  - same instrument: a record whose instrument contains a garbled page. Its commencement,
    its structure (a provision hidden on the page) and its extent (a heading hidden on the
    page) cannot be shown independent of the page, so this is the exposure;
  - hidden headings: a garbled page inside an instrument whose issue's contents are not all
    matched, or that touches an unresolved region, may hide another instrument's heading;
  - targets: a record whose target instrument contains a garbled page. Identity evidence is
    the target's heading, which was legible (it was indexed), so this is reported, not a
    dependency;
  - contents: a garbled page in an issue's contents can hide an entry, and so an
    instrument the verifier would otherwise demand.

Writes OUT (default DIR/eval/a2c5/garbled-exposure.json). Python standard library only.
"""
import argparse
import collections
import json
import os
import sys
from pathlib import Path

MARKER = b"[[garbled page]]"


def spans_of(x):
    out = []
    for k in ("carrier_span", "new_text_span"):
        if x.get(k):
            out.append((k, x[k]))
    for e in x.get("target_evidence") or []:
        if e.get("span"):
            out.append(("target_evidence", e["span"]))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--run", default=None)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    data = Path(a.data)
    mk = data / "mk"
    run = Path(a.run) if a.run else data / "eval" / "a2c-corpus" / "run-step4c"
    out = Path(a.out) if a.out else data / "eval" / "a2c5" / "garbled-exposure.json"
    rec_dir = data / "eval" / "a2c5" / "extraction"
    parts = {}
    for line in open(data / "eval" / "a2c5" / "ingest" / "partitions.jsonl", encoding="utf-8"):
        x = json.loads(line)
        parts[Path(x["file"]).stem] = x
    idx = [json.loads(l) for l in open(mk / "instruments" / "index.jsonl", encoding="utf-8")]
    by_issue = collections.defaultdict(list)
    for r in idx:
        by_issue[r["issue"]].append(r)

    pages = []  # one entry per garbled page
    file_pages = collections.defaultdict(list)  # instrument file -> garbled pages in it
    contents_garbled = set()
    for rp in sorted(rec_dir.glob("*.json")):
        if rp.name == "summary.json":
            continue
        rc = json.loads(rp.read_text(encoding="utf-8"))
        g = rc["omissions"]["garbled"]
        if not g:
            continue
        issue = rc["issue"]
        text = (mk / "text-raw" / f"{issue}.txt").read_bytes()
        # pages of repaired_text: pieces between form feeds, as the splitter cuts them
        bounds, s = [], 0
        while True:
            ff = text.find(b"\f", s)
            bounds.append((s, ff if ff >= 0 else len(text)))
            if ff < 0:
                break
            s = ff + 1
        part = parts.get(issue)
        # the splitter's garbled pages, in order, and the markers its files hold
        files = by_issue.get(issue, [])
        markers = [(r["file"], k) for r in files
                   for k in range((mk / "instruments" / r["file"]).read_bytes().count(MARKER))]
        n_split = len(g)
        pre = n_split - len(markers)  # garbled pages before the first instrument
        for j, pg in enumerate(g):
            ps, pe = bounds[pg - 1] if pg - 1 < len(bounds) else (None, None)
            regs = []
            if part and ps is not None:
                for rs, re_, cls, key, ev, why, page in part["regions"]:
                    if rs < pe and re_ > ps:
                        regs.append((cls, key, why))
            classes = sorted({c for c, _, _ in regs})
            file = markers[j - pre][0] if j >= pre and 0 <= j - pre < len(markers) else None
            entry = {"issue": issue, "page": pg, "regions": classes,
                     "instrument_keys": sorted({k for c, k, _ in regs if c == "instrument"}),
                     "unresolved": any(c == "unresolved" for c, _, _ in regs), "splitter_file": file}
            if "contents" in classes:
                contents_garbled.add(issue)
            pages.append(entry)
            if file:
                file_pages[file].append(entry)

    # hidden headings: an instrument file holding a garbled page, in an issue whose contents
    # are not all matched, or whose garbled page touches an unresolved region
    hidden = {}
    for file, ents in file_pages.items():
        issue = file.split("/")[0]
        part = parts.get(issue) or {}
        reasons = []
        if part.get("missing"):
            reasons.append("contents entries without a heading in the issue")
        if issue in contents_garbled:
            reasons.append("garbled contents")
        if any(e["unresolved"] for e in ents):
            reasons.append("garbled page touches unresolved text")
        if reasons:
            hidden[file] = reasons

    garbled_files = set(file_pages)
    key_of_file = {r["file"]: r["key"] for r in idx}
    garbled_keys = {key_of_file[f] for f in garbled_files if key_of_file.get(f)}
    marker_pos = {}
    for f in garbled_files:
        b = (mk / "instruments" / f).read_bytes()
        pos, s = [], 0
        while True:
            i = b.find(MARKER, s)
            if i < 0:
                break
            pos.append((i, i + len(MARKER)))
            s = i + 1
        marker_pos[f] = pos

    c = collections.Counter()
    by_inst = collections.Counter()
    examples = collections.defaultdict(list)
    for line in open(run / "records.jsonl", encoding="utf-8"):
        x = json.loads(line)
        if (x.get("qualification") or {}).get("level") != "qualified_for_application":
            continue
        c["qualified"] += 1
        f = x.get("file")
        if f in garbled_files:
            c["same_instrument"] += 1
            by_inst[x["instrument"]] += 1
            direct = [k for k, (s, e) in spans_of(x) for (ms, me) in marker_pos[f] if s < me and e > ms]
            if direct:
                c["direct"] += 1
                for k in set(direct):
                    c["direct:" + k] += 1
                if len(examples["direct"]) < 20:
                    examples["direct"].append({"instrument": x["instrument"], "carrier": x["carrier"],
                                               "operation": x["operation"], "spans": sorted(set(direct))})
            if f in hidden:
                c["hidden_heading_possible"] += 1
            kind = (x.get("commences") or {}).get("kind")
            c["same_instrument_commences:" + str(kind)] += 1
        tk = {(t if isinstance(t, str) else t.get("from", "")).split(" ")[0] for t in x.get("targets") or []}
        if tk & garbled_keys:
            c["target_instrument_garbled"] += 1

    where = collections.Counter()
    for p in pages:
        if "instrument" in p["regions"]:
            where["instrument"] += 1
        elif "contents" in p["regions"]:
            where["contents"] += 1
        elif "unresolved" in p["regions"]:
            where["unresolved"] += 1
        elif p["regions"]:
            where["+".join(p["regions"])] += 1
        else:
            where["no partition"] += 1
    rep = {"version": "cik-garbled-exposure/1", "run": str(run.name),
           "garbled_pages": len(pages), "issues": len({p["issue"] for p in pages}),
           "pages_by_region": dict(where.most_common()),
           "pages_in_splitter_files": sum(1 for p in pages if p["splitter_file"]),
           "instrument_files_with_garbled_pages": len(garbled_files),
           "issues_with_garbled_contents": sorted(contents_garbled),
           "files_where_a_hidden_heading_is_possible": hidden,
           "records": dict(c), "qualified_records_by_instrument": dict(by_inst.most_common()),
           "examples": examples, "pages": pages}
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("garbled_pages", "issues", "pages_by_region", "pages_in_splitter_files",
                                          "instrument_files_with_garbled_pages", "records")},
                     ensure_ascii=False, indent=1))
    print("hidden heading possible in", len(hidden), "files; garbled contents in",
          len(contents_garbled), "issues", file=sys.stderr)


if __name__ == "__main__":
    main()
