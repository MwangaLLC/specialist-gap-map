"""Where to recruit: medical schools whose graduates practice in a state far more often than average.

Source: data-raw/dac_spec.csv (CMS Doctors and Clinicians file, Medicare-enrolled specialists; one row per
clinician per practice state). Method follows analysis/pipeline.py:
  lift = (school's grads practicing in the state / school's grads nationally) / (state's share of all grads)
Graduates since 2005 only; OTHER/blank schools ignored; a school needs >= 3 grads in the state and >= 15
nationally. Counts are kept so small numbers stay visible.

Usage: python analysis/build_recruit.py   ->  results/recruit.json
"""
import collections
import csv
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SINCE, MIN_STATE, MIN_NAT, TOP = 2005, 3, 15, 3

# Same groups as build_map_data.py SPEC (Primary care is not in dac_spec.csv).
SPEC = {
    'PULMONARY DISEASE': 'Pulmonology',
    'CARDIOVASCULAR DISEASE (CARDIOLOGY)': 'Cardiology',
    'INTERVENTIONAL CARDIOLOGY': 'Cardiology',
    'ENDOCRINOLOGY': 'Endocrinology',
    'NEPHROLOGY': 'Nephrology',
    'HEMATOLOGY/ONCOLOGY': 'Hematology/Oncology',
    'MEDICAL ONCOLOGY': 'Hematology/Oncology',
    'HEMATOLOGY': 'Hematology/Oncology',
    'PSYCHIATRY': 'Psychiatry',
}

SMALL = {'of', 'and', 'the', 'at', 'in', 'for', 'de'}


def tidy(s):
    words = s.title().split()
    return ' '.join(w.lower() if i and w.lower() in SMALL else w for i, w in enumerate(words))


def main():
    by = collections.defaultdict(lambda: collections.defaultdict(collections.Counter))
    home_ct = collections.defaultdict(collections.Counter)
    with open(os.path.join(ROOT, 'data-raw', 'dac_spec.csv'), encoding='utf-8') as f:
        for r in csv.DictReader(f):
            g = SPEC.get(r['pri_spec'])
            sch = (r['Med_sch'] or '').strip()
            yr = r['Grd_yr'] or ''
            if not g or not sch or sch.upper() == 'OTHER' or not yr.isdigit() or int(yr) < SINCE:
                continue
            by[g][sch][r['State']] += 1
            home_ct[sch][r['State']] += 1

    # A school's 'home' is the state where most of its recent graduates (all six specialties) practice.
    home = {sch: c.most_common(1)[0][0] for sch, c in home_ct.items()}

    out = {'method': f'Medicare-enrolled specialists who graduated {SINCE} or later. Lift = the share of a '
                     f"school's graduates practicing in the state, divided by the state's share of all graduates. "
                     f'Schools need at least {MIN_STATE} graduates in the state and {MIN_NAT} nationally.',
           'states': {}}
    for g, schools in by.items():
        st_tot = collections.Counter()
        for c in schools.values():
            st_tot.update(c)
        nat = sum(st_tot.values())
        for st, k_st in st_tot.items():
            base = k_st / nat
            rows = []
            for sch, c in schools.items():
                t = sum(c.values())
                k = c.get(st, 0)
                if k >= MIN_STATE and t >= MIN_NAT:
                    rows.append({'school': tidy(sch), 'lift': round(k / t / base, 1), 'n': k, 'of': t,
                                 'home': home[sch] == st})
            rows.sort(key=lambda x: (-x['lift'], -x['n']))
            if rows:
                out['states'].setdefault(st, {})[g] = {'grads': k_st, 'top': rows[:TOP]}

    path = os.path.join(ROOT, 'results', 'recruit.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, separators=(',', ':'))
    print('wrote', path, os.path.getsize(path), 'bytes;', len(out['states']), 'states')
    for st, g in [('ID', 'Psychiatry'), ('WY', 'Endocrinology'), ('WY', 'Psychiatry'), ('MT', 'Cardiology')]:
        print(st, g, json.dumps(out['states'].get(st, {}).get(g)))


if __name__ == '__main__':
    main()
