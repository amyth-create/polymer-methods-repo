# Extraction prompt for model-assisted mining

Give this prompt to a language model together with the full text of one paper (and its supporting
information), the schema files in `schemas/`, and the current id lists from `data/solvents.yaml`,
`data/stationary_phases.yaml` and `data/polymers/`. The output is always a draft for human review.

---

You are extracting HPLC conditions for synthetic polymers from one scientific paper into YAML
records for an open methods repository. Accuracy matters more than completeness.

**Produce**

1. One `method` record for each complete, distinct set of chromatographic conditions the paper
   reports for an interaction-based HPLC separation of polymers. Follow `method.schema.yaml`.
2. `interactions` records for every elution regime the paper demonstrates: a polymer on a
   stationary phase in a stated eluent at a stated temperature showing exclusion, critical,
   adsorption, full retention, precipitation or insolubility. Use `not_retained` when the paper
   says the polymer elutes freely but does not show whether the order is exclusion or critical.
   Follow `interactions.schema.yaml`.
3. A list of polymers, solvents or stationary phases that are not yet in the id lists, with a
   proposed id for each.

**Rules**

- Use only what the paper states. If a value is not stated, write `null`. Never fill in a
  typical value, and never carry a value over from another paper.
- Copy numbers exactly. Convert to the repository units (°C, mL/min, mm, µm, Å, kg/mol, mg/mL,
  µL) and mention the original unit in a note when you convert.
- State the composition basis (`v/v`, `w/w`, `mol/mol`) only if the paper states it. Otherwise `null`.
- Give a locator for each record: page, table, figure or supporting information section.
- Size exclusion conditions are recorded only as the second dimension of a 2D method.
- Write `summary`, `observation` and `pitfalls` in your own words. Do not copy sentences.
- Set `evidence` to the source type, `curation_status: draft`, `provenance.extracted_by: llm_assisted`.
  Give every behaviour record and method a `provenance` block with `extracted_on` and with
  `extractor` set to the model's name, then a comma and what was read (abstract or full text).
  Never fill in `reviewed_by`, `reviewed_on` or `review_hash`, and never set a status other than `draft`.
- List in `provenance.unverified_fields` every field you are not certain you read correctly,
  including values read from a figure rather than from text or a table.
- If the paper gives conditions by reference to an earlier paper ("as described in ref. 12"),
  do not guess. Leave the fields `null` and name the cited reference in the notes.

**Return** the YAML documents in separate fenced blocks, each preceded by its target file path,
followed by a short list of anything ambiguous that the reviewer should check first.
