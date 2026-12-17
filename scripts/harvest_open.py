"""Harvest open-access papers on polymer liquid chromatography into literature/queue.csv.

Usage:
  python scripts/harvest_open.py [--rows 200] [--pages 1] [--dry-run]

Runs the search strings under `wide_queries` in literature/queries.yaml against OpenAlex, limited
to journal articles that OpenAlex lists as open access. Keeps papers whose title looks like polymer
liquid chromatography (the same title filter as scripts/harvest_wide.py) and that are not yet in
the queue. New rows get status `to_screen`, a query id starting with `open-`, and the address of
the open copy in `oa_url`. Existing rows are never changed.

What kind of open access each paper has (fully open journal, hybrid, repository copy), its licence
and where the open copy sits are written to literature/open_access.csv, one row per DOI.

Only search strings are sent to OpenAlex. If OPENALEX_API_KEY is set in the .env file of the
repository root it is sent with each request; no other detail is sent.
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
from harvest_wide import AGENT, FIELDS, QUEUE, QUERIES, known_dois, relevant

SIDECAR = ROOT / "literature" / "open_access.csv"
SIDE_FIELDS = ["doi", "oa_status", "journal_fully_open", "in_doaj", "licence", "version", "host", "pdf_url",
               "landing_url", "publisher"]
API = "https://api.openalex.org/works"
SELECT = "id,doi,title,publication_year,type,primary_location,open_access,best_oa_location"
PAUSE_SECONDS = 1.0


def key() -> str:
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            match = re.match(r"\s*OPENALEX_API_KEY\s*=\s*(.+?)\s*$", line)
            if match:
                return match.group(1).strip("\"'")
    return ""


def search(query: str, token: str, rows: int, page: int) -> list:
    params = {"search": query, "filter": "open_access.is_oa:true,type:article", "per-page": str(rows),
              "page": str(page), "select": SELECT}
    if token:
        params["api_key"] = token
    request = urllib.request.Request(f"{API}?{urllib.parse.urlencode(params)}", headers={"User-Agent": AGENT})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.load(response).get("results") or []
        except urllib.error.HTTPError as error:
            if error.code == 429 and attempt < 2:
                time.sleep(20 * (attempt + 1))
                continue
            print(f"  HTTP {error.code}: {error.read().decode('utf-8', 'replace')[:160]}")
            return []
        except (urllib.error.URLError, TimeoutError) as error:
            print(f"  {type(error).__name__}, retrying")
            time.sleep(5)
    return []


def rows_from(work: dict, query_id: str) -> tuple:
    doi = (work.get("doi") or "").lower().replace("https://doi.org/", "")
    primary = work.get("primary_location") or {}
    source = primary.get("source") or {}
    best = work.get("best_oa_location") or {}
    best_source = best.get("source") or {}
    access = work.get("open_access") or {}
    queue_row = {"doi": doi, "year": work.get("publication_year") or "",
                 "title": " ".join(re.sub(r"<[^>]+>", "", work.get("title") or "").split()),
                 "journal": source.get("display_name") or "", "type": "journal-article", "query_id": query_id,
                 "status": "to_screen", "screened_by": "", "decision_note": "",
                 "oa_url": best.get("pdf_url") or best.get("landing_page_url") or access.get("oa_url") or ""}
    side_row = {"doi": doi, "oa_status": access.get("oa_status") or "",
                "journal_fully_open": "yes" if source.get("is_oa") else "no",
                "in_doaj": "yes" if source.get("is_in_doaj") else "no",
                "licence": best.get("license") or "", "version": best.get("version") or "",
                "host": best_source.get("display_name") or "", "pdf_url": best.get("pdf_url") or "",
                "landing_url": best.get("landing_page_url") or "",
                "publisher": source.get("host_organization_name") or ""}
    return queue_row, side_row


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rows", type=int, default=200)
    parser.add_argument("--pages", type=int, default=1)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    token = key()
    known = known_dois()
    already_open = set()
    if SIDECAR.exists():
        with open(SIDECAR, newline="", encoding="utf-8") as handle:
            already_open = {row["doi"] for row in csv.DictReader(handle)}
    queue_rows, side_rows, rejected, in_queue = [], [], 0, 0
    for entry in load_yaml(QUERIES)["wide_queries"]:
        hits = added = 0
        for page in range(1, args.pages + 1):
            works = search(entry["query"], token, args.rows, page)
            hits += len(works)
            for work in works:
                queue_row, side_row = rows_from(work, f"open-{entry['id']}")
                doi = queue_row["doi"]
                if not doi or not relevant(queue_row["title"]):
                    rejected += 1
                    continue
                if doi in known:
                    in_queue += 1
                    if doi not in already_open:      # open copy of a paper the queue already holds
                        already_open.add(doi)
                        side_rows.append(side_row)
                    continue
                known.add(doi)
                already_open.add(doi)
                queue_rows.append(queue_row)
                side_rows.append(side_row)
                added += 1
            time.sleep(PAUSE_SECONDS)
            if len(works) < args.rows:
                break
        print(f"{entry['id']}: {hits} hits, {added} new after the title filter", flush=True)
    new = {row["doi"] for row in queue_rows}
    fresh = [row for row in side_rows if row["doi"] in new]
    print(f"\n{len(queue_rows)} new candidates; {rejected} hits rejected by the title filter; "
          f"{len(side_rows) - len(fresh)} open copies found for papers already in the queue.")
    print("Kind of open access, new candidates:", dict(Counter(row["oa_status"] for row in fresh)))
    print("In a fully open journal:", sum(row["journal_fully_open"] == "yes" for row in fresh))
    print("Licences:", dict(Counter(row["licence"] or "none stated" for row in fresh).most_common(8)))
    print("Journals with the most candidates:")
    for journal, count in Counter(row["journal"] or "(none)" for row in queue_rows).most_common(25):
        print(f"  {count:3d}  {journal}")
    if args.dry_run:
        print("Dry run: nothing written.")
        return
    with open(QUEUE, "a", newline="", encoding="utf-8") as handle:
        csv.DictWriter(handle, fieldnames=FIELDS).writerows(queue_rows)
    new_file = not SIDECAR.exists()
    with open(SIDECAR, "a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=SIDE_FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerows(side_rows)
    print(f"Appended {len(queue_rows)} candidates to {QUEUE.relative_to(ROOT)} and {len(side_rows)} rows to "
          f"{SIDECAR.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
