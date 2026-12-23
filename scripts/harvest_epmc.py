"""Harvest open-access papers with readable full text from Europe PMC into literature/queue.csv.

Usage:
  python scripts/harvest_epmc.py [--rows 100] [--dry-run]

Europe PMC searches inside the full text of the papers it holds, and it holds open-access papers
of publishers that refuse scripts on their own sites (ACS, RSC, MDPI and others). This harvest runs
the search strings under `epmc_queries` in literature/queries.yaml, limited to papers that are
open access and have their full text in Europe PMC, so that every hit can be read by
scripts/fetch_open.py from any network and without a key.

The search phrase was found in the full text, so the method need not be in the title. A hit is
kept when its title names a polymer and none of the off-topic terms of scripts/harvest_wide.py,
and it is not yet in the queue. New rows get status `to_screen` and a query id starting with
`epmc-`. The licence and the address of
the open copy go to literature/open_access.csv. Existing rows are never changed.

Only search strings are sent to Europe PMC. No key is needed.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

from common import ROOT, load_yaml
from harvest_open import SIDE_FIELDS, SIDECAR
from harvest_wide import AGENT, FIELDS, NOISE, POLYMER, QUEUE, QUERIES, known_dois

API = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"
PAUSE_SECONDS = 1.0


def search(query: str, rows: int) -> list:
    params = {"query": f"({query}) AND OPEN_ACCESS:Y AND IN_EPMC:Y", "format": "json", "resultType": "core",
              "pageSize": str(rows)}
    request = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}", headers={"User-Agent": AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.load(response).get("resultList", {}).get("result") or []
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"  {type(error).__name__}, retrying")
            time.sleep(10 * (attempt + 1))
    return []


def plain(text: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", "", text or "").split())


def looks_relevant(title: str) -> bool:
    """The full text matched the search phrase; the title must name a polymer and no off-topic term."""
    return bool(POLYMER.search(title)) and not NOISE.search(title)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rows", type=int, default=100)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    known = known_dois()
    with open(SIDECAR, newline="", encoding="utf-8") as handle:
        already_open = {row["doi"] for row in csv.DictReader(handle)}
    queue_rows, side_rows, rejected = [], [], 0
    for entry in load_yaml(QUERIES)["epmc_queries"]:
        hits = search(entry["query"], args.rows)
        added = 0
        for hit in hits:
            doi = (hit.get("doi") or "").lower()
            title = plain(hit.get("title")).rstrip(".")
            journal = ((hit.get("journalInfo") or {}).get("journal") or {}).get("title") or ""
            if not doi or (hit.get("pubTypeList") or {}).get("pubType") == ["Preprint"]:
                continue
            side = {"doi": doi, "oa_status": "", "journal_fully_open": "", "in_doaj": "",
                    "licence": hit.get("license") or "", "version": "publishedVersion", "host": "Europe PMC",
                    "pdf_url": "", "landing_url": f"https://europepmc.org/article/PMC/{hit.get('pmcid', '')}",
                    "publisher": ""}
            if doi in known:
                if doi not in already_open:          # readable copy of a paper the queue already holds
                    already_open.add(doi)
                    side_rows.append(side)
                continue
            if not looks_relevant(title):
                rejected += 1
                continue
            known.add(doi)
            already_open.add(doi)
            queue_rows.append({"doi": doi, "year": hit.get("pubYear") or "", "title": title, "journal": journal,
                               "type": "journal-article", "query_id": f"epmc-{entry['id']}", "status": "to_screen",
                               "screened_by": "", "decision_note": "", "oa_url": side["landing_url"]})
            side_rows.append(side)
            added += 1
        print(f"{entry['id']}: {len(hits)} hits, {added} new after the filter", flush=True)
        time.sleep(PAUSE_SECONDS)
    new = {row["doi"] for row in queue_rows}
    print(f"\n{len(queue_rows)} new candidates; {rejected} hits rejected by the filter; "
          f"{sum(row['doi'] not in new for row in side_rows)} readable copies found for papers already in the queue.")
    for journal, count in Counter(row["journal"] or "(none)" for row in queue_rows).most_common(25):
        print(f"  {count:3d}  {journal}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    with open(QUEUE, "a", newline="", encoding="utf-8") as handle:
        csv.DictWriter(handle, fieldnames=FIELDS).writerows(queue_rows)
    with open(SIDECAR, "a", newline="", encoding="utf-8") as handle:
        csv.DictWriter(handle, fieldnames=SIDE_FIELDS).writerows(side_rows)
    print(f"Appended {len(queue_rows)} candidates to {QUEUE.relative_to(ROOT)} and {len(side_rows)} rows to "
          f"{SIDECAR.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
