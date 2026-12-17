#!/usr/bin/env python3
"""Experimental A3, Phase 1: discover candidate instruments for the independent Mt. ledger.

**Independence.** The tool reads the raw issue texts of the gazette holdings
(`mk/text-raw/*.txt`) and nothing the parser produced: no records, no inventory and no
uncovered-formula account. The view index is used only to name the instrument region a hit
falls in. A hit outside every indexed region is kept as an *unsegmented* hit, never dropped.

**Discovery routes**, each reported separately:

| Route | What it finds |
| --- | --- |
| R1 | The number citation `2012. évi I. törvény` / `2012. évi I. tv.` |
| R2 | The title or conventional name: "munka törvénykönyv…" in any inflection or case, "Munka Törvénykönyve" |
| R3 | Declared aliases. `(a továbbiakban: X)` right after an R1 or R2 hit declares X; every later use of X in the same instrument is a hit. The bare abbreviation `Mt.` is also counted, separately, because it named the 1992 Code before July 2012 |
| R4 | Amendment, commencement and lifecycle wording within 400 characters after an R1–R3 hit: helyébe … lép, hatályát veszti, egészül ki, szövegrész, hatályba, nem lép hatályba, megsemmisít, helyesbítés |
| R5 | Amendments of amending instruments: citations of instruments given in `--amenders` (a file of citation strings). It is run again after the first ledger round, with the amenders the ledger established |
| R6 | Lifecycle events: Alkotmánybíróság decisions and `Helyesbítés` sections that contain an R1–R3 hit |

**Text normalisation** before matching: õ/ô → ő and û → ű (the 2012 issues use the
look-alikes), and line-end hyphenation is tolerated inside the patterns. Character offsets are
mapped back to byte offsets in the original issue text.

  tools/mt_ledger_discover.py DATA_DIR OUT_DIR [--amenders FILE] [--from 2012]
"""
import argparse
import bisect
import json
import os
import re

TRANS = str.maketrans({"õ": "ő", "ô": "ő", "Õ": "Ő", "Ô": "Ő", "û": "ű", "Û": "Ű"})
WS = r"[\s­]*(?:-\s*\n\s*)?"
R1 = re.compile(r"2012\.\s*évi\s+I\.\s*(?:törvény|tv\.)")
R2 = re.compile(r"munka\s*törvény" + WS + r"köny?v", re.IGNORECASE)
MT = re.compile(r"(?<![0-9A-Za-zÁÉÍÓÖŐÚÜŰáéíóöőúüű.])Mt\.")
ALIAS = re.compile(r"\(\s*a\s+továbbiakban\s*:\s*([^)]{1,40}?)\s*\)")
R4 = re.compile(r"helyébe|hatályát\s+veszti|egészül\s+ki|szövegrész|hatályba|nem\s+lép\s+hatályba|"
                r"megsemmisít|helyesbítés|elhagy|módosul|lép\s+hatályba", re.IGNORECASE)
AB = re.compile(r"Alkotmánybíróság", re.IGNORECASE)
CORR = re.compile(r"Helyesbítés", re.IGNORECASE)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("out")
    ap.add_argument("--amenders")
    ap.add_argument("--from", dest="year_from", default="2012")
    a = ap.parse_args()
    raw = os.path.join(a.data, "mk", "text-raw")
    idx = [json.loads(l) for l in open(os.path.join(a.data, "eval", "a2c6", "devq", "views", "mk",
                                                    "instruments", "index.jsonl"))]
    regions = {}
    for r in idx:
        regions.setdefault(r["issue"], []).append((r["start"], r["end"], r["key"], r["file"], r.get("heading")))
    for v in regions.values():
        v.sort()
    amenders = []
    if a.amenders:
        amenders = [l.strip() for l in open(a.amenders) if l.strip()]
    amender_res = [(s, re.compile(r"\s*".join(map(re.escape, s.split())), re.IGNORECASE)) for s in amenders]
    os.makedirs(a.out, exist_ok=True)
    hits_f = open(os.path.join(a.out, "hits.jsonl"), "w")
    cands = {}
    issues = sorted(f[:-4] for f in os.listdir(raw) if f.endswith(".txt") and f[:4] >= a.year_from)
    for issue in issues:
        orig = open(os.path.join(raw, issue + ".txt"), encoding="utf-8", errors="replace").read()
        text = orig.translate(TRANS)
        # byte offset of each char index, computed lazily via line starts
        enc_prefix = [0]
        lines = orig.split("\n")
        for ln in lines:
            enc_prefix.append(enc_prefix[-1] + len(ln.encode("utf-8")) + 1)
        char_line = [0]
        for ln in lines:
            char_line.append(char_line[-1] + len(ln) + 1)

        def byte_of(ci):
            li = bisect.bisect_right(char_line, ci) - 1
            return enc_prefix[li] + len(orig[char_line[li]:ci].encode("utf-8")), li + 1

        regs = regions.get(issue, [])
        starts = [r[0] for r in regs]

        def region_of(bo):
            i = bisect.bisect_right(starts, bo) - 1
            if i >= 0 and regs[i][0] <= bo < regs[i][1]:
                return regs[i]
            return None

        found = []
        for m in R1.finditer(text):
            found.append(("R1", m.start(), m.end(), m.group(0)))
        for m in R2.finditer(text):
            found.append(("R2", m.start(), m.end(), m.group(0)))
        for m in MT.finditer(text):
            found.append(("R3mt", m.start(), m.end(), m.group(0)))
        anchors = [f for f in found if f[0] in ("R1", "R2")]
        # declared aliases right after an R1/R2 anchor; alias uses within the same region
        alias_by_region = {}
        for _, s, e, _ in anchors:
            m = ALIAS.match(text, e, min(len(text), e + 160)) or ALIAS.search(text, e, min(len(text), e + 160))
            if m and m.start() - e < 160:
                alias = m.group(1).strip()
                bo, _ = byte_of(s)
                reg = region_of(bo)
                alias_by_region.setdefault(reg[2] if reg else issue, set()).add(alias)
                found.append(("R3decl", m.start(), m.end(), alias))
        for rk, aliases in alias_by_region.items():
            for al in aliases:
                if al in ("Mt.",):
                    continue  # counted by R3mt already
                pat = re.compile(r"(?<![0-9A-Za-zÁÉÍÓÖŐÚÜŰáéíóöőúüű])" + re.escape(al) + r"(?![a-záéíóöőúüű])")
                for m in pat.finditer(text):
                    bo, _ = byte_of(m.start())
                    reg = region_of(bo)
                    if (reg[2] if reg else issue) == rk:
                        found.append(("R3use", m.start(), m.end(), al))
        for s_, rx in amender_res:
            for m in rx.finditer(text):
                found.append(("R5", m.start(), m.end(), s_))
        for route, s, e, g in found:
            bo, line = byte_of(s)
            reg = region_of(bo)
            win = text[e:e + 400]
            r4 = bool(R4.search(win)) if route != "R5" else bool(R4.search(win))
            ctx = text[max(0, s - 160):e + 240].replace("\n", " ")
            key = reg[2] if reg else f"UNSEGMENTED:{issue}"
            h = {"issue": issue, "route": route, "byte": bo, "line": line, "match": g, "r4": r4,
                 "instrument": key, "file": reg[3] if reg else None, "heading": reg[4] if reg else None,
                 "ab": bool(AB.search(text[max(0, s - 4000):s])), "context": ctx}
            hits_f.write(json.dumps(h, ensure_ascii=False) + "\n")
            c = cands.setdefault(key, {"instrument": key, "issue": issue, "file": h["file"], "heading": h["heading"],
                                       "routes": {}, "r4": 0, "ab": False, "correction": False, "hits": 0})
            c["routes"][route] = c["routes"].get(route, 0) + 1
            c["hits"] += 1
            c["r4"] += int(r4)
            c["ab"] = c["ab"] or h["ab"]
        # R6: correction sections in the issue mentioning the Mt.
        for m in CORR.finditer(text):
            seg = text[m.start():m.start() + 3000]
            if R1.search(seg) or R2.search(seg):
                bo, line = byte_of(m.start())
                key = f"CORRECTION:{issue}:{line}"
                cands.setdefault(key, {"instrument": key, "issue": issue, "file": None, "heading": "Helyesbítés",
                                       "routes": {"R6": 1}, "r4": 1, "ab": False, "correction": True, "hits": 1})
    hits_f.close()
    with open(os.path.join(a.out, "candidates.jsonl"), "w") as f:
        for k in sorted(cands):
            f.write(json.dumps(cands[k], ensure_ascii=False) + "\n")
    summ = {"issues": len(issues), "candidates": len(cands),
            "by_route": {}, "with_r4": sum(1 for c in cands.values() if c["r4"]),
            "unsegmented": sum(1 for k in cands if k.startswith("UNSEGMENTED")),
            "corrections": sum(1 for k in cands if k.startswith("CORRECTION"))}
    for c in cands.values():
        for r in c["routes"]:
            summ["by_route"][r] = summ["by_route"].get(r, 0) + 1
    json.dump(summ, open(os.path.join(a.out, "summary.json"), "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
