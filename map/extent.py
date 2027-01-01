"""Which squares of 128 m make up the town: those with buildings, in one piece around the old square, inside the municipality.

    .venv/bin/python map/extent.py

Asks the register of addresses and buildings (RÚIAN, © ČÚZK, CC BY 4.0) for the boundary of the municipality and for every
registered building. A square belongs to the town when two or more buildings stand in it and it touches the rest of the town;
gaps of one square are closed. Squares which are in map/extent.json already stay. Writes map/extent.json.
"""
import json, os, sys, urllib.parse, urllib.request
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "../bake"))
from frame import E, N, O, TILE  # noqa: E402
TOWN, HALF = 580031, 5000                                       # its number in the register; how far to look, metres
ALSO = [(-17, -7), (-16, -7)]                                   # the pilgrimage chapel Na Horách, alone in the woods above the last houses
URL = "https://ags.cuzk.gov.cz/arcgis/rest/services/RUIAN/MapServer"

def ask(layer, **q): return json.load(urllib.request.urlopen(f"{URL}/{layer}/query?" + urllib.parse.urlencode({"f": "json", "outSR": 5514, **q}), timeout=60))["features"]
def local(p): d = np.asarray(p, float) - O; return np.c_[d @ E, d @ N]
def inside(rings, p):
    inn = np.zeros(len(p), bool)
    for r in rings:
        for (ax, ay), (bx, by) in zip(r[:-1], r[1:]):
            if ay != by: inn ^= ((ay > p[:, 1]) != (by > p[:, 1])) & (p[:, 0] < (bx - ax) * (p[:, 1] - ay) / (by - ay) + ax)
    return inn

if __name__ == "__main__":
    rings = [local(r) for r in ask(12, where=f"kod={TOWN}", outFields="kod")[0]["geometry"]["rings"]]; houses, at = [], 0
    box = json.dumps({"xmin": O[0] - HALF, "ymin": O[1] - HALF, "xmax": O[0] + HALF, "ymax": O[1] + HALF})
    while True:
        f = ask(2, geometry=box, geometryType="esriGeometryEnvelope", inSR=5514, outFields="kod", resultOffset=at, resultRecordCount=1000, orderByFields="objectid")
        if not f: break
        at += len(f); houses += [[a["geometry"]["x"], a["geometry"]["y"]] for a in f if a.get("geometry")]
    p = local(houses); p = p[inside(rings, p)]; R = HALF // TILE + 2; n = np.zeros((2 * R, 2 * R), int); np.add.at(n, tuple((np.floor(p[:, ::-1] / TILE).astype(int) + R).T), 1)
    path = os.path.join(HERE, "extent.json"); have = np.zeros_like(n, bool)
    for i, j in json.load(open(path))["squares"] if os.path.exists(path) else []: have[j + R, i + R] = True
    before = have.sum()
    for i, j in ALSO: have[j + R, i + R] = True
    m = (n >= 2) | have; m |= ndimage.binary_closing(m, np.ones((3, 3))); parts, _ = ndimage.label(m, np.ones((3, 3))); m = ndimage.binary_fill_holes(parts == parts[R, R]) | have
    s = sorted([int(i) - R, int(j) - R] for j, i in np.argwhere(m)); a = np.array(s)
    rest = json.load(open(path)) if os.path.exists(path) else {}
    json.dump({**rest, "tile": TILE, "x0": int(a[:, 0].min()) * TILE, "x1": (int(a[:, 0].max()) + 1) * TILE, "y0": int(a[:, 1].min()) * TILE, "y1": (int(a[:, 1].max()) + 1) * TILE, "squares": s}, open(path, "w"), separators=(",", ":"))
    print(f"{len(s)} squares ({len(s) - before} new) with {n[m].sum()} of the {len(p)} registered buildings of the municipality")
