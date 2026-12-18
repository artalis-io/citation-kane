#!/usr/bin/env python3
"""Experimental A3, Phase 2.2 workstream 4: the typography constraint on disputed list ends, from
PDF coordinates, with a per-issue calibration fixed before any result was seen.

**Evidence.** `pdftotext -bbox-layout` of a gazette issue (mk/pdf/ISSUE.pdf): every text line
with its page and its left edge (xMin, PDF points). Character columns (`-layout`) are never
evidence; text only locates a line.

**The rule (Magyar Közlöny typesetting).** Within a list, a line that continues an item is set
with a hanging indent past the item's label; text of the unit that holds the list (its opening
words before the first item, its closing words after the last) is set at the items' label
column. For a line on the same page as the reference label at x0, with dx = xMin - x0:
- dx >= LEAF_MIN: the item's continuation (class `leaf`);
- |dx| <= PARENT_TOL: the enclosing unit's text (class `parent`);
- otherwise: no decision.

**Calibration (per issue), only on lists whose ownership the structure already fixes:**
- `leaf` examples: the continuation lines of an item that is followed, on the same page, by its
  next sibling's label at the same column (enumeration: nothing between two siblings belongs to
  the parent). Reference x0: the item's label.
- `parent` examples: the continuation lines of a unit's opening words between its label line and
  its first item ("a)", "aa)", or "1."), where a second item follows at the same column
  (hierarchy: text before the first child is the parent's). Reference x0: the first item's label.
Each example list is assigned to the calibration or the held-out split by SHA-256 of
(issue, page, label y) (one in three held out). The parameters and the minimum below were fixed
before looking at any calibration result; they were chosen from one page of the Mt. issue
(2012-002 p. 3: labels at x 104.88, paragraph labels at 89.43, the closing words "alkalmazni
kell." at 104.88), which is disclosed here.

**Admissible** for an issue iff the calibration split has at least MIN_CAL lines of each class,
the held-out split at least MIN_HELD of each, and **no** line of either split is misclassified or
left undecided. Otherwise typography is not a constraint for that issue.

  tools/mt_p22_typography.py --mk MK --issue ISSUE [--issue ...] --cache DIR --out FILE
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys

LEAF_MIN = 4.0      # points past the label: a continuation
PARENT_TOL = 1.5    # points either side of the label: the enclosing unit's text
MIN_CAL = 30        # lines of each class in the calibration split
MIN_HELD = 10       # lines of each class in the held-out split
PARAMS = {"leaf_min": LEAF_MIN, "parent_tol": PARENT_TOL, "min_cal": MIN_CAL, "min_held": MIN_HELD}

POINT = re.compile(r"^([a-z]{1,3})\)\s")
NUMBERED = re.compile(r"^(\d{1,3})\.\s(?!§)")
PARA = re.compile(r"^\((\d+[a-z]?)\)\s")
SECTION = re.compile(r"^\d+(?:/[A-Z])?\.\s§")
LINE = re.compile(r'<line xMin="([0-9.]+)" yMin="([0-9.]+)" xMax="([0-9.]+)" yMax="([0-9.]+)">(.*?)</line>', re.S)
WORD = re.compile(r"<word[^>]*>(.*?)</word>", re.S)


def fold(t):
    """the gazette fonts' substitutes (õ for ő, û for ű), and XML entities, for matching"""
    t = t.replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'")
    return t.replace("õ", "ő").replace("Õ", "Ő").replace("û", "ű").replace("Û", "Ű")


def lines_of(mk, issue, cache):
    """[(page, x, y, text)] in page order, then y, then x"""
    os.makedirs(cache, exist_ok=True)
    out = os.path.join(cache, issue + ".bbox.html")
    pdf = os.path.join(mk, "pdf", issue + ".pdf")
    if not os.path.exists(out):
        if not os.path.exists(pdf):
            return None
        subprocess.run(["pdftotext", "-bbox-layout", pdf, out], check=True)
    html = open(out, encoding="utf-8").read()
    res = []
    for pno, page in enumerate(html.split("<page ")[1:], 1):
        for m in LINE.finditer(page):
            words = [fold(w) for w in WORD.findall(m.group(5))]
            res.append((pno, float(m.group(1)), float(m.group(2)), " ".join(words)))
    res.sort(key=lambda r: (r[0], round(r[2], 1), r[1]))
    return res


def item_label(text):
    for rx, kind in ((POINT, "point"), (NUMBERED, "numbered")):
        m = rx.match(text)
        if m:
            return kind, m.group(1)
    return None


def successor(kind, a, b):
    if kind == "numbered":
        return int(b) == int(a) + 1
    if len(a) != len(b):
        return len(a) == 2 and len(b) == 2 and a[0] == b[0] and ord(b[1]) == ord(a[1]) + 1
    return a[:-1] == b[:-1] and ord(b[-1]) == ord(a[-1]) + 1


def first_item(kind, lab):
    return (kind == "numbered" and lab == "1") or lab in ("a", "aa")


def classify(dx):
    if dx >= LEAF_MIN:
        return "leaf"
    if abs(dx) <= PARENT_TOL:
        return "parent"
    return None


def is_label_line(text):
    return bool(item_label(text) or PARA.match(text) or SECTION.match(text))


def split_of(issue, page, y):
    h = hashlib.sha256(f"{issue}:{page}:{y:.1f}".encode()).digest()
    return "held" if h[0] % 3 == 0 else "cal"


def calibrate(issue, L):
    """examples: (split, class wanted, class given, page, x, x0, text)"""
    ex = []
    n = len(L)
    for i in range(n):
        p, x, y, t = L[i]
        lab = item_label(t)
        # leaf examples: an item, its continuation lines, then its next sibling at the same x
        if lab:
            j = i + 1
            cont = []
            while j < n and L[j][0] == p and not is_label_line(L[j][3]) and L[j][2] > y:
                cont.append(L[j])
                j += 1
            if cont and j < n and L[j][0] == p and abs(L[j][1] - x) <= 0.5:
                nl = item_label(L[j][3])
                if nl and nl[0] == lab[0] and successor(lab[0], lab[1], nl[1]):
                    sp = split_of(issue, p, y)
                    for c in cont:
                        ex.append((sp, "leaf", classify(c[1] - x), p, c[1], x, c[3]))
        # parent examples: a unit's label line, its opening continuation lines, then a first
        # item and its sibling at the same x
        if PARA.match(t) or SECTION.match(t) or (lab and not first_item(*lab)):
            j = i + 1
            cont = []
            while j < n and L[j][0] == p and not is_label_line(L[j][3]):
                cont.append(L[j])
                j += 1
            if not cont or j >= n or L[j][0] != p:
                continue
            fl = item_label(L[j][3])
            if not fl or not first_item(*fl):
                continue
            x0 = L[j][1]
            k = j + 1
            sib = False
            while k < n and L[k][0] == p and k < j + 40:
                nl = item_label(L[k][3])
                if nl and abs(L[k][1] - x0) <= 0.5:
                    sib = nl[0] == fl[0] and successor(fl[0], fl[1], nl[1])
                    break
                if PARA.match(L[k][3]) or SECTION.match(L[k][3]):
                    break
                k += 1
            if not sib or x0 <= x + 0.5:  # the items must sit inside the unit's label
                continue
            sp = split_of(issue, p, y)
            for c in cont:
                ex.append((sp, "parent", classify(c[1] - x0), p, c[1], x0, c[3]))
    return ex


def verdict(ex):
    cnt = {s: {"leaf": 0, "parent": 0} for s in ("cal", "held")}
    miss = {s: 0 for s in ("cal", "held")}
    misses = []
    for sp, want, got, p, x, x0, t in ex:
        cnt[sp][want] += 1
        if got != want:
            miss[sp] += 1
            misses.append({"split": sp, "want": want, "got": got, "page": p, "x": x, "x0": x0, "text": t[:80]})
    enough = all(cnt["cal"][c] >= MIN_CAL for c in cnt["cal"]) and all(cnt["held"][c] >= MIN_HELD for c in cnt["held"])
    acc = {s: (round(1 - miss[s] / sum(cnt[s].values()), 4) if sum(cnt[s].values()) else None) for s in cnt}
    return {"counts": cnt, "misses": miss, "accuracy": acc, "enough": enough,
            "admissible": enough and miss["cal"] == 0 and miss["held"] == 0, "miss_examples": misses[:20]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mk", required=True)
    ap.add_argument("--issue", action="append", required=True)
    ap.add_argument("--cache", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    rep = {"version": "cik-a3-p22-typography/1", "params": PARAMS, "issues": {}}
    for issue in a.issue:
        L = lines_of(a.mk, issue, a.cache)
        if L is None:
            rep["issues"][issue] = {"admissible": False, "why": "no_pdf"}
            continue
        v = verdict(calibrate(issue, L))
        rep["issues"][issue] = v
        print(issue, json.dumps({k: v[k] for k in ("counts", "misses", "accuracy", "admissible")}), file=sys.stderr)
    json.dump(rep, open(a.out, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
