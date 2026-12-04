"""Backtest: can county age structure (plus migration signals) predict growth in Medicare patients 5 years out?
Target: change in Medicare beneficiaries (CMS Medicare Monthly Enrollment, annual county counts).
Features use only data dated at or before the start year. Validation: leave-whole-states-out (10 folds),
plus one out-of-time test (fit on 2015->2020, predict 2020->2025).
Writes results/demand_backtest.json and prints tables."""
import json, os
import numpy as np, pandas as pd
import demand_common as dc


class LinearRegression:
    def fit(self, X, y):
        X = np.column_stack([np.ones(len(X)), np.asarray(X, float)])
        b = np.linalg.lstsq(X, np.asarray(y, float), rcond=None)[0]
        self.intercept_, self.coef_ = b[0], b[1:]
        return self

    def predict(self, X):
        return self.intercept_ + np.asarray(X, float) @ self.coef_


def state_folds(groups, k=10):
    """Split whole states into k folds of similar county counts (deterministic)."""
    g = pd.Series(groups).reset_index(drop=True)
    sizes = g.value_counts()
    load, fold_of = np.zeros(k), {}
    for st, n in sizes.items():
        j = int(np.argmin(load)); fold_of[st] = j; load[j] += n
    f = g.map(fold_of).values
    for j in range(k):
        yield np.where(f != j)[0], np.where(f == j)[0]


def spearmanr(a, b):
    return (pd.Series(a).rank().corr(pd.Series(b).rank()),)

A20 = dc.ages_v2020()
COMP = dc.components()
PERM = dc.permits()
MED = dc.medicare()


def window(t0, ages=A20, ccr_years=None):
    """Features at start year t0 and Medicare growth t0 -> t0+5 (percent).
    ccr_years: the 5-year span the cohort-change ratios come from (default: the 5 years before t0)."""
    c0, c1 = ccr_years or (t0 - 5, t0)
    nat = dc.national_ccr(ages, c0, c1)
    cty = dc.county_ccr(ages, c0, c1, nat)
    p = ages.xs(t0, level='year').loc[cty.index]
    P = p[dc.BINS].values
    cur65 = P[:, dc.I65:].sum(1)
    g_nat = dc.project(P, nat)[:, dc.I65:].sum(1) / cur65
    g_cty = dc.project(P, cty.values)[:, dc.I65:].sum(1) / cur65
    f = pd.DataFrame({'g65_nat': g_nat, 'g65_cty': g_cty, 'pop': p['pop'].values,
                      'share5564': P[:, dc.I55:dc.I65].sum(1) / p['pop'].values * 100,
                      'share65': cur65 / p['pop'].values * 100}, index=cty.index)
    old65 = ages.xs(c0, level='year')[dc.BINS[dc.I65:]].sum(axis=1).reindex(cty.index)
    f['prev65'] = (cur65 / old65.values - 1) * 100 if c1 == t0 else np.nan
    m0 = MED.xs(t0, level='year')
    f = f.join(m0, how='inner')
    f['tot_t1'] = MED.xs(t0 + 5, level='year').tot.reindex(f.index) if t0 + 5 <= 2025 else np.nan
    f['tot_m2'] = MED.xs(t0 - 2, level='year').tot.reindex(f.index)
    f['tot_m5'] = MED.xs(t0 - 5, level='year').tot.reindex(f.index) if t0 - 5 >= 2013 else np.nan
    # Medicare = aged + disabled; the aged part grows like the county's 65+ population, the disabled part is held flat.
    f['age_nat'] = ((f.aged * f.g65_nat + f.dsbld) / f.tot - 1) * 100
    f['age_cty'] = ((f.aged * f.g65_cty + f.dsbld) / f.tot - 1) * 100
    f['mom'] = (f.tot / f.tot_m2 - 1) * 100 * 2.5
    f['prev5'] = (f.tot / f.tot_m5 - 1) * 100
    mig = COMP.netmig.unstack()[[t0 - 3, t0 - 2, t0 - 1, t0]].sum(axis=1)
    f['mig'] = (mig.reindex(f.index) / f['pop'] * 100 * 1.25)
    perm = PERM.unstack()[[t0 - 4, t0 - 3, t0 - 2, t0 - 1, t0]].sum(axis=1)
    f['perm'] = perm.reindex(f.index).fillna(0) / f['pop'] * 100
    f['y'] = (f.tot_t1 / f.tot - 1) * 100
    f['st'] = f.index.str[:2]
    f = f[(f.tot >= 300) & (f.tot_m2 >= 300)]
    return f.replace([np.inf, -np.inf], np.nan)


def metrics(y, p, w):
    top = y >= np.quantile(y, 0.8); ptop = p >= np.quantile(p, 0.8)
    return {'MAE_pp': float(np.mean(np.abs(y - p))), 'MAE_pp_weighted': float(np.average(np.abs(y - p), weights=w)),
            'R2': float(1 - np.sum((y - p) ** 2) / np.sum((y - y.mean()) ** 2)),
            'spearman': float(spearmanr(y, p)[0]) if np.std(p) > 0 else 0.0,
            'top20_precision': float((top & ptop).sum() / ptop.sum()) if np.std(p) > 0 else 0.2}


MODELS = {  # name -> feature list for a linear fit (None = use a raw column with no fitting)
    'zero growth': ('const', 0.0),
    'national average growth': [],
    'previous 5-yr growth (raw)': ('raw', 'prev5'),
    'previous growth (fitted)': ['prev5'],
    'previous Census 65+ growth (fitted)': ['prev65'],
    'previous Census 65+ and Medicare momentum (fitted)': ['prev65', 'mom'],
    'recent 2-yr momentum (fitted)': ['mom'],
    'aging only, national rates (raw, no fitting)': ('raw', 'age_nat'),
    'aging + past county migration (raw Hamilton-Perry)': ('raw', 'age_cty'),
    'aging (fitted)': ['age_nat'],
    'aging + momentum': ['age_nat', 'mom'],
    'aging + momentum + net migration': ['age_nat', 'mom', 'mig'],
    'aging + momentum + net migration + permits': ['age_nat', 'mom', 'mig', 'perm'],
    'aging + momentum + permits': ['age_nat', 'mom', 'perm'],
    'Hamilton-Perry + momentum + net migration + permits': ['age_cty', 'mom', 'mig', 'perm'],
    'momentum + net migration + permits (no aging)': ['mom', 'mig', 'perm'],
    'Hamilton-Perry + fitted shift': ('offset', 'age_cty', []),
    'Hamilton-Perry + fitted permits correction': ('offset', 'age_cty', ['perm']),
    'Hamilton-Perry + fitted migration correction': ('offset', 'age_cty', ['mig']),
    'Hamilton-Perry + fitted permits and migration correction': ('offset', 'age_cty', ['perm', 'mig']),
}


def predict(spec, tr, te):
    if isinstance(spec, tuple) and spec[0] == 'offset':
        base, xs = spec[1], spec[2]
        if not xs:
            return te[base].values + np.average(tr.y - tr[base], weights=tr.tot)
        return te[base].values + LinearRegression().fit(tr[xs], tr.y - tr[base]).predict(te[xs])
    if isinstance(spec, tuple):
        return np.full(len(te), spec[1]) if spec[0] == 'const' else te[spec[1]].values
    if not spec:
        return np.full(len(te), np.average(tr.y, weights=tr.tot))
    return LinearRegression().fit(tr[spec], tr.y).predict(te[spec])


def cv(f, need):
    f = f.dropna(subset=['y'] + need)
    res = {}
    for name, spec in MODELS.items():
        p = np.zeros(len(f))
        for tr, te in state_folds(f.st.values):
            p[te] = predict(spec, f.iloc[tr], f.iloc[te])
        res[name] = metrics(f.y.values, p, f.tot.values)
    return res, len(f)


def oot(train, test, need):
    train, test = train.dropna(subset=['y'] + need), test.dropna(subset=['y'] + need)
    res = {}
    for name, spec in MODELS.items():
        if isinstance(spec, list) and 'prev5' in spec:
            continue
        res[name] = metrics(test.y.values, predict(spec, train, test), test.tot.values)
    return res, len(train), len(test)


def census65_test():
    """Same-vintage Census check: predict county 65+ population growth 2015->2020 from the 2015 age structure."""
    nat = dc.national_ccr(A20, 2010, 2015)
    p15, p20, p10 = (A20.xs(y, level='year') for y in (2015, 2020, 2010))
    idx = p15.index.intersection(p20.index).intersection(p10.index)
    P = p15.loc[idx, dc.BINS].values
    c15, c20, c10 = P[:, dc.I65:].sum(1), p20.loc[idx, dc.BINS].values[:, dc.I65:].sum(1), p10.loc[idx, dc.BINS].values[:, dc.I65:].sum(1)
    y = (c20 / c15 - 1) * 100
    pred_age = (dc.project(P, nat)[:, dc.I65:].sum(1) / c15 - 1) * 100
    prev = (c15 / c10 - 1) * 100
    cty = dc.county_ccr(A20, 2010, 2015, nat).reindex(idx).values
    Q = dc.project(P, cty)
    pred_hp = (Q[:, dc.I65:].sum(1) / c15 - 1) * 100
    keep = c15 >= 300
    a15, a20 = dc.age_groups(P).sum(1), dc.age_groups(p20.loc[idx, dc.BINS].values).sum(1)
    a10 = dc.age_groups(p10.loc[idx, dc.BINS].values).sum(1)
    ya, hpa, preva = [(v[keep]) for v in ((a20 / a15 - 1) * 100, (dc.age_groups(Q).sum(1) / a15 - 1) * 100, (a15 / a10 - 1) * 100)]
    y, pred_age, prev, w, pred_hp = y[keep], pred_age[keep], prev[keep], c15[keep], pred_hp[keep]
    out = {'aging only, national rates (no fitting)': metrics(y, pred_age, w),
           'aging + past county migration (Hamilton-Perry, no fitting)': metrics(y, pred_hp, w),
           'previous 5-yr 65+ growth (2010->2015)': metrics(y, prev, w),
           'national average growth': metrics(y, np.full(len(y), np.average(y, weights=w)), w),
           'zero growth': metrics(y, np.zeros(len(y)), w)}
    pop15, pop20, pop10 = p15.loc[idx, 'pop'].values[keep], p20.loc[idx, 'pop'].values[keep], p10.loc[idx, 'pop'].values[keep]
    yp = (pop20 / pop15 - 1) * 100
    out_pop = {'adults 18+: Hamilton-Perry (no fitting)': metrics(ya, hpa, a15[keep]),
               'adults 18+: previous 5-yr growth': metrics(ya, preva, a15[keep]),
               'adults 18+: zero growth': metrics(ya, np.zeros(len(ya)), a15[keep]),
               'previous 5-yr growth (2010->2015)': metrics(yp, (pop15 / pop10 - 1) * 100, pop15),
               'national average growth': metrics(yp, np.full(len(yp), np.average(yp, weights=pop15)), pop15),
               'zero growth': metrics(yp, np.zeros(len(yp)), pop15)}
    return out, out_pop, int(keep.sum())


if __name__ == '__main__':
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 10); pd.set_option('display.max_colwidth', 60)
    out = {}
    w19 = window(2019)
    res, n = cv(w19, ['prev5', 'mom', 'mig', 'perm', 'age_nat', 'age_cty', 'prev65'])
    out['medicare_2019_2024_cv'] = {'n_counties': n, 'held_out': '10 folds of whole states', 'results': res}
    print(f'\nA. Medicare beneficiaries growth 2019->2024, leave-states-out CV, {n} counties')
    print(pd.DataFrame(res).T.round(3))

    w15, w20 = window(2015), window(2020)
    need = ['mom', 'mig', 'perm', 'age_nat', 'age_cty', 'prev65']
    res, ntr, nte = oot(w15, w20, need)
    out['medicare_oot_fit2015_test2020'] = {'n_train': ntr, 'n_test': nte, 'held_out': 'out of time: fit 2015->2020, test 2020->2025',
                                            'results': res}
    print(f'\nB. Out of time: fit on 2015->2020, predict 2020->2025 ({nte} counties). Previous-5-yr rows use 2015->2020 growth.')
    print(pd.DataFrame(res).T.round(3))

    res, n = cv(w20, need + ['prev5'])
    out['medicare_2020_2025_cv'] = {'n_counties': n, 'held_out': '10 folds of whole states', 'results': res}
    print(f'\nC. Medicare growth 2020->2025, leave-states-out CV, {n} counties')
    print(pd.DataFrame(res).T.round(3))

    c65, cpop, n = census65_test()
    out['census65_2015_2020'] = {'n_counties': n, 'held_out': 'parameter-free (cohort ratios from 2010->2015 only)', 'results': c65}
    out['census_pop_2015_2020'] = {'n_counties': n, 'held_out': 'parameter-free', 'results': cpop}
    print(f'\nD. Census 65+ population growth 2015->2020 (same vintage), {n} counties'); print(pd.DataFrame(c65).T.round(3))
    print('\nE. Census total population growth 2015->2020'); print(pd.DataFrame(cpop).T.round(3))

    stale = window(2019, ccr_years=(2010, 2015)).dropna(subset=['y', 'prev5'])
    st = {'aging + county migration from 2010->2015 ratios (4 years stale)': metrics(stale.y.values, stale.age_cty.values, stale.tot.values),
          'previous 5-yr growth (raw)': metrics(stale.y.values, stale.prev5.values, stale.tot.values)}
    out['medicare_2019_2024_stale_ratios'] = {'n_counties': len(stale), 'held_out': 'parameter-free; ratios end 4 years before the start year, as in the live forecast', 'results': st}
    print(f'\nF. Staleness check: 2019->2024 using cohort ratios from 2010->2015 ({len(stale)} counties)'); print(pd.DataFrame(st).T.round(3))

    f = w19.dropna(subset=['y'])
    print('\nCorrelations with actual 2019->2024 Medicare growth:')
    print(f[['y', 'age_nat', 'age_cty', 'mom', 'prev5', 'mig', 'perm', 'share5564', 'share65']].corr()['y'].round(3))
    lr = LinearRegression().fit(f.dropna(subset=['mig'])[['age_nat', 'mom', 'mig', 'perm']], f.dropna(subset=['mig']).y)
    print('full-sample coefficients (aging, momentum, migration, permits):', lr.coef_.round(3), round(lr.intercept_, 3))
    out['national'] = {'medicare_growth_2019_2024_pct': float((MED.xs(2024, level='year').tot.sum() / MED.xs(2019, level='year').tot.sum() - 1) * 100),
                       'medicare_growth_2020_2025_pct': float((MED.xs(2025, level='year').tot.sum() / MED.xs(2020, level='year').tot.sum() - 1) * 100)}
    json.dump(out, open(os.path.join(dc.ROOT, 'results', 'demand_backtest.json'), 'w'), indent=1)


def robustness():
    """Shrinkage strength for county ratios, and where the out-of-time gain comes from."""
    out = {}
    base_ccr = dc.county_ccr
    for k in (100, 400, 1600):
        dc.county_ccr = lambda a, t0, t1, nat, k=k: base_ccr(a, t0, t1, nat, k)
        tr, te = window(2015).dropna(subset=['y', 'age_cty']), window(2020).dropna(subset=['y', 'age_cty'])
        p = predict(MODELS['Hamilton-Perry + fitted shift'], tr, te)
        out[f'shrinkage_k_{k}'] = metrics(te.y.values, p, te.tot.values)
    dc.county_ccr = base_ccr
    tr, te = window(2015).dropna(subset=['y', 'prev65', 'age_cty']), window(2020).dropna(subset=['y', 'prev65', 'age_cty'])
    e_m = np.abs(te.y - predict(MODELS['Hamilton-Perry + fitted shift'], tr, te))
    e_b = np.abs(te.y - predict(MODELS['previous Census 65+ growth (fitted)'], tr, te))
    out['share_of_counties_model_closer'] = float((e_m < e_b).mean())
    terc = pd.qcut(te.tot, 3, labels=['small', 'medium', 'large'])
    out['MAE_by_size'] = {str(g): {'model': float(e_m[terc == g].mean()), 'baseline': float(e_b[terc == g].mean())} for g in ['small', 'medium', 'large']}
    return out


if __name__ == '__main__':
    rb = robustness()
    out['robustness_oot'] = rb
    print('\nG. Robustness (out of time, 2020->2025):')
    print({k: round(v['MAE_pp'], 3) for k, v in rb.items() if k.startswith('shrink')})
    print('share of counties where the cohort model is closer than fitted trend:', round(rb['share_of_counties_model_closer'], 3))
    print('MAE by county size:', {g: {k: round(x, 2) for k, x in v.items()} for g, v in rb['MAE_by_size'].items()})
    json.dump(out, open(os.path.join(dc.ROOT, 'results', 'demand_backtest.json'), 'w'), indent=1)
