"""How the photo leans: on an aerial photo a roof lies aside of its house, the more the higher it is.

    .venv/bin/python bake/lean.py

A point `h` metres above the ground is drawn at p + k·h. The photo is put together from several pictures, and on each of
them everything leans away from the place the plane was above: k = (p - place) / height of the flight. The outlines of
the roofs tell where these places were. Writes cache/lean.json: the height, the places and the picture of each house.
"""
import json, os
import numpy as np
from PIL import Image
from scipy import ndimage
from frame import X0, X1, Y0, Y1, TILE, tiles

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PX, APART = 0.25, 420
K = np.round(np.arange(-0.44, 0.441, 0.02), 2); KX, KY = (a.ravel() for a in np.meshgrid(K, K))

def mosaic(mode="L", px=PX):
    """the whole photo with `px` metres a pixel, its first row in the north"""
    s = round(TILE / px); im = Image.new(mode, ((X1 - X0) // TILE * s, (Y1 - Y0) // TILE * s))
    for i, j in tiles(): im.paste(Image.open(f"{ROOT}/cache/photo/{i}_{j}.webp").convert(mode).resize((s, s), Image.BOX), ((i - X0 // TILE) * s, (Y1 // TILE - 1 - j) * s))
    return np.asarray(im)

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
    G = mosaic().astype(np.float32)
    G = ndimage.gaussian_filter(np.sqrt(G), 1.0); gy, gx = np.gradient(G); gy = -gy; del G
    cap = 0.5; gx, gy = np.clip(gx, -cap, cap), np.clip(gy, -cap, cap)
    H, W = gx.shape
    houses = json.load(open(f"{ROOT}/map/town.json"))["houses"]; who, where, high, maps = [], [], [], []
    for h in houses:
        ring = h["pts"]; c = np.mean(ring, 0)
        if not (X0 + 30 < c[0] < X1 - 30 and Y0 + 30 < c[1] < Y1 - 30): continue
        eave = (h["roof"][3] if h["roof"] else h["base"] + (h["hm"] or 3)) - (h["base"] + h["top"]) / 2
        p, n = outline(ring)
        if len(p) < 12 or eave < 2: continue
        if len(p) > 160: s = np.linspace(0, len(p) - 1, 160).astype(int); p, n = p[s], n[s]
        q = p + n * 0.3
        ix = ((q[:, 0, None] + KX * eave - X0) / PX).astype(int).clip(0, W - 1); iy = ((Y1 - q[:, 1, None] - KY * eave) / PX).astype(int).clip(0, H - 1)
        score = np.abs(gx[iy, ix] * n[:, :1] + gy[iy, ix] * n[:, 1:]).mean(0)
        who.append(h["id"]); where.append(c); high.append(eave); maps.append((score - score.mean()) / (score.std() + 1e-6))
    where, high, maps = np.array(where), np.array(high), np.array(maps, np.float32)
    weight = np.clip(high - 2, 0.3, 8)
    planes(who, where, high, maps, weight)

def planes(who, where, high, maps, weight):
    """Where the plane was: a picture taken from above the place n at the height F leans by k = (p - n) / F. Looks for the few
    places which together explain the most roofs, then says for each house which picture it is on."""
    n = len(K); rows = np.arange(len(who))
    def score(c, f):
        k = (where - c) / f; u, v = (k[:, 0] - K[0]) / 0.02, (k[:, 1] - K[0]) / 0.02
        i, j = np.floor(u).astype(int), np.floor(v).astype(int); ok = (i >= 0) & (j >= 0) & (i < n - 1) & (j < n - 1); i, j = np.where(ok, i, 0), np.where(ok, j, 0); u, v = u - i, v - j
        g = lambda a, b: maps[rows, b * n + a]
        return np.where(ok, (g(i, j) * (1 - u) + g(i + 1, j) * u) * (1 - v) + (g(i, j + 1) * (1 - u) + g(i + 1, j + 1) * u) * v, -2) * weight
    gx, gy = (a.ravel() for a in np.meshgrid(np.arange(-1500, 1501, 50), np.arange(-1500, 1501, 50)))
    best = None
    for f in (2000, 2300, 2600, 2900):
        S = np.stack([score(np.array(c), f) for c in zip(gx, gy)]); have = np.full(len(who), -1.0) * weight; chosen = []
        while len(chosen) < 14:
            gain = np.maximum(S, have).sum(1) - have.sum()
            for c in chosen: gain[np.hypot(gx - c[0], gy - c[1]) < APART] = 0      # the plane takes its pictures some 600 m apart
            b = int(gain.argmax())
            if gain[b] < 0.02 * weight.sum(): break
            chosen.append(np.array([gx[b], gy[b]], float)); have = np.maximum(have, S[b])
        if best is None or have.sum() > best[0]: best = have.sum(), f, chosen
    _, f, nadirs = best
    near = np.exp(-(np.hypot(where[:, None, 0] - where[None, :, 0], where[:, None, 1] - where[None, :, 1]) / 45) ** 2); near /= near.sum(1, keepdims=True)
    for turn in range(12):
        # each house goes to the picture which suits it and its neighbours, then each place moves to suit its houses
        S = np.stack([score(c, f) for c in nadirs]); mine = (S @ near.T).argmax(0)
        if turn > 2: nadirs = [c for m, c in enumerate(nadirs) if (mine == m).sum() > 0.05 * len(who)]      # fewer is a mistake, not a picture
        S = np.stack([score(c, f) for c in nadirs]); mine = (S @ near.T).argmax(0)
        step = 24 / (1 + turn)
        for m in range(len(nadirs)):
            tries = [nadirs[m] + np.array([a, b]) * step for a in range(-2, 3) for b in range(-2, 3)]; nadirs[m] = max(tries, key=lambda c: score(c, f)[mine == m].sum())
        f = max([f + d * step * 2 for d in range(-3, 4)], key=lambda q: sum(score(c, q)[mine == m].sum() for m, c in enumerate(nadirs)))
    S = np.stack([score(c, f) for c in nadirs]); mine = (S @ near.T).argmax(0)
    json.dump({"height": round(f), "places": [[round(v, 1) for v in c] for c in nadirs], "houses": {w: int(m) for w, m in zip(who, mine)}}, open(f"{ROOT}/cache/lean.json", "w"))
    k = (where - np.array(nadirs)[mine]) / f; fit = S[mine, rows] / weight
    print(f"{len(who)} houses on {len(nadirs)} pictures from {f:.0f} m, lean {np.percentile(np.hypot(*k.T), [5, 50, 95]).round(2)}, fit {np.percentile(fit, [5, 25, 50, 95]).round(2)}")
    for m, c in enumerate(nadirs): print("  ", c.round(), (mine == m).sum())

if __name__ == "__main__": main()
