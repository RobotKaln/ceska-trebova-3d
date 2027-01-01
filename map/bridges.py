"""The bridges: how high their decks lie over what is under them, where they begin and end and how wide they are, measured in the surface of
June 2024 (DMP OK) against the bare ground (DMR 5G, both ČÚZK, CC BY 4.0). Which way they lead says OpenStreetMap and, where it has none,
ZABAGED (ČÚZK, CC BY 4.0).
  .venv/bin/python map/bridges.py
Writes map/bridges.json [{id, for: road | rail | foot, left, right: [[x, y, height] …], the two edges of the deck,
open: [from, to], between which shares of its length one can pass under it; the rest lies on the banks,
guess: 1 where trees or the narrowness of the bridge hide the deck: then it leads straight from bank to bank}]. Bridges side by side at one
height are one deck. A bridge under which the ground is not lower is left out: it is a pipe, not a bridge.
Nobody measured the ground under a wide deck: the survey fills the passage with earth there. So map/ground.i16 is mended: under a deck the
ground leads straight from what was measured on one side of it to what was measured on the other."""
import json, math, os, subprocess, sys, urllib.parse
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = os.path.join(HERE, "../cache/map"); sys.path[:0] = [HERE, os.path.join(HERE, "../bake")]
from raster import SIDE, raster  # noqa: E402
from frame import E, N, O, SQUARES, TILE, X0, X1, Y0, Y1  # noqa: E402
STEP, AWAY, REACH = 0.5, 18.0, {"foot": 12.0, "road": 14.0, "rail": 26.0}
WIDE = {"w62206245": 4.0, "w465023091": 4.0}         # as wide as on the photo, where trees or a railing spoil the measuring
BANKS = {"w465023091"}                                # trees over its eastern end draw the deck up: the ground of both banks says where it leads
# the footbridge over the station, built in 2026: about 120 m of steel on concrete pillars (archiweb.cz, April 2026), but neither the surface
# of June 2024 nor the photo knows it, and how high and wide it is has not been found
UNKNOWN = {"w1422445731"}
town = json.load(open(os.path.join(HERE, "town.json"))); blocks = {}

def heights(P):
    """surface and ground at the places P (…, 2), all of one block"""
    m = P.reshape(-1, 2).mean(0); k = (int(m[0] // SIDE), int(m[1] // SIDE))
    if k not in blocks: blocks[k] = raster("dmp", 0.5, "dmp05", k), raster("dmr5g", 1.0, "dmr5g", k)
    return [f(P[..., 0], P[..., 1]) for f in blocks[k]]

def national():
    """lines of the bridges (73) and footbridges (67) of ZABAGED in the frame of the town"""
    c = np.array([O + x * E + y * N for x in (X0, X1) for y in (Y0, Y1)]); lo, hi = c.min(0), c.max(0); out = []
    for layer, use in ((73, "road"), (67, "foot")):
        p = os.path.join(RAW, f"zabaged{layer}.json")
        if not os.path.exists(p):
            q = urllib.parse.urlencode({"where": "1=1", "geometry": f"{lo[0]},{lo[1]},{hi[0]},{hi[1]}", "geometryType": "esriGeometryEnvelope", "inSR": 5514, "outSR": 5514, "outFields": "fid_zbg,kod_zelez", "returnGeometry": "true", "f": "json"} if layer == 73 else
                                       {"where": "1=1", "geometry": f"{lo[0]},{lo[1]},{hi[0]},{hi[1]}", "geometryType": "esriGeometryEnvelope", "inSR": 5514, "outSR": 5514, "outFields": "fid_zbg", "returnGeometry": "true", "f": "json"})
            r = subprocess.run(["curl", "-s", "-f", "-m", "60", "--retry", "3", "--retry-delay", "4", f"https://ags.cuzk.gov.cz/arcgis/rest/services/ZABAGED_POLOHOPIS/MapServer/{layer}/query?{q}"], check=True, capture_output=True, text=True).stdout
            assert "features" in json.loads(r), r[:200]
            open(p, "w").write(r)
        for f in json.load(open(p))["features"]:
            for path in f["geometry"]["paths"]:
                d = np.array(path, float)[:, :2] - O; out.append((f"z{f['attributes']['fid_zbg']}", "rail" if f["attributes"].get("kod_zelez") else use, np.c_[d @ E, d @ N]))
    return out

def along(p, s):
    """places at the distances s on a line which goes straight on at both ends, and its direction there"""
    v = np.diff(p, axis=0); l = np.hypot(*v.T); d = np.r_[0, np.cumsum(l)]; i = np.clip(np.searchsorted(d, s, "right") - 1, 0, len(l) - 1); u = v[i] / l[i, None]
    return p[i] + u * (s - d[i])[:, None], u

def measure(name, use, p):
    p = p[np.r_[True, np.hypot(*np.diff(p, axis=0).T) > 0.05]]; L = float(np.hypot(*np.diff(p, axis=0).T).sum())
    s = np.arange(-AWAY, L + AWAY + 0.01, STEP); q, u = along(p, s); side = np.c_[-u[:, 1], u[:, 0]]; o = np.arange(-REACH[use], REACH[use] + 0.01, STEP); top, land = heights(q[:, None] + o[None, :, None] * side[:, None]); mid = len(o) // 2
    z, g = np.median(top[:, mid - 1:mid + 2], 1), land[:, mid]; use_ = (s > -7) & (s < L + 7); on = (s >= 0) & (s <= L); w = use_.astype(float); B = np.c_[np.ones(len(s)), s, s * s][:, : 3 if L > 12 else 2]
    w[on] *= 1.5
    # the banks are certain, trees over them are not: start from the ground at both ends
    ends = (s < -2) | (s > L + 2); c = np.linalg.lstsq(B[ends & use_][:, :2], g[ends & use_], rcond=None)[0]; line = B[:, :2] @ c; fit = line
    def settle(z, w, fit):
        for k in range(8):
            off = np.abs(z - fit); near = w * (off < max(0.25, 1.2 - 0.15 * k))
            if (near > 0).sum() < 6: break
            fit = B @ np.linalg.lstsq(B * near[:, None], z * near, rcond=None)[0]
        return fit
    fit = settle(z, w, fit)
    if name in BANKS: m = ends & use_; fit = settle(np.where(m, g, z), np.where(m, 2, w), line)
    good = float((np.abs(z - fit)[on] < 0.25).mean()); guess = good < 0.55 or float((fit - line)[on].mean()) < -0.6 or float((fit - line)[on].mean()) > 2.5
    if guess: fit = line
    high = fit - g; best = int(np.argmax(np.where((s > -4) & (s < L + 4), high, -9)))
    if high[best] < 1.1: return None, f"{name} {use} {L:.0f} m: {high[best]:.1f} m over the ground, left out"
    a = b = best
    while a > 0 and high[a - 1] > 0.3: a -= 1
    while b < len(s) - 1 and high[b + 1] > 0.3: b += 1
    a, b = max(0, a - 2), min(len(s) - 1, b + 2)
    # the dam of a railway goes on behind the bridge, though the bare ground of the survey is rounded there; a road lies on the bank soon
    if use != "rail": a, b = max(a, int(np.searchsorted(s, -5))), min(b, int(np.searchsorted(s, L + 5)))
    if guess: left = right = {"foot": 0.9, "road": 2.5, "rail": 2.2}[use]
    else:
        reach = [[], []]; core = range(a + 2, b - 1) if b - a > 6 else range(a, b + 1)
        for i in core:
            for d, way in enumerate((1, -1)):
                k = 0
                while 0 <= mid + way * (k + 1) < len(o) and abs(top[i, mid + way * (k + 1)] - fit[i]) < 0.4: k += 1
                reach[d].append((k + 0.5) * STEP)
        left, right = (max(float(np.median(r)), 0.75) for r in reach)
        if use == "rail": left, right = max(left, 2.0), max(right, 2.0)
    if name in WIDE: left = right = WIDE[name] / 2
    # the road or the brook below may cross askew: then the deck begins on one side sooner than on the other
    ends = [[s[a], s[b]]] * 2; lie = [-right, left]
    if not guess and left + right > 3:
        cut = []
        for k in range(len(o)):
            if not -right <= o[k] <= left: continue
            h = fit - land[:, k]; m = int(np.argmax(np.where((s > s[a] - 9) & (s < s[b] + 9), h, -9))); c = d = m
            if h[m] < 0.7: continue
            while c > 0 and h[c - 1] > 0.3: c -= 1
            while d < len(s) - 1 and h[d + 1] > 0.3: d += 1
            cut.append((o[k], s[c] - 1, s[d] + 1))
        if len(cut) > 4:
            cut = np.array(cut); far = np.subtract.outer(cut[:, 0], cut[:, 0]) > 2; turn = [float(np.median((np.subtract.outer(cut[:, k], cut[:, k]) / np.where(far, np.subtract.outer(cut[:, 0], cut[:, 0]), 1))[far])) if far.any() else 0.0 for k in (1, 2)]
            # both ends turn about as much, or the slope of a bank only looks like it
            turn = [float(np.clip(t, -1.5, 1.5)) for t in turn]; turn = [min(turn, key=abs)] * 2 if abs(turn[0] - turn[1]) > 0.6 else turn; rest = [float(np.median(cut[:, k] - turn[k - 1] * cut[:, 0])) for k in (1, 2)]; ends = [[rest[k] + turn[k] * e for k in (0, 1)] for e in lie]
    n = max(2, int(math.ceil((s[b] - s[a]) / 4)) + 1); edge = []
    for e, (c, d) in zip(lie, ends):
        t = np.linspace(c, d, n); q, u = along(p, t); q = q + e * np.c_[-u[:, 1], u[:, 0]]; edge.append([[round(float(v), 2) for v in (*w, h)] for w, h in zip(q, np.interp(t, s, fit))])
    return {"id": name, "for": use, "left": edge[1], "right": edge[0], "open": [round(float(np.clip((v - s[a]) / (s[b] - s[a]), 0, 1)), 2) for v in (max(0, s[a] + 0.6), min(L, s[b] - 0.6))], **({"guess": 1} if guess else {})}, f"{name} {use} {L:.0f} m: deck {s[b] - s[a]:.0f} × {left + right:.1f} m, {high[best]:.1f} m over the ground, {good:.0%} of it seen{' GUESS' if guess else ''}, ends turned by {', '.join(f'{(x - y) / (left + right):.1f}' for x, y in zip(ends[1], ends[0]))}"

def covers(d, p):
    """is the place on the deck, or less than a metre beside it"""
    r = np.array(d["left"] + d["right"][::-1])[:, :2]; inn, near = False, 99.0
    for u, v in zip(r, np.roll(r, -1, 0)):
        if (u[1] > p[1]) != (v[1] > p[1]) and p[0] < (v[0] - u[0]) * (p[1] - u[1]) / (v[1] - u[1]) + u[0]: inn = not inn
        e = v - u; t = np.clip((p - u) @ e / max(e @ e, 1e-9), 0, 1); near = min(near, float(np.hypot(*(p - u - t * e))))
    return inn or near < 1

def dig(decks):
    """mend the ground under the decks, as the cuts of the passage on both sides of a deck say"""
    G = json.load(open(os.path.join(HERE, "ground.json"))); f = os.path.join(HERE, "ground.i16"); z = np.fromfile(f, "<i2").reshape(G["ny"], G["nx"]); n = 0; deep = {}
    for d in decks:
        if d["for"] == "foot": continue
        L, R = np.array(d["left"])[:, :2], np.array(d["right"])[:, :2]; t = np.linspace(*d["open"], 161); k = np.linspace(0, 1, len(L)); l, r = (np.c_[np.interp(t, k, e[:, 0]), np.interp(t, k, e[:, 1])] for e in (L, R)); w = np.hypot(*(l - r).T)[:, None]; v = (l - r) / w
        zl, zr = np.median([heights(l + v * o)[1] for o in (1, 1.5, 2)], 0), np.median([heights(r - v * o)[1] for o in (1, 1.5, 2)], 0); u = np.linspace(0, 1, 81); P = r[:, None] + (l - r)[:, None] * u[None, :, None]; Z = zr[:, None] + (zl - zr)[:, None] * u[None]
        lo, hi = P.reshape(-1, 2).min(0), P.reshape(-1, 2).max(0)
        for i in range(math.ceil((lo[0] - G["x0"]) / G["step"]), math.floor((hi[0] - G["x0"]) / G["step"]) + 1):
            for j in range(math.ceil((lo[1] - G["y0"]) / G["step"]), math.floor((hi[1] - G["y0"]) / G["step"]) + 1):
                x = np.array([G["x0"] + i * G["step"], G["y0"] + j * G["step"]]); far = np.hypot(*(P - x).transpose(2, 0, 1)); m = np.unravel_index(far.argmin(), far.shape)
                if far[m] > 0.3: continue
                was = float(heights(x[None])[1][0]); now = min(was, float(Z[m])); z[j, i] = round(now / G["unit"]); n += was - now > 0.05; deep[d["id"]] = max(deep.get(d["id"], 0), was - now)
    z.tofile(f); print(n, "points of the ground mended:", {k: round(v, 1) for k, v in deep.items() if v > 0.3})

if __name__ == "__main__":
    WAY = {"footway": "foot", "path": "foot", "cycleway": "foot", "steps": "foot"}; lines = [(s["id"], WAY.get(s["tags"].get("highway"), "road") if k == "streets" else "rail", np.array(s["pts"], float)) for k in ("streets", "rails") for s in town[k] if s["tags"].get("bridge") and s["id"] not in UNKNOWN]
    lines = [l for l in lines if (int(l[2].mean(0)[0] // TILE), int(l[2].mean(0)[1] // TILE)) in SQUARES]; known = [l[2] for l in lines]
    gap = lambda p: min((float(np.hypot(*(along(k, np.linspace(0, np.hypot(*np.diff(k, axis=0).T).sum(), 20))[0] - p).T).min()) for k in known), default=99)
    extra = [l for l in national() if (int(l[2].mean(0)[0] // TILE), int(l[2].mean(0)[1] // TILE)) in SQUARES and gap(l[2].mean(0)) > 6]
    found = []
    for l in lines + extra:
        d, text = measure(*l); print(text)
        if d: found.append(d)
    size = lambda d: (d["for"] != "foot", "guess" not in d, math.dist(d["left"][0][:2], d["right"][0][:2])); out = []
    for d in sorted(found, key=size, reverse=True):
        m = np.array(d["left"] + d["right"])[:, :2].mean(0); host = next((q for q in out if covers(q, m)), None)
        if host: print(d["id"], "is a part of", host["id"])
        else: out.append(d)
    json.dump(sorted(out, key=lambda d: d["id"]), open(os.path.join(HERE, "bridges.json"), "w"), separators=(",", ":")); print(len(lines), "+", len(extra), "lines,", len(out), "decks,", sum(1 for d in out if "guess" in d), "guessed")
    dig(out)
