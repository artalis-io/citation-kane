#!/usr/bin/env python3
"""Extraction receipts (A2c.5, design § 9): what PDF -> text extraction did, per issue.

Usage: extraction_receipt.py [--data DIR] [--out DIR] [ISSUE ...]

For every issue in DIR/mk/manifest.json, writes OUT/<issue>.json (default
OUT: DIR/eval/a2c5/extraction) and OUT/summary.json. A receipt records:

- the original: its SHA-256 (checked against the file), URL, retrieval time,
  size, and its page count as pdfinfo reads it;
- the extractor: pdftotext, its version, and the mode (-raw);
- the outputs: source_text (DIR/mk/text-source, untouched) and repaired_text
  (DIR/mk/text-raw) with their digests, and the repair map (DIR/mk/text-repair)
  with its digest; the map's hashes must match both texts;
- the transformations from source_text to repaired_text, rebuilt byte for byte:
  newline normalisation (a lone CR or CRLF read as LF by mk_text.py, which its repair
  map does not record) and the inserted spaces;
- per page of source_text (pages end at form feeds): its byte range, its
  character count, its share of control characters other than line terminators
  (LF, CR, tab, form feed), whether it is garbled (that share above 5%, the
  threshold mk_instruments.py applies to repaired_text, where a CR is already a LF),
  whether any text was extracted, and its form-feed index;
- declared omissions: pages with no text and garbled pages;
- the trust assumptions it rests on, by name (T1-T3 below), and the receipt's
  own digest (SHA-256 of its canonical JSON without the digest field).

The checks: the extracted page count equals the PDF's, every page has an entry, and
repaired_text is exactly source_text with the declared transformations. Any page
without text is an explicit omission, never silent.

Trust assumptions while PDF-level verification is deferred (design § 9):
  T1  Text pdftotext extracts from a page is that page's text, in content order.
  T2  Text it does not extract (images, vector glyphs, tables drawn as graphics) is
      flagged only by the declared heuristics: empty pages, the control-character
      share, garbled pages.
  T3  The download is the publisher's original, because its digest matches the
      manifest; the publisher's signature is not yet verified.

pdftotext and pdfinfo (Poppler) are development tools, never library dependencies.
Standard library only otherwise.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

VERSION = "cik-extraction-receipt/2"
TRUST = {
    "T1": "text pdftotext extracts from a page is that page's text, in content order",
    "T2": "text it does not extract (images, vector glyphs, tables drawn as graphics) is flagged "
          "only by the declared heuristics: empty pages, the control-character share, garbled pages",
    "T3": "the download is the publisher's original because its digest matches the manifest; the "
          "publisher's signature is not verified",
}
GARBLED_SHARE = 0.05


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def tool_version(cmd):
    r = subprocess.run([cmd, "-v"], capture_output=True, text=True, check=False)
    first = (r.stdout + r.stderr).strip().splitlines()
    return first[0] if first else "unknown"


def pdf_pages(pdf):
    r = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True, check=False)
    m = re.search(r"^Pages:\s+(\d+)", r.stdout, re.M)
    return int(m.group(1)) if m else None


def pages_of(source: bytes):
    """Pages of pdftotext output: each ends at a form feed (the last may be empty)."""
    out, start, k = [], 0, 0
    while True:
        ff = source.find(b"\f", start)
        end = ff if ff >= 0 else len(source)
        if ff < 0 and start == len(source):
            break
        text = source[start:end].decode("utf-8", errors="replace")
        chars = len(text)
        # line terminators are layout, not garbling: pdftotext writes a carriage return inside
        # table cells ("\t\r \u00a0"), and receipt/1 counted it, which declared 486 legible
        # table pages garbled
        ctrl = sum(1 for ch in text if ord(ch) < 32 and ch not in "\n\r\t\f")
        visible = sum(1 for ch in text if not ch.isspace())
        out.append({"page": k + 1, "start": start, "end": end, "chars": chars,
                    "control_share": round(ctrl / chars, 6) if chars else 0.0,
                    "garbled": chars > 0 and ctrl / chars > GARBLED_SHARE,
                    "text_extracted": visible > 0, "form_feed": ff if ff >= 0 else None})
        if ff < 0:
            break
        start = ff + 1
        k += 1
    # pdftotext ends every page with a form feed: a final empty piece is not a page
    if out and out[-1]["form_feed"] is None and out[-1]["chars"] == 0:
        out.pop()
    return out


def canonical(d):
    return json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def receipt(issue, man, mk, versions):
    pdf = mk / "pdf" / f"{issue}.pdf"
    src = mk / "text-source" / f"{issue}.txt"
    rep = mk / "text-raw" / f"{issue}.txt"
    rmap = mk / "text-repair" / f"{issue}.json"
    problems = []
    original = {"sha256": man.get("sha256"), "url": man.get("url"), "retrieved": man.get("retrieved"),
                "bytes": man.get("bytes"), "pages": None, "file_sha256_matches": None}
    if pdf.exists():
        original["file_sha256_matches"] = sha256_file(pdf) == man.get("sha256")
        original["pages"] = pdf_pages(pdf)
        if not original["file_sha256_matches"]:
            problems.append("the PDF's digest differs from the manifest")
    else:
        problems.append("the PDF is not in the archive")
    source = src.read_bytes() if src.exists() else None
    repaired = rep.read_bytes() if rep.exists() else None
    outputs = {
        "source_text": {"path": f"mk/text-source/{issue}.txt",
                        "sha256": hashlib.sha256(source).hexdigest() if source is not None else None},
        "repaired_text": {"path": f"mk/text-raw/{issue}.txt",
                          "sha256": hashlib.sha256(repaired).hexdigest() if repaired is not None else None},
        "repair_map": None,
    }
    if source is None:
        problems.append("no source_text")
    if repaired is None:
        problems.append("no repaired_text")
    # source_text -> repaired_text, rebuilt byte for byte: mk_text.py read source_text with
    # universal newlines, so a lone CR (or CRLF) became LF before the recorded spaces were
    # inserted at character offsets of that text. The newline step is not in the repair map;
    # the receipt declares it.
    transformations = []
    if source is not None and repaired is not None:
        text = source.decode("utf-8")
        cr = text.count("\r")
        crlf = text.count("\r\n")
        # only a respaced issue went through mk_text.py's universal-newline read and write
        norm = text.replace("\r\n", "\n").replace("\r", "\n") if rmap.exists() else text
        if cr and rmap.exists():
            transformations.append({"kind": "newline_normalisation", "carriage_returns": cr,
                                    "crlf": crlf, "declared_in_repair_map": False})
        spaces = []
        if rmap.exists():
            m = json.loads(rmap.read_text(encoding="utf-8"))
            spaces = m.get("inserted_spaces_at", [])
            outputs["repair_map"] = {"path": f"mk/text-repair/{issue}.json", "sha256": sha256_file(rmap),
                                     "tool": m.get("tool"), "inserted_spaces": len(spaces),
                                     "offsets_are": "characters of source_text after newline normalisation"}
            if m.get("source_sha256") != hashlib.sha256(norm.encode("utf-8")).hexdigest():
                problems.append("the repair map's source hash matches neither source_text nor its "
                                "newline-normalised form")
            if m.get("repaired_sha256") != outputs["repaired_text"]["sha256"]:
                problems.append("the repair map's repaired hash differs from repaired_text")
            transformations.append({"kind": "inserted_spaces", "count": len(spaces)})
        parts, last = [], 0
        for i in spaces:
            parts.append(norm[last:i])
            parts.append(" ")
            last = i
        parts.append(norm[last:])
        rebuilt = "".join(parts).encode("utf-8")
        if rebuilt != repaired:
            problems.append("repaired_text is not source_text with the declared transformations")
    pages = pages_of(source) if source is not None else []
    if original["pages"] is not None and len(pages) != original["pages"]:
        problems.append(f"extracted {len(pages)} pages, the PDF has {original['pages']}")
    omissions = {"no_text": [p["page"] for p in pages if not p["text_extracted"]],
                 "garbled": [p["page"] for p in pages if p["garbled"]]}
    r = {"version": VERSION, "issue": issue, "original": original,
         "extractor": {"name": "pdftotext", "version": versions["pdftotext"], "mode": "-raw",
                       "page_count_by": versions["pdfinfo"]},
         "outputs": outputs, "transformations": transformations, "pages": pages,
         "omissions": omissions,
         "check": {"pages_equal": original["pages"] is not None and len(pages) == original["pages"],
                   "problems": problems},
         "trust_assumptions": sorted(TRUST)}
    r["digest"] = "sha256:" + hashlib.sha256(canonical(r)).hexdigest()
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--out", default=None)
    ap.add_argument("issues", nargs="*")
    a = ap.parse_args()
    data = Path(a.data)
    mk = data / "mk"
    out = Path(a.out) if a.out else data / "eval" / "a2c5" / "extraction"
    manifest = json.loads((mk / "manifest.json").read_text(encoding="utf-8"))
    issues = a.issues or sorted(manifest)
    versions = {"pdftotext": tool_version("pdftotext"), "pdfinfo": tool_version("pdfinfo")}
    out.mkdir(parents=True, exist_ok=True)
    summary = {"version": VERSION, "trust_assumptions": TRUST, "tools": versions, "issues": 0,
               "pages_equal": 0, "with_problems": {}, "pages": 0, "no_text_pages": 0,
               "garbled_pages": 0, "issues_with_omissions": 0,
               "newline_normalisation": {"issues": 0, "carriage_returns": 0},
               "issues_with_inserted_spaces": 0, "inserted_spaces": 0,
               "text_without_manifest": sorted({p.stem for p in (mk / "text-raw").glob("*.txt")} - set(manifest))}
    for issue in issues:
        r = receipt(issue, manifest.get(issue, {}), mk, versions)
        (out / f"{issue}.json").write_text(json.dumps(r, ensure_ascii=False, indent=1) + "\n",
                                           encoding="utf-8")
        summary["issues"] += 1
        summary["pages_equal"] += r["check"]["pages_equal"]
        summary["pages"] += len(r["pages"])
        summary["no_text_pages"] += len(r["omissions"]["no_text"])
        summary["garbled_pages"] += len(r["omissions"]["garbled"])
        summary["issues_with_omissions"] += bool(r["omissions"]["no_text"] or r["omissions"]["garbled"])
        for t in r["transformations"]:
            if t["kind"] == "newline_normalisation":
                summary["newline_normalisation"]["issues"] += 1
                summary["newline_normalisation"]["carriage_returns"] += t["carriage_returns"]
            elif t["kind"] == "inserted_spaces" and t["count"]:
                summary["issues_with_inserted_spaces"] += 1
                summary["inserted_spaces"] += t["count"]
        if r["check"]["problems"]:
            summary["with_problems"][issue] = r["check"]["problems"]
    (out / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n",
                                      encoding="utf-8")
    print(f"extraction_receipt: {summary['issues']} issues; page counts equal in "
          f"{summary['pages_equal']}; {summary['pages']} pages, {summary['no_text_pages']} without "
          f"text, {summary['garbled_pages']} garbled; newline normalisation in "
          f"{summary['newline_normalisation']['issues']} issues "
          f"({summary['newline_normalisation']['carriage_returns']} CRs); "
          f"{len(summary['with_problems'])} issues with problems; text without a manifest entry: "
          f"{summary['text_without_manifest']}")
    sys.exit(1 if summary["with_problems"] else 0)


if __name__ == "__main__":
    main()
