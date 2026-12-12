#!/usr/bin/env python3
"""Fetch Magyar Közlöny issues listed in the official RSS feed, politely.

Usage: mk_fetch.py [--data DIR] [--limit N] [--delay SECONDS]

Reads https://magyarkozlony.hu/feed (the latest 100 publications), keeps the
Magyar Közlöny issues (not Hivatalos Értesítő), and downloads each issue's
signed PDF to DIR/mk/pdf/<year>-<serial>.pdf. A file already present is never
fetched again. Requests are spaced DELAY seconds apart and identify the
client honestly. DIR/mk/manifest.json records each file's URL, size, SHA-256
and retrieval time.

Magyar Közlöny publishes no terms of use and its robots.txt allows all
crawling (docintel-qualification licences/legislation-sources-2026-12-12.md).
The files are data: keep them outside the repository.
Default DIR: ~/artalis.io/data/cite-swayze. Python standard library only.
"""

import argparse
import datetime as dt
import hashlib
import json
import os
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

FEED = "https://magyarkozlony.hu/feed"
NS = "{https://magyarkozlony.hu/rss}"
USER_AGENT = "cite-swayze-dev/0.1 (legal citation research; polite, cached)"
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


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", default=os.path.expanduser("~/artalis.io/data/cite-swayze"))
    ap.add_argument("--limit", type=int, default=10, help="issues to fetch (newest first)")
    ap.add_argument("--delay", type=float, default=5.0)
    a = ap.parse_args()
    root = Path(a.data) / "mk"
    (root / "pdf").mkdir(parents=True, exist_ok=True)
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}

    feed = ET.fromstring(get(FEED, a.delay))
    issues = []
    for item in feed.findall("channel/item"):
        if item.findtext(NS + "type") != "Magyar Közlöny":
            continue
        enc = item.find("enclosure")
        if enc is None or enc.get("type") != "application/pdf":
            continue
        year, serial = item.findtext(NS + "year"), item.findtext(NS + "serial")
        issues.append((f"{year}-{int(serial):03d}", enc.get("url"), item.findtext("title")))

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
