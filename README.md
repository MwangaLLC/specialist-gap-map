# Specialist Gap Map

**Where America is short on specialists, and why.** Daentra Healthcare Data Hackathon, Isaac Wilks (individual).

Live: https://app.mwangapartners.com/hackathon/ · Code: https://github.com/MwangaLLC/specialist-gap-map

Smoking, high blood pressure, inactivity and lack of insurance explain about 9 in 10 of the differences between US counties in heart disease, COPD and diabetes. We turn those rates into the number of specialists each county needs, count who is actually there, look five years ahead, and show where to recruit. Seven specialties, every county.

The page has three chapters:
1. **Today.** 435 counties need at least one endocrinologist and have none who bills Medicare: 36 million adults. For psychiatry the number is 919 counties.
2. **Five years out.** About 1 in 3 cardiologists are likely to retire by 2031. If they aren't replaced, 344 more counties fall below half the cardiologists they need (1,274 to 1,618). Patient growth lands somewhere else: of about 2.6 million more heart-disease and stroke cases by 2029, 40% are in counties with enough cardiologists today (correlation between growth and today's coverage: 0.05). 35 counties face a double squeeze: more patients and a third of their cardiologists retiring.
3. **How to fix it.** Medical schools whose graduates already choose each state (University of Washington psychiatry graduates practice in Idaho at 16 times the national rate), and 1,275 towns where every Medicare specialist of a type is likely 65 or older.

## How it works
1. **Identifiers → disease.** A regression with sign constraints links 8 CDC PLACES identifiers, plus exercise access, food environment and PM2.5, to county disease rates. Age, rurality and income are controls. Validation holds out whole states.
2. **Disease → need.** Need = county adults with the related condition × the national average of specialists per patient.
3. **Supply.** Every distinct Medicare-enrolled clinician (CMS, Nov 2026), placed in a county by practice ZIP.
4. **In 5 years: retirements.** Supply minus expected retirements. A clinician's retirement probability comes from their graduation year, using a median clinical retirement age of 64.9 with an interquartile range of 61.4–68.3 (Ann Fam Med 2016).
5. **In 5 years: patients.** Each county's adults are aged forward to 2029 with its own record of who moves in and out (a cohort model), then turned into patients with national disease rates by age, scaled to the county's current rate. The population step is backtested; the patient step is derived.
6. **Where to recruit.** For specialists who graduated in 2005 or later, a school's lift is the share of its graduates practicing in a state divided by that state's share of all graduates (at least 3 graduates in the state, 15 nationally).
7. **About to go dark.** Towns where every Medicare-billing specialist of a type finished medical school by 1986.

## Validation (honest)
| Test | Result |
|---|---|
| Disease rates, held-out states (R²) | Heart disease 0.94, diabetes 0.91, COPD 0.90, stroke 0.87, cancer 0.83, asthma 0.22, depression fails |
| Medicare hospital stays per 1,000 (claims), held-out states | R² 0.15 → 0.31 with identifiers |
| Preventable admissions, state level (claims) | Correct direction (r = 0.31–0.53), weak out-of-sample |
| Forecast next year's disease rates | No method beat "same as last year" (backtests 2021–2023) |
| Risk factors as a leading indicator of disease change | Fails out-of-time; not used |
| Five-year population forecast vs real Medicare enrollment (fit 2015–2020, predict 2020–2025) | 22% less error than the best trend forecast; closer for 68% of counties |
| Fast-food restaurants per resident | Adds nothing beyond survey risk factors (diabetes R² 0.901 → 0.899); dropped |
| 12 more patient-growth drivers vs the change in Medicare patients with any office visit (air quality, industry mix, job growth, hospital closures, dialysis, overdoses, veterans) | None kept; closest was manufacturing, 1.0% less error on its own against a 2% rule. A general visit count, not by condition; source files downloaded by hand (results/factors_report.md) |

## Files
- `site/index.html`: the dashboard. A single self-contained file that embeds the data and map shapes and loads d3 and topojson from cdnjs. Built by `python analysis/build_site.py` from `analysis/site_template.html` and `results/extra.json`.
- `index.html`: the original one-chapter page as first submitted.
- `analysis/`: build_county.py, build_map_data.py (need, supply, drivers, what-if, retirements), model_p2.py, claims_county.py, state_valid.py, forecast.py, leading.py.
- `results/`: validation outputs and backtest reports.

## Data (public, aggregated; no patient records)
CDC PLACES county data (data years 2019–2023) · County Health Rankings 2025 · CMS Doctors and Clinicians National Downloadable File · CMS Medicare Geographic Variation (2024) · Census ZCTA–county relationship file and zip2fips.

## Limits
- Need uses the national average per patient, not an ideal.
- Supply counts only Medicare-enrolled clinicians, at their first listed address. Psychiatry is likely overstated as a gap because many psychiatrists opt out of Medicare.
- Patients cross county lines.
- Kentucky and Pennsylvania use 2022 data. Connecticut's counties changed, so it is shown at the state level only.
- Nephrology need uses diabetes as a proxy.

## Prior work
HRSA Health Workforce Simulation Model (federal; national and state views). Sg2 Impact of Change (commercial service-line forecasts). This project adds a free, county-level, explainable view with a what-if tool and a retirement outlook, validated against claims.
