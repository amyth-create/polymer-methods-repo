"""Fetch abstracts for queued papers from OpenAlex into a local cache for screening.

Usage:
  python scripts/fetch_abstracts.py                       papers with status include, include_review, maybe
  python scripts/fetch_abstracts.py --status to_screen    another status (repeatable, comma separated)

The cache (literature/abstracts_cache.json) is for reading during screening only. It is listed in
.gitignore and must not be published, because abstracts are the publishers' text.
Only DOIs are sent to OpenAlex. Set OPENALEX_MAILTO or OPENALEX_API_KEY in the environment if the
service asks for identification.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request

from common import ROOT

QUEUE = ROOT / "literature" / "queue.csv"
CACHE = ROOT / "literature" / "abstracts_cache.json"
BATCH = 40


def fetch(dois: list[str]) -> list[dict]:
    params = {"filter": "doi:" + "|".join(dois), "per-page": str(len(dois)),
              "select": "doi,abstract_inverted_index,open_access"}
    for name, key in (("mailto", "OPENALEX_MAILTO"), ("api_key", "OPENALEX_API_KEY")):
        if os.environ.get(key):
            params[name] = os.environ[key]
    request = urllib.request.Request("https://api.openalex.org/works?" + urllib.parse.urlencode(params),
                                     headers={"User-Agent": "polymer-hplc-methods-library-screening/0.1"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.load(response)["results"]
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 3:
                raise
            time.sleep(10 * (attempt + 1))
    return []


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--status", default="include,include_review,maybe")
    args = parser.parse_args()
    wanted = set(args.status.split(","))

    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    with open(QUEUE, newline="", encoding="utf-8") as handle:
        dois = [row["doi"].lower() for row in csv.DictReader(handle) if row["status"] in wanted]
    todo = [doi for doi in dois if doi not in cache]
    for start in range(0, len(todo), BATCH):
        batch = todo[start:start + BATCH]
        found = {}
        for work in fetch(batch):
            doi = (work.get("doi") or "").lower().replace("https://doi.org/", "")
            index = work.get("abstract_inverted_index") or {}
            words = sorted((position, word) for word, positions in index.items() for position in positions)
            found[doi] = {"abstract": " ".join(word for _, word in words) or None,
                          "open_access_url": (work.get("open_access") or {}).get("oa_url")}
        for doi in batch:
            cache[doi] = found.get(doi, {"abstract": None, "open_access_url": None})
        time.sleep(1.0)
    CACHE.write_text(json.dumps(cache, ensure_ascii=False, indent=1), encoding="utf-8")
    have = sum(1 for doi in dois if cache[doi]["abstract"])
    open_access = sum(1 for doi in dois if cache[doi]["open_access_url"])
    print(f"{len(dois)} papers, {have} with an abstract, {open_access} with an open-access full text link")


if __name__ == "__main__":
    main()
