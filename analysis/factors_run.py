"""Factor study: which local factors add signal to Medicare patient growth beyond aging and migration?

Run from the project root:  python -I analysis/factors_run.py   (after analysis/factors_fetch.py)
Writes results/factors.json and prints the table used in results/factors_report.md.

Primary target: 2019 -> 2024 change in Original Medicare beneficiaries with an E&M visit, minus the cohort-model
growth (aging plus migration) for total Medicare. Replication: 2015 -> 2020 with factors measured at 2015.
Held-out test: 20 rounds, each holding out 10 randomly drawn whole states."""
import os, sys, json, zipfile, csv

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.append(os.path.join(os.environ.get('APPDATA', ''), 'Python', 'Python314', 'site-packages'))
import numpy as np
import pandas as pd

import factors_common as fc
from factors_common import FAC, ROOT, STATE_ABBR, norm_name

START = 2019
REP = 2015


# ---------- factor builders: each returns a Series indexed by 5-digit FIPS, measured at year t ----------

_GAZ = None


def _gazetteer_lookup():
    global _GAZ
    if _GAZ is None:
        gz = zipfile.ZipFile(os.path.join(FAC, 'gaz', '2020_Gaz_counties_national.zip'))
        g = pd.read_csv(gz.open(gz.namelist()[0]), sep='\t', dtype=str)
        g.columns = [c.strip() for c in g.columns]
        _GAZ = {(r.USPS, norm_name(r.NAME)): r.GEOID.zfill(5) for r in g.itertuples()}
    return _GAZ


def f_air_unhealthy(t):
    """Share of monitored days with AQI Unhealthy, Very Unhealthy or Hazardous (percent). Wildfire smoke shows here."""
    p = os.path.join(FAC, 'aqi', f'annual_aqi_by_county_{t}.csv')
    a = pd.read_csv(p)
    key = _gazetteer_lookup()
    a['fips'] = [key.get((STATE_ABBR.get(s, '?'), norm_name(c))) for s, c in zip(a.State, a.County)]
    a = a.dropna(subset=['fips'])
    bad = a['Unhealthy Days'] + a['Very Unhealthy Days'] + a['Hazardous Days']
    return pd.Series((bad / a['Days with AQI'] * 100).values, index=a.fips.values).groupby(level=0).mean()


def _cbp(year):
    """County employment by sector from County Business Patterns (all-sector row is '------')."""
    yy = str(year)[-2:]
    z = zipfile.ZipFile(os.path.join(FAC, 'cbp', f'cbp{yy}co.zip'))
    with z.open(z.namelist()[0]) as fh:
        d = pd.read_csv(fh, dtype=str, low_memory=False)
    d.columns = [c.lower() for c in d.columns]
    d = d[['fipstate', 'fipscty', 'naics', 'emp']].copy()
    d['fips'] = d.fipstate.str.zfill(2) + d.fipscty.str.zfill(3)
    d['emp'] = pd.to_numeric(d.emp, errors='coerce')
    return d


def f_industry_share(t, naics):
    """Share of county employment in one sector (percent). naics: CBP code, e.g. '21----' mining."""
    d = _cbp(t)
    tot = d[d.naics == '------'].set_index('fips').emp
    sec = d[d.naics == naics].set_index('fips').emp
    return (sec / tot.reindex(sec.index) * 100).dropna()


def f_job_growth(t):
    """Total county employment growth over the five years before t (percent), CBP."""
    a = _cbp(t - 5)
    b = _cbp(t)
    ta = a[a.naics == '------'].set_index('fips').emp
    tb = b[b.naics == '------'].set_index('fips').emp
    return ((tb / ta.reindex(tb.index) - 1) * 100).dropna()


def _pos(year):
    """Provider of Services (QIES 'other' file) with the FIPS county of each provider.
    Ends: year 2014 -> POS_OTHER_DEC14, 2019 -> POS_OTHER_DEC19."""
    p = os.path.join(FAC, 'hospitals', f'pos_other_dec{str(year)[-2:]}.csv')
    x = pd.read_csv(p, dtype=str, low_memory=False, encoding='latin-1',
                    usecols=['PRVDR_NUM', 'PRVDR_CTGRY_CD', 'FIPS_STATE_CD', 'FIPS_CNTY_CD', 'PGM_TRMNTN_CD',
                             'TRMNTN_EXPRTN_DT', 'FAC_NAME'])
    x['fips'] = x.FIPS_STATE_CD.str.zfill(2) + x.FIPS_CNTY_CD.str.zfill(3)
    x['prvdr'] = x.PRVDR_NUM.str.zfill(6)
    return x


def hospital_closures(t0=START):
    """Hospitals open at the end of 2014 (POS, category 01) that had terminated by the end of 2019, with the
    termination year. Returns a DataFrame of closures with the county FIPS and closure year."""
    a = _pos(2014)
    b = _pos(2019)
    open14 = a[(a.PRVDR_CTGRY_CD == '01') & (a.PGM_TRMNTN_CD == '00')]
    # Code 01 = voluntary termination (closure). Code 07 is mostly ownership changes that keep a hospital open:
    # only 1 of 55 code-07 terminations matches a Sheps closure name, against 33 of 65 for code 01.
    bb = b[b.prvdr.isin(open14.prvdr) & (b.PGM_TRMNTN_CD == '01')].copy()
    bb['year'] = pd.to_numeric(bb.TRMNTN_EXPRTN_DT.str[:4], errors='coerce')
    fips_map = open14.set_index('prvdr').fips
    bb['fips'] = bb.prvdr.map(fips_map)
    return bb.dropna(subset=['fips', 'year'])[['prvdr', 'FAC_NAME', 'fips', 'year']]


def county_adjacency():
    adj = {}
    with open(os.path.join(FAC, 'gaz', 'county_adjacency.txt'), encoding='latin-1') as fh:
        cur = None
        for row in csv.reader(fh, delimiter='\t'):
            if len(row) < 4:
                continue
            if row[1].strip():
                cur = row[1].strip().zfill(5)
            nb = row[3].strip().zfill(5)
            if cur and nb and nb != cur:
                adj.setdefault(cur, set()).add(nb)
    return adj


def f_closures_neighbours(t, own=False):
    """Hospital closures in neighbouring counties (or own county) during the five years to t."""
    cl = hospital_closures()
    cl = cl[(cl.year > t - 5) & (cl.year <= t)]
    cnt = cl.groupby('fips').size()
    adj = county_adjacency()
    idx = sorted(set(adj) | set(cnt.index))
    if own:
        return pd.Series({f: float(cnt.get(f, 0)) for f in idx})
    return pd.Series({f: float(sum(cnt.get(n, 0) for n in adj.get(f, set()))) for f in idx})


def f_dialysis_stations(t, added=False):
    """Dialysis stations per 100,000 residents at year t, or stations added in the five years to t.
    Facilities are matched from the CMS dialysis facility report to POS provider numbers."""
    def stations(y):
        dfr = zipfile.ZipFile(os.path.join(FAC, 'dialysis', f'dfr_data_{y}.zip'))
        d = pd.read_csv(dfr.open(f'DFR_Data_{y}.csv'), dtype={'provfs': str}, low_memory=False,
                        usecols=['provfs', 'totstas_f'])
        d['prvdr'] = d.provfs.astype(str).str.replace(r'[^0-9]', '', regex=True).str.zfill(6)
        d['stations'] = pd.to_numeric(d.totstas_f, errors='coerce')
        p = _pos(y)
        p = p[p.PRVDR_CTGRY_CD == '09'].drop_duplicates('prvdr').set_index('prvdr').fips
        d['fips'] = d.prvdr.map(p)
        d = d.dropna(subset=['fips'])
        return d.groupby('fips').stations.sum()
    s_now = stations(t)
    pop = fc.cohort_window(t)['pop']
    if not added:
        return (s_now / pop.reindex(s_now.index) * 1e5).dropna()
    s_before = stations(t - 5)
    diff = (s_now.reindex(s_before.index.union(s_now.index)).fillna(0)
            - s_before.reindex(s_before.index.union(s_now.index)).fillna(0))
    return (diff / pop.reindex(diff.index) * 1e5).dropna()


def f_overdose(t):
    """CDC model-based drug poisoning death rate per 100,000 residents in year t."""
    o = pd.read_csv(os.path.join(FAC, 'overdose', 'dpm_rpvx-m2md.csv'), dtype={'FIPS': str})
    o = o[o.Year == t]
    return pd.Series(o['Model-based Death Rate'].values, index=o.FIPS.str.zfill(5).values).dropna()


def f_veterans(t):
    """Veterans per 1,000 residents: VA VetPop2023 county veteran count at 9/30/2023 over the t population.
    VetPop2023 has no earlier column, so the count is from 2023 (not the start year). See the report."""
    import openpyxl
    wb = openpyxl.load_workbook(os.path.join(FAC, 'vets', '9L_VetPop2023_County_NCVAS.xlsx'), read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    hdr_i = next(i for i, r in enumerate(rows) if r and r[0] == 'FIPS')
    hdr = rows[hdr_i]
    col = hdr.index('9/30/2023')
    vals = {}
    for r in rows[hdr_i + 1:]:
        if r and r[0] and isinstance(r[col], (int, float)):
            vals[str(r[0]).zfill(5)] = float(r[col])
    v = pd.Series(vals)
    pop = fc.cohort_window(t)['pop']
    return (v / pop.reindex(v.index) * 1000).dropna()


def f_ma_penetration(t):
    """Medicare Advantage share of beneficiaries (control, not a factor): Geographic Variation MA participation rate."""
    g = fc.load_gv()
    return g.xs(t, level='year').ma_pen.dropna()


# ---------- factor table ----------

NOTES = {
    'air_unhealthy_day_share': 'Share of days with an AQI reading that were unhealthy or worse. Only 984 counties could be matched to AQI data, so the test covers that subset.',
    'industry_mining_share': 'Share of private employment, County Business Patterns, start year.',
    'industry_manufacturing_share': 'Share of private employment, County Business Patterns, start year.',
    'industry_ag_support_share': 'Share of private employment, County Business Patterns, start year.',
    'industry_construction_share': 'Share of private employment, County Business Patterns, start year.',
    'job_growth_5y': 'Employment growth over the five years before the start year.',
    'hospital_closures_neighbours_5y': 'Closures are voluntary terminations (POS code 01) of hospitals open in 2014. The definition is broader than the Sheps rural list (283 vs 65 names).',
    'hospital_closures_own_5y': 'Same closure definition as the neighbour factor, counted in the county itself.',
    'dialysis_stations_per_100k': 'Dialysis stations from DFR, matched to POS category 09 provider numbers, per 100k start-year population.',
    'dialysis_stations_added_5y_per_100k': 'Stations added between 2014 and 2019 per 100k. Matching uses 6-digit CMS provider numbers.',
    'drug_poisoning_death_rate': 'CDC model-based county rate (rpvx-m2md). Pre-2020 CDC VSRR county files were not downloaded.',
    'veterans_per_1000': 'VetPop counts are dated 9/30/2023 and divided by the start-year population, so this is not a start-year measure. No ACS API key was available for an alternative.',
}

FACTORS = [
    dict(name='air_unhealthy_day_share', specialty='Pulmonology, cardiology',
         hypothesis='Counties with more unhealthy air days (wildfire smoke, ozone, PM2.5) see faster growth in lung and heart patients.',
         source='https://aqs.epa.gov/aqsweb/airdata/annual_aqi_by_county_2019.zip (and _2015 for replication)',
         fn=lambda t: f_air_unhealthy(t), replication=True),
    dict(name='industry_mining_share', specialty='Pulmonology',
         hypothesis='More mining jobs (occupational dust and fumes exposure) mean faster growth in lung-disease patients.',
         source='Census County Business Patterns, cbp19co / cbp15co (naics 21----)',
         fn=lambda t: f_industry_share(t, '21----'), replication=True),
    dict(name='industry_manufacturing_share', specialty='Pulmonology, cardiology',
         hypothesis='More manufacturing jobs (occupational exposures) mean faster growth in lung and heart patients.',
         source='Census County Business Patterns (naics 31----)',
         fn=lambda t: f_industry_share(t, '31----'), replication=True),
    dict(name='industry_ag_support_share', specialty='Pulmonology',
         hypothesis='More agricultural-support jobs (pesticide, dust exposure) mean faster growth in lung-disease patients.',
         source='Census County Business Patterns (naics 115///)',
         fn=lambda t: f_industry_share(t, '115///'), replication=True),
    dict(name='industry_construction_share', specialty='Cardiology, primary care',
         hypothesis='More construction jobs (physically demanding, injury and heavy exposure) mean faster growth in heart patients.',
         source='Census County Business Patterns (naics 23----)',
         fn=lambda t: f_industry_share(t, '23----'), replication=True),
    dict(name='job_growth_5y', specialty='All (working-age in-migration)',
         hypothesis='Faster job growth over the prior five years draws working-age people in, adding patients later.',
         source='Census County Business Patterns, 2014 and 2019 county files',
         fn=lambda t: f_job_growth(t), replication=False),
    dict(name='hospital_closures_neighbours_5y', specialty='Hospital-based specialties (general, cardiology)',
         hypothesis='Hospital closures in neighbouring counties over the prior five years push patients into this county, so patient growth rises here.',
         source='CMS Provider of Services (POS_OTHER_DEC14, POS_OTHER_DEC19); Census county adjacency file',
         fn=lambda t: f_closures_neighbours(t, own=False), replication=False),
    dict(name='hospital_closures_own_5y', specialty='Hospital-based specialties',
         hypothesis='Hospital closures inside this county over the prior five years raise patient growth here.',
         source='CMS Provider of Services (POS_OTHER_DEC14, POS_OTHER_DEC19)',
         fn=lambda t: f_closures_neighbours(t, own=True), replication=False),
    dict(name='dialysis_stations_per_100k', specialty='Nephrology',
         hypothesis='Counties with more dialysis stations per resident have faster growth in kidney patients.',
         source='CMS Medicare Dialysis Facility reports (dfr_data_2014, dfr_data_2019) matched to POS provider numbers',
         fn=lambda t: f_dialysis_stations(t, added=False), replication=False),
    dict(name='dialysis_stations_added_5y_per_100k', specialty='Nephrology',
         hypothesis='Dialysis stations added in the prior five years lead to faster growth in kidney patients.',
         source='CMS Medicare Dialysis Facility reports (dfr_data_2014, dfr_data_2019)',
         fn=lambda t: f_dialysis_stations(t, added=True), replication=False),
    dict(name='drug_poisoning_death_rate', specialty='Psychiatry, depression care',
         hypothesis='Higher drug poisoning death rates signal more untreated mental illness, so psychiatry patient counts grow faster.',
         source='data.cdc.gov NCHS Drug Poisoning Mortality by County (rpvx-m2md, model-based)',
         fn=lambda t: f_overdose(t), replication=True),
    dict(name='veterans_per_1000', specialty='Cardiology, pulmonology, psychiatry',
         hypothesis='A higher veteran share raises heart, lung and psychiatric patient growth as veterans age.',
         source='VA VetPop2023 county table 9L (9/30/2023 counts), start-year population',
         fn=lambda t: f_veterans(t), replication=False),
]


def run():
    results = []
    df19 = fc.build_frame(START)[0]
    df15 = fc.build_frame(REP)[0]
    ma19 = f_ma_penetration(START)
    ma15 = f_ma_penetration(REP)
    df19['ma_pen'] = ma19.reindex(df19.index)
    df15['ma_pen'] = ma15.reindex(df15.index)
    print(f'Cohort frame {START}: {len(df19)} counties with the target. Frame {REP}: {len(df15)}.')
    print(f'Residual (E&M users change minus cohort growth): mean {df19.resid.mean():.2f}, sd {df19.resid.std():.2f} points.')
    print(f'Sensitivity residual (MA-adjusted): mean {df19.resid_adj.mean():.2f}, sd {df19.resid_adj.std():.2f} points; '
          f'corr with MA share {np.corrcoef(df19.dropna(subset=["resid_adj","ma_pen"]).ma_pen, df19.dropna(subset=["resid_adj","ma_pen"]).resid_adj)[0,1]:.3f}')
    print(f'Correlation of residual with the Medicare Advantage share at {START}: {np.corrcoef(df19.dropna(subset=["ma_pen"]).ma_pen, df19.dropna(subset=["ma_pen"]).resid)[0,1]:.3f}')

    ctrl_full = ['ma_pen', 'density_log', 'poverty']
    ctrl_noma = ['density_log', 'poverty']
    signals = {}
    for f in FACTORS:
        name = f['name']
        s19 = f['fn'](START).replace([np.inf, -np.inf], np.nan).dropna()
        df = df19.copy()
        df[name] = s19.reindex(df.index)
        # Replication frame: factor and controls measured at REP, target 2015 -> 2020
        rep = None
        if f['replication']:
            s15 = f['fn'](REP).replace([np.inf, -np.inf], np.nan).dropna()
            dr = df15.copy()
            dr[name] = s15.reindex(dr.index)
            rep = dr
        r = fc.run_tests(df, name, 'resid', ctrl_full)
        r_noma = fc.run_tests(df, name, 'resid', ctrl_noma)
        helps = r['err_with'] < r['err_base'] * 0.98
        adds = r['err_ctrl_factor'] < r['err_ctrl'] * 0.99
        rep_out = None
        if rep is not None:
            rep_out = fc.run_tests(rep, name, 'resid', ctrl_full)
            rep_ok = (rep_out['err_ctrl_factor'] < rep_out['err_ctrl'] * 0.99) and (np.sign(rep_out['corr_after_controls']) == np.sign(r['corr_after_controls']))
        if not (helps and adds):
            verdict = 'drop'
        elif rep is None:
            verdict = 'keep (single period only)'
        else:
            verdict = 'keep' if rep_ok else 'drop (did not replicate)'
        adj = fc.run_tests(df, name, 'resid_adj', ctrl_full)
        sens = {'target': 'E&M users per FFS beneficiary, scaled to all Medicare (sensitivity, not pre-declared)',
                'corr': round(adj['corr'], 4), 'corr_after_controls': round(adj['corr_after_controls'], 4),
                'err_base': round(adj['err_base'], 4), 'err_with': round(adj['err_with'], 4),
                'err_ctrl': round(adj['err_ctrl'], 4), 'err_ctrl_factor': round(adj['err_ctrl_factor'], 4),
                'adds_beyond_controls': bool(adj['err_ctrl_factor'] < adj['err_ctrl'] * 0.99)}
        sec = {}
        for tgt in ('resid_ip', 'resid_er'):
            rr = fc.run_tests(df, name, tgt, ctrl_full)
            sec[tgt] = {'corr': rr['corr'], 'err_ctrl': rr['err_ctrl'], 'err_ctrl_factor': rr['err_ctrl_factor']}
        row = {
            'name': name, 'specialty': f['specialty'], 'hypothesis': f['hypothesis'], 'source_url': f['source'],
            'n_counties': r['n_counties'], 'corr': round(r['corr'], 4), 'corr_after_controls': round(r['corr_after_controls'], 4),
            'err_base': round(r['err_base'], 4), 'err_with': round(r['err_with'], 4),
            'err_ctrl': round(r['err_ctrl'], 4), 'err_ctrl_factor': round(r['err_ctrl_factor'], 4),
            'err_ctrl_noma': round(r_noma['err_ctrl'], 4), 'err_ctrl_factor_noma': round(r_noma['err_ctrl_factor'], 4),
            'verdict': verdict,
            'replication': None if rep_out is None else {
                'period': f'{REP}->{REP+5}', 'n_counties': rep_out['n_counties'], 'corr': round(rep_out['corr'], 4),
                'corr_after_controls': round(rep_out['corr_after_controls'], 4),
                'err_ctrl': round(rep_out['err_ctrl'], 4), 'err_ctrl_factor': round(rep_out['err_ctrl_factor'], 4)},
            'secondary_targets': sec,
            'sensitivity_adjusted_target': sens,
            'note': NOTES.get(name, ''),
        }
        results.append(row)
        print(f"\n{name} ({r['n_counties']} counties): corr {r['corr']:+.3f}, partial corr after controls {r['corr_after_controls']:+.3f}")
        print(f"  held-out MAE: intercept-only {r['err_base']:.3f} | factor {r['err_with']:.3f} | controls {r['err_ctrl']:.3f} | controls+factor {r['err_ctrl_factor']:.3f}")
        print(f"  without MA control: controls {r_noma['err_ctrl']:.3f} | controls+factor {r_noma['err_ctrl_factor']:.3f}")
        if rep_out is not None:
            print(f"  replication {REP}->{REP+5} ({rep_out['n_counties']} counties): partial corr {rep_out['corr_after_controls']:+.3f}, controls {rep_out['err_ctrl']:.3f} vs controls+factor {rep_out['err_ctrl_factor']:.3f}")
        print(f"  sensitivity (MA-adjusted target): corr {adj['corr']:+.3f}, controls {adj['err_ctrl']:.3f} vs controls+factor {adj['err_ctrl_factor']:.3f}")
        print(f"  verdict: {verdict}")
        # county signals: kept factors only, start-year values
        if verdict.startswith('keep'):
            for fips, v in s19.items():
                signals.setdefault(fips, {})[name] = round(float(v), 4)

    # the closure counts as a sanity check against Sheps' published list
    import re
    cl = hospital_closures()
    cl1 = cl[(cl.year >= 2015) & (cl.year <= 2019)]
    counts = int(cl1.shape[0])
    nm = lambda x: re.sub(r'[^a-z0-9]', '', str(x).lower())
    sheps_h = pd.read_html(os.path.join(FAC, 'hospitals', 'sheps_closures.html'))[1]
    sheps = set(nm(x) for x in sheps_h[sheps_h['Closure Year'].between(2015, 2019)].Hospital)
    matched = len(sheps & set(nm(x) for x in cl1.FAC_NAME))
    print(f'\nHospital closures 2015-2019 in POS (code 01, open in 2014): {counts}. Sheps list, same years: 65 names; '
          f'{matched} matched by name.')

    final = {
        'meta': {'title': 'Factors that add signal to Medicare patient growth beyond aging and migration',
                 'start_year': START, 'end_year': START + 5, 'replication_start_year': REP,
                 'held_out': '20 rounds, each holding out 10 randomly drawn whole states (seeded)',
                 'controls_full': ctrl_full, 'controls_noma': ctrl_noma,
                 'keep_rule': 'held-out MAE must beat intercept-only by 2%, and beat controls-only by 1% after adding the factor; '
                              'replicated for 2015->2020 where available',
                 'closures_2015_2019_pos': counts, 'closures_2015_2019_sheps': 65,
                 'closures_2015_2019_sheps_name_matches': matched},
        'target': {'name': 'Change in Original Medicare beneficiaries with an E&M visit, 2019->2024, minus cohort-model growth (percentage points)',
                   'years': [START, START + 5], 'source': 'CMS Medicare Geographic Variation public use file (2014-2024), county rows, all ages'},
        'factors': results,
        'county_signals': signals,
    }
    with open(os.path.join(ROOT, 'results', 'factors.json'), 'w') as fh:
        json.dump(final, fh, indent=1)
    print('\nWrote results/factors.json')


if __name__ == '__main__':
    run()
