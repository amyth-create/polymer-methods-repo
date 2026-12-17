# Data model

All content lives as YAML files under `data/`. The site is generated from them. Schemas under
`schemas/` define every field, and `scripts/validate.py` enforces them.

## The central idea

A polymer HPLC separation is decided by three things: the **polymer**, the **stationary phase**
and the **mobile phase** at a given **temperature**. For any such combination the polymer is in
one elution regime: exclusion, critical, adsorption, full retention, precipitation or insoluble.
A seventh term, not retained, is used when a source says the polymer elutes freely but does not
establish whether the order is exclusion or critical.

Knowing the regime for each pure solvent on a phase tells you which solvents promote adsorption
and which promote desorption for that polymer, and that gives the two end points of a gradient. Knowing the composition where the regime
changes gives the critical point. A complete method is then one worked-out path through this map.

So the repository stores two layers:

- **Behaviour records** are small, atomic facts. They are easy to mine, easy to measure and
  reusable across many methods.
- **Methods** are complete recipes from a single source.

## Entities

| Entity | Location | One file per | Purpose |
| --- | --- | --- | --- |
| Polymer | `data/polymers/<id>.yaml` | polymer | Identity, class, solubility list, detection hints. |
| Behaviour records | `data/interactions/<polymer-id>.yaml` | polymer | Regime on a stationary phase in a mobile phase at a temperature. |
| Method | `data/methods/MTH-NNNN.yaml` | method | Complete conditions from one source. One or two dimensions. |
| Reference | `data/references/<key>.yaml` | source | Bibliographic record with a verified DOI and mining status. |
| Work order | `foundry/work_orders/WO-NNNN.yaml` | unit of work | What the foundry should mine, review, replicate or develop. |
| Run | `foundry/runs/RUN-NNNN.yaml` | laboratory session | Instrument, column lot, eluents, samples, raw data. Source of in-house records and validations. |
| Solvents | `data/solvents.yaml` | table | Identity and physical data of the solvents used in the records. |
| Stationary phases | `data/stationary_phases.yaml` | table | Generic surface chemistries. |
| Repeat units | `data/repeat_units.yaml` | table | Structure of each constitutional unit as SMILES, with formula and molar mass. |
| Vocabulary | `data/vocab.yaml` | table | Every controlled term and its meaning. |

```
polymer ──< behaviour record >── stationary phase
   │              │
   │              └──< solvent (one or more, with percent)
   │
   └──< method >── dimension(s) ── column(s) ── stationary phase
                        └── mobile phase ── solvent(s), gradient or isocratic
every record ──> reference(s) with a page, table or figure locator
```

### Chemical structures

A polymer lists the repeat units it is built from under `repeat_units`: one for a homopolymer,
several for a copolymer. Each unit is defined once in `data/repeat_units.yaml` as a SMILES string
with `*` at the two points where it joins the chain. How the units are arranged along the chain
follows from the polymer's architecture; no sequence is drawn.

The structures are the one kind of entry that is not taken from a publication. A structure follows
from the chemical name, so the units were drawn from their names. To keep them checkable, each
unit names the compounds it is formally made from, and its formula was compared with the formulas
PubChem gives for those compounds, less any molecules lost on polymerisation. `formula_check` says
whether that comparison was made and `check_basis` spells it out. A formula check catches a
miscounted chain or a missing group; it does not catch an isomer drawn wrongly, so the `note`
field says where a drawing assumes something the name leaves open (tacticity, cis/trans,
position of a substituent). Products of unknown composition have no structure.

The drawings on the polymer pages are made by `scripts/build_structures.py`, which needs RDKit and
recomputes each formula and molar mass from the SMILES. They are stored in
`docs/assets/structures/` so the site builds without RDKit.

## Identifiers

- Polymers, solvents, stationary phases: lower-case slugs such as `poly-methyl-methacrylate`.
- Behaviour records: `int-<polymer-id>-NNN`, numbered within the polymer file.
- Methods: `MTH-NNNN`, numbered across the repository.
- References: first author, year, first title word, such as `macko2009separation`.

Identifiers are permanent. Never rename or renumber. Retire an entry by deleting it and noting
the reason in the commit message.

## Units and conventions

| Quantity | Unit | Field suffix |
| --- | --- | --- |
| Temperature | °C | `_C` |
| Flow rate | mL/min | `_mL_min` |
| Column length and inner diameter | mm | `_mm` |
| Particle size | µm | `_um` |
| Pore size | Å | `_A` |
| Molar mass | kg/mol | `_kg_mol` |
| Concentration | mg/mL | `_mg_mL` |
| Injection volume | µL | `_uL` |
| Composition | percent, with `basis` of `v/v`, `w/w` or `mol/mol` | `percent` |
| Solubility parameters | MPa^0.5 | – |

Rules that keep the data honest:

0. **Every record names where its data came from.** For behaviour records and methods that is
   the publication the data was taken from, or the [foundry](foundry.md) run in which it was
   measured. Solubility entries, Hansen parameters and solvent property values cite a
   publication. A cited reference must have a DOI or a URL. The validator rejects a record
   without a source.
1. **Null means not stated.** Never fill a gap with a typical value.
2. **One source per method.** If two papers use the same conditions, the second one is cited on
   the first record. If they differ in any parameter, they are two records.
3. **Record the specific column.** Critical points move between brands of the same chemistry.
4. **Record the composition basis.** Volume and weight percent differ by several percent for
   common solvent pairs, which is more than the width of a critical window.
5. **Record temperature for every critical point.**
6. **Every value needs a locator.** Page, table, figure or supporting information section.

## Evidence and status

Two independent fields describe trust. `evidence` says what kind of source the data comes from.
`curation_status` says how far the record has been checked. There is no evidence type for
unsourced values. Measurements made in the foundry carry evidence `in_house` and list their
runs. A published record that a foundry run has reproduced lists that run under `validations`
and may carry status `replicated`.

A draft may be incomplete while it waits for the full text, for example a method extracted from
an abstract with no gradient programme yet. The validator reports such gaps as warnings on a
draft and as errors on anything marked `reviewed`. A method that lists `unverified_fields` in
its provenance must stay in `draft`.

Every behaviour record and method carries a `provenance` block naming who extracted it and when.
A record is `reviewed` only when a different person has signed it with `scripts/review.py`, and
only for as long as its content matches the fingerprint stored at signing. An edit after review
makes the review stale, and the validator fails until the record is reviewed again or reopened
as a draft. See [how to contribute](contributing.md#review). Both safeguards follow the review
workflow of the Wiki of Open Polymer Data.

Hints that have no source yet are kept outside the data, in `literature/leads/`. They are not
shown on the site.

## Extending the model

Add vocabulary terms in `data/vocab.yaml` first. Add fields in the schema, then in
`scripts/build_pages.py` if they should be displayed. Fields planned but deliberately left out
of the first version: gradient elution composition as a function of molar mass, column bonding
density, raw chromatogram links.
