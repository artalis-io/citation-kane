#!/usr/bin/env python3
"""Experimental A3, Phase 2: the P samples and the blind reader packets
(docs/a3/mt-phase2-preregistration.md §5).

**P (uncertainty precision).** For each registered mode, unit-dates of the universe at the main
dates that the mode reports present and undetermined. They are stratified by blocker family:
- **time:** a held event whose time is unresolved;
- **held_record:** a held event (a record below application, or a mode C payload not found);
- **refusal:** a refused event;
- **inherited:** any other cause, such as uncertain input, a same-date conflict, or an ancestor
  or descendant.
The 60 are split equally over the non-empty families, and any remainder goes to the families
with room, in that order. Each family is drawn as a full permutation with seed
`20261217/mt-phase2/P/<mode>/<family>`. P is drawn from the mode's *states* only. The readers
never see them.

**Packets.** Every item of U (each stratum's permutation, up to its allocation plus a 15%
reserve), P, T and F is grouped by its section. Each packet holds whole sections and up to
about 24 items. An item lists:
- what to rebuild: a unit at a date, an operation's full new text, or a unit's promulgated text;
- the base PDF page where the unit's section starts;
- the ledger v2 entries on the unit, its ancestors and its descendants, each with its
  instrument, carrier, operation, scope, old text, commencement and PDF page.

No mode output, event or engine state is written into a packet.

  tools/mt_phase2_readers.py --phase2 DIR --ledger V2 --index INDEX --pdf-dir PDFS --out DIR
"""
import argparse
import collections
import json
import os
import random
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(__file__))
from mt_phase2_samples import MAIN, SEED, U_ALLOC, address, effective  # noqa: E402
from mt_phase2_score import ancestry, containers  # noqa: E402
import a3_engine_config  # noqa: E402  (the run validator, docs/a3/mt-p23-guard.md)

FAM = ("time", "held_record", "refusal", "inherited")
P_N = 60
RESERVE = 0.15
PACKET = 24


def family(u):
    codes = [b["code"] for b in u["blockers"]]
    for b in u["blockers"]:
        if b["code"] == "held":
            inp = json.dumps(b.get("input") or [])
            if "time_unresolved" in inp or "uncovered_formula" in inp:
                return "time"
    if "held" in codes:
        return "held_record"
    if "refused" in codes:
        return "refusal"
    return "inherited"


def section_of(unit):
    a = unit.split("#")[0]
    m = re.match(r"(§ \d+(?:/[A-Z])?)", a)
    return m.group(1) if m else a


def base_pages(pdf):
    """section number -> first PDF page where "N. §" starts a line."""
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.check_output(["pdfinfo", pdf]).decode()).group(1))
    out = {}
    for p in range(1, n + 1):
        t = subprocess.check_output(["pdftotext", "-layout", "-f", str(p), "-l", str(p), pdf, "-"]).decode("utf-8", "replace")
        for m in re.finditer(r"(?m)^\s*(\d+(?:/[A-Z])?)\.\s*§", t):
            out.setdefault(m.group(1), p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase2", required=True)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--index", required=True)
    ap.add_argument("--pdf-dir", required=True)
    ap.add_argument("--out", required=True)
    a3_engine_config.add_legacy_argument(ap)
    a = ap.parse_args()
    P = a.phase2
    G = a3_engine_config.guard("mt_phase2_readers", a)
    mode_runs = {m: G.open(os.path.join(P, "modes", m)) for m in "ABC"}
    G.ready()
    S = json.load(open(os.path.join(P, "samples", "samples.json")))
    base = json.load(open(os.path.join(P, "base", "mt-base.json")))
    cont = containers(base["units"])
    L = json.load(open(a.ledger))
    idx = {}
    for line in open(a.index, encoding="utf-8"):
        x = json.loads(line)
        idx[x["key"]] = x
    universe = {u["unit"]: u for u in S["universe"]}

    # P samples, from the states of each registered mode.
    Psamp = {}
    for m in "ABC":
        fr = {f: [] for f in FAM}
        for d in MAIN:
            st = mode_runs[m].state(d)
            for un, u in universe.items():
                if u["from"] and d < u["from"]:
                    continue
                s = st.get(un.split("#")[0])
                if s is None:
                    continue
                det = s["own_determined"] if un.endswith("#title") else s["determined"]
                if det:
                    continue
                fr[family(s)].append({"unit": un, "date": d})
        nonempty = [f for f in FAM if fr[f]]
        alloc = {f: 0 for f in FAM}
        left = P_N
        while left and any(alloc[f] < len(fr[f]) for f in nonempty):
            for f in nonempty:
                if left and alloc[f] < len(fr[f]):
                    alloc[f] += 1
                    left -= 1
        Psamp[m] = {}
        for f in FAM:
            order = list(fr[f])
            random.Random(SEED + f"P/{m}/{f}").shuffle(order)
            Psamp[m][f] = {"frame_size": len(fr[f]), "allocation": alloc[f], "sample": order[:alloc[f]]}

    # Ledger entries by unit.
    det = {}
    for s in L.get("second_order_reaching", []):
        dm = re.search(r"(\d{4}-\d{2}-\d{2})", s.get("commences") or "")
        if dm and s.get("amended_act"):
            for u in s.get("mt_units") or []:
                mm = re.match(r"(\d+(?:/[A-Z])?)\. alcím", u)
                if mm:
                    det[(s["amended_act"], "alcím:" + mm.group(1))] = dm.group(1)
            sec = re.search(r"(\d+)", s.get("amended") or "")
            if sec:
                det[(s["amended_act"], "§sec" + sec.group(1))] = dm.group(1)
    entries = []
    for n, o in enumerate(L["first_order"]):
        inst = o["instrument"]
        issue = idx[inst]["issue"] if inst in idx else None
        entries.append({"entry": f"ledger:{n:03d}", "instrument": inst, "carrier": o["carrier"],
                        "operation": o["operation"], "mt_unit": o["mt_unit"], "scope": o.get("scope"),
                        "old_text": o.get("old_text"), "new_text_head": o.get("new_text_head"),
                        "new_text_tail": o.get("new_text_tail"), "commences": o.get("commences"),
                        "effective": effective(o, det),
                        "pdf": os.path.join(a.pdf_dir, issue + ".pdf") if issue else None,
                        "pdf_page": (o.get("where") or {}).get("pdf_page"),
                        "_targets": address(o["mt_unit"])})

    def entries_for(unit):
        b = unit.split("#")[0]
        anc = set(ancestry(b, cont))
        out = []
        for e in entries:
            if any(t in anc or t.startswith(b + " ") for t in e["_targets"]):
                out.append({k: v for k, v in e.items() if not k.startswith("_")})
        return sorted(out, key=lambda e: (e["effective"] or "9999", e["entry"]))

    pages = base_pages(os.path.join(a.pdf_dir, "2012-002.pdf"))
    items = []
    for s, v in S["U"].items():
        k = int(round(U_ALLOC[s] * (1 + RESERVE)))
        for i, x in enumerate(v["order"][:k]):
            items.append({"sample": "U", "stratum": s, "rank": i, "reserve": i >= U_ALLOC[s],
                          "task": "unit_at_date", "unit": x["unit"], "date": x["date"]})
    for m in "ABC":
        for f, v in Psamp[m].items():
            for i, x in enumerate(v["sample"]):
                items.append({"sample": f"P/{m}", "stratum": f, "rank": i, "reserve": False,
                              "task": "unit_at_date", "unit": x["unit"], "date": x["date"]})
    for k, v in S["T"].items():
        for i, x in enumerate(v["sample"]):
            items.append({"sample": "T", "stratum": k, "rank": i, "reserve": False,
                          "task": "operation_new_text", "entry": x["ledger"], "unit": address(x["unit"])[0]})
    for k, v in S["F"].items():
        for i, x in enumerate(v["sample"]):
            items.append({"sample": "F", "stratum": k, "rank": i, "reserve": False,
                          "task": "promulgated_text", "unit": x, "date": "2012-01-06"})

    # One reading per (task, unit, date) or (task, entry); samples share readings.
    reads = collections.OrderedDict()
    for it in items:
        key = (it["task"], it.get("entry") or it["unit"], it.get("date"))
        reads.setdefault(key, {"task": it["task"], "unit": it["unit"], "date": it.get("date"),
                               "entry": it.get("entry"), "samples": []})
        reads[key]["samples"].append({k: it[k] for k in ("sample", "stratum", "rank", "reserve")})
    by_sec = collections.OrderedDict()
    for r in reads.values():
        by_sec.setdefault(section_of(r["unit"]), []).append(r)
    packets, cur = [], []
    for sec in sorted(by_sec, key=lambda s: (not s.startswith("§"), int(re.search(r"\d+", s).group()) if re.search(r"\d+", s) else 0, s)):
        if cur and len(cur) + len(by_sec[sec]) > PACKET:
            packets.append(cur)
            cur = []
        cur.extend(by_sec[sec])
    if cur:
        packets.append(cur)

    os.makedirs(os.path.join(a.out, "packets"), exist_ok=True)
    os.makedirs(os.path.join(a.out, "answers"), exist_ok=True)
    ledger_by_id = {e["entry"]: {k: v for k, v in e.items() if not k.startswith("_")} for e in entries}
    for i, pk in enumerate(packets):
        out = []
        for j, r in enumerate(pk):
            sec = section_of(r["unit"])
            num = re.match(r"§ (\d+(?:/[A-Z])?)", sec)
            it = {"item": f"R{i:02d}-{j:02d}", "task": r["task"], "unit": r["unit"], "date": r["date"],
                  "base_pdf": os.path.join(a.pdf_dir, "2012-002.pdf"),
                  "base_pdf_page": pages.get(num.group(1)) if num else None}
            if r["task"] == "operation_new_text":
                it["entry"] = ledger_by_id[r["entry"]]
            else:
                it["ledger_entries"] = entries_for(r["unit"])
            out.append(it)
        G.dump({"packet": f"R{i:02d}", "items": out}, os.path.join(a.out, "packets", f"R{i:02d}.json"),
               ensure_ascii=False, indent=1)
    key = {"version": "cik-a3-mt-phase2-readers/1", "P": Psamp,
           "items": [{"item": f"R{i:02d}-{j:02d}", "task": r["task"], "unit": r["unit"], "date": r["date"],
                      "entry": r["entry"], "samples": r["samples"]}
                     for i, pk in enumerate(packets) for j, r in enumerate(pk)]}
    G.dump(key, os.path.join(a.out, "key.json"), ensure_ascii=False, indent=1)
    print(json.dumps({"items": len(items), "reads": len(reads), "packets": len(packets),
                      "P": {m: {f: (v["frame_size"], v["allocation"]) for f, v in Psamp[m].items()} for m in Psamp}}))


if __name__ == "__main__":
    main()
