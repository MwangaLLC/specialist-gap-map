"""Phase 2: identifiers -> disease burden -> specialist need vs supply (Utah + Idaho).
Step 1 (national, ~3,100 counties): which identifiers predict which disease, on top of age/rurality/income.
Validation: leave-whole-states-out cross-validation (a model never sees the state it predicts).
Step 2: need = county patients x national specialists-per-patient; supply = CMS clinicians; gap = need - supply.
Step 3: what-if elasticities: +1 point of an identifier -> extra patients -> extra specialists."""
import pandas as pd, numpy as np, json
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import GroupKFold
from sklearn.metrics import r2_score

d = pd.read_csv('county.csv', dtype={'fips': str})
d['log_income'] = np.log(d.income)
d['exercise_access'] *= 100; d['age65'] *= 100; d['rural'] *= 100
IDS = {'CSMOKING': 'Smoking', 'OBESITY': 'Obesity', 'LPA': 'Physical inactivity', 'BINGE': 'Binge drinking',
       'SLEEP': 'Short sleep', 'ACCESS2': 'Uninsured', 'BPHIGH': 'High blood pressure', 'HIGHCHOL': 'High cholesterol',
       'exercise_access': 'Access to exercise places', 'food_env': 'Food environment index', 'pm25': 'Air pollution (PM2.5)'}
CTRL = ['age65', 'rural', 'log_income']
OUT = {'COPD': 'COPD', 'CASTHMA': 'Asthma', 'CHD': 'Coronary heart disease', 'STROKE': 'Stroke',
       'DIABETES': 'Diabetes', 'CANCER': 'Cancer', 'DEPRESSION': 'Depression'}
m = d.dropna(subset=list(IDS) + CTRL + list(OUT)).copy()
print('counties used', len(m), 'states', m.stateabbr.nunique())

# ---- Step 1: leave-states-out validation + coefficients
gkf = GroupKFold(n_splits=10)
val, coefs = [], {}
for o in OUT:
    y = m[o].values
    for name, cols in [('controls only', CTRL), ('controls + identifiers', CTRL + list(IDS))]:
        pred = np.zeros(len(m))
        for tr, te in gkf.split(m, y, groups=m.stateabbr):
            pred[te] = LinearRegression().fit(m.iloc[tr][cols], y[tr]).predict(m.iloc[te][cols])
        val.append({'disease': OUT[o], 'model': name, 'R2_heldout_states': round(r2_score(y, pred), 3),
                    'MAE_pts': round(float(np.mean(np.abs(y - pred))), 2)})
    full = LinearRegression().fit(m[CTRL + list(IDS)], y)
    sd = m[list(IDS)].std()
    # effect of a 1-SD rise in each identifier, in percentage points of disease prevalence
    coefs[o] = {IDS[k]: round(float(c * sd[k]), 2) for k, c in zip(CTRL + list(IDS), full.coef_) if k in IDS}
    coefs[o]['_raw'] = {k: float(c) for k, c in zip(CTRL + list(IDS), full.coef_)}
val = pd.DataFrame(val)
print(val.pivot(index='disease', columns='model', values='R2_heldout_states').to_string())
eff = pd.DataFrame({OUT[o]: {k: v for k, v in coefs[o].items() if k != '_raw'} for o in OUT})
print('\nEffect of +1 SD identifier on prevalence (pct points):\n', eff.round(2).to_string())

# ---- Step 2: need vs supply
SPEC = {  # specialty: (CMS primary specialties, patient pool definition)
    'Pulmonology': (['PULMONARY DISEASE'], ['COPD', 'CASTHMA']),
    'Cardiology': (['CARDIOVASCULAR DISEASE (CARDIOLOGY)', 'INTERVENTIONAL CARDIOLOGY'], ['CHD', 'STROKE']),
    'Endocrinology': (['ENDOCRINOLOGY'], ['DIABETES']),
    'Nephrology': (['NEPHROLOGY'], ['DIABETES']),  # CKD not in this PLACES release; diabetes is its leading cause
    'Hematology/Oncology': (['HEMATOLOGY/ONCOLOGY', 'MEDICAL ONCOLOGY', 'HEMATOLOGY'], ['CANCER']),
    'Psychiatry': (['PSYCHIATRY'], ['DEPRESSION']),
    'Primary care': (['FAMILY PRACTICE', 'INTERNAL MEDICINE', 'GERIATRIC MEDICINE'], None),
}
NAT_ROWS = {"FAMILY PRACTICE": 204174, "INTERNAL MEDICINE": 230829, "PULMONARY DISEASE": 33044,
            "CARDIOVASCULAR DISEASE (CARDIOLOGY)": 77019, "ENDOCRINOLOGY": 17922, "NEPHROLOGY": 26466,
            "HEMATOLOGY/ONCOLOGY": 26550, "MEDICAL ONCOLOGY": 10981, "PSYCHIATRY": 56965,
            "INTERVENTIONAL CARDIOLOGY": 19173, "HEMATOLOGY": 3214, "GERIATRIC MEDICINE": 5095}
# CMS file has one row per clinician x enrollment x address; estimate distinct clinicians with the UT/ID ratio
raw = pd.concat([pd.read_csv(f, dtype=str) for f in ['prov_a.csv', 'prov_b.csv']])
raw.columns = ['npi', 'spec', 'city', 'state', 'zip']
ratio = (raw.groupby('spec').npi.nunique() / raw.groupby('spec').size())
pr = pd.read_csv('providers_utid.csv', dtype=str); pr.columns = [c.lower() for c in pr.columns]
pr = pr.rename(columns={'pri_spec': 'spec'})
nat_pop18 = d.totalpop18plus.sum(); nat_pop = d.totalpopulation.sum()
def patients(df, pool):
    if pool is None: return df.totalpop18plus
    return sum(df.totalpop18plus * df[c] / 100 for c in pool)
rows = []
ut = d[d.stateabbr.isin(['UT', 'ID'])].copy()
nat_rate = {}
for s, (cms, pool) in SPEC.items():
    nat_n = sum(NAT_ROWS[c] * ratio.get(c, 0.5) for c in cms)
    nat_pat = patients(d, pool).sum()
    nat_rate[s] = nat_n / nat_pat
    ut['need_' + s] = patients(ut, pool) * nat_rate[s]
    sup = pr[pr.spec.isin(cms)].groupby('fips').npi.nunique()
    ut['supply_' + s] = ut.fips.map(sup).fillna(0)
    print(f'{s:20s} national ~{nat_n:,.0f} clinicians = {nat_n / nat_pop * 1e5:.1f} per 100k; '
          f'UT+ID need {ut["need_" + s].sum():.0f} vs supply {ut["supply_" + s].sum():.0f}')
ut.to_csv('utid_need_supply.csv', index=False)

# ---- Step 3: what-if elasticities, per 100k adults: +1 pct point of identifier -> extra specialists
whatif = {}
for s, (cms, pool) in SPEC.items():
    if pool is None: continue
    whatif[s] = {IDS[k]: round(float(sum(coefs[o]['_raw'][k] for o in pool) / 100 * 1e5 * nat_rate[s]), 3) for k in IDS}
wf = pd.DataFrame(whatif)
print('\nExtra specialists per 100k adults for +1 point of identifier:\n', wf.round(3).to_string())
json.dump({'val': val.to_dict('records'), 'eff': eff.round(2).to_dict(), 'whatif': wf.round(3).to_dict(),
           'nat_rate': nat_rate, 'ids': IDS, 'out': OUT}, open('p2_results.json', 'w'))
