"""Staging station of the literature line: check staged extraction drafts and merge them into data/.

Usage:
  python scripts/staging.py check [<stem> ...]
  python scripts/staging.py merge <stem> [<stem> ...] [--extractor "Name, comment"] [--date YYYY-MM-DD]

A staged draft is literature/staging/<stem>.yaml, written from the cached full text
literature/fulltext_cache/<stem>.txt following literature/staging_brief.md.

`check` verifies every quote of every staged record and method against the cached text, and
checks ids, vocabulary terms and composition sums. `merge` refuses a draft that fails the check.
It registers the paper as a reference, creates the new polymers, solvents and stationary phases
the draft declares, appends the behaviour records and writes the methods with the next free ids,
updates the paper's row in literature/queue.csv and moves the draft to literature/staging/merged/.
Everything is entered as `draft`. Run scripts/validate.py afterwards.

A paper that is already registered as a reference is not merged automatically, because its
existing records have to be reconciled by hand.
"""
from __future__ import annotations

import argparse
import csv
import datetime
import json
import re
import subprocess
import sys
import textwrap
import unicodedata

import yaml

from common import DATA, ROOT, load_repo, load_yaml

STAGING = ROOT / "literature" / "staging"
CACHE = ROOT / "literature" / "fulltext_cache"
RECORD_KEYS = {"polymer", "stationary_phase", "column", "mobile_phase", "temperature_C", "regime",
               "molar_mass_range_kg_mol", "recovery_percent", "observation", "locator", "quotes"}
METHOD_KEYS = {"title", "summary", "analytes", "goals", "mode", "dimensions", "modulation", "sample", "detection",
               "results", "pitfalls", "locator", "quotes", "unverified_fields"}


def squeeze(text: str) -> str:
    """Comparable form of a passage: no spacing, no hyphens or dashes, no case, ligatures expanded."""
    text = unicodedata.normalize("NFKC", text).casefold()
    return re.sub(r"[\s\-­‐-―−]+", "", text)


def manifest() -> dict:
    return json.loads((CACHE / "manifest.json").read_text(encoding="utf-8"))


def load_draft(stem: str) -> dict:
    path = STAGING / f"{stem}.yaml"
    if not path.exists():
        sys.exit(f"No staged draft {path.relative_to(ROOT)}")
    return load_yaml(path)


def check_draft(stem: str, repo, declared: dict) -> list:
    """Return a list of problems. An empty list means the draft can be merged."""
    problems = []
    try:
        draft = load_draft(stem)
    except yaml.YAMLError as error:
        return [f"not valid YAML: {str(error)[:200]}"]
    text_path = CACHE / f"{stem}.txt"
    if not text_path.exists():
        return [f"no cached text {text_path.name}"]
    source = squeeze(text_path.read_text(encoding="utf-8"))
    vocab = repo.vocab
    polymers = {path.stem for path, _ in repo.polymers} | set(declared["polymers"])
    solvents = set(repo.solvents) | set(declared["solvents"])
    phases = set(repo.phases) | set(declared["phases"])

    for new in draft.get("new_polymers") or []:
        if new.get("class") not in vocab["polymer_class"]:
            problems.append(f"new polymer {new.get('id')}: unknown class '{new.get('class')}'")
        if new.get("architecture") not in vocab["architecture"]:
            problems.append(f"new polymer {new.get('id')}: unknown architecture '{new.get('architecture')}'")
    for new in draft.get("new_stationary_phases") or []:
        if new.get("type") not in vocab["stationary_phase_type"]:
            problems.append(f"new stationary phase {new.get('id')}: unknown type '{new.get('type')}'")

    def quotes(item, where):
        listed = item.get("quotes") or []
        if len(listed) < 2:
            problems.append(f"{where}: fewer than two quotes")
        for quote in listed:
            if len(str(quote).split()) > 30:
                problems.append(f"{where}: quote longer than 30 words")
            if squeeze(str(quote)) not in source:
                problems.append(f"{where}: quote not found in the cached text: {str(quote)[:90]!r}")
        if not item.get("locator"):
            problems.append(f"{where}: no locator")

    def percent_sum(values, where):
        if values and all(v is not None for v in values) and abs(sum(values) - 100) > 0.5:
            problems.append(f"{where}: composition sums to {sum(values):g}")

    for index, record in enumerate(draft.get("records") or [], start=1):
        where = f"record {index}"
        extra = set(record) - RECORD_KEYS - {"percent_is_approximate"}
        if extra:
            problems.append(f"{where}: unexpected keys {sorted(extra)}")
        if record.get("polymer") not in polymers:
            problems.append(f"{where}: unknown polymer '{record.get('polymer')}'")
        if record.get("stationary_phase") not in phases:
            problems.append(f"{where}: unknown stationary phase '{record.get('stationary_phase')}'")
        if record.get("regime") not in vocab["regime"]:
            problems.append(f"{where}: unknown regime '{record.get('regime')}'")
        mobile = record.get("mobile_phase") or {}
        if mobile.get("basis") not in (None, *vocab["composition_basis"]):
            problems.append(f"{where}: unknown basis '{mobile.get('basis')}'")
        components = mobile.get("components") or []
        if not components:
            problems.append(f"{where}: no mobile phase components")
        for component in components:
            if component.get("solvent") not in solvents:
                problems.append(f"{where}: unknown solvent '{component.get('solvent')}'")
        percent_sum([c.get("percent") for c in components], where)
        quotes(record, where)

    for index, method in enumerate(draft.get("methods") or [], start=1):
        where = f"method {index}"
        extra = set(method) - METHOD_KEYS
        if extra:
            problems.append(f"{where}: unexpected keys {sorted(extra)}")
        for analyte in method.get("analytes") or []:
            if analyte.get("polymer") not in polymers:
                problems.append(f"{where}: unknown polymer '{analyte.get('polymer')}'")
        for goal in method.get("goals") or []:
            if goal not in vocab["goal"]:
                problems.append(f"{where}: unknown goal '{goal}'")
        if method.get("mode") not in vocab["mode"]:
            problems.append(f"{where}: unknown mode '{method.get('mode')}'")
        for detector in method.get("detection") or []:
            if detector.get("type") not in vocab["detector"]:
                problems.append(f"{where}: unknown detector '{detector.get('type')}'")
        for number, dimension in enumerate(method.get("dimensions") or [], start=1):
            here = f"{where} dimension {number}"
            for column in dimension.get("columns") or []:
                if column.get("stationary_phase") not in phases:
                    problems.append(f"{here}: unknown stationary phase '{column.get('stationary_phase')}'")
            mobile = dimension.get("mobile_phase") or {}
            labels = [c.get("label") for c in mobile.get("components") or []]
            for component in mobile.get("components") or []:
                if component.get("solvent") not in solvents:
                    problems.append(f"{here}: unknown solvent '{component.get('solvent')}'")
            for step in mobile.get("gradient") or []:
                if not isinstance(step, dict) or not isinstance(step.get("percent"), dict) \
                        or not isinstance(step.get("time_min"), (int, float)):
                    problems.append(f"{here}: each gradient step must be {{time_min: number, percent: {{A: .., B: ..}}}}")
                    continue
                if set(step.get("percent") or {}) - set(labels):
                    problems.append(f"{here}: gradient uses undefined labels")
                percent_sum(list((step.get("percent") or {}).values()), f"{here} t={step.get('time_min')}")
            if mobile.get("isocratic"):
                percent_sum(list(mobile["isocratic"].values()), here)
            if mobile.get("elution") not in vocab["elution"]:
                problems.append(f"{here}: unknown elution '{mobile.get('elution')}'")
            if mobile.get("elution") != "solvent_gradient" and len(labels) > 1 and not mobile.get("isocratic"):
                problems.append(f"{here}: {mobile.get('elution')} elution with several components needs an "
                                "'isocratic' composition. If the paper gives none, do not stage this method")
            if mobile.get("elution") == "temperature_gradient" and not dimension.get("temperature_program") \
                    and "temperature programme" not in str(dimension.get("notes")).lower():
                problems.append(f"{here}: temperature_gradient needs a 'temperature_program' with time_min and "
                                "temperature_C steps (calculate times from stated heating rates and say so in notes). "
                                "If the paper gives no programme in its text, leave it out and say in the dimension's "
                                "notes where the temperature programme is (figure or supporting information)")
            if dimension.get("mode") not in vocab["mode"] or dimension.get("mode") == "two_dimensional":
                problems.append(f"{here}: mode '{dimension.get('mode')}' is not valid for a single dimension")
        if (method.get("mode") == "two_dimensional") != (len(method.get("dimensions") or []) == 2):
            problems.append(f"{where}: mode two_dimensional must be used if and only if there are two dimensions")
        modulation = method.get("modulation")
        if modulation and not isinstance(modulation, dict):
            problems.append(f"{where}: modulation must be null or a mapping such as {{type: comprehensive}}")
        elif modulation and modulation.get("type") not in ("comprehensive", "heart_cut", "stop_flow", "offline"):
            problems.append(f"{where}: modulation.type must be comprehensive, heart_cut, stop_flow or offline; "
                            "leave modulation null if the paper does not say")
        solvent = (method.get("sample") or {}).get("solvent")
        if solvent and solvent not in solvents:
            problems.append(f"{where}: unknown sample solvent '{solvent}'")
        quotes(method, where)
    return problems


def declarations(stems: list) -> dict:
    """New polymers, solvents and phases declared across the given drafts. The first declaration wins."""
    out = {"polymers": {}, "solvents": {}, "phases": {}}
    paths = [STAGING / f"{stem}.yaml" for stem in stems] + sorted((STAGING / "merged").glob("*.yaml"))
    for path in paths:
        stem = path.stem
        try:
            draft = load_yaml(path)
        except (yaml.YAMLError, OSError):
            continue
        for kind, key in (("polymers", "new_polymers"), ("solvents", "new_solvents"), ("phases", "new_stationary_phases")):
            for entry in draft.get(key) or []:
                out[kind].setdefault(entry["id"], {**entry, "_from": stem})
    return out


def all_stems() -> list:
    return sorted(path.stem for path in STAGING.glob("*.yaml"))


def check(args) -> None:
    repo = load_repo()
    stems = args.stems or all_stems()
    declared = declarations(stems)
    bad = 0
    for stem in stems:
        problems = check_draft(stem, repo, declared)
        try:
            draft = load_draft(stem)
            counts = f"{len(draft.get('records') or [])} records, {len(draft.get('methods') or [])} methods"
        except yaml.YAMLError:
            counts = "unreadable"
        print(f"{'OK ' if not problems else 'FIX'} {stem}: {counts}")
        for problem in problems:
            print("      -", problem)
        bad += bool(problems)
    for kind in ("polymers", "solvents", "phases"):
        existing = {"polymers": {p.stem for p, _ in repo.polymers}, "solvents": set(repo.solvents),
                    "phases": set(repo.phases)}[kind]
        for new_id, entry in sorted(declared[kind].items()):
            flag = "  (already exists, declaration ignored)" if new_id in existing else ""
            print(f"new {kind[:-1]}: {new_id} = {entry.get('name')}  [{entry['_from'][:40]}]{flag}")
    print(f"\n{len(stems) - bad} of {len(stems)} drafts pass.")


def scalar(value) -> str:
    """One-line YAML for a value, flow style."""
    return yaml.safe_dump(value, default_flow_style=True, sort_keys=False, allow_unicode=True,
                          width=10000).strip().removesuffix("...").strip()


def folded(text: str, indent: int) -> str:
    pad = " " * indent
    return "\n".join(pad + line for line in textwrap.wrap(" ".join(str(text).split()), width=96 - indent,
                                                          break_long_words=False, break_on_hyphens=False))


def record_text(record: dict, record_id: str, key: str, provenance: dict) -> str:
    mobile = record["mobile_phase"]
    lines = [f"  - id: {record_id}",
             f"    stationary_phase: {record['stationary_phase']}",
             f"    column: {scalar(record.get('column'))}",
             "    mobile_phase:",
             f"      basis: {scalar(mobile.get('basis'))}",
             f"      components: {scalar(mobile['components'])}"]
    if record.get("percent_is_approximate") or mobile.get("percent_is_approximate"):
        lines.append("      percent_is_approximate: true")
    if mobile.get("additives"):
        lines.append(f"      additives: {scalar(mobile['additives'])}")
    lines += [f"    temperature_C: {scalar(record.get('temperature_C'))}",
              f"    regime: {record['regime']}"]
    if record.get("molar_mass_range_kg_mol"):
        lines.append(f"    molar_mass_range_kg_mol: {scalar(record['molar_mass_range_kg_mol'])}")
    if record.get("recovery_percent") is not None:
        lines.append(f"    recovery_percent: {scalar(record['recovery_percent'])}")
    if record.get("observation"):
        lines += ["    observation: >-", folded(record["observation"], 6)]
    lines += ["    evidence: peer_reviewed",
              "    curation_status: draft",
              f"    provenance: {scalar(provenance)}",
              "    references:",
              f"      - {{key: {key}, locator: {json.dumps(record['locator'], ensure_ascii=False)}}}"]
    return "\n".join(lines) + "\n"


def register(doi: str, repo) -> str:
    known = {(ref.get("doi") or "").lower(): rid for rid, ref in repo.by_id("references").items()}
    if doi.lower() not in known:
        subprocess.run([sys.executable, str(ROOT / "scripts" / "register_reference.py"), doi], check=True)
        known = {(ref.get("doi") or "").lower(): rid for rid, ref in load_repo().by_id("references").items()}
    return known[doi.lower()]


def merge_one(stem: str, args, declared: dict) -> None:
    repo = load_repo()
    draft = load_draft(stem)
    doi = draft["doi"].lower()
    entry = manifest().get(doi) or next((v for k, v in manifest().items() if k.lower() == doi), None)
    if entry is None or not entry.get("file", "").startswith(stem):
        sys.exit(f"{stem}: the DOI in the draft does not match the cached file in manifest.json")
    if doi in {(ref.get("doi") or "").lower() for ref in repo.by_id("references").values()} and not args.force:
        print(f"SKIP {stem}: already registered as a reference. Reconcile by hand, or pass --force to add.")
        return
    problems = check_draft(stem, repo, declared)
    if problems:
        print(f"SKIP {stem}: {len(problems)} problem(s). Run check.")
        return
    provenance = {"extracted_by": "llm_assisted", "extracted_on": args.date, "extractor": args.extractor}

    # New polymers, solvents and stationary phases that this draft uses.
    used_polymers = {r["polymer"] for r in draft.get("records") or []} | \
                    {a["polymer"] for m in draft.get("methods") or [] for a in m.get("analytes") or []}
    for polymer_id in sorted(used_polymers - {p.stem for p, _ in repo.polymers}):
        new = declared["polymers"][polymer_id]
        doc = {"id": polymer_id, "name": new["name"], "abbreviations": [], "synonyms": [],
               "class": new.get("class") or "other", "architecture": new.get("architecture") or "homopolymer",
               "cas": None, "repeat_unit_smiles": new.get("repeat_unit_smiles"), "bigsmiles": None,
               "crystallinity": None, "hansen": None,
               "detection": {"uv_chromophore": None, "uv_wavelength_nm": None, "notes": None},
               "solubility": [], "notes": new.get("note"), "curation_status": "draft"}
        (DATA / "polymers" / f"{polymer_id}.yaml").write_text(
            yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8")
    used_solvents = {c["solvent"] for r in draft.get("records") or [] for c in r["mobile_phase"]["components"]} | \
                    {c["solvent"] for m in draft.get("methods") or [] for d in m.get("dimensions") or []
                     for c in d["mobile_phase"]["components"]} | \
                    {(m.get("sample") or {}).get("solvent") for m in draft.get("methods") or []} - {None}
    for solvent_id in sorted(used_solvents - set(repo.solvents)):
        new = declared["solvents"][solvent_id]
        block = (f"\n  - id: {solvent_id}\n    name: {scalar(new['name'])}\n    abbreviations: []\n    cas: null\n"
                 "    hansen: null\n"
                 "    boiling_point_C: null\n    viscosity_mPas_25C: null\n    refractive_index_20C: null\n"
                 "    uv_cutoff_nm: null\n    notes: null\n    references: []\n    curation_status: draft\n")
        path = DATA / "solvents.yaml"
        path.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n" + block, encoding="utf-8")
    used_phases = {r["stationary_phase"] for r in draft.get("records") or []} | \
                  {c["stationary_phase"] for m in draft.get("methods") or [] for d in m.get("dimensions") or []
                   for c in d.get("columns") or []}
    for phase_id in sorted(used_phases - set(repo.phases)):
        new = declared["phases"][phase_id]
        block = (f"\n  - id: {phase_id}\n    name: {scalar(new['name'])}\n    type: {new['type']}\n"
                 f"    base_material: {scalar(new.get('base_material'))}\n    ligand: {scalar(new.get('ligand'))}\n"
                 f"    max_temperature_C: null\n    polymer_lc_use: null\n    notes: {scalar(new.get('note'))}\n")
        path = DATA / "stationary_phases.yaml"
        path.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n" + block, encoding="utf-8")

    key = register(doi, repo)
    repo = load_repo()

    # Behaviour records, appended to the polymer's file with the next free number.
    record_ids = []
    for record in draft.get("records") or []:
        polymer = record["polymer"]
        path = DATA / "interactions" / f"{polymer}.yaml"
        existing = [r["id"] for r in repo.records_for(polymer)] + [i for i in record_ids if i.startswith(f"int-{polymer}-")]
        number = max([int(i.rsplit("-", 1)[1]) for i in existing if i.startswith(f"int-{polymer}-")] or [0]) + 1
        record_id = f"int-{polymer}-{number:03d}"
        text = record_text(record, record_id, key, provenance)
        if path.exists():
            path.write_text(path.read_text(encoding="utf-8").rstrip("\n") + "\n\n" + text, encoding="utf-8")
        else:
            path.write_text(f"polymer: {polymer}\nrecords:\n" + text, encoding="utf-8")
        record_ids.append(record_id)

    # Methods, each in its own file with the next free id.
    method_ids = []
    for method in draft.get("methods") or []:
        taken = [int(p.stem.split("-")[1]) for p in (DATA / "methods").glob("MTH-*.yaml")]
        method_id = f"MTH-{max(taken or [0]) + 1:04d}"
        doc = {"id": method_id, "title": method["title"], "summary": method.get("summary"),
               "analytes": method["analytes"], "goals": method["goals"], "mode": method["mode"],
               "dimensions": method["dimensions"]}
        if method.get("modulation"):
            doc["modulation"] = method["modulation"]
        doc.update({"sample": method.get("sample") or {}, "detection": method.get("detection") or [],
                    "results": method.get("results") or {}, "pitfalls": method.get("pitfalls"),
                    "references": [{"key": key, "locator": method["locator"]}],
                    "evidence": "peer_reviewed", "curation_status": "draft",
                    "provenance": {**provenance, "reviewed_by": None, "reviewed_on": None, "review_hash": None,
                                   "unverified_fields": method.get("unverified_fields") or []}})
        (DATA / "methods" / f"{method_id}.yaml").write_text(
            yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=100), encoding="utf-8")
        method_ids.append(method_id)

    # Reference status, queue row, and the draft moves out of the way.
    produced = ", ".join(method_ids + record_ids) or "no records"
    ref_path = DATA / "references" / f"{key}.yaml"
    ref_text = ref_path.read_text(encoding="utf-8")
    route = {"europepmc": "the open copy in Europe PMC", "springer-oa": "Springer Nature's open-access interface",
             "open": "an open copy"}.get(entry.get("service"), "the publisher's text-mining interface")
    note = f"Full text read on {args.date} from {route}. Gives {produced}."
    if draft.get("not_extracted"):
        note += " Not entered: " + " ".join(str(draft["not_extracted"]).split())
    ref_text = re.sub(r"(?m)^mining_status: .*$", "mining_status: mined", ref_text)
    ref_text = re.sub(r"(?ms)^notes: .*\Z", "notes: " + json.dumps(note, ensure_ascii=False) + "\n", ref_text)
    ref_path.write_text(ref_text, encoding="utf-8")

    queue = ROOT / "literature" / "queue.csv"
    with open(queue, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        fields, rows = reader.fieldnames, list(reader)
    for row in rows:
        if row["doi"].lower() == doi:
            row["screened_by"] = f"Claude, full text, {args.date}"
            row["decision_note"] = (row["decision_note"].rstrip() + f" Full text read on {args.date}: "
                                    f"{len(record_ids)} behaviour records and {len(method_ids)} methods entered "
                                    f"({key}).").strip()
    with open(queue, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    (STAGING / "merged").mkdir(exist_ok=True)
    (STAGING / f"{stem}.yaml").replace(STAGING / "merged" / f"{stem}.yaml")
    print(f"MERGED {stem} as {key}: {produced}")


def merge(args) -> None:
    declared = declarations(all_stems())
    for stem in args.stems:
        merge_one(stem, args, declared)
    print("Run python scripts/validate.py now.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    checker = commands.add_parser("check", help="verify quotes, ids and sums of staged drafts")
    checker.add_argument("stems", nargs="*")
    checker.set_defaults(run=check)
    merger = commands.add_parser("merge", help="enter checked drafts into data/ as draft records")
    merger.add_argument("stems", nargs="+")
    merger.add_argument("--extractor", default="Claude, from the full text, quotes checked against the cached text by script")
    merger.add_argument("--date", default=datetime.date.today().isoformat())
    merger.add_argument("--force", action="store_true", help="also merge a paper that is already registered")
    merger.set_defaults(run=merge)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
