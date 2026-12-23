#!/usr/bin/env python3
"""Corpus-wide differential of the amendment finder against a qualified baseline (A0/A2 gate).

Usage: finder_diff.py [--baseline-ref finder-frozen-2026-12-13] [--data DIR]
                      [--scanner build/cik-scan] [--jobs 4] [--since 2012]
                      [--explained FILE] --out DIFF.jsonl

Runs the current tools/find_amendments.py and the baseline version (from the
git ref, kept indefinitely as the reproducible historical baseline) over
every instrument of the archive, for every act each instrument cites outside
quotation marks, on the same scanner output. Writes one JSON line per
difference:
- "new_sentence": a sentence the current finder accepts and the baseline
  did not (review or classify);
- "lost_sentence": one the baseline accepted and the current finder does
  not (explain before qualification);
- "new_instrument" / "lost_instrument": the same at the level of an
  (amending instrument, amended act) pair;
- "refused_by_norms": a pair the baseline accepted that the hierarchy of
  norms (find_amendments.can_amend) now refuses: an EU act or the
  Fundamental Law as target. Counted apart; not a loss.
Each line holds the instrument, the act, the citation's byte offset and
the first words at it.

The gate classifies every loss (review of 2026-12-14):
- known_gap: the current finder reports a gap there (an instruction may be
  hidden in a quotation; src/quote/quote.h): accepted with that limitation;
- relocated: the pair's next accepted sentence follows with no amendment
  formula outside quotations between: decided here, accepted;
- correct_removal / known_extraction: adjudicated, from --explained (JSONL
  {"instrument", "act", "at", "class", "explanation"}, or without "at" for a
  lost pair): accepted;
- genuine_silent_loss, or no class: fails.
The script exits 1 if any loss fails, and reports the counts by class.
Python standard library only.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import types
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import find_amendments as cur  # noqa: E402

_baseline = None


def baseline_module(ref):
    """The baseline finder's sentence logic, as a function of (key, text, citations)."""
    src = subprocess.run(["git", "-C", str(ROOT), "show", f"{ref}:tools/find_amendments.py"],
                         capture_output=True, text=True, encoding="utf-8", check=True).stdout
    mod = types.ModuleType("baseline")
    if "def amending_sentences(" in src:
        exec(src, mod.__dict__)
        return mod.amending_sentences
    # the frozen finder (2026-12-13) has the logic inline in main(): lift it out
    body = src[src.index('            b = t.encode("utf-8")'):src.index("            if sentences:")]
    lines = body.replace("a.key", "a_key").splitlines()
    fn = "def baseline_sentences(a_key, t, cs):\n" + "\n".join(
        l[8:] if l.startswith("        ") else l for l in lines) + "\n    return sentences\n"
    exec(src.split("def main():")[0] + fn, mod.__dict__)
    return mod.baseline_sentences


def work(args):
    recs, ref, scanner, data, dump = args
    cur.QUOTE_DUMP = dump
    global _baseline
    if _baseline is None:
        _baseline = baseline_module(ref)
    d = Path(data) / "mk" / "instruments"
    out = []
    texts = [cur.operative(r, (d / r["file"]).read_text(encoding="utf-8")) for r in recs]
    keep = [(r, t) for r, t in zip(recs, texts) if cur.FORMULA.search(t)]
    if not keep:
        return out
    qas = cur.quote_analysis([(t, r["key"]) for r, t in keep])
    for (r, t), cs, qa in zip(keep, cur.scan(scanner, [(t, r["date"]) for r, t in keep]), qas):
        b = t.encode("utf-8")
        q = [(x[0], x[1]) for x in qa["quotes"]]
        # the text with quoted contents masked, for the relocation test
        masked = bytearray(b)
        for s0, e0 in q:
            masked[s0:e0] = b" " * (e0 - s0)
        keys = {x.split(" ")[0] for c in cs if not any(s <= c["start"] < e for s, e in q)
                for x in cur.targets_of(c) if x}
        for key in sorted(keys):
            if key == r["key"]:
                continue
            if not cur.can_amend(r["key"], key):
                # refused by the hierarchy of norms: reported apart, so the
                # baseline's such pairs are counted, not silently dropped
                if _baseline(key, t, cs):
                    out.append({"kind": "refused_by_norms", "instrument": r["key"], "act": key})
                continue
            old = {x["at"] for x in _baseline(key, t, cs)}
            found = cur.amending_sentences(key, t, cs, qa=qa)
            new = {x["at"] for x in found if not x.get("gap")}
            gaps = {x["at"] for x in found if x.get("gap")}
            words = lambda at: b[at:at + 60].decode("utf-8", "replace")
            for at in sorted(new - old):
                out.append({"kind": "new_sentence", "instrument": r["key"], "act": key, "at": at, "words": words(at)})
            for at in sorted(old - new):
                # decisive classes, decided here: the current finder reports a
                # gap there; or the pair's next accepted sentence follows with
                # no amendment formula outside quotations between (the lost
                # citation carried no instruction of its own: a heading)
                auto = None
                if at in gaps:
                    auto = "known_gap"
                else:
                    nxt = min((x for x in new if x > at), default=None)
                    if nxt is not None and nxt - at <= 1500:
                        mb = bytes(masked[at:nxt]).decode("utf-8", "replace")
                        if not cur.FORMULA.search(mb):
                            auto = "relocated"
                out.append({"kind": "lost_sentence", "instrument": r["key"], "act": key, "at": at,
                            "words": words(at), "auto": auto})
            if new and not old:
                out.append({"kind": "new_instrument", "instrument": r["key"], "act": key})
            if old and not new:
                out.append({"kind": "lost_instrument", "instrument": r["key"], "act": key})
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--baseline-ref", default="finder-frozen-2026-12-13")
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--scanner", default=str(ROOT / "build" / "cik-scan"))
    ap.add_argument("--quote-dump", default=cur.QUOTE_DUMP)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--since", default="2012")
    ap.add_argument("--explained")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    d = Path(a.data) / "mk" / "instruments"
    recs = [r for r in map(json.loads, open(d / "index.jsonl", encoding="utf-8"))
            if r["key"] and r["date"] and r["date"] >= a.since]
    chunks = [(recs[i:i + 100], a.baseline_ref, a.scanner, a.data, a.quote_dump) for i in range(0, len(recs), 100)]
    diffs = []
    with ProcessPoolExecutor(a.jobs) as ex:
        for part in ex.map(work, chunks):
            diffs.extend(part)
    with open(a.out, "w", encoding="utf-8") as f:
        for x in diffs:
            f.write(json.dumps(x, ensure_ascii=False) + "\n")
    counts = collections.Counter(x["kind"] for x in diffs)
    # the release classes: accepted are correct removals, relocated
    # instructions and known unsupported extractions (a gap, or an extraction
    # failure adjudicated as such); a genuine silent loss fails, whatever its
    # explanation, and so does a loss with no class
    ACCEPT = {"correct_removal", "relocated", "known_gap", "known_extraction"}
    cls_at, cls_pair = {}, {}
    if a.explained and Path(a.explained).exists():
        for l in open(a.explained, encoding="utf-8"):
            e = json.loads(l)
            if "at" in e:
                cls_at[(e["instrument"], e["act"], e["at"])] = e["class"]
            else:
                cls_pair[(e["instrument"], e["act"])] = e["class"]
    losses = [x for x in diffs if x["kind"].startswith("lost")]
    by_class = collections.Counter()
    failing = []
    for x in losses:
        c = x.get("auto") or cls_at.get((x["instrument"], x["act"], x.get("at"))) or \
            cls_pair.get((x["instrument"], x["act"]))
        by_class[c or "unclassified"] += 1
        if c not in ACCEPT:
            failing.append(x)
    print(f"finder_diff against {a.baseline_ref}: {dict(counts)}")
    print(f"losses {len(losses)} by class {dict(by_class)}; failing {len(failing)}")
    sys.exit(1 if failing else 0)


if __name__ == "__main__":
    main()
