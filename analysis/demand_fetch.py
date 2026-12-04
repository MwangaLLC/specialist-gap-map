"""Download the public inputs for the demand analysis into data-raw/demand/ (skips files already present),
then reduce the 217 MB CMS Medicare Monthly Enrollment file to annual county rows.
Run order: demand_fetch.py -> demand_backtest.py -> demand_project.py -> demand_insurance.py"""
import os, urllib.request
import pandas as pd
from demand_common import RAW

CENSUS = 'https://www2.census.gov/programs-surveys/popest/datasets'
STATES = ['01', '02', '04', '05', '06', '08', '09', '10', '11', '12', '13', '15', '16', '17', '18', '19', '20', '21', '22', '23',
          '24', '25', '26', '27', '28', '29', '30', '31', '32', '33', '34', '35', '36', '37', '38', '39', '40', '41', '42', '44',
          '45', '46', '47', '48', '49', '50', '51', '53', '54', '55', '56']
FILES = {
    'cc-est2024-agesex-all.csv': f'{CENSUS}/2020-2024/counties/asrh/cc-est2024-agesex-all.csv',
    'co-est2024-alldata.csv': f'{CENSUS}/2020-2024/counties/totals/co-est2024-alldata.csv',
    'co-est2020-alldata.csv': f'{CENSUS}/2010-2020/counties/totals/co-est2020-alldata.csv',
    'places2025_gis.csv': 'https://data.cdc.gov/api/views/i46a-9kgh/rows.csv?accessType=DOWNLOAD',
    'places2021_gis.csv': 'https://data.cdc.gov/api/views/kmvs-jkvx/rows.csv?accessType=DOWNLOAD',
    'nhis/nhis_adult_summary.csv': 'https://data.cdc.gov/api/views/25m4-6qqq/rows.csv?accessType=DOWNLOAD',
    'medicare_enroll.csv': 'https://data.cms.gov/sites/default/files/2026-11/8c142282-f324-449e-8002-cd9ee6fadc95/Medicare%20Monthly%20Enrollment%20Data_August%202026.csv',
}
FILES.update({f'agesex2020/CC-EST2020-AGESEX-{s}.csv': f'{CENSUS}/2010-2020/counties/asrh/CC-EST2020-AGESEX-{s}.csv' for s in STATES})
FILES.update({f'bps/co{y}a.txt': f'https://www2.census.gov/econ/bps/County/co{y}a.txt' for y in range(2009, 2025)})

for name, url in FILES.items():
    path = os.path.join(RAW, name)
    if os.path.exists(path):
        continue
    os.makedirs(os.path.dirname(path), exist_ok=True)
    print('downloading', name)
    urllib.request.urlretrieve(url, path)

annual = os.path.join(RAW, 'medicare_county_annual.csv')
if not os.path.exists(annual):
    cols = ['YEAR', 'MONTH', 'BENE_GEO_LVL', 'BENE_STATE_ABRVTN', 'BENE_FIPS_CD', 'TOT_BENES', 'AGED_TOT_BENES', 'DSBLD_TOT_BENES',
            'AGE_65_TO_69_BENES', 'AGE_70_TO_74_BENES', 'AGE_75_TO_79_BENES', 'AGE_80_TO_84_BENES', 'AGE_85_TO_89_BENES',
            'AGE_90_TO_94_BENES', 'AGE_GT_94_BENES', 'MA_AND_OTH_BENES']
    m = pd.read_csv(os.path.join(RAW, 'medicare_enroll.csv'), dtype=str, usecols=cols)
    m[(m.MONTH == 'Year') & (m.BENE_GEO_LVL == 'County')].to_csv(annual, index=False)
print('inputs ready in', RAW)
# map_data_snapshot.json is the page's embedded data (need, supply, retirements), copied from index.html on 2026-12-04.
