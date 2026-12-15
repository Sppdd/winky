#!/usr/bin/env python3
"""Turn an OSRM route (data/osrm_raw.json) into Winky's route files.

  data/route.json  for the dashboard (points, maneuvers)
  data/route.txt   for the QNX side, one record per line, easy to parse in C:
      P <lat> <lon> <s_m>
      M <s_m> <L|R> <type> <hdg_in> <hdg_out> <name>
Only maneuvers that need an indicator are kept (left/right turns, forks, roundabout exits, U-turns).
"""
import json, math, os, sys

here = os.path.dirname(os.path.abspath(__file__))
data = os.path.join(here, '..', 'data')
raw = json.load(open(os.path.join(data, 'osrm_raw.json')))
r = raw['routes'][0]
coords = [(c[1], c[0]) for c in r['geometry']['coordinates']]  # (lat, lon)

def dist(a, b):
    R = 6371000.0
    la1, lo1, la2, lo2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    x = (lo2 - lo1) * math.cos((la1 + la2) / 2)
    return R * math.hypot(x, la2 - la1)

s = [0.0]
for i in range(1, len(coords)):
    s.append(s[-1] + dist(coords[i - 1], coords[i]))

def s_at(lat, lon):
    best = min(range(len(coords)), key=lambda i: dist(coords[i], (lat, lon)))
    return s[best]

mans = []
for st in r['legs'][0]['steps']:
    m = st['maneuver']
    typ, mod = m['type'], m.get('modifier', '')
    if typ in ('depart', 'arrive', 'new name', 'rotary', 'roundabout'):
        continue
    if mod == 'uturn':
        side, kind = 'L', 'uturn'   # U-turns are signalled left where traffic drives on the right
    elif 'left' in mod:
        side, kind = 'L', 'left'
    elif 'right' in mod:
        side, kind = 'R', 'right'
    else:
        continue
    lon, lat = m['location']
    mans.append(dict(s_m=round(s_at(lat, lon), 1), side=side, type=kind, osrm=f'{typ} {mod}',
                     hdg_in=m.get('bearing_before', 0), hdg_out=m.get('bearing_after', 0),
                     name=st.get('name') or '', lat=lat, lon=lon))

out = dict(name='Baghdad: Tahrir Square to Mansour', length_m=round(s[-1], 1),
           points=[[round(a, 6), round(b, 6), round(d, 1)] for (a, b), d in zip(coords, s)],
           maneuvers=mans)
json.dump(out, open(os.path.join(data, 'route.json'), 'w'), ensure_ascii=False, indent=1)
with open(os.path.join(data, 'route.txt'), 'w') as f:
    for (a, b), d in zip(coords, s):
        f.write(f'P {a:.6f} {b:.6f} {d:.1f}\n')
    for m in mans:
        name = m['name'].replace(' ', '_') or '-'
        f.write(f"M {m['s_m']:.1f} {m['side']} {m['type']} {m['hdg_in']} {m['hdg_out']} {name}\n")
print(f"{len(coords)} points, {s[-1]:.0f} m, {len(mans)} maneuvers")
for m in mans:
    print(f"  {m['s_m']:7.1f} m  {m['side']} {m['type']:5}  {m['osrm']:20} {m['name']}")
assert mans and all(a['s_m'] < b['s_m'] for a, b in zip(mans, mans[1:])), 'maneuvers must be in route order'
