"""Validate every data file against its schema and check cross-references.

Usage:  python scripts/validate.py
Exit code 0 when there are no errors. Warnings never fail the run.
"""
from __future__ import annotations

import sys

from jsonschema import Draft202012Validator

from common import DATA, REVIEW_FIELDS, ROOT, SCHEMAS, load_repo, load_yaml, person, review_hash

errors: list[str] = []
warnings: list[str] = []


def rel(path) -> str:
    return str(path.relative_to(ROOT)).replace("\\", "/")


def err(where: str, message: str) -> None:
    errors.append(f"{where}: {message}")


def warn(where: str, message: str) -> None:
    warnings.append(f"{where}: {message}")


def expand_vocab(node, vocab):
    """Replace {x-vocab: name} with an enum of the terms in data/vocab.yaml."""
    if isinstance(node, dict):
        out = {key: expand_vocab(value, vocab) for key, value in node.items() if key != "x-vocab"}
        if "x-vocab" in node:
            name = node["x-vocab"]
            if name not in vocab:
                raise KeyError(f"schema refers to unknown vocabulary '{name}'")
            out["enum"] = list(vocab[name])
        return out
    if isinstance(node, list):
        return [expand_vocab(item, vocab) for item in node]
    return node


def schema_check(schema_name: str, doc, where: str, vocab) -> bool:
    schema = expand_vocab(load_yaml(SCHEMAS / f"{schema_name}.schema.yaml"), vocab)
    problems = sorted(Draft202012Validator(schema).iter_errors(doc), key=lambda e: list(e.absolute_path))
    for problem in problems:
        location = ".".join(str(part) for part in problem.absolute_path) or "(top level)"
        err(where, f"{location}: {problem.message}")
    return not problems


def check_citations(citations, references: dict, where: str) -> None:
    """Every citation must point at a registered publication that a reader can actually find."""
    for citation in citations or []:
        reference = references.get(citation["key"])
        if reference is None:
            err(where, f"unknown reference '{citation['key']}'")
        elif not (reference.get("doi") or reference.get("url")):
            err(where, f"reference '{citation['key']}' has neither a DOI nor a URL")
        elif reference.get("doi") and not reference.get("doi_verified"):
            warn(where, f"DOI of reference '{citation['key']}' has not been verified yet")
        if not citation.get("locator"):
            warn(where, f"citation of '{citation['key']}' has no locator (page, table, figure or section)")


def check_percent_sum(values, where: str) -> None:
    if values and all(v is not None for v in values) and abs(sum(values) - 100) > 0.5:
        err(where, f"composition sums to {sum(values):g}, expected 100")


SOLVENT_PROPERTIES = ["hansen", "boiling_point_C",
                      "viscosity_mPas_25C", "refractive_index_20C", "uv_cutoff_nm", "pubchem_cid", "formula", "molar_mass_g_mol", "smiles", "inchikey", "xlogp"]


def incomplete(record: dict, where: str, message: str) -> None:
    """A gap is tolerated in a draft that is waiting for the full text, but blocks review."""
    (warn if record.get("curation_status") == "draft" else err)(where, message)


CONFIRMING = ("confirmed", "confirmed_with_shift")


def check_source(record: dict, where: str, references: dict, runs: dict) -> None:
    """Every record names where its data came from: a publication, or a foundry run with raw data."""
    cited, measured = record.get("references") or [], record.get("runs") or []
    if not cited and not measured:
        err(where, "no source: a record needs at least one reference or one foundry run")
    if record["evidence"] == "in_house":
        if not measured:
            err(where, "evidence 'in_house' needs the foundry run(s) that measured it under 'runs'")
    else:
        if not cited:
            err(where, f"evidence '{record['evidence']}' needs a reference to the publication")
        if measured:
            err(where, "'runs' is the source of in_house records only. Use 'validations' for replication of published data")
    check_citations(cited, references, where)
    for run_id in measured:
        if run_id not in runs:
            err(where, f"unknown foundry run '{run_id}'")
    validations = record.get("validations") or []
    for validation in validations:
        run = runs.get(validation["run"])
        if run is None:
            err(where, f"validation refers to unknown foundry run '{validation['run']}'")
            continue
        if run["purpose"] != "replicate":
            err(where, f"validation run '{run['id']}' does not have purpose 'replicate'")
        if record["id"] not in (run.get("targets") or []):
            err(where, f"validation run '{run['id']}' does not list '{record['id']}' among its targets")
        if run["id"] in measured:
            err(where, f"run '{run['id']}' cannot validate a record it produced")
        if validation["outcome"] != "confirmed" and not validation.get("note"):
            err(where, f"validation by '{run['id']}' with outcome '{validation['outcome']}' needs a note")
    if record["curation_status"] == "replicated" and not any(v["outcome"] in CONFIRMING for v in validations):
        err(where, "status 'replicated' needs a validation with a confirming outcome")
    if any(v["outcome"] == "not_reproduced" for v in validations) and \
            not any(v["outcome"] in CONFIRMING for v in validations):
        warn(where, "a foundry run could not reproduce this record")


def check_review(record: dict, where: str, references: dict) -> None:
    """A record leaves draft only with a second person's signature on its current content."""
    provenance = record.get("provenance") or {}
    status = record["curation_status"]
    if status == "draft":
        if any(provenance.get(name) for name in REVIEW_FIELDS):
            warn(where, "draft carries review fields. Sign it again or clear them with scripts/review.py reopen")
        return
    missing = [name for name in ("extractor", *REVIEW_FIELDS) if not provenance.get(name)]
    if missing:
        err(where, f"status '{status}' needs provenance.{', provenance.'.join(missing)}. Sign with scripts/review.py")
        return
    if person(provenance["reviewed_by"]) == person(provenance["extractor"]):
        err(where, f"reviewer '{provenance['reviewed_by']}' is the extractor. A second person must review")
    if provenance["review_hash"] != review_hash(record, references):
        err(where, "review is stale: the content changed after it was signed. Review it again, or reopen it as draft")


def main() -> int:
    repo = load_repo()
    vocab = repo.vocab

    # Reference tables -------------------------------------------------------------------------
    schema_check("solvents", repo.solvents_doc, "data/solvents.yaml", vocab)
    schema_check("stationary_phases", repo.phases_doc, "data/stationary_phases.yaml", vocab)
    if repo.units_doc:
        schema_check("repeat_units", repo.units_doc, "data/repeat_units.yaml", vocab)
    for label, rows in (("solvents", repo.solvents_doc.get("solvents", [])),
                        ("stationary_phases", repo.phases_doc.get("stationary_phases", [])),
                        ("repeat_units", repo.units_doc.get("repeat_units", []))):
        seen = set()
        for row in rows:
            if row.get("id") in seen:
                err(f"data/{label}.yaml", f"duplicate id '{row.get('id')}'")
            seen.add(row.get("id"))
    solvent_ids, phase_ids = set(repo.solvents), set(repo.phases)

    # References -------------------------------------------------------------------------------
    for path, doc in repo.references:
        if schema_check("reference", doc, rel(path), vocab) and doc["id"] != path.stem:
            err(rel(path), f"id '{doc['id']}' does not match the file name")
    reference_ids = repo.by_id("references")

    # Solvent property values need a source ----------------------------------------------------
    for solvent in repo.solvents.values():
        here = f"data/solvents.yaml [{solvent['id']}]"
        filled = [name for name in SOLVENT_PROPERTIES if solvent.get(name) is not None]
        if filled and not solvent.get("references"):
            err(here, f"property values without a reference: {', '.join(filled)}")
        check_citations(solvent.get("references"), reference_ids, here)

    # Foundry runs: schema first, because records point at them ---------------------------------
    runs = {}
    for path, doc in repo.runs:
        if schema_check("run", doc, rel(path), vocab):
            if doc["id"] != path.stem:
                err(rel(path), f"id '{doc['id']}' does not match the file name")
            runs[doc["id"]] = doc

    # Polymers ---------------------------------------------------------------------------------
    polymer_ids = {path.stem for path, _ in repo.polymers}
    for path, doc in repo.polymers:
        where = rel(path)
        if not schema_check("polymer", doc, where, vocab):
            continue
        if doc["id"] != path.stem:
            err(where, f"id '{doc['id']}' does not match the file name")
        for component in doc.get("components", []):
            if component not in polymer_ids:
                err(where, f"unknown component polymer '{component}'")
        unit_ids = doc.get("repeat_units") or []
        for unit in unit_ids:
            if unit not in repo.repeat_units:
                err(where, f"unknown repeat unit '{unit}' (see data/repeat_units.yaml)")
        if doc.get("repeat_unit_smiles"):
            known = [repo.repeat_units[u]["smiles"] for u in unit_ids if u in repo.repeat_units]
            if len(unit_ids) != 1:
                err(where, "repeat_unit_smiles is for polymers with exactly one repeat unit")
            elif known and doc["repeat_unit_smiles"] != known[0]:
                err(where, "repeat_unit_smiles differs from the SMILES of its repeat unit")
        for row in doc.get("solubility", []):
            if row["solvent"] not in solvent_ids:
                err(where, f"unknown solvent '{row['solvent']}'")
            check_citations(row.get("references"), reference_ids, where)
        check_citations((doc.get("hansen") or {}).get("references"), reference_ids, where)

    # Interaction records ----------------------------------------------------------------------
    for path, doc in repo.interactions:
        where = rel(path)
        if not schema_check("interactions", doc, where, vocab):
            continue
        polymer = doc["polymer"]
        if polymer != path.stem:
            err(where, f"polymer '{polymer}' does not match the file name")
        if polymer not in polymer_ids:
            err(where, f"unknown polymer '{polymer}'")
        seen = set()
        for record in doc["records"]:
            rid = record["id"]
            here = f"{where} [{rid}]"
            if not rid.startswith(f"int-{polymer}-"):
                err(here, f"id must start with 'int-{polymer}-'")
            if rid in seen:
                err(here, "duplicate record id")
            seen.add(rid)
            if record["stationary_phase"] not in phase_ids:
                err(here, f"unknown stationary phase '{record['stationary_phase']}'")
            components = record["mobile_phase"]["components"]
            for component in components:
                if component["solvent"] not in solvent_ids:
                    err(here, f"unknown solvent '{component['solvent']}'")
            check_percent_sum([c.get("percent") for c in components], here)
            check_source(record, here, reference_ids, runs)
            check_review(record, here, reference_ids)
            if record["regime"] == "critical" and record.get("temperature_C") is None:
                incomplete(record, here, "critical point without a temperature")

    # Methods ----------------------------------------------------------------------------------
    for path, doc in repo.methods:
        where = rel(path)
        if not schema_check("method", doc, where, vocab):
            continue
        if doc["id"] != path.stem:
            err(where, f"id '{doc['id']}' does not match the file name")
        for analyte in doc["analytes"]:
            if analyte["polymer"] not in polymer_ids:
                err(where, f"unknown polymer '{analyte['polymer']}'")
        dimensions = doc["dimensions"]
        if (doc["mode"] == "two_dimensional") != (len(dimensions) == 2):
            err(where, "mode 'two_dimensional' must be used if and only if there are two dimensions")
        for index, dimension in enumerate(dimensions):
            here = f"{where} [dimension {index + 1}]"
            if dimension["mode"] == "two_dimensional":
                err(here, "a single dimension cannot have mode 'two_dimensional'")
            for column in dimension["columns"]:
                if column["stationary_phase"] not in phase_ids:
                    err(here, f"unknown stationary phase '{column['stationary_phase']}'")
            mobile_phase = dimension["mobile_phase"]
            labels = [c["label"] for c in mobile_phase["components"]]
            if len(set(labels)) != len(labels):
                err(here, "duplicate component labels")
            for component in mobile_phase["components"]:
                if component["solvent"] not in solvent_ids:
                    err(here, f"unknown solvent '{component['solvent']}'")
            elution = mobile_phase["elution"]
            if elution == "solvent_gradient":
                steps = mobile_phase.get("gradient")
                if not steps:
                    incomplete(doc, here, "gradient programme not yet extracted from the source")
                else:
                    times = [step["time_min"] for step in steps]
                    if times != sorted(times):
                        err(here, "gradient times must ascend")
                    for step in steps:
                        if set(step["percent"]) - set(labels):
                            err(here, f"gradient uses undefined labels {sorted(set(step['percent']) - set(labels))}")
                        check_percent_sum(list(step["percent"].values()), f"{here} t={step['time_min']}")
            else:
                composition = mobile_phase.get("isocratic")
                if len(labels) > 1 and not composition:
                    err(here, f"{elution} elution with several components needs an 'isocratic' composition")
                if composition:
                    if set(composition) - set(labels):
                        err(here, f"composition uses undefined labels {sorted(set(composition) - set(labels))}")
                    check_percent_sum(list(composition.values()), here)
                if elution == "temperature_gradient" and not dimension.get("temperature_program"):
                    incomplete(doc, here, "temperature programme not yet extracted from the source")
        sample_solvent = (doc.get("sample") or {}).get("solvent")
        if sample_solvent and sample_solvent not in solvent_ids:
            err(where, f"unknown sample solvent '{sample_solvent}'")
        check_source(doc, where, reference_ids, runs)
        check_review(doc, where, reference_ids)
        if not doc["detection"]:
            incomplete(doc, where, "detection not yet extracted from the source")
        unverified = doc["provenance"].get("unverified_fields") or []
        if unverified and doc["curation_status"] != "draft":
            err(where, "records with unverified_fields must stay in draft")
        if unverified:
            warn(where, f"{len(unverified)} field(s) not yet confirmed in the source")

    # Foundry: work orders and run cross-references ---------------------------------------------
    record_ids, method_ids = set(repo.all_records), set(repo.by_id("methods"))
    order_ids = {path.stem for path, _ in repo.work_orders}
    orders = {}
    for path, doc in repo.work_orders:
        where = rel(path)
        if not schema_check("work_order", doc, where, vocab):
            continue
        orders[doc["id"]] = doc
        if doc["id"] != path.stem:
            err(where, f"id '{doc['id']}' does not match the file name")
        targets, outputs = doc.get("targets") or {}, doc.get("outputs") or {}
        for kind, known in (("references", set(reference_ids)), ("methods", method_ids), ("records", record_ids)):
            for block, label in ((targets, "target"), (outputs, "output")):
                for item in block.get(kind) or []:
                    if item not in known:
                        err(where, f"unknown {label} {kind[:-1]} '{item}'")
        for run_id in outputs.get("runs") or []:
            if run_id not in runs:
                err(where, f"unknown output run '{run_id}'")
        for gap in targets.get("gaps") or []:
            if gap["polymer"] not in polymer_ids:
                err(where, f"unknown polymer '{gap['polymer']}' in gap")
            if gap.get("stationary_phase") and gap["stationary_phase"] not in phase_ids:
                err(where, f"unknown stationary phase '{gap['stationary_phase']}' in gap")
        for dependency in doc.get("depends_on") or []:
            if dependency not in order_ids:
                err(where, f"depends on unknown work order '{dependency}'")
        if doc["status"] == "blocked" and not doc.get("blocked_by"):
            err(where, "status 'blocked' needs 'blocked_by'")
        if doc["status"] == "done":
            if not doc.get("closed_on"):
                err(where, "status 'done' needs 'closed_on'")
            if not any(outputs.get(kind) for kind in ("runs", "methods", "records", "references")):
                err(where, "status 'done' needs at least one output")
            if doc["type"] in ("replicate", "develop") and not outputs.get("runs"):
                err(where, f"a finished '{doc['type']}' order needs the run(s) it produced")
        if doc["type"] != "develop" and doc.get("hypothesis"):
            err(where, "'hypothesis' is for develop orders only")

    for run in runs.values():
        where = f"foundry/runs/{run['id']}.yaml"
        order = orders.get(run["work_order"])
        if order is None:
            err(where, f"unknown work order '{run['work_order']}'")
        elif order["type"] != run["purpose"]:
            err(where, f"purpose '{run['purpose']}' does not match work order type '{order['type']}'")
        if run["column"]["stationary_phase"] not in phase_ids:
            err(where, f"unknown stationary phase '{run['column']['stationary_phase']}'")
        for eluent in run["eluents"]:
            if eluent["solvent"] not in solvent_ids:
                err(where, f"unknown solvent '{eluent['solvent']}'")
        for sample in run["samples"]:
            if sample["polymer"] not in polymer_ids:
                err(where, f"unknown polymer '{sample['polymer']}'")
        targets = run.get("targets") or []
        for target in targets:
            if target not in record_ids and target not in method_ids:
                err(where, f"unknown target '{target}'")
        if run["purpose"] == "replicate" and not targets:
            err(where, "a replicate run needs the records or methods it tested under 'targets'")
        if run["purpose"] == "replicate" and not run.get("tolerance"):
            err(where, "a replicate run needs a stated 'tolerance'")
        used = any(run["id"] in (item.get("runs") or []) or
                   run["id"] in [v["run"] for v in item.get("validations") or []]
                   for item in list(repo.all_records.values()) + list(repo.by_id("methods").values()))
        if not used:
            warn(where, "run is not yet linked from any record or method")

    # Report -----------------------------------------------------------------------------------
    records = sum(len(doc.get("records") or []) for _, doc in repo.interactions if isinstance(doc, dict))
    print(f"Checked {len(repo.polymers)} polymers, {records} interaction records, {len(repo.methods)} methods, "
          f"{len(repo.references)} references, {len(repo.solvents)} solvents, {len(repo.phases)} stationary phases, "
          f"{len(repo.repeat_units)} repeat units "
          f"in {rel(DATA)}/, and {len(repo.work_orders)} work orders, {len(repo.runs)} runs in foundry/")
    if warnings and "--quiet" not in sys.argv:
        print(f"\n{len(warnings)} warning(s):")
        for line in warnings:
            print("  -", line)
    if errors:
        print(f"\n{len(errors)} ERROR(S):")
        for line in errors:
            print("  -", line)
        return 1
    print("\nOK: no errors.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
