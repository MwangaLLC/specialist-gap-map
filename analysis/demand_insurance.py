"""Second demand source: insurance coverage. Did states that expanded Medicaid between the 2019 and 2023 survey
years see uninsured adults fall and routine check-ups rise, compared with states that never expanded?
Data: CDC PLACES county estimates, 2021 release (2019 BRFSS) and 2025 release (2023 BRFSS):
ACCESS2 = uninsured adults 18-64, CHECKUP = routine check-up in the past year.
Design: difference in differences on state means (states are the unit of policy), permutation p-value over states.
Writes results/demand_insurance.json."""
import itertools, json, os
import numpy as np, pandas as pd
import demand_common as dc

NEW = ['ID', 'UT', 'NE', 'OK', 'MO']                       # expansion took effect 2020-2021
NEVER = ['AL', 'FL', 'GA', 'KS', 'MS', 'SC', 'TN', 'TX', 'WI', 'WY']   # not expanded through 2023
# Excluded: VA and ME (Jan 2019, inside the 2019 survey year), NC and SD (expanded during or after 2023).


def load(fn):
    d = pd.read_csv(os.path.join(dc.RAW, fn), dtype={'CountyFIPS': str})
    if 'TotalPop18plus' not in d:
        d['TotalPop18plus'] = np.nan
    return d.set_index('CountyFIPS')[['StateAbbr', 'TotalPop18plus', 'ACCESS2_CrudePrev', 'CHECKUP_CrudePrev']]


a, b = load('places2021_gis.csv'), load('places2025_gis.csv')
d = a.drop(columns='TotalPop18plus').join(b, rsuffix='_23', how='inner').dropna()
d['d_unins'] = d.ACCESS2_CrudePrev_23 - d.ACCESS2_CrudePrev
d['d_check'] = d.CHECKUP_CrudePrev_23 - d.CHECKUP_CrudePrev
st = d.groupby('StateAbbr').apply(lambda x: pd.Series({'d_unins': np.average(x.d_unins, weights=x.TotalPop18plus),
                                                       'd_check': np.average(x.d_check, weights=x.TotalPop18plus),
                                                       'unins19': np.average(x.ACCESS2_CrudePrev, weights=x.TotalPop18plus),
                                                       'adults': x.TotalPop18plus.sum()}), include_groups=False)
st['group'] = np.where(st.index.isin(NEW), 'new', np.where(st.index.isin(NEVER), 'never', 'earlier'))
print(st.groupby('group')[['d_unins', 'd_check']].mean().round(2))

out = {}
pool = st[st.group.isin(['new', 'never'])]
for y in ['d_unins', 'd_check']:
    did = pool.loc[pool.group == 'new', y].mean() - pool.loc[pool.group == 'never', y].mean()
    perms = []
    for combo in itertools.combinations(pool.index, len(NEW)):
        m = pool.index.isin(combo)
        perms.append(pool.loc[m, y].mean() - pool.loc[~m, y].mean())
    perms = np.array(perms)
    p = float(np.mean(np.abs(perms) >= abs(did) - 1e-12))
    out[y] = {'did_pp': round(float(did), 3), 'permutation_p': round(p, 4), 'n_permutations': len(perms)}
    print(f'{y}: new-expansion minus never-expanded = {did:+.2f} pp, permutation p = {p:.3f} ({len(perms)} state relabelings)')
# Dose-response across all states: does a bigger fall in uninsured go with a bigger rise in check-ups?
r = float(st.d_unins.corr(st.d_check))
out['state_corr_unins_vs_checkup'] = round(r, 3)
print('state-level correlation, change in uninsured vs change in check-ups:', round(r, 3))
slope = np.polyfit(st.d_unins, st.d_check, 1)[0]
out['checkup_pp_per_uninsured_pp'] = round(float(slope), 3)
out['states'] = st.round(3).reset_index().to_dict(orient='records')
out['groups'] = {'new': NEW, 'never': NEVER, 'excluded': ['VA', 'ME', 'NC', 'SD']}
json.dump(out, open(os.path.join(dc.ROOT, 'results', 'demand_insurance.json'), 'w'), indent=1)
