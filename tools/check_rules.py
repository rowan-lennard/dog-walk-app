"""Check data/rules.json before it reaches the map.

Every zone, promenade and hazard must link at least one known council source and
carry a "checked" date, and a rule we couldn't confirm must say so (confirmed: false)
rather than be shown as fact. Run: python3 tools/check_rules.py
"""
import json, re, sys
from datetime import date

DOGS = {'off', 'lead', 'no'}
errors = []
R = json.load(open('data/rules.json', encoding='utf-8'))
sources = R.get('sources', {})
zones = R.get('zones', {})
proms = R.get('promenades', {})
zone_ids = set(json.load(open('data/zones.json', encoding='utf-8')).get('zones', {}))


def err(where, msg):
    errors.append(f'{where}: {msg}')


def day(s):
    m = re.fullmatch(r'(\d\d)-(\d\d)', s or '')
    return m and date(2028, int(m[1]), int(m[2]))  # 2028 is a leap year, so 02-29 is allowed


for k, s in sources.items():
    if not s.get('name') or not str(s.get('url', '')).startswith('https://'):
        err(f'sources.{k}', 'needs a name and an https url')


def common(where, e):
    if not e.get('name') or not e.get('span'):
        err(where, 'needs a name and a span')
    if not e.get('sources'):
        err(where, 'needs at least one source')
    for s in e.get('sources', []):
        if s not in sources:
            err(where, f'unknown source "{s}"')
    try:
        if date.fromisoformat(e.get('checked', '')) > date.today():
            err(where, 'checked date is in the future')
    except ValueError:
        err(where, 'checked must be a YYYY-MM-DD date')


for k, z in zones.items():
    w = f'zones.{k}'
    common(w, z)
    if not isinstance(z.get('confirmed'), bool):
        err(w, 'confirmed must be true or false')
    if z.get('confirmed') is False:
        # shown with violet stripes and this text only; any default or times are never shown
        if not z.get('text', '').startswith('Not confirmed'):
            err(w, 'an unconfirmed stretch needs text starting "Not confirmed"')
    elif z.get('default') not in DOGS:
        err(w, f'default must be one of {sorted(DOGS)}')
    for i, t in enumerate(z.get('times', [])):
        if t.get('dogs') not in DOGS:
            err(f'{w}.times[{i}]', 'dogs must be off, lead or no')
        try:
            if not (day(t.get('from')) and day(t.get('to'))):
                raise ValueError
        except ValueError:
            err(f'{w}.times[{i}]', 'from and to must be real MM-DD dates')
        h = t.get('hours')
        if h is not None and not (isinstance(h, list) and len(h) == 2 and 0 <= h[0] < h[1] <= 24):
            err(f'{w}.times[{i}]', 'hours must be [start, end] with 0 <= start < end <= 24')
    if z.get('promenade') and z['promenade'] not in proms:
        err(w, f'unknown promenade "{z["promenade"]}"')
    if zone_ids and k not in zone_ids:
        err(w, 'has no shape in data/zones.json')

for k in zone_ids - set(zones):
    err(f'zones.{k}', 'has a shape in data/zones.json but no rules')

for k, p in proms.items():
    w = f'promenades.{k}'
    common(w, p)
    if not isinstance(p.get('confirmed'), bool):
        err(w, 'confirmed must be true or false')
    if p.get('confirmed') and p.get('dogs') != 'lead':
        err(w, 'the map can only show a confirmed promenade as on lead for now')
    if not p.get('text'):
        err(w, 'needs text')
    if p.get('confirmed') is False and not p.get('text', '').startswith('Not confirmed'):
        err(w, 'text for an unconfirmed rule must start with "Not confirmed"')

for k, h in R.get('hazards', {}).items():
    common(f'hazards.{k}', h)
    if not h.get('text'):
        err(f'hazards.{k}', 'needs text')

if errors:
    print('\n'.join(errors))
    sys.exit(1)
print(f'rules.json OK: {len(zones)} stretches, {len(proms)} promenades, {len(R.get("hazards", {}))} hazards')
