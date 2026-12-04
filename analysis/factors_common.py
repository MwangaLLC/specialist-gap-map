"""Shared loaders and the held-out test for the factor study.

Target: five-year change in Original Medicare beneficiaries with an evaluation-and-management (E&M) visit,
from the CMS Medicare Geographic Variation public use file (county rows). The residual is that change minus
the growth the cohort model predicts for total Medicare (aging plus each county's past migration; see
demand_backtest.window). Factors are measured at the start year and tested against the residual.

Every input lives in data-raw/factors/ (fetched by factors_fetch.py) or data-raw/demand/ (already on disk).
Run with `python -I analysis/factors_run.py`; the isolated flag hides the user site-packages, so this module
adds that folder back explicitly (pandas and xlrd are installed there)."""
import os, sys, io, csv, zipfile

APPDATA_SITE = os.path.join(os.environ.get('APPDATA', ''), 'Python', 'Python314', 'site-packages')
for p in (APPDATA_SITE, os.path.dirname(os.path.abspath(__file__))):
    if p not in sys.path:
        sys.path.append(p)

import numpy as np
import pandas as pd

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
FAC = os.path.join(ROOT, 'data-raw', 'factors')
STATE_ABBR = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA', 'Colorado': 'CO',
    'Connecticut': 'CT', 'Delaware': 'DE', 'District of Columbia': 'DC', 'Florida': 'FL', 'Georgia': 'GA',
    'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA', 'Kansas': 'KS',
    'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD', 'Massachusetts': 'MA',
    'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS', 'Missouri': 'MO', 'Montana': 'MT',
    'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH', 'New Jersey': 'NJ', 'New Mexico': 'NM',
    'New York': 'NY', 'North Carolina': 'NC', 'North Dakota': 'ND', 'Ohio': 'OH', 'Oklahoma': 'OK',
    'Oregon': 'OR', 'Pennsylvania': 'PA', 'Rhode Island': 'RI', 'South Carolina': 'SC', 'South Dakota': 'SD',
    'Tennessee': 'TN', 'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT', 'Virginia': 'VA', 'Washington': 'WA',
    'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY', 'Puerto Rico': 'PR'}
SUFFIXES = (' county', ' parish', ' borough', ' census area', ' municipality', ' city and borough', ' city')


def norm_name(s):
    s = str(s).strip().lower()
    for suf in SUFFIXES:
        if s.endswith(suf):
            s = s[: -len(suf)]
    return s.replace('.', '').replace("'", '').replace('-', ' ').strip()


# ---------- cohort model residual ----------

def cohort_window(t0):
    """Cohort-model features and the actual Medicare growth, from demand_backtest (already validated)."""
    import demand_backtest as db
    return db.window(t0)


def load_gv():
    """Medicare Geographic Variation, county rows, all-age totals: E&M users, inpatient users, MA participation."""
    g = pd.read_csv(os.path.join(FAC, 'gv_2014_2024.csv'), encoding='latin-1', dtype={'BENE_GEO_CD': str},
                    low_memory=False, usecols=['YEAR', 'BENE_GEO_LVL', 'BENE_GEO_CD', 'BENE_AGE_LVL', 'BENES_TOTAL_CNT',
                                               'BENES_MA_CNT', 'MA_PRTCPTN_RATE', 'BENES_EM_CNT',
                                               'BENES_IP_CVRD_STAY_CNT', 'BENES_ER_VISITS_CNT'])
    g = g[(g.BENE_GEO_LVL == 'County') & (g.BENE_AGE_LVL == 'All')].copy()
    g['fips'] = g.BENE_GEO_CD.str.zfill(5)
    g['year'] = g.YEAR.astype(int)
    out = pd.DataFrame({'em': pd.to_numeric(g.BENES_EM_CNT, errors='coerce'),
                        'ip': pd.to_numeric(g.BENES_IP_CVRD_STAY_CNT, errors='coerce'),
                        'er': pd.to_numeric(g.BENES_ER_VISITS_CNT, errors='coerce'),
                        'ma_pen': pd.to_numeric(g.MA_PRTCPTN_RATE, errors='coerce'),
                        'tot': pd.to_numeric(g.BENES_TOTAL_CNT, errors='coerce'),
                        'ma_cnt': pd.to_numeric(g.BENES_MA_CNT, errors='coerce'),
                        'ma_share_cnt': pd.to_numeric(g.BENES_MA_CNT, errors='coerce') / pd.to_numeric(g.BENES_TOTAL_CNT, errors='coerce') * 100,
                        'fips': g.fips.values, 'year': g.year.values}).set_index(['fips', 'year'])
    return out


def county_controls(t0):
    """Population density (log10 people per square mile, 2020 gazetteer land area, population at t0) and
    poverty (SAIPE 2019 percent, all ages). Poverty is only available for 2019 and is used for both periods."""
    gz = zipfile.ZipFile(os.path.join(FAC, 'gaz', '2020_Gaz_counties_national.zip'))
    gaz = pd.read_csv(gz.open(gz.namelist()[0]), sep='\t', dtype=str)
    gaz.columns = [c.strip() for c in gaz.columns]
    gaz = gaz.set_index(gaz.GEOID.str.zfill(5))
    land = pd.to_numeric(gaz.ALAND_SQMI, errors='coerce')
    s = pd.read_excel(os.path.join(FAC, 'saipe', 'est19all.xls'), header=3, dtype=str)
    s['fips'] = s['State FIPS Code'].str.zfill(2) + s['County FIPS Code'].str.zfill(3)
    pov = pd.to_numeric(s.set_index('fips')['Poverty Percent, All Ages'], errors='coerce')
    return land, pov


def build_frame(t0):
    """County table for start year t0: residual target, factor-ready keys, controls. Returns (df, gv)."""
    w = cohort_window(t0)
    gv = load_gv()
    g0 = gv.xs(t0, level='year')
    g1 = gv.xs(t0 + 5, level='year')
    df = w.join(g0[['em', 'ip', 'er', 'ma_pen', 'tot', 'ma_cnt']].rename(columns={'tot': 'gv_tot', 'ma_cnt': 'gv_ma'}), how='inner')
    df = df.join(g1[['em', 'ip', 'er', 'tot', 'ma_cnt']].rename(columns={'em': 'em_t1', 'ip': 'ip_t1', 'er': 'er_t1',
                                                                          'tot': 'gv_tot_t1', 'ma_cnt': 'gv_ma_t1'}), how='inner')
    df = df[(df.em > 0) & (df.em_t1 > 0)]
    df['y_em'] = (df.em_t1 / df.em - 1) * 100
    # Sensitivity target: E&M users per Original Medicare beneficiary, scaled to all Medicare beneficiaries.
    # This removes the mechanical loss of FFS counts to Medicare Advantage. It assumes MA enrollees use E&M
    # care at the FFS rate, which is an assumption and is reported as one.
    ffs0 = df.gv_tot - df.gv_ma
    ffs1 = df.gv_tot_t1 - df.gv_ma_t1
    ok = (ffs0 > 0) & (ffs1 > 0)
    adj0 = df.em / ffs0 * df.gv_tot
    adj1 = df.em_t1 / ffs1 * df.gv_tot_t1
    df['y_em_adj'] = ((adj1 / adj0 - 1) * 100).where(ok)
    df['resid_adj'] = df.y_em_adj - df.age_cty
    df['y_ip'] = (df.ip_t1 / df.ip - 1) * 100
    df['y_er'] = (df.er_t1 / df.er - 1) * 100
    df['resid'] = df.y_em - df.age_cty          # residual vs cohort-model prediction (percentage points)
    df['resid_ip'] = df.y_ip - df.age_cty
    df['resid_er'] = df.y_er - df.age_cty
    land, pov = county_controls(t0)
    df['density_log'] = np.log10(df['pop'] / land.reindex(df.index))
    df['poverty'] = pov.reindex(df.index)
    df = df.replace([np.inf, -np.inf], np.nan)
    return df, gv


# ---------- held-out test ----------

def _ols(X, y):
    A = np.column_stack([np.ones(len(X)), X]) if X.shape[1] else np.ones((len(y), 1))
    b = np.linalg.lstsq(A, y, rcond=None)[0]
    return b


def _predict(b, X):
    A = np.column_stack([np.ones(len(X)), X]) if X.shape[1] else np.ones((len(X), 1))
    return A @ b


def heldout_mae(y, X, states, rounds=20, n_hold=10, seed=0):
    """Leave-whole-states-out: each round holds out n_hold randomly drawn states, fits on the rest, predicts the
    held-out counties. Returns mean absolute error over every held-out prediction across all rounds."""
    rng = np.random.default_rng(seed)
    uniq = np.array(sorted(set(states)))
    errs = []
    for r in range(rounds):
        hold = set(rng.choice(uniq, size=min(n_hold, len(uniq) - 2), replace=False))
        te = np.array([s in hold for s in states])
        tr = ~te
        b = _ols(X[tr], y[tr])
        errs.append(np.abs(y[te] - _predict(b, X[te])))
    e = np.concatenate(errs)
    return float(e.mean())


def partial_corr(x, y, Z):
    """Correlation of x and y after removing the linear effect of the control columns Z."""
    if Z.shape[1] == 0:
        return float(np.corrcoef(x, y)[0, 1])
    A = np.column_stack([np.ones(len(Z)), Z])
    rx = x - A @ np.linalg.lstsq(A, x, rcond=None)[0]
    ry = y - A @ np.linalg.lstsq(A, y, rcond=None)[0]
    return float(np.corrcoef(rx, ry)[0, 1])


def run_tests(df, factor_col, y_col, ctrl_cols):
    """All model variants for one factor on one target. Rows must be complete for factor and controls."""
    need = [factor_col, y_col, 'st'] + ctrl_cols
    d = df.dropna(subset=need)
    y = d[y_col].values.astype(float)
    x = d[[factor_col]].values.astype(float)
    Z = d[ctrl_cols].values.astype(float) if ctrl_cols else np.zeros((len(d), 0))
    st = d.st.values
    zero = np.zeros((len(d), 0))
    out = {
        'n_counties': int(len(d)),
        'err_base': heldout_mae(y, zero, st),
        'err_with': heldout_mae(y, x, st),
        'err_ctrl': heldout_mae(y, Z, st),
        'err_ctrl_factor': heldout_mae(y, np.column_stack([Z, x]), st),
        'corr': float(np.corrcoef(d[factor_col].values, y)[0, 1]),
        'corr_after_controls': partial_corr(d[factor_col].values.astype(float), y, Z),
        'mean_resid': float(y.mean()),
    }
    return out
