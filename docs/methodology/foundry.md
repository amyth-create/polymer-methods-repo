# The data foundry

The foundry is the production system that fills the repository. Records are not typed in ad
hoc. Each one leaves the foundry through a defined station, with its source attached.

It has two lines. The **literature line** turns published papers into records. The
**experimental line** tests published records in the laboratory and creates new records where
the tables have gaps. Both lines are driven by the same thing: the difference between what the
tables hold and what they should hold.

## The two lines

```
                 LITERATURE LINE                               EXPERIMENTAL LINE

 harvest ─► screen ─► register ─► extract ─► review ──┬──►  replicate ──► validated record
 (queue)   (queue)  (references)  (draft)  (reviewed) │     (run)         (replicated)
                                                      │
                          gaps on the coverage page ──┴──►  develop ────► new record
                          leads as hypotheses               (run)         (in_house)
```

| Station | Input | Output | Record of the work |
| --- | --- | --- | --- |
| Harvest | Search strings | Candidate papers | `literature/queue.csv` |
| Screen | Title and abstract | Decision with reason | `literature/queue.csv` |
| Register | Screened-in paper | Reference with verified DOI | `data/references/` |
| Extract | Full text | Draft records and methods citing the paper | `data/`, an `extract` work order |
| Review | Draft and its source | Status `reviewed` | A `review` work order |
| Replicate | A reviewed published record or method | Validation entry with an outcome | A `replicate` work order and a run |
| Develop | A gap, optionally a hypothesis | New record or method with evidence `in_house` | A `develop` work order and a run |

## Work orders

A work order is one unit of work, in `foundry/work_orders/WO-NNNN.yaml`. It names its targets,
states what done looks like, and lists what it depends on. Four types exist: `extract` and
`review` on the literature line, `replicate` and `develop` on the experimental line.

A work order is planning information. It may contain a **hypothesis**, which is an expected
outcome used to plan an experiment. A hypothesis is never copied into a record. The leads in
`literature/leads/` are a stock of such hypotheses.

The backlog is not a list someone maintains. It is computed from the repository:

```bash
python scripts/foundry.py
```

It counts sources not yet mined, drafts not yet reviewed, published records no run has
confirmed, and polymer and stationary phase combinations with no record. Open a work order for
the items you decide to take on:

```bash
python scripts/foundry.py new replicate "Replicate the critical conditions of polystyrene on C18"
```

## Runs

A run is one experimental session on one column, in `foundry/runs/RUN-NNNN.yaml`. It states the
instrument, the column with its lot, the eluents with grade and stabiliser, the samples with
supplier and molar mass, the temperature, every deviation from the plan, and where the raw data
is. A run file is written only for work that was carried out, and a run without retrievable raw
data cannot be a source.

Runs follow the [scouting protocol](scouting-protocol.md) so that results from different
columns and laboratories stay comparable.

## How results enter the tables

**Validating a published record.** The record stays as it was extracted, with its publication
as the source. The run is attached under `validations` with one of three outcomes.

| Outcome | Meaning | Effect on the record |
| --- | --- | --- |
| `confirmed` | Reproduced within the tolerance stated in the run | Status may become `replicated` |
| `confirmed_with_shift` | Same behaviour, but a condition had to be moved. The note says by how much | Status may become `replicated`. The measured value goes into a new in-house record |
| `not_reproduced` | Could not be reproduced. The note says what was seen | Status unchanged. The record is flagged on the site |

A published value is never overwritten with a measured one. If the foundry finds a critical
composition two percent away from the published one, the published record keeps its number and
gains a validation, and the measured number becomes its own record. Both stay visible, side by
side, in date order.

**Creating a new record.** The record is entered with evidence `in_house` and lists the run
under `runs`. That run is its source, in the same way a paper is the source of an extracted
record. When the results are later published, the publication is added under `references`.

## The source rule

Every record names where its data came from. That is either the publication it was taken from,
or the foundry run in which it was measured. The validator enforces this:

- A record with any evidence other than `in_house` must cite a publication with a DOI or URL.
- A record with evidence `in_house` must list at least one existing run.
- A validation must point at a replicate run that names the record among its targets, and a run
  cannot validate a record it produced.
- Status `replicated` requires a validation with a confirming outcome.
- A finished replicate or develop order must list the runs it produced.

## Priorities

1. **Mine before measuring.** A gap that a paper can fill is cheaper to fill from the paper.
2. **Replicate what many will use.** Methods for common polymers first, and critical points
   before single-solvent regimes, because critical points move most between columns.
3. **Develop where nothing is published.** Only after a search of the literature queue has come
   back empty for that polymer and stationary phase.
4. **Commission first.** The first develop order runs a well documented polymer. Comparing its
   results with published values gives the tolerance for later replicate orders.
