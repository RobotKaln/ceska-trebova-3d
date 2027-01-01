# Map data of the whole town (Česká Třebová): houses, streets, trees and terrain of the squares listed in extent.json.
#   python3 -m venv .venv && .venv/bin/pip install -r bake/requirements.txt
#   .venv/bin/python map/extent.py          which squares belong to the town
#   .venv/bin/python map/fetch.py           (what is in cache/map/ already is not downloaded again)
# It only adds. What ground.i16, town.json and trees.json already hold stays as it is, and a place which was mapped once is not
# mapped again: `seed` (a box [x0, y0, x1, y1]) and `mapped` (squares) in extent.json say which places these are. To map a place
# anew, take it out of there and its things out of town.json and trees.json.
# Frame: origin = centre of Staré náměstí, +X geographic east, +Y north, metres,
# z = 0 at the ground of the square. assets/worldmap.json places the zones in the same frame.
# Sources: OSM API /map (© OpenStreetMap contributors, ODbL), ČÚZK DMR5G (terrain), DMP1G (surface from lidar: sharp
# houses, no garden trees) and DMP OK (surface from aerial photos: every tree and the newer houses), CC BY 4.0.
# Writes ground.json + ground.i16 (heights in cm, row by row from the south-west), town.json and trees.json.
import json, math, os, subprocess, sys, time, xml.etree.ElementTree as ET
import numpy as np
from PIL import Image, ImageDraw
from pyproj import Transformer
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, "../cache/map"); os.makedirs(RAW, exist_ok=True)
sys.path[:0] = [HERE, os.path.join(HERE, "../bake")]; from tif import read_tif  # noqa: E402
from frame import E, LAT0, LON0, N, O, TILE  # noqa: E402
EXTENT = json.load(open(os.path.join(HERE, "extent.json"))); X0, X1, Y0, Y1 = (EXTENT[k] for k in ("x0", "x1", "y0", "y1"))
SQUARES, SEED, MAPPED = {tuple(s) for s in EXTENT["squares"]}, EXTENT.get("seed"), {tuple(s) for s in EXTENT.get("mapped", [])}
STEP, PX = 2, 1.0                          # metres between two heights of the ground; metres of a pixel of the rasters
BLOCK, ROOM = 8, 100                       # the work goes by blocks of so many squares on a side, with so many metres around

to_sj = Transformer.from_crs(4326, 5514, always_xy=True)
def local(lat, lon):
    d = np.array(to_sj.transform(lon, lat)) - O
    return round(float(d @ E), 2), round(float(d @ N), 2)
def square(x, y): return math.floor(x / TILE), math.floor(y / TILE)
def known(x, y): return bool(SEED and SEED[0] <= x <= SEED[2] and SEED[1] <= y <= SEED[3]) or square(x, y) in MAPPED
def fresh(x, y): return square(x, y) in SQUARES and not known(x, y)

def get(url, name):
    p = os.path.join(RAW, name)
    if not os.path.exists(p):
        subprocess.run(["curl", "-s", "-f", "-m", "100", "--retry", "3", "--retry-delay", "4", "-o", p + ".part", url], check=True); os.replace(p + ".part", p)
    return p

# ---- rasters: the axes of S-JTSK are turned against ours, so the box of a block covers all its four corners ----
class Block:
    """the three surfaces over a block of the town"""
    def __init__(self, bi, bj):
        self.at = bi, bj; s = BLOCK * TILE; self.x0, self.y0 = bi * s, bj * s; self.x1, self.y1 = self.x0 + s, self.y0 + s; self.have = {}
        c = np.array([O + x * E + y * N for x in (self.x0 - ROOM, self.x1 + ROOM) for y in (self.y0 - ROOM, self.y1 + ROOM)]); self.lo, self.hi = np.floor(c.min(0)), np.ceil(c.max(0))
    def raster(self, svc):
        if svc not in self.have:
            W, H = ((self.hi - self.lo) / PX).astype(int)
            A = read_tif(get(f"https://ags.cuzk.gov.cz/arcgis2/rest/services/{svc}/ImageServer/exportImage?bbox={self.lo[0]:.0f},{self.lo[1]:.0f},{self.hi[0]:.0f},{self.hi[1]:.0f}"
                             f"&bboxSR=5514&imageSR=5514&size={W},{H}&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image", f"{svc}_{self.at[0]}_{self.at[1]}.tif"))
            assert A.shape == (H, W), (A.shape, H, W)
            bad = ~np.isfinite(A) | (A < 100) | (A > 2000)
            if bad.any(): A = A[tuple(ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True))]
            self.have[svc] = A
        return self.have[svc]
    def sample(self, A, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); sx, sy = O[0] + x * E[0] + y * N[0], O[1] + x * E[1] + y * N[1]
        return ndimage.map_coordinates(A, [(self.hi[1] - sy) / PX - 0.5, (sx - self.lo[0]) / PX - 0.5], order=1, mode="nearest")
B = None                                   # the block the work is at
DTM, DSM, TOPS = (lambda: B.raster("dmr5g")), (lambda: B.raster("dmp1g")), (lambda: B.raster("dmp"))
def sample(A, x, y): return B.sample(A(), x, y)
blocks = [(i, j) for j in range(Y0 // TILE // BLOCK, -(-Y1 // TILE // BLOCK)) for i in range(X0 // TILE // BLOCK, -(-X1 // TILE // BLOCK))]

# ---- the ground ----
def land():
    """the heights over the whole box; what ground.i16 knows stays"""
    global B
    p = os.path.join(HERE, "ground.json"); old = json.load(open(p)) if os.path.exists(p) else None; nx, ny = (X1 - X0) // STEP + 1, (Y1 - Y0) // STEP + 1
    Z = np.zeros((ny, nx), "<i2"); done = np.zeros((ny, nx), bool); z0 = old and old["z0"]
    if old:
        z = np.fromfile(os.path.join(HERE, "ground.i16"), "<i2").reshape(old["ny"], old["nx"]); i, j = (old["x0"] - X0) // STEP, (old["y0"] - Y0) // STEP
        a, b, c, d = max(0, -i), max(0, -j), min(old["nx"], nx - i), min(old["ny"], ny - j); Z[j + b:j + d, i + a:i + c] = z[b:d, a:c]; done[j + b:j + d, i + a:i + c] = True
    else: B = Block(0, 0); z0 = float(sample(DTM, [0], [0])[0])
    for bi, bj in blocks:
        B = Block(bi, bj); i0, i1, j0, j1 = max(0, (B.x0 - X0) // STEP), min(nx, (B.x1 - X0) // STEP + 1), max(0, (B.y0 - Y0) // STEP), min(ny, (B.y1 - Y0) // STEP + 1); todo = ~done[j0:j1, i0:i1]
        if not todo.any(): continue
        gx, gy = np.meshgrid(X0 + STEP * np.arange(i0, i1), Y0 + STEP * np.arange(j0, j1)); z = B.sample(ndimage.gaussian_filter(DTM(), 0.7), gx, gy) - z0
        Z[j0:j1, i0:i1][todo] = np.round(z * 100)[todo]; done[j0:j1, i0:i1] = True
    Z.tofile(os.path.join(HERE, "ground.i16")); json.dump({"x0": X0, "y0": Y0, "step": STEP, "nx": nx, "ny": ny, "z0": round(z0, 3), "unit": 0.01}, open(p, "w"))
    return z0, Z
Z0, heights = land()

# ---- the map ----
mlat, mlon = 1 / 111200, 1 / (111320 * math.cos(math.radians(LAT0)))
nodes, ways, rels = {}, {}, {}
tags = lambda e: {t.get("k"): t.get("v") for t in e.findall("tag")}
PART = 4                                   # one question to the map covers so many squares on a side
for ci, cj in sorted({(i // PART, j // PART) for i, j in SQUARES if not (i, j) in MAPPED and not (SEED and SEED[0] <= i * TILE and (i + 1) * TILE <= SEED[2] and SEED[1] <= j * TILE and (j + 1) * TILE <= SEED[3])}):
    x0, x1, y0, y1 = ci * PART * TILE, (ci + 1) * PART * TILE, cj * PART * TILE, (cj + 1) * PART * TILE
    root = ET.parse(get(f"https://api.openstreetmap.org/api/0.6/map?bbox={LON0 + x0 * mlon:.5f},{LAT0 + y0 * mlat:.5f},{LON0 + x1 * mlon:.5f},{LAT0 + y1 * mlat:.5f}", f"osm_{ci}_{cj}.xml")).getroot()
    for n in root.findall("node"): nodes[n.get("id")] = (local(float(n.get("lat")), float(n.get("lon"))), tags(n))
    for w in root.findall("way"): ways[w.get("id")] = ([r.get("ref") for r in w.findall("nd")], tags(w))
    for r in root.findall("relation"): rels[r.get("id")] = ([(m.get("type"), m.get("ref"), m.get("role")) for m in r.findall("member")], tags(r))

def line(refs): return [list(nodes[r][0]) for r in refs if r in nodes]
path = os.path.join(HERE, "town.json"); town = json.load(open(path)) if os.path.exists(path) else {k: [] for k in ("houses", "streets", "rails", "waters", "areas", "walls", "points")}
have = {x["id"] for k in town for x in town[k]}; houses, streets, rails, waters, areas, walls, points = ([] for _ in range(7)); plans = []
def new(id_, pts, whole=False):
    """not in the map yet and standing where nobody has looked: a house with its middle, a street or a wood with any of its points"""
    return id_ not in have and (fresh(*np.mean(pts, 0)) if whole else any(fresh(*p) for p in pts))
ROAD = {"primary", "secondary", "tertiary", "residential", "living_street", "service", "unclassified", "pedestrian", "footway", "path", "steps", "track", "cycleway", "primary_link", "secondary_link", "tertiary_link"}
def area_kind(t):
    if t.get("natural") == "water" or t.get("water"): return "water"
    if t.get("landuse") == "forest" or t.get("natural") == "wood": return "wood"
    if t.get("natural") == "scrub": return "scrub"
    if t.get("leisure") in ("park", "garden", "pitch", "playground") : return t["leisure"]
    if t.get("landuse") in ("meadow", "grass", "orchard", "allotments", "farmland", "cemetery", "railway", "industrial", "construction", "village_green", "farmyard"): return t["landuse"]
    if t.get("natural") == "grassland": return "meadow"
    if t.get("amenity") in ("parking", "grave_yard", "school", "kindergarten", "hospital"): return t["amenity"]
    return None
KEEP = ("name", "height", "building", "building:levels", "roof:shape", "roof:levels", "amenity", "shop", "tourism", "historic", "man_made", "railway", "addr:street", "addr:conscriptionnumber", "addr:streetnumber", "addr:housenumber", "office", "craft", "religion", "start_date", "surface", "tunnel", "bridge", "layer", "barrier", "natural", "leaf_type", "species", "artwork_type", "memorial", "information", "highway", "leisure", "sport", "service", "oneway", "electrified", "waterway", "cuisine")
PUBLIC = {"school", "library", "townhall", "clinic", "hospital", "place_of_worship", "post_office", "bus_station", "social_facility", "theatre", "community_centre", "kindergarten"}
def slim(t):
    """what is kept of the tags; a name only where it is the name of a place for everybody: a firm often carries the name of a person"""
    public = t.get("highway") or t.get("historic") or t.get("railway") or t.get("waterway") or t.get("natural") or t.get("place") or t.get("leisure") in ("park", "stadium") or t.get("tourism") in ("artwork", "museum", "viewpoint") or t.get("amenity") in PUBLIC
    return {k: t[k] for k in KEEP if k in t and (k != "name" or public)}

def within(ring, qx, qy):
    inn = np.zeros(np.shape(qx), bool)
    for (ax, ay), (bx, by) in zip(ring, np.roll(ring, 1, 0)):
        if ay != by: inn ^= ((ay > qy) != (by > qy)) & (qx < (bx - ax) * (qy - ay) / (by - ay) + ax)
    return inn
def roof(P, h):
    """How the roof lies in the measured surface: [share of flat, share of slopes along the ridge (hips), direction of the ridge
    in degrees, height of the eaves, height of the ridge], heights over the square. None where the house is too small to tell."""
    x0, y0 = P.min(0) - 1; x1, y1 = P.max(0) + 1
    qx, qy = np.meshgrid(np.arange(x0, x1 + 0.1), np.arange(y0, y1 + 0.1))
    inn = within(P, qx, qy)
    if inn.sum() < 24: return None
    A = DSM if h and np.median(sample(DSM, qx[inn], qy[inn]) - sample(DTM, qx[inn], qy[inn])) > 1.8 else TOPS
    Z = sample(A, qx, qy) - Z0
    core = ndimage.binary_erosion(inn)
    if core.sum() < 9: core = inn
    gy, gx = np.gradient(ndimage.gaussian_filter(Z, 0.6)); gx, gy, s = gx[core], gy[core], np.hypot(gx, gy)[core]
    slope = (s > 0.25) & (s < 2.5)
    lo, hi = float(np.percentile(Z[core], 6)), float(np.percentile(Z[core], 97))
    if slope.sum() < 5: return [1.0, 0.0, 0, round(lo, 2), round(hi, 2)]
    a, w = 2 * np.arctan2(gy[slope], gx[slope]), np.minimum(s[slope], 1.2)
    fall = math.atan2(float((np.sin(a) * w).sum()), float((np.cos(a) * w).sum())) / 2
    along = np.abs(np.cos(a / 2 - fall)) < 0.6
    return [round(float((s < 0.2).mean()), 2), round(float(w[along].sum() / w.sum()), 2), round(math.degrees(fall + math.pi / 2) % 180), round(lo, 2), round(hi, 2)]

def house(id_, ring, t):
    if ring[0] == ring[-1]: ring = ring[:-1]
    if len(ring) < 3: return
    P = np.array(ring); x0, y0 = P.min(0); x1, y1 = P.max(0)
    qx, qy = np.meshgrid(np.arange(x0 + 0.5, max(x1, x0 + 0.6)), np.arange(y0 + 0.5, max(y1, y0 + 0.6)))
    inn = within(P, qx, qy)
    h = hm = None
    if inn.any():
        g = sample(DTM, qx[inn], qy[inn]); d = sample(DSM, qx[inn], qy[inn]) - g
        if np.median(d) < 1.8: d = sample(TOPS, qx[inn], qy[inn]) - g   # not in the lidar model
        h, hm = round(float(np.percentile(d, 95)), 2), round(float(np.median(d)), 2)
    foot = sample(DTM, P[:, 0], P[:, 1]) - Z0
    houses.append({"id": id_, "pts": ring, "h": h, "hm": hm, "base": round(float(foot.min()), 2), "top": round(float(foot.max()), 2), "roof": roof(P, h or 0), "tags": slim(t)})

used = set()
for rid, (mem, t) in rels.items():
    k = area_kind(t)
    if not (t.get("type") == "multipolygon" and ("building" in t or k)): continue
    # outer ways joined end to end
    parts = [list(ways[r][0]) for ty, r, role in mem if ty == "way" and role != "inner" and r in ways]
    rings = []
    while parts:
        c = parts.pop(0)
        while c[0] != c[-1]:
            for i, p in enumerate(parts):
                if p[0] == c[-1]: c += p[1:]; break
                if p[-1] == c[-1]: c += p[::-1][1:]; break
            else: break
            parts.pop(i)
        rings.append(line(c))
    for i, ring in enumerate(rings):
        if len(ring) < 4: continue
        if "building" in t: plans.append((f"r{rid}{'' if len(rings) == 1 else f'_{i}'}", ring, t)); used |= {r for ty, r, role in mem}
        elif new(f"r{rid}_{i}", ring): areas.append({"id": f"r{rid}_{i}", "kind": k, "pts": ring, "tags": slim(t)})
for wid, (refs, t) in ways.items():
    pts = line(refs)
    if len(pts) < 2: continue
    closed = refs[0] == refs[-1]
    if "building" in t and closed and wid not in used: plans.append(("w" + wid, pts, t)); continue
    if not new("w" + wid, pts): continue
    if t.get("highway") in ROAD:
        if closed and t.get("area") == "yes": areas.append({"id": "w" + wid, "kind": "plaza", "pts": pts, "tags": slim(t)})
        else: streets.append({"id": "w" + wid, "kind": t["highway"], "pts": pts, "tags": slim(t)})
        continue
    if t.get("railway") in ("rail", "light_rail", "narrow_gauge", "platform", "disused"): rails.append({"id": "w" + wid, "kind": t["railway"], "pts": pts, "tags": slim(t)}); continue
    if t.get("waterway"): waters.append({"id": "w" + wid, "kind": t["waterway"], "pts": pts, "tags": slim(t)}); continue
    if t.get("barrier") in ("wall", "fence", "hedge", "retaining_wall", "city_wall"): walls.append({"id": "w" + wid, "kind": t["barrier"], "pts": pts}); continue
    k = area_kind(t)
    if k and closed: areas.append({"id": "w" + wid, "kind": k, "pts": pts, "tags": slim(t)})
for nid, (p, t) in nodes.items():
    t2 = slim(t)
    if t2 and new("n" + nid, [p]) and not (set(t2) <= {"addr:street", "addr:conscriptionnumber", "addr:streetnumber", "addr:housenumber", "highway", "railway", "barrier", "surface"} and "addr:conscriptionnumber" not in t2): points.append({"id": "n" + nid, "at": list(p), "tags": t2})
# ---- houses and trees, block by block ----
def mask(polys, sx, sy):
    im = Image.new("L", (sx.shape[1], sx.shape[0])); d = ImageDraw.Draw(im); ox, oy = sx[0, 0], sy[0, 0]
    for p in polys: d.polygon([(x - ox, y - oy) for x, y in p], fill=1, outline=1)
    return np.asarray(im) > 0
def grove(block, houses, areas):
    """the tops of what stands in the aerial model and is neither a house nor known to the lidar model"""
    M = 40; sx, sy = np.meshgrid(np.arange(block.x0 - M, block.x1 + M), np.arange(block.y0 - M, block.y1 + M)); close = lambda p: max(q[0] for q in p) > sx[0, 0] and min(q[0] for q in p) < sx[0, -1] and max(q[1] for q in p) > sy[0, 0] and min(q[1] for q in p) < sy[-1, 0]
    g = sample(DTM, sx, sy); up, solid = sample(TOPS, sx, sy) - g, sample(DSM, sx, sy) - g
    built = ndimage.binary_dilation(mask((h["pts"] for h in houses if close(h["pts"])), sx, sy), iterations=1)
    wood = ndimage.binary_dilation(mask((a["pts"] for a in areas if a["kind"] in ("wood", "scrub") and close(a["pts"])), sx, sy), iterations=12)
    crown = (up > 2.8) & ~built & ((solid < 2) | wood); smooth = ndimage.gaussian_filter(np.where(crown, up, 0), 1.0)
    top = (smooth == ndimage.maximum_filter(smooth, size=5)) & crown & (smooth > 2.2) & (up < 42); wide = ndimage.distance_transform_edt(crown)
    return [[int(sx[j, i]), int(sy[j, i]), round(float(up[j, i]), 1), round(float(max(1.0, wide[j, i])), 1)] for j, i in zip(*np.nonzero(top)) if block.x0 <= sx[j, i] < block.x1 and block.y0 <= sy[j, i] < block.y1 and fresh(sx[j, i], sy[j, i])]
path2 = os.path.join(HERE, "trees.json"); trees = json.load(open(path2)) if os.path.exists(path2) else []; t0, before = time.time(), len(trees)
where = lambda p: (math.floor(p[0] / TILE / BLOCK), math.floor(p[1] / TILE / BLOCK)); plans = [p for p in plans if new(p[0], p[1][:-1] if p[1][0] == p[1][-1] else p[1], True)]; work = sorted({(i // BLOCK, j // BLOCK) for i, j in SQUARES if (i, j) not in MAPPED})
for b in work:
    B = Block(*b)
    for id_, ring, t in plans:
        if where(np.mean(ring[:-1] if ring[0] == ring[-1] else ring, 0)) == b: house(id_, ring, t)
for b in work: B = Block(*b); trees += grove(B, town["houses"] + houses, town["areas"] + areas)
for k, v in (("houses", houses), ("streets", streets), ("rails", rails), ("waters", waters), ("areas", areas), ("walls", walls), ("points", points)): print(f"{k}: {len(town[k])} + {len(v)}"); town[k] += v
json.dump(town, open(path, "w"), ensure_ascii=False, separators=(",", ":")); json.dump(trees, open(path2, "w"), separators=(",", ":"))
EXTENT["mapped"] = sorted(map(list, MAPPED | SQUARES)); json.dump(EXTENT, open(os.path.join(HERE, "extent.json"), "w"), separators=(",", ":"))
print(f"z0={Z0:.2f}, ground {heights.shape[1]}x{heights.shape[0]} from {heights.min() / 100:.0f} to {heights.max() / 100:.0f} m, trees {before} + {len(trees) - before}, {time.time() - t0:.0f} s")
