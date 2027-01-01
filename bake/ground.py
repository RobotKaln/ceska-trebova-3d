"""The photo of the ground without the houses: a house is drawn where it leans to, and what it covers there must go.

    .venv/bin/python bake/ground.py

Everything a house covers on the photo is filled from the ground around it. Writes cache/ground/<i>_<j>.webp, the same
squares as cache/photo; a square where nothing changed since the last time is left as it is. Changed against the photo of ČÚZK: the houses taken out and filled in.
"""
import hashlib, json, os
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw
from scipy.spatial import ConvexHull
from frame import TILE, houses as standing, tiles

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT, EDGE, K = f"{ROOT}/cache/ground", 16, 8                     # metres around the tile taken into account; pixels a metre
def sweeps():
    """for each house the ring which covers it on the photo with everything between its foot and its leaning roof"""
    houses = [h for h in standing() if "new" not in h]; L = json.load(open(f"{ROOT}/map/lean.json")); F, places = L["height"], np.array(L["places"])
    mid = np.array([np.mean(h["pts"], 0) for h in houses]); known = [i for i, h in enumerate(houses) if h["id"] in L["houses"]]; out = []
    for i, h in enumerate(houses):
        near = i if h["id"] in L["houses"] else known[int(np.hypot(*(mid[known] - mid[i]).T).argmin())]
        k = (mid[i] - places[L["houses"][houses[near]["id"]]]) / F; P = np.array(h["pts"], float); g = (h["base"] + h["top"]) / 2
        high = max(h["h"] or 3, (h["roof"][4] - g) if h["roof"] else 0) + 0.5
        for a, b in zip(P, np.roll(P, -1, 0)):                     # each wall with the shade of its lean, then the roof itself
            out.append([a, b, b + k * high, a + k * high])
        out.append(P); out.append(P + k * high); out.append(P + k * high * 0.6)
    return out
def fill(im, hole):
    """push and pull: every missing pixel gets the mean of the nearest level of detail which still knows something"""
    levels = [(im * ~hole[..., None], (~hole).astype(np.float32))]
    while min(levels[-1][1].shape) > 2:
        c, w = levels[-1]; h, v = (s // 2 * 2 for s in w.shape)
        sm = lambda a: a[:h, :v].reshape(h // 2, 2, v // 2, 2, *a.shape[2:]).sum((1, 3))
        C, W = sm(c), sm(w); m = np.maximum(W, 1e-6); t = np.minimum(W, 1); levels.append((C / m[..., None] * t[..., None], t))
    c, w = levels[-1]; full = c / np.maximum(w, 1e-6)[..., None]
    for c, w in levels[-2::-1]:
        up = np.asarray([np.asarray(Image.fromarray(full[..., q]).resize(w.shape[::-1], Image.BILINEAR)) for q in range(3)]).transpose(1, 2, 0)
        full = c + up * (1 - w)[..., None]
    return full
def near(i, j):
    """the sweeps which touch a square with its surroundings"""
    x0, y0, x1, y1 = i * TILE - EDGE, j * TILE - EDGE, (i + 1) * TILE + EDGE, (j + 1) * TILE + EDGE; return np.nonzero((BOX[:, 2] > x0) & (BOX[:, 0] < x1) & (BOX[:, 3] > y0) & (BOX[:, 1] < y1))[0]
def key(ij): return hashlib.md5(b"".join(np.round(SWEEPS[a], 2).tobytes() for a in near(*ij))).hexdigest()
def one(ij):
    i, j = ij; n = (TILE + 2 * EDGE) * K; x0, y1 = i * TILE - EDGE, (j + 1) * TILE + EDGE; im = Image.new("RGB", (n, n)); known = Image.new("L", (n, n))
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            f = f"{ROOT}/cache/photo/{i + a}_{j + b}.webp"
            if os.path.exists(f): at = ((EDGE + a * TILE) * K, (EDGE - b * TILE) * K); im.paste(Image.open(f), at); known.paste(255, (*at, at[0] + TILE * K, at[1] + TILE * K))
    m = Image.new("L", (n, n)); d = ImageDraw.Draw(m)
    for a in near(i, j):
            p = SWEEPS[a]; q = [((x - x0) * K, (y1 - y) * K) for x, y in p]; d.polygon(q, fill=255); d.line(q + q[:1], fill=255, width=11)      # the eaves stand out
    hole = (np.asarray(m) > 0) | (np.asarray(known) == 0); a = np.asarray(im, np.float32)
    if (np.asarray(m) > 0).any(): a = fill(a, hole)
    e = EDGE * K; Image.fromarray(a[e:-e, e:-e].clip(0, 255).astype(np.uint8)).save(f"{OUT}/{i}_{j}.webp", quality=80, method=4)

SWEEPS = [np.array(p) for p in sweeps()]; BOX = np.array([[*p.min(0), *p.max(0)] for p in SWEEPS])
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    # SHARE=0/4 … 3/4 does a quarter of the work
    k, n = map(int, os.environ.get("SHARE", "0/1").split("/")); work = tiles()[k::n]
    memo = f"{OUT}/keys_{k}_{n}.json"; old = json.load(open(memo)) if os.path.exists(memo) else {}; now = {f"{i}_{j}": key((i, j)) for i, j in work}; todo = [(i, j) for i, j in work if old.get(f"{i}_{j}") != now[f"{i}_{j}"] or not os.path.exists(f"{OUT}/{i}_{j}.webp")]
    with ProcessPoolExecutor(3) as ex: list(ex.map(one, todo, chunksize=4))
    json.dump(now, open(memo, "w")); print(len(todo), "of", len(work), "squares")
