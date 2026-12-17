#!/usr/bin/env python3
"""The payload word-form lexicon (A2c.6 A2): versioned evidence for line-break hyphen joins.

Usage: payload_lexicon.py --views DIR --out FILE
       payload_lexicon.py --check FILE

A line that ends in a hyphen inside a payload is either a hard hyphen ("víziközmű-" /
"szolgáltató": "víziközmű-szolgáltató") or a discretionary hyphenation point ("szakkép-" /
"zettséggel": "szakképzettséggel"). The characters alone do not say which. The library
(src/integrity/payload.c) decides by this lexicon: how many issues print the kept form
"L-R" and the dropped form "LR" unbroken, on one line. Corpus frequency is evidence, not
proof: the library decides only when one form is attested in at least two issues and the
other in none, and refuses otherwise (AMBIGUOUS_PAYLOAD).

Construction, every step fixed here so that the lexicon is a function of its inputs:
  1. The inputs are every view text under DIR/mk/instruments/*/*.txt (the views of a run,
     tools/view_run.py). Their list, each file's relative path and SHA-256, sorted, is
     digested: the "inputs" line. The issue of a view is its directory name.
  2. The query set: every line break whose left token ends in "-" with a byte before it, and
     whose right token is not empty, in any view. For each, the core (the left token
     without its final hyphen and without leading „ ” " ' ( ) and the right part (the right
     token without trailing , ; . : ) ” " ') give two forms, "core-right" and "coreright".
     The token rules are the library's (payload.c, pl_core and pl_tail).
  3. The counts: for every whitespace-delimited token of every view, stripped the same way
     at both ends, that is a form of the query set, the number of distinct issues printing it.
  4. The file: "cik-lexicon/1", "inputs sha256:HEX", "views N", "rule issues", then one line
     "FORM<TAB>ISSUES" per form with ISSUES >= 1, sorted by the bytes of FORM. The lexicon's
     digest is the SHA-256 of the whole file; a record whose payload a lexicon entry decided
     binds that digest (cik-record/3), so a new lexicon invalidates its witnesses.

--check recomputes the file's digest and verifies its order and shape. Python standard
library only. The lexicon is derived from the corpus and stays outside Git.
"""
import argparse
import hashlib
import re
import sys
from pathlib import Path

WS = re.compile(rb"[ \t\r\n\f]+")
BREAK = re.compile(rb"(\S+)[ \t\r\f]*\n[ \t\r\n\f]*(\S+)")
LEAD = ("„".encode(), "”".encode(), b'"', b"'", b"(")
TAIL = (b",", b";", b".", b":", b")", "”".encode(), b'"', b"'")


def core(left):
    """the left token without its final hyphen and its leading quotation marks or bracket"""
    s = left[:-1]
    changed = True
    while changed and s:
        changed = False
        for p in LEAD:
            if s.startswith(p):
                s = s[len(p):]
                changed = True
    return s


def tail(right):
    """the right token without its trailing punctuation or quotation marks"""
    s = right
    changed = True
    while changed and s:
        changed = False
        for p in TAIL:
            if s.endswith(p):
                s = s[:-len(p)]
                changed = True
    return s


def strip_both(tok):
    s = tok
    changed = True
    while changed and s:
        changed = False
        for p in LEAD:
            if s.startswith(p):
                s = s[len(p):]
                changed = True
    return tail(s)


def build(views, out):
    root = Path(views) / "mk" / "instruments"
    files = sorted(p for p in root.glob("*/*.txt"))
    if not files:
        sys.exit(f"payload_lexicon: no views under {root}")
    inputs = hashlib.sha256()
    query = set()
    for p in files:
        b = p.read_bytes()
        inputs.update(f"{p.relative_to(root).as_posix()} {hashlib.sha256(b).hexdigest()}\n".encode())
        for m in BREAK.finditer(b):
            left, right = m.group(1), m.group(2)
            if not left.endswith(b"-") or len(left) < 2:
                continue
            c, r = core(left), tail(right)
            if c and r:
                query.add(c + b"-" + r)
                query.add(c + r)
    seen = {}
    for p in files:
        issue = p.parent.name
        for tok in set(WS.split(p.read_bytes())):
            t = strip_both(tok)
            if t in query:
                seen.setdefault(t, set()).add(issue)
    lines = [b"cik-lexicon/1", b"inputs sha256:" + inputs.hexdigest().encode(),
             b"views " + str(len(files)).encode(), b"rule issues"]
    for form in sorted(seen):
        lines.append(form + b"\t" + str(len(seen[form])).encode())
    data = b"\n".join(lines) + b"\n"
    Path(out).write_bytes(data)
    print(f"payload_lexicon: {len(files)} views, {len(query)} forms queried, {len(seen)} attested, "
          f"sha256:{hashlib.sha256(data).hexdigest()}")


def check(path):
    data = Path(path).read_bytes()
    lines = data.split(b"\n")
    if lines[0] != b"cik-lexicon/1" or not lines[1].startswith(b"inputs sha256:") or lines[-1] != b"":
        sys.exit("payload_lexicon: not a cik-lexicon/1 file")
    forms = [ln.split(b"\t")[0] for ln in lines[4:-1]]
    if forms != sorted(set(forms)):
        sys.exit("payload_lexicon: entries not sorted and unique")
    print(f"payload_lexicon: {len(forms)} entries, sha256:{hashlib.sha256(data).hexdigest()}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--views")
    ap.add_argument("--out")
    ap.add_argument("--check")
    a = ap.parse_args()
    if a.check:
        check(a.check)
    elif a.views and a.out:
        build(a.views, a.out)
    else:
        ap.error("--views and --out, or --check")


if __name__ == "__main__":
    main()
