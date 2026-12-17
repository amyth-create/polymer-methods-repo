"""Register station of the literature line: create data/references/<key>.yaml from a DOI.

Usage:
  python scripts/register_reference.py <doi> [<doi> ...]

Bibliographic data is read from Crossref for exactly that DOI, so the entry is written with
doi_verified: true. The key is first author + year + first title word. Existing DOIs are skipped.
Only the DOI is sent to Crossref.
"""
from __future__ import annotations

import json
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

import yaml

from common import DATA, load_repo

TYPES = {"journal-article": "journal_article", "book": "book", "monograph": "book", "book-chapter": "book_chapter",
         "standard": "standard", "dissertation": "thesis", "dataset": "dataset", "proceedings-article": "journal_article"}
STOP = {"a", "an", "the", "on", "of", "new", "in", "for", "to", "and"}


def ascii_slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]", "", text.lower())


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    repo = load_repo()
    known = {(ref.get("doi") or "").lower(): rid for rid, ref in repo.by_id("references").items()}
    keys = set(known.values())
    for doi in (d.lower().replace("https://doi.org/", "") for d in sys.argv[1:]):
        if doi in known:
            print(f"{doi}: already registered as {known[doi]}")
            continue
        request = urllib.request.Request("https://api.crossref.org/works/" + urllib.parse.quote(doi),
                                         headers={"User-Agent": "polymer-hplc-methods-library-register/0.1"})
        with urllib.request.urlopen(request, timeout=60) as response:
            m = json.load(response)["message"]
        title = re.sub(r"<[^>]+>", "", " ".join((m.get("title") or [""])[0].split()))
        year = ((m.get("issued") or {}).get("date-parts") or [[None]])[0][0]
        authors = [f"{a.get('family', '')}, {'. '.join(p[0] for p in a.get('given', '').split())}.".replace(", .", "")
                   for a in m.get("author", [])]
        first_word = next((w for w in re.findall(r"[A-Za-z]+", title) if w.lower() not in STOP), "untitled")
        base = ascii_slug((m.get("author") or [{}])[0].get("family", "anon")) + str(year) + ascii_slug(first_word)
        key, suffix = base, "b"
        while key in keys:
            key, suffix = base + suffix, chr(ord(suffix) + 1)
        keys.add(key)
        entry = {
            "id": key, "type": TYPES.get(m.get("type"), "journal_article"), "title": title, "authors": authors,
            "year": year, "container": (m.get("container-title") or [None])[0], "volume": m.get("volume"),
            "pages": m.get("page"), "doi": doi, "url": None, "open_access": None, "doi_verified": True,
            "mining_status": "not_started", "notes": None,
        }
        path = DATA / "references" / f"{key}.yaml"
        path.write_text(yaml.safe_dump(entry, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8")
        print(f"{doi}: registered as {key}")
        time.sleep(1.5)


if __name__ == "__main__":
    main()
