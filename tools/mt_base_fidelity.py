#!/usr/bin/env python3
"""Experimental A3, Phase 2.1, correction 4: base-text extraction fidelity.

The base of the Mt. reconstruction is the frozen A2c.6 view of the promulgated Labour Code
(issue 2012-002, view 01). On tightly justified pages `pdftotext -raw` drops the spaces between
words; `mk_text.py --respace` puts them back from the default-mode text, but refuses a space
between a lone letter and a lower-case continuation (meant for a kerned capital, "F orint"), so
an article or a one-letter word stays glued to the next word ("anyolc" for "a nyolc",
"amunkáltató"). This tool adds a separate, evidenced layer on top of a frozen view. The view,
the A2c.6 pipeline and `src/ingest` are untouched.

**The only edit is inserting one space** (U+0020) between two characters of a view token.
Nothing is removed, reordered or re-encoded; õ/û stay as the view has them (the corrected text
never gains a character other than a space). Space removal and hyphen rejoining are reported
as out of scope, never applied.

**Evidence 1, the PDF's geometry** (`pdftotext -bbox-layout`, Poppler). Each view line is
located in the page words of the PDF, compared character by character with whitespace ignored:
a unique occurrence in the whole document, or else the first occurrence after the previous
line's match within 4,000 characters. A **geometric break** between two characters that the
view keeps in one token is a word boundary in the PDF: the two characters end and start
different words of the same text line, with a horizontal gap of at least 0.10 of the line
height (word box yMax - yMin). The word boxes, the gap and the line's median word gap are
logged.

**Evidence 2, the lexicons.** Let T be the view token (whitespace-delimited, leading
„”"'([ and trailing ,;.:!?)]”"' stripped), and L and R the parts of T on either side of the
break, each cut at the neighbouring breaks and stripped the same way. The lexicon **agrees**
when:
- the glued segment L+R and the whole token T are unattested: count 0 in the word lexicon
  (below) and absent from the frozen A2c.6 payload lexicon;
- L and R are each attested in at least 2 issues of the word lexicon.

**The rule.** A space is inserted only where the geometry shows a break and the lexicon agrees.
A geometric break the lexicon does not confirm, and a lexicon split (a token with count 0 that
splits into a part of at most 3 characters and a remainder, both attested in at least 2 issues)
with no geometric break, are listed as `candidate, unconfirmed` with their evidence.

**The word lexicon** (`cik-a3-wordlex/1`). The frozen A2c.6 lexicon counts only the forms on
either side of a line-break hyphen, so it cannot attest ordinary words ("a", "nyolc"). The word
lexicon counts, for every whitespace token of every `mk/text-source` issue (the untouched
`pdftotext -raw` output), the distinct issues printing it, over lines that:
- `--respace` did not change (the `mk/text-raw` line is byte-identical), and
- look normally spaced: no token over 30 characters and a mean token length of at most 12.
Glued forms come from respaced and unrepaired tight lines, which are excluded. The file
records the input digest and its own digest binds every correction.

**Byte accounting.** The corrected text is the view plus the logged spaces. The evidence file
holds every insertion as an original byte offset (`inserted_at`, ascending: the space goes
before the byte at that offset); the corrected offset c maps to the original offset
c - (number of insertions at corrected offsets below c), and an inserted space maps to no
original byte. `verify` re-derives the corrected text from the view and the map.

Usage:
  mt_base_fidelity.py lexicon --mk DIR --out WORDLEX
  mt_base_fidelity.py detect --view V --pdf P --wordlex WORDLEX --frozen-lexicon LEX
                             --out-text OUT.txt --out-evidence OUT.json
  mt_base_fidelity.py verify --view V --text OUT.txt --evidence OUT.json

Python standard library and Poppler's pdftotext. A development tool only.
"""
import argparse
import bisect
import hashlib
import html
import json
import re
import statistics
import subprocess
import sys
from pathlib import Path

LEAD = "„”\"'(["
TAIL = ",;.:!?)]”\"'"
GAP_MIN = 0.10          # geometric break: gap >= GAP_MIN * line height
PART_MIN = 2            # lexicon: each part attested in >= PART_MIN issues
SHORT = 3               # lexicon-only candidates: one part of at most SHORT characters
WINDOW = 4000           # monotone alignment window, in flat characters
MIN_LINE = 6            # a view line shorter than this (flat) is not aligned
SKIP = 4                # leading tokens an alignment may skip
VERSION = "cik-a3-base-fidelity/1"
DROP = "-\u00ad"
FOLD = {"õ": "ő", "û": "ű", "Õ": "Ő", "Û": "Ű"}


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def strip(tok):
    i, j = 0, len(tok)
    while i < j and tok[i] in LEAD:
        i += 1
    while j > i and tok[j - 1] in TAIL:
        j -= 1
    return tok[i:j]


# ---------------------------------------------------------------- word lexicon

def clean_line(line):
    toks = line.split()
    if not toks:
        return False
    if max(len(t) for t in toks) > 30:
        return False
    return sum(len(t) for t in toks) / len(toks) <= 12


def build_lexicon(mk, out):
    src_dir, raw_dir = Path(mk) / "text-source", Path(mk) / "text-raw"
    counts = {}
    inputs = hashlib.sha256()
    files = sorted(src_dir.glob("*.txt"))
    for n, sp in enumerate(files):
        rp = raw_dir / sp.name
        sb, rb = sp.read_bytes(), rp.read_bytes()
        inputs.update(f"{sp.name}\t{sha_bytes(sb)}\t{sha_bytes(rb)}\n".encode())
        # newline-normalised, as mk_text.py --respace reads them (a CR is a line break)
        s = sb.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        r = rb.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")
        sl, rl = s.split("\n"), r.split("\n")
        if len(sl) != len(rl):
            raise SystemExit(f"{sp.name}: source and raw line counts differ")
        seen = set()
        for a, b in zip(sl, rl):
            if a != b:
                continue
            for line in a.split("\f"):
                if not clean_line(line):
                    continue
                for t in line.split():
                    w = strip(t)
                    if w:
                        seen.add(w)
        for w in seen:
            counts[w] = counts.get(w, 0) + 1
        if n % 500 == 0:
            print(f"lexicon: {n}/{len(files)}", file=sys.stderr)
    body = ["cik-a3-wordlex/1", "inputs sha256:" + inputs.hexdigest(), f"issues {len(files)}",
            "rule clean-unrepaired-lines issues"]
    for w in sorted(counts, key=lambda x: x.encode("utf-8")):
        body.append(f"{w}\t{counts[w]}")
    Path(out).write_text("\n".join(body) + "\n", encoding="utf-8")
    print(json.dumps({"forms": len(counts), "issues": len(files), "sha256": sha_file(out)}))


def load_lex(path):
    lex = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if "\t" in line:
                w, c = line.rstrip("\n").rsplit("\t", 1)
                if c.isdigit():
                    lex[w] = int(c)
    return lex


# ---------------------------------------------------------------- PDF geometry

WORD = re.compile(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>')


def pdf_stream(pdf):
    """The PDF's words in Poppler's reading order, flattened to non-space characters.
    Returns (flat, brk, where): brk[i] describes the boundary before flat[i]: None inside a
    word, ("sp", gap, height, line_median_gap, w_prev, w_next) between words of one text line,
    ("nl",) between lines, blocks or pages. where[i] is (page, word index)."""
    out = subprocess.run(["pdftotext", "-enc", "UTF-8", "-bbox-layout", str(pdf), "-"],
                         capture_output=True, check=True).stdout.decode("utf-8")
    words = []          # (page, line_no, xmin, ymin, xmax, ymax, text)
    page, line_no = 0, 0
    for raw in out.split("\n"):
        s = raw.strip()
        if s.startswith("<page "):
            page += 1
        elif s.startswith("<line "):
            line_no += 1
        elif s.startswith("<word "):
            m = WORD.match(s)
            if m:
                t = "".join(html.unescape(m.group(5)).split())
                if t:
                    words.append((page, line_no, float(m.group(1)), float(m.group(2)),
                                  float(m.group(3)), float(m.group(4)), t))
    gaps = {}
    for a, b in zip(words, words[1:]):
        if a[1] == b[1]:
            gaps.setdefault(a[1], []).append(b[2] - a[4])
    med = {k: statistics.median(v) for k, v in gaps.items()}
    flat, brk, where = [], [], []
    for k, w in enumerate(words):
        for j, ch in enumerate(w[6]):
            if j:
                brk.append(None)
            elif k == 0 or words[k - 1][1] != w[1]:
                brk.append(("nl",))
            else:
                p = words[k - 1]
                brk.append(("sp", w[2] - p[4], w[5] - w[3], med.get(w[1]), k - 1, k))
            flat.append(ch)
            where.append((w[0], k))
    return "".join(flat), brk, where, words


# ---------------------------------------------------------------- detection

def tokens_of(line):
    """(start, end) character spans of the whitespace tokens of a line"""
    return [(m.start(), m.end()) for m in re.finditer(r"\S+", line)]


def lexicon_split(tok, lex):
    """A lexicon-only split of a token: count 0, one part of at most SHORT characters, both parts
    attested in >= PART_MIN issues. Returns the split offsets within the token."""
    w = strip(tok)
    if not w or lex.get(w, 0) or len(w) < 4:
        return []
    off = tok.find(w)
    res = []
    for k in range(1, len(w)):
        a, b = w[:k], w[k:]
        if (len(a) <= SHORT or len(b) <= SHORT) and lex.get(a, 0) >= PART_MIN and lex.get(b, 0) >= PART_MIN:
            res.append(off + k)
    return res


def align(view_text, stream):
    """Align every view line to the PDF stream. Yields (line, base, how, pos, m, geo, removal):
    base is the line's character offset in the view; pos the compared characters' indices in
    the line and m their indices in the PDF's flat stream (empty when unaligned); geo maps a line
    index (a break before that character) to the PDF's word break the view lacks; removal counts
    view spaces with no PDF boundary."""
    flat, brk, where, words = stream
    # comparison streams: pdftotext prints this font's ő/ű as õ/û and the views carry ő/ű and
    # rejoined hyphenation, so both sides drop hyphens and fold õ/û before matching
    pidx = [i for i, c in enumerate(flat) if c not in DROP]
    pflat = "".join(FOLD.get(flat[i], flat[i]) for i in pidx)
    last = 0
    char_off = 0
    for line in view_text.split("\n"):
        base = char_off
        char_off += len(line) + 1
        geo = {}
        # a list label or section number the PDF prints in a block of its own: retry without
        # up to SKIP leading tokens (labels are never corrected then)
        starts = [0] + [t[0] for t in tokens_of(line)[1:SKIP + 1]]
        m, how, pos, lf = -1, None, [], ""
        for drop, st in enumerate(starts):
            pos = [i for i, c in enumerate(line) if i >= st and not c.isspace() and c not in DROP]
            lf = "".join(FOLD.get(line[i], line[i]) for i in pos)
            if len(lf) < MIN_LINE:
                how = "short" if not drop else "unaligned"
                break
            m = pflat.find(lf)
            if m >= 0 and pflat.find(lf, m + 1) < 0:
                how = "aligned_unique"
            else:
                m = pflat.find(lf, last)
                how = "aligned_window" if m >= 0 and m - last <= WINDOW else "unaligned"
                if how == "unaligned":
                    m = -1
            if m >= 0:
                how = "aligned_after_label" if drop else how
                break
        removal = 0
        if m >= 0:
            last = m + len(lf)
            for j in range(1, len(lf)):
                vsep = any(c.isspace() for c in line[pos[j - 1] + 1:pos[j]])
                bs = [brk[x] for x in range(pidx[m + j - 1] + 1, pidx[m + j] + 1) if brk[x]]
                sp = [x for x in bs if x[0] == "sp"]
                if not vsep and sp:
                    geo[pos[j]] = sp[0]
                elif vsep and not bs:
                    removal += 1
        else:
            pos = []
        yield line, base, how, pos, ([pidx[m + j] for j in range(len(pos))] if m >= 0 else []), geo, removal


def detect(view_text, pdf, lex, frozen):
    stream = pdf_stream(pdf)
    words = stream[3]
    corrections, unconfirmed, removal = [], [], 0
    stats = {"lines": 0, "aligned_unique": 0, "aligned_window": 0, "aligned_after_label": 0,
             "unaligned": 0, "short": 0}
    # byte offsets of each character of the view, for the evidence (original byte spans)
    byte_at = []
    acc = 0
    for ch in view_text:
        byte_at.append(acc)
        acc += len(ch.encode("utf-8"))
    byte_at.append(acc)
    for line, base, how, pos, m, geo, rem in align(view_text, stream):
        stats["lines"] += 1
        stats[how] += 1
        removal += rem
        covered = pos[0] if pos else len(line) + 1
        lexs = {}
        for ts, te in tokens_of(line):
            for k in lexicon_split(line[ts:te], lex):
                lexs[ts + k] = True
        for ts, te in tokens_of(line):
            tok = line[ts:te]
            inner = sorted(k for k in geo if ts < k < te)
            cuts = [ts] + inner + [te]
            T = strip(tok)
            for n, k in enumerate(inner):
                b = geo[k]
                L, R = line[cuts[n]:k], line[k:cuts[n + 2]]
                Ls, Rs, G = strip(L), strip(R), strip(L + R)
                wl, wr = words[b[4]], words[b[5]]
                ev = {
                    "geometry": {"page": wl[0], "gap_pt": round(b[1], 3), "height_pt": round(b[2], 3),
                                 "gap_ratio": round(b[1] / b[2], 4) if b[2] > 0 else None,
                                 "line_median_gap_pt": round(b[3], 3) if b[3] is not None else None,
                                 "word_left": {"text": wl[6], "bbox": [round(x, 3) for x in wl[2:6]]},
                                 "word_right": {"text": wr[6], "bbox": [round(x, 3) for x in wr[2:6]]}},
                    "lexicon": {"token": T, "glued": G, "left": Ls, "right": Rs,
                                "token_count": lex.get(T, 0), "glued_count": lex.get(G, 0),
                                "glued_frozen": frozen.get(G, 0), "token_frozen": frozen.get(T, 0),
                                "left_count": lex.get(Ls, 0), "right_count": lex.get(Rs, 0)}}
                geo_ok = b[2] > 0 and b[1] >= GAP_MIN * b[2]
                lx = ev["lexicon"]
                lex_ok = (bool(Ls) and bool(Rs) and lx["glued_count"] == 0 and lx["token_count"] == 0
                          and lx["glued_frozen"] == 0 and lx["token_frozen"] == 0
                          and lx["left_count"] >= PART_MIN and lx["right_count"] >= PART_MIN)
                ch = base + k
                rec = {"offset": byte_at[ch], "line_context": line.strip()[:160],
                       "original": view_text[base + ts:base + te],
                       "original_span": [byte_at[base + ts], byte_at[base + te]],
                       "replacement": view_text[base + ts:ch] + " " + view_text[ch:base + te],
                       "evidence": ev}
                if geo_ok and lex_ok:
                    corrections.append(rec)
                else:
                    rec["status"] = "candidate, unconfirmed"
                    rec["reason"] = ("geometry" if not geo_ok else "") + ("+" if not geo_ok and not lex_ok else "") + \
                                    ("lexicon" if not lex_ok else "") + " disagrees"
                    unconfirmed.append(rec)
                lexs.pop(k, None)
                if geo_ok and lex_ok:
                    for x in [x for x in lexs if ts < x < te]:
                        lexs.pop(x)
        for k in sorted(lexs):
            ts, te = next((a, b) for a, b in tokens_of(line) if a < k < b)
            ch = base + k
            L, R = strip(line[ts:k]), strip(line[k:te])
            unconfirmed.append({
                "offset": byte_at[ch], "line_context": line.strip()[:160],
                "original": view_text[base + ts:base + te],
                "original_span": [byte_at[base + ts], byte_at[base + te]],
                "replacement": view_text[base + ts:ch] + " " + view_text[ch:base + te],
                "status": "candidate, unconfirmed",
                "reason": "no geometric break" if k > covered else "line not aligned to the PDF",
                "evidence": {"geometry": {"aligned": True, "break": False} if k > covered else None,
                             "lexicon": {"token": strip(line[ts:te]), "token_count": 0,
                                         "left": L, "right": R, "left_count": lex.get(L, 0),
                                         "right_count": lex.get(R, 0)}}})
    corrections.sort(key=lambda r: r["offset"])
    unconfirmed.sort(key=lambda r: r["offset"])
    return corrections, unconfirmed, removal, stats


def apply_insertions(data, offsets):
    out, last = [], 0
    for o in offsets:
        out.append(data[last:o])
        out.append(b" ")
        last = o
    out.append(data[last:])
    return b"".join(out)


def corrected_to_original(c, offsets):
    """The original byte offset of corrected byte offset c, or None for an inserted space."""
    lo, hi = 0, len(offsets)
    # number of insertions whose corrected position (o + k) is below c
    while lo < hi:
        mid = (lo + hi) // 2
        if offsets[mid] + mid < c:
            lo = mid + 1
        else:
            hi = mid
    if lo < len(offsets) and offsets[lo] + lo == c:
        return None
    return c - lo


def run_detect(view, pdf, wordlex, frozen_lex, lex=None, frozen=None):
    lex = lex if lex is not None else load_lex(wordlex)
    frozen = frozen if frozen is not None else load_lex(frozen_lex)
    data = Path(view).read_bytes()
    text = data.decode("utf-8")
    corr, unc, removal, stats = detect(text, pdf, lex, frozen)
    offsets = [r["offset"] for r in corr]
    fixed = apply_insertions(data, offsets)
    ev = {"version": VERSION,
          "rule": {"edit": "insert one space", "gap_min_ratio": GAP_MIN, "part_min_issues": PART_MIN,
                   "lexicon_only_short": SHORT, "window": WINDOW, "min_line": MIN_LINE},
          "inputs": {"view": {"path": str(Path(view).resolve()), "sha256": sha_bytes(data), "bytes": len(data)},
                     "pdf": {"path": str(Path(pdf).resolve()), "sha256": sha_file(pdf)},
                     "wordlex": {"path": str(Path(wordlex).resolve()), "sha256": sha_file(wordlex)},
                     "frozen_lexicon": {"path": str(Path(frozen_lex).resolve()), "sha256": sha_file(frozen_lex)},
                     "pdftotext": subprocess.run(["pdftotext", "-v"], capture_output=True).stderr.decode().split("\n")[0]},
          "alignment": stats, "space_removal_candidates_not_applied": removal,
          "output": {"sha256": sha_bytes(fixed), "bytes": len(fixed)},
          "map": {"inserted_at": offsets},
          "corrections": corr, "unconfirmed": unc}
    return fixed, ev


def verify(view, text, evidence):
    data = Path(view).read_bytes()
    ev = json.loads(Path(evidence).read_text(encoding="utf-8"))
    fixed = Path(text).read_bytes()
    offs = ev["map"]["inserted_at"]
    bad = []
    if sha_bytes(data) != ev["inputs"]["view"]["sha256"]:
        bad.append("view digest differs")
    if offs != sorted(set(offs)):
        bad.append("insertions not strictly ascending")
    if apply_insertions(data, offs) != fixed:
        bad.append("corrected text is not the view plus the logged spaces")
    if sha_bytes(fixed) != ev["output"]["sha256"]:
        bad.append("corrected digest differs")
    for r in ev["corrections"]:
        s, e = r["original_span"]
        if data[s:e].decode("utf-8") != r["original"]:
            bad.append(f"original span {s}:{e} differs")
        if r["replacement"].replace(" ", "", 1) != r["original"]:
            bad.append(f"replacement at {r['offset']} is not the original plus one space")
    # every corrected byte maps back: non-space bytes to the same original byte
    for c in range(len(fixed)):
        o = corrected_to_original(c, offs)
        if o is None:
            if fixed[c:c + 1] != b" ":
                bad.append(f"corrected {c}: inserted byte is not a space")
                break
        elif fixed[c] != data[o]:
            bad.append(f"corrected {c} does not map to original {o}")
            break
    print(json.dumps({"insertions": len(offs), "bytes": [len(data), len(fixed)], "failures": bad}))
    return 1 if bad else 0


# ---------------------------------------------------------------- the tree

def orig_span(span, offsets):
    """A corrected span [b, e) as the original span it covers (inserted spaces have no original
    byte; a span's ends map to the first original byte at or after them)."""
    def lo(c):
        k = bisect.bisect_left([o + i for i, o in enumerate(offsets)], c)
        return c - k
    return [lo(span[0]), lo(span[1])]


def tree(text, tree_path, evidence, frozen_tree, out):
    """Check the split of the corrected text: every byte in exactly one unit text, close or title
    span or named matter, each unit's strings byte-identical to its spans; map every span to
    original offsets; compare with the frozen base tree (same units in the same order, each
    string equal to the frozen one plus only the logged spaces)."""
    data = Path(text).read_bytes()
    t = json.loads(Path(tree_path).read_text(encoding="utf-8"))
    ev = json.loads(Path(evidence).read_text(encoding="utf-8"))
    offs = ev["map"]["inserted_at"]
    bad = []
    if sha_bytes(data) != ev["output"]["sha256"] or t["bytes"] != len(data):
        bad.append("tree is not of the corrected text")
    owner = bytearray(len(data))
    spans = []
    for u in t["units"]:
        for k, sp in u["spans"].items():
            spans.append(sp)
            field = {"text": "text", "close": "close", "title": "title"}[k]
            if (u[field] or "").encode("utf-8") != data[sp[0]:sp[1]]:
                bad.append(f"{u['address']} {k}: string differs from its span")
    for n in t.get("named", []):
        spans.append(n["span"])
    for b, e in spans:
        for i in range(b, e):
            owner[i] += 1
    unowned = sum(1 for x in owner if x == 0)
    double = sum(1 for x in owner if x > 1)
    if unowned or double:
        bad.append(f"accounting: {unowned} bytes unowned, {double} owned twice")
    f = json.loads(Path(frozen_tree).read_text(encoding="utf-8"))
    same_units = [u["address"] for u in t["units"]] == [u["address"] for u in f["units"]]
    if not same_units:
        bad.append("unit addresses differ from the frozen tree")
    changed = []
    if same_units:
        for u, v in zip(t["units"], f["units"]):
            for k in u["spans"]:
                ospan = orig_span(u["spans"][k], offs)
                if ospan != v["spans"].get(k):
                    bad.append(f"{u['address']} {k}: original span {ospan} != frozen {v['spans'].get(k)}")
                field = {"text": "text", "close": "close", "title": "title"}[k]
                if (u[field] or "") != (v[field] or ""):
                    changed.append(u["address"])
    units = [{"address": u["address"], "spans": u["spans"],
              "original_spans": {k: orig_span(sp, offs) for k, sp in u["spans"].items()}}
             for u in t["units"]]
    res = {"version": VERSION + "/tree", "text_sha256": sha_bytes(data),
           "tree_sha256": sha_file(tree_path), "frozen_tree_sha256": sha_file(frozen_tree),
           "units": len(t["units"]), "named": t.get("named", []), "bytes": len(data),
           "accounting": {"unowned": unowned, "owned_twice": double},
           "units_changed": sorted(set(changed)), "failures": bad, "map": units}
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k not in ("map", "units_changed")} |
                     {"units_changed": len(set(changed))}, ensure_ascii=False))
    return 1 if bad else 0


# ---------------------------------------------------------------- controls

PREFIX = ("Az", "az", "A", "a", "E", "e", "S", "s")


def glue_split(w, lex):
    """The control pool's split of a stripped token: a one-letter word or article (PREFIX) and a
    remainder of at least 3 characters starting with a letter and attested in >= PART_MIN
    issues. The longest prefix wins. Returns the prefix length or 0."""
    for p in PREFIX:
        r = w[len(p):]
        if w.startswith(p) and len(r) >= 3 and r[0].isalpha() and lex.get(r, 0) >= PART_MIN:
            return len(p)
    return 0


def sample(pairs, lex, seed, per):
    """The control pool and its seeded draw, made from the views and the word lexicon only
    (never from detector output). Stratum Z: occurrences whose token has count 0; stratum A:
    distinct token forms with count > 0 (their first occurrence). `per` of each, shuffled by
    SHA-256 of seed/stratum/key."""
    import random
    pool = {"Z": [], "A": []}
    seen = set()
    for view, pdf in pairs:
        text = Path(view).read_text(encoding="utf-8")
        stream = pdf_stream(pdf)
        flat, brk, where, words = stream
        byte_at, acc = [], 0
        for ch in text:
            byte_at.append(acc)
            acc += len(ch.encode("utf-8"))
        for line, base, how, pos, pmap, geo, rem in align(text, stream):
            at = {p: j for j, p in enumerate(pos)}
            for ts, te in tokens_of(line):
                tok = line[ts:te]
                w = strip(tok)
                k = glue_split(w, lex)
                if not k:
                    continue
                cut = ts + tok.find(w) + k
                st = "Z" if lex.get(w, 0) == 0 else "A"
                if st == "A":
                    if w in seen:
                        continue
                    seen.add(w)
                j = at.get(cut)
                page = where[pmap[j]][0] if j is not None and pmap else None
                pline = None
                if page is not None:
                    a = b = where[pmap[j]][1]
                    while a > 0 and words[a - 1][1] == words[b][1]:
                        a -= 1
                    while b + 1 < len(words) and words[b + 1][1] == words[a][1]:
                        b += 1
                    pline = " ".join(x[6] for x in words[a:b + 1])
                pool[st].append({"view": str(view), "offset": byte_at[base + cut], "token": tok, "form": w,
                                 "split": [w[:k], w[k:]], "count": lex.get(w, 0), "page": page, "pdf_line": pline,
                                 "context": line[max(0, ts - 40):te + 40]})
    out = {}
    for st, items in pool.items():
        key = lambda x: hashlib.sha256(f"{seed}/{st}/{x['view']}/{x['offset']}".encode()).hexdigest()
        out[st] = {"pool": len(items), "drawn": sorted(items, key=key)[:per]}
    return out


def score(truth, evidence_files):
    """Precision and recall of the corrections in the evidence files against the image verdicts
    (truth: JSON lines {"view", "offset", "verdict": "separate" | "one_word" | "unclear"})."""
    corrected = set()
    for e in evidence_files:
        ev = json.loads(Path(e).read_text(encoding="utf-8"))
        for r in ev["corrections"]:
            corrected.add((ev["inputs"]["view"]["path"], r["offset"]))
    tp = fp = fn = tn = unclear = 0
    rows = []
    for line in Path(truth).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        t = json.loads(line)
        pred = (str(Path(t["view"]).resolve()), t["offset"]) in corrected
        if t["verdict"] == "unclear":
            unclear += 1
            continue
        pos = t["verdict"] == "separate"
        tp += pos and pred
        fn += pos and not pred
        fp += (not pos) and pred
        tn += (not pos) and not pred
        rows.append({**t, "predicted": pred})
    res = {"positives": tp + fn, "negatives": fp + tn, "tp": tp, "fn": fn, "fp": fp, "tn": tn,
           "unclear": unclear,
           "precision": tp / (tp + fp) if tp + fp else None, "recall": tp / (tp + fn) if tp + fn else None,
           "misses": [r for r in rows if r["verdict"] == "separate" and not r["predicted"]],
           "false_corrections": [r for r in rows if r["verdict"] != "separate" and r["predicted"]]}
    print(json.dumps(res, ensure_ascii=False, indent=1))
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("lexicon")
    p.add_argument("--mk", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("detect")
    p.add_argument("--view", required=True)
    p.add_argument("--pdf", required=True)
    p.add_argument("--wordlex", required=True)
    p.add_argument("--frozen-lexicon", required=True)
    p.add_argument("--out-text", required=True)
    p.add_argument("--out-evidence", required=True)
    p = sub.add_parser("verify")
    p.add_argument("--view", required=True)
    p.add_argument("--text", required=True)
    p.add_argument("--evidence", required=True)
    p = sub.add_parser("tree")
    p.add_argument("--text", required=True)
    p.add_argument("--tree", required=True)
    p.add_argument("--evidence", required=True)
    p.add_argument("--frozen-tree", required=True)
    p.add_argument("--out", required=True)
    p = sub.add_parser("sample")
    p.add_argument("--pair", nargs=2, action="append", metavar=("VIEW", "PDF"), required=True)
    p.add_argument("--wordlex", required=True)
    p.add_argument("--seed", default="20261218/a3-p21/base-controls")
    p.add_argument("--per", type=int, default=40)
    p.add_argument("--out", required=True)
    p = sub.add_parser("score")
    p.add_argument("--truth", required=True)
    p.add_argument("--evidence", nargs="+", required=True)
    a = ap.parse_args()
    if a.cmd == "lexicon":
        build_lexicon(a.mk, a.out)
    elif a.cmd == "detect":
        fixed, ev = run_detect(a.view, a.pdf, a.wordlex, a.frozen_lexicon)
        Path(a.out_text).write_bytes(fixed)
        Path(a.out_evidence).write_text(json.dumps(ev, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({"corrections": len(ev["corrections"]), "unconfirmed": len(ev["unconfirmed"]),
                          "alignment": ev["alignment"], "sha256": ev["output"]["sha256"]}))
    elif a.cmd == "sample":
        res = sample(a.pair, load_lex(a.wordlex), a.seed, a.per)
        Path(a.out).write_text(json.dumps({"seed": a.seed, "wordlex_sha256": sha_file(a.wordlex),
                                           "strata": res}, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: v["pool"] for k, v in res.items()}))
    elif a.cmd == "tree":
        sys.exit(tree(a.text, a.tree, a.evidence, a.frozen_tree, a.out))
    elif a.cmd == "score":
        score(a.truth, a.evidence)
    else:
        sys.exit(verify(a.view, a.text, a.evidence))


if __name__ == "__main__":
    main()
