No factor adds real signal beyond aging, migration, and the Medicare Advantage, density, and poverty controls: all 12 factors are dropped under the keep rule, and the closest one, manufacturing share of employment, cuts held-out error by 2.1 percent over the controls but only 1.0 percent on its own and fails its 2015-to-2020 replication.

## What was tested

The target is the five-year change (2019 to 2024) in Original Medicare beneficiaries with an evaluation-and-management (E&M) visit, minus the growth the cohort model predicts from aging and past migration. The residual averages -31.75 percentage points with a standard deviation of 11.90 points across 3,078 counties.

The keep rule was declared before the verdicts were read. A factor is kept only if its held-out error beats the intercept-only model by at least 2 percent, and beats the controls-only model by at least 1 percent after the factor is added. Where a 2015-to-2020 replication is available, the factor must also pass 1 percent and keep the sign of its partial correlation.

The controls are the Medicare Advantage participation rate (MA_PRTCPTN_RATE), log population density, and the 2019 poverty rate. The held-out test holds out 10 random whole states in each of 20 rounds, using seed 0. All error figures are mean absolute error in percentage points.

## Results

Correlation is measured on the full sample against the residual, so it is not a held-out number. The four error columns are held-out mean absolute error. Each row uses its own county sample, so compare columns within a row only.

| Factor | Hypothesis | Source | Correlation (full sample) | Error, intercept only | Error, factor only | Error, controls only | Error, controls plus factor | Verdict |
|---|---|---|---|---|---|---|---|---|
| Unhealthy air-quality days share | Bad air drives people to see doctors | EPA AQI annual files | +0.073 | 8.168 | 8.207 | 6.989 | 6.949 | Drop (0.6% gain over controls) |
| Mining share of employment | Mining towns lose or gain patients with boom and bust | Census County Business Patterns | -0.011 | 8.177 | 8.248 | 6.731 | 6.741 | Drop |
| Manufacturing share of employment | Factory towns have older or sicker populations | Census County Business Patterns | -0.181 | 8.535 | 8.446 | 6.763 | 6.621 | Drop (1.0% raw gain, below 2%; replication fails) |
| Agriculture-support share of employment | Rural service sectors shape local care demand | Census County Business Patterns | -0.043 | 8.479 | 8.497 | 6.604 | 6.613 | Drop |
| Construction share of employment | Construction booms bring in working-age residents | Census County Business Patterns | +0.014 | 8.781 | 8.789 | 6.970 | 6.943 | Drop |
| Five-year job growth | Growing jobs bring patients into the area | Census County Business Patterns | -0.026 | 8.795 | 8.814 | 6.953 | 6.933 | Drop |
| Hospital closures in neighbouring counties, 2015-2019 | Nearby closures push patients across county lines | CMS Provider of Services (POS) termination codes | -0.038 | 8.831 | 8.847 | 6.981 | 6.988 | Drop |
| Hospital closures in own county, 2015-2019 | Local closures reduce access and visits | CMS Provider of Services (POS) termination codes | -0.008 | 8.831 | 8.836 | 6.981 | 6.963 | Drop |
| Dialysis stations per 100k | Dialysis capacity brings in patients who need regular care | CMS Dialysis Facility Reports | -0.249 | 8.104 | 7.769 | 6.657 | 6.662 | Drop (4.1% raw gain disappears after controls) |
| Dialysis stations added per 100k | Recent expansion signals growing demand | CMS Dialysis Facility Reports | +0.009 | 8.160 | 8.176 | 6.697 | 6.713 | Drop |
| Drug poisoning death rate | Substance-use burden raises contact with care | CDC drug poisoning county estimates | -0.241 | 8.820 | 8.718 | 6.980 | 6.963 | Drop (1.2% raw gain, below 2%) |
| Veterans per 1,000 residents | Veterans use VA and Medicare care differently | VA VetPop 2023 | +0.108 | 8.834 | 8.821 | 7.001 | 7.018 | Drop |

The per-factor source URLs are in results/factors.json under source_url.

## Sensitivity check (added after the primary test, not pre-declared)

The Medicare Advantage shift mechanically lowers the Original Medicare count. To test whether the verdicts depend on that, the target was rescaled to E&M users per Original Medicare beneficiary, applied to all Medicare beneficiaries. This assumes Medicare Advantage enrollees use E&M care at the Original Medicare rate, which is an assumption. On this target, no factor beats the controls by 1 percent. The best is veterans, at 0.8 percent. The residual mean is -10.07 with a standard deviation of 6.77, and the residual correlates -0.274 with the Medicare Advantage share. Dropping the Medicare Advantage control changes no verdict.

Secondary targets (inpatient and emergency visits) were also run and are stored in results/factors.json under secondary_targets. Verdicts come from the primary E&M target only, so these secondary runs were not used to decide anything.

## What failed to download or could not be used

- The Census American Community Survey API returned "Missing Key". No ACS fallback was used, so no education or income measure was tested.
- The VetPop file is dated 9/30/2023, not the start year. The veterans factor is therefore measured after the start year.
- The CDC county drug-poisoning files from before 2020 were not obtained, so the replication runs only on the 2020 release.
- No county-level chronic-condition file was found. The target is therefore a general E&M visit count, not a condition-specific count, and the specialty labels in the JSON are interpretive only.
- The Sheps rural hospital closure list has no FIPS codes. It was matched by name, and only 33 of its 65 names matched. The POS-based closure count (283 hospitals with code 01 terminations, open in 2014) is broader than the Sheps list, so the closure factors are not directly comparable to Sheps.
- The Medicare Advantage enrollment file was replaced by the Geographic Variation participation rate.
- The 2015 dialysis facility list was not available.
- The fetch script (analysis/factors_fetch.py) has not been written yet. The source files were downloaded by hand into data-raw/factors/, so the analysis scripts run end to end from that folder, but the downloads themselves are not yet scripted.

## Files

- Results: results/factors.json (county_signals is empty because no factor was kept).
- Full run output: results/factors_run_output.txt.
- Scripts: analysis/factors_common.py (loaders and held-out test) and analysis/factors_run.py (factor builders, tests, and writer). Run with `python -I analysis/factors_run.py` from the project root (about 1 minute 40 seconds).
- Source data: data-raw/factors/.
