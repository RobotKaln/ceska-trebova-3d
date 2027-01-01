"""What the register of buildings (RÚIAN, ČÚZK, CC BY 4.0) knows about the houses of the map: the number of floors, the day
the house was finished, what it is built of. It also brings the houses the map does not have yet, and from the national map (ZABAGED, ČÚZK, CC BY 4.0) come
the buildings neither of them has, mostly workshops, garages and cottages, the parts by which a building is larger there than in the map, the roofs on posts, as over the platforms, and the sheds.
  .venv/bin/python map/register.py
Writes map/register.json {house: [floors, finished, built of]} (0 or "" where the register says nothing) and adds the missing houses to
map/town.json as b<number in the register>, z<number in ZABAGED> or, where it is only a part of a building, z<number in ZABAGED>_<which part>; what is in town.json stays as it is. The answers are kept in cache/map/."""
import collections, concurrent.futures, datetime, json, os, subprocess, sys, urllib.parse
import numpy as np, shapely, shapely.ops
from PIL import Image, ImageDraw
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, "../cache/map"); os.makedirs(RAW, exist_ok=True)
sys.path.insert(0, os.path.join(HERE, "../bake")); from frame import E, N, O, SQUARES, TILE, X0, X1, Y0, Y1  # noqa: E402
URL = "https://ags.cuzk.gov.cz/arcgis/rest/services/{}/query?"
RUIAN, BLOCKS, SHELTERS = ("RUIAN/MapServer/3", "ruian", "kod,dokonceni,pocetpodlazi,druhkonstrukcekod,zpusobvyuzitikod"), ("ZABAGED_POLOHOPIS/MapServer/99", "zabaged99", "fid_zbg"), ("ZABAGED_POLOHOPIS/MapServer/105", "zabaged105", "fid_zbg,podtypob_p")
USE = {1: "industrial", 6: "apartments", 7: "house", 8: "cabin", 10: "retail", 12: "industrial", 13: "farm_auxiliary", 17: "transportation", 18: "garage", 21: "greenhouse"}
INSTEAD = {24311642, 87318512}             # the map has a whole yard as their plan; the surface finds that nothing so large stands there
YARDS = {"w622649465"}                     # here OpenStreetMap has a whole yard as one building under construction; what stands in it is added
PART = 4                                   # one question covers so many squares on a side

def ask(part, what=RUIAN):
    p = os.path.join(RAW, f"{what[1]}_{part[0]}_{part[1]}.json")
    if not os.path.exists(p):
        s = PART * TILE; c = np.array([O + x * E + y * N for x in (part[0] * s, part[0] * s + s) for y in (part[1] * s, part[1] * s + s)]); lo, hi = c.min(0), c.max(0)
        q = {"where": "1=1", "geometry": f"{lo[0]},{lo[1]},{hi[0]},{hi[1]}", "geometryType": "esriGeometryEnvelope", "inSR": 5514, "outSR": 5514, "returnGeometry": "true", "f": "json",
             "outFields": what[2]}
        r = subprocess.run(["curl", "-s", "-f", "-m", "60", "--retry", "3", "--retry-delay", "4", URL.format(what[0]) + urllib.parse.urlencode(q)], check=True, capture_output=True, text=True).stdout
        assert not json.loads(r).get("exceededTransferLimit") and "features" in json.loads(r), r[:200]
        open(p, "w").write(r)
    return json.load(open(p))["features"]
found, plain, shelters, parts = {}, {}, {}, sorted({(i // PART, j // PART) for i, j in SQUARES})
with concurrent.futures.ThreadPoolExecutor(3) as pool:
    for fs in pool.map(ask, parts):
        for f in fs: found[f["attributes"]["kod"]] = f
    for what, into in ((BLOCKS, plain), (SHELTERS, shelters)):
        for fs in pool.map(lambda p: ask(p, what), parts):
            for f in fs: into[f["attributes"]["fid_zbg"]] = f
def ring(f):
    d = np.array(f["geometry"]["rings"][0], float)[:, :2] - O; r = np.c_[d @ E, d @ N]
    return r[:-1] if np.allclose(r[0], r[-1]) else r
inside = lambda r: (int(r.mean(0)[0] // TILE), int(r.mean(0)[1] // TILE)) in SQUARES
regs = [(f["attributes"], ring(f)) for _, f in sorted(found.items()) if f.get("geometry", {}).get("rings")]; regs = [q for q in regs if inside(q[1])]
day = lambda ms: str(datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=ms))[:10] if ms is not None else ""

path = os.path.join(HERE, "town.json"); town = json.load(open(path)); houses = town["houses"]; have = {h["id"] for h in houses}
Q = 2                                      # cells a metre
def paint(rings):
    im = Image.new("I", ((X1 - X0) * Q, (Y1 - Y0) * Q)); d = ImageDraw.Draw(im)
    for n, r in enumerate(rings): d.polygon([((x - X0) * Q, (y - Y0) * Q) for x, y in r], fill=n + 1)
    return np.asarray(im).ravel()
ours, theirs = paint([h["pts"] for h in houses]), paint([r for _, r in regs])
size, full = np.bincount(ours, minlength=len(houses) + 1), np.bincount(theirs, minlength=len(regs) + 1); both = (ours > 0) & (theirs > 0)
pairs = collections.Counter(zip(ours[both].tolist(), theirs[both].tolist())); best, taken = {}, collections.Counter()
for (i, j), n in pairs.items():
    taken[j] = max(taken[j], n)
    if n > best.get(i, (0, 0))[1]: best[i] = (j, n)
out = {}
for i, h in enumerate(houses, 1):
    j, n = best.get(i, (0, 0))
    if j and n > 0.5 * (size[i] + full[j] - n):          # the same house: the two plans share more than half of what they cover together
        a = regs[j - 1][0]; v = [a["pocetpodlazi"] or 0, day(a["dokonceni"]), a["druhkonstrukcekod"] or 0]
        if any(v): out[h["id"]] = v

# ---- houses only the register has ----
info = json.load(open(os.path.join(HERE, "ground.json"))); G = np.fromfile(os.path.join(HERE, "ground.i16"), "<i2").reshape(info["ny"], info["nx"]) * info["unit"]
def ground(p):
    u = (p - [info["x0"], info["y0"]]) / info["step"]; i, j = np.floor(u).astype(int).T; f, g = (u - np.floor(u)).T
    return (G[j, i] * (1 - f) + G[j, i + 1] * f) * (1 - g) + (G[j + 1, i] * (1 - f) + G[j + 1, i + 1] * f) * g
added = []
def add(id_, r, t):
    foot = ground(r); added.append({"id": id_, "pts": [[round(float(x), 2), round(float(y), 2)] for x, y in r], "h": None, "hm": None, "base": round(float(foot.min()), 2), "top": round(float(foot.max()), 2), "roof": None, "tags": t})
for j, (a, r) in enumerate(regs, 1):
    id_ = f"b{a['kod']}"
    if id_ in have or (taken[j] > 0.2 * max(full[j], 1) and a["kod"] not in INSTEAD) or full[j] < 9 * Q * Q: continue
    t = {"building": USE.get(a["zpusobvyuzitikod"], "yes")}
    if a["pocetpodlazi"]: t["building:levels"] = str(a["pocetpodlazi"])
    if a["dokonceni"] is not None: t["start_date"] = day(a["dokonceni"])
    add(id_, r, t); v = [a["pocetpodlazi"] or 0, day(a["dokonceni"]), a["druhkonstrukcekod"] or 0]
    if any(v): out[id_] = v
# ---- buildings only the national map has: where at least four fifths of the plan are free ----
ours = lambda: paint([h["pts"] for h in houses + added if h["id"] not in YARDS]) == 0
more = [(f"z{k}", ring(f)) for k, f in sorted(plain.items())]; more = [m for m in more if m[0] not in have and inside(m[1])]; mine = paint([r for _, r in more]); full = np.bincount(mine, minlength=len(more) + 1); alone = np.bincount(mine[ours()], minlength=len(more) + 1); known = [len(added)]
for n, (id_, r) in enumerate(more, 1):
    if full[n] >= 9 * Q * Q and alone[n] > 0.8 * full[n]: add(id_, r, {"building": "yes"})
known.append(len(added) - known[0])
# ---- what was built on to a house: the part of a building of the national map on which none of ours stands ----
def flat(g): return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and p.area > 0]
def whole(p):
    """without a yard inside: cut through it"""
    if not p.interiors: return [p]
    c = p.interiors[0].centroid; return [q for part in flat(shapely.ops.split(p, shapely.LineString([(c.x, p.bounds[1] - 1), (c.x, p.bounds[3] + 1)]))) for q in whole(part)]
solid = [shapely.make_valid(shapely.Polygon(h["pts"])) for h in houses + added if h["id"] not in YARDS and len(h["pts"]) > 2]; tree = shapely.STRtree(solid)
for k, f in sorted(plain.items()):
    rings = [np.array(r, float)[:, :2] - O for r in f["geometry"]["rings"]]; block = shapely.make_valid(shapely.Polygon(np.c_[rings[0] @ E, rings[0] @ N], [np.c_[r @ E, r @ N] for r in rings[1:]]))
    if f"z{k}" in have or not inside(np.array(block.centroid.coords)): continue
    rest = block.difference(shapely.union_all([solid[i] for i in tree.query(block)])); rest = rest.intersection(rest.buffer(-1.5, join_style="mitre").buffer(1.6, join_style="mitre")) if rest.area > 20 else rest      # strips under 3 m are only plans which do not fit
    for p in sorted((q for part in flat(rest) for q in whole(part)), key=lambda p: -p.area):
        p = p.simplify(0.25)
        if p.area < 20 or p.buffer(-1.4).is_empty: continue
        n = 1
        while f"z{k}_{n}" in have or any(h["id"] == f"z{k}_{n}" for h in added): n += 1
        add(f"z{k}_{n}", np.array(p.exterior.coords)[:-1], {"building": "yes"})
known.append(len(added) - sum(known))
# ---- roofs on posts and sheds: where no house stands yet ----
more = [(f"z{k}", ring(f), f["attributes"]["podtypob_p"]) for k, f in sorted(shelters.items())]; more = [m for m in more if m[0] not in have and inside(m[1])]
free, mine = ours(), paint([r for _, r, _ in more]); full = np.bincount(mine, minlength=len(more) + 1); alone = np.bincount(mine[free], minlength=len(more) + 1)
for n, (id_, r, kind) in enumerate(more, 1):
    if full[n] >= 9 * Q * Q and alone[n] > 0.65 * full[n]: add(id_, r, {"building": "shed" if kind.startswith("kůlna") else "greenhouse" if kind.startswith("skleník") else "roof"})
houses += added
json.dump(town, open(path, "w"), ensure_ascii=False, separators=(",", ":")); json.dump(out, open(os.path.join(HERE, "register.json"), "w"), separators=(",", ":"))
print(f"{len(regs)} buildings in the register, {len(out)} of our houses known to it in some way, floors of {sum(v[0] > 0 for v in out.values())}, {known[0]} houses of the register, {known[1]} buildings of the national map and {known[2]} parts of others, {len(added) - sum(known)} sheds and roofs on posts added")
