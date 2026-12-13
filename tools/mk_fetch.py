#!/usr/bin/env python3
"""Fetch Magyar Közlöny issues listed in the official RSS feed, politely.

Usage: mk_fetch.py [--data DIR] [--limit N] [--delay SECONDS]
       mk_fetch.py --month YYYY-MM [--serials N,N,...] [--data DIR] [--delay SECONDS]
       mk_fetch.py --annexes [ISSUE ...] [--data DIR] [--delay SECONDS]

Without --month, reads https://magyarkozlony.hu/feed (the latest 100
publications). With --month, reads the site's issue list for that month
for older years). Either way it keeps the Magyar Közlöny issues (not
Hivatalos Értesítő), optionally only the listed serial numbers, and
downloads each issue's PDF to DIR/mk/pdf/<year>-<serial>.pdf. A file
already present is never fetched again. Requests are spaced DELAY seconds apart and identify the
client honestly. DIR/mk/manifest.json records each file's URL, size, SHA-256
and retrieval time.

Some issues publish annexes as separate files ("… melléklete jelen Magyar
Közlöny mellékleteként, az MK_17_191_28MNBr_1_15mell.pdf fájlnév alatt
található"), listed on the issue's "Mellékletek" page. --annexes fetches
them for the named issues, or for every acquired issue whose text
(mk/text-raw) announces one ("… oldalait képezi/képezik", in any of the
three phrasings), to DIR/mk/annex/<issue>/<file name>, recorded in
DIR/mk/annex-manifest.json.

Magyar Közlöny publishes no terms of use and its robots.txt allows all
crawling (docintel-qualification licences/legislation-sources-2026-12-12.md).
The files are data: keep them outside the repository.
Default DIR: ~/artalis.io/data/citation-kane. Python standard library only.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

FEED = "https://magyarkozlony.hu/feed"
NS = "{https://magyarkozlony.hu/rss}"
USER_AGENT = "citation-kane-dev/0.1 (legal citation research; polite, cached)"
_last = 0.0


def get(url, delay):
    global _last
    wait = _last + delay - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=120) as r:
        if r.status != 200:
            raise RuntimeError(f"{url}: HTTP {r.status}")
        body = r.read()
    _last = time.monotonic()
    return body


ROW = re.compile(r'<b itemprop="name">Magyar Közlöny (\d{4})\. évi (\d+)\. szám</b>.*?'
                 r'href="(https://magyarkozlony\.hu/hivatalos-lapok/[0-9A-Za-z]+/dokumentumok/[0-9a-f]+/letoltes)"',
                 re.S)


def feed_issues(delay):
    feed = ET.fromstring(get(FEED, delay))
    issues = []
    for item in feed.findall("channel/item"):
        if item.findtext(NS + "type") != "Magyar Közlöny":
            continue
        enc = item.find("enclosure")
        if enc is None or enc.get("type") != "application/pdf":
            continue
        year, serial = item.findtext(NS + "year"), item.findtext(NS + "serial")
        issues.append((f"{year}-{int(serial):03d}", enc.get("url"), item.findtext("title")))
    return issues


def month_issues(month, delay, max_pages=10):
    """Every Magyar Közlöny issue in a month's listing, following its pages."""
    year, mon = month.split("-")
    seen = {}
    for n in range(1, max_pages + 1):
        url = f"https://magyarkozlony.hu/?query=%2A&year={int(year)}&month={int(mon)}&page={n}"
        page = get(url, delay).decode("utf-8", "replace")
        rows = ROW.findall(page)
        for y, serial, link in rows:
            key = f"{y}-{int(serial):03d}"
            seen.setdefault(key, (key, link, f"Magyar Közlöny {y}. évi {serial}. szám"))
        if not rows or f"page={n + 1}" not in page:
            break
    return sorted(seen.values())


LINK = re.compile(r'href="(https://magyarkozlony\.hu/hivatalos-lapok/[0-9A-Za-z]+/dokumentumok/[0-9a-f]+/letoltes)"')


def fetch_annexes(root, issues, delay):
    """Download the separately published annexes of the given issues."""
    manifest = json.loads((root / "manifest.json").read_text())
    path = root / "annex-manifest.json"
    done = json.loads(path.read_text()) if path.exists() else {}
    if not issues:
        issues = sorted(p.stem for p in (root / "text-raw").glob("*.txt")
                        if "oldalait képez" in p.read_text(encoding="utf-8", errors="replace"))
    for key in issues:
        if key in done:
            print(f"{key}: cached ({len(done[key]['files'])} annex files)")
            continue
        url = manifest.get(key, {}).get("url")
        if not url or "/dokumentumok/" not in url:
            print(f"{key}: no issue URL in the manifest")
            continue
        page = get(url.split("/dokumentumok/")[0] + "/dokumentumok", delay).decode("utf-8", "replace")
        files = {}
        # each annex row: its file name, then its links: the PDF and, for
        # issues before 2013-05-03, a detached SDX signature ("Aláírás",
        # XAdES XML, served as <name>.x132), kept for source authentication
        names = list(re.finditer(r"<b>([^<]+?\.pdf)</b>", page))
        for i, m in enumerate(names):
            row = page[m.end():names[i + 1].start() if i + 1 < len(names) else len(page)]
            for link in dict.fromkeys(LINK.findall(row)):
                body = get(link, delay)
                name = Path(m.group(1)).name
                if body.startswith(b"%PDF"):
                    kind = "pdf"
                elif body.lstrip().startswith(b"<?xml") and b"sdx" in body[:400]:
                    kind, name = "signature", name + ".x132"
                else:
                    raise RuntimeError(f"{key} {name}: neither a PDF nor an SDX signature")
                out = root / "annex" / key / name
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_bytes(body)
                files[name] = {"url": link, "kind": kind, "bytes": len(body),
                               "sha256": hashlib.sha256(body).hexdigest()}
        done[key] = {"files": files,
                     "retrieved": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
        path.write_text(json.dumps(done, ensure_ascii=False, indent=1, sort_keys=True))
        print(f"{key}: {len(files)} annex files")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/citation-kane"))
    ap.add_argument("--limit", type=int, default=10, help="issues to fetch (newest first)")
    ap.add_argument("--delay", type=float, default=5.0)
    ap.add_argument("--month", help="YYYY-MM: fetch from the archive listing instead of the feed")
    ap.add_argument("--serials", help="comma-separated issue numbers to keep (with --month)")
    ap.add_argument("--annexes", nargs="*", metavar="ISSUE",
                    help="fetch separately published annexes (of these issues, or all announced)")
    a = ap.parse_args()
    root = Path(a.data) / "mk"
    if a.annexes is not None:
        fetch_annexes(root, a.annexes, a.delay)
        return
    (root / "pdf").mkdir(parents=True, exist_ok=True)
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}

    if a.month:
        issues = month_issues(a.month, a.delay)
        if a.serials:
            keep = {int(x) for x in a.serials.split(",")}
            issues = [i for i in issues if int(i[0].split("-")[1]) in keep]
        a.limit = len(issues)
        if not issues:
            raise SystemExit(f"no Magyar Közlöny issues found for {a.month}")
    else:
        issues = feed_issues(a.delay)
    for key, url, title in issues[:a.limit]:
        path = root / "pdf" / f"{key}.pdf"
        if path.exists():
            print(f"{key}: cached")
            continue
        body = get(url, a.delay)
        if not body.startswith(b"%PDF"):
            raise RuntimeError(f"{key}: not a PDF")
        path.write_bytes(body)
        manifest[key] = {"title": title, "url": url, "bytes": len(body),
                         "sha256": hashlib.sha256(body).hexdigest(),
                         "retrieved": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1, sort_keys=True))
        print(f"{key}: {len(body)} bytes")


if __name__ == "__main__":
    main()
