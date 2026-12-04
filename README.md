# Specialist Gap Map

**Where America is short on specialists, and why.** Daentra Healthcare Data Hackathon, Isaac Wilks (individual).

Live: https://app.mwangapartners.com/hackathon/

Smoking, high blood pressure, inactivity and lack of insurance explain about 9 in 10 of the differences between US counties in heart disease, COPD and diabetes. We turn those rates into the number of specialists each county needs, then count who is actually there, for 7 specialties in every county.

- 435 counties need at least one endocrinologist and have none: 36 million adults. For psychiatry the number is 919 counties.
- About 1 in 3 cardiologists and 1 in 4 pulmonologists and psychiatrists are likely to retire by 2031. If they aren't replaced, 361 more counties fall below half the cardiologists they need.

## How it works
1. **Identifiers → disease.** A regression with sign constraints links 8 CDC PLACES identifiers, plus exercise access, food environment and PM2.5, to county disease rates. Age, rurality and income are controls. Validation holds out whole states.
2. **Disease → need.** Need = county adults with the related condition × the national average of specialists per patient.
3. **Supply.** Every distinct Medicare-enrolled clinician (CMS, Nov 2026), placed in a county by practice ZIP.
4. **In 5 years.** Supply minus expected retirements. A clinician's retirement probability comes from their graduation year, using a median clinical retirement age of 64.9 with an interquartile range of 61.4–68.3 (Ann Fam Med 2016).

## Validation (honest)
| Test | Result |
|---|---|
| Disease rates, held-out states (R²) | Heart disease 0.94, diabetes 0.91, COPD 0.90, stroke 0.87, cancer 0.83, asthma 0.22, depression fails |
| Medicare hospital stays per 1,000 (claims), held-out states | R² 0.15 → 0.31 with identifiers |
| Preventable admissions, state level (claims) | Correct direction (r = 0.31–0.53), weak out-of-sample |
| Forecast next year's disease rates | No method beat "same as last year" (backtests 2021–2023) |
| Risk factors as a leading indicator of disease change | Fails out-of-time; not used |

## Files
- `index.html`: the dashboard. It is a single self-contained file that embeds the data and map shapes and loads d3 and topojson-client from cdnjs.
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
