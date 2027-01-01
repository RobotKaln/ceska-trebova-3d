"""The town as it stood on the day of the aerial photo, 23 June 2024: its surface measured from the pictures, a height every half metre
(DMP OK, ČÚZK, CC BY 4.0). The laser survey in town.json is from 2009 to 2013, sees no dark roofs and is too coarse for a garage.
  .venv/bin/python map/surface.py
Writes map/surface.json {house: {...}} for the houses about which the newer surface says something else or more:
  gone: 1     it does not stand there any more, or never did
  new: 1      finished after the photo: neither its height nor its roof is known, and the photo shows what was there before
  roof        [share of flat, share of hips, direction of the ridge in degrees, eaves, ridge(, direction a single slope rises to)]
  h, hm       how high it is over the ground: nearly the highest place, and the middle one
  why         small: too small for the laser; slope: one slope where the laser guessed a ridge; height: another height than the laser says; roof: a roof on posts;
              middle: only the middle height could be measured, not the shape of the roof
Writes also map/crowns.json: how rough the surface is around the top of each tree of trees.json, in centimetres. A crown is rough; what is
smooth is a roof, a lorry or a wagon. town.json and trees.json stay as they are. The rasters are kept in cache/map/."""
import json, math, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from scipy import ndimage
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "../bake")]; from raster import RAW, SIDE, raster  # noqa: E402
PHOTO = "2024-06-23"
# the photo shows their roof, though the surface says there is nothing (dug into a slope, or the plan lies aside) or the register that they came later
SEEN = {"w307255452", "w62188593", "w485787162", "w1436741332", "w763081739", "w304969863", "w408265751", "w786906654", "w219050431", "w604121178", "w279713994",
        "w279713262", "b151799083", "w1594253044", "b151881669", "w1386048917", "w1455139325", "w1562748443"}
YARDS = {"w622649465"}                     # a yard, not a building; the same list as in register.py
town = json.load(open(os.path.join(HERE, "town.json"))); register = json.load(open(os.path.join(HERE, "register.json")))

def within(r, x, y):
    odd = np.zeros(np.shape(x), bool)
    for (ax, ay), (bx, by) in zip(r, np.roll(r, 1, 0)):
        if ay != by: odd ^= ((ay > y) != (by > y)) & (x < (bx - ax) * (y - ay) / (by - ay) + ax)
    return odd
def rim(r, x, y):
    """metres from the outline"""
    d = np.full(np.shape(x), 1e9)
    for a, b in zip(r, np.roll(r, -1, 0)):
        v = b - a; t = np.clip(((x - a[0]) * v[0] + (y - a[1]) * v[1]) / max(v @ v, 1e-9), 0, 1); d = np.minimum(d, np.hypot(x - a[0] - t * v[0], y - a[1] - t * v[1]))
    return d
area = lambda r: abs(float((r[:, 0] * np.roll(r[:, 1], -1) - np.roll(r[:, 0], -1) * r[:, 1]).sum())) / 2

def simplest(r, x, y, z):
    """A small roof: the flat lid, the single slope or the ridge which lies closest to the surface, how close (metres),
    and how many times worse the next kind is. A slope counts only
    where it explains clearly more than a flat lid does."""
    e = np.roll(r, -1, 0) - r; l, a = np.hypot(*e.T), np.arctan2(e[:, 1], e[:, 0]); axis = math.atan2(float((l * np.sin(4 * a)).sum()), float((l * np.cos(4 * a)).sum())) / 4
    u = np.array([math.cos(axis), math.sin(axis)]); box = [r @ u, r @ np.array([-u[1], u[0]])]; mid = [(b.min() + b.max()) / 2 for b in box]; half = [(b.max() - b.min()) / 2 for b in box]
    P = [x * u[0] + y * u[1] - mid[0], -x * u[1] + y * u[0] - mid[1]]; one, tries = np.ones_like(x), []
    for kind, k in (("flat", 0), ("slope", 0), ("slope", 1), ("ridge", 0), ("ridge", 1)):
        B = np.array([one] + ([] if kind == "flat" else [P[k]] if kind == "slope" else [-np.abs(P[1 - k])])).T; w = np.ones(len(z))
        for _ in range(4):
            q = np.linalg.lstsq(B * w[:, None], z * w, rcond=None)[0]; off = np.abs(z - B @ q); w = np.sqrt(1 / np.maximum(1, off / (1.5 * max(1.48 * float(np.median(off)), 0.03))))
        tries.append((float(np.sqrt(np.mean(np.minimum(off, 1) ** 2))), kind, k, [float(v) for v in q]))
    flat, best = tries[0], min(tries); kind, k, q = best[1:]
    rise = 0 if kind == "flat" else 2 * abs(q[1]) * half[k] if kind == "slope" else q[1] * half[1 - k]
    other = min(t[0] for t in tries if t[1] != kind) / max(best[0], 0.02)          # how many times worse the next kind of roof is
    if kind == "flat" or rise < 0.35 or flat[0] < 1.15 * best[0]: return [1.0, 0.0, 0, flat[3][0], flat[3][0]], flat[0], 1
    deg = math.degrees(axis) + 90 * k
    if kind == "slope": return [0.0, 0.0, round(deg + 90) % 180, q[0] - rise / 2, q[0] + rise / 2, round(deg + (0 if q[1] > 0 else 180)) % 360], best[0], other
    return [0.0, 0.0, round(deg) % 180, q[0] - rise, q[0]], best[0], other

def large(Z, inn):
    """the same numbers as roof() in fetch.py takes from the laser"""
    core = ndimage.binary_erosion(inn, iterations=2)
    if core.sum() < 36: return None
    gy, gx = np.gradient(ndimage.gaussian_filter(Z, 1.2), 0.5); gx, gy = gx[core], gy[core]; s = np.hypot(gx, gy); slope = (s > 0.25) & (s < 2.5); lo, hi = float(np.percentile(Z[core], 6)), float(np.percentile(Z[core], 97))
    if slope.sum() < 20: return [1.0, 0.0, 0, lo, hi]
    a, w = 2 * np.arctan2(gy[slope], gx[slope]), np.minimum(s[slope], 1.2); fall = math.atan2(float((np.sin(a) * w).sum()), float((np.cos(a) * w).sum())) / 2; along = np.abs(np.cos(a / 2 - fall)) < 0.6
    return [round(float((s < 0.2).mean()), 2), round(float(w[along].sum() / w.sum()), 2), round(math.degrees(fall + math.pi / 2) % 180), lo, hi]

blocks = {}
trees = json.load(open(os.path.join(HERE, "trees.json"))); groves = {}
for n, t in enumerate(trees): groves.setdefault((t[0] // SIDE, t[1] // SIDE), []).append(n)
DX, DY = np.meshgrid(np.arange(-1.5, 1.51, 0.5), np.arange(-1.5, 1.51, 0.5)); FLAT = np.c_[np.ones(DX.size), DX.ravel(), DY.ravel()]; FLAT = np.eye(DX.size) - FLAT @ np.linalg.pinv(FLAT)   # what a plane does not explain
for h in town["houses"]: c = np.mean(h["pts"], 0); blocks.setdefault((int(c[0] // SIDE), int(c[1] // SIDE)), []).append(h)
def measure(at):
    """one block of the town: what is new about its houses, all that was measured there, and how rough the tops of its trees are"""
    out, every, crowns = {}, {}, {}
    top, land = raster("dmp", 0.5, "dmp05", at), raster("dmr5g", 1.0, "dmr5g", at)
    if at in groves:
        p = np.array([trees[k][:2] for k in groves[at]], float); z = top(p[:, 0, None, None] + DX, p[:, 1, None, None] + DY).reshape(len(p), -1)
        for k, v in zip(groves[at], np.sqrt(((z @ FLAT) ** 2).mean(1))): crowns[k] = min(99, int(round(v * 100)))
    for h in blocks.get(at, []):
        r = np.array(h["pts"], float); x, y = np.meshgrid(np.arange(r[:, 0].min() + 0.25 - 1, r[:, 0].max() + 1, 0.5), np.arange(r[:, 1].min() + 0.25 - 1, r[:, 1].max() + 1, 0.5)); inn = within(r, x, y)
        if inn.sum() < 8: continue
        for q in blocks[at]:                                                    # a smaller building inside the plan of this one, as a tower of a hall, is measured on its own
            if q is h: continue
            p = np.array(q["pts"], float)
            if (p.min(0) < r.max(0)).all() and (p.max(0) > r.min(0)).all() and area(p) < 0.5 * area(r): m = inn & within(p, x, y); inn = inn & ~m if 0.05 * inn.sum() < m.sum() < 0.5 * inn.sum() else inn
        Z = top(x, y); up = (Z - land(x, y))[inn]; mid, high = float(np.median(up)), float(np.percentile(up, 95)); size, kind = area(r), h["tags"]["building"]
        core = inn & (rim(r, x, y) > 0.5) if inn.sum() > 40 else inn; rough = float(np.median(np.abs(Z - ndimage.uniform_filter(Z, 5))[core])) if core.any() else 9   # a roof is made of planes, a crown is not
        done = max((register.get(h["id"]) or [0, "", 0])[1], h["tags"].get("start_date", "")); o = every[h["id"]] = {"mid": mid, "high": high, "rough": rough, "size": size}
        if kind in ("ruins", "no") or h["id"] in YARDS: out[h["id"]] = {"gone": 1}; continue
        if kind == "roof":                                                      # a roof on posts: where it lies, as a lid, a slope or a ridge
            if mid < 1.5: out[h["id"]] = {"gone": 1}; continue
            core = inn & (rim(r, x, y) > 0.5) if inn.sum() > 40 else inn; new, off, _ = simplest(r, x[core], y[core], Z[core])
            if rough < 0.2 and off < 0.5: out[h["id"]] = {"roof": [round(v, 2) for v in new], "h": round(high, 2), "hm": round(mid, 2), "why": "roof"}
            continue
        if mid < 0.9 and h["id"] not in SEEN: out[h["id"]] = {"new": 1} if done > PHOTO else {"gone": 1}; continue
        if done > PHOTO and rough > 0.2 and h["id"] not in SEEN: out[h["id"]] = {"new": 1}; continue
        if mid < 0.9: continue
        if h["hm"] is None and 1.5 <= mid <= 9 and rough < 0.35: out[h["id"]] = {"h": round(mid, 2), "hm": round(mid, 2), "why": "middle"}      # unless the roof itself can be measured below
        small, old, one = size < 60 and len(r) <= 8 and core.sum() >= 12, h["roof"], None
        if small or (len(r) <= 8 and core.sum() >= 12 and size < 2000): one = simplest(r, x[core], y[core], Z[core])
        new, off = one[:2] if small or (one and len(one[0]) > 5 and one[1] < 0.2 and one[2] > 2) else (large(Z, inn), 0); o["off"] = off
        if not new or rough > 0.2 or off > 0.25: continue                       # a tree stands over it
        if size < 48 and high > 6 and abs(mid - (h["hm"] or 0)) > 1: continue    # so high and so small: a tree again, unless the laser saw the same
        new[3:5] = [round(v, 2) for v in new[3:5]]; change = mid - (h["hm"] if h["hm"] is not None else -99)
        why = "small" if not old else "height" if abs(change) > 1 else "slope" if off < (0.15 if small else 0.2) and (len(new) > 5 or (small and new[0] > 0.5)) and old[0] <= 0.5 and old[4] - old[3] >= 0.6 else None
        if why: out[h["id"]] = {"roof": new, "h": round(high, 2), "hm": round(mid, 2), "why": why}
    return out, every, crowns
if __name__ == "__main__":
    out, every, crowns = {}, {}, [99] * len(trees)
    with ProcessPoolExecutor(3) as pool:
        for a, b, c in pool.map(measure, sorted({*blocks, *groves})):
            out.update(a); every.update(b)
            for k, v in c.items(): crowns[k] = v
    json.dump(every, open(os.path.join(RAW, "every.json"), "w")); json.dump(crowns, open(os.path.join(HERE, "crowns.json"), "w"), separators=(",", ":")); json.dump(out, open(os.path.join(HERE, "surface.json"), "w"), separators=(",", ":"))
    count = lambda k: sum(k in v for v in out.values()); print(f"{len(town['houses'])} houses: {count('gone')} do not stand, {count('new')} newer than the photo, {count('roof')} roofs measured anew:", {w: sum(v.get("why") == w for v in out.values()) for w in ("small", "slope", "height", "roof")}, sum(v.get("why") == "middle" for v in out.values()), "only their height")
