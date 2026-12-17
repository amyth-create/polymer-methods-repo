# Polymer HPLC Methods Library

An open, citable collection of **HPLC separation methods for synthetic polymers** and of the
underlying **polymer, solvent and stationary phase behaviour** that makes those methods work.

Method development for polymer HPLC usually starts from nothing: which column, which weak and
strong solvent, where the critical point lies. The answers exist, scattered over forty years of
papers, books and application notes. This library collects them in one structured place and marks
what is still missing so that it can be measured.

!!! note "The rule of this repository"
    Every record is linked to where its data came from: the publication it was taken from, with
    a page, table or figure locator, or the foundry run in which it was measured, with raw data
    on file. Values without a source are not entered.

## What is in it

| Section | What you find |
| --- | --- |
| [Polymers](polymers/index.md) | One page per polymer: every published elution behaviour record, ordered by date of publication, each with its source. Linked methods follow. |
| [Methods](methods/index.md) | Complete single-source methods: column, eluents, gradient, temperature, sample preparation, detection. |
| [Solvents](reference/solvents.md) | The solvents used in the records. Hansen parameters and physical constants are added only with a cited source. |
| [Stationary phases](reference/stationary-phases.md) | The surface chemistries used in polymer HPLC. |
| [Coverage and gaps](coverage.md) | The polymer by stationary phase matrix. Empty cells are the work list. |
| [Data foundry](foundry/index.md) | The production system that fills the tables: backlog, work orders, laboratory runs. |
| [Literature queue](literature.md) | Papers found by the harvest, with their screening decision. |
| [Methodology](methodology/data-model.md) | Data model, literature mining pipeline, in-house scouting protocol, how to contribute. |

## Scope

In scope are interaction-based HPLC separations of polymers: solvent gradient elution
(adsorption and precipitation mechanisms), chromatography at critical conditions, isocratic
adsorption, temperature gradient interaction chromatography, limiting-conditions methods and
two-dimensional separations that include one of these.

Stand-alone size exclusion chromatography is out of scope for now. It appears only as the
`exclusion` regime in the behaviour records and as the second dimension of two-dimensional
methods. Analysis of additives and residual monomers in polymers is also out of scope.

## How to use it as a starting point

1. Open the polymer page and read the behaviour records.
2. Look for a stationary phase on which the polymer has both a record where it elutes
   (`exclusion` or `not_retained`) and a record where it is held (`adsorption` or
   `full_retention`). The two eluents are your gradient end points.
3. If a `critical` record is listed, use it for end-group or block analysis, and re-determine
   the exact composition on your own column.
4. If a complete method exists, start from it. Follow the source link to the paper.

## Trust levels

Every record names its source and carries a **curation status**. `draft` means nobody has yet
checked it line by line against the source. `reviewed` means a second person has. `replicated`
means a contributor reproduced it in the laboratory. See the [vocabulary](reference/vocabulary.md).

## Licence

The library is licensed under the [Creative Commons Attribution 4.0 International
licence](https://creativecommons.org/licenses/by/4.0/). You may copy, change and redistribute it,
also commercially, if you give credit: *Polymer HPLC Methods Library,
<https://github.com/amyth-create/polymer-methods-repo>, CC BY 4.0*. When you use a value, cite
the original publication named on the entry as well.

## Inspiration

This library is modelled on the **Wiki of Open Polymer Data**, an open reference for polymer
families, published under the GitHub account `bsavoie` and built by research agents from
publicly readable literature. Its own pages name the maintainer only as Brett.

> Wiki of Open Polymer Data. Site: <https://bsavoie.github.io/wiki-of-open-polymer-data/>.
> Repository: <https://github.com/bsavoie/wiki-of-open-polymer-data> (publication snapshot
> schema `wop-publication-snapshot-v2`). Accessed 19 November 2026.

The project gives no preferred citation, so the site, the repository and the access date are
cited here. Its code is licensed Apache-2.0, its original data CC0 and its original prose
CC BY 4.0.

Taken from it: one structured entry per polymer with a stable id, a source attached to every
statement, a validator that rejects unsourced content, visible review states, and a static site
generated from the data. Different here: the subject is HPLC separation behaviour and methods,
records come from the primary chromatography literature, and a laboratory line measures what the
literature does not report. No content of the Wiki of Open Polymer Data is reproduced.
