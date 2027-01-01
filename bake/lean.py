"""How the photo leans: on an aerial photo a roof lies aside of its house, the more the higher it is.

    .venv/bin/python bake/lean.py

A point `h` metres above the ground is drawn at p + k·h. The photo is put together from several pictures, and on each of
them everything leans away from the place the plane was above: k = (p - place) / height of the flight. The outlines of
the roofs tell where these places were. Writes map/lean.json: the height, the places and the picture of each house.

What map/lean.json knows already stays: houses it does not know get one of its places or a new one. Without the file all is
measured from the start, which is what a new set of photos needs (delete also cache/photo and cache/photo-raw then).
"""
import json, os
from functools import lru_cache
import numpy as np
from PIL import Image
from scipy import ndimage
from frame import SQUARES, TILE, houses

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PX, APART = 0.25, 420
K = np.round(np.arange(-0.44, 0.441, 0.02), 2); KX, KY = (a.ravel() for a in np.meshgrid(K, K))

@lru_cache(40)
def grey(i, j):
    f = f"{ROOT}/cache/photo/{i}_{j}.webp"; n = round(TILE / PX)
    return np.asarray(Image.open(f).convert("L").resize((n, n), Image.BOX), np.float32) if os.path.exists(f) else np.zeros((n, n), np.float32)
def slopes(lo, hi):
    """how the brightness of the photo changes eastwards and northwards in a box of the town, and where the box begins: [west, north]"""
    i0, j0 = (np.floor((lo - 4) / PX)).astype(int); i1, j1 = (np.ceil((hi + 4) / PX)).astype(int); n = round(TILE / PX); G = np.zeros((j1 - j0, i1 - i0), np.float32)
    for i in range(i0 // n, (i1 - 1) // n + 1):
        for j in range(j0 // n, (j1 - 1) // n + 1):
            a, b, c, d = max(i0, i * n), min(i1, (i + 1) * n), max(j0, j * n), min(j1, (j + 1) * n); G[j1 - d:j1 - c, a - i0:b - i0] = grey(i, j)[(j + 1) * n - d:(j + 1) * n - c, a - i * n:b - i * n]
    gy, gx = np.gradient(ndimage.gaussian_filter(np.sqrt(G), 1.0)); return np.clip(gx, -0.5, 0.5), np.clip(-gy, -0.5, 0.5), i0 * PX, j1 * PX

def outline(ring, step=0.5):
    """points along the outline with their normals, and the metres each of them stands for"""
    P = np.array(ring, float); Q = np.roll(P, -1, 0); d = Q - P; l = np.hypot(*d.T); ok = l > 1.2
    if ((P[:, 0] * Q[:, 1] - Q[:, 0] * P[:, 1]).sum()) < 0: n = np.c_[-d[:, 1], d[:, 0]] / np.maximum(l, 1e-6)[:, None]
    else: n = np.c_[d[:, 1], -d[:, 0]] / np.maximum(l, 1e-6)[:, None]
    pts, nor = [], []
    for p, v, L, m in zip(P[ok], d[ok], l[ok], n[ok]):
        t = (np.arange(int(L / step)) + 0.5) * step / L
        pts.append(p + v * t[:, None]); nor.append(np.repeat(m[None], len(t), 0))
    return (np.concatenate(pts), np.concatenate(nor)) if pts else (np.zeros((0, 2)), np.zeros((0, 2)))

def main():
    path = f"{ROOT}/map/lean.json"; L = json.load(open(path)) if os.path.exists(path) else {"height": None, "places": [], "houses": {}}
    who, where, high, maps = [], [], [], []; town = houses(); known = np.array([np.mean(h["pts"], 0) for h in town if h["id"] in L["houses"]])
    for h in sorted(town, key=lambda h: tuple(np.floor(np.mean(h["pts"], 0) / TILE))):
        ring = h["pts"]; c = np.mean(ring, 0)
        if h["id"] in L["houses"] or tuple((c // TILE).astype(int)) not in SQUARES or "new" in h: continue
        if len(known) and np.hypot(*(known - c).T).min() < 60: continue          # among known houses: it is on the picture of the nearest one
        eave = (h["roof"][3] if h["roof"] else h["base"] + (h["hm"] or 3)) - (h["base"] + h["top"]) / 2
        p, n = outline(ring)
        if len(p) < 12 or eave < 2: continue
        if len(p) > 160: s = np.linspace(0, len(p) - 1, 160).astype(int); p, n = p[s], n[s]
        q = p + n * 0.3; reach = 0.44 * eave; gx, gy, west, north = slopes(q.min(0) - reach, q.max(0) + reach); H, W = gx.shape
        ix = ((q[:, 0, None] + KX * eave - west) / PX).astype(int).clip(0, W - 1); iy = ((north - q[:, 1, None] - KY * eave) / PX).astype(int).clip(0, H - 1)
        score = np.abs(gx[iy, ix] * n[:, :1] + gy[iy, ix] * n[:, 1:]).mean(0)
        who.append(h["id"]); where.append(c); high.append(eave); maps.append((score - score.mean()) / (score.std() + 1e-6))
    if not who: print("no new house"); return
    planes(L, who, np.array(where), np.array(maps, np.float32), np.clip(np.array(high) - 2, 0.3, 8)); json.dump(L, open(path, "w"))

def planes(L, who, where, maps, weight):
    """Where the plane was: a picture taken from above the place n at the height F leans by k = (p - n) / F. Looks for the few
    places which together explain the most roofs, then says for each house which picture it is on."""
    n = len(K); rows = np.arange(len(who)); old = [np.array(c, float) for c in L["places"]]
    def score(c, f):
        k = (where - c) / f; u, v = (k[:, 0] - K[0]) / 0.02, (k[:, 1] - K[0]) / 0.02
        i, j = np.floor(u).astype(int), np.floor(v).astype(int); ok = (i >= 0) & (j >= 0) & (i < n - 1) & (j < n - 1); i, j = np.where(ok, i, 0), np.where(ok, j, 0); u, v = u - i, v - j
        g = lambda a, b: maps[rows, b * n + a]
        return (np.where(ok, (g(i, j) * (1 - u) + g(i + 1, j) * u) * (1 - v) + (g(i, j + 1) * (1 - u) + g(i + 1, j + 1) * u) * v, -2) * weight).astype(np.float32)
    lo, hi = where.min(0) - 700, where.max(0) + 700; gx, gy = (a.ravel() for a in np.meshgrid(np.arange(lo[0], hi[0], 75), np.arange(lo[1], hi[1], 75)))
    best = None
    for f in [L["height"]] if L["height"] else (2000, 2300, 2600, 2900):
        S = np.stack([score(np.array(c), f) for c in zip(gx, gy)]); have = np.full(len(who), -1.0) * weight; chosen = list(old)
        for c in old: have = np.maximum(have, score(c, f))
        while len(chosen) < 40:
            gain = np.maximum(S, have).sum(1) - have.sum()
            for c in chosen: gain[np.hypot(gx - c[0], gy - c[1]) < APART] = 0      # the plane takes its pictures some 600 m apart
            b = int(gain.argmax())
            if gain[b] < 0.01 * weight.sum(): break
            chosen.append(np.array([gx[b], gy[b]], float)); have = np.maximum(have, S[b])
        if best is None or have.sum() > best[0]: best = have.sum(), f, chosen
    _, f, nadirs = best; del S
    near = np.exp(-(np.hypot(where[:, None, 0] - where[None, :, 0], where[:, None, 1] - where[None, :, 1]).astype(np.float32) / 45) ** 2); near /= near.sum(1, keepdims=True)
    for turn in range(12):
        # each house goes to the picture which suits it and its neighbours, then each new place moves to suit its houses
        S = np.stack([score(c, f) for c in nadirs]); mine = (S @ near.T).argmax(0)
        if turn > 2: nadirs = [c for m, c in enumerate(nadirs) if m < len(old) or (mine == m).sum() > 25]      # fewer is a mistake, not a picture
        S = np.stack([score(c, f) for c in nadirs]); mine = (S @ near.T).argmax(0)
        step = 24 / (1 + turn)
        for m in range(len(old), len(nadirs)):
            tries = [nadirs[m] + np.array([a, b]) * step for a in range(-2, 3) for b in range(-2, 3)]; nadirs[m] = max(tries, key=lambda c: score(c, f)[mine == m].sum())
        if not L["height"]: f = max([f + d * step * 2 for d in range(-3, 4)], key=lambda q: sum(score(c, q)[mine == m].sum() for m, c in enumerate(nadirs)))
    S = np.stack([score(c, f) for c in nadirs]); mine = (S @ near.T).argmax(0)
    L["height"] = round(f); L["places"] = [[round(float(v), 1) for v in c] for c in nadirs]; L["houses"].update({w: int(m) for w, m in zip(who, mine)})
    k = (where - np.array(nadirs)[mine]) / f; fit = S[mine, rows] / weight
    print(f"{len(who)} houses on {len(nadirs)} pictures from {f:.0f} m, lean {np.percentile(np.hypot(*k.T), [5, 50, 95]).round(2)}, fit {np.percentile(fit, [5, 25, 50, 95]).round(2)}")
    for m, c in enumerate(nadirs): print("  ", "known" if m < len(old) else "new", np.round(c), (mine == m).sum(), "fit", np.median(fit[mine == m]).round(2) if (mine == m).any() else "")

if __name__ == "__main__": main()
