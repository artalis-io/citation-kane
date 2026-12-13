#!/usr/bin/env python3
"""Build gold records from labelled excerpts of Magyar Közlöny text.

Usage: label_mk.py LABELS.jsonl [--data DIR] [--out OUT.jsonl]

Each label line names an excerpt and the citations in it, by exact
substring, so the text is never retyped:

  {"id": "mk-0001", "issue": "2026-193", "lines": [93, 94],
   "date": "2026-12-11", "instrument": "TV/2026/85",
   "marks": [
     {"cite": "2010. évi CLXXXV. törvény (a továbbiakban: Mttv.)\\n108. § (1) bekezdése",
      "status": "resolved", "targets": [{"addr": "TV/2010/185 § 108 (1)"}]},
     {"title": "Mttv.", "instrument": "TV/2010/185"}
   ]}

"lines" is the inclusive 1-based line range of DIR/mk/text/<issue>.txt; the
excerpt keeps its line breaks, as the library would receive them. Marks are
found in order: a citation is searched from the end of the previous citation,
a title (only inside "(a továbbiakban: …)") from the start of the previous
mark, so it may sit inside a citation. "nth" skips earlier matches. The
output records carry the excerpt text, so the gold file works without the
downloaded issues.
Default DIR: ~/artalis.io/data/citation-kane. Python standard library only.
"""

import argparse
import json
import os
import sys
from pathlib import Path


def find(text, needle, start, nth):
    pos = start
    for _ in range(nth):
        i = text.find(needle, pos)
        if i < 0:
            raise ValueError(f"not found after offset {start}: {needle!r}")
        pos = i + 1
    return i


def build(label, data):
    lines = (Path(data) / "mk" / "text" / f"{label['issue']}.txt").read_text(encoding="utf-8").split("\n")
    a, b = label["lines"]
    text = "\n".join(lines[a - 1:b])
    citations, titles = [], []
    cite_end = 0
    last_start = 0
    for m in label["marks"]:
        nth = m.get("nth", 1)
        if "cite" in m:
            i = find(text, m["cite"], cite_end, nth)
            j = i + len(m["cite"])
            c = {k: v for k, v in m.items() if k not in ("cite", "nth")}
            citations.append((i, j, c))
            cite_end, last_start = j, i
        elif "title" in m:
            # Only inside "(a továbbiakban: X)" or "(a továbbiakban együtt: X)".
            for lead in ("továbbiakban: ", "továbbiakban együtt: "):
                try:
                    i = find(text, lead + m["title"] + ")", last_start, nth) + len(lead)
                    break
                except ValueError:
                    continue
            else:
                raise ValueError(f"no definition of {m['title']!r} after offset {last_start}")
            titles.append((i, i + len(m["title"]), m["instrument"]))
            last_start = i
        else:
            raise ValueError("a mark needs cite or title")

    def byte(k):
        return len(text[:k].encode("utf-8"))

    rec = {
        "id": label["id"],
        "source": "mk:" + label["issue"].replace("-", "/").lstrip("0"),
        "text": text,
        "context": {"instrument": label.get("instrument"), "date": label.get("date")},
        "citations": [dict({"start": byte(i), "end": byte(j)}, **c) for i, j, c in citations],
        "short_titles": [{"start": byte(i), "end": byte(j), "abbr": text[i:j], "instrument": inst}
                         for i, j, inst in titles],
    }
    if label.get("note"):
        rec["note"] = label["note"]
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("labels")
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--out")
    a = ap.parse_args()
    out = open(a.out, "w", encoding="utf-8") if a.out else sys.stdout
    bad = 0
    with open(a.labels, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                rec = build(json.loads(line), a.data)
            except (ValueError, KeyError, OSError, json.JSONDecodeError) as e:
                print(f"{a.labels}:{n}: {e}", file=sys.stderr)
                bad += 1
                continue
            out.write(json.dumps(rec, ensure_ascii=False) + "\n")
    if a.out:
        out.close()
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
