"""The land: the ground of the town with its photo, the country around it, and the trees with the colour of their crowns.

    .venv/bin/python bake/land.py

Needs cache/ground (ground.py) and map/lean.json (lean.py). Writes web/public/town/: ground.bin.gz, ground/<i>_<j>.webp for each
square, wide/<a>_<b>.webp for each block of 8 by 8 squares, around.bin.gz, around.webp, trees.json, power.json (a copy from map/). A .bin.gz holds heights as 16-bit steps of one centimetre (the town) or ten (the
country), row by row from the south-west, each as its difference from the one before; where the town has no square the ground
repeats the height before it. © ČÚZK, CC BY 4.0, changed.
"""
import gzip, json, os, shutil, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree
from frame import E, N, O, SQUARES, TILE, X0, X1, Y0, Y1, houses, tiles
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT, RAW = f"{ROOT}/web/public/town", f"{ROOT}/cache/around"
sys.path.insert(0, f"{ROOT}/map"); from tif import read_tif  # noqa: E402
os.makedirs(f"{OUT}/ground", exist_ok=True); os.makedirs(RAW, exist_ok=True)
FAR, STEP = 4096, 16                                            # the country: half of its side and its grid, metres

def pack(name, a):
    d = np.diff(a.astype(np.int32), axis=1, prepend=0); d[:, 0] = np.diff(a[:, 0].astype(np.int32), prepend=0)
    with gzip.GzipFile(f"{OUT}/{name}.bin.gz", "wb", 9, mtime=0) as f: f.write(d.astype("<i2").tobytes())

def get(name, url):
    p = f"{RAW}/{name}"
    if not os.path.exists(p): subprocess.run(["curl", "-s", "-f", "-m", "110", "--retry", "2", "-o", p + ".part", url], check=True); os.replace(p + ".part", p)
    return p

WIDE, SIDE = 8, 768                                             # a picture from afar: squares and pixels on a side

def nodes(step):
    """for a grid of this step over the box of the town: does the point lie in a square of the town or on its edge?"""
    n = TILE // step; m = np.zeros(((Y1 - Y0) // step + 1, (X1 - X0) // step + 1), bool)
    for i, j in tiles(): a, b = (i * TILE - X0) // step, (j * TILE - Y0) // step; m[b:b + n + 1, a:a + n + 1] = True
    return m
def cut(ij):
    i, j = ij; src, to = f"{ROOT}/cache/ground/{i}_{j}.webp", f"{OUT}/ground/{i}_{j}.webp"; im = Image.open(src).convert("RGB")
    if not os.path.exists(to) or os.path.getmtime(to) <= os.path.getmtime(src): im.save(to, quality=68, method=4)      # what is newer than its source is done
    return im.resize((SIDE // WIDE,) * 2, Image.BOX)
def town():
    g = json.load(open(f"{ROOT}/map/ground.json")); z = np.fromfile(f"{ROOT}/map/ground.i16", "<i2").reshape(g["ny"], g["nx"]); s = g["step"]
    z = z[(Y0 - g["y0"]) // s:(Y1 - g["y0"]) // s + 1, (X0 - g["x0"]) // s:(X1 - g["x0"]) // s + 1]; m = nodes(s)
    last = np.where(m, np.arange(m.shape[1]), 0); last = np.maximum.accumulate(last, 1); pack("ground", z[np.arange(len(z))[:, None], last])
    os.makedirs(f"{OUT}/wide", exist_ok=True); k = SIDE // WIDE; blocks = {}
    with ProcessPoolExecutor(3) as ex:
        for (i, j), im in zip(tiles(), ex.map(cut, tiles(), chunksize=16)): blocks.setdefault((i // WIDE, j // WIDE), []).append((i % WIDE, j % WIDE, im))
    for (a, b), parts in blocks.items():
        # the squares which are missing get the colour of the others, so that the edge does not show
        c = tuple(int(v) for v in np.mean([np.asarray(im).mean((0, 1)) for _, _, im in parts], 0)); wide = Image.new("RGB", (SIDE, SIDE), c)
        for i, j, im in parts: wide.paste(im, (i * k, (WIDE - 1 - j) * k))
        wide.save(f"{OUT}/wide/{a}_{b}.webp", quality=70, method=5)
    return z / 100.0, g["z0"]

def country(z, z0):
    c = np.array([O + a * E + b * N for a in (-FAR, FAR) for b in (-FAR, FAR)]); lo, hi = np.floor(c.min(0)) - 20, np.ceil(c.max(0)) + 20; w = int(hi[0] - lo[0]); h = int(hi[1] - lo[1])
    def field(svc, px):
        W, H = w // px, h // px; A = read_tif(get(f"{svc}.tif", f"https://ags.cuzk.cz/arcgis2/rest/services/{svc}/ImageServer/exportImage?bbox={lo[0]},{lo[1]},{hi[0]},{hi[1]}&bboxSR=5514&imageSR=5514&size={W},{H}&format=tiff&pixelType=F32&interpolation=RSP_BilinearInterpolation&f=image"))
        bad = ~np.isfinite(A) | (A < 100) | (A > 2000)
        return A[tuple(ndimage.distance_transform_edt(bad, return_distances=False, return_indices=True))] if bad.any() else A
    n = 2 * FAR // STEP + 1; gx, gy = np.meshgrid(np.linspace(-FAR, FAR, n), np.linspace(-FAR, FAR, n)); sx, sy = O[0] + gx * E[0] + gy * N[0], O[1] + gx * E[1] + gy * N[1]
    def at(A): kx, ky = A.shape[1] / (hi[0] - lo[0]), A.shape[0] / (hi[1] - lo[1]); return ndimage.map_coordinates(A, [(hi[1] - sy) * ky - 0.5, (sx - lo[0]) * kx - 0.5], order=1, mode="nearest") - z0
    surface = at(ndimage.gaussian_filter(field("dmp1g", 4), 1.2))          # the surface with its woods
    # along the edge of the town the country meets its ground, and it slips under it inside
    i0, i1, j0, j1 = (X0 + FAR) // STEP, (X1 + FAR) // STEP, (Y0 + FAR) // STEP, (Y1 + FAR) // STEP; surface[j0:j1 + 1, i0:i1 + 1] = np.where(nodes(STEP), z[::STEP // 2, ::STEP // 2], surface[j0:j1 + 1, i0:i1 + 1])
    pack("around", np.round(surface * 10))
    if os.path.exists(f"{OUT}/around.webp"): return             # the photo of the country does not change with the town; delete it for a new one
    px, parts = 2, []; im = Image.new("RGB", (2 * FAR // px,) * 2); W, H = w // px, h // px; whole = Image.new("RGB", (W, H)); half = (W // 2 + 1, H // 2 + 1)
    for a in range(2):
        for b in range(2):
            x0, y1, pw, ph = a * half[0], b * half[1], min(half[0], W - a * half[0]), min(half[1], H - b * half[1])
            q = f"{lo[0] + x0 * px},{hi[1] - (y1 + ph) * px},{lo[0] + (x0 + pw) * px},{hi[1] - y1 * px}"
            whole.paste(Image.open(get(f"photo_{a}{b}.jpg", f"https://ags.cuzk.cz/arcgis1/rest/services/ORTOFOTO/MapServer/export?bbox={q}&bboxSR=5514&imageSR=5514&size={pw},{ph}&format=jpg&f=image")), (x0, y1))
    p0 = O - FAR * E + FAR * N; im = whole.transform(im.size, Image.AFFINE, (E[0], -N[0], (p0[0] - lo[0]) / px, -E[1], N[1], (hi[1] - p0[1]) / px), Image.BICUBIC); im.save(f"{OUT}/around.webp", quality=66, method=5)

def outline(r, p):
    """metres from a place to the outline of a house"""
    v = np.roll(r, -1, 0) - r; t = np.clip(((p - r) * v).sum(1) / np.maximum((v * v).sum(1), 1e-9), 0, 1); return float(np.hypot(*(r + v * t[:, None] - p).T).min())
def added():
    """the parts of houses which stand outside the plan of the map, drawn after photographs (`free` and `beside` in map/fronts.json)"""
    for b in json.load(open(f"{ROOT}/map/fronts.json"))["blocks"]:
        a = np.array(b["from"], float); u = np.array(b["to"], float) - a; u /= np.hypot(*u); v = np.array([-u[1], u[0]])
        for x0, y0, x1, y1 in [c["box"] for c in b.get("cells", []) if c.get("free")] + b.get("beside", []): yield np.array([a + u * x + v * y for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))])
def crowns():
    """each tree of map/trees.json with the colour of its crown: [x, y, height, radius, r, g, b]"""
    from looks import rgb, within
    L = json.load(open(f"{ROOT}/map/lean.json")); town = houses(); H = {h["id"]: np.mean(h["pts"], 0) for h in town}; ids = [i for i in L["houses"] if i in H]; mid = np.array([H[i] for i in ids]); pic = np.array([L["houses"][i] for i in ids]); places = np.array(L["places"]); out, false = [], 0
    spot = np.random.default_rng(1).uniform(-1, 1, (60, 2)); spot = spot[np.hypot(*spot.T) < 1]
    rough = json.load(open(f"{ROOT}/map/crowns.json")); trees = sorted((t + [q] for t, q in zip(json.load(open(f"{ROOT}/map/trees.json")), rough) if (t[0] // TILE, t[1] // TILE) in SQUARES), key=lambda t: (t[0] // TILE, t[1] // TILE)); near = cKDTree(mid).query(np.array([t[:2] for t in trees], float))[1]
    # no tree grows through a house which the map of the trees did not know yet; where one was finished after the photo they had to make room
    late = [(np.array(h["pts"], float), 3.0 if "new" in h else 1.0) for h in town if "new" in h or h["id"][0] in "bz"]
    late += [(np.array([q[:2] for q in b["left"] + b["right"][::-1]], float), 0.0) for b in json.load(open(f"{ROOT}/map/bridges.json"))]      # nor through the deck of a bridge
    late += [(r, 0.0) for r in added()]      # nor in a part of a house which only its photograph knows
    low, high = np.array([r.min(0) for r, _ in late]) - 4, np.array([r.max(0) for r, _ in late]) + 4
    def built(p): return any(within(late[i][0], p[None])[0] or outline(late[i][0], p) < late[i][1] for i in np.flatnonzero(((low < p) & (high > p)).all(1)))
    # nor on a track in use: what the laser saw there were wagons, and the masts beside them
    line = [a + (b - a) * np.linspace(0, 1, max(2, int(np.hypot(*(b - a)) * 2)))[:, None] for w in json.load(open(f"{ROOT}/map/town.json"))["rails"] if w["tags"].get("railway") == "rail" and not w["tags"].get("tunnel") for P in [np.array(w["pts"], float)] for a, b in zip(P, P[1:])]
    track = cKDTree(np.concatenate(line)).query(np.array([t[:2] for t in trees], float))[0]
    # nor where a pole or a tower of the power lines stands, nor in the yard of a substation, nor right under a wire where the surface is
    # ragged or the photo shows only shade: what the laser saw there were poles, switches and the wires themselves
    shutil.copy(f"{ROOT}/map/power.json", f"{OUT}/power.json"); P = json.load(open(f"{ROOT}/map/power.json")); poles = P["poles"]; spot2 = np.array([t[:2] for t in trees], float); tall = np.array([t[2] for t in trees], float)
    gap, which = cKDTree([p["at"] for p in poles]).query(spot2); pole = gap < np.array([1.0 if p["kind"] == "pole" else 3.0 if p["h"] > 24 else 2.0 for p in poles])[which]
    pole |= (gap < 5.5) & (np.array([t[-1] for t in trees]) >= 98) & np.array([p["kind"] in ("tower", "mast") for p in poles])[which]      # its legs and arms
    wire = np.zeros(len(trees), bool)
    for y in P["yards"]: pole |= within(np.array(y, float), spot2)
    g = json.load(open(f"{ROOT}/map/ground.json")); Z = np.fromfile(f"{ROOT}/map/ground.i16", "<i2").reshape(g["ny"], g["nx"]) / 100.0
    def foot(p): q = (np.atleast_2d(p) - (g["x0"], g["y0"])) / g["step"]; return ndimage.map_coordinates(Z, [q[:, 1], q[:, 0]], order=1, mode="nearest")
    base, top = foot(spot2), foot(np.array([p["at"] for p in poles], float)) + np.array([p["h"] for p in poles], float)
    for a, b, n, *_ in P["spans"]:
        A, B = np.array(poles[a]["at"]), np.array(poles[b]["at"]); u = B - A; l = np.hypot(*u); t = ((spot2 - A) @ u) / l ** 2; off = np.abs((spot2 - A) @ np.array([-u[1], u[0]])) / l; hang = top[a] * (1 - t) + top[b] * t - l * l / 2000 * t * (1 - t)      # as web/src/power.js hangs them
        big = n > 3 and max(poles[a]["h"], poles[b]["h"]) > 24; wire |= (t > 0) & (t < 1) & (off < (4.5 if big else 2)) & (hang - base - tall < (10 if big else 1.7))
    for (x, y, h, r, rough), q, rail, post, under in zip(trees, near, track, pole, wire):
        if built(np.array([x, y], float)): continue
        if post: false += 1; continue
        if rail < 1.7: false += 1; continue
        p = np.array([x, y], float); k = (p - places[pic[q]]) / L["height"]; c = rgb(p + k * h * 0.75 + spot * min(r, 4) * 0.8); c = c[np.isfinite(c[:, 0])]
        if not len(c): continue
        v = np.median(c[c.sum(1) >= np.median(c.sum(1))], 0) ** (1 / 2.2); red, green, blue = 255 * v
        if under and (rough >= 98 or green < 70): false += 1; continue
        # smooth or not green at all: a roof, a lorry, a wagon
        if (rail < 4 and green <= max(red, blue)) or (h < 13 and ((rough < 12 and green - max(red, blue) < 3 and max(red, green, blue) > 90) or (rough < 25 and green < max(red, blue) and max(red, green, blue) > 110))): false += 1; continue
        out.append([x, y, h, r, *(int(round(q)) for q in (red, green, blue))])
    json.dump(out, open(f"{OUT}/trees.json", "w"), separators=(",", ":")); return len(out), "trees,", false, "taken for roofs, lorries and pylons"

if __name__ == "__main__":
    z, z0 = town(); country(z, z0); print(*crowns()); print({f: os.path.getsize(f"{OUT}/{f}") for f in os.listdir(OUT) if os.path.isfile(f"{OUT}/{f}")})
