"""Harvest candidate papers from Crossref into the screening queue (literature/queue.csv).

Usage:
  python scripts/harvest_crossref.py                 # run every query in literature/queries.yaml
  python scripts/harvest_crossref.py --per-polymer   # also run "<polymer name> + technique" queries
  python scripts/harvest_crossref.py --rows 100 --dry-run

Only titles and bibliographic data are fetched. New DOIs are appended with status `to_screen`.
Existing rows, including screening decisions, are never changed.

Crossref asks polite clients to identify themselves. Set the environment variable CROSSREF_MAILTO
to a project contact address if you want to use the polite pool. It is optional and never stored.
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

from common import ROOT, load_repo, load_yaml

QUEUE = ROOT / "literature" / "queue.csv"
QUERIES = ROOT / "literature" / "queries.yaml"
FIELDS = ["doi", "year", "title", "journal", "type", "query_id", "status", "screened_by", "decision_note", "oa_url"]
API = "https://api.crossref.org/works"
PAUSE_SECONDS = 2.0


def fetch(query: str, rows: int) -> list[dict]:
    params = {"query.bibliographic": query, "rows": str(rows),
              "select": "DOI,title,container-title,issued,type"}
    if os.environ.get("CROSSREF_MAILTO"):
        params["mailto"] = os.environ["CROSSREF_MAILTO"]
    request = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}",
                                     headers={"User-Agent": "polymer-hplc-methods-library-harvest/0.1"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response)["message"]["items"]
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == 3:
                raise
            time.sleep(15 * (attempt + 1))
    return []


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rows", type=int, default=50, help="results per query (default 50)")
    parser.add_argument("--per-polymer", action="store_true", help="add queries built from data/polymers")
    parser.add_argument("--only", help="run a single query id")
    parser.add_argument("--dry-run", action="store_true", help="print counts, write nothing")
    args = parser.parse_args()

    config = load_yaml(QUERIES)
    queries = [(q["id"], q["query"]) for q in config["queries"]]
    if args.per_polymer:
        for _, polymer in load_repo().polymers:
            for suffix_id, suffix in config["per_polymer_suffixes"].items():
                queries.append((f"{polymer['id']}--{suffix_id}", f"{polymer['name']} {suffix}"))
    if args.only:
        queries = [q for q in queries if q[0] == args.only]

    known: set[str] = set()
    if QUEUE.exists():
        with open(QUEUE, newline="", encoding="utf-8") as handle:
            known = {row["doi"].lower() for row in csv.DictReader(handle)}

    new_rows = []
    for query_id, query in queries:
        items = fetch(query, args.rows)
        added = 0
        for item in items:
            doi = (item.get("DOI") or "").lower()
            if not doi or doi in known or item.get("type") == "component":
                continue
            known.add(doi)
            added += 1
            new_rows.append({
                "doi": doi,
                "year": ((item.get("issued") or {}).get("date-parts") or [[None]])[0][0] or "",
                "title": " ".join((item.get("title") or [""])[0].split()),
                "journal": (item.get("container-title") or [""])[0],
                "type": item.get("type", ""),
                "query_id": query_id,
                "status": "to_screen",
                "screened_by": "",
                "decision_note": "",
            })
        print(f"{query_id}: {len(items)} hits, {added} new")
        time.sleep(PAUSE_SECONDS)

    if args.dry_run:
        print(f"Dry run: {len(new_rows)} new candidates, nothing written.")
        return
    write_header = not QUEUE.exists() or QUEUE.stat().st_size == 0
    with open(QUEUE, "a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        if write_header:
            writer.writeheader()
        writer.writerows(new_rows)
    print(f"Appended {len(new_rows)} candidates to {QUEUE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
