"""Fill in the identity of the solvents in data/solvents.yaml from PubChem.

Usage:
  python scripts/enrich_solvents.py [--dry-run]

For every solvent that has no `pubchem_cid` yet, the script looks the solvent up in PubChem by its
name and writes the compound id, formula, molar mass, SMILES, InChIKey and the computed XLogP3
value. A missing CAS number is filled with the number PubChem lists most often for the compound;
an existing CAS number is compared with that number and a difference is reported, not overwritten.
Every solvent it touches gets a citation of the `pubchem2026` reference with the compound id and
the date. Mixtures and solvents whose isomer is not stated are skipped (see SKIP).

Only solvent names are sent to PubChem. The edit is made line by line, so the file keeps its layout.
"""
from __future__ import annotations

import datetime
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter

from common import DATA, load_repo

AGENT = "polymer-hplc-methods-library/0.1"
REST = "https://pubchem.ncbi.nlm.nih.gov/rest"
SKIP = {"light-petroleum": "a petroleum fraction, not one compound",
        "dichloroethane": "the isomer is not stated in the source"}
LOOKUP = {"decalin": "decalin", "ethylene-glycol-monobutyl-ether": "2-butoxyethanol",
          "hexafluoroisopropanol": "1,1,1,3,3,3-hexafluoro-2-propanol"}
CAS = re.compile(r"^[0-9]{2,7}-[0-9]{2}-[0-9]$")


def get(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def identity(name: str) -> dict | None:
    url = (f"{REST}/pug/compound/name/{urllib.parse.quote(name)}"
           "/property/MolecularFormula,MolecularWeight,SMILES,InChIKey,XLogP/JSON")
    try:
        return get(url)["PropertyTable"]["Properties"][0]
    except (urllib.error.HTTPError, KeyError, IndexError):
        return None


def cas_number(cid: int) -> str | None:
    """The CAS number PubChem's depositors give most often for this compound."""
    try:
        data = get(f"{REST}/pug_view/data/compound/{cid}/JSON?heading=CAS")
    except urllib.error.HTTPError:
        return None
    values: list = []

    def walk(node) -> None:
        if isinstance(node, dict):
            for item in node.get("Information") or []:
                for entry in (item.get("Value") or {}).get("StringWithMarkup") or []:
                    if CAS.match(entry.get("String", "")):
                        values.append(entry["String"])
            for child in node.values():
                walk(child)
        elif isinstance(node, list):
            for child in node:
                walk(child)

    walk(data)
    return Counter(values).most_common(1)[0][0] if values else None


def main() -> None:
    dry = "--dry-run" in sys.argv
    today = datetime.date.today().isoformat()
    path = DATA / "solvents.yaml"
    text = path.read_text(encoding="utf-8")
    done = skipped = 0
    for sid, solvent in load_repo().solvents.items():
        if solvent.get("pubchem_cid"):
            continue
        if sid in SKIP:
            print(f"skipped {sid}: {SKIP[sid]}")
            skipped += 1
            continue
        name = LOOKUP.get(sid) or re.sub(r"\s*\(.*\)\s*$", "", solvent["name"])
        found = identity(name)
        time.sleep(0.3)
        if not found:
            print(f"NOT FOUND in PubChem: {sid} (looked up as {name})")
            skipped += 1
            continue
        cid = found["CID"]
        listed = cas_number(cid)
        time.sleep(0.3)
        cas = solvent.get("cas")
        if cas and listed and cas != listed:
            print(f"CAS differs for {sid}: file has {cas}, PubChem lists {listed} most often. File left as it is.")
        block = re.search(rf"^  - id: {re.escape(sid)}\n(?:    .*\n|      .*\n)*", text, flags=re.M)
        if not block:
            print(f"no block found for {sid}")
            continue
        body = block.group(0)
        new_cas = cas or listed
        lines = [f"    cas: {new_cas if new_cas else 'null'}", f"    pubchem_cid: {cid}",
                 f"    formula: {found['MolecularFormula']}", f"    molar_mass_g_mol: {float(found['MolecularWeight']):g}",
                 f"    smiles: \"{found['SMILES']}\"", f"    inchikey: {found['InChIKey']}",
                 f"    xlogp: {found['XLogP'] if found.get('XLogP') is not None else 'null'}"]
        new_body, count = re.subn(r"^    cas:.*$", "\n".join(lines), body, count=1, flags=re.M)
        fields = "CAS number, " if (new_cas and not cas) else ""
        citation = (f"    references:\n      - key: pubchem2026\n"
                    f"        locator: \"Compound CID {cid}, read on {today}: {fields}formula, molar mass, SMILES, "
                    f"InChIKey and computed XLogP3.\"")
        new_body, cited = re.subn(r"^    references: \[\]\s*$", citation, new_body, count=1, flags=re.M)
        if count != 1 or cited != 1:
            print(f"could not edit {sid} (cas line {count}, references line {cited})")
            continue
        text = text.replace(body, new_body, 1)
        done += 1
        print(f"{sid:36s} CID {cid:<8} {found['MolecularFormula']:12s} CAS {new_cas}{'' if cas else ' (new)'}")
    if not dry:
        path.write_text(text, encoding="utf-8", newline="\n")
    print(f"{done} solvents filled in, {skipped} skipped" + (" (dry run, nothing written)" if dry else ""))


if __name__ == "__main__":
    main()
