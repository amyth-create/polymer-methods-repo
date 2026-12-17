# In-house scouting protocol

This protocol fills gaps on the [coverage page](../coverage.md) in a way that makes results from
different laboratories comparable. It is a first version and should be revised after the first
few polymers have been run through it.

This is the protocol of the experimental line of the [data foundry](foundry.md). Each session
is written up as a run file in `foundry/runs/`, under a `develop` or `replicate` work order.
The run file, with its raw data location, is the source of every record measured in it.
Records enter `data/` with evidence `in_house` and list the run under `runs`.

## Fixed panel

Using the same panel everywhere is what makes the library comparable.

| Item | Proposal for version 1 |
| --- | --- |
| Stationary phases | Bare silica and C18 on the same base silica. Porous graphitic carbon for polyolefins. |
| Column format | 150 × 4.6 mm, 5 µm, pore size 100 to 300 Å. Record brand, lot and pore size. |
| Normal-phase solvent series | n-heptane, toluene, dichloromethane, chloroform, ethyl acetate, THF, acetone, acetonitrile, methanol |
| Reversed-phase solvent series | water, methanol, acetonitrile, acetone, THF, dichloromethane |
| Molar masses | At least three narrow samples spanning a decade or more, for example about 5, 50 and 500 kg/mol |
| Temperature | 25 °C controlled to ±0.5 °C for scouting, ±0.1 °C for critical points |
| Detection | ELSD or CAD for gradients, RI for isocratic work |

## Step 1. Solubility screen

Test each solvent of the panel at 10 mg/mL (1 mg/mL above 500 kg/mol) at 25 °C, then at 60 °C if
it does not dissolve. Classify as `good`, `theta`, `poor` or `nonsolvent`.
Output: the `solubility` list of the polymer file.

Optional and valuable: titrate a solution in a good solvent with each non-solvent to the cloud
point and note the composition. This predicts where precipitation limits a gradient.

## Step 2. Single-solvent regime on each column

For every solvent that dissolves the polymer, inject the three molar masses isocratically.
Inject the same samples with the column replaced by a union to obtain the reference peak area.

| Observation | Regime to record |
| --- | --- |
| Elutes before the solvent peak, higher molar mass first | `exclusion` |
| All molar masses co-elute near the solvent peak | `critical` |
| Elutes after the solvent peak, higher molar mass later | `adsorption` |
| No peak, or recovery below about 80 % | `full_retention` |

Output: one behaviour record per solvent and column. Always record recovery.

## Step 3. Critical composition

Choose one desorption-promoting and one adsorption-promoting solvent for the column from step 2.

1. Run isocratic mixtures in 10 % steps with the three molar masses. Find the interval where the
   elution order inverts.
2. Narrow in 2 % steps, then 0.5 % steps.
3. Prepare the final eluents by weight and report both weight and volume percent.
4. The critical composition is where retention is independent of molar mass. Report the
   composition, temperature, column and the molar mass range that still co-elutes with full
   recovery.

Output: one behaviour record with regime `critical`. Recovery often drops for high molar mass
near the critical point, so state the highest molar mass that was recovered.

## Step 4. Gradient scouting

Run a linear gradient from the adsorption-promoting solvent (or non-solvent) to the
desorption-promoting solvent in 20 column volumes. Measure the dwell volume of the instrument
and report it.

For each molar mass report the eluent composition at the column outlet at the moment of
elution. Elution composition that levels off with molar mass indicates an adsorption mechanism
near the critical composition. Elution composition that tracks the cloud point indicates
precipitation and redissolution.

Check for a breakthrough peak at the void time, which appears when the sample solvent is a
strong eluent. Reduce injection volume or dissolve in a weaker solvent.

Output: one method record with mode `gradient_adsorption` or `gradient_precipitation`.

## Reporting

- Write one run file per session from `templates/run.template.yaml`. State column lot, eluent
  grades, samples and every deviation.
- Store the raw chromatograms where the run file says they are. An open repository that issues a
  DOI is preferred.
- Enter new records with evidence `in_house` and the run under `runs`. For a replicate run, add
  a validation entry with the outcome to each record and method that was tested.
- Note water content of normal-phase eluents and stabilisers in THF and chloroform. Both shift
  retention on silica.
