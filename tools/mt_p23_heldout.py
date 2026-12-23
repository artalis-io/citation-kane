#!/usr/bin/env python3
"""Experimental A3, Phase 2.3: the sealed held-out correctness audit
(docs/a3/mt-p23-heldout-registration.md).

**Frame.** The Phase 2 universe (`eval/a3/phase2/samples/samples.json`), less:
- every unit in a Phase 2 reader packet or key (first, second or third reader);
- every unit whose address, or an ancestor's, is named in an A3 document, fixture, tool or
  formal model at the frozen commit (`--commit`), i.e. anything development has inspected.

**Strata.**
- `CH` (census): every frame unit with at least one dated operation by 2026-12-31 on the unit,
  an ancestor or, for an inserted unit, a descendant. Operations are ledger v3.1's first order
  plus the Mt.'s one certain structural repeal (chapter XVII, TV/2016/49, 2016-09-01).
- `UN` (sample): `UN_N` frame units with no such operation, drawn without replacement.
- `TX` (targeted, separate): existence transitions; for `TX_N` insertions or repeals on frame
  units, the day before and the day the operation takes effect.

**One date per provision** in CH and UN, drawn uniformly from the calendar days in
[first effective operation (CH) or 2012-01-06 (UN), or an inserted unit's first date, 2026-12-31],
excluding every development date (`--dev-dates`). TX is reported separately and never pooled.

**Seed.** Secret (`--seed-file`), committed by its SHA-256 in the registration before the draw
and revealed at execution, so the sample cannot be regenerated from the repository.

**Sealing.** `--draw` writes the sample only under `eval/a3/p23/heldout/` and prints only frame
sizes, stratum counts and the sample's SHA-256. Without `--draw` the tool prints frame sizes only.

  tools/mt_p23_heldout.py --repo DIR --commit SHA --phase2 DIR --ledger V3.1 --dev-dates F...
                          [--draw --seed-file F --out DIR]
"""
import argparse
import datetime
import hashlib
import json
import os
import random
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from mt_phase2_samples import address, chain, effective  # noqa: E402

UN_N = 150
TX_N = 25
LAST = "2026-12-31"
FIRST = "2012-01-06"
CH17 = {"instrument": "TV/2016/49", "carrier": "§ 10 b)", "effective": "2016-09-01",
        "chapter": "fejezet:XVII"}
NAMED_PATHS = re.compile(r"^(docs/a3/|test/fixtures/a3|tools/(mt_|a3_|test_mth)|formal/lifecycle/)")
ADDR = re.compile(r"§\s?(\d+(?:/[A-Z])?)\.?((?:\s\(\d+[a-z]?\))?(?:\s[a-z]{1,2}\))?(?:\s[a-z]{1,2}\))?)")
SEALED = "/eval/a3/p23/heldout"


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def units_in(o, out):
    if isinstance(o, dict):
        if isinstance(o.get("unit"), str):
            out.add(o["unit"])
        for v in o.values():
            units_in(v, out)
    elif isinstance(o, list):
        for v in o:
            units_in(v, out)
    return out


def named_addresses(repo, commit):
    files = subprocess.run(["git", "-C", repo, "ls-tree", "-r", "--name-only", commit],
                           check=True, capture_output=True, text=True, encoding="utf-8").stdout.split("\n")
    named, used = set(), []
    for f in sorted(x for x in files if NAMED_PATHS.match(x)):
        if f == "docs/a3/mt-p23-heldout-registration.md":
            continue
        b = subprocess.run(["git", "-C", repo, "show", f"{commit}:{f}"], check=True,
                           capture_output=True).stdout
        try:
            t = b.decode("utf-8")
        except UnicodeDecodeError:
            continue
        used.append(f)
        for m in ADDR.finditer(t):
            named.add(("§ " + m.group(1) + m.group(2)).strip())
    return named, used


def days(lo, hi, exclude):
    d0 = datetime.date.fromisoformat(lo)
    d1 = datetime.date.fromisoformat(hi)
    out = []
    while d0 <= d1:
        s = d0.isoformat()
        if s not in exclude:
            out.append(s)
        d0 += datetime.timedelta(days=1)
    return out


def section(unit):
    m = re.match(r"§ \d+(?:/[A-Z])?", unit)
    return m.group(0) if m else unit.split("#")[0]


def prev_day(s):
    return (datetime.date.fromisoformat(s) - datetime.timedelta(days=1)).isoformat()


def build(a):
    smp = json.load(open(os.path.join(a.phase2, "samples", "samples.json"), encoding="utf-8"))
    universe = smp["universe"]
    base = json.load(open(smp["inputs"]["base"]["path"], encoding="utf-8"))
    read = set()
    rd = os.path.join(a.phase2, "readers")
    for root, _, fs in os.walk(rd):
        for f in fs:
            if f.endswith(".json"):
                try:
                    units_in(json.load(open(os.path.join(root, f), encoding="utf-8")), read)
                except (ValueError, OSError):
                    pass
    named, used = named_addresses(a.repo, a.commit)
    exclude_dates = set()
    for f in a.dev_dates:
        t = open(f, encoding="utf-8").read()
        exclude_dates |= set(re.findall(r"\d{4}-\d{2}-\d{2}", t))

    L = json.load(open(a.ledger, encoding="utf-8"))
    det = {}
    for s in L.get("second_order_reaching", []):
        d = re.search(r"(\d{4}-\d{2}-\d{2})", s.get("commences") or "")
        if not (d and s.get("amended_act")):
            continue
        for u in s.get("mt_units") or []:
            m = re.match(r"(\d+(?:/[A-Z])?)\. alcím", u)
            if m:
                det[(s["amended_act"], "alcím:" + m.group(1))] = d.group(1)
        sec = re.search(r"(\d+)", s.get("amended") or "")
        if sec:
            det[(s["amended_act"], "§sec" + sec.group(1))] = d.group(1)
    ops = []
    for n, o in enumerate(L["first_order"]):
        if o["operation"] == "OTHER" or o["instrument"] == "H/2023/AB/8":
            continue
        eff = effective(o, det)
        if eff:
            ops.append({"id": f"ledger:{n:03d}", "op": o["operation"], "instrument": o["instrument"],
                        "targets": address(o["mt_unit"]), "effective": eff})
    ch = next(u for u in base["units"] if u["address"] == CH17["chapter"])
    nxt = min(u["spans"]["text"][0] for u in base["units"]
              if u["kind"] == "chapter" and u["spans"]["text"][0] > ch["spans"]["text"][0])
    members = [u["address"] for u in base["units"]
               if ch["spans"]["text"][0] <= u["spans"]["text"][0] < nxt]
    ops.append({"id": "structural:TV/2016/49", "op": "REPEAL_STRUCTURAL", "instrument": CH17["instrument"],
                "targets": members, "effective": CH17["effective"]})

    inserted = {u["unit"]: u["from"] for u in universe if u["origin"] == "ledger"}

    def touching(unit):
        b = unit.split("#")[0]
        anc = set(chain(b)) | ({b} if unit.endswith("#title") else set())
        out = []
        for o in ops:
            if o["effective"] > LAST:
                continue
            if any(t in anc or (unit in inserted and t.startswith(b + " ")) for t in o["targets"]):
                out.append(o)
        return out

    frame, excl = [], {"read": 0, "named": 0}
    for u in universe:
        un = u["unit"]
        if un in read:
            excl["read"] += 1
            continue
        if any(c in named for c in chain(un.split("#")[0])):
            excl["named"] += 1
            continue
        t = touching(un)
        frame.append({"unit": un, "origin": u["origin"], "from": u["from"], "ops": t})
    return {"universe": len(universe), "read_units": len(read), "named_addresses": len(named),
            "named_files": used, "excluded": excl, "dev_dates": sorted(exclude_dates),
            "frame": frame, "ops": ops}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--phase2", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--dev-dates", nargs="+", required=True)
    ap.add_argument("--draw", action="store_true")
    ap.add_argument("--seed-file")
    ap.add_argument("--out")
    a = ap.parse_args()
    B = build(a)
    fr = B["frame"]
    CH = [f for f in fr if f["ops"]]
    UN = [f for f in fr if not f["ops"]]
    tx_frame = [(f["unit"], o) for f in CH for o in f["ops"]
                if o["op"] in ("INSERT", "REPEAL", "REPEAL_STRUCTURAL")]
    summary = {"universe": B["universe"], "read_units": B["read_units"],
               "named_addresses": B["named_addresses"], "named_files": len(B["named_files"]),
               "excluded": B["excluded"], "frame": len(fr), "CH_census": len(CH), "UN_frame": len(UN),
               "UN_sample": min(UN_N, len(UN)), "TX_frame": len(tx_frame), "TX_ops": min(TX_N, len(tx_frame)),
               "dev_dates": len(B["dev_dates"]),
               "CH_sections": len({section(c["unit"]) for c in CH}),
               "CH_v2_changed": sum(1 for c in CH if any(o["id"].startswith("ledger:") for o in c["ops"]))}
    if not a.draw:
        print(json.dumps(summary, ensure_ascii=False))
        return
    if not (a.seed_file and a.out):
        sys.exit("--draw needs --seed-file and --out")
    out = os.path.realpath(a.out)
    if SEALED not in out:
        sys.exit(f"refused: the sealed sample is written only under {SEALED}")
    seed = open(a.seed_file, "rb").read().strip()
    rng = random.Random(seed + b"/mt-p23-heldout")
    excl = set(B["dev_dates"])
    items = []
    for f in sorted(CH, key=lambda f: f["unit"]):
        lo = max(min(o["effective"] for o in f["ops"]), f["from"] or FIRST)
        d = rng.choice(days(lo, LAST, excl))
        v2 = any(o["id"].startswith("ledger:") and o["effective"] <= d for o in f["ops"])
        items.append({"stratum": "CH", "unit": f["unit"], "date": d,
                      "ops_by_date": [o["id"] for o in f["ops"] if o["effective"] <= d],
                      "instruments_by_date": sorted({o["instrument"] for o in f["ops"] if o["effective"] <= d}),
                      "v2_changed": v2})
    un = sorted(UN, key=lambda f: f["unit"])
    for f in rng.sample(un, min(UN_N, len(un))):
        d = rng.choice(days(f["from"] or FIRST, LAST, excl))
        items.append({"stratum": "UN", "unit": f["unit"], "date": d, "ops_by_date": [],
                      "instruments_by_date": [], "v2_changed": False})
    tx = sorted(tx_frame, key=lambda x: (x[0], x[1]["id"]))
    for unit, o in rng.sample(tx, min(TX_N, len(tx))):
        for d in (prev_day(o["effective"]), o["effective"]):
            items.append({"stratum": "TX", "unit": unit, "date": d, "op": o["id"], "kind": o["op"],
                          "instrument": o["instrument"]})
    os.makedirs(out, exist_ok=True)
    doc = {"version": "cik-a3-mt-p23-heldout/1", "commit": a.commit,
           "inputs": {"ledger_sha256": sha_bytes(open(a.ledger, "rb").read()),
                      "samples_sha256": sha_bytes(open(os.path.join(a.phase2, "samples", "samples.json"), "rb").read())},
           "seed_sha256": sha_bytes(seed), "summary": summary, "named_files": B["named_files"],
           "dev_dates": B["dev_dates"], "items": items}
    p = os.path.join(out, "heldout.json")
    b = json.dumps(doc, ensure_ascii=False, indent=1).encode("utf-8")
    open(p, "wb").write(b)
    print(json.dumps({**summary, "items": {s: sum(1 for i in items if i["stratum"] == s) for s in ("CH", "UN", "TX")},
                      "seed_sha256": sha_bytes(seed), "sample_sha256": sha_bytes(b)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
