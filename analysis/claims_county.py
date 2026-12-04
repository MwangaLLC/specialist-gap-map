"""Claims-based county check: do the identifiers predict Medicare FFS hospital stays and ER visits per 1,000
beneficiaries (CMS Geographic Variation, 2024) in states the model never saw? Run from the folder holding
county.csv (build_county.py) and gv.csv (CMS Geographic Variation county rows, BENE_AGE_LVL = All)."""
import pandas as pd, numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupKFold
from sklearn.metrics import r2_score

g = pd.read_csv('gv.csv', dtype={'BENE_GEO_CD': str}); g = g[g.YEAR == 2024].copy()
g['fips'] = g.BENE_GEO_CD.str.zfill(5)
for c in ['ER_VISITS_PER_1000_BENES', 'IP_CVRD_STAYS_PER_1000_BENES', 'BENE_AVG_AGE', 'BENES_TOTAL_CNT']:
    g[c] = pd.to_numeric(g[c], errors='coerce')
d = pd.read_csv('county.csv', dtype={'fips': str}).merge(
    g[['fips', 'ER_VISITS_PER_1000_BENES', 'IP_CVRD_STAYS_PER_1000_BENES', 'BENE_AVG_AGE', 'BENES_TOTAL_CNT']], on='fips')
d = d[d.BENES_TOTAL_CNT >= 500]
d['log_income'] = np.log(d.income)
IDS = ['CSMOKING', 'OBESITY', 'LPA', 'BINGE', 'SLEEP', 'ACCESS2', 'BPHIGH', 'HIGHCHOL', 'exercise_access', 'food_env', 'pm25']
CT = ['BENE_AVG_AGE', 'age65', 'rural', 'log_income']
m = d.dropna(subset=IDS + CT + ['ER_VISITS_PER_1000_BENES', 'IP_CVRD_STAYS_PER_1000_BENES'])
print('counties', len(m))
for y in ['IP_CVRD_STAYS_PER_1000_BENES', 'ER_VISITS_PER_1000_BENES']:
    for nm, cols in [('controls', CT), ('+identifiers', CT + IDS)]:
        p = np.zeros(len(m))
        for tr, te in GroupKFold(10).split(m, groups=m.stateabbr):
            p[te] = LinearRegression().fit(m.iloc[tr][cols], m.iloc[tr][y]).predict(m.iloc[te][cols])
        print(y, nm, round(r2_score(m[y], p), 3))
