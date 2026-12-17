#!/usr/bin/env python3
"""Experimental A3, Phase 1: build ledger-reader packets from the sealed discovery output.

**A packet holds**, for each candidate:
- the instrument key;
- the view (when the instrument is segmented);
- the issue text and PDF;
- the PDF page range of the instrument region;
- every discovery hit, with its issue line, PDF page and context.

**What it leaves out:** nothing from the parser's records, inventory or account.

**PDF pages.** They are counted from the form feeds in the raw issue text: page = form feeds
before the offset, plus 1.

**The negative sample.** It is drawn here too, by a seeded draw over instrument regions from
2012 onward that no route hit. It has two strata, 50 acts and 50 other instruments. It is
written to the packets with no hits, marked `negative: true`.

**Round 2** (`--round2 R1_CANDIDATES`). Only candidates new since round 1 are packeted. Acts,
Constitutional Court decisions and unsegmented regions are all taken: only they can amend an
act or annul its provisions. Decrees cannot amend an act, so they are not read in full; a seeded
control sample of `--decree-control` of them (default 30) is read to test that rule. No new
negative sample is drawn. Packets are numbered `L2-NNN`.

  tools/mt_ledger_packets.py DATA_DIR DISCOVERY_DIR OUT_DIR [--round2 R1_CANDIDATES [--decree-control N]]
"""
import bisect
import json
import os
import random
import sys


def main():
    data, disc, out = sys.argv[1:4]
    round2 = None
    decree_control = 30
    for i, a_ in enumerate(sys.argv):
        if a_ == "--round2":
            round2 = sys.argv[i + 1]
        if a_ == "--decree-control":
            decree_control = int(sys.argv[i + 1])
    os.makedirs(out, exist_ok=True)
    idx = [json.loads(l) for l in open(os.path.join(data, "eval", "a2c6", "devq", "views", "mk",
                                                    "instruments", "index.jsonl"))]
    by_key = {}
    for r in idx:
        by_key.setdefault(r["key"], []).append(r)
    hits = {}
    for h in map(json.loads, open(os.path.join(disc, "hits.jsonl"))):
        hits.setdefault(h["instrument"], []).append(h)
    cands = [json.loads(l) for l in open(os.path.join(disc, "candidates.jsonl"))]
    control = []
    if round2:
        r1 = {json.loads(l)["instrument"] for l in open(round2)}
        new = [c for c in cands if c["instrument"] not in r1]
        decrees = [c for c in new if c["instrument"].startswith("R/")]
        cands = [c for c in new if not c["instrument"].startswith("R/")]
        control = random.Random("20261218/mt-ledger/r2-decree-control").sample(
            decrees, min(decree_control, len(decrees)))
        control_keys = {c["instrument"] for c in control}
        cands += control
    ff_cache = {}

    def pages(issue):
        if issue not in ff_cache:
            b = open(os.path.join(data, "mk", "text-raw", issue + ".txt"), "rb").read()
            ff_cache[issue] = [i for i, c in enumerate(b) if c == 12]
        return ff_cache[issue]

    def page_of(issue, byte):
        return bisect.bisect_right(pages(issue), byte) + 1

    def packet(key, issue, file, heading, hs, negative=False, region=None):
        p = {"candidate": key, "issue": issue, "negative": negative, "heading": heading,
             "issue_text": os.path.join(data, "mk", "text-raw", issue + ".txt"),
             "pdf": os.path.join(data, "mk", "pdf", issue + ".pdf"),
             "view": os.path.join(data, "eval", "a2c6", "devq", "views", "mk", "instruments", file) if file else None}
        if region:
            p["pdf_pages"] = [page_of(issue, region["start"]), page_of(issue, max(region["start"], region["end"] - 1))]
        elif hs:
            ps = sorted(page_of(issue, h["byte"]) for h in hs)
            p["pdf_pages"] = [ps[0], ps[-1]]
        p["hits"] = [{"route": h["route"], "issue_line": h["line"], "pdf_page": page_of(issue, h["byte"]),
                      "match": h["match"], "context": h["context"]} for h in hs]
        return p

    packets = []
    seen = set()
    for c in cands:
        key = c["instrument"]
        regs = [r for r in by_key.get(key, []) if r["issue"] == c["issue"]]
        reg = regs[0] if regs else None
        packets.append(packet(key, c["issue"], c.get("file"), c.get("heading"), hits.get(key, []), region=reg))
        seen.add((key, c["issue"]))
    if round2:
        rng = random.Random("20261218/mt-ledger/r2-order")
        rng.shuffle(packets)
        for i, p in enumerate(packets, 1):
            p["packet"] = f"L2-{i:03d}"
            p["decree_control"] = p["candidate"] in control_keys
            with open(os.path.join(out, p["packet"] + ".json"), "w") as f:
                json.dump(p, f, ensure_ascii=False, indent=1)
        manifest = [{"packet": p["packet"], "candidate": p["candidate"], "issue": p["issue"],
                     "decree_control": p["decree_control"], "pages": p.get("pdf_pages"),
                     "hits": len(p["hits"])} for p in packets]
        json.dump({"round": 2, "new_candidates": len(new), "decrees_new": len(decrees),
                   "decree_control": len(control), "packets": manifest},
                  open(os.path.join(out, "manifest.json"), "w"), ensure_ascii=False, indent=1)
        print(len(packets), "round-2 packets;", len(control), "decree controls of", len(decrees))
        return
    rng = random.Random("20261218/mt-ledger/negative")
    pool_acts = [r for r in idx if r["issue"] >= "2012" and r["kind"] == "act" and (r["key"], r["issue"]) not in seen]
    pool_other = [r for r in idx if r["issue"] >= "2012" and r["kind"] != "act" and (r["key"], r["issue"]) not in seen]
    neg = rng.sample(pool_acts, 50) + rng.sample(pool_other, 50)
    for r in neg:
        packets.append(packet(r["key"], r["issue"], r["file"], r.get("heading"), [], negative=True, region=r))
    rng.shuffle(packets)
    for i, p in enumerate(packets, 1):
        p["packet"] = f"L-{i:03d}"
        with open(os.path.join(out, p["packet"] + ".json"), "w") as f:
            json.dump(p, f, ensure_ascii=False, indent=1)
    manifest = [{"packet": p["packet"], "candidate": p["candidate"], "issue": p["issue"], "negative": p["negative"],
                 "pages": p.get("pdf_pages"), "hits": len(p["hits"])} for p in packets]
    json.dump({"seed": "20261218/mt-ledger/negative", "pool_acts": len(pool_acts), "pool_other": len(pool_other),
               "packets": manifest}, open(os.path.join(out, "manifest.json"), "w"), ensure_ascii=False, indent=1)
    print(len(packets), "packets;", sum(p["negative"] for p in packets), "negative")


if __name__ == "__main__":
    main()
