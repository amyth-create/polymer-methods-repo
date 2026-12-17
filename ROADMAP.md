# Roadmap

Literature first, laboratory second, prediction third.

Standing rule: every record names where its data came from, a publication or a foundry run.
Nothing is entered from memory. Hints without a source go to `literature/leads/`.

The work itself is planned in the data foundry. This roadmap gives the direction. The current
backlog and the open work orders are on the foundry page of the site, or from
`python scripts/foundry.py`.

## Phase 0. Foundation (done)

- [x] Data model with two layers: behaviour records and methods
- [x] Schemas, controlled vocabulary, validator that enforces a reference on every record
- [x] Static site generated from the data, with coverage and literature queue pages
- [x] Twelve references with DOIs verified against Crossref
- [x] Harvest script, screening queue and extraction prompt
- [x] First sourced method `MTH-0001` and four behaviour records, from the abstract of `macko2009separation`
- [x] First screen of the 443 harvested candidates, from titles only
- [x] Data foundry: work orders, runs, validation links on records, computed backlog, dashboard
- [x] First five work orders, `WO-0001` to `WO-0005`

## Phase 1. Reference tables

Goal: the tables every later record depends on are complete and cited.

- [ ] Solvent table filled from primary sources, one cited source per property (Hansen
      parameters, boiling point, viscosity, refractive index, UV cutoff, CAS number).
- [ ] Polymer list of the 50 most common homopolymers with identity and class, and solubility
      entries each cited.
- [ ] Decide how to represent copolymers: composition range, comonomer entries, tacticity.
- [x] Choose licence and publish the repository. CC BY 4.0, public on GitHub since 17 December 2026.

## Phase 2. Mining wave 1: compilations and monographs

Goal: a first sourced critical point and gradient system for every common polymer.

- [ ] Obtain the full text of `macko2009separation` and complete `MTH-0001`: column, gradient
      programme, flow, sample preparation, detection.
- [ ] Mine the survey of critical and limiting conditions (`macko2003liquid`) row by row into
      behaviour records, following each row to its primary paper.
- [ ] Mine worked methods from `pasch1999hplc`, `pasch2013multidimensional`, `glockner1991gradient`
      and the 1987 monograph whose result chapters are in the queue.
- [ ] Resolve the leads in `literature/leads/unsourced_seed_values.yaml` as their sources turn up.
- [ ] Run one pilot of model-assisted extraction on ten papers and measure the error rate
      against manual extraction before scaling it up.

## Phase 3. Mining wave 2: primary literature

- [ ] Read the abstracts of the 138 title-level includes and the 22 undecided candidates.
- [ ] Register each confirmed paper under `data/references/` and extract it.
- [ ] Extract by family: critical conditions, limiting conditions, gradient elution of
      copolymers, temperature gradient, high-temperature polyolefins, two-dimensional.
- [ ] Run the harvest per polymer name to widen the queue.
- [ ] Add vendor application notes and open theses.
- [ ] Second-person review of every record. Track the reviewed fraction on the coverage page.

## Phase 4. Run the experimental line of the foundry

- [ ] Agree the fixed column and solvent panel of the scouting protocol.
- [ ] Decide where raw data lives, so that every run file can point at it.
- [ ] Commission the line with polystyrene (`WO-0005`) and compare with the published values
      from `WO-0004`. This gives the tolerance for replicate orders.
- [ ] Replicate reviewed published methods, most used polymers first, and record the outcome
      on each record.
- [ ] Develop new records for the gaps on the coverage page that the literature cannot fill.
- [ ] Publish each batch of runs with raw chromatograms as a dataset with a DOI and add it as a
      reference to the records.

## Phase 5. Use the data

- [ ] Search and filter on the site by polymer class, mode, stationary phase and detector.
- [ ] A "suggest a starting point" page: pick a polymer, get ranked column and solvent pairs.
- [ ] Models that predict regime and critical composition from polymer and solvent parameters.
- [ ] Versioned releases with a DOI, and a data paper.

## Decisions to take early

1. Licence for data and code. Decided on 17 December 2026: CC BY 4.0 for the whole repository.
2. Who reviews. A draft only becomes useful once a second person has checked it.
3. How to get full texts. Most sources are behind a paywall, and abstracts rarely give
   column, gradient and detection details.
4. How strict to be about copolymer identity, since composition changes retention.
5. Whether stand-alone size exclusion methods should be added later as their own section.
