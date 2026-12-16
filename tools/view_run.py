#!/usr/bin/env python3
"""Instrument views as a corpus (A2c.5 stage 2): the kernel's input from the partition.

Usage: view_run.py [--data DIR] [--out DIR] [--dump build/ingest-dump] [ISSUE ...]

For every issue of DIR/mk/text-raw, the boundary verifier's established instrument regions
become views (build/ingest-dump --views: the region's lines, cleaned as cik-view/1, with
their offset map), written as OUT/mk/instruments/<issue>/<k>.txt with an index,
OUT/mk/instruments/index.jsonl, in the splitter index's format, so tools/corpus_run.py and
tools/identity_witness.py read it unchanged. Each row adds:

  region, start, end   the region of the partition and its bytes in the issue's text
  source               the source conditions (src/qualify Q_SRC_*), passed to amend-dump
                       --source: 2 the region adjoins an unresolved region; 4 a garbled
                       page overlaps it; 8 the issue has no extraction receipt; 16 the
                       receipt does not bind this text (its repaired_text digest differs,
                       or it lists problems)
  source_receipt       the receipt's conditions alone (8, 16): tools/corpus_run.py
                       --regions passes them to amend-dump --region, which derives the
                       region's own (2, 4) from the partition itself and checks every span's
                       owner
  issue_text           the issue's text file
  garbled_pages        garbled pages overlapping the region

Keys the verifier found only in unresolved regions are listed too, without a file
("established": false): their records are not read, but an instrument citing them still
finds the key (identity is not ownership). Regions keyed only by a printed designation
("D:…") have no address key and are not read, as the baseline's keyless rows were not.

Writes OUT/views.json (counts). Python standard library only.
"""
import argparse
import collections
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
Q_SRC_UNRESOLVED, Q_SRC_GARBLED, Q_SRC_NO_RECEIPT, Q_SRC_RECEIPT = 2, 4, 8, 16
END_WORD = re.compile(r"(rendelete|határozata|törvény|rendelet|határozat|végzése|végzés)\s*\**$")


def heading_of(view_text):
    """the heading: the view's first non-empty line, joined with the next ones (an issuer
    over several lines) until one ends with the instrument's kind, three lines at most"""
    lines = [l.strip() for l in view_text.split("\n") if l.strip()]
    out = []
    for l in lines[:3]:
        out.append(l)
        if END_WORD.search(l):
            break
    else:
        out = lines[:1]
    return " ".join(out)


def kind_of(key):
    return {"TV": "act", "R": "decree", "H": "resolution"}.get(key.split("/")[0], "other")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--out", required=True)
    ap.add_argument("--dump", default=str(ROOT / "build" / "ingest-dump"))
    ap.add_argument("issues", nargs="*")
    a = ap.parse_args()
    data, out = Path(a.data), Path(a.out)
    if out.exists():
        sys.exit(f"view_run: {out} exists")
    text_dir = data / "mk" / "text-raw"
    rec_dir = data / "eval" / "a2c5" / "extraction"
    base_idx = collections.defaultdict(list)
    for l in open(data / "mk" / "instruments" / "index.jsonl", encoding="utf-8"):
        r = json.loads(l)
        base_idx[r["issue"]].append(r)
    issues = a.issues or sorted(p.stem for p in text_dir.glob("*.txt"))
    inst = out / "mk" / "instruments"
    inst.mkdir(parents=True)
    rows, c = [], collections.Counter()
    for issue in issues:
        path = text_dir / f"{issue}.txt"
        text = path.read_bytes()
        (inst / issue).mkdir()
        r = subprocess.run([a.dump, "--views", str(path), str(inst / issue)], capture_output=True, check=False)
        if r.returncode != 0:
            sys.exit(f"view_run: ingest-dump --views {issue}: {r.stderr.decode(errors='replace')[:300]}")
        views = [json.loads(l) for l in r.stdout.decode("utf-8").splitlines()]
        p = subprocess.run([a.dump, str(path)], capture_output=True, check=True)
        part = json.loads(p.stdout)
        regs = part["regions"]
        date = part["date"] or next((x["date"] for x in base_idx.get(issue, []) if x.get("date")), "")
        # the issue's extraction receipt
        src_issue = 0
        rp = rec_dir / f"{issue}.json"
        if not rp.exists():
            src_issue |= Q_SRC_NO_RECEIPT
        else:
            rc = json.loads(rp.read_text(encoding="utf-8"))
            if rc["check"]["problems"] or \
                    rc["outputs"]["repaired_text"]["sha256"] != hashlib.sha256(text).hexdigest():
                src_issue |= Q_SRC_RECEIPT
        for v in views:
            i = v["region"]
            key = v["key"]
            file = f"{issue}/{v['k']:02d}.txt"
            vt = (inst / file).read_text(encoding="utf-8")
            if key.startswith("D:"):
                c["designation_only"] += 1
                (inst / file).unlink()
                continue
            src = src_issue
            if any(0 <= j < len(regs) and regs[j][2] == "unresolved" for j in (i - 1, i + 1)):
                src |= Q_SRC_UNRESOLVED
            if v["garbled"]:
                src |= Q_SRC_GARBLED
            rows.append({"key": key, "kind": kind_of(key), "issue": issue, "date": date,
                         "heading": heading_of(vt), "title": "", "file": file, "region": i,
                         "start": v["start"], "end": v["end"], "source": src,
                         "source_receipt": src_issue, "issue_text": str(path),
                         "garbled_pages": v["garbled"], "established": True})
            c["views"] += 1
            for bit, name in ((Q_SRC_UNRESOLVED, "unresolved"), (Q_SRC_GARBLED, "garbled"),
                              (Q_SRC_NO_RECEIPT, "no_receipt"), (Q_SRC_RECEIPT, "receipt")):
                if src & bit:
                    c["source:" + name] += 1
            c["source_clean" if not src else "source_open"] += 1
        established = {v["key"] for v in views}
        for g in regs:
            if g[2] == "unresolved" and g[3] and not g[3].startswith("D:") and g[3] not in established:
                head = text[g[0]:g[1]].decode("utf-8", errors="replace").split("\n", 1)[0].strip()
                rows.append({"key": g[3], "kind": kind_of(g[3]), "issue": issue, "date": date,
                             "heading": head, "title": "", "file": None, "region": regs.index(g),
                             "start": g[0], "end": g[1], "source": None, "garbled_pages": 0,
                             "established": False})
                c["unresolved_keys"] += 1
        c["issues"] += 1
    with open(inst / "index.jsonl", "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out / "views.json").write_text(json.dumps(dict(c), indent=1) + "\n", encoding="utf-8")
    print("view_run:", json.dumps(dict(c)))


if __name__ == "__main__":
    main()
