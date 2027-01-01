# Map data of the whole town (Česká Třebová), from the woods above Javorka to the crucifix on the Semanín road.
#   python3 -m venv venv && venv/bin/pip install pyproj numpy pillow scipy
#   venv/bin/python map/fetch.py            (add --offline to reuse the downloaded files in map/raw/)
# It overwrites ground.json, ground.i16, town.json and trees.json next to this script.
# Frame: origin = centre of Staré náměstí, +X geographic east, +Y north, metres,
# z = 0 at the ground of the square. assets/worldmap.json places the zones in the same frame.
# Sources: OSM API /map (© OpenStreetMap contributors, ODbL), ČÚZK DMR5G (terrain), DMP1G (surface from lidar: sharp
# houses, no garden trees) and DMP OK (surface from aerial photos: every tree and the newer houses), CC BY 4.0.
# Writes ground.json + ground.i16 (heights in cm, row by row from the south-west), town.json and trees.json.
import json, math, os, subprocess, sys, xml.etree.ElementTree as ET
import numpy as np
from pyproj import Transformer
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, "raw"); os.makedirs(RAW, exist_ok=True)
sys.path.insert(0, HERE); from tif import read_tif  # noqa: E402
OFFLINE = "--offline" in sys.argv
LAT0, LON0 = 49.901705, 16.447964          # centre of Staré náměstí
X0, X1, Y0, Y1 = -1360, 1000, -1040, 800   # the ground: the town and the hills one sees from it
TX0, TX1, TY0, TY1 = -1060, 680, -740, 500  # houses, streets and trees
STEP = 2                                   # metres between two heights
PX = 1.0                                   # raster resolution (m)

to_sj = Transformer.from_crs(4326, 5514, always_xy=True)
O = np.array(to_sj.transform(LON0, LAT0))
e1 = np.array(to_sj.transform(LON0 + 1e-4, LAT0)) - O; E = e1 / np.linalg.norm(e1)
n1 = np.array(to_sj.transform(LON0, LAT0 + 1e-4)) - O; N = n1 - E * (n1 @ E); N /= np.linalg.norm(N)
def local(lat, lon):
    d = np.array(to_sj.transform(lon, lat)) - O
    return round(float(d @ E), 2), round(float(d @ N), 2)

def get(url, name):
    p = os.path.join(RAW, name)
    if not (OFFLINE and os.path.exists(p)): subprocess.run(["curl", "-s", "-f", "-m", "300", "-A", "ceska-trebova-3d/1.0", "-o", p, url], check=True)
    return p

# ---- rasters: the axes of S-JTSK are turned against ours, so the box covers all four corners ----
corners = [O + x * E + y * N for x in (X0 - 4, X1 + 4) for y in (Y0 - 4, Y1 + 4)]
bb = [math.floor(min(c[0] for c in corners)), math.floor(min(c[1] for c in corners)), math.ceil(max(c[0] for c in corners)), math.ceil(max(c[1] for c in corners))]
W, H = round((bb[2] - bb[0]) / PX), round((bb[3] - bb[1]) / PX)
def raster(svc):
    A = read_tif(get(f"https://ags.cuzk.cz/arcgis2/rest/services/{svc}/ImageServer/exportImage?bbox={bb[0]},{bb[1]},{bb[2]},{bb[3]}"
                     f"&bboxSR=5514&imageSR=5514&size={W},{H}&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image", svc + ".tif"))
    assert A.shape == (H, W), (A.shape, H, W)
    bad = ~np.isfinite(A) | (A < 100) | (A > 2000)
    if bad.any(): A = A[tuple(ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True))]
    return A
DTM, DSM, TOPS = raster("dmr5g"), raster("dmp1g"), raster("dmp")
def sample(A, x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    sx, sy = O[0] + x * E[0] + y * N[0], O[1] + x * E[1] + y * N[1]
    return ndimage.map_coordinates(A, [(bb[3] - sy) / PX - 0.5, (sx - bb[0]) / PX - 0.5], order=1, mode="nearest")
Z0 = float(sample(DTM, [0], [0])[0])

nx, ny = (X1 - X0) // STEP + 1, (Y1 - Y0) // STEP + 1
gx, gy = np.meshgrid(X0 + STEP * np.arange(nx), Y0 + STEP * np.arange(ny))
ground = sample(ndimage.gaussian_filter(DTM, 0.7), gx, gy) - Z0
np.round(ground * 100).astype("<i2").tofile(os.path.join(HERE, "ground.i16"))
json.dump({"x0": X0, "y0": Y0, "step": STEP, "nx": nx, "ny": ny, "z0": round(Z0, 3), "unit": 0.01}, open(os.path.join(HERE, "ground.json"), "w"))

# ---- the map ----
mlat, mlon = 1 / 111200, 1 / (111320 * math.cos(math.radians(LAT0)))
nodes, ways, rels = {}, {}, {}
KX, KY = 3, 2
for i in range(KX):
    for j in range(KY):
        x0, x1 = TX0 + (TX1 - TX0) * i / KX, TX0 + (TX1 - TX0) * (i + 1) / KX
        y0, y1 = TY0 + (TY1 - TY0) * j / KY, TY0 + (TY1 - TY0) * (j + 1) / KY
        root = ET.parse(get(f"https://api.openstreetmap.org/api/0.6/map?bbox={LON0 + x0 * mlon:.5f},{LAT0 + y0 * mlat:.5f},{LON0 + x1 * mlon:.5f},{LAT0 + y1 * mlat:.5f}", f"osm_{i}{j}.xml")).getroot()
        tags = lambda e: {t.get("k"): t.get("v") for t in e.findall("tag")}
        for n in root.findall("node"): nodes[n.get("id")] = (local(float(n.get("lat")), float(n.get("lon"))), tags(n))
        for w in root.findall("way"): ways[w.get("id")] = ([r.get("ref") for r in w.findall("nd")], tags(w))
        for r in root.findall("relation"): rels[r.get("id")] = ([(m.get("type"), m.get("ref"), m.get("role")) for m in r.findall("member")], tags(r))

def line(refs): return [list(nodes[r][0]) for r in refs if r in nodes]
def near(pts): return any(TX0 <= x <= TX1 and TY0 <= y <= TY1 for x, y in pts)
houses, streets, rails, waters, areas, walls, points = [], [], [], [], [], [], []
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
slim = lambda t: {k: t[k] for k in KEEP if k in t}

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
        if len(ring) < 4 or not near(ring): continue
        if "building" in t: house(f"r{rid}{'' if len(rings) == 1 else f'_{i}'}", ring, t); used |= {r for ty, r, role in mem}
        else: areas.append({"id": f"r{rid}_{i}", "kind": k, "pts": ring, "tags": slim(t)})
for wid, (refs, t) in ways.items():
    pts = line(refs)
    if len(pts) < 2 or not near(pts): continue
    closed = refs[0] == refs[-1]
    if "building" in t and closed and wid not in used: house("w" + wid, pts, t); continue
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
    if t2 and near([p]) and not (set(t2) <= {"addr:street", "addr:conscriptionnumber", "addr:streetnumber", "addr:housenumber", "highway", "railway", "barrier", "surface"} and "addr:conscriptionnumber" not in t2): points.append({"id": "n" + nid, "at": list(p), "tags": t2})
json.dump({"houses": houses, "streets": streets, "rails": rails, "waters": waters, "areas": areas, "walls": walls, "points": points}, open(os.path.join(HERE, "town.json"), "w"), ensure_ascii=False, separators=(",", ":"))

# ---- trees: the tops of what stands in the aerial model and is neither a house nor known to the lidar model ----
from PIL import Image, ImageDraw  # noqa: E402
sx, sy = np.meshgrid(np.arange(TX0, TX1 + 0.1), np.arange(TY0, TY1 + 0.1))
g = sample(DTM, sx, sy); up, solid = sample(TOPS, sx, sy) - g, sample(DSM, sx, sy) - g
def mask(polys):
    im = Image.new("L", (sx.shape[1], sx.shape[0])); d = ImageDraw.Draw(im)
    for p in polys: d.polygon([(x - TX0, y - TY0) for x, y in p], fill=1, outline=1)
    return np.asarray(im) > 0
built = ndimage.binary_dilation(mask(h["pts"] for h in houses), iterations=1)
wood = ndimage.binary_dilation(mask(a["pts"] for a in areas if a["kind"] in ("wood", "scrub")), iterations=12)
crown = (up > 2.8) & ~built & ((solid < 2) | wood)
smooth = ndimage.gaussian_filter(np.where(crown, up, 0), 1.0)
top = (smooth == ndimage.maximum_filter(smooth, size=5)) & crown & (smooth > 2.2) & (up < 42)
wide = ndimage.distance_transform_edt(crown)
trees = [[int(sx[j, i]), int(sy[j, i]), round(float(up[j, i]), 1), round(float(max(1.0, wide[j, i])), 1)] for j, i in zip(*np.nonzero(top))]
json.dump(trees, open(os.path.join(HERE, "trees.json"), "w"), separators=(",", ":"))
print(f"z0={Z0:.2f}, ground {nx}x{ny} from {ground.min():.0f} to {ground.max():.0f} m, houses {len(houses)}, streets {len(streets)}, rails {len(rails)}, waters {len(waters)}, areas {len(areas)}, walls {len(walls)}, points {len(points)}, trees {len(trees)}")
