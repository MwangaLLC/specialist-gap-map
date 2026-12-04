"""Claims-based check (not survey-modeled): do county survey identifiers, rolled up to states, predict
Medicare claims-measured preventable hospital admissions (AHRQ PQIs, ages 65-74, 2024, per 100k)?
Leave-one-state-out; pre-specified identifier sets per outcome."""
import pandas as pd, numpy as np
from sklearn.linear_model import LinearRegression
rows=[x.split(',') for x in open('state_pqi.txt').read().split()]
q=pd.DataFrame(rows,columns=['st','PQI_diabetes','PQI_copd_asthma','PQI_hypertension','PQI_chf','PQI_amputation']).set_index('st').astype(float)
d=pd.read_csv('county.csv',dtype={'fips':str})
ids=['CSMOKING','OBESITY','LPA','BPHIGH','ACCESS2','BINGE','pm25']
w=d.dropna(subset=['totalpopulation']).groupby('stateabbr').apply(lambda g: pd.Series({k:np.average(g[k].fillna(g[k].mean()),weights=g.totalpopulation) for k in ids}))
m=q.join(w,how='inner').dropna(); print('states',len(m), sorted(set(q.index)-set(m.index)))
SPEC={'PQI_diabetes':['OBESITY','LPA','BPHIGH','ACCESS2'],'PQI_copd_asthma':['CSMOKING','pm25'],
      'PQI_hypertension':['BPHIGH','ACCESS2'],'PQI_chf':['BPHIGH','CSMOKING','OBESITY','LPA'],'PQI_amputation':['OBESITY','LPA','ACCESS2']}
out=[]
for y,X in SPEC.items():
    pred=np.zeros(len(m))
    for i in range(len(m)):
        tr=np.arange(len(m))!=i
        pred[i]=LinearRegression().fit(m[X][tr],m[y][tr]).predict(m[X].iloc[[i]])[0]
    r2=1-((m[y]-pred)**2).sum()/((m[y]-m[y].mean())**2).sum()
    out.append({'outcome':y,'identifiers':'+'.join(X),'LOO_R2':round(r2,2),'r_main':round(m[X[0]].corr(m[y]),2)})
print(pd.DataFrame(out).to_string(index=False))
print('smoking vs COPD admissions r=',round(m.CSMOKING.corr(m.PQI_copd_asthma),2),' BP vs CHF r=',round(m.BPHIGH.corr(m.PQI_chf),2))
m.to_csv('state_claims_check.csv')
