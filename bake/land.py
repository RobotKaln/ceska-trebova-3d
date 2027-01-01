"""The land: the ground of the town with its photo, the country around it, and the trees with the colour of their crowns.

    .venv/bin/python bake/land.py

Needs cache/ground (ground.py) and cache/lean.json (lean.py). Writes web/public/town/: ground.bin.gz, ground.webp, ground/<i>_<j>.webp,
around.bin.gz, around.webp, trees.json. A .bin.gz holds heights as 16-bit steps of one centimetre (the town) or ten (the
country), row by row from the south-west, each as its difference from the one before. © ČÚZK, CC BY 4.0, changed.
"""
import gzip, json, os, subprocess, sys
import numpy as np
from PIL import Image
from scipy import ndimage
from frame import E, N, O, TILE, X0, X1, Y0, Y1, tiles
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OUT, RAW = f"{ROOT}/web/public/town", f"{ROOT}/cache/around"
sys.path.insert(0, f"{ROOT}/map"); from tif import read_tif  # noqa: E402
os.makedirs(f"{OUT}/ground", exist_ok=True); os.makedirs(RAW, exist_ok=True)
FAR, STEP = 4096, 16                                            # the country: half of its side and its grid, metres

def pack(name, a):
    d = np.diff(a.astype(np.int32), axis=1, prepend=0); d[:, 0] = np.diff(a[:, 0].astype(np.int32), prepend=0)
    with gzip.GzipFile(f"{OUT}/{name}.bin.gz", "wb", 9, mtime=0) as f: f.write(d.astype("<i2").tobytes())

def get(name, url):
    p = f"{RAW}/{name}"
    if not os.path.exists(p): subprocess.run(["curl", "-s", "-f", "-m", "110", "--retry", "2", "-A", "ceska-trebova-3d/1.0", "-o", p + ".part", url], check=True); os.replace(p + ".part", p)
    return p

def town():
    g = json.load(open(f"{ROOT}/map/ground.json")); z = np.fromfile(f"{ROOT}/map/ground.i16", "<i2").reshape(g["ny"], g["nx"]); s = g["step"]
    z = z[(Y0 - g["y0"]) // s:(Y1 - g["y0"]) // s + 1, (X0 - g["x0"]) // s:(X1 - g["x0"]) // s + 1]; pack("ground", z)
    small = Image.new("RGB", (X1 - X0, Y1 - Y0))
    for i, j in tiles():
        im = Image.open(f"{ROOT}/cache/ground/{i}_{j}.webp"); small.paste(im.resize((TILE, TILE), Image.BOX), (i * TILE - X0, Y1 - (j + 1) * TILE)); im.save(f"{OUT}/ground/{i}_{j}.webp", quality=68, method=4)
    small.save(f"{OUT}/ground.webp", quality=72, method=5); return z / 100.0, g["z0"]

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
    i0, i1, j0, j1 = (X0 + FAR) // STEP, (X1 + FAR) // STEP, (Y0 + FAR) // STEP, (Y1 + FAR) // STEP; surface[j0:j1 + 1, i0:i1 + 1] = z[::STEP // 2, ::STEP // 2]
    pack("around", np.round(surface * 10))
    px, parts = 2, []; im = Image.new("RGB", (2 * FAR // px,) * 2); W, H = w // px, h // px; whole = Image.new("RGB", (W, H)); half = (W // 2 + 1, H // 2 + 1)
    for a in range(2):
        for b in range(2):
            x0, y1, pw, ph = a * half[0], b * half[1], min(half[0], W - a * half[0]), min(half[1], H - b * half[1])
            q = f"{lo[0] + x0 * px},{hi[1] - (y1 + ph) * px},{lo[0] + (x0 + pw) * px},{hi[1] - y1 * px}"
            whole.paste(Image.open(get(f"photo_{a}{b}.jpg", f"https://ags.cuzk.cz/arcgis1/rest/services/ORTOFOTO/MapServer/export?bbox={q}&bboxSR=5514&imageSR=5514&size={pw},{ph}&format=jpg&f=image")), (x0, y1))
    p0 = O - FAR * E + FAR * N; im = whole.transform(im.size, Image.AFFINE, (E[0], -N[0], (p0[0] - lo[0]) / px, -E[1], N[1], (hi[1] - p0[1]) / px), Image.BICUBIC); im.save(f"{OUT}/around.webp", quality=66, method=5)

def crowns():
    """each tree of map/trees.json with the colour of its crown: [x, y, height, radius, r, g, b]"""
    from looks import rgb
    L = json.load(open(f"{ROOT}/cache/lean.json")); H = {h["id"]: np.mean(h["pts"], 0) for h in json.load(open(f"{ROOT}/map/town.json"))["houses"]}; ids = list(L["houses"]); mid = np.array([H[i] for i in ids]); pic = np.array([L["houses"][i] for i in ids]); places = np.array(L["places"]); out = []
    spot = np.random.default_rng(1).uniform(-1, 1, (60, 2)); spot = spot[np.hypot(*spot.T) < 1]
    for x, y, h, r in sorted(json.load(open(f"{ROOT}/map/trees.json")), key=lambda t: (t[0] // TILE, t[1] // TILE)):
        p = np.array([x, y], float); k = (p - places[pic[np.hypot(*(mid - p).T).argmin()]]) / L["height"]; c = rgb(p + k * h * 0.75 + spot * min(r, 4) * 0.8); c = c[np.isfinite(c[:, 0])]
        if not len(c): continue
        v = np.median(c[c.sum(1) >= np.median(c.sum(1))], 0) ** (1 / 2.2); out.append([x, y, h, r, *(int(round(255 * q)) for q in v)])
    json.dump(out, open(f"{OUT}/trees.json", "w"), separators=(",", ":")); return len(out)

if __name__ == "__main__":
    z, z0 = town(); country(z, z0); print(crowns(), "trees"); print({f: os.path.getsize(f"{OUT}/{f}") for f in os.listdir(OUT) if os.path.isfile(f"{OUT}/{f}")})
