"""National county need vs supply for the interactive map (all states).
Need  = county adults with the related condition x (national distinct clinicians / national patients).
Supply= distinct Medicare-enrolled clinicians (CMS, Nov 2026) at their first listed ZIP, ZIP->county.
Drivers = how much each identifier's deviation from the national average adds to need (national model).
Trend = change in Medicare inpatient stays per 1,000 (CMS Geographic Variation), 2018-19 avg -> 2023-24 avg."""
import pandas as pd, numpy as np, json
from sklearn.linear_model import LinearRegression

d = pd.read_csv('county.csv', dtype={'fips': str})
d['log_income'] = np.log(d.income); d['exercise_access'] *= 100; d['age65'] *= 100; d['rural'] *= 100
IDS = {'CSMOKING': 'Smoking', 'OBESITY': 'Obesity', 'LPA': 'Physical inactivity', 'BINGE': 'Binge drinking',
       'SLEEP': 'Short sleep', 'ACCESS2': 'Uninsured', 'BPHIGH': 'High blood pressure', 'HIGHCHOL': 'High cholesterol'}
EXTRA = ['exercise_access', 'food_env', 'pm25']
CTRL = ['age65', 'rural', 'log_income']
OUTS = ['COPD', 'CASTHMA', 'CHD', 'STROKE', 'DIABETES', 'CANCER', 'DEPRESSION']
# Sign-constrained model: every identifier may only RAISE disease (non-negative weight), matching medical
# direction; protective variables enter negated; controls enter as +x and -x so they can take either sign.
d['neg_exercise'] = -d.exercise_access; d['neg_food'] = -d.food_env
EXTRA = ['neg_exercise', 'neg_food', 'pm25']
m = d.dropna(subset=list(IDS) + EXTRA + CTRL + OUTS).copy()
for c in CTRL: m['m_' + c] = -m[c]
XC = CTRL + ['m_' + c for c in CTRL] + list(IDS) + EXTRA
coef = {}
from sklearn.model_selection import GroupKFold
from sklearn.metrics import r2_score
for o in OUTS:
    lr = LinearRegression(positive=True).fit(m[XC], m[o])
    coef[o] = dict(zip(XC, lr.coef_))
    p = np.zeros(len(m))
    for tr, te in GroupKFold(10).split(m, groups=m.stateabbr):
        p[te] = LinearRegression(positive=True).fit(m.iloc[tr][XC], m.iloc[tr][o]).predict(m.iloc[te][XC])
    print(f'{o:10s} held-out-state R2 (sign-constrained) {r2_score(m[o], p):.3f}  weights', {IDS[k]: round(coef[o][k], 3) for k in IDS if coef[o][k] > 0})
w = d.totalpop18plus
natmean = {k: float(np.average(d[k].fillna(d[k].mean()), weights=w)) for k in IDS}

SPEC = {
    'Pulmonology': (['PULMONARY DISEASE'], ['COPD', 'CASTHMA']),
    'Cardiology': (['CARDIOVASCULAR DISEASE (CARDIOLOGY)', 'INTERVENTIONAL CARDIOLOGY'], ['CHD', 'STROKE']),
    'Endocrinology': (['ENDOCRINOLOGY'], ['DIABETES']),
    'Nephrology': (['NEPHROLOGY'], ['DIABETES']),
    'Hematology/Oncology': (['HEMATOLOGY/ONCOLOGY', 'MEDICAL ONCOLOGY', 'HEMATOLOGY'], ['CANCER']),
    'Psychiatry': (['PSYCHIATRY'], ['DEPRESSION']),
    'Primary care': (['FAMILY PRACTICE', 'INTERNAL MEDICINE', 'GERIATRIC MEDICINE'], None),
}
# ---- supply
pr = pd.concat([pd.read_csv(f'nat_prov_{i}.csv', dtype=str) for i in (3, 4, 5)]); pr.columns = ['npi', 'spec', 'zip']
z2f = json.load(open('zip2fips.json'))
z2f.update(dict(x.split(':') for x in open('zip_county.txt').read().split()))  # Census 2020 for UT/ID
pr['zip5'] = pr.zip.str[:5]
pr = pr.drop_duplicates(['npi', 'spec'])                       # one record per clinician-specialty
grp = {c: s for s, (cs, _) in SPEC.items() for c in cs}
pr['g'] = pr.spec.map(grp)
pr = pr.drop_duplicates(['npi', 'g'])                         # a clinician counts once per specialty group
pr['fips'] = pr.zip5.map(z2f)
print('clinicians', len(pr), 'unmapped share', round(pr.fips.isna().mean(), 3))
sup = pr.dropna(subset=['fips']).groupby(['fips', 'g']).npi.nunique().unstack(fill_value=0)
nat_n = pr.dropna(subset=['fips']).groupby('g').npi.nunique()  # mapped only, so supply and benchmark are consistent

def patients(df, pool):
    return df.totalpop18plus if pool is None else sum(df.totalpop18plus * df[c].fillna(0) / 100 for c in pool)
rate = {s: nat_n[s] / patients(d, pool).sum() for s, (_, pool) in SPEC.items()}
for s in SPEC:
    d['need_' + s] = patients(d, SPEC[s][1]) * rate[s]
    d['sup_' + s] = d.fips.map(sup[s]).fillna(0) if s in sup else 0
    print(f'{s:20s} national {nat_n[s]:>7,} clinicians; per 100k all ages {nat_n[s] / d.totalpopulation.sum() * 1e5:5.1f}')

# ---- trend from CMS Geographic Variation
g = pd.read_csv('gv.csv', dtype={'BENE_GEO_CD': str})
g['fips'] = g.BENE_GEO_CD.str.zfill(5); g['ip'] = pd.to_numeric(g.IP_CVRD_STAYS_PER_1000_BENES, errors='coerce')
g['n'] = pd.to_numeric(g.BENES_TOTAL_CNT, errors='coerce')
early = g[g.YEAR.isin([2018, 2019])].groupby('fips').ip.mean(); late = g[g.YEAR.isin([2023, 2024])].groupby('fips').ip.mean()
nben = g[g.YEAR == 2024].set_index('fips').n
trend = ((late / early - 1) * 100).where(nben.reindex(late.index) >= 500)
d['ip_trend'] = d.fips.map(trend)
nat_trend = float(np.nanmedian(d.ip_trend))
print('median county IP trend %', round(nat_trend, 1))

# ---- what-if (per 100k adults per +1 pt), psychiatry excluded (depression model failed validation)
whatif = {s: {IDS[k]: round(float(sum(coef[o][k] for o in pool) / 100 * 1e5 * rate[s]), 4) for k in IDS}
          for s, (_, pool) in SPEC.items() if pool and s != 'Psychiatry'}

STN = {'01':'Alabama','02':'Alaska','04':'Arizona','05':'Arkansas','06':'California','08':'Colorado','09':'Connecticut','10':'Delaware','11':'District of Columbia','12':'Florida','13':'Georgia','15':'Hawaii','16':'Idaho','17':'Illinois','18':'Indiana','19':'Iowa','20':'Kansas','21':'Kentucky','22':'Louisiana','23':'Maine','24':'Maryland','25':'Massachusetts','26':'Michigan','27':'Minnesota','28':'Mississippi','29':'Missouri','30':'Montana','31':'Nebraska','32':'Nevada','33':'New Hampshire','34':'New Jersey','35':'New Mexico','36':'New York','37':'North Carolina','38':'North Dakota','39':'Ohio','40':'Oklahoma','41':'Oregon','42':'Pennsylvania','44':'Rhode Island','45':'South Carolina','46':'South Dakota','47':'Tennessee','48':'Texas','49':'Utah','50':'Vermont','51':'Virginia','53':'Washington','54':'West Virginia','55':'Wisconsin','56':'Wyoming'}
S = list(SPEC)
cty = {}
for _, r in d.iterrows():
    need = {s: round(float(r['need_' + s]), 2) for s in S}
    sp = {s: int(r['sup_' + s]) for s in S}
    cov = {s: (round(sp[s] / need[s], 3) if need[s] >= 0.3 else None) for s in S}
    drv = {}
    for s, (_, pool) in SPEC.items():
        if pool is None or s == 'Psychiatry': drv[s] = []; continue
        c = []
        for k in IDS:
            if pd.isna(r[k]): continue
            extra = sum(coef[o][k] for o in pool) * (r[k] - natmean[k]) / 100 * r.totalpop18plus * rate[s]
            if extra > 0.05: c.append([IDS[k], round(float(extra), 2)])
        drv[s] = sorted(c, key=lambda x: -x[1])[:3]
    t = r.ip_trend
    cty[r.fips] = {'n': r.locationname, 'st': r.fips[:2], 'adults': int(r.totalpop18plus), 'need': need, 'sup': sp, 'cov': cov,
                   'ids': {IDS[k]: (None if pd.isna(r[k]) else round(float(r[k]), 1)) for k in IDS},
                   'drivers': drv, 'ip_trend': None, 'rising': False}
# state totals: include clinicians whose ZIP maps to the state
pr['st'] = pr.fips.str[:2]
st_sup = pr.dropna(subset=['st']).groupby(['st', 'g']).npi.nunique().unstack(fill_value=0)
d['st'] = d.fips.str[:2]
states = {}
for st, x in d.groupby('st'):
    if st not in STN: continue
    need = {s: round(float(x['need_' + s].sum()), 1) for s in S}
    sp = {s: int(st_sup.loc[st, s]) if (st in st_sup.index and s in st_sup) else 0 for s in S}
    states[st] = {'abbr': x.stateabbr.iloc[0], 'name': STN[st], 'adults': int(x.totalpop18plus.sum()), 'need': need, 'sup': sp,
                  'cov': {s: round(sp[s] / need[s], 3) if need[s] > 0 else None for s in S}}
out = {'specialties': S, 'identifiers': list(IDS.values()), 'national': {'ids': {IDS[k]: round(v, 1) for k, v in natmean.items()}},
       'states': states, 'counties': cty, 'whatif': whatif}
json.dump(out, open('map_data.json', 'w'), separators=(',', ':'))
print('states', len(states), 'counties', len(cty), 'bytes', len(json.dumps(out, separators=(',', ':'))))
for ab in ['UT', 'ID', 'MS', 'MA', 'CA']:
    st = [k for k, v in states.items() if v['abbr'] == ab][0]
    print(ab, {s: states[st]['cov'][s] for s in S})

# ---- 5-year retirement outlook (supply side) ---------------------------------------------
# Probability a clinician has left clinical practice by 2031, from age in 2031 (graduation year + ~26).
# Anchors: median retirement from clinical activity 64.9 (IQR 61.4-68.3), Annals of Family Medicine 2016.
gy = pd.concat([pd.read_csv(f, dtype=str) for f in ['grd_6.csv', 'grd_7.csv']]); gy.columns = ['npi', 'spec', 'grd']
gy['grd'] = pd.to_numeric(gy.grd, errors='coerce'); gy = gy.dropna(subset=['grd']).groupby('npi').grd.min()
age31 = 2031 - gy + 26
p_ret = np.interp(age31, [55, 61.4, 64.9, 68.3, 72], [0.0, 0.25, 0.50, 0.75, 0.90])
pret = pd.Series(p_ret, index=gy.index)
pr['p'] = pr.npi.map(pret).fillna(0)
ret = pr.dropna(subset=['fips']).groupby(['fips', 'g']).p.sum().unstack(fill_value=0)
st_ret = pr.dropna(subset=['st']).groupby(['st', 'g']).p.sum().unstack(fill_value=0)
print('expected 5-yr retirements by specialty:', pr.groupby('g').p.sum().round(0).to_dict())
for f, c in out['counties'].items():
    r = {s: float(ret.loc[f, s]) if (f in ret.index and s in ret) else 0.0 for s in S}
    c['ret'] = {s: round(r[s], 1) for s in S}
    c['need_next'] = c['need']
    c['cov_next'] = {s: (round(max(c['sup'][s] - r[s], 0) / c['need'][s], 3) if c['need'][s] >= 0.3 else None) for s in S}
for st, c in out['states'].items():
    r = {s: float(st_ret.loc[st, s]) if (st in st_ret.index and s in st_ret) else 0.0 for s in S}
    c['ret'] = {s: round(r[s], 1) for s in S}
    c['need_next'] = c['need']
    c['cov_next'] = {s: (round(max(c['sup'][s] - r[s], 0) / c['need'][s], 3) if c['need'][s] > 0 else None) for s in S}
out['forecast_note'] = ('In 5 years: supply minus the clinicians expected to retire by 2031 (from graduation year; '
                        'median physician retirement age ~65), assuming none are replaced. Need held at today, '
                        'since county disease rates barely change year to year.')
json.dump(out, open('map_data.json', 'w'), separators=(',', ':'))
for ab in ['UT', 'ID', 'WY', 'NV']:
    st = [k for k, v in out['states'].items() if v['abbr'] == ab][0]
    print(ab, 'endo today', out['states'][st]['cov']['Endocrinology'], '5y', out['states'][st]['cov_next']['Endocrinology'],
          '| pulm today', out['states'][st]['cov']['Pulmonology'], '5y', out['states'][st]['cov_next']['Pulmonology'])
