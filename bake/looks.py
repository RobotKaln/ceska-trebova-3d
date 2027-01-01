"""What colour each house has: its roof from above, its walls from where the photo leans and shows them.

    .venv/bin/python bake/looks.py

Needs cache/photo (photo.py) and map/lean.json (lean.py). Writes map/looks.json: {house: {roof, wall, sure}}, colours as
#rrggbb by daylight; `wall` is missing where no wall of the house can be seen, `sure` (0…1) says how much of it was;
`leaves` marks a small building which the photo shows under the crown of a tree (its measured height is the tree).
Houses which map/looks.json knows stay as they are. What the sun and the shade of these photos do to a wall is measured once
and kept in map/lean.json as `gain`.
"""
import json, os
from functools import lru_cache
import numpy as np
from PIL import Image
from frame import SQUARES, TILE, houses as town_houses
from lean import outline

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUN = np.array([0.985, -0.17])                                  # the morning sun of the photo: where it stands, from the shadows

@lru_cache(48)
def tile(i, j): return np.asarray(Image.open(f"{ROOT}/cache/photo/{i}_{j}.webp").convert("RGB"))
def rgb(p):
    """colours (linear) of the photo at points of the town; nan outside"""
    out = np.full((len(p), 3), np.nan); ij = np.floor(p / TILE).astype(int)
    for i, j in np.unique(ij, axis=0):
        if (i, j) not in SQUARES: continue
        m = (ij[:, 0] == i) & (ij[:, 1] == j); q = ((p[m] - np.array([i, j]) * TILE) * 8).astype(int).clip(0, 1023)
        out[m] = (tile(i, j)[1023 - q[:, 1], q[:, 0]] / 255.0) ** 2.2
    return out
light = lambda c: c @ [0.2126, 0.7152, 0.0722]
code = lambda c: "#" + "".join(f"{round(255 * float(np.clip(v, 0, 1)) ** (1 / 2.2)):02x}" for v in c)

def within(ring, q):
    inn = np.zeros(len(q), bool)
    for (ax, ay), (bx, by) in zip(ring, np.roll(ring, 1, 0)):
        if ay != by: inn ^= ((ay > q[:, 1]) != (by > q[:, 1])) & (q[:, 0] < (bx - ax) * (q[:, 1] - ay) / (by - ay) + ax)
    return inn

def main():
    path = f"{ROOT}/map/looks.json"; old = json.load(open(path)) if os.path.exists(path) else {}; houses = [h for h in town_houses() if "new" not in h]; L = json.load(open(f"{ROOT}/map/lean.json"))
    F, places = L["height"], np.array(L["places"]); mid = np.array([np.mean(h["pts"], 0) for h in houses])
    known = [i for i, h in enumerate(houses) if h["id"] in L["houses"]]
    pic = [L["houses"].get(h["id"]) if h["id"] in L["houses"] else L["houses"][houses[known[int(np.hypot(*(mid[known] - mid[i]).T).argmin())]]["id"]] for i, h in enumerate(houses)]
    lean = (mid - places[pic]) / F
    boxes = [(np.min(h["pts"], 0) - 2, np.max(h["pts"], 0) + 2) for h in houses]; lo, hi = np.array([b[0] for b in boxes]), np.array([b[1] for b in boxes])
    roofs, walls, leaves = {}, [], set()
    for a in sorted(range(len(houses)), key=lambda a: tuple(mid[a] // TILE)):
        h = houses[a]
        if h["id"] in old: continue
        R = np.array(h["pts"], float); g = (h["base"] + h["top"]) / 2; k = lean[a]
        eave, ridge = (h["roof"][3] - g, h["roof"][4] - g) if h["roof"] else (max(2.2, (h["hm"] or 3) * 0.9), h["h"] or 3)
        s = np.stack(np.meshgrid(np.arange(R[:, 0].min(), R[:, 0].max(), 0.4), np.arange(R[:, 1].min(), R[:, 1].max(), 0.4)), -1).reshape(-1, 2); s = s[within(R, s)]
        if len(s):
            if len(s) * 0.16 < 60:
                c = rgb(s) ** (1 / 2.2); c = c[np.isfinite(c[:, 0])]
                if len(c) and (c[:, 1] > c[:, 0] * 1.06).mean() > 0.63: leaves.add(h["id"])
            c = rgb(s + k * (eave + ridge) / 2); c = c[np.isfinite(c[:, 0])]
            if len(c): l = light(c); roofs[h["id"]] = np.median(c[l >= np.percentile(l, 35)], 0)        # without the side in the shade
        # a wall is seen where the roof leans away from it
        p, n = outline(h["pts"], 0.3); seen = -(n @ k) * eave
        ok = seen > 1.2
        if not ok.any() or eave < 3.2: continue
        p, n, seen = p[ok], n[ok], seen[ok]
        # another house or its own wing in front of the wall hides it
        q = p + n * 0.8; close = np.nonzero((lo[:, 0] < q[:, 0].max()) & (hi[:, 0] > q[:, 0].min()) & (lo[:, 1] < q[:, 1].max()) & (hi[:, 1] > q[:, 1].min()))[0]
        free = np.ones(len(p), bool)
        for b in close: free &= ~within(np.array(houses[b]["pts"]), q) & ~within(np.array(houses[b]["pts"]), p + n * 2.5)
        if free.sum() < 4: continue
        p, n, seen = p[free], n[free], seen[free]; face = n @ SUN
        for sunny in (True, False):
            m = face > 0.25 if sunny else face <= 0.25
            if m.sum() < 4: continue
            z = np.linspace(0.25, 0.7, 7) * eave; c = rgb((p[m][:, None] + k * z[None, :, None]).reshape(-1, 2)); c = c[np.isfinite(c[:, 0])]
            if len(c) < 8: continue                                     # beyond the edge of the photo
            l = light(c); part = c[(l > np.percentile(l, 45)) & (l < np.percentile(l, 92))]                # plaster is brighter than windows
            if len(part) < 8: continue
            v = np.median(part, 0); spread = light(part).std() / max(light(v), 1e-3); green = v[1] > v[0] * 1.12 and v[1] > v[2] * 1.15 and light(v) < 0.3
            area = m.sum() * 0.3 * seen[m].mean()
            walls.append((h["id"], sunny, float(face[m].mean()), area, spread, green, v))
    # what the sun does to a wall: walls of the whole town are the same in the light and in the shade
    if "gain" not in L:
        good = [w for w in walls if not w[5] and w[4] < 0.45 and w[3] > 6]; A = np.array([w[6] for w in good]); sun = np.array([w[1] for w in good])
        full = np.percentile(A[sun], 60, 0); L["gain"] = {"sun": [0.62 / float(light(full))] * 3, "shade": list(map(float, 0.62 * full / light(full) / np.percentile(A[~sun], 60, 0)))}
        json.dump(L, open(f"{ROOT}/map/lean.json", "w")); print("walls in the sun", sun.sum(), "in the shade", (~sun).sum(), L["gain"])
    gain = {True: np.array(L["gain"]["sun"]), False: np.array(L["gain"]["shade"])}
    found = {}
    for id_, sunny, face, area, spread, green, v in walls:
        # the same colour as the roof: it is the roof
        if id_ in roofs and np.abs(np.log(v / np.maximum(roofs[id_], 1e-3)) - np.log(light(v) / light(roofs[id_]))).max() < 0.07 and light(v) > 0.5 * light(roofs[id_]): continue
        if green or spread > 0.5 or light(v) < (0.16 if sunny else 0.05): continue
        w = area * np.exp(-(spread / 0.35) ** 2) * (1 if sunny else 0.5); found.setdefault(id_, []).append((w, np.clip(v * gain[sunny], 0.02, 0.92)))
    out = dict(old)
    for h in houses:
        if h["id"] in old: continue
        o = {}
        if h["id"] in roofs: o["roof"] = code(roofs[h["id"]])
        f = [x for x in found.get(h["id"], []) if x[1][2] < x[1][0] * 1.06 and light(x[1]) > 0.2]      # blue and dark: the street in the shade, not a wall
        if f:
            w = np.array([x[0] for x in f]); sure = float(np.clip(w.sum() / 25, 0, 1))
            if w.sum() > 5: o["wall"], o["sure"] = code((np.array([x[1] for x in f]) * w[:, None]).sum(0) / w.sum()), round(sure, 2)
        if h["id"] in leaves: o["leaves"] = 1
        out[h["id"]] = o
    json.dump(out, open(path, "w"), separators=(",", ":"))
    print(len(out), "houses,", len(out) - len(old), "new,", sum("wall" in o for o in out.values()), "with the colour of their walls")

if __name__ == "__main__": main()
