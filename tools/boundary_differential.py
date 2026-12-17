#!/usr/bin/env python3
"""The boundary differential (A2c.6 D): every partition a change to the verifier changed.

Usage: boundary_differential.py --before FILE --after FILE [--out DIR]

Compares two partitions.jsonl (build/ingest-dump, as tools/ingest_corpus.py writes them) issue
by issue. Each issue's text is cut at the region starts the two partitions share; a span whose
regions differ is a change block, listed with every region before and after (interval,
class, key, evidence, why, page and its first line). Nothing is sampled.

Each block must be explained by one of the two grammar fixes of design § 6, checked here
from the text, independently of the C:

  own_annex    an instrument K's region absorbs one or more `other` regions with no key, each
               opening with an annex caption ("N. melléklet a(z) N/YYYY. (…) ABBR rendelethez")
               whose number, year, kind and issuer abbreviation are K's;
  relocated    in an issue with an own_annex block, a keyless contents entry whose identifier
               the absorbed caption contained (it was located there) is now located at a line
               holding its identifier on its own page: every new `other` region starts at such
               a line, and the removed regions are an `unresolved` or `other` one around it;
  county_part  a part region opening with "ROMAN. A fővárosi és vármegyei kormányhivatal
               vezetőjének" is cut from the end of the instrument before it.

Any other block is `unexplained` and the exit status is 1. Writes OUT/differential.json.
Python standard library only.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

ROMAN = re.compile(r"^[IVXLCDM]+\. ")
CAPTION = re.compile(r"^(?:\d+\. )?(?:számú )?(?:melléklet|függelék) az? "
                     r"(\d+)/(\d{4})\. ?\([IVX]+\. ?\d+\.?\) (.+?) (rendelet|határozat|törvény)h[eo]z$")
KIND = {"rendelet": "R", "határozat": "H", "törvény": "TV"}


def norm(s):
    s = s.replace(" ", " ").replace("\t", " ").replace("\f", "")
    return re.sub(r" +", " ", s).strip()


def fold(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if not unicodedata.combining(c))


def first_line(text, start, end):
    """The region's first non-empty line (normalised), or ''."""
    for ln in text[start:max(end, start)].split(b"\n")[:6]:
        for part in ln.split(b"\r"):
            s = norm(part.decode("utf-8", "replace"))
            if s:
                return s
    return ""


def load(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            j = json.loads(line)
            out[Path(j["file"]).stem] = j
    return out


def caption_names(cap, key):
    """Whether an annex caption names the instrument with address key `key` (R/2013/KORM/132)."""
    m = CAPTION.match(cap)
    if not m:
        return False
    parts = key.split("/")
    if len(parts) != 4:
        return False
    abbr = fold(m.group(3)).replace(".", "").replace(" ", "").upper()
    return (parts[0] == KIND[m.group(4)] and parts[1] == m.group(2) and parts[3] == m.group(1)
            and abbr == fold(parts[2]).replace("-", "").upper())


def blocks(before, after, length):
    common = sorted({r[0] for r in before} & {r[0] for r in after} | {0, length})
    out = []
    for i, c in enumerate(common):
        nxt = common[i + 1] if i + 1 < len(common) else length + 1

        def inside(rs, c=c, nxt=nxt):
            return [r for r in rs if c <= r[0] < nxt or (r[0] == r[1] == c)]
        b, a = inside(before), inside(after)
        if [tuple(r) for r in b] != [tuple(r) for r in a]:
            out.append((b, a))
    return out


def ident(entry_key):
    """A keyless entry's identifier, as the verifier's token starts ("T:2/2013. PJE …" ->
    "2/2013.")."""
    return entry_key[2:].split(" ")[0] if entry_key.startswith("T:") else ""


def explain(text, b, a, entries, absorbed_captions):
    """The fix that explains a block, or None."""
    fl = lambda r: first_line(text, r[0], r[1])  # noqa: E731
    # county_part: [instrument K] -> [instrument K shorter, part]
    if (len(b) == 1 and len(a) == 2 and b[0][2] == "instrument" and a[0][2] == "instrument"
            and a[0][3] == b[0][3] and a[0][0] == b[0][0] and a[1][2] == "part"
            and a[1][1] == b[0][1] and a[0][1] == a[1][0]
            and ROMAN.sub("", fl(a[1]), 1) == "A fővárosi és vármegyei kormányhivatal vezetőjének"
            and ROMAN.match(fl(a[1]))):
        return "county_part"
    # own_annex: [instrument K, other ''...] -> [instrument K]
    if (len(a) == 1 and a[0][2] == "instrument" and len(b) >= 2 and b[0][2] == "instrument"
            and b[0][3] == a[0][3] and b[0][0] == a[0][0] and b[-1][1] == a[0][1]
            and all(r[2] == "other" and r[3] == "" and caption_names(fl(r), a[0][3]) for r in b[1:])):
        absorbed_captions.extend(fl(r) for r in b[1:])
        return "own_annex"
    return None


def explain_relocated(text, b, a, entries, absorbed_captions):
    """A keyless entry once located at an absorbed caption, now at its own heading."""
    tokens = [ident(e[4]) for e in entries if e[3] == 2 and ident(e[4])]
    moved = [t for t in tokens if any(t in c.replace(" ", "") for c in absorbed_captions)]
    if not moved or not a or not b:
        return False
    if b[0][0] != a[0][0] or b[-1][1] != a[-1][1]:
        return False
    if not all(r[2] in ("unresolved", "other") for r in b):
        return False
    new_other = [r for r in a if r[2] == "other" and tuple(r) not in {tuple(x) for x in b}]
    if not new_other:
        return False
    for r in new_other:
        line = first_line(text, r[0], r[1]).replace(" ", "")
        if not any(t in line for t in tokens):
            return False
    # the rest: a part heading before it, or the heading without an entry left empty
    for r in a:
        if r in new_other or tuple(r) in {tuple(x) for x in b}:
            continue
        if r[2] == "part" or (r[2] == "unresolved" and r[0] == r[1]):
            continue
        return False
    return True


def row(text, r):
    return {"start": r[0], "end": r[1], "class": r[2], "key": r[3], "evidence": r[4], "why": r[5],
            "page": r[6], "bytes": r[1] - r[0], "first_line": first_line(text, r[0], r[1])[:160]}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--before", required=True)
    ap.add_argument("--after", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    B, A = load(a.before), load(a.after)
    if B.keys() != A.keys():
        sys.exit(f"boundary_differential: the issues differ: {sorted(B.keys() ^ A.keys())[:10]}")
    issues, counts = [], {"own_annex": 0, "relocated": 0, "county_part": 0, "unexplained": 0}
    regions_before = regions_after = unchanged_regions = 0
    text_mismatch = []
    for iss in sorted(B):
        jb, ja = B[iss], A[iss]
        regions_before += len(jb["regions"])
        regions_after += len(ja["regions"])
        if jb["text_digest"] != ja["text_digest"]:
            text_mismatch.append(iss)
            continue
        if jb["regions"] == ja["regions"] and jb["entries_list"] == ja["entries_list"]:
            unchanged_regions += len(jb["regions"])
            continue
        text = Path(ja["file"]).read_bytes()
        bl = blocks(jb["regions"], ja["regions"], ja["len"])
        changed_b = {tuple(r) for x in bl for r in x[0]}
        unchanged_regions += sum(1 for r in jb["regions"] if tuple(r) not in changed_b)
        absorbed, out = [], []
        pending = []
        for b, af in bl:
            why = explain(text, b, af, ja["entries_list"], absorbed)
            if why:
                out.append((why, b, af))
            else:
                pending.append((b, af))
        for b, af in pending:
            why = "relocated" if explain_relocated(text, b, af, ja["entries_list"], absorbed) else "unexplained"
            out.append((why, b, af))
        out.sort(key=lambda x: (x[1] or x[2])[0][0])
        for why, _, _ in out:
            counts[why] += 1
        issues.append({
            "issue": iss,
            "digest_before": jb["digest"], "digest_after": ja["digest"],
            "entries_changed": jb["entries_list"] != ja["entries_list"],
            "blocks": [{"explained_by": why, "before": [row(text, r) for r in b],
                        "after": [row(text, r) for r in af]} for why, b, af in out],
        })
    res = {
        "before": a.before, "after": a.after,
        "issues": len(B), "issues_changed": len(issues),
        "regions_before": regions_before, "regions_after": regions_after,
        "regions_unchanged": unchanged_regions,
        "blocks": counts, "text_digest_mismatch": text_mismatch,
        "changed": issues,
    }
    if a.out:
        Path(a.out).mkdir(parents=True, exist_ok=True)
        (Path(a.out) / "differential.json").write_text(
            json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "changed"}, ensure_ascii=False))
    for i in issues:
        for bl in i["blocks"]:
            print(f"  {i['issue']} {bl['explained_by']}: "
                  + "; ".join(f"-[{r['start']},{r['end']}) {r['class']} {r['key']}" for r in bl["before"])
                  + " => " + "; ".join(f"+[{r['start']},{r['end']}) {r['class']} {r['key']}" for r in bl["after"]))
    sys.exit(1 if counts["unexplained"] or text_mismatch else 0)


if __name__ == "__main__":
    main()
