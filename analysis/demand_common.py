"""Shared loaders for the demand-momentum analysis.
All inputs live in data-raw/demand/ (Census population estimates, Census building permits,
CMS Medicare Monthly Enrollment, CDC NHIS adult summary statistics, CDC PLACES)."""
import glob, os
import numpy as np, pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
RAW = os.path.join(ROOT, 'data-raw', 'demand')
BINS = ['AGE04', 'AGE59', 'AGE1014', 'AGE1519', 'AGE2024', 'AGE2529', 'AGE3034', 'AGE3539', 'AGE4044',
        'AGE4549', 'AGE5054', 'AGE5559', 'AGE6064', 'AGE6569', 'AGE7074', 'AGE7579', 'AGE8084', 'AGE85PLUS']
I65 = 13          # index of the 65-69 bin
I55 = 11          # index of the 55-59 bin


def _ages(files, yearmap):
    out = []
    for f in files:
        x = pd.read_csv(f, encoding='latin-1', dtype={'STATE': str, 'COUNTY': str})
        x = x[x.SUMLEV.astype(int) == 50]
        x = x[x.YEAR.isin(yearmap)]
        x['fips'] = x.STATE.str.zfill(2) + x.COUNTY.str.zfill(3)
        x['year'] = x.YEAR.map(yearmap)
        out.append(x[['fips', 'year', 'POPESTIMATE'] + [b + '_TOT' for b in BINS]])
    a = pd.concat(out)
    a.columns = ['fips', 'year', 'pop'] + BINS
    return a.set_index(['fips', 'year']).astype(float)


def ages_v2020():
    """Vintage 2020 county estimates by 5-year age, July 1 of 2010-2020 (2010-2020 census base)."""
    ym = {c: 2007 + c for c in range(3, 13)}; ym[14] = 2020
    return _ages(sorted(glob.glob(os.path.join(RAW, 'agesex2020', 'CC-EST2020-AGESEX-*.csv'))), ym)


def ages_v2024():
    """Vintage 2024 county estimates by 5-year age, July 1 of 2020-2024 (2020 census base)."""
    return _ages([os.path.join(RAW, 'cc-est2024-agesex-all.csv')], {2: 2020, 3: 2021, 4: 2022, 5: 2023, 6: 2024})


def national_ccr(ages, t0, t1):
    """National cohort-change ratios over t0->t1 (5 years): survivors of each 5-year bin into the next bin.
    They fold in national mortality and national net migration (mostly international)."""
    n0, n1 = ages.xs(t0, level='year')[BINS].sum().values, ages.xs(t1, level='year')[BINS].sum().values
    ccr = np.ones(len(BINS))
    ccr[:-2] = n1[1:-1] / n0[:-2]
    ccr[-2] = n1[-1] / (n0[-2] + n0[-1])
    return ccr


def county_ccr(ages, t0, t1, nat, k=400.0):
    """County cohort-change ratios (Hamilton-Perry), shrunk toward the national ratio; k = pseudo-count."""
    p0, p1 = ages.xs(t0, level='year')[BINS], ages.xs(t1, level='year')[BINS]
    p0, p1 = p0.align(p1, join='inner', axis=0)
    a0, a1 = p0.values, p1.values
    base = np.zeros_like(a0); surv = np.zeros_like(a0)
    base[:, :-2], surv[:, :-2] = a0[:, :-2], a1[:, 1:-1]
    base[:, -2], surv[:, -2] = a0[:, -2] + a0[:, -1], a1[:, -1]
    ccr = (surv + k * nat) / (base + k)
    ccr[:, -1] = 1.0
    return pd.DataFrame(ccr, index=p0.index, columns=BINS)


def project(p, ccr):
    """Age a county's 5-year bins forward 5 years. p: (n,18) counts; ccr: (18,) or (n,18)."""
    p = np.asarray(p, float); c = np.broadcast_to(ccr, p.shape)
    q = np.zeros_like(p)
    q[:, 1:-1] = p[:, :-2] * c[:, :-2]
    q[:, -1] = (p[:, -2] + p[:, -1]) * c[:, -2]
    q[:, 0] = p[:, 0]
    return q


def components():
    """Net migration and population by county and year from both vintages."""
    a = pd.read_csv(os.path.join(RAW, 'co-est2020-alldata.csv'), encoding='latin-1', dtype={'STATE': str, 'COUNTY': str})
    b = pd.read_csv(os.path.join(RAW, 'co-est2024-alldata.csv'), encoding='latin-1', dtype={'STATE': str, 'COUNTY': str})
    rows = []
    for x, yrs in ((a, range(2011, 2021)), (b, range(2021, 2025))):
        x = x[x.SUMLEV.astype(int) == 50].copy()
        x['fips'] = x.STATE + x.COUNTY
        for y in yrs:
            rows.append(pd.DataFrame({'fips': x.fips, 'year': y, 'netmig': x[f'NETMIG{y}'], 'pop': x[f'POPESTIMATE{y}'],
                                      'domesticmig': x[f'DOMESTICMIG{y}']}))
    return pd.concat(rows).set_index(['fips', 'year']).astype(float)


def permits():
    """New housing units authorized (all building sizes) by county and year, Census Building Permits Survey."""
    rows = []
    for f in sorted(glob.glob(os.path.join(RAW, 'bps', 'co*a.txt'))):
        x = pd.read_csv(f, skiprows=3, header=None, dtype=str)
        x = x[x[1].notna() & x[2].notna()]
        u = sum(pd.to_numeric(x[c], errors='coerce').fillna(0) for c in (7, 10, 13, 16))
        rows.append(pd.DataFrame({'fips': x[1].str.zfill(2) + x[2].str.zfill(3), 'year': int(os.path.basename(f)[2:6]), 'units': u.values}))
    return pd.concat(rows).groupby(['fips', 'year']).units.sum()


def medicare():
    """CMS Medicare Monthly Enrollment, annual county rows (2013-2025): total, aged and disabled beneficiaries."""
    m = pd.read_csv(os.path.join(RAW, 'medicare_county_annual.csv'), dtype={'BENE_FIPS_CD': str})
    m['fips'] = m.BENE_FIPS_CD.str.zfill(5); m['year'] = m.YEAR.astype(int)
    m = m.set_index(['fips', 'year'])[['TOT_BENES', 'AGED_TOT_BENES', 'DSBLD_TOT_BENES']].apply(pd.to_numeric, errors='coerce')
    m.columns = ['tot', 'aged', 'dsbld']
    return m


def nhis_age_profiles():
    """National prevalence (%) by age group, NHIS adult summary statistics, mean of 2023 and 2024.
    Groups: 18-44, 45-64, 65-74, 75+. Stroke is not in this table, so the coronary heart disease profile stands in."""
    d = pd.read_csv(os.path.join(RAW, 'nhis', 'nhis_adult_summary.csv'))
    d.columns = ['o', 'gc', 'g', 'p', 'ci', 't', 'desc', 'y']
    d = d[(d.gc == 'Age groups with 75+') & d.y.isin([2023, 2024])]
    names = {'DIABETES': 'Diagnosed diabetes', 'CHD': 'Coronary heart disease', 'COPD': 'COPD, emphysema, chronic bronchitis',
             'CASTHMA': 'Current asthma', 'CANCER': 'Any type of cancer', 'DEPRESSION': 'Regularly had feelings of depression'}
    groups = ['18-44 years', '45-64 years', '65-74 years', '75 years and over']
    prof = {}
    for k, o in names.items():
        x = d[d.o == o].groupby('g').p.mean()
        prof[k] = np.array([x[g] for g in groups]) / 100
    prof['STROKE'] = prof['CHD']
    return prof


def age_groups(p):
    """Collapse 18 five-year bins to NHIS groups 18-44, 45-64, 65-74, 75+ (18-19 taken as 40% of 15-19)."""
    p = np.asarray(p, float)
    return np.stack([0.4 * p[:, 3] + p[:, 4:9].sum(1), p[:, 9:13].sum(1), p[:, 13:15].sum(1), p[:, 15:].sum(1)], 1)
