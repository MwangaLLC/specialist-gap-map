import zipfile, json, csv, io, sys
import numpy as np
z = zipfile.ZipFile(sys.argv[1]+'/cbp/cbp22co.zip'); name = z.namelist()[0]
codes = {'722513':'fastfood','722511':'sitdown','445110':'grocery','713940':'gyms','446110':'pharmacy','452319':'dollar_general_merch','453991':'tobacco','722410':'bars','447110':'gas_conv'}
est = {}
with z.open(name) as f:
    r = csv.DictReader(io.TextIOWrapper(f, 'latin-1'))
    seen=set()
    for row in r:
        n = row['naics'].strip()
        seen.add(n) if n in codes else None
        if n in codes:
            fips = row['fipstate'].zfill(2)+row['fipscty'].zfill(3)
            est.setdefault(fips,{})[codes[n]] = int(row['est'])
print('naics found:', sorted(seen))
P = {}
for x in json.load(open(sys.argv[1]+'/places.json')):
    d = P.setdefault(x['locationid'], {'pop': float(x['totalpopulation']), 'st': x['stateabbr'], 'name': x.get('locationname','')})
    if 'data_value' in x: d[x['measureid']] = float(x['data_value'])
meas = ['OBESITY','DIABETES','CSMOKING','LPA','ACCESS2','BPHIGH','CHD']
rows=[]
for fips,d in P.items():
    if not all(m in d for m in meas): continue
    e = est.get(fips, {})
    feats = {k: e.get(k,0)/d['pop']*10000 for k in codes.values()}
    rows.append((fips,d,feats))
print('counties', len(rows))
def arr(f): return np.array([f(r) for r in rows])
ff = arr(lambda r:r[2]['fastfood'])
print('fast food per 10k: median %.2f' % np.median(ff))
for m in ['OBESITY','DIABETES','LPA','CSMOKING']:
    y = arr(lambda r,m=m:r[1][m]); print('corr fastfood vs %s: %.3f' % (m, np.corrcoef(ff,y)[0,1]))
for k in codes.values():
    x = arr(lambda r,k=k:r[2][k]); y = arr(lambda r:r[1]['OBESITY']); y2=arr(lambda r:r[1]['DIABETES'])
    print('%-22s corr obesity %+.3f  diabetes %+.3f' % (k, np.corrcoef(x,y)[0,1], np.corrcoef(x,y2)[0,1]))
# held-out-state test: does adding store mix improve diabetes & obesity prediction beyond survey identifiers?
states = sorted(set(r[1]['st'] for r in rows)); rng = np.random.default_rng(0)
base = ['CSMOKING','LPA','ACCESS2','BPHIGH']
def X(cols, stores):
    a = [arr(lambda r,c=c:r[1][c]) for c in cols] + [np.log1p(arr(lambda r,k=k:r[2][k])) for k in stores]
    return np.column_stack([np.ones(len(rows))]+a)
st = arr(lambda r:r[1]['st'])
stores = list(codes.values())
for target, cols in [('OBESITY',base),('DIABETES',base),('DIABETES',base+['OBESITY']),('OBESITY',[]),('DIABETES',[])]:
    y = arr(lambda r,t=target:r[1][t])
    res = {}
    for label, S in [('survey only',[]),('+fastfood',['fastfood']),('+all stores',stores)]:
        if not cols and label=='survey only': continue
        Xm = X(cols, S); errs=[]; tot=[]
        for rep in range(20):
            test = set(rng.choice(states, 10, replace=False)); m = np.array([s in test for s in st])
            b,*_ = np.linalg.lstsq(Xm[~m], y[~m], rcond=None)
            p = Xm[m]@b; errs.append(((y[m]-p)**2).sum()); tot.append(((y[m]-y[m].mean())**2).sum())
        res[label] = 1-sum(errs)/sum(tot)
    print(target, 'given', cols or 'nothing', {k: round(v,3) for k,v in res.items()})
