# Polymer HPLC Methods Library

An open repository of HPLC separation methods for synthetic polymers, and of the polymer,
solvent and stationary phase behaviour behind them. The aim is a usable starting point for
method development: for any polymer, which column, which weak and strong solvent, and where the
critical point lies.

Modelled on the [Wiki of Open Polymer Data](https://bsavoie.github.io/wiki-of-open-polymer-data/)
([repository](https://github.com/bsavoie/wiki-of-open-polymer-data), accessed 19 November 2026):
structured entries with stable ids, a source on every statement, a validator that rejects
unsourced content, a browsable static site, and an explicit methodology. No content of that wiki
is reproduced here.

**The rule:** every record is linked to where its data came from. That is the publication it
was taken from, with a locator, or the foundry run in which it was measured, with raw data on
file. The validator rejects anything else. Hints without a source live in `literature/leads/`,
outside the data, and are not shown on the site.

**The data foundry** is how the repository gets filled. Its literature line turns papers into
records. Its experimental line validates published records in the laboratory and creates new
ones where the tables have gaps. Work is planned as work orders and laboratory sessions are
recorded as runs. See [docs/methodology/foundry.md](docs/methodology/foundry.md).

**Status on 17 December 2026: literature pass in progress, all entries still drafts.** The data
holds 176 polymers, 694 behaviour records (242 critical points), 536 methods and 344 references.
Six of the methods come from vendor application notes and are marked as such; the rest come from
journal articles. Of the 1,730 candidate papers in the screening queue, 327 have been read in
full; 68 are kept on the abstract and 125 on the title only, mostly because their full text could
not be reached; the rest are excluded. Every entry was extracted with a language model and none
has yet been reviewed by a person, so check the source before relying on a value. No laboratory
run has been recorded. See [ROADMAP.md](ROADMAP.md).

Polymer structures are the one exception to the rule that every entry comes from a publication:
the 84 repeat units in `data/repeat_units.yaml` were drawn from their chemical names, and 78 of
them have a formula that was checked against PubChem.

## Layout

```
data/
  vocab.yaml               controlled terms and their meaning
  solvents.yaml            solvents used in the records: identity, Hansen parameters, constants
  stationary_phases.yaml   generic surface chemistries
  repeat_units.yaml        structures of the repeat units as SMILES, with formula checks
  polymers/                one file per polymer: identity, solubility, detection hints
  interactions/            one file per polymer: elution regime per phase, eluent and temperature
  methods/                 one file per complete single-source method
  references/              one file per source, DOI verified
foundry/
  work_orders/             units of work: extract, review, replicate, develop
  runs/                    laboratory sessions. Source of in-house records and validations
schemas/                   schema for each file type
templates/                 blank entries to copy
literature/
  queries.yaml             search strings for the harvest
  queue.csv                screening queue of candidate papers with decisions
  extraction_prompt.md     prompt for model-assisted extraction
  leads/                   unsourced hints to look up. Not data, not shown on the site
scripts/
  validate.py              schema and cross-reference checks
  build_pages.py           YAML to site pages
  foundry.py               prints the foundry backlog, opens work orders
  harvest_crossref.py      fills the screening queue from Crossref
docs/                      handwritten pages plus generated pages (generated ones are git-ignored)
mkdocs.yml                 site configuration
```

## The two layers of data

- **Behaviour records** (`data/interactions/`) are atomic facts: this polymer, on this
  stationary phase, in this eluent, at this temperature, is in the exclusion, critical,
  adsorption, full retention, precipitation or insoluble regime. Each polymer page lists them
  by date of publication with their source. Together they show which solvents promote
  adsorption and which promote desorption on each phase.
- **Methods** (`data/methods/`) are complete recipes taken from a single source.

Details are in [docs/methodology/data-model.md](docs/methodology/data-model.md).

## Quick start

Set up once:

```bash
python -m venv .venv
```

```bash
.venv\Scripts\python -m pip install -r requirements.txt
```

Check the data, build the pages, serve the site at http://127.0.0.1:8000:

```bash
.venv\Scripts\python scripts\validate.py
```

```bash
.venv\Scripts\python scripts\build_pages.py
```

```bash
.venv\Scripts\python -m mkdocs serve
```

Refresh the literature screening queue:

```bash
.venv\Scripts\python scripts\harvest_crossref.py --per-polymer
```

## Scope

Interaction-based HPLC of polymers: solvent gradient elution, critical conditions, isocratic
adsorption, temperature gradient interaction chromatography, limiting-conditions methods and
two-dimensional separations containing one of these. Stand-alone size exclusion chromatography
and additive analysis are out of scope for now.

## Open decisions

- **Licence.** Not chosen yet. A common pairing is CC BY 4.0 for data and MIT for code.
- **Hosting.** A GitHub Pages workflow is included but untested until the repository is on GitHub.
- **Site generator.** Pages are built with Material for MkDocs, which its maintainers will stop
  supporting in May 2027. The pages are plain Markdown generated from the data, so a move to its
  successor or to another generator only touches `mkdocs.yml`.
