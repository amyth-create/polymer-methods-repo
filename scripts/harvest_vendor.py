"""Harvest candidate vendor application notes into literature/vendor_queue.csv.

Usage:
  python scripts/harvest_vendor.py [--results 10] [--dry-run]

Runs the search strings under `vendor_queries` in literature/queries.yaml against the web sites of
column and instrument vendors, through the Tavily search service. New URLs are appended with status
`to_screen`. Existing rows are never changed.

Needs TAVILY_API_KEY in a .env file in the repository root. Only the search string and the list of
vendor domains are sent to the service. Each query costs one search credit.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

from common import ROOT, load_yaml

QUEUE = ROOT / "literature" / "vendor_queue.csv"
FIELDS = ["url", "vendor", "title", "query_id", "status", "screened_by", "decision_note", "snippet"]
DOMAINS = {
    "agilent.com": "Agilent", "waters.com": "Waters", "thermofisher.com": "Thermo Fisher",
    "tosohbioscience.com": "Tosoh", "polymerchar.com": "Polymer Char", "phenomenex.com": "Phenomenex",
    "shodex.com": "Shodex", "shodexhplc.com": "Shodex", "mn-net.com": "Macherey-Nagel",
    "pss-polymer.com": "PSS", "shimadzu.com": "Shimadzu", "wyatt.com": "Wyatt", "knauer.net": "Knauer",
    "sigmaaldrich.com": "Merck", "ymc.eu": "YMC", "ymc.co.jp": "YMC", "sedere.com": "Sedere",
}


def key() -> str:
    path = ROOT / ".env"
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            match = re.match(r"\s*TAVILY_API_KEY\s*=\s*(.+?)\s*$", line)
            if match:
                return match.group(1).strip("\"'")
    sys.exit("No TAVILY_API_KEY in the .env file of the repository root.")


def search(query: str, token: str, results: int) -> list:
    body = json.dumps({"query": query, "search_depth": "basic", "max_results": results,
                       "include_domains": list(DOMAINS)}).encode("utf-8")
    request = urllib.request.Request("https://api.tavily.com/search", data=body, method="POST", headers={
        "Content-Type": "application/json", "Authorization": f"Bearer {token}",
        "User-Agent": "polymer-hplc-methods-library-harvest/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            return json.load(response).get("results") or []
    except urllib.error.HTTPError as error:
        print(f"  HTTP {error.code}: {error.read().decode('utf-8', 'replace')[:200]}")
        return []


def vendor_of(url: str) -> str:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return next((name for domain, name in DOMAINS.items() if host == domain or host.endswith("." + domain)), host)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--results", type=int, default=10)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    token = key()
    known = set()
    if QUEUE.exists():
        with open(QUEUE, newline="", encoding="utf-8") as handle:
            known = {row["url"] for row in csv.DictReader(handle)}
    rows = []
    for entry in load_yaml(ROOT / "literature" / "queries.yaml")["vendor_queries"]:
        hits = search(entry["query"], token, args.results)
        added = 0
        for hit in hits:
            url = (hit.get("url") or "").split("#")[0]
            if not url or url in known:
                continue
            known.add(url)
            rows.append({"url": url, "vendor": vendor_of(url), "title": " ".join((hit.get("title") or "").split()),
                         "query_id": entry["id"], "status": "to_screen", "screened_by": "", "decision_note": "",
                         "snippet": " ".join((hit.get("content") or "").split())[:300]})
            added += 1
        print(f"{entry['id']}: {len(hits)} hits, {added} new", flush=True)
        time.sleep(1)
    if args.dry_run:
        print(f"Dry run: {len(rows)} new candidates, nothing written.")
        return
    new_file = not QUEUE.exists()
    with open(QUEUE, "a", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        if new_file:
            writer.writeheader()
        writer.writerows(rows)
    print(f"Appended {len(rows)} candidates to {QUEUE.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
