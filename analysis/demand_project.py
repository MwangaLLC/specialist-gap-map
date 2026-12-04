"""Need momentum: patients by specialty in 2029 from county age structure aged forward 5 years,
compared with supply after likely retirements. Writes results/extra.json.

Method (validated in demand_backtest.py):
- Each county's 2024 population (Census Vintage 2024, 5-year age bins) is aged forward with its own
  cohort-change ratios from 2015->2020 (Hamilton-Perry; Census Vintage 2020), shrunk toward national ratios.
  These ratios carry ageing, deaths, and each age group's habit of moving in or out of that county.
- Patients now = the page's need converted back to adults with the condition (CDC PLACES crude prevalence).
- Patients in 5 years = patients now x (age-expected cases in 2029 / age-expected cases in 2024), using
  national prevalence by age group (CDC NHIS 2023-2024). Each county keeps its own risk relative to its age mix.
- Supply in 5 years = Medicare clinicians now minus expected retirements by 2031 (from the page data)."""
import json, os, datetime
import numpy as np, pandas as pd
import demand_common as dc

SPEC = {'Pulmonology': ['COPD', 'CASTHMA'], 'Cardiology': ['CHD', 'STROKE'], 'Endocrinology': ['DIABETES'],
        'Nephrology': ['DIABETES'], 'Hematology/Oncology': ['CANCER'], 'Psychiatry': ['DEPRESSION'], 'Primary care': None}
NOUN = {'Pulmonology': 'pulmonologists', 'Cardiology': 'cardiologists', 'Endocrinology': 'endocrinologists',
        'Nephrology': 'nephrologists', 'Hematology/Oncology': 'cancer specialists', 'Psychiatry': 'psychiatrists',
        'Primary care': 'primary care clinicians'}
CASES = {'Pulmonology': 'lung-disease', 'Cardiology': 'heart-disease and stroke', 'Endocrinology': 'diabetes',
         'Nephrology': 'diabetes (kidney proxy)', 'Hematology/Oncology': 'cancer', 'Psychiatry': 'depression', 'Primary care': 'adult'}

A20, A24 = dc.ages_v2020(), dc.ages_v2024()
nat = dc.national_ccr(A20, 2015, 2020)
cty = dc.county_ccr(A20, 2015, 2020, nat)
P24 = A24.xs(2024, level='year')
old = A20.xs(2020, level='year')
P24 = pd.concat([P24, old.loc[old.index.difference(P24.index)]])     # old Connecticut counties: 2020 counts
ccr = np.vstack([cty.loc[f].values if f in cty.index else nat for f in P24.index])
P = P24[dc.BINS].values
Q = dc.project(P, ccr)
G0, G1 = dc.age_groups(P), dc.age_groups(Q)
prof = dc.nhis_age_profiles()
idx = list(P24.index)
pos = {f: i for i, f in enumerate(idx)}

n65_0, n65_1 = P[:, dc.I65:].sum(1), Q[:, dc.I65:].sum(1)
ad0, ad1 = G0.sum(1), G1.sum(1)
share6064 = P[:, 12] / P24['pop'].values * 100
US = {'share6064': P[:, 12].sum() / P24['pop'].sum() * 100, 'g65': (n65_1.sum() / n65_0.sum() - 1) * 100,
      'gad': (ad1.sum() / ad0.sum() - 1) * 100}
mb = slice(11, 15)                                                   # bins 55-59 .. 70-74 at the start
mig5574 = (P[:, mb] * ccr[:, mb]).sum(1) / (P[:, mb] * nat[mb]).sum(1) * 100 - 100
factor = {c: (G1 @ prof[c]) / (G0 @ prof[c]) for c in prof}

D = json.load(open(os.path.join(dc.RAW, 'map_data_snapshot.json')))
S = D['specialties']
pl = pd.read_csv(os.path.join(dc.RAW, 'places2025_gis.csv'), dtype={'CountyFIPS': str}).set_index('CountyFIPS')
conds = sorted({c for v in SPEC.values() if v for c in v})
prev = pl[[c + '_CrudePrev' for c in conds]].rename(columns=lambda x: x.split('_')[0])
adults_pl = pl.TotalPop18plus
natshare = {c: float((prev[c] * adults_pl).sum()) for c in conds}
# patients per unit of page need, from counties with 2025 PLACES disease data
ratio = {}
for s, pool in SPEC.items():
    if not pool: continue
    have = [f for f in D['counties'] if f in prev.index and prev.loc[f, pool].notna().all()]
    pts = sum((prev.loc[have, c] * adults_pl.loc[have] / 100).sum() for c in pool)
    ratio[s] = float(pts / sum(D['counties'][f]['need'][s] for f in have))

out_c, rows = {}, []
for f, c in D['counties'].items():
    if f not in pos: continue
    i = pos[f]
    pn, p5, s5 = {}, {}, {}
    for s, pool in SPEC.items():
        if pool is None:
            now = float(c['adults']); g = ad1[i] / ad0[i]
        else:
            now = c['need'][s] * ratio[s]
            w = np.array([prev.loc[f, k] if (f in prev.index and pd.notna(prev.loc[f, k])) else natshare[k] for k in pool], float)
            w = w / w.sum()
            g = float(sum(w[j] * factor[k][i] for j, k in enumerate(pool)))
        pn[s], p5[s] = round(now), round(now * g)
        s5[s] = max(c['sup'][s] - c.get('ret', {}).get(s, 0), 0)
    rec5 = {s: round(x, 1) for s, x in s5.items()}
    rec = {'pop_growth_5y_pct': round(float(ad1[i] / ad0[i] * 100 - 100), 1),
           'age65_growth_5y_pct': round(float(n65_1[i] / n65_0[i] * 100 - 100), 1),
           'patients_now': pn, 'patients_5y': p5, 'supply_5y': rec5}
    out_c[f] = rec
    rows.append({'fips': f, 'name': c['n'], 'st': f[:2], 'adults': c['adults'], 'share6064': share6064[i], 'mig5574': mig5574[i],
                 **{'g_' + s: (p5[s] / pn[s] - 1) * 100 if pn[s] > 0 else np.nan for s in S},
                 **{'need_' + s: c['need'][s] for s in S}, **{'sup_' + s: c['sup'][s] for s in S},
                 **{'sup5_' + s: s5[s] for s in S}, 'g65': rec['age65_growth_5y_pct'], 'gad': rec['pop_growth_5y_pct']})
T = pd.DataFrame(rows).set_index('fips')

# national patient growth by specialty
natg = {s: (sum(r['patients_5y'][s] for r in out_c.values()) / sum(r['patients_now'][s] for r in out_c.values()) - 1) * 100 for s in S}
natsup = {s: (sum(r['supply_5y'][s] for r in out_c.values()) / sum(D['counties'][f]['sup'][s] for f in out_c) - 1) * 100 for s in S}
print('US adults 60-64 share %.1f%%, 65+ growth 2024->29 %.1f%%, adults growth %.1f%%' % (US['share6064'], US['g65'], US['gad']))
print('national patient growth % by specialty:', {s: round(v, 1) for s, v in natg.items()})
print('national supply change % after retirements:', {s: round(v, 1) for s, v in natsup.items()})

# counties below half of need in 5 years: need held flat (page today) vs need growing with ageing
below = {}
for s in S:
    ok = T['need_' + s] >= 0.3
    flat = (T['sup5_' + s] / T['need_' + s] < 0.5) & ok
    grow = (T['sup5_' + s] / (T['need_' + s] * (1 + T['g_' + s] / 100)) < 0.5) & ok
    now = (T['sup_' + s] / T['need_' + s] < 0.5) & ok
    below[s] = {'now': int(now.sum()), 'in5_flat_need': int(flat.sum()), 'in5_growing_need': int(grow.sum()),
                'extra_from_need_growth': int((grow & ~flat).sum()),
                'adults_in_extra': int(T.loc[grow & ~flat, 'adults'].sum())}
print('counties below half of need:', below)
# double squeeze: patients up >=15% (1.5x the national cardiology rise) and >=1/3 of clinicians likely retiring (counties with >=3)
squeeze = {}
for s in S:
    m = (T['g_' + s] >= 15) & (T['sup_' + s] >= 3) & ((T['sup_' + s] - T['sup5_' + s]) / T['sup_' + s] >= 1 / 3)
    squeeze[s] = {'counties': int(m.sum()), 'adults': int(T.loc[m, 'adults'].sum()),
                  'examples': T.loc[m].sort_values('adults', ascending=False).head(5).apply(lambda r: f"{r['name']} ({r.name})", axis=1).tolist()}
print('double squeeze:', squeeze)

# where the added patients land, compared with today's coverage
where = {}
for s in S:
    add = T['g_' + s] / 100 * (T['need_' + s] * ratio[s] if s in ratio else T['adults'])
    cov = T['sup_' + s] / T['need_' + s].where(T['need_' + s] >= 0.3)
    tot = add.sum()
    where[s] = {'added_patients': int(round(tot)), 'top100_share': round(float(add.nlargest(100).sum() / tot), 3),
                'share_in_counties_adequate_today': round(float(add[cov >= 1].sum() / tot), 3),
                'share_in_counties_below_half_today': round(float(add[cov < 0.5].sum() / tot), 3),
                'corr_growth_vs_coverage_today': round(float(T['g_' + s].corr(cov)), 3),
                'counties_shrinking': int((add < 0).sum())}
print('where added patients land:', where)

# drivers
for f, r in T.iterrows():
    d = []
    if r.g65 >= US['g65'] + 5:
        d.append(f"people 65 and over projected to grow {r.g65:+.0f}% by 2029 (US {US['g65']:+.0f}%)")
    elif r.g65 <= US['g65'] - 8:
        d.append(f"people 65 and over projected to grow only {r.g65:+.0f}% by 2029 (US {US['g65']:+.0f}%)")
    if r.share6064 >= US['share6064'] + 1:
        d.append(f"adults 60-64 are {r.share6064:.0f}% of residents (US {US['share6064']:.0f}%), and turn 65 by 2029")
    if r.mig5574 >= 4:
        d.append(f"people aged 55-74 have been moving in (about {r.mig5574:+.0f}% per 5 years from migration, 2015-2020)")
    elif r.mig5574 <= -4:
        d.append(f"people aged 55-74 have been moving out (about {r.mig5574:+.0f}% per 5 years, 2015-2020)")
    best = None
    for s in S:
        n = D['counties'][f]['sup'][s]; lost = n - r['sup5_' + s]
        if n >= 3 and lost / n >= 0.3 and (best is None or lost / n > best[0]):
            best = (lost / n, s, n, lost)
    if best:
        d.append(f"about {best[3]:.0f} of its {best[2]} {NOUN[best[1]]} are likely to retire by 2031")
    gs = max((s for s in S if s != 'Primary care'), key=lambda s: r['g_' + s] if pd.notna(r['g_' + s]) else -99)
    if pd.notna(r['g_' + gs]) and r['g_' + gs] >= natg[gs] + 5:
        d.insert(0, f"{CASES[gs]} cases projected {r['g_' + gs]:+.0f}% by 2029 at today's rates (US {natg[gs]:+.0f}%)")
    out_c[f]['drivers_5y'] = d[:3]

bt = json.load(open(os.path.join(dc.ROOT, 'results', 'demand_backtest.json')))
def v(test, model, base, metric='MAE_pp'):
    r = bt[test]['results']
    return {'model': round(r[model][metric], 3), 'baseline': round(r[base][metric], 3), 'metric': metric, 'held_out': bt[test]['held_out'],
            'model_name': model, 'baseline_name': base}
validation = {
    'Medicare beneficiaries growth 2020->2025, out of time (fit on 2015->2020)': v('medicare_oot_fit2015_test2020', 'Hamilton-Perry + fitted shift', 'previous Census 65+ growth (fitted)'),
    'Medicare beneficiaries growth 2020->2025, out of time, versus repeating the last 5 years': v('medicare_oot_fit2015_test2020', 'Hamilton-Perry + fitted shift', 'previous 5-yr growth (raw)'),
    'Medicare beneficiaries growth 2020->2025, out of time, R2': v('medicare_oot_fit2015_test2020', 'Hamilton-Perry + fitted shift', 'previous Census 65+ growth (fitted)', 'R2'),
    'Medicare beneficiaries growth 2019->2024, held-out states': v('medicare_2019_2024_cv', 'Hamilton-Perry + fitted shift', 'previous growth (fitted)'),
    'Medicare beneficiaries growth 2019->2024 with 4-year-old cohort ratios (as in the live forecast)': v('medicare_2019_2024_stale_ratios', 'aging + county migration from 2010->2015 ratios (4 years stale)', 'previous 5-yr growth (raw)'),
    'Census 65+ population growth 2015->2020': v('census65_2015_2020', 'aging + past county migration (Hamilton-Perry, no fitting)', 'previous 5-yr 65+ growth (2010->2015)'),
    'Census adult population growth 2015->2020 (tie)': v('census_pop_2015_2020', 'adults 18+: Hamilton-Perry (no fitting)', 'adults 18+: previous 5-yr growth'),
    'Building permits added to the cohort model, out of time (dropped)': v('medicare_oot_fit2015_test2020', 'Hamilton-Perry + fitted permits correction', 'Hamilton-Perry + fitted shift'),
}
oot = bt['medicare_oot_fit2015_test2020']['results']
cut = 1 - oot['Hamilton-Perry + fitted shift']['MAE_pp'] / oot['previous Census 65+ growth (fitted)']['MAE_pp']
cut_raw = 1 - oot['Hamilton-Perry + fitted shift']['MAE_pp'] / oot['previous 5-yr growth (raw)']['MAE_pp']
headline = [
    {'value': f"{cut * 100:.0f}% less error",
     'text': "Aging each county's population forward, with its own record of who moves in and out, predicted 2020-2025 Medicare growth "
             f"with {cut * 100:.0f}% less error than the best trend-based forecast and {cut_raw * 100:.0f}% less than repeating the last five years "
             f"(fit on 2015-2020, tested on 2020-2025, 3,078 counties, through COVID)."},
    {'value': f"+{natg['Cardiology']:.0f}% vs {natsup['Cardiology']:.0f}%",
     'text': f"By 2029 the US will have about {natg['Cardiology']:.0f}% more heart-disease and stroke patients from aging and population change at today's disease rates, "
             f"while likely retirements cut cardiologists by {-natsup['Cardiology']:.0f}% if none are replaced."},
    {'value': f"{where['Cardiology']['share_in_counties_adequate_today'] * 100:.0f}%",
     'text': f"Of the {where['Cardiology']['added_patients'] / 1e6:.1f} million extra heart-disease and stroke patients expected by 2029, "
             f"{where['Cardiology']['share_in_counties_adequate_today'] * 100:.0f}% live in counties that have enough cardiologists today, and "
             f"{where['Cardiology']['top100_share'] * 100:.0f}% in just 100 counties: tomorrow's shortage map is not today's."},
    {'value': f"{squeeze['Cardiology']['counties']} counties",
     'text': f"{squeeze['Cardiology']['counties']} counties ({squeeze['Cardiology']['adults'] / 1e6:.1f} million adults, led by "
             f"{', '.join(x.split(' (')[0] for x in squeeze['Cardiology']['examples'][:3])}) face a double squeeze in cardiology: at least 15% more patients by 2029 "
             f"and at least a third of their cardiologists likely to retire by 2031."},
]
extra = {'meta': {'generated': datetime.datetime.now().isoformat(timespec='seconds'),
                  'notes': ('pop_growth_5y_pct = projected change in adults 18+, 2024->2029. age65_growth_5y_pct = projected change in residents 65+. '
                            'Projection: Census Vintage 2024 counts aged forward with each county\'s 2015-2020 cohort-change ratios (Hamilton-Perry). '
                            'patients_* = adults with the related condition (pooled conditions are summed, so people with two conditions count twice; '
                            'primary care = all adults); patients_5y holds each county\'s age-specific risk constant and uses NHIS 2023-2024 '
                            'prevalence by age (stroke uses the coronary heart disease age profile; nephrology uses diabetes). '
                            'supply_5y = Medicare-enrolled clinicians minus expected retirements by 2031, as on the page. '
                            'Connecticut uses its old counties\' 2020 counts. Validation figures are mean absolute error in percentage points of 5-year growth unless the metric says R2.'),
                  'us': {'adults_6064_share_pct': round(US['share6064'], 1), 'age65_growth_5y_pct': round(US['g65'], 1),
                         'adult_growth_5y_pct': round(US['gad'], 1), 'patient_growth_5y_pct': {s: round(x, 1) for s, x in natg.items()},
                         'supply_change_5y_pct': {s: round(x, 1) for s, x in natsup.items()}},
                  'below_half_of_need': below, 'double_squeeze': squeeze, 'where_growth_lands': where},
         'headline': headline, 'counties': out_c, 'validation': validation}
json.dump(extra, open(os.path.join(dc.ROOT, 'results', 'extra.json'), 'w'), indent=None, separators=(',', ':'))
print('counties', len(out_c), 'bytes', os.path.getsize(os.path.join(dc.ROOT, 'results', 'extra.json')))
for f in ['16027', '12119', '49049', '54047', '06037']:
    if f in out_c: print(f, D['counties'][f]['n'], json.dumps(out_c[f])[:300], out_c[f]['drivers_5y'])
for h in headline: print(h)
