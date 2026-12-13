#!/usr/bin/env python3
"""Validate gold-set files against docs/gold-format.md.

Usage: check_gold.py FILE.jsonl [FILE.jsonl ...]

Checks every record's fields, byte spans (in range, ordered, not overlapping,
on UTF-8 boundaries, not starting or ending in whitespace), statuses and
address syntax. Exits non-zero and prints each problem if any file fails.
Python standard library only.
"""

import json
import re
import sys

INSTRUMENT = r"(?:TV/\d{4}/[1-9]\d*|[RH]/\d{4}/[A-Z]+/[1-9]\d*|ALAPTV|EU/[0-9A-Z()]+|\?)"
NUM = r"[1-9]\d*"
STRUCTURE = r"(?:konyv|resz|fejezet|alcim):[0-9A-Za-z]+"
SECTION = rf"§ (?:{NUM}:)?{NUM}(?:/[A-Z]+)?"
PARAGRAPH = rf"\({NUM}[a-z]*\)"
POINT = rf"(?:[a-z]+\)|{NUM}\.)"
SUBPOINT = rf"(?:[a-z]+\)|{NUM}\.)"
ARTICLE = r"cikk:[0-9A-Z]+"
ANNEX = rf"melleklet:(?:{NUM}|[IVXLCDM]+)"
TAIL = rf"(?: {PARAGRAPH})?(?: {POINT}(?: {SUBPOINT})?)?"
UNITS = rf"(?:(?:{STRUCTURE} )?{SECTION}{TAIL}|{ARTICLE}{TAIL}|{POINT}(?: {SUBPOINT})?|{STRUCTURE}|{ANNEX}(?: {POINT}(?: {SUBPOINT})?)?)"
ADDRESS = re.compile(rf"^{INSTRUMENT}(?: {UNITS})?$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATUSES = {"resolved", "partial", "ambiguous", "unresolved"}
SOURCE = re.compile(r"^(?:hand|synthetic|mk:\d{4}/\d+)$")
RECORD_KEYS = {"id", "source", "text", "context", "citations", "short_titles", "note"}


def check_addr(a, where, errors):
    if not isinstance(a, str) or not ADDRESS.match(a):
        errors.append(f"{where}: bad address {a!r}")
        return None
    return a.split(" ", 1)[0]


def check_targets(targets, where, errors):
    instruments = []
    if not isinstance(targets, list) or not targets:
        errors.append(f"{where}: targets must be a non-empty list")
        return instruments
    for j, t in enumerate(targets):
        w = f"{where}.targets[{j}]"
        if not isinstance(t, dict):
            errors.append(f"{w}: not an object")
        elif set(t) == {"addr"}:
            instruments.append(check_addr(t["addr"], w, errors))
        elif set(t) == {"from", "to"}:
            a = check_addr(t["from"], w + ".from", errors)
            b = check_addr(t["to"], w + ".to", errors)
            if a and b and a != b:
                errors.append(f"{w}: range spans two instruments")
            instruments.append(a)
        else:
            errors.append(f"{w}: expected {{addr}} or {{from, to}}")
    return instruments


def check_span(item, raw, where, errors):
    s, e = item.get("start"), item.get("end")
    if not (isinstance(s, int) and isinstance(e, int) and 0 <= s < e <= len(raw)):
        errors.append(f"{where}: bad span {s}..{e} (text has {len(raw)} bytes)")
        return None
    try:
        piece = raw[s:e].decode("utf-8")
    except UnicodeDecodeError:
        errors.append(f"{where}: span {s}..{e} cuts a UTF-8 character")
        return None
    if piece != piece.strip():
        errors.append(f"{where}: span {piece!r} starts or ends with whitespace")
    before = raw[:s].decode("utf-8", "replace")[-1:]
    after = raw[e:].decode("utf-8", "replace")[:1]
    if before.isalnum() or after.isalnum():
        errors.append(f"{where}: span {piece!r} starts or ends inside a word")
    return (s, e)


def check_record(rec, where, ids, errors):
    if not isinstance(rec, dict):
        errors.append(f"{where}: not an object")
        return
    extra = set(rec) - RECORD_KEYS
    missing = {"id", "source", "text", "context", "citations", "short_titles"} - set(rec)
    if extra or missing:
        errors.append(f"{where}: unexpected keys {sorted(extra)}, missing {sorted(missing)}")
        return
    rid = rec["id"]
    if not isinstance(rid, str) or rid in ids:
        errors.append(f"{where}: missing or duplicate id {rid!r}")
    ids.add(rid)
    where = f"{where} ({rid})"
    if not isinstance(rec["source"], str) or not SOURCE.match(rec["source"]):
        errors.append(f"{where}: bad source {rec['source']!r}")
    if not isinstance(rec["text"], str) or not rec["text"]:
        errors.append(f"{where}: text must be a non-empty string")
        return
    raw = rec["text"].encode("utf-8")
    ctx = rec["context"]
    if not isinstance(ctx, dict) or not {"instrument", "date"} <= set(ctx) \
            or set(ctx) - {"instrument", "date", "abbreviations"}:
        errors.append(f"{where}: context needs instrument and date (and optional abbreviations)")
    else:
        if ctx["instrument"] is not None:
            check_addr(ctx["instrument"], where + ".context.instrument", errors)
        if ctx["date"] is not None and not (isinstance(ctx["date"], str) and DATE.match(ctx["date"])):
            errors.append(f"{where}: bad context.date {ctx['date']!r}")
        abbrs = ctx.get("abbreviations", {})
        if not isinstance(abbrs, dict):
            errors.append(f"{where}: context.abbreviations must be an object")
        else:
            for k, v in abbrs.items():
                check_addr(v, f"{where}.context.abbreviations[{k}]", errors)
    spans = []     # citation spans: may not overlap each other
    titles = []    # short-title spans: disjoint from citations, or inside one
    if not isinstance(rec["citations"], list):
        errors.append(f"{where}: citations must be a list")
        return
    for i, c in enumerate(rec["citations"]):
        w = f"{where}.citations[{i}]"
        if not isinstance(c, dict):
            errors.append(f"{w}: not an object")
            continue
        span = check_span(c, raw, w, errors)
        if span:
            spans.append(span)
        status = c.get("status")
        if status not in STATUSES:
            errors.append(f"{w}: bad status {status!r}")
            continue
        allowed = {"start", "end", "status", "targets", "alternatives", "note"}
        if set(c) - allowed:
            errors.append(f"{w}: unexpected keys {sorted(set(c) - allowed)}")
        if status == "ambiguous":
            alts = c.get("alternatives")
            if "targets" in c or not isinstance(alts, list) or len(alts) < 2:
                errors.append(f"{w}: ambiguous needs alternatives (two or more) and no targets")
            else:
                for k, alt in enumerate(alts):
                    check_targets(alt, f"{w}.alternatives[{k}]", errors)
        elif status == "unresolved":
            if "targets" in c or "alternatives" in c:
                errors.append(f"{w}: unresolved carries no targets")
        else:
            if "alternatives" in c:
                errors.append(f"{w}: only ambiguous citations carry alternatives")
            insts = check_targets(c.get("targets"), w, errors)
            unknown = any(x == "?" for x in insts if x)
            if status == "resolved" and unknown:
                errors.append(f"{w}: resolved citation with unknown instrument '?'")
            if status == "partial" and not unknown:
                errors.append(f"{w}: partial citation must have instrument '?'")
    if not isinstance(rec["short_titles"], list):
        errors.append(f"{where}: short_titles must be a list")
        return
    for i, d in enumerate(rec["short_titles"]):
        w = f"{where}.short_titles[{i}]"
        if not isinstance(d, dict) or set(d) != {"start", "end", "abbr", "instrument"}:
            errors.append(f"{w}: expected start, end, abbr, instrument")
            continue
        span = check_span(d, raw, w, errors)
        if span:
            titles.append(span)
            if raw[span[0]:span[1]].decode("utf-8") != d["abbr"]:
                errors.append(f"{w}: abbr {d['abbr']!r} does not match its span")
        check_addr(d["instrument"], w + ".instrument", errors)
    for group in (spans, titles):
        group.sort()
        for (s1, e1), (s2, e2) in zip(group, group[1:]):
            if s2 < e1:
                errors.append(f"{where}: spans {s1}..{e1} and {s2}..{e2} overlap")
    for ts, te in titles:
        for cs, ce in spans:
            if ts < ce and cs < te and not (cs <= ts and te <= ce):
                errors.append(f"{where}: short title {ts}..{te} partly overlaps citation {cs}..{ce}")


def main(paths):
    if not paths:
        sys.exit(__doc__)
    total = 0
    errors = []
    for path in paths:
        ids = set()
        with open(path, encoding="utf-8") as f:
            for n, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError as e:
                    errors.append(f"{path}:{n}: invalid JSON: {e}")
                    continue
                check_record(rec, f"{path}:{n}", ids, errors)
                total += 1
    for e in errors:
        print(e)
    print(f"{total} records, {len(errors)} problems")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
