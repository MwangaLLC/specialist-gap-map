# Do risk factors lead disease? A county test on CDC PLACES (2019–2023)
Setup: outcome = county change in prevalence (pp). Predictors use start-year values only: own level, 8 identifiers (SLEEP uses 2018 for a 2019 start and 2020 for a 2021 start), and the risk gap, which is refit on training rows only. ~2,920 counties (no KY/PA in 2023). "rtm" = change ~ start level; "+id" adds the identifiers; "+gap" adds the risk gap. P@20 = share of the predicted top-20% risers that were actual top-20% risers (chance = 0.20).

**A. Leave-whole-states-out CV (10 folds), 2019→2023**
| Disease | R² rtm / +id / +gap | MAE pp: zero / nat-mean / rtm / +id | Spearman ρ rtm / +id / +gap | P@20 rtm / +id / +gap |
|---|---|---|---|---|
| DIABETES | −.02 / .08 / −.02 | .99 / .69 / .69 / .67 | .01 / .27 / .02 | .19 / .24 / .19 |
| COPD | .13 / .23 / .14 | .66 / .67 / .60 / .56 | .40 / .53 / .40 | .24 / .40 / .22 |
| CHD | .17 / .22 / .17 | .43 / .44 / .39 / .38 | .44 / .49 / .44 | .32 / .37 / .32 |
| STROKE | .14 / .17 / .14 | .21 / .21 / .19 / .19 | .40 / .46 / .42 | .29 / .36 / .30 |
| CANCER | .20 / .51 / .22 | 1.19 / .46 / .41 / .32 | .43 / .69 / .46 | .43 / .54 / .43 |

**B. Out-of-time: fit on 2019→2021, predict the 2021→2023 change** (nat-mean = the 2019→21 mean change)
| Disease | R² zero / nat-mean / rtm / +id / +gap | MAE pp: zero / rtm / +id | ρ rtm / +id / +gap | P@20 rtm / +id / +gap |
|---|---|---|---|---|
| DIABETES | −1.01 / −.93 / −.95 / −1.59 / −.95 | .90 / .87 / 1.03 | .05 / −.02 / .05 | .21 / .12 / .20 |
| COPD | −.00 / −.01 / −.17 / −.24 / −.17 | .43 / .48 / .47 | .05 / .05 / .06 | .12 / .17 / .13 |
| CHD | −.34 / −1.20 / −1.20 / −1.19 / −1.36 | .34 / .44 / .44 | .12 / .12 / .12 | .14 / .17 / .14 |
| STROKE | −2.14 / −8.26 / −7.84 / −8.44 / −8.39 | .31 / .53 / .54 | −.37 / −.38 / −.37 | .02 / .04 / .03 |
| CANCER | −3.92 / −4.18 / −4.46 / −4.33 / −4.78 | 1.19 / 1.24 / 1.23 | −.67 / −.22 / −.65 | .02 / .10 / .02 |
Negative R² everywhere is partly a national level shift: 2021→23 jumped (CANCER +1.17, DIABETES +0.78 pp) where 2019→21 was flat. But ρ and P@20 ignore level, and they fail too. Every model lands at or below chance, and for STROKE/CANCER it is strongly inverted.

**C. Sensitivity: within-state (state FE; outcome and predictors demeaned by state)**
- CV 2019→23, R² rtm→+id: CANCER .23→.49, CHD .08→.15, STROKE .08→.14, COPD .01→.05, DIABETES .00→.02. P@20 for +id: .59/.34/.35/.36/.27. So the in-window signal is not a state-level artifact.
- Out-of-time within-state: no model beats zero (best R² +.03, DIABETES +gap). P@20 is ≤ .26, and below .20 for 4 of 5 diseases.

**Diagnostics (why the CV gain does not transfer)**
- The standardized coefficient vector from 2019→21 vs 2021→23 correlates at +.37 (DIABETES), +.40 (COPD), −.01 (CHD), −.71 (STROKE) and −.51 (CANCER). The start-level coefficient for CANCER flips from −.08 to +.37 and for STROKE from −.12 to +.07.
- County changes in consecutive windows are negatively correlated (−.02 to −.27). This is noise and release-to-release re-estimation, not persistent trends.
- The risk gap adds ~nothing over rtm in any test (≤ .02 R²). Identifiers carry all the in-window gain, but no single identifier is consistent across diseases or windows.

**Verdict.** Within the 2019→2023 window, identifiers do add explanatory power over regression-to-the-mean (largest for CANCER, R² .20→.51, P@20 .43→.54; modest for COPD/CHD/STROKE; ~nil for DIABETES), and this survives leave-states-out CV and state fixed effects. It fails the clean out-of-time test: models fit on 2019→21 do no better than chance at ranking 2021→23 risers, and are inverted for STROKE and CANCER. The coefficients flip between windows, so the in-window pattern most likely reflects how each CDC model release re-maps county covariates, not risk factors becoming disease. There is no validated leading indicator here, and the "risk gap" in particular adds nothing.

**Output risk_gap_2023.csv** (14,780 rows: fips, disease, predicted_change_next). This is the **projected change in pp over the next ~4 years** from 2023 levels, using the better model fit on all 2019→2023 data (+id for COPD/CHD/CANCER, +gap for DIABETES/STROKE, chosen on mean CV+OOT R²). Treat it as **unvalidated**. Its mean (CANCER +1.46, DIABETES +0.73 pp) carries over the 2019→23 national step, which is mostly a CDC method shift, and its county ranking failed out of time.
Files: leading.py, leading_results.csv (all metrics, every eval × model × disease).
