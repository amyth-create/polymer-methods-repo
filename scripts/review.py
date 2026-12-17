"""Review station: sign a behaviour record or method as reviewed, reopen it, or list review states.

Usage:
  python scripts/review.py status
  python scripts/review.py sign <id> --reviewer "Name" [--date YYYY-MM-DD]
  python scripts/review.py reopen <id>

<id> is a behaviour record id (int-...) or a method id (MTH-NNNN).

`sign` is for the second person who has compared every value with the cited source, or with the
raw data of the foundry run. It refuses when the reviewer is the extractor, and it stores a
fingerprint of the content that was reviewed. If the record is edited later, the fingerprint no
longer matches and the validator reports the review as stale. `reopen` sets a record back to
draft and clears the signature.

The signature is an attestation kept in this repository. It is not an authenticated identity.
"""
from __future__ import annotations

import argparse
import datetime
import re
import sys

import yaml

from common import REVIEW_FIELDS, ROOT, load_repo, person, review_hash


def find(repo, target: str):
    """Return (path, record, is_method) for a record or method id."""
    for path, doc in repo.methods:
        if isinstance(doc, dict) and doc.get("id") == target:
            return path, doc, True
    for path, doc in repo.interactions:
        for record in (doc or {}).get("records") or []:
            if record.get("id") == target:
                return path, record, False
    sys.exit(f"No behaviour record or method with id '{target}'.")


def indent_of(line: str) -> int:
    return len(line) - len(line.lstrip(" "))


def span(lines: list, target: str, is_method: bool):
    """Line range of the record and the indent of its keys."""
    if is_method:
        return 0, len(lines), 0
    for start, line in enumerate(lines):
        match = re.match(r"^(\s*)- id:\s*%s\s*$" % re.escape(target), line)
        if match:
            item_indent = len(match.group(1))
            end = next((j for j in range(start + 1, len(lines))
                        if re.match(r"^ {%d}- " % item_indent, lines[j])), len(lines))
            return start, end, item_indent + 2
    sys.exit(f"Could not find '- id: {target}' as a line of its own in the file.")


def replace_entry(lines: list, start: int, end: int, key_indent: int, key: str, new_lines: list) -> int:
    """Replace one key of the record, whether written on one line or as an indented block."""
    pattern = re.compile(r"^ {%d}%s:" % (key_indent, re.escape(key)))
    index = next((i for i in range(start, end) if pattern.match(lines[i])), None)
    if index is None:
        sys.exit(f"The record has no '{key}' entry to update.")
    stop = index + 1
    while stop < end and (not lines[stop].strip() or indent_of(lines[stop]) > key_indent):
        stop += 1
    while not lines[stop - 1].strip():
        stop -= 1
    lines[index:stop] = new_lines
    return len(new_lines) - (stop - index)


def write(repo, target: str, status: str, review: dict) -> str:
    path, record, is_method = find(repo, target)
    references = repo.by_id("references")
    before = review_hash(record, references)
    provenance = {key: value for key, value in record["provenance"].items() if key not in REVIEW_FIELDS}
    unverified = provenance.pop("unverified_fields", None)
    provenance.update(review)
    if unverified is not None:
        provenance["unverified_fields"] = unverified

    original = path.read_text(encoding="utf-8")
    lines = original.split("\n")
    start, end, key_indent = span(lines, target, is_method)
    pad = " " * key_indent
    block = yaml.safe_dump(provenance, sort_keys=False, allow_unicode=True, default_flow_style=False, width=1000)
    end += replace_entry(lines, start, end, key_indent, "provenance",
                         [f"{pad}provenance:"] + [f"{pad}  {line}" for line in block.rstrip("\n").split("\n")])
    replace_entry(lines, start, end, key_indent, "curation_status", [f"{pad}curation_status: {status}"])
    path.write_text("\n".join(lines), encoding="utf-8")

    # The edit must change the status and the signature and nothing else. Otherwise undo it.
    try:
        _, after, _ = find(load_repo(), target)
        intact = review_hash(after, references) == before and after["curation_status"] == status \
            and all(after["provenance"].get(name) == review[name] for name in REVIEW_FIELDS)
    except BaseException:
        intact = False
    if not intact:
        path.write_text(original, encoding="utf-8")
        sys.exit(f"Could not update {path.relative_to(ROOT)} safely. The file is unchanged. Edit it by hand "
                 f"and set provenance.review_hash to {before}.")
    return before


def sign(args) -> None:
    repo = load_repo()
    _, record, _ = find(repo, args.id)
    provenance = record.get("provenance") or {}
    if not provenance.get("extractor"):
        sys.exit("The record does not name its extractor in provenance.extractor. Add it first.")
    if person(args.reviewer) == person(provenance["extractor"]):
        sys.exit(f"Refused: '{args.reviewer}' is the extractor of this record. A second person must review it.")
    if provenance.get("unverified_fields"):
        sys.exit("Refused: the record still lists unverified_fields. Confirm or correct them first.")
    status = "replicated" if record["curation_status"] == "replicated" else "reviewed"
    fingerprint = write(repo, args.id, status,
                        {"reviewed_by": args.reviewer, "reviewed_on": args.date,
                         "review_hash": review_hash(record, repo.by_id("references"))})
    print(f"{args.id}: {status}, signed by {args.reviewer} on {args.date}, fingerprint {fingerprint}.")
    print("Run python scripts/validate.py before you commit.")


def reopen(args) -> None:
    write(load_repo(), args.id, "draft", {name: None for name in REVIEW_FIELDS})
    print(f"{args.id}: back to draft, signature cleared.")


def status(_args) -> None:
    repo = load_repo()
    references = repo.by_id("references")
    items = [record for _, doc in repo.interactions for record in (doc or {}).get("records") or []]
    items += [doc for _, doc in repo.methods]
    counts: dict = {}
    for item in items:
        provenance = item.get("provenance") or {}
        if not provenance.get("review_hash"):
            state = "not reviewed"
        elif provenance["review_hash"] == review_hash(item, references):
            state = "review current"
        else:
            state = "REVIEW STALE"
        counts[state] = counts.get(state, 0) + 1
        print(f"{item['id']:<44} {item['curation_status']:<11} {state:<15} "
              f"extractor: {str(provenance.get('extractor') or '-').split(',')[0]:<14} "
              f"reviewer: {provenance.get('reviewed_by') or '-'}")
    print("\n" + ", ".join(f"{count} {state}" for state, count in sorted(counts.items())))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="list every record and method with its review state").set_defaults(run=status)
    signer = commands.add_parser("sign", help="mark a record or method as reviewed")
    signer.add_argument("id")
    signer.add_argument("--reviewer", required=True, help="name of the person who checked it against the source")
    signer.add_argument("--date", default=datetime.date.today().isoformat())
    signer.set_defaults(run=sign)
    opener = commands.add_parser("reopen", help="set a record or method back to draft")
    opener.add_argument("id")
    opener.set_defaults(run=reopen)
    args = parser.parse_args()
    if getattr(args, "date", None) and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", args.date):
        sys.exit("--date must be YYYY-MM-DD.")
    args.run(args)


if __name__ == "__main__":
    main()
