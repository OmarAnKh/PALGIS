"""Pull real PalGIS OSM data from the seed dump and turn it into SVG paths (UTM 36N metres, y flipped)."""
import gzip, json, math
from shapely import wkb
from shapely.ops import transform, unary_union
from shapely.geometry import Point, LineString
from pyproj import Transformer
import networkx as nx

T = Transformer.from_crs(4326, 32636, always_xy=True).transform
tables = {}
cur = None
with gzip.open('20_palgis_osm_cache.sql.gz', 'rt', encoding='utf-8') as f:
    for line in f:
        if line.startswith('COPY public.'):
            cur = line.split()[1].split('.')[1]; tables[cur] = []; continue
        if cur:
            if line.startswith('\\.'):
                cur = None; continue
            tables[cur].append(line.rstrip('\n').split('\t'))

g = lambda h: transform(T, wkb.loads(bytes.fromhex(h)))
bounds = {r[1]: g(r[-1]) for r in tables['boundaries']}
ram, bir = bounds['رام الله'], bounds['البيرة']
both = unary_union([ram, bir])
minx, miny, maxx, maxy = both.bounds
pad = 600
OX, OY = minx - pad, maxy + pad   # origin top-left
W, H = maxx - minx + 2 * pad, maxy - miny + 2 * pad
xy = lambda x, y: (round(x - OX, 1), round(OY - y, 1))

def path(geom, tol=0):
    if tol: geom = geom.simplify(tol)
    out = []
    def ring(coords, close):
        pts = [xy(*c[:2]) for c in coords]
        if len(pts) < 2: return
        out.append('M' + 'L'.join(f'{a},{b}' for a, b in pts) + ('Z' if close else ''))
    def walk(gm):
        t = gm.geom_type
        if t == 'LineString': ring(gm.coords, False)
        elif t == 'Polygon':
            ring(gm.exterior.coords, True)
            for i in gm.interiors: ring(i.coords, True)
        elif hasattr(gm, 'geoms'):
            for s in gm.geoms: walk(s)
    walk(geom)
    return ''.join(out)

view = both.buffer(1500)
roads = []
for r in tables['roads']:
    geom = g(r[-1])
    if not geom.intersects(view): continue
    roads.append((r[3], r[4], geom))
major = {'motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'primary_link', 'secondary_link', 'tertiary_link', 'trunk_link'}
road_major = path(unary_union([x[2] for x in roads if x[0] in major]), 2)
road_minor = path(unary_union([x[2] for x in roads if x[0] not in major]), 3)

blds = [g(r[-1]) for r in tables['buildings']]
blds = [b for b in blds if b.intersects(view)]
bld_path = path(unary_union([b.simplify(1.5) for b in blds]), 0)

health = []
for r in tables['facilities']:
    if r[3] != 'health': continue
    p = g(r[-1])
    if p.geom_type != 'Point': p = p.centroid
    health.append(p)
cover = unary_union([p.buffer(1000, 32) for p in health])
gap = ram.difference(cover)
print('health pins', len(health), 'gap dunam', gap.area / 1000, 'pct', 100 * gap.area / ram.area, 'ram dunam', ram.area / 1000)
health_in = [xy(p.x, p.y) for p in health if p.within(view)]

# --- fastest driving route: Al-Manara -> Al-Bireh municipality (speeds per road class, like geo/routing.py)
speed = {'motorway': 80, 'trunk': 70, 'primary': 50, 'secondary': 40, 'tertiary': 35, 'residential': 25,
         'unclassified': 25, 'service': 15, 'living_street': 10}
G = nx.Graph()
for hw, name, geom in roads:
    if hw in ('footway', 'path', 'steps', 'pedestrian', 'cycleway', 'track'): continue
    for line in getattr(geom, 'geoms', [geom]):
        c = list(line.coords)
        for a, b in zip(c, c[1:]):
            a, b = (round(a[0], 1), round(a[1], 1)), (round(b[0], 1), round(b[1], 1))
            d = math.dist(a, b)
            G.add_edge(a, b, w=d / (speed.get(hw, 20) / 3.6), d=d, name=name)
nodes = list(G.nodes)
near = lambda p: min(nodes, key=lambda n: (n[0] - p.x) ** 2 + (n[1] - p.y) ** 2)
A = Point(T(35.2034, 31.9038)); B = Point(T(35.2106, 31.9061))
pa, pb = near(A), near(B)
route = nx.shortest_path(G, pa, pb, weight='w')
length = sum(G[u][v]['d'] for u, v in zip(route, route[1:]))
secs = sum(G[u][v]['w'] for u, v in zip(route, route[1:]))
print('route km', length / 1000, 'min', secs / 60, 'straight', A.distance(B))
route_path = path(LineString(route))

json.dump({
    'W': round(W), 'H': round(H),
    'ram': path(ram, 2), 'bir': path(bir, 2), 'gap': path(gap, 3),
    'roadMajor': road_major, 'roadMinor': road_minor, 'bld': bld_path,
    'health': health_in, 'route': route_path, 'A': xy(A.x, A.y), 'B': xy(B.x, B.y),
    'ramC': xy(ram.centroid.x, ram.centroid.y), 'birC': xy(bir.centroid.x, bir.centroid.y),
    'counts': {'roads': len(tables['roads']), 'buildings': len(tables['buildings'])},
}, open('mapdata.json', 'w'))
print({k: (len(v) if isinstance(v, str) else v) for k, v in json.load(open('mapdata.json')).items() if k not in ('health',)})
