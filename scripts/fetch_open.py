"""Full-text station for open-access papers: fetch the open copy of screened-in papers into the
local reading cache.

Usage:
  python scripts/fetch_open.py [--limit N] [--retry-failed]

Reads literature/queue.csv and literature/open_access.csv (written by scripts/harvest_open.py) and
fetches every paper that is not excluded, has an open copy listed, and is not in the cache yet.
Two routes are tried in this order:

1. Europe PMC. If the paper has an open full text there, its XML is fetched and stored as text.
   For Springer Nature DOIs the publisher's open-access interface is tried next (needs
   SPRINGER_API_KEY in the .env file; the key is sent only to that service).
2. The address of the open copy that OpenAlex lists (a journal, a preprint server or a university
   repository). A PDF is stored as it is. A web page is searched for the PDF address it declares
   (`citation_pdf_url`), which is tried once.

Sites that refuse a plain request are recorded as refused and left alone. The script identifies
itself honestly and does not work around access checks. Elsevier papers are skipped on route 2,
because scripts/fetch_fulltext.py reads them through the publisher's own interface.

Output goes to literature/fulltext_cache/ with the same manifest.json as scripts/fetch_fulltext.py.
The cache is git-ignored. Open access does not always mean free to redistribute: the licence of
each paper is in literature/open_access.csv.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import html
import json
import re
import textwrap
import time
import urllib.error
import urllib.parse
import urllib.request

from fetch_fulltext import CACHE, ROOT, slug

AGENT = "polymer-hplc-methods-library-fulltext/0.1"
EPMC = "https://www.ebi.ac.uk/europepmc/webservices/rest"
LIMIT_BYTES = 60_000_000
OPEN_SERVICES = ("open", "europepmc", "springer-oa")
EPMC_FAILURES = 0


def get(url: str, accept: str, timeout: int = 90) -> tuple:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept": accept})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read(LIMIT_BYTES), response.headers.get("Content-Type", ""), response.geturl()


def xml_to_text(xml: str) -> str:
    """Plain text of a JATS article: tags dropped, block elements kept as line breaks."""
    xml = re.sub(r"<(ref-list|back)\b.*?</\1>", " ", xml, flags=re.S)
    xml = re.sub(r"</(p|title|sec|caption|tr|abstract|article-title|label|th|td|list-item)>", "\n", xml)
    text = html.unescape(re.sub(r"<[^>]+>", " ", xml))
    lines = []
    for line in text.splitlines():
        line = " ".join(line.split())
        if line:
            lines.extend(textwrap.wrap(line, 180, break_long_words=False, break_on_hyphens=False))
    return "\n".join(lines) + "\n"


def europe_pmc(doi: str) -> dict | None:
    url = f"{EPMC}/search?" + urllib.parse.urlencode(
        {"query": f'DOI:"{doi}"', "format": "json", "resultType": "lite", "pageSize": "1"})
    try:
        body, _, _ = get(url, "application/json", 60)
    except (urllib.error.URLError, TimeoutError):    # service down: fall through to the next route
        global EPMC_FAILURES
        EPMC_FAILURES += 1
        return None
    hits = json.loads(body).get("resultList", {}).get("result", [])
    if not hits or not hits[0].get("pmcid") or hits[0].get("inEPMC") != "Y":
        return None
    pmcid = hits[0]["pmcid"]
    try:
        body, _, _ = get(f"{EPMC}/{pmcid}/fullTextXML", "application/xml", 120)
    except urllib.error.HTTPError:
        return None
    text = xml_to_text(body.decode("utf-8", "replace"))
    if len(text) < 3000:
        return None
    name = slug(doi) + ".txt"
    (CACHE / name).write_text(text, encoding="utf-8")
    return {"status": "ok", "file": name, "characters": len(text), "service": "europepmc", "source": pmcid}


def springer(doi: str) -> dict | None:
    """Springer Nature's open-access interface: full text of its open-access articles as XML."""
    token = ""
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            match = re.match(r"\s*SPRINGER_(?:OA|API)_KEY\s*=\s*(.+?)\s*$", line)
            if match and match.group(1).strip("\"'"):
                token = match.group(1).strip("\"'")
    if not token:
        return None
    url = "https://api.springernature.com/openaccess/jats?" + urllib.parse.urlencode(
        {"q": f"doi:{doi}", "api_key": token})
    try:
        body, _, _ = get(url, "application/xml", 120)
    except urllib.error.HTTPError:
        return None
    xml = body.decode("utf-8", "replace")
    if "<body" not in xml:
        return None
    text = xml_to_text(xml[xml.index("<article"):] if "<article" in xml else xml)
    if len(text) < 3000:
        return None
    name = slug(doi) + ".txt"
    (CACHE / name).write_text(text, encoding="utf-8")
    return {"status": "ok", "file": name, "characters": len(text), "service": "springer-oa",
            "source": "api.springernature.com"}


def direct(doi: str, side: dict) -> dict:
    target = side["pdf_url"] or side["landing_url"]
    if not target:
        return {"status": "no address"}
    host = urllib.parse.urlparse(target).hostname or ""
    try:
        body, kind, final = get(target, "application/pdf,text/html;q=0.8")
        if body[:4] != b"%PDF" and "html" in kind:
            match = re.search(rb'<meta[^>]+name=["\']citation_pdf_url["\'][^>]+content=["\']([^"\']+)', body, re.I)
            if not match:
                return {"status": "page only", "detail": host}
            time.sleep(1)
            body, kind, final = get(urllib.parse.urljoin(final, html.unescape(match.group(1).decode())),
                                    "application/pdf")
        if body[:4] != b"%PDF":
            return {"status": "not a PDF", "detail": f"{host}, {kind.split(';')[0]}"}
    except urllib.error.HTTPError as error:
        return {"status": "refused" if error.code in (401, 403, 429) else f"HTTP {error.code}", "detail": host}
    name = slug(doi) + ".pdf"
    (CACHE / name).write_bytes(body)
    return {"status": "ok", "file": name, "bytes": len(body), "source": urllib.parse.urlparse(final).hostname}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--limit", type=int, default=0, help="stop after N fetch attempts")
    parser.add_argument("--retry-failed", action="store_true", help="try again the papers that failed before")
    args = parser.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    manifest_path = CACHE / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    with open(ROOT / "literature" / "open_access.csv", newline="", encoding="utf-8") as handle:
        side = {row["doi"]: row for row in csv.DictReader(handle)}
    with open(ROOT / "literature" / "queue.csv", newline="", encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle) if row["status"] != "exclude" and row["doi"] in side]
    attempts = 0
    for row in rows:
        doi = row["doi"]
        known = manifest.get(doi)
        if known and (known["status"] == "ok" or (known.get("service") in OPEN_SERVICES
                                                   and not args.retry_failed)):
            continue
        if known and known.get("service") == "wiley":
            continue                              # the publisher interface already answered for this paper
        try:
            result = europe_pmc(doi)
            if result is None and doi.startswith(("10.1007/", "10.1038/", "10.1186/", "10.1140/")):
                result = springer(doi)
            if result is None:
                host = urllib.parse.urlparse(side[doi]["pdf_url"] or side[doi]["landing_url"]).hostname or ""
                if doi.startswith("10.1016/") and (known or {}).get("status") == "ok":
                    continue
                if doi.startswith("10.1016/") and host.endswith(("sciencedirect.com", "elsevier.com", "doi.org")):
                    continue                      # publisher's own copy: left to scripts/fetch_fulltext.py
                result = direct(doi, side[doi])
        except Exception as error:  # noqa: BLE001 - one bad paper must not stop the run
            result = {"status": "error", "detail": f"{type(error).__name__}: {str(error)[:120]}"}
        result.setdefault("service", "open")
        result.update(fetched_on=datetime.date.today().isoformat(), year=row["year"], title=row["title"][:120],
                      licence=side[doi]["licence"], oa_status=side[doi]["oa_status"])
        manifest[doi] = result
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        size = result.get("characters") or result.get("bytes") or ""
        print(f"{result['service']:<9} {result['status']:<12} {size!s:>9}  {result.get('source') or result.get('detail') or '':<28.28} {doi}",
              flush=True)
        attempts += 1
        if args.limit and attempts >= args.limit:
            break
        time.sleep(1.5)
    counts: dict = {}
    for entry in manifest.values():
        if entry.get("service") in OPEN_SERVICES:
            counts[(entry["service"], entry["status"])] = counts.get((entry["service"], entry["status"]), 0) + 1
    if EPMC_FAILURES:
        print(f"\nEurope PMC did not answer for {EPMC_FAILURES} papers. Run again with --retry-failed later.")
    print("\nOpen-access fetches in the cache:")
    for (service, status), count in sorted(counts.items()):
        print(f"  {service:<9} {status:<12} {count}")


if __name__ == "__main__":
    main()
