import pandas as pd, numpy as np
c=pd.read_csv('chr.csv',low_memory=False)
fipcol=[x for x in c.columns if 'FIPS' in x and '5' in x][0]
c=c.iloc[1:].copy() if not str(c[fipcol].iloc[0]).isdigit() else c
keep={'% 65 and Older raw value':'age65','% Rural raw value':'rural','Median Household Income raw value':'income',
 'Access to Exercise Opportunities raw value':'exercise_access','Food Environment Index raw value':'food_env',
 'Air Pollution: Particulate Matter raw value':'pm25','Primary Care Physicians raw value':'pcp_rate','Population raw value':'pop_chr'}
c=c[[fipcol]+list(keep)].rename(columns={fipcol:'fips',**keep})
c['fips']=c.fips.astype(str).str.zfill(5); c=c[~c.fips.str.endswith('000')]
for k in keep.values(): c[k]=pd.to_numeric(c[k],errors='coerce')
p=pd.read_csv('places.csv'); p['fips']=p.locationid.astype(str).str.zfill(5)
w=p.pivot_table(index=['fips','stateabbr','locationname'],columns='measureid',values='data_value').reset_index()
pop=p.groupby('fips')[['totalpopulation','totalpop18plus']].max().reset_index()
d=w.merge(pop,on='fips').merge(c,on='fips',how='left')
d.to_csv('county.csv',index=False)
print(d.shape); print(d[['age65','rural','income','exercise_access','food_env','pm25']].describe().round(3).T[['count','mean','min','max']])
print(d[d.stateabbr.isin(['UT','ID'])].shape)
