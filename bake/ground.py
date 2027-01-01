"""The photo of the ground without the houses: a house is drawn where it leans to, and what it covers there must go.

    .venv/bin/python bake/ground.py

Everything a house covers on the photo is filled from the ground around it. Writes cache/ground/<i>_<j>.webp, the same
squares as cache/photo; a square where nothing changed since the last time is left as it is. Under the deck of a bridge, where the photo shows
only the bridge, lies what it shows on both sides of the deck, darker for the shade. Changed against the photo of ČÚZK: the houses taken out and filled in.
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
    for c in json.load(open(f"{ROOT}/map/chimneys.json")):        # a chimney with its aerials, from its foot to the top the photo shows
        a, b = np.array(c["at"]), np.array(c["tip"]); d = (b - a) / np.hypot(*(b - a)); s = np.array([-d[1], d[0]]); w = c["wide"][0] / 2 + (1.2 if c["h"] < 40 else 2.4); out.append([a - d * w - s * w, a - d * w + s * w, b + d * w + s * w, b + d * w - s * w])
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
def seen(P):
    """the photo at the places P (…, 2)"""
    q = P.reshape(-1, 2); out = np.zeros((len(q), 3), np.float32); ij = np.floor(q / TILE).astype(int)
    for i, j in np.unique(ij, axis=0):
        f = f"{ROOT}/cache/photo/{i}_{j}.webp"; m = (ij == (i, j)).all(1)
        if os.path.exists(f): a = np.asarray(Image.open(f).convert("RGB")); out[m] = a[np.clip((((j + 1) * TILE - q[m, 1]) * K).astype(int), 0, TILE * K - 1), np.clip(((q[m, 0] - i * TILE) * K).astype(int), 0, TILE * K - 1)]
    return out.reshape(*P.shape[:-1], 3)
def passage(a, deck, x0, y1):
    """lay the ground under a deck into the picture `a`, whose corner is at x0, y1"""
    L, R = deck[0], deck[1]; k = np.linspace(0, 1, len(L)); t = np.linspace(0, 1, int(np.hypot(*(L[-1] - L[0])) * 2 * K)); l, r = (np.c_[np.interp(t, k, e[:, 0]), np.interp(t, k, e[:, 1])] for e in (L, R)); w = np.hypot(*(l - r).T)[:, None]; v = (l - r) / w
    o = np.linspace(0.8, 2.2, 8)[:, None, None]; cl, cr = seen(l + v * o).mean(0), seen(r - v * o).mean(0); u = np.linspace(0, 1, int(w.max() * 2 * K)); P = r[:, None] + (l - r)[:, None] * u[None, :, None]; c = (cr[:, None] + (cl - cr)[:, None] * u[None, :, None]) * 0.72
    x, y = ((P[..., 0] - x0) * K).astype(int), ((y1 - P[..., 1]) * K).astype(int); m = (x >= 0) & (y >= 0) & (x < a.shape[1]) & (y < a.shape[0]); a[y[m], x[m]] = c[m]
def near(i, j):
    """the sweeps which touch a square with its surroundings"""
    x0, y0, x1, y1 = i * TILE - EDGE, j * TILE - EDGE, (i + 1) * TILE + EDGE, (j + 1) * TILE + EDGE; return np.nonzero((BOX[:, 2] > x0) & (BOX[:, 0] < x1) & (BOX[:, 3] > y0) & (BOX[:, 1] < y1))[0]
def under(i, j):
    """the decks of the bridges over a square with its surroundings"""
    return [d for d in DECKS for p in [np.concatenate(d)] if (p.max(0) > (i * TILE - EDGE, j * TILE - EDGE)).all() and (p.min(0) < ((i + 1) * TILE + EDGE, (j + 1) * TILE + EDGE)).all()]
def key(ij): return hashlib.md5(b"".join(np.round(SWEEPS[a], 2).tobytes() for a in near(*ij)) + b"".join(np.round(q, 2).tobytes() for d in under(*ij) for q in d)).hexdigest()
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
    a = np.array(a)
    for d in under(i, j): passage(a, d, x0, y1)
    e = EDGE * K; Image.fromarray(a[e:-e, e:-e].clip(0, 255).astype(np.uint8)).save(f"{OUT}/{i}_{j}.webp", quality=80, method=4)

DECKS = [[np.array(b[k], float)[:, :2] for k in ("left", "right")] for b in json.load(open(f"{ROOT}/map/bridges.json"))]
SWEEPS = [np.array(p) for p in sweeps()]; BOX = np.array([[*p.min(0), *p.max(0)] for p in SWEEPS])
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    # SHARE=0/4 … 3/4 does a quarter of the work
    k, n = map(int, os.environ.get("SHARE", "0/1").split("/")); work = tiles()[k::n]
    memo = f"{OUT}/keys_{k}_{n}.json"; old = json.load(open(memo)) if os.path.exists(memo) else {}; now = {f"{i}_{j}": key((i, j)) for i, j in work}; todo = [(i, j) for i, j in work if old.get(f"{i}_{j}") != now[f"{i}_{j}"] or not os.path.exists(f"{OUT}/{i}_{j}.webp")]
    with ProcessPoolExecutor(3) as ex: list(ex.map(one, todo, chunksize=4))
    json.dump(now, open(memo, "w")); print(len(todo), "of", len(work), "squares")
