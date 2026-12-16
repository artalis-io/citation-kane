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
                       capture_output=True, text=True, check=False)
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


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.environ.get("CIK_DATA", os.path.expanduser("~/artalis.io/data/citation-kane")))
    ap.add_argument("--out", default=None)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("issues", nargs="*")
    a = ap.parse_args()
    data = Path(a.data)
    out = Path(a.out) if a.out else data / "eval" / "a2c5" / "cr-differential"
    if out.exists():
        sys.exit(f"cr_differential: {out} exists")
    mk = data / "mk"
    issues = a.issues or sorted(
        p.stem for p in (mk / "text-source").glob("*.txt")
        if (mk / "text-repair" / f"{p.stem}.json").exists() and b"\r" in p.read_bytes())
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
