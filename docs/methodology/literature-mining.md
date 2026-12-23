# Literature mining pipeline

The plan is literature first, laboratory second. Published work already covers the common
polymers on silica and C18. Mining it is cheaper than measuring, and the gaps it leaves tell us
exactly what to measure.

## Stages

| Stage | Input | Output | Who or what |
| --- | --- | --- | --- |
| 1. Harvest | Search strings in `literature/queries.yaml` | Candidates in `literature/queue.csv` with status `to_screen` | `scripts/harvest_crossref.py` |
| 2. Screen | Title and abstract | Status `include`, `include_review`, `maybe` or `exclude` with a one-line reason | Curator, optionally with model assistance |
| 3. Register | Included paper | `data/references/<key>.yaml` with verified DOI | Curator |
| 4. Extract | Full text and supporting information | Draft YAML records, status `draft` | Curator or a language model using `literature/extraction_prompt.md` |
| 5. Review | Draft record and the source | Status `reviewed`, `unverified_fields` emptied | A second person |
| 6. Gap analysis | All records | [Coverage page](../coverage.md) | `scripts/build_pages.py` |
| 7. Measure | Gap list | A published report or dataset, then records with evidence `in_house` citing it | Laboratory, following the [scouting protocol](scouting-protocol.md) |

Screening statuses: `include` is a primary paper to extract. `include_review` is a review, book
or chapter whose tables and reference list are mined for primary papers. `maybe` needs the
abstract. The current decisions are listed on the [literature queue](../literature.md) page.
The first screen of the queue was done from titles alone, so every `include` still needs its
abstract checked against the inclusion criteria before extraction.

## Getting the full text

Extraction needs the full text, and most of the literature is behind a subscription. Two
publishers offer a text-mining interface that returns full text to subscribers:

```bash
python scripts/fetch_fulltext.py
```

The script fetches every screened-in paper with an Elsevier or Wiley DOI into
`literature/fulltext_cache/` and records each result in `manifest.json` there. It needs personal
keys in a `.env` file in the repository root, and it returns subscribed papers only when run from
the network of the subscribing institute. Elsevier papers arrive as text and Wiley papers as PDF.
The supporting information is not included.

The cache is a private reading copy. It is excluded from version control and must not be shared
or published. The keys are for non-commercial text mining and are personal. Papers from
publishers without such an interface, and the older books, still need the PDF supplied by hand.

### Open-access papers

Open-access papers need no subscription, so they can be found and read from any network:

```bash
python scripts/harvest_open.py     # search OpenAlex for open-access papers, add them to the queue
python scripts/fetch_open.py       # fetch the open copy of every screened-in paper
```

The harvest runs the same search strings as the wider harvest, limited to articles that OpenAlex
lists as open access, and writes what kind of open access each paper has, its licence and the
address of the open copy to `literature/open_access.csv`. The fetch tries Europe PMC first, then
Springer Nature's open-access interface for its own journals, then the address of the open copy
(a journal, a preprint server or a university repository). Open Elsevier and Wiley papers come
through `fetch_fulltext.py` as before.

A third harvest starts from the full text instead of the title:

```bash
python scripts/harvest_epmc.py     # phrase search inside open-access full texts held by Europe PMC
```

Europe PMC holds open-access papers of publishers whose own sites refuse scripts (ACS, RSC, MDPI),
so every hit of this harvest can be fetched by `fetch_open.py` without a key. The method need not
be named in the title, which finds synthesis papers that characterise their product by
chromatography at critical conditions. It also brings in off-topic papers, which the screen removes.

The wider Crossref harvest can be pointed at other publishers to see what exists there, even
where the full text cannot be fetched:

```bash
python scripts/harvest_wide.py references --prefixes other
python scripts/harvest_wide.py queries --prefixes other
```

Crossref allows an anonymous client about one request per second, so these two runs take about
half an hour together.

Several publishers refuse scripts even for their open-access papers (ACS, RSC, De Gruyter, Taylor
& Francis, and MDPI papers that are not in Europe PMC). The fetch records the refusal and moves
on; it does not work around access checks. Those papers are read by hand or wait for another
route. An open copy in a repository may be the accepted manuscript or a preprint and not the
printed version, and "open" does not always mean free to redistribute, so the cache stays private
for these papers too.

## Mining order

Work from dense sources to sparse ones.

1. **Compilations.** The survey of critical and limiting conditions by Macko and Hunkeler
   (`macko2003liquid`) tabulates hundreds of polymer, column and eluent systems. Each row
   becomes a behaviour record, and each row is followed back to its primary paper for the exact
   composition, temperature and column. This single source should seed most of the critical
   point library.
2. **Monographs.** `pasch1999hplc`, `pasch2013multidimensional` and `glockner1991gradient`
   contain worked methods with full conditions.
3. **Reviews** by technique (`chang2005polymer`, `berek2000coupled`, `radke2014polymer`) for
   their reference lists.
4. **Primary papers** from the harvest queue, screened by polymer class.
5. **Vendor application notes and theses**, which often hold conditions that papers omit.

## Inclusion criteria for screening

Include a paper when all of these hold:

- The analyte is a synthetic polymer or oligomer, or a derivatised natural polymer.
- The separation is interaction-based HPLC, alone or as one dimension of a 2D method.
- Stationary phase, eluent composition and temperature are stated or can be found in the
  supporting information.

Exclude size exclusion only papers, additive and monomer assays, purely theoretical papers, and
papers where the conditions cannot be recovered. Record the reason in `decision_note`.

## Extraction rules

- Every record cites the publication the data was read from. Nothing is entered from memory or
  from general knowledge. A hint without a source goes to `literature/leads/`, not to `data/`.
- Extract only from what you have actually read. A record made from the abstract says so in its
  locator and stays incomplete until the full text has been read.
- One record per distinct set of conditions. A paper with five polymers on one column yields
  several behaviour records and usually one or two methods.
- Copy numbers exactly, then convert units. Keep the original in the observation if converted.
- Never infer. A field the paper does not state is `null`.
- Give a locator for the conditions: page, table, figure or SI section.
- List anything uncertain in `provenance.unverified_fields`.
- Model-assisted extraction is always `draft` until a person has checked it against the paper.

## Copyright

Experimental conditions are facts and can be recorded freely with a citation. Do not copy
figures, chromatograms, tables as images or passages of text from papers. Summarise in your own
words. Do not commit PDFs to the repository.

## Predicting before measuring

Once a few hundred behaviour records exist, they can train simple models, for example critical
composition against polymer and solvent Hansen parameters. Predictions
guide which experiments to run first. They enter the data only with evidence `predicted` and a
reference to the publication that describes the model.
