#!/usr/bin/env python3
"""Run the issue boundary verifier (A2c.5) over the archive and check its gates.

Usage: ingest_corpus.py [--data DIR] [--dump build/ingest-dump] [--out DIR] [--issues N] [--sample N]

Runs build/ingest-dump on every issue of DIR/mk/text-raw and writes:
- OUT/partitions.jsonl: one partition per issue (regions, digests);
- OUT/summary.json: the metrics and the gate results below.

Gates (exit status 1 when one fails):
1. conservation, checked here independently of the C code: the regions of every
   issue tile [0, length) and the text digest is the file's SHA-256;
2. the permanent regression material (test/regress/a2c5-source-integrity.json), and its
   segmentation faults of stages 1 and 2, checked by region class, key and extent:
   every embedded instrument and its host established as separate instruments;
   the census's two false positives not split; R/2011/NGM/55 and TV/2012/7
   established;
3. splitter mutants: with each grammar rule removed in turn, every regression
   case the rule covers turns unresolved, never into silent concatenation (the
   embedded heading must fall in an unresolved region), and every rule covers at
   least one case.

4. metamorphic properties, on adjacent established instruments A, B of a fixed sample of
   issues (every SAMPLE-th):
   - B's contents entry removed: B is not established, and B's heading falls in an
     unresolved region (uncertainty, never concatenation into A);
   - B's heading line removed: neither A nor B is established over B's text;
   - A and B exchanged in the body: whichever is established keeps exactly its text, or
     adjoins an unresolved region (isolation; the contents stay as printed, reconciliation
     being by key; the page headers no longer agree with the contents, so uncertainty is
     a correct answer, and an established neighbour of uncertainty is withheld by
     Q_PRE_SOURCE in stage 2).

5. extraction binding: where an extraction receipt exists (tools/extraction_receipt.py,
   DIR/eval/a2c5/extraction), its repaired_text digest equals the partition's text
   digest; each partition records its receipt's digest. Issues without a receipt are
   listed (their PDF provenance is not established).

Also reported, not gated: the differential against the splitter's index
(DIR/mk/instruments/index.jsonl, an untrusted proposal): its keys established,
unresolved or absent; instruments established that it lacks; and, for every
absent key whose heading lies inside another established instrument, a silent
concatenation alarm (gated as well: there must be none).

Standard library only.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGRESS = ROOT / "test" / "regress" / "a2c5-source-integrity.json"
RULES = {  # ingest.h ING_RULE_*
    "ACT_ARTICLE": 1 << 0,
    "MULTILINE_ISSUER": 1 << 1,
    "BARE_KIND": 1 << 2,
    "NUMBER_DOT": 1 << 3,
    "DATE_DOT": 1 << 4,
    "DATE_SPACE": 1 << 5,
}
FOLD = str.maketrans({"õ": "ő", "Õ": "Ő", "û": "ű", "Û": "Ű", "Ę": "ő", "ŋ": "ő", "Ħ": "ű", "ť": "ű"})


def run_dump(dump, paths, rules_off=0, batch=300):
    out = []
    for i in range(0, len(paths), batch):
        args = [dump] + (["--rules-off", str(rules_off)] if rules_off else []) + [str(p) for p in paths[i:i + batch]]
        r = subprocess.run(args, capture_output=True, check=False)
        if r.returncode:
            sys.exit(f"ingest_corpus: ingest-dump failed: {r.stderr.decode(errors='replace')[:400]}")
        out.extend(json.loads(l) for l in r.stdout.decode("utf-8").splitlines())
    return out


def issue_of(p):
    return Path(p["file"]).stem


def conservation(p, path):
    errors = []
    pos = 0
    for r in p["regions"]:
        if r[0] != pos or r[1] < r[0]:
            errors.append(f"{issue_of(p)}: region {r[:3]} does not continue at {pos}")
            break
        pos = r[1]
    data = path.read_bytes()
    if pos != len(data) or p["len"] != len(data):
        errors.append(f"{issue_of(p)}: regions end at {pos}, the text has {len(data)} bytes")
    if p["text_digest"] != "sha256:" + hashlib.sha256(data).hexdigest():
        errors.append(f"{issue_of(p)}: text digest differs")
    return errors


def keys_by_class(p):
    out = defaultdict(set)
    for r in p["regions"]:
        if r[3]:
            out[r[2]].add(r[3])
    return out


def region_of_key(p, key):
    return next((r for r in p["regions"] if r[3] == key), None)


def regression(parts):
    reg = json.loads(REGRESS.read_text(encoding="utf-8"))
    cases = reg["embedded_headings"] + reg["other_boundaries"]
    failures, results = [], []
    for c in cases:
        p = parts.get(c["issue"])
        if p is None:
            failures.append(f"{c['issue']}: issue not partitioned")
            continue
        est = keys_by_class(p)["instrument"]
        if c["embedded_key"]:
            ok = c["embedded_key"] in est and (c["host_key"] is None or c["host_key"] in est)
        else:
            # a false positive: the host is established and the next region is a real boundary
            host = region_of_key(p, c["host_key"])
            idx = p["regions"].index(host) if host else -1
            nxt = p["regions"][idx + 1] if 0 <= idx < len(p["regions"]) - 1 else None
            ok = host is not None and host[2] == "instrument" and (nxt is None or nxt[2] != "unresolved")
        results.append({"issue": c["issue"], "host": c["host_key"], "embedded": c["embedded_key"], "ok": ok})
        if not ok:
            failures.append(f"{c['issue']}: {c['host_key']} / {c['embedded_key']} not as expected")
    return results, failures


def segmentation_faults(parts, text_dir, dump):
    """The segmentation faults of stages 1 and 2 (segmentation_faults), checked structurally:
    region classes, keys and extents, never source text."""
    reg = json.loads(REGRESS.read_text(encoding="utf-8"))
    results, failures = [], []
    for c in reg.get("segmentation_faults", []):
        p = parts.get(c["issue"])
        ok = False
        if c["kind"] == "clean_keeps_line":
            r = subprocess.run([dump, "--clean", str(text_dir / f"{c['issue']}.txt")], capture_output=True,
                               check=False)
            line = "".join(chr(x) for x in c["codepoints"])
            ok = r.returncode == 0 and line in r.stdout.decode("utf-8").split("\n")
        elif p is not None:
            regs = p["regions"]
            i = next((k for k, g in enumerate(regs) if g[3] == c["key"]), None)
            g = regs[i] if i is not None else None
            if c["kind"] == "region_to_end":
                ok = g is not None and g[2] == "instrument" and g[1] == p["len"]
            elif c["kind"] == "followed_by":
                nxt = regs[i + 1:i + 1 + len(c["next"])] if g else []
                ok = (g is not None and g[2] == "instrument" and len(nxt) == len(c["next"])
                      and all(n[2] == want for n, want in zip(nxt, c["next"]))
                      and nxt[0][5] & c["next_why"]
                      and all(k is None or n[3] == k for n, k in zip(nxt, c["next_key"])))
            elif c["kind"] == "starts_at_designation":
                if g is not None and g[2] == "instrument":
                    parts_ = c["key"].split("/")
                    desig = f"{parts_[-1]}/{parts_[1]}"
                    text = (text_dir / f"{c['issue']}.txt").read_bytes()
                    first = text[g[0]:g[1]].split(b"\n", 1)[0].decode("utf-8", errors="replace")
                    ok = desig in first
            elif c["kind"] == "unresolved_with_neighbour":
                ok = (g is not None and g[2] == "unresolved" and g[5] & c["why"] and i + 1 < len(regs)
                      and regs[i + 1][2] == "instrument" and regs[i + 1][3] == c["neighbour"])
        results.append({"kind": c["kind"], "issue": c["issue"], "key": c.get("key"), "ok": bool(ok)})
        if not ok:
            failures.append(f"segmentation fault regressed: {c['kind']} {c['issue']} {c.get('key')}")
    return results, failures


def mutants(dump, text_dir, parts):
    """Each rule removed: the cases it covers turn unresolved, never concatenated."""
    reg = json.loads(REGRESS.read_text(encoding="utf-8"))
    cases = [c for c in reg["embedded_headings"] + reg["other_boundaries"] if c["embedded_key"]]
    issues = sorted({c["issue"] for c in cases})
    paths = [text_dir / f"{i}.txt" for i in issues]
    report, failures = {}, []
    for name, bit in RULES.items():
        mut = {issue_of(p): p for p in run_dump(dump, paths, bit)}
        affected, concatenated = [], []
        for c in cases:
            base = region_of_key(parts[c["issue"]], c["embedded_key"])
            m = mut[c["issue"]]
            if c["embedded_key"] in keys_by_class(m)["instrument"]:
                continue  # the rule is not needed for this case
            affected.append(c["embedded_key"])
            # the embedded heading's offset under the unmutated partition
            at = base[0]
            r = next(r for r in m["regions"] if r[0] <= at < r[1])
            if r[2] != "unresolved":
                concatenated.append(f"{c['embedded_key']} inside {r[2]} {r[3]}")
        report[name] = {"affected": affected, "concatenated": concatenated}
        if not affected:
            failures.append(f"mutant {name}: no regression case depends on the rule")
        if concatenated:
            failures.append(f"mutant {name}: silent concatenation: {concatenated}")
    return report, failures


def run_bytes(dump, texts):
    """Partitions of in-memory texts, through temporary files in the output directory."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        paths = []
        for n, t in enumerate(texts):
            q = Path(d) / f"m{n:05d}.txt"
            q.write_bytes(t)
            paths.append(q)
        return run_dump(dump, paths)


def metamorphic(dump, text_dir, parts, sample):
    issues = sorted(parts)[::sample]
    cases = []
    for issue in issues:
        p = parts[issue]
        data = (text_dir / f"{issue}.txt").read_bytes()
        regs = p["regions"]
        ents = {e[4]: e for e in p["entries_list"] if e[3] == 1}
        first_entry = p["entries_list"][0][4] if p["entries_list"] else None
        for i in range(len(regs) - 1):
            a, b = regs[i], regs[i + 1]
            if (a[2] != "instrument" or b[2] != "instrument" or a[3] not in ents
                    or b[3] not in ents or b[3] == first_entry):
                continue
            ea, eb = ents[a[3]], ents[b[3]]
            base = {"issue": issue, "a": a, "b": b, "a_text": data[a[0]:a[1]], "b_text": data[b[0]:b[1]]}
            # B's contents entry removed
            cases.append(dict(base, kind="drop_entry", text=data[:eb[0]] + data[eb[1]:],
                              shift=eb[1] - eb[0]))
            # B's heading line removed
            nl = data.find(b"\n", b[0])
            cases.append(dict(base, kind="drop_heading", text=data[:b[0]] + data[nl + 1:], shift=0))
            # A and B exchanged in the body (the contents unchanged: reconciliation is by key)
            cases.append(dict(base, kind="swap",
                              text=data[:a[0]] + data[b[0]:b[1]] + data[a[0]:a[1]] + data[b[1]:],
                              shift=0))
            break  # one pair per issue
    outs = run_bytes(dump, [c["text"] for c in cases])
    report, violations = Counter(), []
    for c, m in zip(cases, outs):
        a, b, text = c["a"], c["b"], c["text"]
        est = {r[3]: r for r in m["regions"] if r[2] == "instrument"}
        if c["kind"] == "drop_entry":
            at = b[0] - c["shift"]
            r = next(r for r in m["regions"] if r[0] <= at < r[1])
            ok = b[3] not in est and r[2] == "unresolved"
        elif c["kind"] == "drop_heading":
            ra = est.get(a[3])
            ok = b[3] not in est and not (ra and ra[1] > b[0])
        else:
            # isolation where established: an established region keeps exactly its text,
            # unless it adjoins an unresolved region (then Q_PRE_SOURCE withholds it)
            ra, rb = est.get(a[3]), est.get(b[3])
            regs = m["regions"]

            def held(r):
                i = regs.index(r)
                return any(0 <= j < len(regs) and regs[j][2] == "unresolved" for j in (i - 1, i + 1))

            def same(r, orig):  # a form feed at a block's edge belongs to the next line
                return text[r[0]:r[1]].strip(b"\f") == orig.strip(b"\f")

            ok = ((ra is None or same(ra, c["a_text"]) or held(ra))
                  and (rb is None or same(rb, c["b_text"]) or held(rb)))
            if ok and ra is not None and rb is not None:
                report["swap:both established"] += 1
        report[f"{c['kind']}:{'ok' if ok else 'violation'}"] += 1
        if not ok:
            violations.append(f"{c['kind']} {c['issue']} {a[3]} {b[3]}")
    return dict(report), violations


def differential(parts, text_dir, index_path):
    idx = defaultdict(list)
    for line in index_path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        idx[r["issue"]].append(r)
    c = Counter()
    absent, alarms, recovered = [], [], []
    for issue, p in parts.items():
        kc = keys_by_class(p)
        est = kc["instrument"]
        allk = set().union(*kc.values()) if kc else set()
        text = None
        for rec in idx.get(issue, []):
            k = rec["key"]
            if k in est:
                c["established"] += 1
                continue
            if k in allk:
                c["unresolved"] += 1
                continue
            c["absent"] += 1
            if text is None:
                text = (text_dir / f"{issue}.txt").read_text(encoding="utf-8").translate(FOLD).encode()
            body0 = next((r[1] for r in p["regions"] if r[2] == "contents"), 0)
            pos = text.find(rec["heading"].encode(), body0)
            r = next((r for r in p["regions"] if r[0] <= pos < r[1]), None) if pos >= 0 else None
            where = r[2] if r else "not found after the contents"
            absent.append({"issue": issue, "key": k, "heading": rec["heading"], "region": where,
                           "region_key": r[3] if r else None})
            # an index key whose heading sits inside another established instrument, when the
            # key is a real address and the region is not its own
            if r and r[2] == "instrument" and k and not (r[3] or "").startswith("D:"):
                alarms.append(absent[-1])
        for k in sorted(est):  # sorted: set order varies with string hashing
            if k not in {rec["key"] for rec in idx.get(issue, [])}:
                recovered.append({"issue": issue, "key": k})
    return {"index_keys": dict(c), "absent": absent, "recovered": recovered}, alarms


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--dump", default=str(ROOT / "build" / "ingest-dump"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--issues", type=int, default=0, help="only the first N issues (development)")
    ap.add_argument("--sample", type=int, default=5, help="metamorphic tests on every N-th issue")
    a = ap.parse_args()
    data = Path(a.data)
    text_dir = data / "mk" / "text-raw"
    out = Path(a.out) if a.out else data / "eval" / "a2c5" / "ingest"
    paths = sorted(text_dir.glob("*.txt"))
    if a.issues:
        paths = paths[:a.issues]
    plist = run_dump(a.dump, paths)
    parts = {issue_of(p): p for p in plist}
    failures = []
    receipts_dir = data / "eval" / "a2c5" / "extraction"
    no_receipt, receipt_mismatch = [], []
    for p in plist:
        rp = receipts_dir / f"{issue_of(p)}.json"
        if not rp.exists():
            p["extraction_receipt"] = None
            no_receipt.append(issue_of(p))
            continue
        r = json.loads(rp.read_text(encoding="utf-8"))
        p["extraction_receipt"] = r["digest"]
        if "sha256:" + (r["outputs"]["repaired_text"]["sha256"] or "") != p["text_digest"]:
            receipt_mismatch.append(issue_of(p))
    if receipt_mismatch:
        failures.append(f"extraction receipts disagree with the text: {receipt_mismatch[:10]}")
    for p, path in zip(plist, paths):
        failures += conservation(p, path)
    bytes_by = Counter()
    regions_by = Counter()
    why = Counter()
    for p in plist:
        for r in p["regions"]:
            bytes_by[r[2]] += r[1] - r[0]
            regions_by[r[2]] += 1
            if r[2] == "unresolved":
                for bit, name in enumerate(["no_entry", "no_heading", "no_structure", "ambiguous",
                                            "annex", "unclassified", "no_contents"]):
                    if r[5] & (1 << bit):
                        why[name] += 1
    total = sum(bytes_by.values())
    reg_results, reg_fail = regression(parts) if not a.issues else ([], [])
    failures += reg_fail
    seg_results, seg_fail = segmentation_faults(parts, text_dir, a.dump) if not a.issues else ([], [])
    failures += seg_fail
    mut_report, mut_fail = mutants(a.dump, text_dir, parts) if not a.issues else ({}, [])
    failures += mut_fail
    meta_report, meta_viol = metamorphic(a.dump, text_dir, parts, a.sample)
    if meta_viol:
        failures.append(f"metamorphic: {len(meta_viol)} violations: {meta_viol[:10]}")
    diff, alarms = differential(parts, text_dir, data / "mk" / "instruments" / "index.jsonl")
    if alarms:
        failures.append(f"silent concatenation: {len(alarms)} index instruments inside another "
                        f"established instrument")
    summary = {
        "issues": len(plist),
        "regions": dict(regions_by),
        "bytes": {k: v for k, v in bytes_by.items()},
        "byte_share": {k: round(v / total, 6) for k, v in bytes_by.items()},
        "unresolved_by_reason": dict(why),
        "contents_entries": sum(p["entries"] for p in plist),
        "contents_keyed": sum(p["keyed"] for p in plist),
        "established": sum(p["established"] for p in plist),
        "entries_without_heading": sum(p["missing"] for p in plist),
        "regression": {"cases": len(reg_results), "passed": sum(r["ok"] for r in reg_results),
                       "results": reg_results},
        "segmentation_faults": {"cases": len(seg_results), "passed": sum(r["ok"] for r in seg_results),
                                "results": seg_results},
        "mutants": mut_report,
        "metamorphic": {"sample_every": a.sample, "results": meta_report, "violations": meta_viol},
        "differential": {"index_keys": diff["index_keys"], "recovered": len(diff["recovered"]),
                         "absent": len(diff["absent"]), "silent_concatenation": alarms},
        "extraction": {"bound": len(plist) - len(no_receipt), "without_receipt": no_receipt,
                       "mismatch": receipt_mismatch},
        "failures": failures,
    }
    out.mkdir(parents=True, exist_ok=True)
    with (out / "partitions.jsonl").open("w", encoding="utf-8") as f:
        for p in plist:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n",
                                      encoding="utf-8")
    (out / "differential.json").write_text(json.dumps(diff, ensure_ascii=False, indent=1) + "\n",
                                           encoding="utf-8")
    print(f"ingest_corpus: {len(plist)} issues; established {summary['established']}; "
          f"unresolved {summary['byte_share'].get('unresolved', 0):.4%} of bytes "
          f"({regions_by['unresolved']} regions); regression {summary['regression']['passed']}/"
          f"{summary['regression']['cases']}; index {diff['index_keys']}; recovered "
          f"{len(diff['recovered'])}")
    for name, m in mut_report.items():
        print(f"  mutant {name}: {len(m['affected'])} cases unresolved, "
              f"{len(m['concatenated'])} concatenated")
    print(f"  metamorphic: {meta_report}")
    print(f"  extraction receipts bound: {len(plist) - len(no_receipt)}; without a receipt: {no_receipt}")
    for f in failures:
        print("FAIL", f)
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
