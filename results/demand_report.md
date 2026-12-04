# Where will specialist demand come from? Need momentum, tested

## The headline finding
**The counties that will need more specialists in five years are mostly not the counties that are short today.** By 2029 the US should have about 2.6 million more adults with heart disease or stroke, purely because people age and move, with disease rates held at today's levels. Of those extra patients, 40% live in counties that have enough cardiologists today, and 42% live in just 100 counties (led by fast-growing retiree and suburban counties such as Clark County, Nevada; Gwinnett County, Georgia; and Polk and Pasco counties in Florida). How fast a county's patients grow has essentially no relationship with how well covered it is today (correlation 0.05). A map of today's gaps and a map of tomorrow's growth are two different maps.

This rests on one measured result and one derived step:
- **Measured:** the population forecast behind it was backtested against real Medicare enrollment counts and beat trend-based forecasts out of time (details below).
- **Derived, not backtested:** turning population into patients uses national disease rates by age group from the CDC's National Health Interview Survey. There is no independent county-level count of patients by condition to test that step against.

## Why patient counts move when disease rates do not
Earlier work on this project showed that county disease *rates* barely change from year to year, and nothing beat "same as last year". Patient *counts* do change, for two reasons: people age into the high-risk years, and people move. A county's count of heart patients can rise 20% while its heart disease rate stays flat.

## The backtest
- **Target:** the percentage change in each county's Medicare beneficiaries over five years, from the CMS Medicare Monthly Enrollment file. These are real enrollment counts, not modeled estimates.
- **Main test, out of time:** fit on 2015 to 2020, then predict 2020 to 2025 for 3,078 counties, using only information available in 2020. This window includes COVID deaths among older adults, so it is a hard test.
- **Second test:** predict 2019 to 2024 with whole states held out (10 folds), so no county is predicted by a model that saw its neighbors.
- **Error measure:** the mean absolute error, in percentage points of five-year growth. Lower is better.

### The model that won
Each county's population, in 5-year age groups, is aged forward five years using that county's own record from the previous five years of how each age group changed: deaths, and also people of that age moving in or out. Demographers call this the Hamilton-Perry method. Small counties are pulled toward national ratios so a handful of movers cannot swing them. The county's Medicare count then grows with its projected 65-and-over population (disabled beneficiaries under 65 are held flat), plus one national adjustment fitted on the earlier period.

| Out-of-time test, 2020 to 2025 (3,078 counties) | Mean error (points) | Error weighted by size | R² |
|---|---|---|---|
| No growth | 8.69 | 10.74 | −1.47 |
| Repeat the last five years' growth | 5.26 | 3.86 | −0.30 |
| Best trend model (past 65+ growth, fitted on 2015 to 2020) | 4.56 | 3.26 | 0.13 |
| **Cohort model (aging plus each county's age-specific migration)** | **3.54** | **2.52** | **0.36** |

- That is **22% less error than the best trend model, and 33% less than repeating the last five years.** The cohort model was closer for 68% of counties. It won for small, medium and large counties alike (large counties: 2.57 against 3.58).
- **Held-out states, 2019 to 2024:** 3.24 against 3.68 for fitted past growth (R² 0.47 against 0.35).
- **Same test on Census 65+ counts, 2015 to 2020:** 2.35 against 3.83 for past growth (R² 0.80 against 0.55), with no fitting at all.
- **Stale ratios still work.** The live 2029 forecast has to use 2015 to 2020 county ratios, because the Census reset its population base in 2020. I tested the same staleness on 2019 to 2024 (ratios from 2010 to 2015): the error was 3.85 against 5.06 for repeating past growth.
- **Shrinkage setting.** The setting that pulls small counties toward national ratios was fixed at 400 people before testing. Values of 100 and 1,600 give 3.44 and 3.80, so the result does not depend on that choice.

## Each variable tested
| Variable | Why it should matter | Result | Kept? |
|---|---|---|---|
| **Share of residents aged 55 to 64** (Isaac's starting hypothesis) | They turn 65 within ten years | Correlation with Medicare growth 2019 to 2024: **−0.08**. Counties with many people in their late 50s and early 60s tend to be older rural counties that are also losing older residents to death and moving away. | Dropped as a standalone signal |
| **Aging alone, at national rates** | Who turns 65, minus who dies | Out of time 5.30, which does not beat repeating past growth (5.26). On its own it is not enough. | Dropped on its own |
| **Aging plus each county's age-specific migration** (Hamilton-Perry) | Retirees flow to the same places year after year, and young adults leave the same places | Out of time 3.54, the best of everything tested (see table). This is the variable that carries the result. | **Kept** |
| **Total net migration** (Census components of change) | More people moving in means more patients | With states held out (2019 to 2024), adding it to the cohort model cuts error slightly, from 3.24 to 3.18. Out of time it raises error from 3.54 to 3.82. | Dropped |
| **Building permits per resident** (Census Building Permits Survey) | New housing comes before new residents | Correlation with growth is fairly strong (0.58). With states held out, adding it to the cohort model cuts error slightly, from 3.24 to 3.19. Out of time it raises error from 3.54 to 3.86. It mostly repeats what the migration history already says, and the 2021 to 2022 permit boom did not carry forward. | Dropped |
| **Recent two-year enrollment momentum** | Short-run trend | Weak out of time (R² −0.58 on its own) | Dropped |
| **Insurance coverage: Medicaid expansion** (second demand source) | Newly insured people use more care | See the next section: there is no measurable coverage difference to build a forecast on | Dropped |

## Second demand source: insurance coverage (Medicaid expansion)
- **Idea:** Newly insured adults see doctors more. Five states expanded Medicaid in 2020 to 2021 (Idaho, Utah, Nebraska, Oklahoma, Missouri). If coverage drives demand, those states should show a bigger fall in uninsured adults and a bigger rise in check-ups than the ten states that never expanded.
- **Test:** a difference-in-differences on CDC PLACES state averages, comparing the 2019 survey year (2021 release) with the 2023 survey year (2025 release). Significance comes from a permutation test that tries all 3,003 ways of labeling 5 of the 15 states as "expanded".
- **Result:**
  - The uninsured rate fell by about 8 points in *both* groups. The extra fall in expansion states was only −0.12 points (p = 0.92). Pandemic-era continuous Medicaid enrollment and larger marketplace subsidies cut uninsurance everywhere, which swamps the expansion effect in this data.
  - Routine check-ups rose 1.5 points more in expansion states (p = 0.016). However, without a difference in coverage, that cannot be credited to insurance. The expansion states are mostly Mountain West and Plains states, and the never-expanded states are mostly in the South, so a regional difference could explain it.
- **Verdict:** dropped as a forecasting variable. It is also a warning: the 2023 to 2024 Medicaid "unwinding" removed many people from coverage, so coverage-driven demand may be falling, not rising. The data here cannot measure that yet.

## What the 2029 projection says (derived from the validated model)
- **People 65 and over:** US +13.1% from 2024 to 2029. 65 counties will grow by 25% or more, and 33 will shrink.
- **Patients by specialty, at today's age-specific rates:**
  - Heart disease and stroke: +10.0%
  - Cancer: +8.7%
  - Diabetes: +6.0%
  - Lung disease: +4.6%
  - All adults (primary care): +3.5%
  - Depression: +2.8%. Depression is more common at younger ages, so aging slightly slows its growth.
- **Supply over the same period:** retirements by 2031, with no replacements, cut cardiologists by 31%, pulmonologists by 25%, psychiatrists by 26%, endocrinologists by 22%, and primary care clinicians by 20%.
- **Double squeeze:** 35 counties (9.2 million adults) face at least 15% more heart patients *and* the likely retirement of at least a third of their cardiologists. They are led by Clark County, Nevada; Gwinnett County, Georgia; Polk County, Florida; Montgomery County, Texas; and Pasco County, Florida.
- **Counties below half of need:** counting patient growth adds 47 counties that fall below half the cardiologists they need by 2029, beyond those that fall below from retirements alone (2,181 in total, against 1,775 today). This number is small because growth piles up in places that start with good coverage. That is the headline finding seen from another side. These counts include counties whose need is under one cardiologist. Counting only counties that need at least one, as the page does, gives 1,274 today, 1,618 after retirements and 1,661 with growth (43 added by growth).

## The Canyon County, Idaho check
- **The claim holds.** The NPI registry query returns one endocrinologist with a Nampa practice address (4400 E Flamingo Ave, ZIP 83687, which is in Canyon County). His primary specialty is "Internal Medicine, Endocrinology, Diabetes & Metabolism", and the record was last updated on 2026-07-13.
- **His NPI does not appear in the Medicare specialist file** under any specialist code, so the map's "0" means zero *Medicare-enrolled* endocrinologists, not zero endocrinologists.
- **What I could not check:** whether he is listed in the full Medicare file under a non-specialist code such as internal medicine. That file is not on disk, and the CMS clinician API refuses scripted requests.
- **Statewide, the gap is large.** The NPI registry lists 22 endocrinologists practicing in Idaho, against 13 in the Medicare file (12 are in both). The Medicare-only count may understate Idaho's endocrinologists by about 40%. The NPI registry also keeps some clinicians who no longer practice, so the true gap is likely somewhat smaller.

## Measured versus believed
- **Measured (backtested against real counts):**
  - Five-year growth in Medicare beneficiaries and 65+ residents, by county.
  - Every "kept" and "dropped" verdict above.
- **Believed (derived, not independently testable here):**
  - Patients by specialty in 2029. This step assumes national disease rates by age apply in each county, scaled to that county's current rate.
  - Stroke borrows the age pattern of coronary heart disease, because the survey table has no stroke row.
  - Nephrology uses diabetes, as on the page.
  - Supply in 5 years comes from the page's existing retirement model.
  - A county with enough cardiologists today is judged against the national average number of specialists per patient, not an ideal.
- **Not tested, and why:** comparing the projected patient growth with CDC PLACES patient counts would be circular, because PLACES builds its county estimates partly from the same Census age data.

## Files
- `analysis/demand_common.py`: shared loaders and the cohort projection.
- `analysis/demand_fetch.py`: downloads the public inputs.
- `analysis/demand_backtest.py`: every backtest above.
- `analysis/demand_project.py`: the 2029 projection; writes `extra.json`.
- `analysis/demand_insurance.py`: the Medicaid test.
- `results/demand_backtest.json`, `results/demand_insurance.json`, `results/extra.json`, and the `results/demand_*_output.txt` run logs.
- **Data sources:**
  - Census population estimates, Vintage 2020 and Vintage 2024, by county and 5-year age group, plus components of change.
  - Census Building Permits Survey.
  - CMS Medicare Monthly Enrollment (August 2026 release).
  - CDC National Health Interview Survey adult summary statistics.
  - CDC PLACES 2021 and 2025 releases.
