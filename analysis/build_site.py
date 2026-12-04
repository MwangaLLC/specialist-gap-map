"""Assemble site/index.html from analysis/site_template.html.

Data blocks are copied verbatim from the original index.html (const D=..., const TOPO=...).
Also inlines results/recruit.json and results/dark.json, and results/extra.json when it exists.

Usage:
  python analysis/build_site.py                      # writes site/index.html
  python analysis/build_site.py --extra other.json   # use a different EXTRA file
  python analysis/build_site.py --no-extra           # keep const EXTRA = null
  python analysis/build_site.py --out path.html
"""
import argparse
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def data_line(lines, prefix):
    hits = [l for l in lines if l.startswith(prefix)]
    if len(hits) != 1:
        raise SystemExit(f'expected one line starting {prefix!r} in index.html, found {len(hits)}')
    return hits[0].rstrip('\r')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--extra', default=os.path.join(ROOT, 'results', 'extra.json'))
    ap.add_argument('--no-extra', action='store_true')
    ap.add_argument('--out', default=os.path.join(ROOT, 'site', 'index.html'))
    a = ap.parse_args()

    with open(os.path.join(ROOT, 'index.html'), encoding='utf-8') as f:
        src = f.read().split('\n')
    d_line, topo_line = data_line(src, 'const D='), data_line(src, 'const TOPO=')
    with open(os.path.join(ROOT, 'analysis', 'site_template.html'), encoding='utf-8') as f:
        html = f.read()

    def compact(p):
        with open(p, encoding='utf-8') as f:
            return json.dumps(json.load(f), separators=(',', ':'), ensure_ascii=False).replace('</', '<\\/')

    extra = 'null'
    if not a.no_extra and os.path.exists(a.extra):
        extra = compact(a.extra)
        print('EXTRA from', a.extra, len(extra), 'chars')
    else:
        print('EXTRA: none (const EXTRA = null)')

    subs = {
        '/*@@D@@*/': d_line,
        '/*@@TOPO@@*/': topo_line,
        '/*@@RECRUIT@@*/null': compact(os.path.join(ROOT, 'results', 'recruit.json')),
        '/*@@DARK@@*/null': compact(os.path.join(ROOT, 'results', 'dark.json')),
        '/*@@EXTRA@@*/null': extra,
    }
    for k, v in subs.items():
        if html.count(k) != 1:
            raise SystemExit(f'placeholder {k} found {html.count(k)} times')
        html = html.replace(k, v)

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, 'w', encoding='utf-8', newline='\n') as f:
        f.write(html)
    print('wrote', a.out, os.path.getsize(a.out), 'bytes')


if __name__ == '__main__':
    main()
