# Contributing

Everything is a YAML file. A contribution is a new or edited file that passes validation.

One rule comes before all others: every record names where its data came from. That is the
publication it was taken from, with a locator, or the [foundry](foundry.md) run in which it was
measured. The validator rejects records without a source, and references without a DOI or URL.

## Add a method from a paper

1. Check `data/references/`. If the source is missing, copy `templates/reference.template.yaml`
   to `data/references/<key>.yaml` and resolve the DOI to confirm the title.
2. Make sure each polymer, solvent and stationary phase exists. Add missing ones first.
3. Copy `templates/method.template.yaml` to `data/methods/MTH-NNNN.yaml` using the next free number.
4. Fill it in from the paper. Use `null` for anything not stated. Give a locator.
5. Add behaviour records to `data/interactions/<polymer-id>.yaml` for every regime the paper
   demonstrates, for example "fully retained in solvent A" and "elutes in exclusion mode in solvent B".
6. Run the checks below.

## Add a measured result

Work under a foundry work order and follow the [scouting protocol](scouting-protocol.md).
Write a run file from `templates/run.template.yaml`, then add new records with evidence
`in_house` listing the run, or add a validation entry to the published records you tested.

## Checks

```bash
python scripts/validate.py
```

```bash
python scripts/build_pages.py
```

```bash
mkdocs serve
```

The first command must end with `OK: no errors`. The third serves the site locally for a look
at the result.

## Review

A record moves from `draft` to `reviewed` when someone other than the extractor has compared
every value with the source and emptied `provenance.unverified_fields`. The reviewer then signs
it. Do not set the status by hand.

```bash
python scripts/review.py sign int-polystyrene-001 --reviewer "Your name"
```

Two rules are enforced, by the script and again by the validator:

- **The reviewer is not the extractor.** The name is the text before the first comma of
  `provenance.extractor` and `provenance.reviewed_by`, compared without regard to case. A record
  extracted with a language model is therefore reviewed by a person, not by the same model.
- **A review covers the content it was given.** Signing stores a fingerprint of the record in
  `provenance.review_hash`. It covers every field except the status, the review fields and later
  laboratory validations, plus the DOI and URL of each cited reference. If anything else changes,
  the validator reports the review as stale and fails.

After a correction to a reviewed record, review it again and sign again, or set it back to draft:

```bash
python scripts/review.py reopen int-polystyrene-001
```

`python scripts/review.py status` lists every record and method with its review state.

The signature is an attestation kept in the repository, not an authenticated identity. It
records who took responsibility for the check. It cannot prove who typed the command.

## Style

- Plain descriptive sentences in `summary`, `observation` and `pitfalls`. Your own words, no copied text.
- Solvent and polymer names follow the ids already in the tables. Propose new ids in the same style.
- One logical change per pull request: one paper, or one polymer's scouting results.
