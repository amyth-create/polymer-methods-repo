# Polymer HPLC Methods Library

An open library of HPLC separation methods for synthetic polymers, and of the polymer, solvent
and stationary phase behaviour behind them. The aim is a usable starting point for method
development: for a given polymer, which column, which weak and strong solvent, and where the
critical point lies.

- **Browse it:** <https://amyth-create.github.io/polymer-methods-repo/>
- **Licence:** [CC BY 4.0](LICENSE). Use it for anything, with attribution.
- **Status:** every entry is a draft extracted from the literature with a language model and
  not yet reviewed by a person. Check the cited source before relying on a value.
- **For programs and AI agents:** start with [AGENTS.md](AGENTS.md) and the flat files in
  [exports/](exports/). What is still missing is listed in [exports/STATUS.md](exports/STATUS.md).

## Contents

- [What is in it](#what-is-in-it)
- [The rule](#the-rule)
- [How the library was made](#how-the-library-was-made)
- [Data services and interfaces used](#data-services-and-interfaces-used)
- [Machine-readable exports](#machine-readable-exports)
- [What is not in the repository](#what-is-not-in-the-repository)
- [Known limits](#known-limits)
- [Repository layout](#repository-layout)
- [Working with the repository](#working-with-the-repository)
- [Scope](#scope)
- [Licence and how to cite](#licence-and-how-to-cite)
- [Acknowledgements](#acknowledgements)

## What is in it

Figures of 23 December 2026:

| Kind of entry | Count | What one entry is |
| --- | --- | --- |
| Polymers | 178 | Identity, class, architecture and repeat-unit structure. 81 of them have behaviour records. |
| Behaviour records | 704 | One fact: this polymer, on this stationary phase, in this eluent, at this temperature, elutes in this regime. 246 are critical points of adsorption, 246 exclusion, 95 adsorption, 66 full retention, 40 not retained, 10 precipitation, 1 insoluble. |
| Methods | 542 | A complete set of conditions from one source: column, eluents, gradient or isocratic composition, flow, temperature, detection. 192 gradient adsorption, 99 critical conditions, 85 two-dimensional, 51 temperature gradient, 47 limiting conditions, 40 gradient precipitation, 28 isocratic adsorption. |
| References | 349 | The sources, 1978 to 2026, each with a verified DOI or an address. 63 have an open copy, linked on the reference page. |
| Solvents | 50 | Identity, formula, molar mass and structure from PubChem. |
| Stationary phases | 40 | Generic surface chemistries. The commercial column is named on each record and method. |
| Repeat units | 84 | Structures of the polymers' building blocks as SMILES, with drawings. |

The two layers of data serve different questions:

- **Behaviour records** (`data/interactions/`) answer "what does this polymer do on this phase in
  this solvent?". Each polymer page lists them by date of publication, with a separate overview
  of its critical points.
- **Methods** (`data/methods/`) answer "how did someone separate this?". Each is a recipe taken
  from a single source and never merged from several.

The data model is described in [docs/methodology/data-model.md](docs/methodology/data-model.md).

## The rule

Every record is linked to where its data came from: the publication it was taken from, with a
page, table or figure locator, or the laboratory run in which it was measured, with raw data on
file. Values without a source are not entered, and the validator rejects them. A field the source
does not state is left empty.

Two kinds of entry are not literature data and say so:

- **Structures.** A structure follows from a chemical name, so the 84 repeat units were drawn
  from their names. For 78 of them the formula of the drawing was checked against the PubChem
  formulas of the named building blocks.
- **Solvent identity.** Formula, molar mass, SMILES and CAS numbers of the solvents are read from
  PubChem and cited to it.

## How the library was made

The library was filled by a literature pipeline run between 18 November and 17 December 2026,
with a further round on 23 December 2026 that searched the journals of other publishers.
The work was done by one person directing an AI assistant (Claude, by Anthropic): the assistant
wrote the scripts, ran the searches, read the papers and drafted the entries, and the person set
the scope and the rules and decided what to do next. No entry has been checked by a second person
yet. The steps, with the numbers each produced:

### 1. Finding candidate papers

| Round | How | Candidates |
| --- | --- | --- |
| First harvest | 12 search strings, and each polymer name combined with three suffixes, run against Crossref (`scripts/harvest_crossref.py`) | 443 |
| Wider harvest | The reference lists of every registered paper, and 32 more search strings, both limited to Elsevier and Wiley, the two publishers whose full text could be fetched (`scripts/harvest_wide.py`) | 1,088 |
| Open-access harvest | The same 32 search strings run against OpenAlex, limited to articles with an open copy (`scripts/harvest_open.py`) | 199 |
| Vendor notes | 18 search strings limited to the web sites of 17 column and instrument vendors (`scripts/harvest_vendor.py`) | 117 pages |
| Other publishers, 23 December | The reference lists of every registered paper and the same 32 search strings, limited to publishers other than Elsevier and Wiley: ACS, Springer, Taylor & Francis, RSC, De Gruyter, MDPI, Oxford and others. Twenty DOI prefixes for the reference lists, the twelve largest for the search strings (`scripts/harvest_wide.py --prefixes other`) | 1,120 |
| Europe PMC full-text search, 23 December | 18 phrase searches inside the full text of open-access papers that Europe PMC holds (`scripts/harvest_epmc.py`) | 68 |

Search strings are in [literature/queries.yaml](literature/queries.yaml). A title filter (must
look like polymer liquid chromatography, must not look like proteins, additives, food and so on)
ran before a candidate entered the queue.

### 2. Screening

Every candidate got a decision with a one-line reason, recorded in
[literature/queue.csv](literature/queue.csv): 2,918 papers, of which 2,141 were excluded and 777
kept. Screening was on the title and, where one could be fetched, on the abstract. Stand-alone
size exclusion, additive analysis, biopolymers and stationary-phase development were excluded.

The 1,188 candidates of 23 December came from 212 journals and were screened on the title alone,
with written rules applied by script and the borderline lists read through: 291 were kept (252
to extract, 18 reviews, 21 undecided). Most of the kept papers are in Macromolecules, Analytical
Chemistry, Chromatographia, the Journal of Liquid Chromatography, the International Journal of
Polymer Analysis and Characterization and the Journal of Chromatographic Science. A title screen
lets some off-topic papers through, so each of these still needs its abstract checked.

On 27 December the abstracts of the 409 unread papers that had been kept on the title alone
were looked up in OpenAlex, Crossref and Europe PMC. 265 had an abstract: 34 of these were
excluded, 12 moved to the review list, 7 became undecided, 5 moved to the list to extract and 207
kept their decision. The other 144 have no abstract in an open index and are still screened on the title only.

### 3. Getting the full text

Extraction needs the full text, and most of this literature is behind a subscription.

| Route | Papers read this way |
| --- | --- |
| Elsevier article interface | 231 |
| Wiley text and data mining interface | 134 |
| Open repository copies and J-STAGE | 14 |
| Europe PMC | 16 |
| Springer Nature open-access interface | 2 |

Subscribed Elsevier and Wiley papers were fetched from the network of a subscribing institute
under its text-mining terms. 331 kept papers have been read in full. The rest were kept on the
abstract or title, mostly because their publisher offers no route a script may use.

The round of 23 December ran from a cloud machine without publisher keys, so it could read only
open copies in Europe PMC. Every unread candidate that was not excluded was looked up there, 536
papers: 71 had a full text, most of them off topic, and four gave entries (10 behaviour records
and 6 methods, from RSC Advances, Macromolecules and ACS Omega). 450 kept papers wait for a
subscription route or a PDF. [exports/STATUS.md](exports/STATUS.md) lists them by publisher.

### 4. Extraction

Reader instances of the language model each took a batch of about six papers and followed a
written brief ([literature/staging_brief.md](literature/staging_brief.md)). For every paper a
reader wrote one draft with the behaviour records and methods it found, and for every entry two
to five short verbatim quotes from the paper that support it. A script then checked each quote
against the cached text, and checked ids, vocabulary and the shape of gradients
(`scripts/staging.py check`). A draft whose quotes are not in the paper does not pass.

The brief grew with experience. Rules it now carries: only what the paper states; no regime
inferred from where a polymer elutes in a gradient; no gradient reconstructed from a figure; an
empty field for anything garbled in the text; one record per distinct polymer, phase, eluent
and temperature.

### 5. Curation and merge

Each draft was read before it was merged. Records were dropped where the stated regime did not
fit the data in the paper, where a critical point was the reader's reading and not the authors'
statement, or where a paper turned out to be a duplicate. `scripts/staging.py merge` then
registered the reference through Crossref, assigned ids and wrote the entries. Fields a reader
could not confirm are listed on the entry under `unverified_fields` and shown on its page; 249 of
the 542 methods carry at least one.

### 6. Vendor application notes

117 vendor pages were screened and the readable ones read. Six methods were entered, marked as
vendor notes and not peer reviewed. Vendor notes mostly give routine gradient methods and often
print the gradient table as an image, which a script cannot read. Where a note cited a journal
paper for its method, the paper was fetched and used in its place.

### 7. Structures and public reference data

Repeat units were drawn from their names and checked against PubChem. Solvent identities were
read from PubChem. Every reference was looked up in OpenAlex to record whether an open copy
exists and where.

### 8. Review, which has not happened yet

The repository is built for a second person to check each entry: `scripts/review.py` signs an
entry as reviewed, refuses the extractor as its own reviewer, and stores a fingerprint of the
reviewed content so that a later change makes the review stale. No entry has been signed.
Laboratory work is planned in the same structure (work orders and runs under `foundry/`), and
none has been recorded.

## Data services and interfaces used

All access was through documented programming interfaces. The scripts identify themselves
honestly, and where a site refused a script, the refusal was recorded and the paper left unread.

| Service | Used for | Interface | Key |
| --- | --- | --- | --- |
| [Crossref](https://api.crossref.org) | Finding papers by search string and by reference list; verifying each DOI and reading its bibliographic record | `GET api.crossref.org/works` with `query.bibliographic`, `filter=prefix:…`, and `works/{doi}` | None |
| [OpenAlex](https://openalex.org) | Abstracts for screening; the open-access harvest; open-copy status of every reference | `GET api.openalex.org/works` with `search`, `filter=open_access.is_oa:true`, `filter=doi:…` | `OPENALEX_API_KEY` |
| [PubMed E-utilities](https://www.ncbi.nlm.nih.gov/books/NBK25501/) and [Semantic Scholar](https://api.semanticscholar.org) | Abstracts that OpenAlex did not have, in the first round | Search by DOI | None |
| [Elsevier article interface](https://dev.elsevier.com) | Abstracts (`view=META_ABS`) and full text (`view=FULL`) of Elsevier papers | `GET api.elsevier.com/content/article/doi/{doi}`, header `X-ELS-APIKey` | `ELSEVIER_API_KEY` |
| Wiley text and data mining | Full text of Wiley papers, as PDF | `GET api.wiley.com/onlinelibrary/tdm/v1/articles/{doi}`, header `Wiley-TDM-Client-Token` | `WILEY_TDM_TOKEN` |
| [Springer Nature](https://dev.springernature.com) | Abstracts (Meta interface) and full text of open-access articles (Open Access interface) | `GET api.springernature.com/meta/v2/json` and `/openaccess/jats`, query `doi:{doi}` | `SPRINGER_API_KEY` |
| [Europe PMC](https://europepmc.org/RestfulWebService) | Full-text search for open-access papers; full text of open-access papers as XML | `GET …/europepmc/webservices/rest/search` with `OPEN_ACCESS:Y AND IN_EPMC:Y`, and `/{PMCID}/fullTextXML` | None |
| [PubChem](https://pubchem.ncbi.nlm.nih.gov) | Solvent identity; formulas for the structure check | PUG REST `compound/name/{name}/property/…` and PUG View | None |
| [Tavily](https://tavily.com) | Searching vendor web sites and reading the pages found | `POST api.tavily.com/search` with `include_domains`, and `/extract` | `TAVILY_API_KEY` |

What to know before reusing these:

- **Keys.** Keys are personal and go in a `.env` file in the repository root, which is never
  committed. [.env.example](.env.example) lists the variable names. Each key is sent only to its
  own service.
- **Subscribed full text.** The Elsevier and Wiley interfaces return subscribed papers only to
  a machine on the network of a subscribing institute, and only for non-commercial text mining.
  Open-access papers of both publishers work from anywhere.
- **Limits met in practice.** Wiley allows 60 requests in 10 minutes. Elsevier returns an error
  for most papers older than about 1995 and for book chapters. Europe PMC stopped answering for
  a few minutes after about a hundred requests in a row.
- **Refusals.** ACS, RSC, De Gruyter, Taylor & Francis and Agilent refuse scripts, also for
  open papers. Springer has no full-text route for subscribed papers. Nothing was done to get
  around an access check.

The full account is in
[docs/methodology/literature-mining.md](docs/methodology/literature-mining.md).

## Machine-readable exports

The YAML under `data/` is the source of truth. `scripts/build_exports.py` writes the same content,
joined and flattened, to [exports/](exports/), so that a program or a language model can load the
library from a few files:

| File | Content |
| --- | --- |
| `index.json` | Counts, the fields of each export, the gaps, and for every polymer its record ids, method ids and files |
| `records.jsonl` | One behaviour record per line, with polymer, stationary phase, solvents and source DOI resolved |
| `critical_points.csv` | The critical points of adsorption as a flat table |
| `methods.jsonl` | One complete method per line |
| `polymers.jsonl`, `references.jsonl` | One polymer or source per line, with the ids of its entries |
| `solvents.json`, `stationary_phases.json`, `vocab.json` | The reference tables and the controlled terms |
| `STATUS.md` | What is incomplete |

The exports are committed, carry no date, and are checked on every push to be in step with the
data. [AGENTS.md](AGENTS.md) tells an AI agent where things are, what the ids and units mean,
and which rules apply when it changes data. `CLAUDE.md` points to the same file.

## What is not in the repository

- **Publisher text.** Full texts, abstracts and the staged drafts with their verbatim quotes are
  reading copies. They stay on the machine that fetched them and are excluded by `.gitignore`.
  The entries hold facts and locators in the library's own words.
- **Keys.** See above.
- **Supporting information.** No route delivers it, so conditions given only there are missing
  and flagged.

## Known limits

- **Nothing is reviewed.** Extraction by a language model makes mistakes that a quote check does
  not catch: a quote can be real and still be read wrongly.
- **Coverage is uneven.** Elsevier and Wiley journals are covered far better than ACS, Springer
  and Taylor & Francis journals, for which only open-access papers could be read. The queue now
  names 450 kept papers that have not been read, 342 of them from publishers other than
  Elsevier and Wiley. Books are mostly
  missing.
- **PDF text loses characters.** The micro sign and the degree sign often vanish from PDF text,
  so some volumes and particle sizes were left empty or flagged.
- **Structures are drawings.** The formula check does not catch a wrong isomer. Each unit says
  what its drawing assumes.
- **Names of commercial products.** Technical resins and surfactants are entered under the
  name the paper uses, and some have no defined structure.

## Repository layout

```
data/
  vocab.yaml               controlled terms and their meaning
  polymers/                one file per polymer: identity, repeat units, detection hints
  interactions/            one file per polymer: its behaviour records
  methods/                 one file per method
  references/              one file per source
  solvents.yaml            solvents: identity from PubChem, property fields
  stationary_phases.yaml   generic surface chemistries
  repeat_units.yaml        structures of the repeat units, with formula checks
exports/                   generated: the library as a few JSON, JSON Lines and CSV files, and STATUS.md
AGENTS.md                  guide for AI agents and other programs (CLAUDE.md points to it)
schemas/                   a schema for each kind of file
templates/                 blank entries to copy
literature/
  queries.yaml             every search string used
  queue.csv                all candidate papers with the screening decision
  vendor_queue.csv         candidate vendor pages with the decision
  open_access.csv          kind of open access, licence and address of open copies
  staging_brief.md         the brief the readers followed
  leads/                   unsourced hints to look up. Not data, not shown on the site
foundry/
  work_orders/             planned units of work: extract, review, replicate, develop
  runs/                    laboratory sessions (none yet)
scripts/                   see below
docs/                      site pages. Polymer, method and reference pages are generated
mkdocs.yml                 site configuration
```

| Script | What it does |
| --- | --- |
| `validate.py` | Checks every file against its schema and every cross-reference. Run it before committing. |
| `build_pages.py` | Generates the site pages from the data. |
| `build_exports.py` | Writes `exports/`. With `--check` it fails when the exports are out of date. |
| `build_structures.py` | Draws the repeat units and solvents. Needs RDKit. |
| `harvest_crossref.py`, `harvest_wide.py`, `harvest_open.py`, `harvest_vendor.py`, `harvest_epmc.py` | The harvests of step 1. `harvest_wide.py --prefixes other` searches publishers other than Elsevier and Wiley. |
| `fetch_abstracts.py`, `fetch_fulltext.py`, `fetch_open.py` | Fetch abstracts and full text into the private cache. |
| `staging.py` | Checks staged drafts against the cached text and merges them. |
| `register_reference.py` | Registers one reference from its DOI through Crossref. |
| `review.py` | Signs an entry as reviewed, or reopens it. |
| `enrich_open_access.py`, `enrich_solvents.py` | Fill in open-copy links and solvent identity from public data. |
| `foundry.py` | Prints the backlog of work orders. |

## Working with the repository

Set up once (Python 3.11 or later):

```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt        # on Windows: .venv\Scripts\pip
```

Check the data, build the pages and serve the site at <http://127.0.0.1:8000>:

```bash
python scripts/validate.py
python scripts/build_exports.py
python scripts/build_pages.py
python -m mkdocs serve
```

Every push runs the same validation and site build on GitHub and, on the main branch,
publishes the site.

To add or correct an entry, see
[docs/methodology/contributing.md](docs/methodology/contributing.md). Corrections are welcome as
issues or pull requests: name the entry id, the source, and where in the source the value is.
Reviewing existing drafts against their sources is the most useful contribution.

## Scope

Interaction-based HPLC of synthetic polymers and oligomers: solvent gradient elution, critical
conditions, isocratic adsorption, temperature gradient interaction chromatography, methods under
limiting conditions, and two-dimensional separations that contain one of these. Stand-alone size
exclusion chromatography and additive analysis are out of scope.

## Licence and how to cite

The content of this repository is licensed under the
[Creative Commons Attribution 4.0 International licence](LICENSE). You may copy, change and
redistribute it, also commercially, if you give credit and say what you changed.

Suggested credit:

> Polymer HPLC Methods Library, <https://github.com/amyth-create/polymer-methods-repo>,
> accessed on (date), licensed CC BY 4.0.

When you use a value, cite the original publication named on the entry as well: the library
points to the work of the authors who measured it.

The licence covers what this project made: the structured entries, their wording, the drawings
and the scripts. Facts are not owned by anyone. Bibliographic records come from Crossref, and
solvent identities from PubChem, both of which place their data in the public domain.

## Acknowledgements

The library is modelled on the
[Wiki of Open Polymer Data](https://bsavoie.github.io/wiki-of-open-polymer-data/)
([repository](https://github.com/bsavoie/wiki-of-open-polymer-data), accessed 19 November 2026):
structured entries with stable ids, a source on every statement, a validator that rejects
unsourced content, a browsable static site and an explicit methodology. No content of that wiki
is reproduced here.

The site is built with [Material for MkDocs](https://squidfunk.github.io/mkdocs-material/), whose
maintainers will stop supporting it in May 2027. The pages are plain Markdown generated from the
data, so a move to another generator only touches `mkdocs.yml`.
