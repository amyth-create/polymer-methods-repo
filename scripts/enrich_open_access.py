"""Record for every reference whether an open copy exists, from OpenAlex.

Usage:
  python scripts/enrich_open_access.py [--dry-run]

Looks up the DOI of every file in data/references/ in OpenAlex and writes two fields:
`open_access` (true or false) and, when an open copy exists and the reference has no `url` yet,
`url` with the address of the best open copy OpenAlex lists. An existing `url` is never changed.
The edit is made line by line, so the files keep their layout.

Only DOIs are sent to OpenAlex. If OPENALEX_API_KEY is set in the .env file of the repository
root it is sent with each request.
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
import urllib.request

from common import DATA, ROOT, load_repo
from harvest_open import key

AGENT = "polymer-hplc-methods-library-harvest/0.1"


def lookup(dois: list, token: str) -> dict:
    params = {"filter": "doi:" + "|".join(dois), "per-page": "100", "select": "doi,open_access,best_oa_location"}
    if token:
        params["api_key"] = token
    request = urllib.request.Request("https://api.openalex.org/works?" + urllib.parse.urlencode(params),
                                     headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=90) as response:
        works = json.load(response).get("results") or []
    out = {}
    for work in works:
        doi = (work.get("doi") or "").lower().replace("https://doi.org/", "")
        best = work.get("best_oa_location") or {}
        access = work.get("open_access") or {}
        out[doi] = (bool(access.get("is_oa")),
                    best.get("landing_page_url") or best.get("pdf_url") or access.get("oa_url") or "")
    return out


def main() -> None:
    dry = "--dry-run" in sys.argv
    token = key()
    references = {doc["doi"].lower(): path for path, doc in load_repo().references if doc.get("doi")}
    dois, found = sorted(references), {}
    for start in range(0, len(dois), 40):
        found.update(lookup(dois[start:start + 40], token))
        time.sleep(1)
    counts = {"open": 0, "closed": 0, "unknown": 0, "url added": 0}
    for doi, path in references.items():
        if doi not in found:
            counts["unknown"] += 1
            continue
        is_open, address = found[doi]
        counts["open" if is_open else "closed"] += 1
        text = path.read_text(encoding="utf-8")
        new = re.sub(r"^open_access:.*$", f"open_access: {'true' if is_open else 'false'}", text, count=1, flags=re.M)
        if is_open and address and re.search(r"^url: null\s*$", new, flags=re.M):
            new = re.sub(r"^url: null\s*$", f"url: {address}", new, count=1, flags=re.M)
            counts["url added"] += 1
        if new != text and not dry:
            path.write_text(new, encoding="utf-8", newline="\n")
    print(f"{len(references)} references with a DOI: {counts['open']} have an open copy, {counts['closed']} do not, "
          f"{counts['unknown']} are not in OpenAlex; {counts['url added']} addresses added"
          + (" (dry run, nothing written)" if dry else ""))


if __name__ == "__main__":
    main()
