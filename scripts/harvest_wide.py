"""Wider harvest, restricted to publishers whose full text the project can retrieve.

Usage:
  python scripts/harvest_wide.py references [--dry-run]
  python scripts/harvest_wide.py queries [--rows 200] [--dry-run]

`references` follows the reference lists of every paper registered under data/references (read from
Crossref) and collects the cited papers. `queries` runs the search strings under `wide_queries` in
literature/queries.yaml. Both keep only papers whose DOI starts with one of the prefixes below
(Elsevier and Wiley), whose title looks like polymer liquid chromatography, and that are not yet
in literature/queue.csv. New rows get status `to_screen`. Existing rows are never changed.

`--prefixes` replaces the two default prefixes, for example `--prefixes 10.1021,10.1007,10.1080`
for ACS, Springer and Taylor & Francis. `--prefixes other` uses the list OTHER_PREFIXES below:
the publishers of polymer and separation journals other than Elsevier and Wiley. Their full text
can be read only where an open copy exists (scripts/fetch_open.py), so most of these candidates
are screened on title and abstract.

Only DOIs and search strings are sent to Crossref.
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

from common import ROOT, load_repo, load_yaml

QUEUE = ROOT / "literature" / "queue.csv"
QUERIES = ROOT / "literature" / "queries.yaml"
FIELDS = ["doi", "year", "title", "journal", "type", "query_id", "status", "screened_by", "decision_note", "oa_url"]
API = "https://api.crossref.org/works"
AGENT = "polymer-hplc-methods-library-harvest/0.1"
PREFIXES = ("10.1016", "10.1002")   # Elsevier, Wiley: the publishers scripts/fetch_fulltext.py can read
# Publishers of polymer and separation journals other than Elsevier and Wiley.
OTHER_PREFIXES = {
    "10.1021": "American Chemical Society", "10.1007": "Springer", "10.1038": "Nature Portfolio",
    "10.1080": "Taylor & Francis", "10.1081": "Marcel Dekker (now Taylor & Francis)",
    "10.1039": "Royal Society of Chemistry", "10.1515": "De Gruyter", "10.1351": "IUPAC",
    "10.3390": "MDPI", "10.1093": "Oxford University Press", "10.1177": "SAGE",
    "10.1295": "Society of Polymer Science, Japan", "10.2116": "Japan Society for Analytical Chemistry",
    "10.1134": "Pleiades", "10.1246": "Chemical Society of Japan", "10.1155": "Hindawi",
    "10.1255": "IM Publications", "10.1071": "CSIRO", "10.1055": "Thieme", "10.56530": "LCGC",
}
PAUSE_SECONDS = 1.5

METHOD = re.compile(r"chromatograph|hplc|\buhplc\b|\blc\b|\blccc\b|\bgpec\b|\btgic\b|elution|eluent|"
                    r"critical conditions|critical point of adsorption|interaction chromatograph", re.I)
POLYMER = re.compile(r"poly|oligomer|macromolec|resin|rubber|elastomer|ethoxylat|nylon|latex|telechelic|"
                     r"prepolymer|surfactant", re.I)
NOISE = re.compile(r"protein|peptide|antibod|dna\b|rna\b|nucleotide|polyphenol|polysaccharid|polycyclic|"
                   r"polychlorinat|polybrominat|polyamine|polyunsaturat|plasma|serum|urine|pharmac|"
                   r"molecularly imprinted|monolith.*(protein|peptide)|capillary electro|gas chromatograph|"
                   r"pyrolysis|supercritical fluid|additive|migration|food|drug|polypeptide|polyketide|"
                   r"polyoxometal|glycan|lignin|heparin|enantio|chiral", re.I)


def get(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                return json.load(response)["message"]
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return {}
            if error.code != 429 or attempt == 3:
                raise
            time.sleep(15 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5)
    return {}


def relevant(title: str) -> bool:
    return bool(METHOD.search(title) and POLYMER.search(title) and not NOISE.search(title))


def row_from(item: dict, query_id: str) -> dict:
    return {"doi": (item.get("DOI") or "").lower(),
            "year": ((item.get("issued") or {}).get("date-parts") or [[None]])[0][0] or "",
            "title": " ".join(re.sub(r"<[^>]+>", "", (item.get("title") or [""])[0]).split()),
            "journal": (item.get("container-title") or [""])[0], "type": item.get("type", ""),
            "query_id": query_id, "status": "to_screen", "screened_by": "", "decision_note": "", "oa_url": ""}


def known_dois() -> set:
    with open(QUEUE, newline="", encoding="utf-8") as handle:
        return {row["doi"].lower() for row in csv.DictReader(handle)}


def append(rows: list, dry_run: bool) -> None:
    if dry_run:
        print(f"Dry run: {len(rows)} new candidates, nothing written.")
        return
    with open(QUEUE, "a", newline="", encoding="utf-8") as handle:
        csv.DictWriter(handle, fieldnames=FIELDS).writerows(rows)
    print(f"Appended {len(rows)} candidates to {QUEUE.relative_to(ROOT)}")


def prefixes(args) -> tuple:
    if not args.prefixes:
        return PREFIXES
    return tuple(OTHER_PREFIXES) if args.prefixes == "other" else tuple(args.prefixes.split(","))


def references(args) -> None:
    wanted = prefixes(args)
    known = known_dois()
    cited: dict = {}
    sources = [(key, ref["doi"]) for key, ref in load_repo().by_id("references").items() if ref.get("doi")]
    for number, (key, doi) in enumerate(sources, start=1):
        message = get(f"{API}/{urllib.parse.quote(doi)}")
        found = 0
        for reference in message.get("reference") or []:
            target = (reference.get("DOI") or "").lower()
            if target.startswith(wanted) and target not in known:
                cited.setdefault(target, set()).add(key)
                found += 1
        print(f"[{number}/{len(sources)}] {key}: {len(message.get('reference') or [])} references, {found} candidates",
              flush=True)
        time.sleep(0.6)
    print(f"{len(cited)} distinct papers with the wanted prefixes cited that are not in the queue. Reading their titles.")
    targets = sorted(cited, key=lambda d: (-len(cited[d]), d))
    rows, rejected = [], 0
    for start in range(0, len(targets), 40):
        batch = targets[start:start + 40]
        url = f"{API}?" + urllib.parse.urlencode({
            "filter": ",".join("doi:" + d for d in batch), "rows": "40",
            "select": "DOI,title,container-title,issued,type"})
        items = get(url).get("items") or []
        for item in items:
            row = row_from(item, "")
            if not row["doi"] or row["type"] == "component":
                continue
            if relevant(row["title"]):
                row["query_id"] = f"cited-by-{len(cited.get(row['doi'], []))}"
                rows.append(row)
            else:
                rejected += 1
        time.sleep(PAUSE_SECONDS)
    rows.sort(key=lambda r: (-int(r["query_id"].rsplit("-", 1)[1]), r["year"] or 0))
    print(f"{len(rows)} pass the title filter, {rejected} do not.")
    append(rows, args.dry_run)


def queries(args) -> None:
    known = known_dois()
    rows, rejected = [], 0
    for entry in load_yaml(QUERIES)["wide_queries"]:
        for prefix in prefixes(args):
            url = f"{API}?" + urllib.parse.urlencode({
                "query.bibliographic": entry["query"], "rows": str(args.rows),
                "filter": f"prefix:{prefix},type:journal-article",
                "select": "DOI,title,container-title,issued,type"})
            items = get(url).get("items") or []
            added = 0
            for item in items:
                row = row_from(item, f"wide-{entry['id']}")
                if not row["doi"] or row["doi"] in known:
                    continue
                if not relevant(row["title"]):
                    rejected += 1
                    continue
                known.add(row["doi"])
                rows.append(row)
                added += 1
            print(f"{entry['id']} [{prefix}]: {len(items)} hits, {added} new after the title filter", flush=True)
            time.sleep(PAUSE_SECONDS)
    print(f"{len(rows)} new candidates, {rejected} hits rejected by the title filter.")
    append(rows, args.dry_run)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    refs = commands.add_parser("references", help="follow the reference lists of registered papers")
    refs.add_argument("--dry-run", action="store_true")
    refs.add_argument("--prefixes", help="comma-separated DOI prefixes, or 'other' (default: Elsevier and Wiley)")
    refs.set_defaults(run=references)
    search = commands.add_parser("queries", help="run the wide_queries of literature/queries.yaml")
    search.add_argument("--rows", type=int, default=200)
    search.add_argument("--dry-run", action="store_true")
    search.add_argument("--prefixes", help="comma-separated DOI prefixes, or 'other' (default: Elsevier and Wiley)")
    search.set_defaults(run=queries)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
