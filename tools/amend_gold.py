#!/usr/bin/env python3
"""Check the amending-provision gold set (version 2, A0).

Usage: amend_gold.py [--data DIR] [FILE ...]   (default: test/gold/amendments.jsonl)

Checks every record against docs/gold-amendments.md:
- every line is JSON, with a unique id;
- operations, dates and fields are of the documented forms;
- addresses have the grammar's instrument part (docs/gold-format.md);
- labelled negatives (`"amending": false`) carry only id, carrier and note.

Where the Magyar Közlöny archive is present (DIR/mk/instruments), it also
checks that every quoted text (old_text, new_text, opening, closing,
stated_result) occurs verbatim in its carrier's instrument, whitespace
normalised, unless the record names the field in `not_verbatim` with the
reason; such a field's `text_refs` (ordered, non-overlapping byte spans in
the repaired instrument, pinned by its hash, with every excluded span's
reason) must rebuild it exactly. Without the archive that check is skipped and said so. Exits
non-zero on any failure. Python standard library only.
"""
import argparse
import hashlib
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPS = {"REPLACE_TEXT", "REENACT", "INSERT", "REPLACE_TITLE", "REPEAL", "REPEAL_TEXT", "PRE_COMMENCEMENT_CHANGE",
       "CANCEL_COMMENCEMENT", "CHANGE_COMMENCEMENT", "ANNUL", "UNRESOLVED"}
INSTRUMENT = re.compile(r"^(TV/\d{4}/\d+|R/\d{4}/[A-Z0-9-]+/\d+|H/\d{4}/[A-Z0-9-]+/\d+|ALAPTV|EU/\w+)(\s|$)")
SUPPORT = {"supported", "unsupported_target", "unresolved_temporal", "ambiguous", "unrecognized", "non_amending"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TEXTS = ("old_text", "new_text", "opening", "closing", "stated_result")


def addresses(r):
    for t in r.get("targets") or []:
        if isinstance(t, dict):
            yield t.get("from", "")
            yield t.get("to", "")
        else:
            yield t
    if r.get("after"):
        yield r["after"]
    if r.get("source_annex"):
        yield r["source_annex"]


def when_ok(w):
    if not isinstance(w, dict):
        return False
    if "date" in w:
        return bool(DATE.match(w["date"])) and set(w) <= {"date", "hour"}
    return set(w) == {"unresolved"} and isinstance(w["unresolved"], str)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("files", nargs="*", default=[str(ROOT / "test/gold/amendments.jsonl")])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    a = ap.parse_args()
    d = Path(a.data) / "mk" / "instruments"
    idx = {}
    if (d / "index.jsonl").exists():
        idx = {r["key"]: r for r in map(json.loads, open(d / "index.jsonl", encoding="utf-8")) if r["key"]}
    texts = {}
    fails, n, checked = [], 0, 0
    for f in a.files:
        seen = set()
        for i, line in enumerate(open(f, encoding="utf-8"), 1):
            n += 1
            try:
                r = json.loads(line)
            except ValueError as e:
                fails.append(f"{f}:{i}: not JSON ({e})")
                continue
            rid = r.get("id", f"line {i}")
            if rid in seen:
                fails.append(f"{rid}: duplicate id")
            seen.add(rid)
            if not INSTRUMENT.match(r.get("carrier") or ""):
                fails.append(f"{rid}: carrier {r.get('carrier')!r} has no instrument address")
            if r.get("support") not in SUPPORT:
                fails.append(f"{rid}: support {r.get('support')!r}")
            if r.get("amending") is False:
                if set(r) - {"id", "carrier", "amending", "note", "review", "support"}:
                    fails.append(f"{rid}: a negative carries edit fields")
                if r.get("support") != "non_amending":
                    fails.append(f"{rid}: a negative must be support non_amending")
                continue
            if r.get("support") == "non_amending":
                fails.append(f"{rid}: an edit cannot be non_amending")
            if r.get("support") == "unsupported_target" and not r.get("unsupported"):
                fails.append(f"{rid}: unsupported_target without its reason")
            if not r.get("source_operation_id"):
                fails.append(f"{rid}: no source_operation_id")
            if r.get("operation") not in OPS:
                fails.append(f"{rid}: operation {r.get('operation')!r}")
            if not r.get("targets"):
                fails.append(f"{rid}: no targets")
            for x in addresses(r):
                if not INSTRUMENT.match(x or ""):
                    fails.append(f"{rid}: address {x!r}")
            for k in ("commences", "executes"):
                if not when_ok(r.get(k)):
                    fails.append(f"{rid}: {k} {r.get(k)!r}")
            if r.get("sentences") is not None and not all(isinstance(s, int) for s in r["sentences"]):
                fails.append(f"{rid}: sentences")
            key = r["carrier"].split(" ")[0]
            for k, ref in (r.get("text_refs") or {}).items():
                spans = ref.get("spans") or []
                if not spans or any(a_ >= b_ for a_, b_ in spans) or any(
                        spans[i][1] > spans[i + 1][0] for i in range(len(spans) - 1)):
                    fails.append(f"{rid}: text_refs.{k}: spans must be ordered and non-overlapping")
                if any(not e.get("reason") for e in ref.get("excluded") or []):
                    fails.append(f"{rid}: text_refs.{k}: an excluded span without its reason")
                if key in idx:
                    raw = (d / idx[key]["file"]).read_bytes()
                    if hashlib.sha256(raw).hexdigest() != ref.get("instrument_sha256"):
                        fails.append(f"{rid}: text_refs.{k}: the instrument text changed")
                    else:
                        rebuilt = re.sub(r"\s+", " ", " ".join(raw[a_:b_].decode("utf-8") for a_, b_ in spans)).strip()
                        if rebuilt != re.sub(r"\s+", " ", r.get(k) or "").strip():
                            fails.append(f"{rid}: text_refs.{k} does not rebuild the text")
                        checked += 1
            if key in idx:
                if key not in texts:
                    texts[key] = re.sub(r"\s+", " ", (d / idx[key]["file"]).read_text(encoding="utf-8"))
                for k in TEXTS:
                    v = r.get(k)
                    if v:
                        checked += 1
                        if re.sub(r"\s+", " ", v).strip() not in texts[key] and k not in (r.get("not_verbatim") or {}):
                            fails.append(f"{rid}: {k} not verbatim in {key}")
    for x in fails[:50]:
        print("  " + x)
    print(f"amend_gold: {n} lines, {len(fails)} failures; "
          + (f"{checked} quoted texts checked verbatim against the archive" if idx else
             "archive not present: verbatim check skipped"))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
