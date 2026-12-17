"""Full-text station of the literature line: fetch the screened-in papers through publisher
text-mining interfaces into a local reading cache.

Usage:
  python scripts/fetch_fulltext.py [--limit N] [--only elsevier|wiley] [--retry-failed]

Reads literature/queue.csv and fetches every paper that is not excluded and has an Elsevier
(10.1016) or Wiley (10.1002, 10.1111) DOI. Papers already in the cache are skipped.

Needs a .env file in the repository root with ELSEVIER_API_KEY and WILEY_TDM_TOKEN (optional
ELSEVIER_INSTTOKEN). Subscribed content is returned only when the machine is on the network of
the subscribing institute. Keys are sent only to their own service and are never printed.

Output goes to literature/fulltext_cache/, which is git-ignored. The files are publishers' text:
read them to extract facts, never commit, share or publish them. manifest.json in the same folder
records what was fetched and what failed.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "literature" / "fulltext_cache"
AGENT = "polymer-hplc-methods-library-fulltext/0.1"
WILEY_PAUSE_S = 11     # Wiley allows 60 requests per 10 minutes
ELSEVIER_PAUSE_S = 1


def load_env() -> dict:
    path = ROOT / ".env"
    if not path.exists():
        sys.exit("No .env file in the repository root. See the docstring of this script.")
    values = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        match = re.match(r"\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$", line)
        if match and match.group(2):
            values[match.group(1)] = match.group(2).strip("\"'")
    return values


def slug(doi: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", doi.lower()).strip("_")


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch_elsevier(doi: str, env: dict) -> dict:
    headers = {"User-Agent": AGENT, "Accept": "application/json", "X-ELS-APIKey": env["ELSEVIER_API_KEY"]}
    if env.get("ELSEVIER_INSTTOKEN"):
        headers["X-ELS-Insttoken"] = env["ELSEVIER_INSTTOKEN"]
    url = f"https://api.elsevier.com/content/article/doi/{urllib.parse.quote(doi, safe='/')}?view=FULL"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=120) as response:
            data = json.loads(response.read()).get("full-text-retrieval-response", {})
    except urllib.error.HTTPError as error:
        return {"status": f"HTTP {error.code}", "detail": error.read().decode("utf-8", "replace")[:160]}
    text = data.get("originalText")
    text = text if isinstance(text, str) else ""
    if len(text) < 3000:
        return {"status": "no full text", "detail": f"only {len(text)} characters returned"}
    name = slug(doi) + ".txt"
    (CACHE / name).write_text(text, encoding="utf-8")
    return {"status": "ok", "file": name, "characters": len(text),
            "open_access": (data.get("coredata") or {}).get("openaccess")}


def fetch_wiley(doi: str, env: dict) -> dict:
    url = "https://api.wiley.com/onlinelibrary/tdm/v1/articles/" + urllib.parse.quote(doi, safe="")
    opener = urllib.request.build_opener(NoRedirect)
    for _ in range(6):
        host = urllib.parse.urlparse(url).hostname or ""
        headers = {"User-Agent": AGENT}
        if host == "wiley.com" or host.endswith(".wiley.com"):
            headers["Wiley-TDM-Client-Token"] = env["WILEY_TDM_TOKEN"]
        try:
            with opener.open(urllib.request.Request(url, headers=headers), timeout=180) as response:
                body = response.read()
        except urllib.error.HTTPError as error:
            if error.code in (301, 302, 303, 307, 308) and error.headers.get("Location"):
                url = urllib.parse.urljoin(url, error.headers["Location"])
                continue
            return {"status": f"HTTP {error.code}", "detail": error.read().decode("utf-8", "replace")[:160]}
        if body[:4] != b"%PDF":
            return {"status": "not a PDF", "detail": f"{len(body)} bytes"}
        name = slug(doi) + ".pdf"
        (CACHE / name).write_bytes(body)
        return {"status": "ok", "file": name, "bytes": len(body)}
    return {"status": "too many redirects"}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--limit", type=int, default=0, help="stop after N fetch attempts")
    parser.add_argument("--only", choices=["elsevier", "wiley"])
    parser.add_argument("--retry-failed", action="store_true", help="try again the papers that failed before")
    args = parser.parse_args()
    env = load_env()
    CACHE.mkdir(parents=True, exist_ok=True)
    manifest_path = CACHE / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}

    with open(ROOT / "literature" / "queue.csv", newline="", encoding="utf-8") as handle:
        rows = [row for row in csv.DictReader(handle) if row["status"] != "exclude"]
    attempts = 0
    for row in rows:
        doi = row["doi"]
        service = "elsevier" if doi.startswith("10.1016/") else "wiley" if doi.startswith(("10.1002/", "10.1111/")) else None
        if service is None or (args.only and service != args.only):
            continue
        known = manifest.get(doi)
        if known and (known["status"] == "ok" or not args.retry_failed):
            continue
        needed = "ELSEVIER_API_KEY" if service == "elsevier" else "WILEY_TDM_TOKEN"
        if needed not in env:
            sys.exit(f"The .env file has no {needed}.")
        try:
            result = (fetch_elsevier if service == "elsevier" else fetch_wiley)(doi, env)
        except Exception as error:  # noqa: BLE001 - one bad paper must not stop the run
            result = {"status": "error", "detail": f"{type(error).__name__}: {str(error)[:140]}"}
        result.update(service=service, fetched_on=datetime.date.today().isoformat(), year=row["year"],
                      title=row["title"][:120])
        manifest[doi] = result
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
        size = result.get("characters") or result.get("bytes") or ""
        print(f"{service:<8} {result['status']:<14} {size!s:>8}  {doi}", flush=True)
        attempts += 1
        if args.limit and attempts >= args.limit:
            break
        time.sleep(WILEY_PAUSE_S if service == "wiley" else ELSEVIER_PAUSE_S)

    counts: dict = {}
    for entry in manifest.values():
        key = (entry["service"], entry["status"])
        counts[key] = counts.get(key, 0) + 1
    print("\nCache now holds:")
    for (service, status), count in sorted(counts.items()):
        print(f"  {service:<8} {status:<16} {count}")


if __name__ == "__main__":
    main()
