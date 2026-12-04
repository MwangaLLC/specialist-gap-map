# CDC PLACES county disease forecasts for 2024: backtest report
Data: 5 PLACES county releases, panel built on the `year` column (the later release wins on duplicates). Diseases have data years 2019–2023. The 2023 data has no Kentucky or Pennsylvania (plus 1 TX county), so those 188 counties are forecast from 2022 (2-year horizon). Defunct FIPS (old CT counties, AK 02261) are dropped.

## Possible method changes (national pop-weighted mean moved >1.0 pp year to year; counties present in both years shown in brackets)
- Diseases: CANCER 2021→22 +1.03 [+0.93]; DEPRESSION 2020→21 +1.13 [+0.98], 2021→22 +1.24 [+1.42].
- Below the threshold but suspicious: CHD zig-zags 6.13→6.60→6.04→6.82→6.28 and COPD/STROKE/DIABETES all step up in 2022. That points to release-specific model shifts, not real epidemiology.
- Risk factors: LPA 2019→20 −3.26; ACCESS2 every step (−1.96, −4.83, −2.08, +2.09); BINGE 2019→20 −1.04, 2021→22 +1.37, 2022→23 −1.48; CSMOKING 2022→23 −1.29; OBESITY 2020→21 +1.07; SLEEP 2018→20 −2.65, 2020→22 +2.74; BPHIGH 2021→23 +1.52; HIGHCHOL 2019→21 +2.32, 2021→23 +1.80.

## Backtest (rolling origin: predict 2021 from ≤2020, 2022 from ≤2021, 2023 from ≤2022; ~3,000 counties each)
Naive MAE is in percentage points (pp) for each target year. The other columns show the % change in average MAE vs naive (+ = better).
| Disease | naive '21/'22/'23 | naive avg (pop-wt) | trend | damped | pooled | shrunk |
|---|---|---|---|---|---|---|
| COPD | .36/.68/.73 | .59 (.47) | −22% | −12% | −13% | −13% |
| CASTHMA | .36/.59/.40 | .45 (.44) | −21% | −5% | **+3.7%** (pop-wt −4.9%) | −8% |
| CHD | .60/.78/.61 | .66 (.56) | −18% | −16% | −88% | −32% |
| STROKE | .13/.46/.23 | .27 (.20) | −32% | −15% | −42% | −27% |
| DIABETES | .45/.90/.69 | .68 (.63) | −21% | −11% | −3% | −12% |
| CANCER | .32/1.20/.26 | .59 (.51) | −31% | −14% | −40% | −24% |
| DEPRESSION | 1.35/1.49/1.25 | 1.36 (1.55) | −25% | −9% | −0.4% | −9% |
Per-origin detail (all 105 cells, plus pop-weighted figures) is in backtest_detail.csv. A method beat naive in a single year only occasionally, mostly "pooled" on the 2021→22 step (CASTHMA +27%, CANCER +20%, DEPRESSION +23%), and it lost badly in other years (e.g. CANCER 2023 −298%).

## Chosen method per disease (rule: lowest average MAE, and it must beat naive by ≥2%)
- COPD, CHD, STROKE, DIABETES, CANCER, DEPRESSION: **naive**. Nothing beat it, and every alternative was worse on average.
- CASTHMA: **pooled** passes the rule, but only barely. It is +3.7% unweighted, −4.9% population-weighted, and won only 1 of 3 years. In practice it equals naive: the 2024 shift is −0.09 pp (−0.18 pp for KY/PA). Treat it as naive.

## Verdict
One-year-ahead forecasting adds nothing measurable over "same as last year". For 6 of 7 diseases, every trend, damped, pooled and shrunk method had a higher average error than naive (the best near-tie was DEPRESSION pooled: −0.4% unweighted, +0.1% population-weighted), and the one exception (asthma) is a weak win that disappears under population weighting. The reason is that most year-to-year change in PLACES county estimates comes from CDC re-running its small-area model and BRFSS sampling noise, not from real trends. So the honest 2024 forecast is the latest value, with an expected error of about 0.3–1.4 pp, and more if CDC revises the model again.

Files: forecast.py, forecast_2024.csv (22,008 rows: fips, measure, last_year, last_value, forecast_2024, method), backtest_detail.csv.
