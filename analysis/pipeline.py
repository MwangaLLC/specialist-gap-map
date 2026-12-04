import csv, sys, collections
rows = list(csv.DictReader(open(sys.argv[1], encoding='utf-8')))
def spec(s):
    s=s.upper()
    for k,v in [('ENDOCRIN','Endocrinology'),('PSYCHIATRY','Psychiatry'),('CARDIOVASCULAR','Cardiology'),('PULMONARY','Pulmonology'),('NEPHROLOGY','Nephrology')]:
        if k in s: return v
for r in rows: r['sp']=spec(r['pri_spec'])
print('total', len(rows), 'missing school', sum(1 for r in rows if not r['Med_sch'] or r['Med_sch'].upper()=='OTHER'))
def top(st, sp, since=0, n=8):
    c=collections.Counter(r['Med_sch'] for r in rows if r['State']==st and r['sp']==sp and (r['Grd_yr'] or '0').isdigit() and int(r['Grd_yr'])>=since)
    tot=sum(c.values()); print(f'\n{st} {sp} (grad >= {since}): {tot} clinicians');
    for s,k in c.most_common(n): print(f'  {k:3d}  {s}')
top('ID','Endocrinology'); top('ID','Psychiatry', 2005); top('WY','Endocrinology'); top('WY','Psychiatry',2005)
# retention: share of each school's specialists (grads since 2005) practicing in a given state, vs national share
def magnets(st, sp, since=2005, minn=15):
    by=collections.defaultdict(collections.Counter)
    for r in rows:
        if r['sp']!=sp or not (r['Grd_yr'] or '').isdigit() or int(r['Grd_yr'])<since: continue
        by[r['Med_sch']][r['State']]+=1
    base = sum(c[st] for c in by.values())/sum(sum(c.values()) for c in by.values())
    out=[]
    for s,c in by.items():
        t=sum(c.values())
        if t>=minn and c[st]>0: out.append((c[st]/t/base, c[st], t, s))
    out.sort(reverse=True)
    print(f'\nSchools whose {sp} grads (since {since}) over-pick {st}; national share {base:.2%}')
    for lift,k,t,s in out[:8]: print(f'  {lift:5.1f}x  {k}/{t}  {s}')
magnets('ID','Psychiatry'); magnets('ID','Endocrinology',1990,10); magnets('WY','Psychiatry')
