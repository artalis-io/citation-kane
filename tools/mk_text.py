#!/usr/bin/env python3
"""Extract text from fetched Magyar Közlöny PDFs with pdftotext (Poppler).

Usage: mk_text.py [--data DIR]

Writes DIR/mk/text/<key>.txt for every DIR/mk/pdf/<key>.pdf that has no text
yet, in reading order (no -layout). pdftotext is a development tool only,
never a runtime dependency of the library.
Default DIR: ~/artalis.io/data/citation-kane.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    a = ap.parse_args()
    if not shutil.which("pdftotext"):
        sys.exit("pdftotext not found (install Poppler)")
    root = Path(a.data) / "mk"
    (root / "text").mkdir(parents=True, exist_ok=True)
    for pdf in sorted((root / "pdf").glob("*.pdf")):
        txt = root / "text" / (pdf.stem + ".txt")
        if txt.exists():
            continue
        subprocess.run(["pdftotext", "-enc", "UTF-8", str(pdf), str(txt)], check=True)
        print(f"{pdf.stem}: {txt.stat().st_size} bytes of text")


if __name__ == "__main__":
    main()
