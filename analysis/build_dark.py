"""About to go dark: towns where every Medicare-enrolled specialist of a type graduated 1986 or earlier.

Source: data-raw/dac_spec.csv (one row per clinician per practice state, with city and graduation year).
Someone who finished medical school in 1986 was typically born around 1960, so is about 65 or older now.
A town counts only if every clinician of that specialty there has a known graduation year <= 1986.
This covers Medicare-billing clinicians only; it cannot see clinicians who do not bill Medicare.

Usage: python analysis/build_dark.py   ->  results/dark.json
"""
import collections
import csv
import json
import os

from build_recruit import ROOT, SPEC, tidy

CUTOFF = 1986


def main():
    towns = collections.defaultdict(list)
    with open(os.path.join(ROOT, 'data-raw', 'dac_spec.csv'), encoding='utf-8') as f:
        for r in csv.DictReader(f):
            g = SPEC.get(r['pri_spec'])
            city = (r['City/Town'] or '').strip()
            if not g or not city:
                continue
            yr = r['Grd_yr'] or ''
            towns[(r['State'], city.upper(), g)].append(int(yr) if yr.isdigit() else None)

    out = {'cutoff': CUTOFF, 'states': {}, 'national': collections.Counter()}
    for (st, city, g), yrs in towns.items():
        if all(y is not None and y <= CUTOFF for y in yrs):
            out['states'].setdefault(st, {}).setdefault(g, []).append(
                {'town': tidy(city), 'n': len(yrs), 'newest': max(yrs)})
            out['national'][g] += 1
    for st in out['states'].values():
        for g in st:
            st[g].sort(key=lambda x: (-x['n'], x['newest'], x['town']))
    out['national'] = dict(out['national'])
    out['towns_any'] = len({(st, t['town']) for st, gs in out['states'].items() for lst in gs.values() for t in lst})

    path = os.path.join(ROOT, 'results', 'dark.json')
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(out, f, separators=(',', ':'))
    print('wrote', path, os.path.getsize(path), 'bytes')
    print('towns per specialty:', out['national'], 'distinct towns:', out['towns_any'])
    for st, g in [('ID', 'Psychiatry'), ('WY', 'Cardiology'), ('MT', 'Cardiology')]:
        print(st, g, out['states'].get(st, {}).get(g))


if __name__ == '__main__':
    main()
